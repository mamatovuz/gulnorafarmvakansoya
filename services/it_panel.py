"""IT xodim paneli — bot va Telegram Mini App uchun UMUMIY mantiq.

Kadrlar harakati hisoboti (14-sanadan 14-sanagacha), filial bo'yicha xodimlar,
ism-familiyani o'zgartirish (`hr_events: name_changed` + IT/admin va xodimga
xabar), boshqa filialga ko'chirish va ism o'zgarishlari tarixi.
"""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_IT
from services.manager import ActionError
from utils import esc, now_tk, safe_send

IT_ROLES = (ROLE_IT, ROLE_ADMIN)


def check_it(user):
    if not user or user.get("role") not in IT_ROLES:
        raise ActionError("forbidden", "⛔ Faqat IT xodim uchun.")


def _period(data):
    end = data["end"]
    return {
        "start": data["start"].strftime("%d.%m.%Y"),
        "end": end.strftime("%d.%m.%Y") if end else None,
        "counts": data["counts"], "trial": data["trial"], "learner": data["learner"],
    }


async def report():
    """Joriy davr (hozirgacha) va tugagan oldingi davr — botdagi hisobot bilan bir xil."""
    from handlers.it import period_start_for, prev_period_start, report_data
    start = period_start_for(now_tk())
    current = await report_data(start, None)
    previous = await report_data(prev_period_start(start), start)
    branches = [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()]
    return {"current": _period(current), "previous": _period(previous),
            "branches": branches}


async def employees(branch_id):
    """branch_id=0 — filiali biriktirilmaganlar (SQL da filtrlanadi)."""
    from services.hr_panel import employee_brief
    if branch_id:
        rows = await q.search_employees(branch_id=branch_id, limit=None)
    else:
        rows = await q.search_employees(no_branch=True, limit=None)
    return [employee_brief(p) for p in rows]


async def rename(bot, user, actor_tg, uid, new_name):
    """✏️ Ism-familiyani o'zgartirish."""
    from handlers.it import notify_it_users
    check_it(user)
    new_name = " ".join((new_name or "").split())[:120]
    if len(new_name) < 3:
        raise ActionError("invalid", "Ism juda qisqa.")
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    old_name = await q.rename_user(uid, new_name)
    if old_name == new_name:
        return {"user_id": uid, "full_name": new_name, "changed": False}
    await q.add_hr_event("name_changed", user_id=uid, full_name=new_name,
                         old_value=old_name, new_value=new_name, created_by=user["id"])
    await q.add_log(actor_tg, user.get("full_name") or "?", "ism_ozgartirdi",
                    f"user#{uid}: {old_name} -> {new_name}")
    await notify_it_users(
        bot,
        "✏️ <b>Xodim ism-familiyasi o'zgardi</b>\n"
        f"Eski: {esc(old_name or '-')}\n"
        f"Yangi: <b>{esc(new_name)}</b>\n"
        f"O'zgartirdi: {esc(user.get('full_name') or '-')}",
    )
    if profile.get("tg_id"):
        await safe_send(bot, profile["tg_id"],
                        f"ℹ️ Sizning ism-familiyangiz yangilandi: <b>{esc(new_name)}</b>")
    return {"user_id": uid, "full_name": new_name, "old_name": old_name, "changed": True}


async def move(bot, user, actor_tg, uid, bid):
    """🔄 Boshqa filialga ko'chirish (kadrlar harakati yoziladi)."""
    from services.admin_panel import set_branch
    check_it(user)
    return await set_branch(bot, user, actor_tg, uid, bid, roles=IT_ROLES, source="IT")


# ---------------- ✅ ISHGA OLINDI / BO'SHATILDI — IT VAZIFASI ----------------
# Yangi xodim ishga olinsa — IT uni dasturlarga kiritadi; bo'shatilsa — dasturlardan
# o'chiradi (kirishlarini yopadi). Bajargach ✅ qo'yiladi. Moliyadagi jarima
# «⏳ kutilmoqda → ✅ ijro etildi» bilan bir xil mantiq.
EVENT_TITLES = {"hired": "🟢 Ishga olindi", "left": "🔴 Ishdan bo'shatildi"}
EVENT_TASKS = {
    "hired": "Yangi xodimni ishdagi dasturlarga kiriting (hisob, kirish, login…).",
    "left": "Xodimni dasturlardan o'chiring — kirishlari va loginlarini yoping.",
}
STATUSES = ("pending", "done", "all")
PAGE = 20


def _dt(value):
    """«2026-12-17 10:05:00» → «17.12.2026 10:05»."""
    s = str(value or "")
    if len(s) >= 16 and s[4] == "-":
        return f"{s[8:10]}.{s[5:7]}.{s[:4]} {s[11:16]}"
    return s or "—"


