"""Direktor paneli — bot va Telegram Mini App uchun UMUMIY mantiq.

Statistika (SQL da sanaladi), filiallar kesimi, xodimlar qidiruvi (direktor
filialga biriktirilgan bo'lsa — faqat o'sha filial), direktor jarimasi
(`source='director'`, moliyaga botdagi kabi xabar) va Excel hisobotlar
(openpyxl alohida thread'da — API event loop'ini to'xtatib qo'ymaydi).
"""
import asyncio
from datetime import date

from database import queries as q
from database.db import ROLE_ADMIN, ROLE_DIRECTOR, ROLE_CANDIDATE
import keyboards as kb
from services.manager import ActionError
from utils import esc, fmt_money, parse_money, safe_send, fine_text, now_tk

DIRECTOR_ROLES = (ROLE_DIRECTOR, ROLE_ADMIN)
MAX_RANGE_DAYS = 366


def check_director(user):
    if not user or user.get("role") not in DIRECTOR_ROLES:
        raise ActionError("forbidden", "⛔ Bu bo'lim faqat direktor uchun.")


async def branch_scope(user):
    """Direktor paneli doim butun kompaniya bo'yicha (None = barcha filiallar).

    Avval filialga biriktirilgan direktor faqat o'z filialini ko'rardi — natijada
    admin «📈 Direktor panel»ga kirganda bitta raqamlar, yangi tayinlangan direktor
    boshqa raqamlar ko'rardi. Endi admin ham, har qanday direktor ham bir xil
    ma'lumotni ko'radi (rol berishda tanlangan filial direktorni cheklamaydi)."""
    return None


# ================= 📊 STATISTIKA =================
async def stats():
    o = await q.panel_overview()
    roles = o["roles"]
    return {
        "applications": o["apps"],
        "vacancies": {"total": o["vacancies"], "active": o["vacancies_active"]},
        "uniform": {"yes": o["uniform_yes"], "no": o["uniform_no"],
                    "unknown": o["uniform_unknown"]},
        "manager_requests": {"new": o["mreq_new"], "accepted": o["mreq_accepted"],
                             "closed": o["mreq_closed"]},
        "users": o["users"], "employees": o["employees"], "branches": o["branches"],
        "roles": roles,
        "profile_roles": await q.employee_stats_by_role(),
    }


async def branches():
    """🏢 Filiallar kesimi (xodimlar) + 🏆 reyting (arizalar) — SQL GROUP BY."""
    return {"employees": await q.employee_stats_by_branch(),
            "ranking": await q.branch_ranking()}


# ================= 👥 XODIMLAR =================
async def search(user, text=None, branch_id=None, role=None, status=None, uniform=None,
                 diploma=None):
    """Direktor qidiruvi — HR bilan bir xil filtrlar (`branch_id=0` — filialsizlar)."""
    from services.hr_panel import search_employees
    scope = await branch_scope(user)
    if scope is not None:
        if branch_id and int(branch_id) != scope:
            raise ActionError("forbidden", "Bu filial sizga tegishli emas.")
        branch_id = scope
    return await search_employees(text, branch_id=branch_id, role=role, status=status,
                                  uniform=uniform, diploma=diploma)


async def profile(user, uid):
    from services.hr_panel import employee_profile
    p = await q.get_employee_profile(uid)
    if not p:
        raise ActionError("not_found", "Xodim topilmadi.")
    scope = await branch_scope(user)
    if scope is not None and p.get("branch_id") != scope:
        raise ActionError("forbidden", "Bu xodim sizning filialingizga tegishli emas.")
    data = employee_profile(p)
    data.pop("parent_phone", None)   # direktorga kerak emas — shaxsiy ma'lumot
    return data


# ================= 💸 DIREKTOR JARIMASI =================
def fine_targets():
    return [{"key": key, "label": label} for label, key in kb.DIRECTOR_FINE_TARGETS]


async def fine_people(category):
    if category not in kb.DIRECTOR_FINE_LABELS:
        raise ActionError("invalid", "Noma'lum bo'lim.")
    rows = await q.list_staff_for_fine(category, limit=300)
    return [{"user_id": p["user_id"], "full_name": p.get("full_name"),
             "position": p.get("position"), "branch": p.get("branch_name") or "Filialsiz"}
            for p in rows]


