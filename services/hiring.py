"""Arizadan ishga qabulgacha bo'lgan HR amallari — bot va Mini App uchun UMUMIY.

⏳ kutish · 📅 suhbatga chaqirish (+ keldi/kelmadi) · 💰 oylik kelishuvi ·
✅/🧪/🎓 qabul (va 🔄 boshidan qabul) · 📝 izoh · ⭐ saralash · 💬 nomzodga xabar ·
🔁 sinovni uzaytirish · ♻️ ishga qayta olish · 💰 oylik belgilash ·
📎 hujjat / rasmni o'z bot chatiga yuborish.

Holat o'zgarishlari atomik (WHERE status IN (...)) — botdagi tugma va ilova
tugmasi bir vaqtda bosilsa ham amal bir marta bajariladi, ikkinchisi
`ActionError("handled")` oladi. Matnlar botdagi bilan bir xil; foydalanuvchi
yozgan matnlar HTML uchun ekranlanadi.
"""
from datetime import date

from database import queries as q
from database.db import (
    ROLE_ACCOUNTANT, ROLE_ADMIN, ROLE_DIRECTOR, ROLE_EMPLOYEE, ROLE_HR, ROLE_MANAGER,
    ST_ACCEPTED, ST_INTERVIEW, ST_NEW, ST_REJECTED, ST_WAITING, application_status_label,
)
import keyboards as kb
from services.hr_panel import check_hr, probation_brief
from services.manager import ActionError
from utils import (
    add_days_iso, broadcast_request, close_request_notices, days_between_iso, esc,
    interview_attendance_label, interview_confirm_label, iso_to_display, parse_date_input,
    post_application_to_channel, post_interview_to_channel, safe_send, today_tk,
    update_application_channel, update_interview_channel,
)

# Qabul turlari (bot tugmalari va Mini App bilan bir xil)
ACCEPT_KINDS = {
    "hire":    {"emoji": "✅", "short": "Ishga qabul",  "noun": "ishga qabul"},
    "trial":   {"emoji": "🧪", "short": "Sinovga qabul", "noun": "sinov muddati"},
    "learner": {"emoji": "🎓", "short": "O'rganuvchi",   "noun": "o'rganuvchi"},
}
SHIFTS = kb.PROBATION_SHIFTS
TRIAL_DAYS = 15
MAX_PERIOD_DAYS = 365

# Qabul qilingan ariza «kutish» yoki «suhbat»ga tushib qolmasin (xodim ro'yxatda
# bo'la turib ariza boshqa holatni ko'rsatardi)
WAITABLE = (ST_NEW, ST_INTERVIEW, ST_REJECTED)
INVITABLE = (ST_NEW, ST_INTERVIEW, ST_WAITING, ST_REJECTED)
ACCEPTABLE = (ST_NEW, ST_INTERVIEW, ST_WAITING, ST_REJECTED)

SALARY_ROLES = (ROLE_HR, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_DIRECTOR)
DOCS_ROLES = (ROLE_HR, ROLE_ADMIN, ROLE_MANAGER, ROLE_DIRECTOR)

WAIT_TEXT = (
    "⏳ <b>Arizangiz kutuv ro'yxatiga qo'shildi</b>\n\n"
    "Sizni nomzodlar bazamizga qo'shib qo'ydik. Ayni paytda mos ish o'rni "
    "bo'lmasa-da, sizga mos vakansiya paydo bo'lishi bilanoq biz siz bilan "
    "bog'lanamiz.\n\n"
    "Iltimos, biroz kuting — e'tiboringiz uchun rahmat! 🙏"
)


def _name(user):
    return (user or {}).get("full_name") or "?"


def _text(value, field, max_len, required=True):
    value = (value or "").strip()
    if required and not value:
        raise ActionError("invalid", f"{field} — to'ldiring.")
    if len(value) > max_len:
        raise ActionError("invalid", f"{field} juda uzun (maks. {max_len} belgi).")
    return value


async def _app(aid):
    a = await q.get_application(aid)
    if not a:
        raise ActionError("not_found", "Ariza topilmadi.")
    return a


def _handled_app(a):
    return ActionError("handled", f"Bu ariza allaqachon ko'rib chiqilgan: "
                                  f"{application_status_label(a)}"[:200])


# ================= ⏳ KUTISH =================
async def wait_application(bot, user, actor_tg, aid):
    """Arizani «kutuvchilar bazasi»ga qo'shadi — nomzodga xabar boradi."""
    check_hr(user)
    a = await _app(aid)
    if a.get("status") == ST_WAITING:
        raise ActionError("handled", "Bu ariza allaqachon kutuv ro'yxatida.")
    if not await q.set_application_status_if(aid, ST_WAITING, user["id"], WAITABLE):
        raise _handled_app(await q.get_application(aid) or a)
    a = await q.get_application(aid)
    # Kanaldagi post statusi «⏳ Kutuvda» (panel OCHILMAYDI)
    await update_application_channel(bot, a)
    await q.add_log(actor_tg, _name(user), "ariza_kutish", f"Ariza #{aid}")
    delivered = False
    if a.get("applicant_tg"):
        delivered = await safe_send(bot, a["applicant_tg"], WAIT_TEXT)
    return {"id": aid, "status": ST_WAITING, "delivered": bool(delivered)}


