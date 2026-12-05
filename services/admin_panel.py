"""Administrator paneli + xodim ma'lumotlarini o'zgartirish (rol / maqom /
filial) — bot va Telegram Mini App uchun UMUMIY mantiq.

Rol/maqom/filialni HR ham o'zgartira oladi (botdagi «🛠 Ma'lumotlarni
o'zgartirish» kabi); statistika, filiallar va «🔄 Ma'lumotlarni yangilash»
kampaniyasi — faqat admin. Filial almashganda kadrlar harakati
(`hr_events: transferred`) ham yoziladi — IT hisobotida ko'rinadi.
"""
import asyncio

from database import queries as q
from database.db import (
    ROLE_ADMIN, ROLE_HR, EMP_STATUS_LABELS, ES_REGULAR,
)
import keyboards as kb
from services.manager import ActionError
from utils import esc, safe_send, PROFILE_UPDATE_NOTICE

STAFF_ROLES = (ROLE_HR, ROLE_ADMIN)
ROLE_LABELS = dict(kb.EMP_MANAGE_ROLES)
PROFILE_UPDATE_SCOPES = ("all", "branch", "one", "hr")
SEND_PAUSE = 0.05   # ommaviy xabarlarda Telegram limitiga tushmaslik uchun


def check_admin(user):
    if not user or user.get("role") != ROLE_ADMIN:
        raise ActionError("forbidden", "⛔ Faqat administrator uchun.")


def check_staff(user):
    if not user or user.get("role") not in STAFF_ROLES:
        raise ActionError("forbidden", "⛔ Faqat HR yoki administrator uchun.")


def _name(user):
    return (user or {}).get("full_name") or "?"


# ================= 📊 STATISTIKA =================
async def stats():
    o = await q.panel_overview()
    return {
        "users": o["users"], "roles": o["roles"], "applications": o["apps"],
        "vacancies": {"total": o["vacancies"], "active": o["vacancies_active"]},
        "employees": o["employees"], "branches": o["branches"],
        "top_hr": await q.top_hr(),
        "profile_update": dict(zip(("done", "waiting"), await q.profile_update_progress())),
    }


# ================= 🏢 FILIALLAR =================
async def branches():
    return [{
        "id": b["id"], "name": b["name"], "address": b.get("address"),
        "employees": b.get("employees") or 0, "has_location": bool(b.get("has_location")),
        "in_dayoff_report": not b.get("dayoff_report_exclude"),
    } for b in await q.branches_overview()]


async def toggle_dayoff_report(user, actor_tg, bid):
    """Filialni kunlik dam olish tasdiqlari hisobotiga kiritish / chiqarish."""
    check_admin(user)
    new_val = await q.toggle_branch_dayoff_report(bid)
    if new_val is None:
        raise ActionError("not_found", "Filial topilmadi.")
    br = await q.get_branch(bid)
    await q.add_log(actor_tg, _name(user), "filial_dam_hisobot",
                    f"#{bid} {br['name'] if br else ''}: "
                    f"{'hisobotdan chiqarildi' if new_val else 'hisobotga qoshildi'}")
    return {"id": bid, "in_dayoff_report": not new_val}


# ================= 🔄 MA'LUMOTLARNI YANGILASH KAMPANIYASI =================
async def profile_update_info():
    targets = await q.profile_update_targets()
    done, waiting = await q.profile_update_progress()
    branches = [{"id": b["id"], "name": b["name"],
                 "count": targets["branches"].get(b["id"], 0)}
                for b in await q.list_branches()]
    return {"all": targets["all"], "hr": targets["hr"], "branches": branches,
            "done": done, "waiting": waiting}


async def start_profile_update(user, scope, ref_id=None):
    """Xodimlarga «yangilash kerak» bayrog'ini qo'yadi (botdagi qamrovlar bilan
    bir xil). (jami, tg_id lar, qamrov nomi) qaytaradi — xabarlar alohida
    (`send_profile_update`) yuboriladi."""
    check_admin(user)
    if scope not in PROFILE_UPDATE_SCOPES:
        raise ActionError("invalid", "Qamrovni tanlang.")
    if scope == "branch":
        branch = await q.get_branch(ref_id) if ref_id else None
        if not branch:
            raise ActionError("not_found", "Filial topilmadi.")
        total, tg_ids = await q.request_profile_update_all(branch_id=ref_id)
        label = f"🏢 {branch['name']}"
    elif scope == "one":
        profile = await q.get_employee_profile(ref_id) if ref_id else None
        if not profile:
            raise ActionError("not_found", "Xodim topilmadi.")
        total, tg_ids = await q.request_profile_update_all(user_id=ref_id)
        label = f"👤 {profile.get('full_name')}"
    elif scope == "hr":
        total, tg_ids = await q.request_profile_update_all(role=ROLE_HR)
        label = "🧑‍💼 HR xodimlari"
    else:
        total, tg_ids = await q.request_profile_update_all()
        label = "👥 Barcha xodimlar"
    return total, tg_ids, label


async def send_profile_update(bot, tg_ids, label, total, actor_tg, actor_name):
    """Yangilash so'rovini yuboradi (kichik pauza bilan) va jurnalga yozadi."""
    sent = 0
    for tid in tg_ids:
        if await safe_send(bot, tid, PROFILE_UPDATE_NOTICE,
                           reply_markup=kb.profile_update_start_kb()):
            sent += 1
        await asyncio.sleep(SEND_PAUSE)
    await q.add_log(actor_tg, actor_name or "?", "malumot_yangilash_sorovi",
                    f"{label} — {sent}/{total} xodimga yuborildi (ilova)")
    return sent


