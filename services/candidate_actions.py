"""Nomzod tomonidagi amallar — bot va Mini App uchun UMUMIY.
📄 Mening arizalarim · 📅 suhbatni tasdiqlash / 🔄 boshqa vaqt · 💰 oylik taklifiga
rozi bo'lish / ✏️ boshqa summa.

Har amal atomik (WHERE ...): botdagi tugma va ilova tugmasi bir vaqtda bosilsa ham bir
marta bajariladi, ikkinchisi `ActionError("handled")` oladi. Nomzod faqat o'z arizasi
ustida amal qiladi."""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_HR, application_status_label
import keyboards as kb
from services.hiring import interview_brief, salary_state
from services.manager import ActionError
from utils import esc, safe_send, update_interview_channel


async def _notify_hr(bot, text, reply_markup=None):
    ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(bot, tid, text, reply_markup=reply_markup)


async def _own_app(user, aid):
    a = await q.get_application(aid)
    if not a or not user or a.get("user_id") != user["id"]:
        raise ActionError("not_found", "Ariza topilmadi.")
    return a


async def _own_interview(user, iid):
    i = await q.get_interview(iid)
    if not i:
        raise ActionError("not_found", "Suhbat topilmadi.")
    a = await _own_app(user, i["application_id"])
    return i, a


def _can_respond(i):
    """Suhbat hali o'tmagan — nomzod javob berishi yoki javobini o'zgartirishi mumkin."""
    return bool(i) and not i.get("attendance")


async def my_applications(user):
    """Nomzodning arizalari: holat, suhbat, oylik kelishuvi, AI savollari."""
    from database import ai_queries as aq
    apps = await q.user_applications(user["id"])
    ai_map = await aq.ai_map_for_apps([a["id"] for a in apps]) if apps else {}
    out = []
    for a in apps:
        i = await q.latest_interview_for_app(a["id"])
        iv = interview_brief(i)
        if iv:
            iv["status"] = i.get("status") or "pending"
            iv["can_respond"] = _can_respond(i) and a.get("status") not in ("accepted", "rejected")
        sal = salary_state(a)
        ai = ai_map.get(a["id"]) or {}
        out.append({
            "id": a["id"], "title": a.get("vacancy_title") or a.get("position"),
            "branch": a.get("branch_name"), "status": a.get("status"),
            "status_label": application_status_label(a),
            "created_at": a.get("created_at"), "interview": iv,
            "salary": {"state": sal, "amount": a.get("offered_salary"),
                       "can_answer": sal == "hr_offered"},
            "ai_open": ai.get("status") in ("invited", "active"),
        })
    return out


async def confirm_interview(bot, user, iid):
    i, a = await _own_interview(user, iid)
    if not await q.respond_interview_if(iid, "confirmed"):
        raise ActionError("handled", "Siz bu suhbatni allaqachon tasdiqlagansiz.")
    fresh = await q.get_interview(iid)
    await update_interview_channel(bot, fresh, a)
    if i.get("created_by"):
        creator = await q.get_user_by_id(i["created_by"])
        if creator:
            await safe_send(
                bot, creator["tg_id"],
                f"✅ Nomzod <b>{esc(a.get('full_name'))}</b> (ariza #{a['id']}) "
                f"suhbatni tasdiqladi.\n📅 {esc(i.get('date'))} {esc(i.get('time'))}, "
                f"{esc(i.get('location'))}")
    return {"id": iid, "status": "confirmed"}


async def reschedule_interview(bot, user, iid, text):
    text = (text or "").strip()
    if len(text) < 3:
        raise ActionError("invalid", "Qulay sana va vaqtni yozing.")
    text = text[:500]
    i, a = await _own_interview(user, iid)
    if not await q.respond_interview_if(iid, "reschedule"):
        raise ActionError("handled", "Boshqa vaqt so'rovingiz allaqachon yuborilgan.")
    fresh = await q.get_interview(iid)
    await update_interview_channel(bot, fresh, a)
    if i.get("created_by"):
        creator = await q.get_user_by_id(i["created_by"])
        if creator:
            await safe_send(
                bot, creator["tg_id"],
                f"🔄 Nomzod <b>{esc(a.get('full_name'))}</b> (ariza #{a['id']}) "
                f"boshqa vaqt taklif qildi:\n\n«{esc(text)}»")
    return {"id": iid, "status": "reschedule"}


async def agree_salary(bot, user, aid):
    a = await _own_app(user, aid)
    amount = await q.agree_salary_by_candidate_if(aid)
    if amount is None:
        raise ActionError("handled", "Javob berilgan — oylik allaqachon kelishilgan yoki "
                                     "navbat HR da.")
    if await q.get_employee_profile(user["id"]):
        await q.update_monthly_salary(user["id"], amount)
    await _notify_hr(
        bot,
        f"✅ <b>Oylik kelishildi</b>\n\n"
        f"👤 {esc(a.get('full_name'))} (ariza #{aid}) siz taklif qilgan oylikni "
        f"tasdiqladi: <b>{esc(amount)}</b>.")
    return {"id": aid, "amount": amount}


async def counter_salary(bot, user, aid, amount):
    amount = (amount or "").strip()[:100]
    if not any(ch.isdigit() for ch in amount):
        raise ActionError("invalid", "Summani raqam bilan yozing (masalan: 5 000 000 so'm).")
    a = await _own_app(user, aid)
    if not await q.counter_salary_by_candidate_if(aid, amount):
        raise ActionError("handled", "Javob berilgan — oylik allaqachon kelishilgan yoki "
                                     "navbat HR da.")
    await _notify_hr(
        bot,
        f"💰 <b>Nomzoddan oylik taklifi</b>\n\n"
        f"👤 {esc(a.get('full_name'))} (ariza #{aid}) o'zi xohlagan oylikni "
        f"taklif qilmoqda: <b>{esc(amount)}</b>.\n\n"
        "Tasdiqlaysizmi yoki boshqa summa taklif qilasizmi?",
        reply_markup=kb.hr_salary_offer_kb(aid))
    return {"id": aid, "amount": amount}