# ================= 📅 SUHBAT =================
def _date_text(value):
    """Mini App `<input type=date>` (2026-12-10) → 10.12.2026; bot matni o'zgarmaydi."""
    value = (value or "").strip()
    try:
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    except ValueError:
        return value


async def invite_interview(bot, user, actor_tg, aid, date_text, time_text, location,
                           comment=None):
    """Suhbatga chaqirish: holat «suhbat», kanalga kartochka, nomzodga taklif
    (tasdiqlash / boshqa vaqt tugmalari bilan)."""
    check_hr(user)
    date_text = _text(_date_text(date_text), "Sana", 40)
    time_text = _text(time_text, "Vaqt", 20)
    location = _text(location, "Manzil", 300)
    comment = (comment or "").strip()[:1000] or "-"
    a = await _app(aid)
    if not await q.set_application_status_if(aid, ST_INTERVIEW, user["id"], INVITABLE):
        raise _handled_app(await q.get_application(aid) or a)
    iid = await q.add_interview(aid, date_text, time_text, location, comment,
                                created_by=user["id"])
    a = await q.get_application(aid)
    await update_application_channel(bot, a)   # «📅 Suhbatga chaqirilgan»
    await q.add_log(actor_tg, _name(user), "suhbat_belgilandi", f"Ariza #{aid}")
    channel = None
    int_channel = await q.get_setting("interview_channel")
    if int_channel:
        interview = await q.get_interview(iid)
        chat_id, msg_id = await post_interview_to_channel(bot, int_channel, interview, a)
        if msg_id:
            await q.set_interview_channel(iid, chat_id, msg_id)
            channel = "posted"
        else:
            channel = "failed"
    delivered = False
    if a.get("applicant_tg"):
        extra = f"\n💬 Izoh: {esc(comment)}" if comment != "-" else ""
        delivered = await safe_send(
            bot, a["applicant_tg"],
            f"📅 <b>Sizni suhbatga taklif qilamiz!</b>\n\n"
            f"💼 Vakansiya: {esc(a.get('vacancy_title') or '-')}\n"
            f"📆 Sana: {esc(date_text)}\n"
            f"🕐 Vaqt: {esc(time_text)}\n"
            f"📍 Manzil: {esc(location)}{extra}\n\n"
            f"Iltimos, tasdiqlang yoki boshqa vaqt taklif qiling:",
            reply_markup=kb.confirm_interview_kb(iid),
        )
    return {"id": aid, "interview_id": iid, "channel": channel, "delivered": bool(delivered)}


def interview_brief(i):
    if not i:
        return None
    return {
        "id": i["id"], "date": i.get("date"), "time": i.get("time"),
        "location": i.get("location"),
        "comment": None if (i.get("comment") or "-") == "-" else i.get("comment"),
        "answer": interview_confirm_label(i), "attendance": i.get("attendance") or None,
        "attendance_label": interview_attendance_label(i),
    }


async def mark_interview(bot, user, actor_tg, iid, attendance):
    """Suhbatga ✅ keldi / ❌ kelmadi — kanaldagi post ham yangilanadi."""
    check_hr(user)
    if attendance not in ("came", "absent"):
        raise ActionError("invalid", "Noma'lum holat.")
    i = await q.get_interview(iid)
    if not i:
        raise ActionError("not_found", "Suhbat topilmadi.")
    await q.set_interview_attendance(iid, attendance)
    await q.add_log(actor_tg, _name(user), "suhbat_kelish",
                    f"#{iid}: {'keldi' if attendance == 'came' else 'kelmadi'}")
    i = await q.get_interview(iid)
    a = await q.get_application(i["application_id"])
    if a:
        await update_interview_channel(bot, i, a)
    return interview_brief(i)


# ================= 💰 OYLIK KELISHUVI (HR ⇄ nomzod) =================
def salary_state(a):
    """Kelishuv holati: none / hr_offered (navbat nomzodda) / candidate_offered
    (navbat HR da) / agreed."""
    status = a.get("salary_status")
    if status == "agreed":
        return "agreed"
    if status == "pending":
        return "candidate_offered" if a.get("salary_offer_by") == "candidate" else "hr_offered"
    return "none"


