"""Moliya bo'limi amallari — bot va Telegram Mini App uchun UMUMIY mantiq.

Jarimalar nazorati (holatlar bo'yicha sanoq SQL GROUP BY da), ijro / bekor
qilish (atomik `execute_fine` / `cancel_fine` + botdagi xabarlar), 10 kunlik
ro'yxat, yakuniy oylik hisobi (bot ham shu funksiyani chaqiradi) va avans
oluvchilar ro'yxati.
"""
from datetime import date

from database import queries as q
from database.db import ROLE_ACCOUNTANT, ROLE_ADMIN
from services.manager import ActionError
from utils import (
    FINE_SOURCE_LABELS, FINE_STATUS_LABELS, esc, fine_status, fine_text,
    now_tk, parse_money, safe_send, decade_start, decade_end, decade_prev, decade_next,
    decade_label,
)

FIN_ROLES = (ROLE_ACCOUNTANT, ROLE_ADMIN)
FINE_STATUSES = ("pending", "executed", "cancelled")
PAGE_SIZE = 20


def check_finance(user):
    if not user or user.get("role") not in FIN_ROLES:
        raise ActionError("forbidden", "⛔ Faqat moliya bo'limi uchun.")


def period_now():
    return now_tk().strftime("%Y-%m")


def _counts_json(counts):
    return {st: {"count": c, "sum": s} for st, (c, s) in counts.items()}


def fine_brief(f):
    st = fine_status(f)
    return {
        "id": f["id"], "employee_user_id": f.get("employee_user_id"),
        "employee_name": f.get("employee_name"), "branch": f.get("branch_name"),
        "position": f.get("position"), "amount": f.get("amount"),
        "reason": f.get("reason"), "period": f.get("period"),
        "source": FINE_SOURCE_LABELS.get(f.get("source"), f.get("source")),
        "created_by": f.get("created_by_name"), "created_at": f.get("created_at"),
        "status": st, "status_label": FINE_STATUS_LABELS[st],
        "executed_by": f.get("executed_by_name"), "executed_at": f.get("executed_at"),
        "cancelled_by": f.get("cancelled_by_name"), "cancelled_at": f.get("cancelled_at"),
        "cancel_reason": f.get("cancel_reason"),
    }


# ================= ⚖️ JARIMALAR NAZORATI =================
async def overview(scope="cur", branch_id=None):
    """Holatlar bo'yicha soni va summasi (joriy oy yoki barcha davr)."""
    period = None if scope == "all" else period_now()
    counts = await q.fines_status_counts(period=period, branch_id=branch_id)
    return {"scope": "all" if scope == "all" else "cur", "period": period,
            "counts": _counts_json(counts)}


async def list_fines(status, scope="cur", page=0, branch_id=None):
    if status not in FINE_STATUSES:
        raise ActionError("invalid", "Noma'lum holat.")
    page = max(int(page or 0), 0)
    period = None if scope == "all" else period_now()
    rows = await q.list_fines_by_status(status, period=period, branch_id=branch_id,
                                        limit=PAGE_SIZE + 1, offset=page * PAGE_SIZE)
    return {"items": [fine_brief(f) for f in rows[:PAGE_SIZE]], "page": page,
            "has_next": len(rows) > PAGE_SIZE}


async def fine_detail(fid):
    fine = await q.get_fine(fid)
    if not fine:
        raise ActionError("not_found", "Jarima topilmadi.")
    return fine_brief(fine)


async def execute(bot, user, actor_tg, fid, employee_user_id=None):
    """✅ Ijro etildi — atomik (ikki moliya xodimi bir vaqtda bossa ham bir marta).
    Jarima yozgan shaxsga botdagi kabi xabar boradi."""
    from handlers.fines import _execute_one
    check_finance(user)
    fine = await q.get_fine(fid)
    if not fine or (employee_user_id and fine.get("employee_user_id") != employee_user_id):
        raise ActionError("not_found", "Jarima topilmadi.")
    ok, result = await _execute_one(bot, fid, user, actor_tg,
                                    employee_user_id=employee_user_id)
    if not ok:
        raise ActionError("handled", result)
    return result


