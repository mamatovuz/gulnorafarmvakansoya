"""Texnik xodim topshiriqlari — bot va Telegram Mini App uchun UMUMIY mantiq.

Egallash atomik (`accept_tech_task` / `claim_tech_task`): ikki texnik (yoki bot
va Mini App) bir vaqtda bossa ham topshiriqni faqat bittasi oladi. Egallangach
qolgan texniklardagi xabar «boshqa oldi» ga almashadi va kanaldagi kartochka
yangilanadi; holat o'zgarishi filial rahbari va HR ga yetkaziladi.

Baho va otziv texnik xodimga HECH QACHON ko'rsatilmaydi (nizo bo'lmasin).
"""
from database import queries as q
from database.db import ROLE_ACCOUNTANT, ROLE_ADMIN, ROLE_HR, ROLE_TECH
import keyboards as kb
from services.manager import ActionError
from utils import (
    esc, mark_request_notices_taken, post_tech_result_to_channel, safe_send,
    send_tech_result_media, tech_status_label, update_tech_channel_card, _fmt_sum,
)

TECH_ROLES = (ROLE_TECH, ROLE_ADMIN)
TAKEN_MSG = "Bu topshiriqni allaqachon boshqa texnik xodim oldi."
ACTIVE = ("accepted", "tomorrow", "in_progress")
BUCKETS = {
    "new": ("assigned",),
    "active": ACTIVE,
    "done": ("done", "rated"),
    "cancelled": ("cancelled",),
}


def check_tech(user):
    if not user or user.get("role") not in TECH_ROLES:
        raise ActionError("forbidden", "⛔ Faqat texnik xodim uchun.")


def _name(user):
    return (user or {}).get("full_name") or "-"


async def _notify_hr_admin(bot, text):
    ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(bot, tid, text)


async def notify_progress(bot, task, text):
    """Ish holatidagi o'zgarish — filial rahbari va HR/admin ga."""
    if task and task.get("manager_tg"):
        await safe_send(bot, task["manager_tg"], text)
    await _notify_hr_admin(bot, text)


async def on_taken(bot, tid, user, keep_chat_id=None):
    """Egallangach: qolgan texniklardagi xabar «boshqa oldi» + kanal kartochkasi."""
    await mark_request_notices_taken(
        bot, "tech_task", tid,
        f"🔧 <b>Texnik topshiriq #{tid}</b>\n\n"
        f"ℹ️ Bu ishni <b>{esc(_name(user))}</b> oldi.",
        keep_chat_id=keep_chat_id,
    )
    await update_tech_channel_card(bot, tid)


# ================= HOLAT O'ZGARISHLARI =================
async def accept(bot, user, tid, keep_chat_id=None):
    """🤝 Qabul qilish: assigned -> accepted (atomik)."""
    check_tech(user)
    if not await q.accept_tech_task(tid, user["id"]):
        raise ActionError("handled", TAKEN_MSG)
    await on_taken(bot, tid, user, keep_chat_id)
    task = await q.get_tech_task(tid)
    await notify_progress(bot, task,
                          f"🤝 Texnik xodim <b>{esc(_name(user))}</b> topshiriq #{tid} ni "
                          "<b>qabul qildi</b>.")
    return task


async def tomorrow(bot, user, tid, keep_chat_id=None):
    """🕗 Ertaga boshlayman: egallaydi, boshlash ertaga."""
    check_tech(user)
    if not await q.claim_tech_task(tid, user["id"], "tomorrow"):
        raise ActionError("handled", TAKEN_MSG)
    await on_taken(bot, tid, user, keep_chat_id)
    task = await q.get_tech_task(tid)
    await notify_progress(bot, task,
                          f"🕗 Texnik xodim <b>{esc(_name(user))}</b> topshiriq #{tid} ni "
                          "<b>ertaga</b> boshlashini bildirdi.")
    return task


async def start(bot, user, tid, keep_chat_id=None):
    """▶️ Ishni boshladim: egasiz bo'lsa egallab, o'zimniki (qabul/ertaga) bo'lsa
    to'g'ridan-to'g'ri boshlanadi."""
    check_tech(user)
    if await q.claim_tech_task(tid, user["id"], "in_progress"):
        await on_taken(bot, tid, user, keep_chat_id)
    else:
        ok = await q.set_tech_task_status(
            tid, "in_progress", expected="accepted", tech_user_id=user["id"]
        ) or await q.set_tech_task_status(
            tid, "in_progress", expected="tomorrow", tech_user_id=user["id"]
        )
        if not ok:
            raise ActionError("handled", TAKEN_MSG)
        await update_tech_channel_card(bot, tid)
    task = await q.get_tech_task(tid)
    await notify_progress(bot, task,
                          f"▶️ Texnik xodim <b>{esc(_name(user))}</b> topshiriq #{tid} "
                          "bo'yicha <b>ishni boshladi</b>.")
    return task


def parse_cost(value):
    """«150 000 so'm» -> 150000; bo'sh — None."""
    if value in (None, ""):
        return None
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if not digits:
        raise ActionError("invalid", "Xarajatni son bilan yozing (masalan: 150000).")
    cost = int(digits)
    if cost > 10_000_000_000:
        raise ActionError("invalid", "Xarajat juda katta.")
    return cost or None


