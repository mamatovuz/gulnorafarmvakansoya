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


async def name_changes():
    from handlers.it import _iso, period_start_for
    start = period_start_for(now_tk())
    rows = await q.list_hr_events("name_changed", _iso(start), limit=100)
    return [{"id": e["id"], "old": e.get("old_value"), "new": e.get("new_value"),
             "at": e.get("created_at")} for e in rows]