async def offer_salary(bot, user, actor_tg, aid, amount):
    """HR nomzodga oylik taklif qiladi (yoki qarshi taklif) — nomzodga «✅ Tasdiqlash /
    ✏️ Boshqa summa» tugmalari boradi."""
    check_hr(user)
    amount = _text(amount, "Oylik summasi", 100)
    if not any(ch.isdigit() for ch in amount):
        raise ActionError("invalid", "Summani raqam bilan yozing (masalan: 4 500 000 so'm).")
    a = await _app(aid)
    await q.set_salary_offer(aid, amount, "hr")
    await q.add_log(actor_tg, _name(user), "oylik_taklif", f"Ariza #{aid}: {amount}")
    delivered = False
    if a.get("applicant_tg"):
        delivered = await safe_send(
            bot, a["applicant_tg"],
            "💰 <b>Oylik bo'yicha taklif</b>\n\n"
            f"Hurmatli {esc(a.get('full_name') or 'nomzod')}, HR bo'limi sizga "
            f"<b>{esc(amount)}</b> oylik taklif qilmoqda.\n\n"
            "Agar rozi bo'lsangiz «✅ Tasdiqlash», aks holda «✏️ Boshqa summa» "
            "tugmasi orqali o'zingiz xohlagan summani yuboring.",
            reply_markup=kb.candidate_salary_offer_kb(aid),
        )
    return {"id": aid, "amount": amount, "delivered": bool(delivered),
            "has_tg": bool(a.get("applicant_tg"))}


async def agree_salary(bot, user, actor_tg, aid):
    """HR nomzod taklif qilgan summaga rozi bo'ladi (atomik). Xodim profili bo'lsa —
    oylik darhol yoziladi."""
    check_hr(user)
    a = await _app(aid)
    amount = await q.agree_salary_if(aid)
    if amount is None:
        raise ActionError("handled", "Kelishiladigan taklif yo'q — oylik allaqachon "
                                     "kelishilgan yoki navbat nomzodda.")
    await q.add_log(actor_tg, _name(user), "oylik_kelishildi", f"Ariza #{aid}: {amount}")
    if await q.get_employee_profile(a["user_id"]):
        await q.update_monthly_salary(a["user_id"], amount)
    if a.get("applicant_tg"):
        await safe_send(bot, a["applicant_tg"],
                        f"✅ HR bo'limi siz taklif qilgan oylikni tasdiqladi: "
                        f"<b>{esc(amount)}</b>.")
    return {"id": aid, "amount": amount}


# ================= 📝 IZOH · ⭐ SARALASH · 💬 XABAR =================
async def set_comment(user, actor_tg, aid, text):
    check_hr(user)
    text = _text(text, "Izoh", 2000)
    await _app(aid)
    await q.set_application_comment(aid, text)
    await q.add_log(actor_tg, _name(user), "ariza_izoh", f"Ariza #{aid}")
    return {"id": aid, "hr_comment": text}


async def toggle_favorite(user, aid):
    check_hr(user)
    await _app(aid)
    return {"id": aid, "favorite": bool(await q.toggle_favorite(aid))}


async def message_candidate(bot, user, actor_tg, aid, text):
    check_hr(user)
    text = _text(text, "Xabar", 3500)
    a = await _app(aid)
    if not a.get("applicant_tg"):
        raise ActionError("invalid", "Nomzodning Telegram hisobi topilmadi.")
    ok = await safe_send(bot, a["applicant_tg"],
                         f"✉️ <b>Gulnora Farm HR xabari</b> (ariza #{aid}):\n\n{esc(text)}")
    await q.add_log(actor_tg, _name(user), "nomzodga_xabar", f"#{aid}")
    if not ok:
        raise ActionError("invalid", "Yuborib bo'lmadi (nomzod botni bloklagan bo'lishi mumkin).")
    return {"id": aid, "delivered": True}


# ================= ✅ QABUL (ishga / sinov / o'rganuvchi) =================
def parse_start_date(value):
    """«2026-12-10» (ilova), «10.12.2026», «bugun», «ertaga» → ISO yoki None."""
    value = (value or "").strip()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    parsed = parse_date_input(value)
    return parsed[0] if parsed else None


def parse_shift(value):
    """Smena: indeks (0..2) yoki aynan matn → matn; noto'g'ri bo'lsa None."""
    if isinstance(value, int) and not isinstance(value, bool):
        return SHIFTS[value] if 0 <= value < len(SHIFTS) else None
    value = (value or "").strip() if isinstance(value, str) else ""
    if value.isdigit():
        return parse_shift(int(value))
    return value if value in SHIFTS else None


def accept_options(a):
    return {
        "kinds": [{"key": k, "label": f"{m['emoji']} {m['short']}"} for k, m in ACCEPT_KINDS.items()],
        "shifts": list(SHIFTS), "branch_id": a.get("branch_id"), "trial_days": TRIAL_DAYS,
    }