async def create_fine(bot, user, actor_tg, uid, amount_text, reason):
    """Direktor jarimasi: moliyaga «✅ Ijro etildi / 🚫 Bekor qilish» tugmalari bilan
    boradi, xodimga xabar, yakuniy oylikdan ayiriladi (source='director')."""
    from handlers.fines import notify_finance_new_fine
    check_director(user)
    amount = parse_money(amount_text)
    if not amount:
        raise ActionError("invalid", "Summani raqam bilan yozing. Masalan: 100 000")
    reason = (reason or "").strip()[:500]
    if not reason:
        raise ActionError("invalid", "Jarima sababini yozing.")
    if uid == user["id"]:
        raise ActionError("invalid", "O'zingizga jarima yoza olmaysiz.")
    profile = await q.get_employee_profile(uid)
    target = await q.get_user_by_id(uid)
    if not target or (not profile and target.get("role") in (None, ROLE_CANDIDATE)):
        raise ActionError("not_found", "Xodim topilmadi.")
    # Direktor administrator / boshqa direktorga jarima yoza olmaydi (faqat admin)
    if target.get("role") in DIRECTOR_ROLES and user.get("role") != ROLE_ADMIN:
        raise ActionError("forbidden", "Bu xodimga jarima yozish huquqingiz yo'q.")
    branch_id = (profile or {}).get("branch_id") or target.get("branch_id")
    money = fmt_money(amount)
    fid = await q.add_fine(uid, money, reason, user["id"], branch_id=branch_id,
                           source="director")
    await q.add_log(actor_tg, user.get("full_name") or "?", "jarima_yozildi",
                    f"director {uid}: {money}")
    if target.get("tg_id"):
        await safe_send(
            bot, target["tg_id"],
            f"💸 Sizga jarima yozildi.\n\n💰 Summa: <b>{money}</b>\n✍️ Sabab: {esc(reason)}"
            "\n\nBu summa oyligingizdan ayiriladi."
        )
    await notify_finance_new_fine(bot, fid, "Direktor")
    return {"id": fid, "amount": money, "text": fine_text(await q.get_fine(fid))}


# ================= 📑 EXCEL HISOBOTLAR =================
def report_allowed(role, kind):
    """handlers/reports.py dagi qoida: direktor/admin — hammasi, moliya — jarimalar."""
    from handlers.reports import _allowed
    from services.reports import REPORT_TITLES
    return (kind == "all" or kind in REPORT_TITLES) and _allowed(role, kind) and \
        (kind != "all" or role in DIRECTOR_ROLES)


def report_kinds(role):
    from services.reports import DIRECTOR_REPORTS, REPORT_NEEDS_PERIOD, REPORT_TITLES
    # Direktor/admin — direktor hisobotlari; moliya — jarimalar hisobotlari
    kinds = ([k for k, _t, _p in DIRECTOR_REPORTS] if role in DIRECTOR_ROLES
             else ["finance", "fines"])
    return [{"kind": k, "title": REPORT_TITLES[k], "needs_period": REPORT_NEEDS_PERIOD[k]}
            for k in kinds if report_allowed(role, k)]


def parse_range(months=None, date_from=None, date_to=None):
    """1/2/3 oylik (joriy oy bilan) yoki sana oralig'i -> DateRange."""
    from services.reports import DateRange, month_range
    if date_from or date_to:
        try:
            start = date.fromisoformat(str(date_from)[:10])
            end = date.fromisoformat(str(date_to or now_tk().date())[:10])
        except ValueError:
            raise ActionError("invalid", "Sana noto'g'ri (YYYY-MM-DD).")
        today = now_tk().date()
        if start > today:
            raise ActionError("invalid", "Boshlanish sanasi kelajakda bo'lishi mumkin emas.")
        if end < start:
            raise ActionError("invalid", "Tugash sanasi boshlanishdan oldin bo'lmasin.")
        end = min(end, today)
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise ActionError("invalid", f"Davr {MAX_RANGE_DAYS} kundan oshmasin.")
        return DateRange(start, end)
    months = int(months or 1)
    if months not in kb.REPORT_MONTHS:
        raise ActionError("invalid", "Davr: 1, 2 yoki 3 oy.")
    return month_range(months)


def _report_sync(kind, rng):
    """Alohida thread'da: o'z event loop'i bilan bazadan o'qiydi va openpyxl
    faylini quradi (asosiy loop bloklanmaydi)."""
    from services.reports import make_report
    doc, summary = asyncio.run(make_report(kind, rng))
    return doc.data, doc.filename, summary


async def build_report(kind, rng):
    """(xlsx baytlari, fayl nomi, qisqa izoh)."""
    return await asyncio.to_thread(_report_sync, kind, rng)


async def send_report(bot, user, actor_tg, kind, rng):
    """Hisobotni foydalanuvchining bot chatiga hujjat qilib yuboradi (Telegram
    ichida eng ishonchli yo'l). kind='all' — direktorga barcha hisobotlar."""
    from aiogram.types import BufferedInputFile
    from services.reports import DIRECTOR_REPORTS, REPORT_TITLES
    kinds = [k for k, _t, _p in DIRECTOR_REPORTS] if kind == "all" else [kind]
    sent = 0
    for k in kinds:
        data, filename, summary = await build_report(k, rng)
        try:
            await bot.send_document(
                actor_tg, BufferedInputFile(data, filename=filename),
                caption=f"{REPORT_TITLES.get(k, '📑 Hisobot')}\n\n{summary}"[:1024],
            )
            sent += 1
        except Exception:
            break
    if not sent:
        raise ActionError("invalid", "Faylni yuborib bo'lmadi. Botni ishga tushirganingizni "
                                     "(/start) tekshiring.")
    await q.add_log(actor_tg, user.get("full_name") or "?", "excel_hisobot",
                    f"{kind}: {rng.since}..{rng.end:%Y-%m-%d} (ilova)")
    return sent