async def finish(bot, user, tid, cost=None, result_file_id=None, result_file_type=None):
    """✅ Tugatdim: in_progress -> done (faqat o'z ishi, atomik). Rahbarga baholash
    so'rovi, HR ga xabar, xarajat bo'lsa — moliyaga."""
    check_tech(user)
    if not await q.finish_tech_task(tid, user["id"], result_file_id=result_file_id,
                                    result_file_type=result_file_type, cost=cost):
        raise ActionError("handled", "Yakunlab bo'lmadi (ish holati o'zgargan yoki sizniki emas).")
    task = await q.get_tech_task(tid)
    await update_tech_channel_card(bot, tid)
    await post_tech_result_to_channel(bot, tid)
    branch = esc(task.get("branch_name") or "-")
    tech = esc(_name(user))
    if task.get("manager_tg"):
        if result_file_id:
            await send_tech_result_media(bot, task["manager_tg"], task,
                                         caption=f"📸 #{tid} — bajarilgan ish natijasi")
        await safe_send(
            bot, task["manager_tg"],
            "⭐ <b>Texnik ish bajarildi — baholang</b>\n"
            "━━━━━━━━━━━━\n"
            f"🔧 Topshiriq: #{tid}\n"
            f"🏢 Filial: {branch}\n"
            f"👷 Texnik xodim: <b>{tech}</b>\n"
            f"📝 Muammo: {esc(task.get('details') or '-')}\n\n"
            "Texnik xodimning ishini <b>1 dan 5 yulduzgacha</b> baholang:",
            reply_markup=kb.tech_rating_kb(tid),
        )
    cost_line = f"\n💸 Xarajat: {_fmt_sum(cost)}" if cost else ""
    await _notify_hr_admin(
        bot,
        "✅ <b>Texnik ish bajarildi</b>\n"
        f"🔧 Topshiriq: #{tid}\n"
        f"🏢 Filial: {branch}\n"
        f"👷 Texnik xodim: {tech}{cost_line}\n"
        "⭐ Filial rahbari bahosi kutilmoqda.",
    )
    if cost:
        for tid_acc in set(await q.all_user_tg_ids(role=ROLE_ACCOUNTANT)):
            await safe_send(
                bot, tid_acc,
                "💸 <b>Texnik ish xarajati</b>\n"
                f"🔧 Topshiriq: #{tid}\n"
                f"🏢 Filial: {branch}\n"
                f"🏷 Kategoriya: {esc(task.get('category') or '-')}\n"
                f"👷 Texnik xodim: {tech}\n"
                f"💰 Summa: <b>{_fmt_sum(cost)}</b>",
            )
    return task


async def rate(bot, user, actor_tg, tid, stars, review=None):
    """⭐ Rahbar bahosi (1..5) + ixtiyoriy otziv: done -> rated, bir marta.
    Faqat so'rovni yuborgan rahbar yoki admin. Natija HR ga va kanalga boradi."""
    from handlers.tech import _finalize_rating
    task = await q.get_tech_task(tid)
    if not task or not user:
        raise ActionError("not_found", "Topshiriq topilmadi.")
    if user.get("role") != ROLE_ADMIN and task.get("manager_user_id") != user["id"]:
        raise ActionError("forbidden", "⛔ Bu topshiriqni faqat so'rovchi rahbar baholaydi.")
    try:
        stars = int(stars)
    except (TypeError, ValueError):
        stars = 0
    if not 1 <= stars <= 5:
        raise ActionError("invalid", "Bahoni 1 dan 5 gacha tanlang.")
    review = (review or "").strip()[:1000] or None
    if not await q.rate_tech_task(tid, stars, review):
        raise ActionError("handled", "Bu topshiriq allaqachon baholangan.")
    await q.add_log(actor_tg, user.get("full_name") or "?", "texnik_baho", f"#{tid}: {stars}⭐")
    await _finalize_rating(bot, tid, review=esc(review) if review else None)
    return {"id": tid, "rating": stars}


# ================= RO'YXATLAR =================
def task_brief(task, for_admin=False, viewer_id=None):
    data = {
        "id": task["id"], "status": task.get("status"),
        "status_label": tech_status_label(task.get("status")),
        "branch": task.get("branch_name"), "manager": task.get("manager_name"),
        "category": task.get("category"), "kind": task.get("kind"),
        "title": task.get("title"), "details": task.get("details"),
        "deadline": task.get("deadline"), "urgent": (task.get("priority") or "") == "urgent",
        "tech": task.get("tech_name"), "tech_user_id": task.get("tech_user_id"),
        "cost": task.get("cost"), "created_at": task.get("created_at"),
        "started_at": task.get("started_at"), "done_at": task.get("done_at"),
        "has_media": bool(task.get("src_message_id")),
        "has_result": bool(task.get("result_file_id")),
        "mine": viewer_id is not None and task.get("tech_user_id") == viewer_id,
    }
    if task.get("status") in ("done", "rated") and not for_admin:
        data["status_label"] = "✅ Bajarildi"   # baho sezilmasin
    if for_admin:
        data.update(rating=task.get("rating"), review=task.get("manager_review"),
                    cancel_reason=task.get("cancel_reason"))
    return data


async def tasks(user, bucket):
    """Texnik: yangi (egasiz) / o'z ishlari. Admin: barcha topshiriqlar."""
    check_tech(user)
    statuses = BUCKETS.get(bucket)
    if not statuses:
        raise ActionError("invalid", "Noma'lum bo'lim.")
    is_admin = user.get("role") == ROLE_ADMIN
    owner = None if (bucket == "new" or is_admin) else user["id"]
    rows = await q.list_tech_tasks(tech_user_id=owner, statuses=list(statuses), limit=50)
    return [task_brief(t, for_admin=is_admin, viewer_id=user["id"]) for t in rows]


async def counts(user):
    check_tech(user)
    if user.get("role") == ROLE_ADMIN:
        return await q.tech_task_admin_counts()
    return await q.tech_task_counts(tech_user_id=user["id"])