def event_brief(e):
    """Mini App uchun qisqa ko'rinish."""
    return {
        "id": e["id"], "type": e["event_type"], "title": EVENT_TITLES.get(e["event_type"], ""),
        "task": EVENT_TASKS.get(e["event_type"], ""),
        "full_name": e.get("full_name"), "branch": e.get("branch_name"),
        "position": e.get("position"), "phone": e.get("phone"), "details": e.get("details"),
        "created_at": e.get("created_at"), "created_by": e.get("created_by_name"),
        "done": bool(e.get("it_done")), "done_at": e.get("it_done_at"),
        "done_by": e.get("done_by_name"),
    }


def event_text(e):
    """Bot kartochkasi (HTML)."""
    done = bool(e.get("it_done"))
    lines = [
        f"<b>{EVENT_TITLES.get(e['event_type'], '')}</b>"
        + ("  ✅" if done else "  ⏳"),
        "━━━━━━━━━━━━",
        f"👤 <b>{esc(e.get('full_name') or '—')}</b>",
    ]
    if e.get("position"):
        lines.append(f"💼 {esc(e['position'])}")
    lines.append(f"🏢 {esc(e.get('branch_name') or 'Filialsiz')}")
    if e.get("phone"):
        lines.append(f"📱 {esc(e['phone'])}")
    lines.append(f"🗓 {_dt(e.get('created_at'))}")
    who = e.get("created_by_name")
    if who or e.get("details"):
        lines.append("✍️ " + esc(" · ".join(x for x in (who, e.get("details")) if x)))
    lines.append("")
    if done:
        by = esc(e.get("done_by_name") or "—")
        at = _dt(e.get("it_done_at")) if e.get("it_done_at") else "avvalroq"
        lines.append(f"✅ <b>Bajarildi</b> — {by}, {at}")
    else:
        lines.append(f"⏳ <b>Kutilmoqda.</b> {EVENT_TASKS.get(e['event_type'], '')}")
        lines.append("Bajarib bo'lgach «✅ Bajarildi» tugmasini bosing.")
    return "\n".join(lines)


async def events(status="pending", page=0):
    status = status if status in STATUSES else "pending"
    page = max(0, int(page or 0))
    rows = await q.list_it_events(status, limit=PAGE + 1, offset=page * PAGE)
    return {"items": [event_brief(e) for e in rows[:PAGE]], "has_next": len(rows) > PAGE,
            "counts": await q.it_event_counts(), "status": status, "page": page}


async def set_done(user, eid, done=True):
    """✅ belgilash / qaytarish. Boshqa IT xodim allaqachon belgilagan bo'lsa — 409."""
    check_it(user)
    e = await q.get_it_event(eid)
    if not e:
        raise ActionError("not_found", "Voqea topilmadi.")
    if not await q.set_it_event_done(eid, done, user["id"]):
        if done:
            raise ActionError("handled", "✅ Allaqachon bajarilgan deb belgilangan.")
        raise ActionError("handled", "Bu voqea allaqachon «kutilmoqda» holatida.")
    await q.add_log(user.get("tg_id"), user.get("full_name") or "?",
                    "it_bajardi" if done else "it_qaytardi",
                    f"hr_event#{eid} {e['event_type']} {e.get('full_name') or ''}")
    return event_brief(await q.get_it_event(eid))


async def it_recipients():
    """Yangi voqea xabari IT xodimlarga; IT xodim hali tayinlanmagan bo'lsa —
    adminlarga (ish yo'qolib qolmasin). Admin ro'yxatni panelda baribir ko'radi."""
    ids = set(await q.all_user_tg_ids(role=ROLE_IT))
    if not ids:
        ids = set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    return ids


async def notify_new_events(bot):
    """Yangi «ishga olindi / bo'shatildi» voqealari — IT va adminlarga «✅ Bajarildi»
    tugmali xabar. Har voqea bir marta (bayroq bazada, atomik)."""
    new = await q.claim_unnotified_it_events()
    if not new:
        return 0
    from handlers.it import it_event_kb
    targets = await it_recipients()
    for e in new:
        for tid in targets:
            await safe_send(bot, tid, event_text(e), reply_markup=it_event_kb(e))
    return len(new)


async def name_changes():
    from handlers.it import _iso, period_start_for
    start = period_start_for(now_tk())
    rows = await q.list_hr_events("name_changed", _iso(start), limit=100)
    return [{"id": e["id"], "old": e.get("old_value"), "new": e.get("new_value"),
             "at": e.get("created_at")} for e in rows]