# ================= 🛠 XODIM: ROL / MAQOM / FILIAL =================
async def _target(user, uid):
    check_staff(user)
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    if uid == user["id"]:
        raise ActionError("forbidden", "O'z ma'lumotlaringizni bu yerdan o'zgartira olmaysiz.")
    target = await q.get_user_by_id(uid) or {}
    # Administratorni faqat administrator o'zgartira oladi
    if target.get("role") == ROLE_ADMIN and user.get("role") != ROLE_ADMIN:
        raise ActionError("forbidden", "Administrator ma'lumotlarini faqat admin o'zgartiradi.")
    return profile


def role_options():
    return [{"value": r, "label": label} for r, label in kb.EMP_MANAGE_ROLES]


def status_options():
    return [{"value": s, "label": label} for s, label in EMP_STATUS_LABELS.items()]


async def set_role(bot, user, actor_tg, uid, role):
    if role not in ROLE_LABELS:
        raise ActionError("invalid", "Rolni ro'yxatdan tanlang.")
    profile = await _target(user, uid)
    position = ROLE_LABELS[role].split(" ", 1)[-1]
    old_role = await q.set_employee_role(uid, role, position=position)
    await q.add_log(actor_tg, _name(user), "xodim_rol_ozgartirildi",
                    f"{profile.get('full_name')}: {old_role} -> {role}")
    if profile.get("tg_id"):
        await safe_send(bot, profile["tg_id"],
                        f"ℹ️ Sizga yangi rol berildi: <b>{ROLE_LABELS[role]}</b>.\n"
                        "O'zgarish kuchga kirishi uchun /start bosing.",
                        reply_markup=kb.main_menu(role))
    return {"user_id": uid, "role": role, "old_role": old_role}


async def set_status(bot, user, actor_tg, uid, status):
    if status not in EMP_STATUS_LABELS:
        raise ActionError("invalid", "Maqomni ro'yxatdan tanlang.")
    profile = await _target(user, uid)
    await q.set_employee_status(uid, status)
    await q.add_log(actor_tg, _name(user), "xodim_maqom_ozgartirildi",
                    f"{profile.get('full_name')}: -> {status}")
    if profile.get("tg_id") and status != ES_REGULAR:
        await safe_send(bot, profile["tg_id"],
                        f"ℹ️ Sizning maqomingiz yangilandi: <b>{EMP_STATUS_LABELS[status]}</b>.")
    return {"user_id": uid, "emp_status": status}


async def set_branch(bot, user, actor_tg, uid, bid, roles=STAFF_ROLES, source="ilova"):
    """Xodimni boshqa filialga ko'chirish: profil + users, kadrlar harakati
    (transferred), xodim va ikkala filial rahbariga xabar."""
    if not user or user.get("role") not in roles:
        raise ActionError("forbidden", "⛔ Ruxsat yo'q.")
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    new_branch = await q.get_branch(bid)
    if not new_branch:
        raise ActionError("not_found", "Filial topilmadi.")
    if profile.get("branch_id") == bid:
        raise ActionError("invalid", "Xodim allaqachon shu filialda.")
    old_bid = await q.set_employee_branch(uid, bid)
    old_branch = await q.get_branch(old_bid) if old_bid else None
    old_name = old_branch["name"] if old_branch else "—"
    new_name = new_branch["name"]
    name = profile.get("full_name") or "-"
    await q.add_hr_event("transferred", user_id=uid, full_name=profile.get("full_name"),
                         old_value=old_name, new_value=new_name, branch_id=bid,
                         details=f"filial almashtirildi ({source})", created_by=user["id"])
    await q.add_log(actor_tg, _name(user), "xodim_filial_ozgartirildi",
                    f"{name}: {old_bid} -> {bid}")
    if profile.get("tg_id"):
        await safe_send(bot, profile["tg_id"],
                        f"ℹ️ Siz endi <b>{esc(new_name)}</b> filialiga biriktirildingiz "
                        f"(oldingi filial: {esc(old_name)}).")
    who = esc(name)
    pos = esc(profile.get("position") or "-")
    if old_bid:
        text = ("🔀 <b>Xodim boshqa filialga ko'chirildi</b>\n━━━━━━━━━━━━\n"
                f"👤 <b>{who}</b> · 💼 {pos}\n"
                f"➡️ Sizning <b>{esc(old_name)}</b> filialingizdan <b>{esc(new_name)}</b> "
                "filialiga o'tkazildi.")
        for tid in set(await q.branch_manager_tg_ids(old_bid)) - {actor_tg}:
            await safe_send(bot, tid, text)
    text = ("🔀 <b>Filialingizga yangi xodim o'tdi</b>\n━━━━━━━━━━━━\n"
            f"👤 <b>{who}</b> · 💼 {pos}\n"
            f"⬅️ <b>{esc(old_name)}</b> filialidan sizning <b>{esc(new_name)}</b> "
            "filialingizga o'tkazildi.")
    for tid in set(await q.branch_manager_tg_ids(bid)) - {actor_tg}:
        await safe_send(bot, tid, text)
    return {"user_id": uid, "branch_id": bid, "branch": new_name, "old_branch": old_name}