async def accept_application(bot, user, actor_tg, aid, kind, branch_id=None, start_date=None,
                             shift=None, days=None, reaccept=False):
    """Arizani qabul qiladi. kind: hire (doimiy) / trial (sinov, 15 kun) / learner
    (o'rganuvchi, `days` kun). `reaccept=True` — «🔄 Boshidan qabul qilish».

    Bazadagi barcha yozuvlar `q.accept_application_tx` da BITTA tranzaksiyada.
    Keyin: filial rahbariga xabar («✅ Ishga keldi?» so'rovi yoki «kutib oling»),
    maxfiy kanal, nomzodlar kanalidagi post, nomzodga tabrik.
    Natija — HR ga ko'rsatiladigan ma'lumotlar (`accept_summary_html`)."""
    from handlers.hr import ROLE_LABELS, role_from_position
    check_hr(user)
    meta = ACCEPT_KINDS.get(kind)
    if not meta:
        raise ActionError("invalid", "Noma'lum qabul turi.")
    start_iso = parse_start_date(start_date)
    if not start_iso:
        raise ActionError("invalid", "Ishga chiqish sanasini kiriting (masalan: 15.07.2026).")
    shift_text = parse_shift(shift)
    if not shift_text:
        raise ActionError("invalid", "Smenani tanlang.")
    period_days = None
    if kind == "learner":
        try:
            period_days = int(days)
        except (TypeError, ValueError):
            period_days = 0
        if not 1 <= period_days <= MAX_PERIOD_DAYS:
            raise ActionError("invalid", "O'rganish muddati 1 dan 365 kungacha bo'lsin.")
    elif kind == "trial":
        period_days = TRIAL_DAYS
    a = await _app(aid)
    if a.get("status") == ST_ACCEPTED and not reaccept:
        raise ActionError("handled", f"Bu ariza allaqachon qabul qilingan — "
                                     f"{a.get('handled_by_name') or 'boshqa HR'}."[:200])
    if reaccept and a.get("status") != ST_ACCEPTED:
        raise ActionError("handled", "Ariza holati o'zgargan (hozir qabul qilingan emas) — "
                                     "arizani qaytadan ochib ko'ring.")
    if branch_id:
        branch = await q.get_branch(int(branch_id))
        if not branch:
            raise ActionError("invalid", "Filial topilmadi.")
        branch_id = branch["id"]
    else:
        branch_id = a.get("branch_id")
        branch = await q.get_branch(branch_id) if branch_id else None
    branch_name = branch["name"] if branch else "—"
    new_role = role_from_position(a.get("position") or a.get("vacancy_title"))
    manager_ids = await q.branch_manager_tg_ids(branch_id)
    end_iso = add_days_iso(start_iso, period_days - 1) if period_days else None

    res = await q.accept_application_tx(
        aid, user["id"], kind, new_role, branch_id,
        start_iso=start_iso, end_iso=end_iso, days=period_days, shift=shift_text,
        # Sinov / o'rganuvchi + filialda rahbar bor — xodim rahbar «✅ Ishga keldi»
        # ni bosgach ro'yxatga qo'shiladi (ishga chiqmagan xodim tushmasin).
        want_defer=bool(manager_ids), reaccept=reaccept,
    )
    if res is None:
        if reaccept:
            raise ActionError("handled", "Ariza holati o'zgargan (hozir qabul qilingan emas) — "
                                         "arizani qaytadan ochib ko'ring.")
        fresh = await q.get_application(aid) or a
        raise ActionError("handled", f"Bu ariza allaqachon qabul qilingan — "
                                     f"{fresh.get('handled_by_name') or 'boshqa HR'}."[:200])
    pid, defer = res["pid"], res["defer"]
    agreed_salary = res["agreed_salary"]
    in_list_before = res["in_list"]
    for old_pid in res["old_pids"]:      # boshidan qabul — eski «Ishga keldi?» so'rovlari
        await close_request_notices(bot, "prob_arrival", old_pid)
    a = await q.get_application(aid) or a
    await q.add_log(actor_tg, _name(user), "ariza_qayta_qabul" if reaccept else "ariza_qabul",
                    f"Ariza #{aid} · {kind}" + (f" · muddat #{pid}" if pid else ""))

    full_name = esc(a.get("full_name") or "-")
    position = esc(a.get("position") or a.get("vacancy_title") or "-")
    phone = esc(a.get("phone") or "-")
    b_name = esc(branch_name)
    start_disp = iso_to_display(start_iso)
    end_disp = iso_to_display(end_iso) if end_iso else None
    noun_cap = meta["noun"].capitalize()
    period_info = f"🏁 {noun_cap} tugashi: {end_disp} ({period_days} kun)\n" if end_iso else ""

    # ---- Filial rahbariga ----
    manager_unreached = False
    if defer:
        mgr_text = (
            f"{meta['emoji']} <b>Yangi {meta['noun']} xodimi — tasdiqlang</b>\n\n"
            f"👤 <b>{full_name}</b>\n"
            f"💼 Lavozim: {position}\n"
            f"🏢 Filial: {b_name}\n"
            f"📅 Ishga chiqishi kerak: <b>{start_disp}</b>\n"
            f"{period_info}"
            f"📱 Telefon: {phone}\n\n"
            "Xodim ishga <b>keldimi</b>? Kelgan bo'lsa «✅ Ishga keldi» ni bosing — "
            "shundagina u xodimlar ro'yxatiga qo'shiladi. Kelmagan bo'lsa "
            "«❌ Kelmadi» ni bosing."
        )
        sent = await broadcast_request(bot, "prob_arrival", pid, manager_ids, mgr_text,
                                       reply_markup=kb.probation_arrival_kb(pid))
        # Rahbarga yetib bormadi (bloklagan / ishga tushirmagan) — HR o'zi tasdiqlaydi
        manager_unreached = not sent
    else:
        title = (f"🔄 <b>Xodim ma'lumoti yangilandi ({meta['noun']})</b>"
                 if in_list_before else f"{meta['emoji']} <b>Yangi xodim ({meta['noun']})</b>")
        mgr_text = (
            f"{title}\n\n"
            f"👤 <b>{full_name}</b>\n"
            f"💼 Lavozim: {position}\n"
            f"🏢 Filial: {b_name}\n"
            f"📅 Ishga chiqadi: <b>{start_disp}</b>\n"
            f"{period_info}"
            f"📱 Telefon: {phone}"
            + ("" if in_list_before else "\n\nIltimos, shu kuni xodimni kutib oling.")
        )
        for tid in manager_ids:
            await safe_send(bot, tid, mgr_text)

    # ---- Maxfiy kanal (boshidan qabulda qayta joylanmaydi — dublikat bo'lmasin) ----
    channel_failed = False
    secret_channel = await q.get_setting("secret_channel")
    if secret_channel and not reaccept:
        period_hdr = (f"\n{meta['emoji']} {noun_cap}: <b>{start_disp} — {end_disp}</b>"
                      if end_iso else "")
        posted = await post_application_to_channel(
            bot, secret_channel, a,
            header=(
                f"{meta['emoji']} <b>Qabul qilingan ariza — {meta['noun']}</b>\n"
                f"👔 Qabul qildi: {esc(_name(user))}\n"
                f"🏢 Filial: {b_name}\n"
                f"🎯 Rol: {ROLE_LABELS.get(new_role, new_role)}"
                f"{period_hdr}"
            ),
        )
        channel_failed = not posted

    # Nomzodlar kanalidagi post: «✅ Ishga qabul qilingan» / «🧪 Sinovda» / «🎓 O'rganuvchi»
    await update_application_channel(bot, a)

    # ---- Nomzodga ----
    if a.get("applicant_tg"):
        period_cand = (f"{meta['emoji']} {noun_cap}: {period_days} kun "
                       f"({start_disp} — {end_disp})\n" if end_iso else "")
        salary_cand = f"💰 Oylik: <b>{esc(agreed_salary)}</b>\n" if agreed_salary else ""
        vacancy = esc(a.get("vacancy_title") or "-")
        if in_list_before:
            await safe_send(
                bot, a["applicant_tg"],
                "ℹ️ <b>Ma'lumotlaringiz yangilandi</b>\n\n"
                f"Maqom: <b>{meta['noun']}</b>\n"
                f"🏢 Filial: <b>{b_name}</b>\n"
                f"{period_cand}{salary_cand}"
                "Menyuni yangilash uchun /start bosing.",
                reply_markup=kb.main_menu(new_role),
            )
        elif defer:
            # Rol/panel hali ochilmaydi — rahbar ishga kelganini tasdiqlagach ochiladi
            await safe_send(
                bot, a["applicant_tg"],
                f"🎉 <b>Tabriklaymiz!</b>\n\n"
                f"«{vacancy}» bo'yicha arizangiz ma'qullandi va siz "
                f"<b>{meta['noun']}</b>ga qabul qilindingiz!\n"
                f"🏢 Filial: <b>{b_name}</b>\n"
                f"📅 Ishga chiqasiz: <b>{start_disp}</b>\n"
                f"{period_cand}{salary_cand}"
                "\nIltimos, belgilangan kuni filialga boring. Filial rahbari "
                "kelganingizni tasdiqlagach, sizga <b>panel ochiladi</b> va "
                "xabar beriladi. 🌿",
            )
        else:
            await safe_send(
                bot, a["applicant_tg"],
                f"🎉 <b>Tabriklaymiz!</b>\n\n"
                f"«{vacancy}» bo'yicha arizangiz ma'qullandi va siz "
                f"<b>{meta['noun']}</b>ga qabul qilindingiz!\n"
                f"🏢 Filial: <b>{b_name}</b>\n"
                f"📅 Ishga chiqasiz: <b>{start_disp}</b>\n"
                f"{period_cand}{salary_cand}"
                f"Sizga <b>{ROLE_LABELS.get(new_role, new_role)}</b> paneli ochildi.\n"
                f"Yangilangan menyuni ko'rish uchun /start bosing.",
                reply_markup=kb.main_menu(new_role),
            )

    return {
        "id": aid, "kind": kind, "kind_label": f"{meta['emoji']} {meta['short']}",
        "noun": meta["noun"], "emoji": meta["emoji"], "reaccept": bool(reaccept),
        "full_name": a.get("full_name"), "pid": pid, "defer": bool(defer),
        "in_list": bool(in_list_before), "role": new_role,
        "role_label": ROLE_LABELS.get(new_role, new_role), "branch": branch_name,
        "start_date": start_disp, "end_date": end_disp, "days": period_days,
        "shift": shift_text, "salary": agreed_salary,
        "manager_unreached": manager_unreached,
        "no_manager": not manager_ids, "channel_failed": channel_failed,
    }


