"""Anketani yuborish — bot va Mini App uchun UMUMIY mantiq.

Ikki bosqich ataylab ajratilgan:
  * `create_*`  — bazaga yozish (+ qoralamani o'chirish, log);
  * `notify_*`  — HR/Admin ga xabar (botdagi bilan aynan bir xil kartochka va
    tugmalar — HR qaysi joydan kelganidan qat'i nazar botda tasdiqlaydi).
Bot handleri orada foydalanuvchiga javob beradi, Mini App esa o'z ekranida.
"""
from database import queries as q
from database.db import ROLE_HR, ROLE_ADMIN
import keyboards as kb
from services import drafts, forms
from utils import (
    missing_application_fields, safe_send, send_application_card, send_application_resume,
    best_vacancy_matches, recommendation_text, post_application_channel, staff_reg_text,
    broadcast_request, esc,
)

APP_DB_FIELDS = (
    "full_name", "birth_date", "gender", "city", "district", "address", "position",
    "position_extra", "uniform_status", "shift", "education", "exp_years",
    "prev_years", "criminal", "marital", "children", "prev_salary",
    "computer_level", "languages", "work_intent", "reason", "phone",
    "resume_file_id", "resume_type", "photo_file_id",
)


class Incomplete(Exception):
    """Majburiy savollar javobsiz — `missing` = [(kalit, nomi), ...]."""

    def __init__(self, missing):
        super().__init__("incomplete")
        self.missing = missing


async def _hr_admin_ids():
    return set(await q.all_user_tg_ids(role=ROLE_HR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))


# ================= NOMZOD ARIZASI =================
async def create_application(tg_id, tg_name, data):
    """Arizani saqlaydi. (aid, user) qaytaradi; to'liq bo'lmasa `Incomplete`."""
    missing = missing_application_fields(data)
    if missing:
        raise Incomplete(missing)
    user = await q.get_user(tg_id)
    app_data = {f: data.get(f) for f in APP_DB_FIELDS}
    app_data["user_id"] = user["id"]
    # Qoralama eski bo'lishi mumkin — yopilgan/to'lgan vakansiyaga bog'lanmasin
    vacancy_id = data.get("_vacancy_id")
    if vacancy_id:
        v = await q.get_vacancy(vacancy_id)
        if not v or not v.get("is_active") or v.get("filled"):
            vacancy_id = None
    app_data["vacancy_id"] = vacancy_id
    app_data["branch_id"] = data.get("_branch_id")
    aid = await q.add_application(app_data)
    # Panellarda Telegram nomi emas, anketada kiritilgan ism ko'rinsin
    await q.set_real_name(tg_id=tg_id, full_name=app_data.get("full_name"))
    await q.add_log(tg_id, tg_name, "ariza_topshirdi", f"Ariza #{aid} — {data.get('position')}")
    await drafts.delete(tg_id, forms.APPLY)
    return aid, user


async def notify_new_application(bot, aid):
    """HR/Admin ga kartochka (+ rezyume, vakansiya tavsiyasi) va nomzodlar kanaliga post."""
    app = await q.get_application(aid)
    if not app:
        return
    header = "🔔 <b>Yangi ariza keldi!</b>"
    if app.get("uniform_status") == "no":
        header = "👕 <b>Forma kerak!</b>\n" + header
    # Aynan vakansiyadan kelmagan bo'lsa — ochiq vakansiyalarga moslik tavsiyasi
    rec = None
    if not app.get("vacancy_id"):
        try:
            threshold = int(await q.get_setting("match_threshold", "60") or "60")
        except (TypeError, ValueError):
            threshold = 60
        vacs = await q.list_vacancies(active_only=True)
        rec = recommendation_text(best_vacancy_matches(app, vacs, threshold=threshold), app)
    for tid in await _hr_admin_ids():
        await send_application_card(bot, tid, app, reply_markup=kb.application_actions_kb(aid),
                                    header=header)
        await send_application_resume(bot, tid, app)
        if rec:
            await safe_send(bot, tid, rec)
    candidate_channel = await q.get_setting("candidate_channel")
    if candidate_channel:
        chat_id, msg_id = await post_application_channel(bot, candidate_channel, app)
        if chat_id and msg_id:
            await q.set_application_channel(aid, chat_id, msg_id)