async def cancel(bot, user, actor_tg, fid, reason, employee_user_id=None):
    """🚫 Bekor qilish (sabab bilan). Bekor qilingan jarima oylikdan ayirilmaydi.
    Jarima yozgan shaxs va xodimning o'ziga xabar boradi."""
    from handlers.fines import _notify_decision
    check_finance(user)
    reason = (reason or "").strip()[:500]
    if len(reason) < 3:
        raise ActionError("invalid", "Bekor qilish sababini aniqroq yozing.")
    fine = await q.get_fine(fid)
    if not fine or (employee_user_id and fine.get("employee_user_id") != employee_user_id):
        raise ActionError("not_found", "Jarima topilmadi.")
    if not await q.cancel_fine(fid, user["id"], reason):
        raise ActionError("handled", "Bu jarima allaqachon bekor qilingan.")
    await q.add_log(actor_tg, user.get("full_name") or "?", "jarima_bekor",
                    f"fine#{fid} user#{fine.get('employee_user_id')} "
                    f"{fine.get('amount')} — {reason}")
    fine = await q.get_fine(fid)
    await _notify_decision(
        bot, fine, actor_tg,
        "🚫 <b>Siz yozgan jarima moliya tomonidan bekor qilindi</b>\n\n" + fine_text(fine),
        "♻️ <b>Jarimangiz bekor qilindi</b>\n\n"
        f"💸 Summa: <b>{esc(fine.get('amount') or '-')}</b>\n"
        f"✍️ Jarima sababi: {esc(fine.get('reason') or '-')}\n"
        f"📝 Bekor qilish sababi: <i>{esc(reason)}</i>\n\n"
        "Oyligingizdan bu summa ayirilmaydi.",
    )
    return fine


# ================= 🗓 10 KUNLIK JARIMALAR =================
def parse_decade(value=None, today=None):
    """'YYYY-MM-DD' (1/11/21-sana) yoki None (joriy 10 kunlik) -> date."""
    today = today or now_tk().date()
    if not value:
        return decade_start(today)
    try:
        d = date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ActionError("invalid", "Sana noto'g'ri.")
    start = decade_start(d)
    if start > today:
        raise ActionError("invalid", "Bu davr hali boshlanmagan.")
    return start


async def digest(start=None):
    """10 kunlik ro'yxat: xodimlar (kutilayotganlar birinchi) va jarimalari."""
    from handlers.fines import _decade_range, _status_totals, digest_people
    today = now_tk().date()
    start = parse_decade(start, today)
    fines = await q.fines_between(*_decade_range(start))
    people = digest_people(fines)
    totals = _status_totals(fines)
    older = await q.pending_fines_before(start.isoformat())
    nxt = decade_next(start)
    return {
        "start": start.isoformat(), "end": decade_end(start).isoformat(),
        "label": decade_label(start), "in_progress": decade_start(today) == start,
        "prev": decade_prev(start).isoformat(),
        "next": nxt.isoformat() if nxt <= today else None,
        "totals": {k: {"count": v[0], "sum": v[1]} for k, v in totals.items()},
        "older_pending": {"count": older[0], "sum": older[1]},
        "people": [{
            "user_id": p["uid"], "name": p["name"], "branch": p["branch"],
            "state": p["state"], "active_sum": p["active_sum"],
            "fines": [fine_brief(f) for f in p["fines"]],
        } for p in people],
    }


async def execute_person(bot, user, actor_tg, start, uid):
    """Xodimning shu 10 kunlikdagi barcha kutilayotgan jarimalarini ijro etadi."""
    from handlers.fines import _decade_range, _execute_one
    check_finance(user)
    start = parse_decade(start)
    done = 0
    for f in await q.fines_between(*_decade_range(start), employee_user_id=uid):
        if fine_status(f) == "pending":
            ok, _ = await _execute_one(bot, f["id"], user, actor_tg, employee_user_id=uid)
            done += int(ok)
    if not done:
        raise ActionError("handled", "Kutilayotgan jarima qolmagan.")
    return done


# ================= 🧮 YAKUNIY OYLIK =================
async def compute_final_salary(uid, period=None):
    """Yakuniy oylik: asosiy oylik − jarimalar − avans − dorilar − KPI kesish.

    Bot («🧮 Yakuniy oylik», oy oxiri hisobotlari) va Mini App shu funksiyani
    chaqiradi. Davomat (kelmagan kun / kechikish) tizimdan olib tashlangan."""
    profile = await q.get_employee_profile(uid)
    period = period or period_now()
    base = parse_money((profile or {}).get("monthly_salary")) or 0
    fines_sum = await q.fines_total(uid, period)
    advance_sum = await q.advance_total(uid, period)
    med_sum, med_cnt = await q.medicines_total(uid, period)
    kpi_sum, kpi_cnt = await q.deductions_total(uid, period)
    final = base - fines_sum - advance_sum - med_sum - kpi_sum
    return {
        "profile": profile, "period": period, "base": base,
        "fines_sum": fines_sum, "advance_sum": advance_sum,
        "med_sum": med_sum, "med_cnt": med_cnt,
        "kpi_sum": kpi_sum, "kpi_cnt": kpi_cnt,
        "final": max(0, round(final)),
    }