def accept_summary_html(res):
    """Botda HR ga ko'rsatiladigan natija matni (oldingi matn bilan bir xil)."""
    period_line = ""
    if res.get("end_date"):
        period_line = (f"\n{res['emoji']} {res['noun'].capitalize()}: "
                       f"<b>{res['start_date']} — {res['end_date']}</b> ({res['days']} kun)")
    salary_line = f"\n💰 Oylik: <b>{esc(res['salary'])}</b>" if res.get("salary") else ""
    if res["defer"]:
        state_line = (
            "\n\n⏳ Xodim <b>hali ro'yxatga qo'shilmadi</b> — filial rahbari «✅ Ishga "
            "keldi» ni bosgach xodimlar ro'yxatiga qo'shiladi. Rahbar javob bermasa: "
            "«🧪 Sinov muddati» → «⏳ Ishga kelishi kutilmoqda» dan o'zingiz "
            "tasdiqlay olasiz."
        )
    elif res["in_list"]:
        state_line = "\n\n✅ Xodim ro'yxatda edi — ma'lumotlari yangilandi."
    else:
        state_line = "\n\n✅ Xodim <b>xodimlar ro'yxatiga qo'shildi</b>."
    head = "🔄 Boshidan qabul: " if res["reaccept"] else ""
    return (
        f"{head}{res['emoji']} Ariza #{res['id']} — <b>{res['noun']}</b>ga qabul qilindi.\n"
        f"🎯 Rol: <b>{res['role_label']}</b>\n"
        f"🏢 Filial: <b>{esc(res['branch'])}</b>"
        f"{period_line}{salary_line}{state_line}"
    )