# ================= XODIM RO'YXATI / MA'LUMOT YANGILASH =================
def staff_reg_payload(user_id, data):
    passport_files = data.get("passport_files") or []
    return {
        "user_id": user_id,
        "full_name": data.get("full_name"),
        "birth_date": data.get("birth_date"),
        "phone": data.get("phone"),
        "role": data.get("role"),
        "position": data.get("position"),
        "address": data.get("address"),
        "branch_id": data.get("branch_id"),
        "branch_name": data.get("branch_name"),
        "work_hours": data.get("work_hours"),
        "salary": data.get("salary"),
        "rest_day": data.get("rest_day"),
        "uniform_status": data.get("uniform_status") or "unknown",
        "photo_file_id": data.get("photo_file_id"),
        "since": data.get("since"),
        "extra_info": data.get("extra_info"),
        "education": data.get("education"),
        "parent_phone": data.get("parent_phone"),
        "passport_front": passport_files[0] if len(passport_files) >= 1 else None,
        "passport_back": passport_files[1] if len(passport_files) >= 2 else None,
        "diploma_file": data.get("diploma_file"),
    }


async def create_staff_reg(tg_id, tg_name, data, strict=False):
    """Xodim so'rovini saqlaydi. (rid, reg, user) qaytaradi.

    strict=True (Mini App) — barcha majburiy qadamlar to'ldirilganini tekshiradi.
    Bot eski (yangilanishdan oldingi) FSM sessiyalarini ham qabul qilishi uchun
    faqat ism-familiyani talab qiladi."""
    form = forms.STAFF_UPDATE if data.get("_update_mode") else forms.STAFF
    if not data.get("full_name"):
        raise Incomplete([("full_name", forms.get_step(form, "full_name").label_uz)])
    if strict:
        step = forms.next_step(form, data)
        if step:
            raise Incomplete([(step, forms.get_step(form, step).label_uz)])
    user = await q.get_user(tg_id)
    reg = staff_reg_payload(user["id"], data)
    rid = await q.add_staff_reg(reg)
    await q.set_real_name(tg_id=tg_id, full_name=reg.get("full_name"))
    if data.get("phone"):
        await q.update_phone(tg_id, data["phone"])
    if not data.get("_update_mode"):
        await q.add_log(tg_id, tg_name, "hodim_arizasi",
                        f"Xodim so'rovi #{rid} — {data.get('position')}")
    await drafts.delete(tg_id, form)
    return rid, reg, user


async def finish_staff_update(rid, reg, user):
    """Ma'lumot yangilash — HR tasdig'isiz profilga yoziladi. ROL O'ZGARMAYDI
    (xodim o'ziga yuqori rol bera olmasin). Eski profilni qaytaradi.

    FILIAL va OYLIK ham o'zgarmaydi (profilda bor bo'lsa): filial — rahbar
    qaysi filialni boshqarishini belgilaydi (o'zi boshqa filialga o'tib olmasin),
    oylik — moliya yakuniy hisobiga kiradi. Ular uchun alohida tasdiqli oqimlar
    bor («Boshqa filialga ko'chirish», «Maosh oshirish»). Xodim yozgan farq
    HR xabarida ko'rsatiladi (`notify_staff_update`)."""
    old_profile = await q.get_employee_profile(user["id"]) or {}
    await q.set_staff_reg_status(rid, "updated", handled_by=user["id"])
    await q.set_real_name(user_id=user["id"], full_name=reg.get("full_name"))
    await q.upsert_employee_profile(
        user_id=user["id"],
        application_id=old_profile.get("application_id"),
        role=old_profile.get("role") or user["role"],   # rol o'zgarmaydi
        position=reg.get("position"),
        branch_id=old_profile.get("branch_id") or reg.get("branch_id"),
        uniform_status=reg.get("uniform_status") or "unknown",
        monthly_salary=old_profile.get("monthly_salary") or reg.get("salary"),
        birth_date=reg.get("birth_date"),
        address=reg.get("address"),
        work_hours=reg.get("work_hours"),
        rest_day=reg.get("rest_day"),
        photo_file_id=reg.get("photo_file_id"),
        extra_info=reg.get("extra_info"),
        since=reg.get("since"),
        education=reg.get("education"),
        parent_phone=reg.get("parent_phone"),
        passport_front=reg.get("passport_front"),
        passport_back=reg.get("passport_back"),
        diploma_file=reg.get("diploma_file"),
    )
    await q.clear_profile_update(user["id"])
    await q.add_log(user["tg_id"], user["full_name"], "malumot_yangilandi",
                    f"#{rid} — {reg.get('position')}")
    return old_profile