async def final_salary(uid):
    r = await compute_final_salary(uid)
    p = r["profile"]
    if not p:
        raise ActionError("not_found", "Xodim topilmadi.")
    return {
        "user_id": uid, "full_name": p.get("full_name"), "position": p.get("position"),
        "branch": p.get("branch_name"), "monthly_salary": p.get("monthly_salary"),
        "period": r["period"], "base": r["base"], "has_salary": bool(r["base"]),
        "deductions": [
            {"key": "fines", "amount": r["fines_sum"]},
            {"key": "advance", "amount": r["advance_sum"]},
            {"key": "medicines", "amount": r["med_sum"], "count": r["med_cnt"]},
            {"key": "kpi", "amount": r["kpi_sum"], "count": r["kpi_cnt"]},
        ],
        "final": r["final"],
    }


async def send_salary_report(bot, user, actor_tg, uid):
    """Yakuniy oylik hisobotini xodimning o'ziga (botda) yuboradi."""
    from handlers.accountant import _final_salary_text
    check_finance(user)
    r = await compute_final_salary(uid)
    p = r["profile"]
    if not p:
        raise ActionError("not_found", "Xodim topilmadi.")
    if not r["base"]:
        raise ActionError("invalid", "Oylik belgilanmagan — hisobot yuborilmadi.")
    if not p.get("tg_id"):
        raise ActionError("invalid", "Xodimning Telegram akkaunti ulanmagan.")
    text = _final_salary_text(r, esc(p.get("full_name") or "-"), for_employee=True)
    if not await safe_send(bot, p["tg_id"], text):
        raise ActionError("invalid", "Xabar yetib bormadi (xodim botni bloklagan bo'lishi mumkin).")
    await q.add_log(actor_tg, user.get("full_name") or "?", "oylik_hisobot_yuborildi",
                    f"user#{uid}")
    return True


# ================= 💵 AVANS OLUVCHILAR =================
def _mask_card(card):
    digits = "".join(c for c in str(card or "") if c.isdigit())
    return f"•••• {digits[-4:]}" if len(digits) >= 4 else None


async def _advance_period():
    return await q.get_setting("avans_released_period", None)


async def advances():
    """HR yuborgan oxirgi avans ro'yxati. Karta raqami Mini App'da yashirin
    (faqat oxirgi 4 raqam) — to'liq ro'yxat Excel faylda botga yuboriladi."""
    from services.advance import pay_date_str as _pay_date_str
    period = await _advance_period()
    if not period:
        return {"period": None, "items": [], "total": 0}
    rows = await q.list_advances(period, "confirmed")
    return {
        "period": period, "pay_date": await _pay_date_str(period),
        "total": sum(int(r.get("amount") or 0) for r in rows),
        "items": [{
            "user_id": r["user_id"], "full_name": r.get("full_name"),
            "branch": r.get("branch_name"), "position": r.get("position"),
            "amount": int(r.get("amount") or 0), "card": _mask_card(r.get("card_number")),
        } for r in rows],
    }


async def send_advances_xlsx(bot, user, actor_tg):
    """Avans oluvchilar Excel ro'yxatini foydalanuvchining bot chatiga yuboradi."""
    from services.advance import pay_date_str as _pay_date_str
    from services.export import build_advance_xlsx
    check_finance(user)
    period = await _advance_period()
    rows = await q.list_advances(period, "confirmed") if period else []
    if not rows:
        raise ActionError("invalid", "Hozircha HR bo'limi avans ro'yxatini yubormagan.")
    pay_date = await _pay_date_str(period)
    doc = build_advance_xlsx(rows, period, pay_date)
    try:
        await bot.send_document(
            actor_tg, doc,
            caption=("💵 <b>Avans oluvchilar ro'yxati</b>\n"
                     f"📆 Davr: <b>{period}</b>\n"
                     f"💳 To'lov sanasi: <b>{pay_date}</b>\n"
                     f"👥 Jami: <b>{len(rows)}</b> nafar"),
        )
    except Exception:
        raise ActionError("invalid", "Faylni yuborib bo'lmadi. Botni ishga tushirganingizni "
                                     "(/start) tekshiring.")
    return len(rows)