# ================= 🔁 SINOVNI UZAYTIRISH =================
async def extend_probation(bot, user, actor_tg, pid, days):
    """Sinov / o'rganish muddatini N kunga uzaytiradi (tugash sanasidan yoki
    muddat o'tib ketgan bo'lsa — bugundan). Xodimga xabar boradi."""
    check_hr(user)
    try:
        n = int(days)
    except (TypeError, ValueError):
        n = 0
    if not 1 <= n <= MAX_PERIOD_DAYS:
        raise ActionError("invalid", "1 dan 365 gacha son kiriting (masalan: 7).")
    p = await q.get_probation(pid)
    if not p:
        raise ActionError("not_found", "Yozuv topilmadi.")
    if p.get("status") not in ("active", "finished"):
        raise ActionError("handled", "Bu yozuv uchun amal endi mavjud emas.")
    yesterday = add_days_iso(today_tk().isoformat(), -1)
    base = max(p.get("end_date") or yesterday, yesterday)
    new_end = add_days_iso(base, n)
    try:
        new_days = days_between_iso(p.get("start_date"), new_end) + 1
    except Exception:
        new_days = (p.get("days") or TRIAL_DAYS) + n
    if not await q.probation_extend(pid, new_end, new_days, user["id"]):
        raise ActionError("handled", "Bu yozuv endi uzaytirib bo'lmaydigan holatda.")
    await q.add_log(actor_tg, _name(user), "sinov_uzaytirildi",
                    f"muddat #{pid} · +{n} kun · {new_end}")
    p = await q.get_probation(pid)
    noun = "O'rganish" if p.get("kind") == "learner" else "Sinov"
    if p.get("employee_tg"):
        await safe_send(bot, p["employee_tg"],
                        f"ℹ️ <b>{noun} muddatingiz uzaytirildi</b>\n\n"
                        f"🏁 Yangi tugash sanasi: <b>{iso_to_display(new_end)}</b>")
    return {"id": pid, "added": n, "end_date": iso_to_display(new_end), "probation": p,
            "brief": probation_brief(p)}