async def notify_staff_reg(bot, rid):
    """Yangi xodim so'rovi — HR/Admin ga tasdiqlash tugmalari bilan."""
    full = await q.get_staff_reg(rid)
    if not full:
        return
    header = "🔔 <b>Yangi xodim so'rovi (Gulnora Farm hodimi)!</b>\n\n"
    if full.get("role") == ROLE_HR:
        header += (
            "⚠️ <b>Diqqat: HR bo'limi tanlangan.</b> Tasdiqlansa, bu foydalanuvchiga "
            "<b>HR paneli</b> (xodim ma'lumotlari, tasdiqlash huquqlari) ochiladi. "
            "Shaxsini tekshirib tasdiqlang.\n\n"
        )
    await broadcast_request(
        bot, "staff_reg", rid, await _hr_admin_ids(),
        header + staff_reg_text(full),
        reply_markup=kb.staff_reg_actions_kb(rid),
        photo=full.get("photo_file_id"),
    )


async def notify_staff_update(bot, rid, old_profile):
    """Ma'lumot yangilandi — faqat HR/Admin ga (kanalga joylanmaydi)."""
    full = await q.get_staff_reg(rid)
    if not full:
        return
    changed = ""
    if old_profile.get("position") and old_profile["position"] != full.get("position"):
        changed += (
            f"\n⚠️ Lavozim o'zgargan: <b>{esc(old_profile['position'])}</b> → "
            f"<b>{esc(full.get('position'))}</b> (rolni HR o'zgartirishi kerak)"
        )
    # Filial/oylik profilda O'ZGARTIRILMADI — xodim boshqa qiymat yozgan bo'lsa HR ko'radi
    if old_profile.get("branch_id") and full.get("branch_id") and \
            old_profile["branch_id"] != full["branch_id"]:
        changed += (
            f"\n⚠️ Xodim filialni <b>{esc(full.get('branch_name'))}</b> deb yozdi — profilda "
            f"<b>{esc(old_profile.get('branch_name'))}</b> qoldi. To'g'ri bo'lsa "
            "«🛠 Ma'lumotlarni o'zgartirish» orqali o'zgartiring."
        )
    if old_profile.get("monthly_salary") and full.get("salary") and \
            str(old_profile["monthly_salary"]).strip() != str(full["salary"]).strip():
        changed += (
            f"\n⚠️ Xodim oylikni <b>{esc(full.get('salary'))}</b> deb yozdi — profilda "
            f"<b>{esc(old_profile['monthly_salary'])}</b> qoldi."
        )
    text = f"🔄 <b>Xodim ma'lumotlarini yangiladi</b>{changed}\n" + staff_reg_text(full)
    for tid in await _hr_admin_ids():
        if full.get("photo_file_id"):
            try:
                await bot.send_photo(tid, full["photo_file_id"], caption=text)
                continue
            except Exception:
                pass
        await safe_send(bot, tid, text)