# ================= ♻️ ISHGA QAYTA OLISH =================
async def rehire(bot, user, actor_tg, did, branch_id, salary):
    """Ishdan bo'shagan xodimni qayta oladi: rol + filial tiklanadi, profil yangi
    maosh bilan qayta yaratiladi, arxivdan chiqadi. Atomik (bir marta)."""
    check_hr(user)
    salary = _text(salary, "Yangi maosh", 100)
    rec = await q.get_dismissed_record(did)
    if not rec:
        raise ActionError("not_found", "Yozuv topilmadi.")
    if rec.get("rehired"):
        raise ActionError("handled", "Bu xodim allaqachon ishga qaytarilgan.")
    branch = await q.get_branch(int(branch_id)) if branch_id else None
    if not branch:
        raise ActionError("invalid", "Filialni tanlang.")
    if not await q.claim_dismissed_rehire(did):
        raise ActionError("handled", "Bu xodim allaqachon ishga qaytarilgan.")
    prof = rec.get("profile") or {}
    role = rec.get("role") or prof.get("role") or ROLE_EMPLOYEE
    uid = rec.get("user_id")
    bid = branch["id"]
    try:
        if rec.get("tg_id"):
            await q.set_role(rec["tg_id"], role, branch_id=bid)
        await q.upsert_employee_profile(
            uid, prof.get("application_id"), role, prof.get("position"),
            branch_id=bid, monthly_salary=salary,
            birth_date=prof.get("birth_date"), address=prof.get("address"),
            work_hours=prof.get("work_hours"), rest_day=prof.get("rest_day"),
            photo_file_id=prof.get("photo_file_id"), extra_info=prof.get("extra_info"),
            since=prof.get("since"), education=prof.get("education"),
            shift=prof.get("shift"), parent_phone=prof.get("parent_phone"),
            passport_front=prof.get("passport_front"),
            passport_back=prof.get("passport_back"),
            diploma_file=prof.get("diploma_file"),
        )
    except Exception:
        await q.release_dismissed_rehire(did)
        raise
    await q.add_hr_event("hired", user_id=uid, full_name=rec.get("full_name"), branch_id=bid,
                         details="Ishga qayta olindi", created_by=user["id"])
    await q.add_log(actor_tg, _name(user), "ishga_qayta_oldi",
                    f"{rec.get('full_name')} · {branch['name']} · {salary}")
    if rec.get("tg_id"):
        await safe_send(
            bot, rec["tg_id"],
            "🎉 <b>Xush kelibsiz!</b>\n\n"
            "Siz Gulnora Farm jamoasiga <b>qayta qabul qilindingiz</b>.\n"
            f"🏢 Filial: <b>{esc(branch['name'])}</b>\n"
            f"💰 Maosh: <b>{esc(salary)}</b>\n\n"
            "Menyuni yangilash uchun /start bosing.",
            reply_markup=kb.main_menu(role),
        )
    return {"id": did, "user_id": uid, "full_name": rec.get("full_name"),
            "branch": branch["name"], "position": prof.get("position"), "salary": salary}


# ================= 💰 OYLIK BELGILASH (HR / Moliya) =================
async def set_monthly_salary(bot, user, actor_tg, uid, value, action="set"):
    """Xodim oyligini yozadi va xodimga xabar beradi. action: set / raise (log uchun)."""
    if not user or user.get("role") not in SALARY_ROLES:
        raise ActionError("forbidden", "⛔ Oylikni faqat HR yoki moliya bo'limi belgilaydi.")
    value = _text(value, "Oylik", 100)
    if not any(ch.isdigit() for ch in value):
        raise ActionError("invalid", "Oylikni raqam bilan yozing (masalan: 5 000 000).")
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    await q.update_monthly_salary(uid, value)
    await q.add_log(actor_tg, _name(user),
                    "oylik_oshirdi" if action == "raise" else "oylik_belgiladi",
                    f"user#{uid} -> {value}")
    if profile.get("tg_id"):
        await safe_send(bot, profile["tg_id"],
                        f"💰 Sizning oyligingiz yangilandi: <b>{esc(value)}</b>")
    return {"user_id": uid, "monthly_salary": value}


# ================= 📎 HUJJAT / RASMNI BOT CHATIGA YUBORISH =================
async def _send_file(bot, chat_id, file_id, caption):
    """file_id rasm yoki hujjat bo'lishi mumkin — avval rasm, bo'lmasa hujjat."""
    if not file_id:
        return False
    try:
        await bot.send_photo(chat_id, file_id, caption=caption)
        return True
    except Exception:
        pass
    try:
        await bot.send_document(chat_id, file_id, caption=caption)
        return True
    except Exception:
        return False


async def _docs_access(user, profile):
    """Pasport/diplom maxfiy: HR, admin, direktor (admin kabi — barcha filiallar,
    `director.branch_scope`), rahbar (faqat o'z filiali)."""
    role = (user or {}).get("role")
    if role not in DOCS_ROLES:
        raise ActionError("forbidden", "⛔ Ruxsat yo'q.")
    if role == ROLE_MANAGER:
        from services.manager import manager_branch_id
        if profile.get("branch_id") != await manager_branch_id(user):
            raise ActionError("forbidden", "⛔ Bu xodim sizning filialingizga tegishli emas.")
    elif role == ROLE_DIRECTOR:
        from services.director import branch_scope
        scope = await branch_scope(user)
        if scope is not None and profile.get("branch_id") != scope:
            raise ActionError("forbidden", "⛔ Bu xodim sizning filialingizga tegishli emas.")


async def send_employee_documents(bot, user, chat_id, uid):
    """«🪪 Hujjatlar» — pasport/ID oldi-orqa va diplomni so'ragan odamning bot
    chatiga yuboradi (Mini App'ga fayl berilmaydi — maxfiy)."""
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    await _docs_access(user, profile)
    files = [(profile.get("passport_front"), "🪪 Pasport / ID karta — oldi tomoni"),
             (profile.get("passport_back"), "🪪 Pasport / ID karta — orqa tomoni"),
             (profile.get("diploma_file"), "🎓 Diplom")]
    if not any(f for f, _ in files):
        raise ActionError("invalid", "Bu xodimda saqlangan hujjat yo'q.")
    await safe_send(bot, chat_id,
                    f"🪪 <b>{esc(profile.get('full_name') or 'Xodim')}</b> — hujjatlari (maxfiy):")
    sent = 0
    for file_id, caption in files:
        if not file_id:
            continue
        if await _send_file(bot, chat_id, file_id, caption):
            sent += 1
        else:
            await safe_send(bot, chat_id, f"⚠️ {caption} — faylni ko'rsatib bo'lmadi (eskirgan).")
    return {"sent": sent}


async def send_staff_reg_documents(bot, user, chat_id, rid):
    """Xodim so'rovidagi maxfiy ID/pasport va diplom fayllari — HR chatiga."""
    check_hr(user)
    reg = await q.get_staff_reg(rid)
    if not reg:
        raise ActionError("not_found", "So'rov topilmadi.")
    name = esc(reg.get("full_name") or f"So'rov #{rid}")
    files = ((reg.get("passport_front"), f"🪪 {name} — pasport/ID old tomoni"),
             (reg.get("passport_back"), f"🪪 {name} — pasport/ID orqa tomoni"),
             (reg.get("diploma_file"), f"🎓 {name} — diplom"))
    sent = 0
    for file_id, caption in files:
        if await _send_file(bot, chat_id, file_id, caption):
            sent += 1
    if not sent:
        raise ActionError("invalid", "Bu arizaga hujjat biriktirilmagan.")
    return {"sent": sent}


async def send_application_card(bot, user, chat_id, aid):
    """Ariza kartochkasi (rasm + to'liq ma'lumot + botdagi amal tugmalari) va
    rezyume faylini HR ning bot chatiga yuboradi."""
    from utils import send_application_card as send_card, send_application_resume
    check_hr(user)
    a = await _app(aid)
    accepted = a.get("status") == ST_ACCEPTED
    msg = await send_card(bot, chat_id, a, reply_markup=kb.application_actions_kb(
        aid, favorite=bool(a.get("favorite")), accepted=accepted))
    if not msg:
        raise ActionError("invalid", "Botga yuborib bo'lmadi — botni ishga tushirganingizni "
                                     "(/start) tekshiring.")
    resume = await send_application_resume(bot, chat_id, a)
    return {"id": aid, "resume": bool(resume)}


async def send_tech_media(bot, user, chat_id, tid):
    """Texnik topshiriq: rahbar yuborgan asl xabar (rasm/video) va texnik
    biriktirgan natija rasmi — so'ragan odamning bot chatiga."""
    from database.db import ROLE_TECH
    from utils import send_tech_result_media
    task = await q.get_tech_task(tid)
    if not task or not user:
        raise ActionError("not_found", "Topshiriq topilmadi.")
    role = user.get("role")
    allowed = (role in (ROLE_ADMIN, ROLE_HR)
               or task.get("manager_user_id") == user["id"]
               or (role == ROLE_TECH and (task.get("status") == "assigned"
                                          or task.get("tech_user_id") == user["id"])))
    if not allowed:
        raise ActionError("not_found", "Topshiriq topilmadi.")
    sent = 0
    if task.get("src_chat_id") and task.get("src_message_id"):
        try:
            await bot.copy_message(chat_id=chat_id, from_chat_id=task["src_chat_id"],
                                   message_id=task["src_message_id"])
            sent += 1
        except Exception:
            pass
    if task.get("result_file_id"):
        if await send_tech_result_media(bot, chat_id, task,
                                        caption=f"📸 #{tid} — bajarilgan ish natijasi"):
            sent += 1
    if not sent:
        raise ActionError("invalid", "Bu topshiriqda rasm/video yo'q yoki uni yuborib bo'lmadi.")
    return {"id": tid, "sent": sent}
