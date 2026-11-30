"""HR panel handlerlari."""
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.fsm.context import FSMContext

from database import queries as q
from database.db import (
    ROLE_HR, ROLE_ADMIN, ROLE_MANAGER, ROLE_EMPLOYEE, ROLE_PHARMACIST,
    ROLE_DIRECTOR, ROLE_ACCOUNTANT, ROLE_CANDIDATE, ROLE_IT, ROLE_TECH,
    ST_NEW, ST_INTERVIEW, ST_ACCEPTED, ST_REJECTED, ST_WAITING,
    application_status_label,
)
from states import (
    VacancyForm, InterviewForm, CommentForm, RejectForm, Broadcast, SearchForm,
    SalaryForm, FineForm, ApplicationFilterForm, CandidateMessageForm,
    ProbationForm, TerminationRejectForm, SalaryNegoForm, EmployeeSearchForm,
    RejectTemplateForm, DismissedForm, ProbationExtendForm,
)
import keyboards as kb
from utils import parse_money, fmt_money
from utils import (
    vacancy_text, safe_send, broadcast, employee_profile_text,
    send_employee_profile,
    fine_text, manager_request_text, send_application_resume,
    post_application_to_channel, post_vacancy_to_channel, parse_date_input, add_days_iso,
    iso_to_display, probation_text, update_application_channel, send_application_card,
    close_request_notices, post_interview_to_channel, update_interview_channel,
    interview_confirm_label, interview_attendance_label,
    effective_reject_template, broadcast_trust, broadcast_request,
    staff_reg_text, tech_task_text, post_open_tech_task_to_channel,
    handled_by_text, handled_alert_text, employee_state, probation_bucket,
    probation_state_label, PROBATION_SOON_DAYS, today_tk, days_between_iso,
)
from services import export

router = Router()


async def is_staff(tg_id):
    u = await q.get_user(tg_id)
    return u and u["role"] in (ROLE_HR, ROLE_ADMIN)


async def actor(tg_id):
    return await q.get_user(tg_id)


def role_from_position(position):
    p = (position or "").lower()
    if "filial rahbari" in p:
        return ROLE_MANAGER
    if "farm" in p:
        return ROLE_PHARMACIST
    if "direktor" in p or "director" in p:
        return ROLE_DIRECTOR
    if "buxgalter" in p or "bugalter" in p or "hisobchi" in p:
        return ROLE_ACCOUNTANT
    if "texnik" in p or "tehnik" in p or "montyor" in p or "montaj" in p:
        return ROLE_TECH
    return ROLE_EMPLOYEE


ROLE_LABELS = {
    ROLE_MANAGER: "Filial rahbari",
    ROLE_PHARMACIST: "Farmatsevt",
    ROLE_DIRECTOR: "Direktor",
    ROLE_ACCOUNTANT: "Moliya bo'limi",
    ROLE_EMPLOYEE: "Xodim",
}

STATUS_TITLES = {
    ST_NEW: "🆕 Yangi arizalar",
    ST_INTERVIEW: "📅 Suhbat bosqichi",
    ST_ACCEPTED: "✅ Qabul qilinganlar",
    ST_REJECTED: "❌ Rad etilganlar",
    ST_WAITING: "⏳ Kutuvdagilar",
}

FILTER_LABELS = {
    "position": "lavozim",
    "city": "shahar/viloyat",
    "district": "tuman",
}


async def send_application_results(message, apps, title):
    if not apps:
        await message.answer(f"{title}\n\nHech narsa topilmadi.")
        return
    await message.answer(
        f"{title}\n\n📋 Topildi: <b>{len(apps)}</b> ta\n"
        "Batafsil ko'rish uchun arizani tanlang:",
        reply_markup=kb.applications_list_kb(apps, prefix="appview"),
    )


# ---------------- PANELGA KIRISH ----------------
@router.message(F.text == "👨‍💼 HR panel")
async def hr_panel(message: Message):
    if not await is_staff(message.from_user.id):
        await message.answer("⛔ Sizda ruxsat yo'q.")
        return
    await message.answer(
        "👨‍💼 <b>HR panel</b>\nKerakli bo'limni tanlang:",
        reply_markup=kb.hr_menu(),
    )


# ---------------- BO'LIMLAR (SUBMENU) ----------------
@router.message(F.text == kb.HR_SEC_REQUESTS)
async def hr_section_requests(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "📨 <b>So'rovlar</b>\nKerakli so'rov turini tanlang:",
        reply_markup=kb.hr_requests_menu(),
    )


@router.message(F.text == kb.HR_SEC_APPS)
async def hr_section_apps(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "📋 <b>Arizalar / nomzodlar</b>\nBo'limni tanlang:",
        reply_markup=kb.hr_applications_menu(),
    )


@router.message(F.text == kb.HR_SEC_MANAGE)
async def hr_section_manage(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "🛠 <b>Xodimlarni boshqarish</b>\nAmalni tanlang:",
        reply_markup=kb.hr_manage_menu(),
    )


@router.message(F.text == kb.HR_SEC_ATT)
async def hr_section_attendance(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "🛌 <b>Dam olish / sinov</b>\nBo'limni tanlang:",
        reply_markup=kb.hr_attendance_menu(),
    )


@router.message(F.text == kb.HR_SEC_ADVANCE)
async def hr_section_advance(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "💵 <b>Avans / maosh</b>\nBo'limni tanlang:",
        reply_markup=kb.hr_advance_menu(),
    )


@router.message(F.text == kb.HR_SEC_BROADCAST)
async def hr_section_broadcast(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "📢 <b>Xabarnomalar</b>\nBo'limni tanlang:",
        reply_markup=kb.hr_broadcast_menu(),
    )


# ---------------- DASHBOARD ----------------
@router.message(F.text == "📊 Dashboard")
async def hr_dashboard(message: Message):
    if not await is_staff(message.from_user.id):
        return
    s = await q.stats_counts()
    uniform = await q.uniform_stats()
    branches = await q.stats_by_branch()
    vacs = await q.stats_by_vacancy()
    text = (
        "📊 <b>HR Dashboard</b>\n"
        "━━━━━━━━━━━━━\n"
        "<b>📥 Arizalar oqimi</b>\n"
        f"   • Bugun: <b>{s['today']}</b>  ·  Hafta: <b>{s['week']}</b>  ·  Oy: <b>{s['month']}</b>\n"
        "━━━━━━━━━━━━━\n"
        "<b>📂 Status bo'yicha</b>\n"
        f"   • 🆕 Yangi: <b>{s['new']}</b>\n"
        f"   • 📅 Suhbatga chaqirilgan: <b>{s['interview']}</b>\n"
        f"   • ✅ Ishga qabul qilingan: <b>{s['accepted']}</b>\n"
        f"   • ❌ Rad etilgan: <b>{s['rejected']}</b>\n"
        f"   • 📋 Jami: <b>{s['total']}</b>\n"
        "━━━━━━━━━━━━━\n"
        "<b>👕 Forma holati</b>\n"
        f"   • ✅ Bor: <b>{uniform.get('has_uniform') or 0}</b>  ·  "
        f"❌ Yo'q: <b>{uniform.get('no_uniform') or 0}</b>  ·  "
        f"➖ Noma'lum: <b>{uniform.get('unknown') or 0}</b>\n"
    )
    if branches:
        text += "━━━━━━━━━━━━━\n<b>🏢 Filiallar bo'yicha</b>\n"
        for b in branches:
            text += f"   • {b['name'] or 'Nomsiz'}: <b>{b['cnt']}</b>\n"
    if vacs:
        text += "━━━━━━━━━━━━━\n<b>💼 Vakansiyalar bo'yicha</b>\n"
        for v in vacs[:10]:
            text += f"   • {v['name'] or 'Nomsiz'}: <b>{v['cnt']}</b>\n"
    await message.answer(text)


# ---------------- ARIZALAR ----------------
@router.message(F.text == "📥 Arizalar")
async def hr_applications(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "📥 <b>Arizalar markazi</b>\n\n"
        "Statuslar bo'yicha tez ko'ring, Kanban orqali umumiy holatni kuzating "
        "yoki keng filterdan foydalaning.",
        reply_markup=kb.applications_filter_kb(),
    )
    # Qabul qilingan, lekin xodim ro'yxatga tushmay qolgan arizalar (xatolik)
    missing = await q.list_accepted_apps_missing_profile(limit=30)
    if missing:
        await message.answer(
            f"⚠️ <b>Qabul qilingan, lekin xodimlar ro'yxatida yo'q</b> — "
            f"{len(missing)} ta\n"
            "Arizani oching va «🔄 Boshidan qabul qilish» ni bosing — xodim "
            "ro'yxatga qo'shiladi.",
            reply_markup=kb.applications_list_kb(missing, prefix="appview"),
        )


@router.callback_query(F.data.startswith("apps:"))
async def apps_filter(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    key = call.data.split(":")[1]
    if key == "kanban":
        counts = await q.application_status_counts()
        text = (
            "🧭 <b>Arizalar Kanban</b>\n\n"
            f"🆕 Yangi: <b>{counts.get(ST_NEW, 0)}</b>\n"
            f"📅 Suhbat: <b>{counts.get(ST_INTERVIEW, 0)}</b>\n"
            f"✅ Qabul: <b>{counts.get(ST_ACCEPTED, 0)}</b>\n"
            f"❌ Rad: <b>{counts.get(ST_REJECTED, 0)}</b>\n\n"
            "Kerakli ustunni oching:"
        )
        await call.message.answer(text, reply_markup=kb.kanban_kb())
        await call.answer()
        return
    if key == "filter":
        branches = await q.list_branches()
        await call.message.answer(
            "🔎 <b>Keng filter</b>\n\n"
            "Arizalarni status, filial, forma, lavozim, shahar yoki tuman bo'yicha ajrating.",
            reply_markup=kb.application_advanced_filter_kb(branches),
        )
        await call.answer()
        return
    status = None if key == "all" else key
    apps = await q.list_applications(status=status, limit=30)
    await call.answer()
    title = "📋 <b>Barcha arizalar</b>" if key == "all" else f"{STATUS_TITLES.get(status, status)}"
    await send_application_results(call.message, apps, title)


@router.callback_query(F.data.startswith("fltstatus:"))
async def app_filter_status(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    status = call.data.split(":")[1]
    apps = await q.filter_applications({"status": status})
    await send_application_results(call.message, apps, f"🔎 <b>Filter:</b> {STATUS_TITLES.get(status, status)}")
    await call.answer()


@router.callback_query(F.data.startswith("fltuniform:"))
async def app_filter_uniform(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    status = call.data.split(":")[1]
    labels = {"yes": "forma bor", "no": "forma yo'q", "unknown": "forma noma'lum"}
    apps = await q.filter_applications({"uniform_status": status})
    await send_application_results(call.message, apps, f"🔎 <b>Filter:</b> {labels.get(status, status)}")
    await call.answer()


@router.callback_query(F.data.startswith("fltbr:"))
async def app_filter_branch(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    branch = await q.get_branch(bid)
    if not branch:
        await call.answer("Filial topilmadi.", show_alert=True)
        return
    await call.message.answer(
        f"🔎 <b>{branch['name']}</b>\n\n"
        "Endi ariza holati yoki ma'lumot turini tanlang:",
        reply_markup=kb.application_branch_filter_kb(bid),
    )
    await call.answer()


async def _send_branch_application_filter(call, branch_id, filters, label):
    """Filialni saqlagan holda qo'shimcha ariza filtrini chiqaradi."""
    branch = await q.get_branch(branch_id)
    if not branch:
        await call.answer("Filial topilmadi.", show_alert=True)
        return
    apps = await q.filter_applications({"branch_id": branch_id, **filters})
    await send_application_results(
        call.message,
        apps,
        f"🔎 <b>{branch['name']}</b> · {label}",
    )
    await call.answer()


@router.callback_query(F.data.startswith("fltbrall:"))
async def app_filter_branch_all(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await _send_branch_application_filter(
        call, int(call.data.split(":")[1]), {}, "barcha arizalar"
    )


@router.callback_query(F.data.startswith("fltbrstatus:"))
async def app_filter_branch_status(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, bid, status = call.data.split(":", 2)
    await _send_branch_application_filter(
        call, int(bid), {"status": status}, STATUS_TITLES.get(status, status)
    )


@router.callback_query(F.data.startswith("fltbrkind:"))
async def app_filter_branch_accept_kind(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, bid, kind = call.data.split(":", 2)
    labels = {
        "hire": "🟢 Doimiy qabul",
        "trial": "🧪 Sinovga qabul",
        "learner": "🎓 O'rganuvchi",
    }
    await _send_branch_application_filter(
        call,
        int(bid),
        {"status": ST_ACCEPTED, "accept_kind": kind},
        labels.get(kind, kind),
    )


@router.callback_query(F.data.startswith("fltbred:"))
async def app_filter_branch_education(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, bid, option_index = call.data.split(":", 2)
    try:
        education = kb.EDUCATION_OPTIONS[int(option_index)]
    except (ValueError, IndexError):
        await call.answer("Ma'lumot turi topilmadi.", show_alert=True)
        return
    await _send_branch_application_filter(
        call, int(bid), {"education": education}, education
    )


@router.callback_query(F.data.startswith("flttxt:"))
async def app_filter_text_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    field = call.data.split(":")[1]
    await state.update_data(app_filter_field=field)
    await state.set_state(ApplicationFilterForm.query)
    await call.message.answer(f"🔎 {FILTER_LABELS.get(field, field)} bo'yicha qidiruv so'zini yozing:")
    await call.answer()


@router.message(ApplicationFilterForm.query, F.text)
async def app_filter_text_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    field = data.get("app_filter_field")
    if field not in FILTER_LABELS:
        await message.answer("Filter sessiyasi tugagan. Qaytadan urinib ko'ring.")
        return
    apps = await q.filter_applications({field: message.text.strip()})
    await send_application_results(
        message,
        apps,
        f"🔎 <b>Filter:</b> {FILTER_LABELS[field]} - {message.text.strip()}",
    )


@router.callback_query(F.data.startswith("appview:"))
async def app_view(call: CallbackQuery, bot: Bot):
    aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Topilmadi.", show_alert=True)
        return
    accepted = a.get("status") == ST_ACCEPTED
    # Rasm + captionda ma'lumot + tugmalar — hammasi BITTA xabarda
    await send_application_card(
        bot, call.message.chat.id, a,
        reply_markup=kb.application_actions_kb(
            aid, favorite=bool(a.get("favorite")), accepted=accepted,
        ),
    )
    await send_application_resume(bot, call.message.chat.id, a)
    if accepted:
        # Kim qabul qilgan, qachon va xodim hozir ro'yxatdami
        await _send_accepted_block(call.message, a, with_reaccept=False)
    await call.answer()


# ---------------- KUTISH (nomzodlar bazasiga qo'shish) ----------------
@router.callback_query(F.data.startswith("appwait:"))
async def app_wait(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    me = await actor(call.from_user.id)
    await q.set_application_status(aid, ST_WAITING, handled_by=me["id"])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Ariza topilmadi.", show_alert=True)
        return
    # Kanaldagi post statusini «⏳ Kutuvda» ga yangilaymiz (panel OCHILMAYDI)
    await update_application_channel(bot, a)
    await q.add_log(call.from_user.id, me["full_name"], "ariza_kutish", f"Ariza #{aid}")
    await call.message.answer(
        f"⏳ Ariza #{aid} — <b>kutuvchilar bazasiga</b> qo'shildi.\n"
        "Nomzodga xabar yuborildi. «⏳ Kutuvchilar» bo'limidan ko'rishingiz mumkin."
    )
    if a.get("applicant_tg"):
        await safe_send(
            bot, a["applicant_tg"],
            "⏳ <b>Arizangiz kutuv ro'yxatiga qo'shildi</b>\n\n"
            "Sizni nomzodlar bazamizga qo'shib qo'ydik. Ayni paytda mos ish o'rni "
            "bo'lmasa-da, sizga mos vakansiya paydo bo'lishi bilanoq biz siz bilan "
            "bog'lanamiz.\n\n"
            "Iltimos, biroz kuting — e'tiboringiz uchun rahmat! 🙏",
        )
    await call.answer("Kutuvga qo'shildi ✅")


# ---------------- KUTUVCHILAR RO'YXATI ----------------
@router.message(F.text == "⏳ Kutuvchilar")
async def hr_waiters(message: Message):
    if not await is_staff(message.from_user.id):
        return
    apps = await q.list_applications(status=ST_WAITING)
    if not apps:
        await message.answer(
            "⏳ <b>Kutuvchilar bazasi</b>\n\nHozircha kutuv ro'yxatida nomzod yo'q.\n"
            "Ariza ostidagi «⏳ Kutish» tugmasi orqali nomzodni bazaga qo'shishingiz mumkin."
        )
        return
    await message.answer(
        f"⏳ <b>Kutuvchilar bazasi</b>\n\nJami: <b>{len(apps)}</b> ta nomzod.\n"
        "Batafsil ko'rish uchun nomzodni tanlang 👇",
        reply_markup=kb.waiters_list_kb(apps, page=0),
    )


@router.callback_query(F.data.startswith("waitpage:"))
async def hr_waiters_page(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    page = int(call.data.split(":")[1])
    apps = await q.list_applications(status=ST_WAITING)
    try:
        await call.message.edit_reply_markup(
            reply_markup=kb.waiters_list_kb(apps, page=page)
        )
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data == "waitnoop")
async def hr_waiters_noop(call: CallbackQuery):
    await call.answer()


# ------- Ishga qabul: 3 xil (ishga / sinov / o'rganuvchi) -------
# Har bir tur uchun matn yorliqlari
ACCEPT_KINDS = {
    "hire":    {"emoji": "✅", "short": "Ishga qabul",  "noun": "ishga qabul"},
    "trial":   {"emoji": "🧪", "short": "Sinovga qabul", "noun": "sinov muddati"},
    "learner": {"emoji": "🎓", "short": "O'rganuvchi",   "noun": "o'rganuvchi"},
}


async def _accepted_app_block(a, with_reaccept=True):
    """Qabul qilingan ariza holati: kim qabul qilgan, qachon, xodim hozir
    ro'yxatdami, sinov holati. (matn, tugmalar, holat kaliti) qaytaradi."""
    pres = await q.employee_presence(a["user_id"])
    key, state_line = employee_state(pres)
    prob = pres.get("probation") or {}
    lines = [
        f"📌 <b>Ariza #{a['id']} — {application_status_label(a)}</b>",
        handled_by_text("accepted", a.get("handled_by_name"), a.get("handled_at")),
        state_line,
    ]
    if prob.get("status") in ("awaiting", "active", "finished"):
        noun = "O'rganish" if prob.get("kind") == "learner" else "Sinov"
        lines.append(
            f"🧪 {noun}: {iso_to_display(prob.get('start_date'))} — "
            f"{iso_to_display(prob.get('end_date'))} · {probation_state_label(prob)}"
        )
    awaiting = key == "awaiting" and prob.get("id")
    markup = kb.application_accepted_kb(
        a["id"], pid=prob.get("id"), awaiting=bool(awaiting),
        with_reaccept=with_reaccept,
    )
    return "\n".join(lines), markup, key


# «🔄 Boshidan qabul qilish» — holatga qarab nima bo'lishi tushuntiriladi
REACCEPT_HINTS = {
    "in_list": (
        "Xodim hozir ro'yxatda. Boshidan qabul qilsangiz u ro'yxatdan "
        "<b>chiqmaydi</b> — faqat maqomi, filiali, smenasi yangilanadi; ochiq sinov "
        "muddati yopilib, tanlangan maqom bo'yicha yangisi ochiladi."
    ),
    "awaiting": (
        "Filial rahbari hali «✅ Ishga keldi» ni bosmagan. Boshidan qabul qilsangiz "
        "eski so'rov bekor bo'ladi va rahbarga yangi sana bilan qayta yuboriladi. "
        "Xodim allaqachon ishga kelgan bo'lsa — «✅ Ishga keldi (HR tasdiqlaydi)» "
        "tugmasidan foydalaning."
    ),
    "no_show": (
        "Rahbar «Ishga kelmadi» deb belgilagan. Boshidan qabul qilsangiz — yangi "
        "sana bilan qaytadan qabul qilinadi."
    ),
    "dismissed": (
        "Xodim ishdan bo'shatilgan. Boshidan qabul qilsangiz — u <b>ishga qayta "
        "olinadi</b> va «Ishdan bo'shaganlar» arxividan chiqadi."
    ),
    "missing": (
        "Ariza qabul qilingan, lekin xodim ro'yxatga tushmay qolgan. Boshidan "
        "qabul qilsangiz — xodim ro'yxatga qo'shiladi."
    ),
}


async def _send_accepted_block(target, a, with_reaccept=True):
    text, markup, _ = await _accepted_app_block(a, with_reaccept=with_reaccept)
    await target.answer(text, reply_markup=markup)


async def _start_accept(call: CallbackQuery, state: FSMContext, kind: str,
                        aid=None, reaccept=False):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    if aid is None:
        aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Ariza topilmadi.", show_alert=True)
        return
    if a.get("status") == ST_ACCEPTED and not reaccept:
        # Eski kartochkadagi qabul tugmasi bosildi — butun oqimni o'tkazib, oxirida
        # «allaqachon qabul qilingan» deyish o'rniga darhol holatni ko'rsatamiz.
        who = a.get("handled_by_name") or "boshqa HR"
        await call.answer(f"Bu ariza allaqachon qabul qilingan — {who}.", show_alert=True)
        await _send_accepted_block(call.message, a)
        return
    meta = ACCEPT_KINDS[kind]
    await state.set_state(ProbationForm.branch)
    await state.update_data(
        prob_aid=aid, prob_suggest_branch=a.get("branch_id"), accept_kind=kind,
        prob_reaccept=bool(reaccept),
    )
    branches = await q.list_branches()
    hint = f"\n\nArizada ko'rsatilgan filial: <b>{a.get('branch_name') or '—'}</b>"
    head = "🔄 <b>Boshidan qabul</b> — " if reaccept else ""
    await call.message.answer(
        f"{head}{meta['emoji']} <b>{meta['short']}</b>\n\n"
        f"👤 {a.get('full_name')} · {a.get('position') or a.get('vacancy_title')}\n"
        f"Xodim <b>qaysi filialga</b> chiqadi? Tanlang:{hint}",
        reply_markup=kb.branch_pick_kb(branches, prefix="probr"),
    )
    await call.answer()


@router.callback_query(F.data.startswith("apphire:"))
async def app_accept_hire(call: CallbackQuery, state: FSMContext):
    await _start_accept(call, state, "hire")


@router.callback_query(F.data.startswith("apptrial:"))
async def app_accept_trial(call: CallbackQuery, state: FSMContext):
    await _start_accept(call, state, "trial")


@router.callback_query(F.data.startswith("applearn:"))
async def app_accept_learn(call: CallbackQuery, state: FSMContext):
    await _start_accept(call, state, "learner")


# ------- «🔄 Boshidan qabul qilish» (qabul qilingan ariza) -------
@router.callback_query(F.data.startswith("appagain:"))
async def app_reaccept_prompt(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Ariza topilmadi.", show_alert=True)
        return
    if a.get("status") != ST_ACCEPTED:
        await call.answer(
            "Bu ariza hozir qabul qilinmagan — oddiy «✅ Ishga qabul» tugmalaridan "
            "foydalaning.", show_alert=True,
        )
        return
    text, _, key = await _accepted_app_block(a, with_reaccept=False)
    await call.message.answer(
        f"🔄 <b>Boshidan qabul qilish</b>\n━━━━━━━━━━━━\n{text}\n\n"
        f"ℹ️ {REACCEPT_HINTS.get(key, REACCEPT_HINTS['missing'])}\n\n"
        "Qaysi maqomda qabul qilamiz? (keyin filial, sana va smena so'raladi)",
        reply_markup=kb.application_reaccept_kb(aid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("appagk:"))
async def app_reaccept_kind(call: CallbackQuery, state: FSMContext):
    _, kind, aid = call.data.split(":")
    if kind not in ACCEPT_KINDS:
        await call.answer("Noma'lum maqom.", show_alert=True)
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await _start_accept(call, state, kind, aid=int(aid), reaccept=True)


@router.callback_query(F.data.startswith("appagno:"))
async def app_reaccept_cancel(call: CallbackQuery, state: FSMContext):
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.answer("Bekor qilindi")


@router.callback_query(ProbationForm.branch, F.data.startswith("probr:"))
async def app_accept_branch(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1]) or None
    data = await state.get_data()
    if not bid:
        bid = data.get("prob_suggest_branch")
    kind = data.get("accept_kind", "trial")
    await state.update_data(prob_branch_id=bid)
    await state.set_state(ProbationForm.start_date)
    if kind == "hire":
        tail = "ℹ️ Xodim doimiy (sinovsiz) ishga qabul qilinadi."
    elif kind == "learner":
        tail = "ℹ️ Keyingi qadamda o'rganish muddati (necha kun) so'raladi."
    else:
        tail = "ℹ️ Sinov muddati 15 kun davom etadi."
    await call.message.answer(
        "📅 Xodim <b>qaysi kundan</b> ishga chiqadi?\n\n"
        "Sanani <b>kun.oy.yil</b> ko'rinishida yuboring (masalan: <b>15.07.2026</b>) "
        "yoki <b>bugun</b> / <b>ertaga</b> deb yozing.\n"
        f"{tail}"
    )
    await call.answer()


@router.message(ProbationForm.start_date, F.text)
async def app_accept_start_date(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    parsed = parse_date_input(message.text)
    if not parsed:
        await message.answer(
            "❗️ Sana noto'g'ri. <b>kun.oy.yil</b> ko'rinishida yuboring "
            "(masalan: 15.07.2026) yoki <b>bugun</b> deb yozing."
        )
        return
    start_iso, start_disp = parsed
    # Sanadan keyin — xodim qaysi smenada ishlashini so'raymiz (barcha turlar uchun)
    await state.update_data(prob_start_iso=start_iso)
    await state.set_state(ProbationForm.shift)
    await message.answer(
        f"📅 Ishga chiqish sanasi: <b>{start_disp}</b>\n\n"
        "🕒 Xodim <b>qaysi smenada</b> ishlaydi? Tanlang:",
        reply_markup=kb.probation_shift_kb(),
    )


@router.callback_query(ProbationForm.shift, F.data.startswith("probshift:"))
async def app_accept_shift(call: CallbackQuery, state: FSMContext, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    idx = int(call.data.split(":")[1])
    shift = kb.PROBATION_SHIFTS[idx] if 0 <= idx < len(kb.PROBATION_SHIFTS) else None
    data = await state.get_data()
    kind = data.get("accept_kind", "trial")
    await state.update_data(prob_shift=shift)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(f"🕒 Smena: <b>{shift}</b>")
    if kind == "learner":
        # O'rganuvchi uchun — HR kun sonini kiritadi
        await state.set_state(ProbationForm.days)
        await call.message.answer(
            "🎓 O'rganuvchi <b>necha kun</b> o'rganadi? Faqat son yuboring "
            "(masalan: <b>10</b>):"
        )
        await call.answer()
        return
    aid = data.get("prob_aid")
    branch_id = data.get("prob_branch_id")
    start_iso = data.get("prob_start_iso")
    reaccept = bool(data.get("prob_reaccept"))
    await state.clear()
    me = await actor(call.from_user.id)
    await call.answer()
    await _finalize_accept(bot, call.message, me, aid, branch_id, start_iso, kind,
                           shift=shift, reaccept=reaccept)


@router.message(ProbationForm.days, F.text)
async def app_accept_learner_days(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("❗️ Faqat musbat son yuboring (masalan: 10).")
        return
    days = int(raw)
    data = await state.get_data()
    aid = data.get("prob_aid")
    branch_id = data.get("prob_branch_id")
    start_iso = data.get("prob_start_iso")
    shift = data.get("prob_shift")
    reaccept = bool(data.get("prob_reaccept"))
    await state.clear()
    me = await actor(message.from_user.id)
    await _finalize_accept(bot, message, me, aid, branch_id, start_iso, "learner",
                           days=days, shift=shift, reaccept=reaccept)


async def _finalize_accept(bot: Bot, message: Message, me, aid, branch_id,
                           start_iso, kind, days=None, shift=None, reaccept=False):
    """Arizani qabul qiladi. kind: hire (doimiy) / trial (sinov) / learner (o'rganuvchi).

    Bazadagi barcha yozuvlar (status, rol, profil, sinov, kadrlar harakati)
    `q.accept_application_tx` da BITTA tranzaksiyada bajariladi — ariza
    «qabul qilingan» bo'lib qolib, xodim ro'yxatga tushmay qolishi endi mumkin emas.
    `reaccept=True` — «🔄 Boshidan qabul qilish»."""
    meta = ACCEPT_KINDS.get(kind, ACCEPT_KINDS["trial"])
    a = await q.get_application(aid)
    if not a:
        await message.answer("Ariza topilmadi.")
        return
    if branch_id is None:
        branch_id = a.get("branch_id")
    new_role = role_from_position(a.get("position") or a.get("vacancy_title"))
    manager_ids = await q.branch_manager_tg_ids(branch_id)
    period_days = end_iso = None
    if kind in ("trial", "learner"):
        period_days = 15 if kind == "trial" else (days or 15)
        end_iso = add_days_iso(start_iso, period_days - 1)

    res = await q.accept_application_tx(
        aid, me["id"], kind, new_role, branch_id,
        start_iso=start_iso, end_iso=end_iso, days=period_days, shift=shift,
        # Sinov / o'rganuvchi + filialda rahbar bor bo'lsa — xodim rahbar «✅ Ishga
        # keldi» ni bosgach ro'yxatga qo'shiladi (ishga chiqmagan xodim tushmasin).
        want_defer=bool(manager_ids), reaccept=reaccept,
    )
    if res is None:
        fresh = await q.get_application(aid) or a
        if reaccept:
            await message.answer(
                "⚠️ Ariza holati o'zgargan (hozir qabul qilingan emas) — arizani "
                "qaytadan ochib ko'ring."
            )
            return
        await message.answer(
            "⚠️ Bu ariza allaqachon qabul qilingan.\n"
            + handled_by_text("accepted", fresh.get("handled_by_name"),
                              fresh.get("handled_at"))
        )
        await _send_accepted_block(message, fresh)
        return
    pid, defer = res["pid"], res["defer"]
    agreed_salary = res["agreed_salary"]
    in_list_before = res["in_list"]
    # Boshidan qabul — eski «Ishga keldi?» so'rov xabarlari endi kerak emas
    for old_pid in res["old_pids"]:
        await close_request_notices(bot, "prob_arrival", old_pid)
    a = await q.get_application(aid) or a
    await q.add_log(
        message.from_user.id, me["full_name"],
        "ariza_qayta_qabul" if reaccept else "ariza_qabul",
        f"Ariza #{aid} · {kind}" + (f" · muddat #{pid}" if pid else ""),
    )

    branch = await q.get_branch(branch_id) if branch_id else None
    branch_name = branch["name"] if branch else "—"
    period_line = ""
    if end_iso:
        period_line = (
            f"\n{meta['emoji']} {meta['noun'].capitalize()}: "
            f"<b>{iso_to_display(start_iso)} — {iso_to_display(end_iso)}</b> ({period_days} kun)"
        )
    salary_line = f"\n💰 Oylik: <b>{agreed_salary}</b>" if agreed_salary else ""
    if defer:
        state_line = (
            "\n\n⏳ Xodim <b>hali ro'yxatga qo'shilmadi</b> — filial rahbari «✅ Ishga "
            "keldi» ni bosgach xodimlar ro'yxatiga qo'shiladi. Rahbar javob bermasa: "
            "«🧪 Sinov muddati» → «⏳ Ishga kelishi kutilmoqda» dan o'zingiz "
            "tasdiqlay olasiz."
        )
    elif in_list_before:
        state_line = "\n\n✅ Xodim ro'yxatda edi — ma'lumotlari yangilandi."
    else:
        state_line = "\n\n✅ Xodim <b>xodimlar ro'yxatiga qo'shildi</b>."
    head = "🔄 Boshidan qabul: " if reaccept else ""
    await message.answer(
        f"{head}{meta['emoji']} Ariza #{aid} — <b>{meta['noun']}</b>ga qabul qilindi.\n"
        f"🎯 Rol: <b>{ROLE_LABELS.get(new_role, new_role)}</b>\n"
        f"🏢 Filial: <b>{branch_name}</b>"
        f"{period_line}{salary_line}{state_line}"
    )

    # Filial rahbariga xabar
    period_info = (
        f"🏁 {meta['noun'].capitalize()} tugashi: {iso_to_display(end_iso)} ({period_days} kun)\n"
        if end_iso else ""
    )
    if defer:
        # Rahbardan «ishga keldi»mi degan tasdiqni so'raymiz — u bosgachgina
        # xodim ro'yxatga qo'shiladi.
        mgr_text = (
            f"{meta['emoji']} <b>Yangi {meta['noun']} xodimi — tasdiqlang</b>\n\n"
            f"👤 <b>{a.get('full_name')}</b>\n"
            f"💼 Lavozim: {a.get('position') or a.get('vacancy_title')}\n"
            f"🏢 Filial: {branch_name}\n"
            f"📅 Ishga chiqishi kerak: <b>{iso_to_display(start_iso)}</b>\n"
            f"{period_info}"
            f"📱 Telefon: {a.get('phone') or '-'}\n\n"
            "Xodim ishga <b>keldimi</b>? Kelgan bo'lsa «✅ Ishga keldi» ni bosing — "
            "shundagina u xodimlar ro'yxatiga qo'shiladi. Kelmagan bo'lsa "
            "«❌ Kelmadi» ni bosing."
        )
        sent = await broadcast_request(
            bot, "prob_arrival", pid, manager_ids, mgr_text,
            reply_markup=kb.probation_arrival_kb(pid),
        )
        if not sent:
            # Rahbarga yetib bormadi (botni bloklagan / ishga tushirmagan) — aks
            # holda xodim abadiy «kutilmoqda»da qolib ketardi. HR o'zi tasdiqlaydi.
            msg = await message.answer(
                "⚠️ <b>Filial rahbariga xabar yetib bormadi</b> (botni bloklagan yoki "
                "ishga tushirmagan bo'lishi mumkin).\n"
                "Xodim ishga kelgach shu yerda o'zingiz tasdiqlang:",
                reply_markup=kb.probation_arrival_kb(pid),
            )
            try:
                await q.add_request_notice("prob_arrival", pid, message.chat.id,
                                           msg.message_id)
            except Exception:
                pass
    else:
        title = (f"🔄 <b>Xodim ma'lumoti yangilandi ({meta['noun']})</b>"
                 if in_list_before else f"{meta['emoji']} <b>Yangi xodim ({meta['noun']})</b>")
        mgr_text = (
            f"{title}\n\n"
            f"👤 <b>{a.get('full_name')}</b>\n"
            f"💼 Lavozim: {a.get('position') or a.get('vacancy_title')}\n"
            f"🏢 Filial: {branch_name}\n"
            f"📅 Ishga chiqadi: <b>{iso_to_display(start_iso)}</b>\n"
            f"{period_info}"
            f"📱 Telefon: {a.get('phone') or '-'}"
            + ("" if in_list_before else "\n\nIltimos, shu kuni xodimni kutib oling.")
        )
        for tid in manager_ids:
            await safe_send(bot, tid, mgr_text)
        if not manager_ids:
            await message.answer(
                "ℹ️ Bu filialga rahbar biriktirilmagani uchun xabar yuborilmadi."
            )

    # Maxfiy kanalga yuborish (admin panelda ulangan bo'lsa). Boshidan qabulda
    # qayta joylanmaydi — kanalda dublikat post bo'lmasin.
    secret_channel = await q.get_setting("secret_channel")
    if secret_channel and not reaccept:
        period_hdr = ""
        if end_iso:
            period_hdr = (
                f"\n{meta['emoji']} {meta['noun'].capitalize()}: "
                f"<b>{iso_to_display(start_iso)} — {iso_to_display(end_iso)}</b>"
            )
        posted = await post_application_to_channel(
            bot, secret_channel, a,
            header=(
                f"{meta['emoji']} <b>Qabul qilingan ariza — {meta['noun']}</b>\n"
                f"👔 Qabul qildi: {me['full_name']}\n"
                f"🏢 Filial: {branch_name}\n"
                f"🎯 Rol: {ROLE_LABELS.get(new_role, new_role)}"
                f"{period_hdr}"
            ),
        )
        if not posted:
            await message.answer(
                "⚠️ Ariza maxfiy kanalga yuborilmadi. Bot kanalda administrator "
                "ekanini va kanal ID to'g'ri ulanganini tekshiring (⚙️ Sozlamalar)."
            )

    # Nomzodlar kanalidagi post statusi qabul turiga qarab yangilanadi:
    # «✅ Ishga qabul qilingan» / «🧪 Sinov muddatida» / «🎓 O'rganuvchi»
    await update_application_channel(bot, a)

    # Nomzodga xabar
    if a.get("applicant_tg"):
        period_cand = (
            f"{meta['emoji']} {meta['noun'].capitalize()}: {period_days} kun "
            f"({iso_to_display(start_iso)} — {iso_to_display(end_iso)})\n" if end_iso else ""
        )
        salary_cand = f"💰 Oylik: <b>{agreed_salary}</b>\n" if agreed_salary else ""
        if in_list_before:
            await safe_send(
                bot, a["applicant_tg"],
                "ℹ️ <b>Ma'lumotlaringiz yangilandi</b>\n\n"
                f"Maqom: <b>{meta['noun']}</b>\n"
                f"🏢 Filial: <b>{branch_name}</b>\n"
                f"{period_cand}{salary_cand}"
                "Menyuni yangilash uchun /start bosing.",
                reply_markup=kb.main_menu(new_role),
            )
        elif defer:
            # Rol/panel hali ochilmaydi — filial rahbari ishga kelganini
            # tasdiqlagach ochiladi.
            await safe_send(
                bot, a["applicant_tg"],
                f"🎉 <b>Tabriklaymiz!</b>\n\n"
                f"«{a['vacancy_title']}» bo'yicha arizangiz ma'qullandi va siz "
                f"<b>{meta['noun']}</b>ga qabul qilindingiz!\n"
                f"🏢 Filial: <b>{branch_name}</b>\n"
                f"📅 Ishga chiqasiz: <b>{iso_to_display(start_iso)}</b>\n"
                f"{period_cand}{salary_cand}"
                "\nIltimos, belgilangan kuni filialga boring. Filial rahbari "
                "kelganingizni tasdiqlagach, sizga <b>panel ochiladi</b> va "
                "xabar beriladi. 🌿",
            )
        else:
            await safe_send(
                bot, a["applicant_tg"],
                f"🎉 <b>Tabriklaymiz!</b>\n\n"
                f"«{a['vacancy_title']}» bo'yicha arizangiz ma'qullandi va siz "
                f"<b>{meta['noun']}</b>ga qabul qilindingiz!\n"
                f"🏢 Filial: <b>{branch_name}</b>\n"
                f"📅 Ishga chiqasiz: <b>{iso_to_display(start_iso)}</b>\n"
                f"{period_cand}{salary_cand}"
                f"Sizga <b>{ROLE_LABELS.get(new_role, new_role)}</b> paneli ochildi.\n"
                f"Yangilangan menyuni ko'rish uchun /start bosing.",
                reply_markup=kb.main_menu(new_role),
            )


# ------- SINOV/O'RGANUVCHI: FILIAL RAHBARI «ISHGA KELDI»NI TASDIQLAYDI -------
async def _can_confirm_arrival(user, prob):
    """Admin/HR yoki shu filial rahbari tasdiqlashi mumkin."""
    if not user:
        return False
    if user["role"] in (ROLE_ADMIN, ROLE_HR):
        return True
    if user["role"] == ROLE_MANAGER:
        branch_id = user.get("branch_id")
        if not branch_id:
            profile = await q.get_employee_profile(user["id"])
            branch_id = profile.get("branch_id") if profile else None
        return bool(branch_id) and prob.get("branch_id") == branch_id
    return False


async def _prob_already_handled(call: CallbackQuery, bot: Bot, prob):
    """Sinov yozuvi allaqachon ko'rib chiqilgan — kim/nima qilgani aytiladi."""
    await close_request_notices(bot, "prob_arrival", prob["id"],
                                keep_chat_id=call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    who = prob.get("arrived_by_name") or prob.get("decided_by_name")
    st = probation_state_label(prob)
    msg = f"Bu xodim allaqachon ko'rib chiqilgan: {st}"
    if who:
        msg += f" — {who}"
    await call.answer(msg[:200], show_alert=True)


@router.callback_query(F.data.startswith("probarr:ok:"))
async def probation_arrived(call: CallbackQuery, bot: Bot):
    pid = int(call.data.rsplit(":", 1)[1])
    prob = await q.get_probation(pid)
    if not prob:
        await call.answer("Yozuv topilmadi.", show_alert=True)
        return
    user = await q.get_user(call.from_user.id)
    if not await _can_confirm_arrival(user, prob):
        await call.answer("⛔", show_alert=True)
        return
    if prob.get("status") != "awaiting":
        await _prob_already_handled(call, bot, prob)
        return
    role = role_from_position(prob.get("position"))
    # ATOMIK — status, rol, profil va kadrlar harakati bitta tranzaksiyada;
    # faqat bitta rahbar/HR tasdiqlay oladi.
    res = await q.confirm_probation_arrival(pid, user["id"], role)
    if not res:
        await _prob_already_handled(call, bot, await q.get_probation(pid) or prob)
        return
    await q.add_log(call.from_user.id, user.get("full_name"),
                    "sinov_ishga_keldi", f"muddat #{pid}")

    await close_request_notices(bot, "prob_arrival", pid,
                                keep_chat_id=call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ <b>{prob.get('full_name')}</b> xodimlar ro'yxatiga qo'shildi.\n"
        f"🏢 Filial: {prob.get('branch_name') or '-'}"
    )
    await call.answer("Qo'shildi ✅")
    # Xodimga panel ochilganini bildiramiz
    if prob.get("employee_tg"):
        await safe_send(
            bot, prob["employee_tg"],
            "🎉 <b>Ishga chiqqaningiz tasdiqlandi!</b>\n\n"
            f"🏢 Filial: <b>{prob.get('branch_name') or '-'}</b>\n"
            f"Sizga <b>{ROLE_LABELS.get(role, role)}</b> paneli ochildi.\n"
            "Menyuni ko'rish uchun /start bosing.",
            reply_markup=kb.main_menu(role),
        )
    notice = (
        f"✅ <b>Ishga keldi</b> — {prob.get('full_name')} "
        f"({prob.get('branch_name') or '-'}) xodimlar ro'yxatiga qo'shildi.\n"
        f"Tasdiqladi: {user.get('full_name') or '-'}"
    )
    # HR/Adminга xabar
    hr_ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    hr_ids.discard(call.from_user.id)
    for tid in hr_ids:
        await safe_send(bot, tid, notice)
    # HR tasdiqlagan bo'lsa — rahbarning so'rov xabari o'chdi, unga ham aytamiz
    if user["role"] in (ROLE_HR, ROLE_ADMIN):
        for tid in await q.branch_manager_tg_ids(prob.get("branch_id")):
            if tid != call.from_user.id and tid not in hr_ids:
                await safe_send(bot, tid, notice)


@router.callback_query(F.data.startswith("probarr:no:"))
async def probation_no_show(call: CallbackQuery, bot: Bot):
    pid = int(call.data.rsplit(":", 1)[1])
    prob = await q.get_probation(pid)
    if not prob:
        await call.answer("Yozuv topilmadi.", show_alert=True)
        return
    user = await q.get_user(call.from_user.id)
    if not await _can_confirm_arrival(user, prob):
        await call.answer("⛔", show_alert=True)
        return
    # Ishga chiqmadi — profil yaratilmagan, rol nomzodga qaytadi (ATOMIK)
    if not await q.mark_probation_no_show(pid, user["id"]):
        await _prob_already_handled(call, bot, await q.get_probation(pid) or prob)
        return
    await q.add_log(call.from_user.id, user.get("full_name"),
                    "sinov_kelmadi", f"muddat #{pid}")

    await close_request_notices(bot, "prob_arrival", pid,
                                keep_chat_id=call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"❌ <b>{prob.get('full_name')}</b> ishga kelmadi deb belgilandi. "
        "Xodim ro'yxatga qo'shilmadi."
    )
    await call.answer("Belgilandi")
    # HR/Adminga xabar — endi ular boshqa nomzod qidirishi mumkin
    hr_ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    hr_ids.discard(call.from_user.id)
    for tid in hr_ids:
        await safe_send(
            bot, tid,
            f"❌ <b>Ishga kelmadi</b> — {prob.get('full_name')} "
            f"({prob.get('branch_name') or '-'}) ishga chiqmadi.\n"
            f"Belgiladi: {user.get('full_name') or '-'}\n"
            "Xodim ro'yxatga qo'shilmadi.",
        )


# ------- Oylik taklifi: HR nomzodga oylik taklif qiladi -------
@router.callback_query(F.data.startswith("appsal:"))
async def hr_salary_offer_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Ariza topilmadi.", show_alert=True)
        return
    await state.set_state(SalaryNegoForm.hr_amount)
    await state.update_data(sal_aid=aid)
    await call.message.answer(
        f"💰 <b>Oylik taklifi</b>\n\n"
        f"👤 {a.get('full_name')} (ariza #{aid})\n"
        f"Nomzodga taklif qilinadigan oylik summasini yozing "
        f"(masalan: <b>4 500 000 so'm</b>):"
    )
    await call.answer()


@router.message(SalaryNegoForm.hr_amount, F.text)
async def hr_salary_offer_send(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    amount = message.text.strip()
    data = await state.get_data()
    aid = data.get("sal_aid")
    await state.clear()
    a = await q.get_application(aid)
    if not a:
        await message.answer("Ariza topilmadi.")
        return
    await q.set_salary_offer(aid, amount, "hr")
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "oylik_taklif", f"Ariza #{aid}: {amount}")
    await message.answer(
        f"📤 Oylik taklifi nomzodga yuborildi: <b>{amount}</b>\n"
        "Nomzod tasdiqlashi yoki boshqa summa taklif qilishi mumkin."
    )
    if a.get("applicant_tg"):
        await safe_send(
            bot, a["applicant_tg"],
            "💰 <b>Oylik bo'yicha taklif</b>\n\n"
            f"Hurmatli {a.get('full_name') or 'nomzod'}, HR bo'limi sizga "
            f"<b>{amount}</b> oylik taklif qilmoqda.\n\n"
            "Agar rozi bo'lsangiz «✅ Tasdiqlash», aks holda «✏️ Boshqa summa» "
            "tugmasi orqali o'zingiz xohlagan summani yuboring.",
            reply_markup=kb.candidate_salary_offer_kb(aid),
        )
    else:
        await message.answer("⚠️ Nomzodning Telegram akkaunti topilmadi, taklif yuborilmadi.")


# HR nomzod taklif qilgan boshqa summani tasdiqlaydi
@router.callback_query(F.data.startswith("hrsal_ok:"))
async def hr_salary_agree(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    amount = await q.agree_salary(aid)
    a = await q.get_application(aid)
    me = await actor(call.from_user.id)
    await q.add_log(call.from_user.id, me["full_name"], "oylik_kelishildi", f"Ariza #{aid}: {amount}")
    # Xodim profili mavjud bo'lsa — darhol oylikni yozamiz
    if a:
        profile = await q.get_employee_profile(a["user_id"])
        if profile:
            await q.update_monthly_salary(a["user_id"], amount)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ Oylik kelishildi: <b>{amount}</b> (ariza #{aid}).\n"
        "Qabul qilinganda ushbu oylik xodim profiliga yoziladi."
    )
    await call.answer("Kelishildi ✅")
    if a and a.get("applicant_tg"):
        await safe_send(
            bot, a["applicant_tg"],
            f"✅ HR bo'limi siz taklif qilgan oylikni tasdiqladi: <b>{amount}</b>.",
        )


# HR qarshi taklif beradi (boshqa summa)
@router.callback_query(F.data.startswith("hrsal_other:"))
async def hr_salary_counter(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    await state.set_state(SalaryNegoForm.hr_amount)
    await state.update_data(sal_aid=aid)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"💰 Ariza #{aid} — nomzodga qarshi taklif summasini yozing:"
    )
    await call.answer()


# ------- Sinov muddati paneli -------
# Toifalar (ko'rsatish tartibi bilan): yaqinda tugaydi / hozir sinovda /
# ishga kelishi kutilmoqda / muddati tugagan (HR qarori kutilmoqda).
PROBATION_SECTIONS = [
    ("soon", "⚠️", "Yaqinda tugaydi",
     f"{PROBATION_SOON_DAYS} kun yoki kamroq qoldi — qaror qabul qilish vaqti"),
    ("active", "🟢", "Hozir sinovda", "muddati davom etmoqda"),
    ("awaiting", "⏳", "Ishga kelishi kutilmoqda",
     "qabul qilingan, filial rahbari «✅ Ishga keldi» ni hali bosmagan"),
    ("ended", "🏁", "Muddati tugagan — qaror kutilmoqda",
     "doimiy qilish, uzaytirish yoki bo'shatishni tanlang"),
]


async def _probation_buckets():
    rows = await q.list_probations(statuses=("awaiting", "active", "finished"),
                                   limit=1000)
    buckets = {key: [] for key, *_ in PROBATION_SECTIONS}
    for p in rows:
        bucket = probation_bucket(p)
        if bucket not in buckets:
            continue
        # Faol/tugagan, lekin xodim ro'yxatda yo'q — bo'shatilgan (eski yozuv)
        if bucket != "awaiting" and not p.get("has_profile"):
            continue
        buckets[bucket].append(p)
    buckets["awaiting"].sort(key=lambda p: (p.get("start_date") or "", p["id"]))
    # Eng oxirgi tugaganlari birinchi — yangi «tugadi» xabari kelgan xodim tepada
    buckets["ended"].sort(key=lambda p: (p.get("end_date") or "", p["id"]), reverse=True)
    return buckets


@router.message(F.text == "🧪 Sinov muddati")
async def probation_panel(message: Message):
    if not await is_staff(message.from_user.id):
        return
    buckets = await _probation_buckets()
    total = sum(len(v) for v in buckets.values())
    lines = ["🧪 <b>Sinov / o'rganish muddati</b>", "━━━━━━━━━━━━"]
    for key, icon, title, _ in PROBATION_SECTIONS:
        lines.append(f"{icon} {title}: <b>{len(buckets[key])}</b>")
    if not total:
        lines.append(
            "\nHozircha sinov muddatidagi xodim yo'q. Arizani «🧪 Sinovga qabul» "
            "yoki «🎓 O'rganuvchi» qilib qabul qilganingizda shu yerda chiqadi."
        )
    else:
        lines.append("\nXodimni tanlang — kartochkada amallar (doimiy qilish, "
                     "uzaytirish, ishga keldi) bor.")
    await message.answer("\n".join(lines), reply_markup=kb.probation_panel_kb())
    for key, icon, title, hint in PROBATION_SECTIONS:
        rows = buckets[key]
        if not rows:
            continue
        shown = rows[:50]
        more = f"\n… va yana {len(rows) - 50} ta" if len(rows) > 50 else ""
        await message.answer(
            f"{icon} <b>{title}</b> — {len(rows)} ta\n<i>{hint}</i>{more}",
            reply_markup=kb.probations_list_kb(shown, mark=icon),
        )


@router.callback_query(F.data == "probarch")
async def probation_archive(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rows = await q.list_probations(
        statuses=("passed", "no_show", "dismissed", "replaced"),
        limit=25, newest_first=True,
    )
    await call.answer()
    if not rows:
        await call.message.answer("🗂 Arxiv bo'sh — yakunlangan sinov muddati yo'q.")
        return
    await call.message.answer(
        "🗂 <b>Yakunlangan sinov / o'rganish muddatlari</b> (oxirgi 25 ta)\n"
        "✅ doimiy · ❌ kelmadi · 🚫 bo'shatilgan · 🔄 qayta qabul",
        reply_markup=kb.probations_list_kb(rows, mark="🗂"),
    )


async def _send_probation_card(target, p):
    await target.answer(probation_text(p), reply_markup=kb.probation_actions_kb(p))


@router.callback_query(F.data.startswith("probview:"))
async def probation_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    pid = int(call.data.split(":")[1])
    p = await q.get_probation(pid)
    if not p:
        await call.answer("Topilmadi.", show_alert=True)
        return
    await _send_probation_card(call.message, p)
    await call.answer()


@router.callback_query(F.data.startswith("probnudge:"))
async def probation_nudge_manager(call: CallbackQuery, bot: Bot):
    """«🔔 Rahbarga qayta yuborish» — «Ishga keldi?» so'rovini rahbarga qayta jo'natadi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    pid = int(call.data.split(":")[1])
    p = await q.get_probation(pid)
    if not p or p.get("status") != "awaiting":
        await call.answer("Bu xodim endi kutilayotganlar ro'yxatida emas.", show_alert=True)
        return
    manager_ids = await q.branch_manager_tg_ids(p.get("branch_id"))
    if not manager_ids:
        await call.answer(
            "Bu filialga rahbar biriktirilmagan — «✅ Ishga keldi (HR tasdiqlaydi)» "
            "tugmasi bilan o'zingiz tasdiqlang.", show_alert=True,
        )
        return
    # Eski so'rov xabarlarini yopib, yangisini yuboramiz (HR dagi xabar qoladi)
    await close_request_notices(bot, "prob_arrival", pid, keep_chat_id=call.from_user.id)
    noun = "o'rganuvchi" if p.get("kind") == "learner" else "sinov muddati"
    sent = await broadcast_request(
        bot, "prob_arrival", pid, manager_ids,
        f"🔔 <b>Eslatma: {noun} xodimi ishga keldimi?</b>\n\n"
        f"👤 <b>{p.get('full_name') or '-'}</b>\n"
        f"💼 Lavozim: {p.get('position') or '-'}\n"
        f"🏢 Filial: {p.get('branch_name') or '-'}\n"
        f"📅 Ishga chiqishi kerak edi: <b>{iso_to_display(p.get('start_date'))}</b>\n\n"
        "Kelgan bo'lsa «✅ Ishga keldi» ni bosing — shundagina u xodimlar "
        "ro'yxatiga qo'shiladi. Kelmagan bo'lsa «❌ Kelmadi» ni bosing.",
        reply_markup=kb.probation_arrival_kb(pid),
    )
    if sent:
        await call.answer(f"Rahbarga qayta yuborildi ✅ ({sent} ta)", show_alert=True)
    else:
        await call.answer(
            "Rahbarga yetib bormadi (botni bloklagan bo'lishi mumkin) — o'zingiz "
            "tasdiqlang.", show_alert=True,
        )


@router.callback_query(F.data.startswith("probpass:"))
async def probation_pass_ask(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    pid = int(call.data.split(":")[1])
    p = await q.get_probation(pid)
    if not p or p.get("status") not in ("active", "finished"):
        await call.answer("Bu yozuv uchun amal endi mavjud emas.", show_alert=True)
        return
    noun = "o'rganish" if p.get("kind") == "learner" else "sinov"
    await call.message.answer(
        f"✅ <b>{p.get('full_name') or '-'}</b> — {noun} muvaffaqiyatli o'tdimi?\n\n"
        "Tasdiqlasangiz xodim <b>doimiy xodim</b> bo'ladi (maqomi «🟢 Doimiy xodim»), "
        "sinov yozuvi yopiladi va xodimga xabar boradi.",
        reply_markup=kb.probation_pass_confirm_kb(pid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("probpassok:"))
async def probation_pass_confirm(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    pid = int(call.data.split(":")[1])
    me = await actor(call.from_user.id)
    if not await q.probation_make_permanent(pid, me["id"]):
        p = await q.get_probation(pid)
        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        who = (p or {}).get("decided_by_name")
        st = probation_state_label(p) if p else "topilmadi"
        await call.answer(
            (f"Allaqachon ko'rib chiqilgan: {st}" + (f" — {who}" if who else ""))[:200],
            show_alert=True,
        )
        return
    p = await q.get_probation(pid)
    await q.add_log(call.from_user.id, me["full_name"], "sinov_doimiy",
                    f"muddat #{pid} · {p.get('full_name')}")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ <b>{p.get('full_name')}</b> endi <b>doimiy xodim</b>.\n"
        f"🏢 Filial: {p.get('branch_name') or '-'}"
    )
    await call.answer("Doimiy xodim ✅")
    if p.get("employee_tg"):
        await safe_send(
            bot, p["employee_tg"],
            "🎉 <b>Tabriklaymiz!</b>\n\n"
            f"Siz {'o`rganish' if p.get('kind') == 'learner' else 'sinov'} muddatini "
            "muvaffaqiyatli o'tdingiz va <b>doimiy xodim</b> sifatida qabul "
            "qilindingiz. Omad! 🌿",
        )
    for tid in await q.branch_manager_tg_ids(p.get("branch_id")):
        await safe_send(
            bot, tid,
            f"✅ <b>{p.get('full_name')}</b> sinov muddatini o'tdi va doimiy xodim "
            f"qilindi (HR: {me['full_name']}).",
        )


@router.callback_query(F.data.startswith("probext:"))
async def probation_extend_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    pid = int(call.data.split(":")[1])
    p = await q.get_probation(pid)
    if not p or p.get("status") not in ("active", "finished"):
        await call.answer("Bu yozuv uchun amal endi mavjud emas.", show_alert=True)
        return
    await state.set_state(ProbationExtendForm.days)
    await state.update_data(ext_pid=pid)
    await call.message.answer(
        f"🔁 <b>Muddatni uzaytirish</b> — {p.get('full_name') or '-'}\n"
        f"🏁 Hozirgi tugash sanasi: <b>{iso_to_display(p.get('end_date'))}</b>\n\n"
        "Necha <b>kun</b>ga uzaytiramiz? Faqat son yuboring (masalan: <b>7</b>).\n"
        "Muddat tugagan bo'lsa — bugundan boshlab hisoblanadi."
    )
    await call.answer()


@router.message(ProbationExtendForm.days, F.text)
async def probation_extend_finish(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    raw = message.text.strip()
    if not raw.isdigit() or not (1 <= int(raw) <= 365):
        await message.answer("❗️ 1 dan 365 gacha son yuboring (masalan: 7).")
        return
    n = int(raw)
    data = await state.get_data()
    await state.clear()
    pid = data.get("ext_pid")
    p = await q.get_probation(pid) if pid else None
    if not p:
        await message.answer("Yozuv topilmadi.")
        return
    # Tugash sanasidan (yoki muddat o'tib ketgan bo'lsa — kechadan) N kun keyin
    yesterday = add_days_iso(today_tk().isoformat(), -1)
    base = max(p.get("end_date") or yesterday, yesterday)
    new_end = add_days_iso(base, n)
    try:
        new_days = days_between_iso(p.get("start_date"), new_end) + 1
    except Exception:
        new_days = (p.get("days") or 15) + n
    me = await actor(message.from_user.id)
    if not await q.probation_extend(pid, new_end, new_days, me["id"]):
        await message.answer("⚠️ Bu yozuv endi uzaytirib bo'lmaydigan holatda.")
        return
    await q.add_log(message.from_user.id, me["full_name"], "sinov_uzaytirildi",
                    f"muddat #{pid} · +{n} kun · {new_end}")
    p = await q.get_probation(pid)
    await message.answer(
        f"🔁 Muddat uzaytirildi: <b>+{n} kun</b>\n"
        f"🏁 Yangi tugash sanasi: <b>{iso_to_display(new_end)}</b>"
    )
    await _send_probation_card(message, p)
    noun = "O'rganish" if p.get("kind") == "learner" else "Sinov"
    if p.get("employee_tg"):
        await safe_send(
            bot, p["employee_tg"],
            f"ℹ️ <b>{noun} muddatingiz uzaytirildi</b>\n\n"
            f"🏁 Yangi tugash sanasi: <b>{iso_to_display(new_end)}</b>",
        )


@router.callback_query(F.data.startswith("probpassno:"))
async def probation_pass_cancel(call: CallbackQuery):
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.answer("Bekor qilindi")


# ------- Rad etish -------
@router.callback_query(F.data.startswith("apprej:"))
async def app_reject_start(call: CallbackQuery):
    """Rad etish — avval javob turini tanlaymiz: tayyor matn yoki o'z sababi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a:
        await call.answer("Ariza topilmadi.", show_alert=True)
        return
    await call.message.answer(
        f"❌ <b>Ariza #{aid} — {a.get('full_name') or '-'}</b>\n\n"
        "Nomzodga qanday javob yuborilsin?",
        reply_markup=kb.reject_reason_kb(aid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("apprejlist:"))
async def app_reject_list(call: CallbackQuery):
    """Tayyor rad javoblari ro'yxatini ko'rsatadi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    try:
        await call.message.edit_reply_markup(reply_markup=kb.reject_templates_kb(aid))
    except Exception:
        await call.message.answer(
            "📋 Tayyor javoblardan birini tanlang:",
            reply_markup=kb.reject_templates_kb(aid),
        )
    await call.answer()


@router.callback_query(F.data.startswith("apprejback:"))
async def app_reject_back(call: CallbackQuery):
    """Tayyor javoblar ro'yxatidan asosiy rad menyusiga qaytish."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    try:
        await call.message.edit_reply_markup(reply_markup=kb.reject_reason_kb(aid))
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("apprejpick:"))
async def app_reject_pick(call: CallbackQuery, bot: Bot):
    """Tanlangan tayyor javob bilan arizani rad etadi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    from utils import REJECT_REASON_TEMPLATES
    _, aid, key = call.data.split(":")
    aid = int(aid)
    tpl = REJECT_REASON_TEMPLATES.get(key)
    if not tpl:
        await call.answer("Javob topilmadi.", show_alert=True)
        return
    label, text = tpl
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    me = await actor(call.from_user.id)
    await _do_reject(
        bot, call.message, me, aid, text,
        comment=f"Tayyor rad javobi: {label}",
    )
    await call.answer("Rad etildi")


async def _do_reject(bot: Bot, target, me, aid, notice, comment=None):
    """Arizani rad etadi va nomzodga `notice` matnini yuboradi.

    Nomzodga yuborilgan to'liq javob matni kartochkada ko'rinishi uchun
    izoh sifatida saqlanadi (qaysi tayyor javob tanlangani + to'liq matn).

    target — HR ga javob qaytariladigan Message obyekti."""
    await q.set_application_status(aid, ST_REJECTED, handled_by=me["id"])
    # Kartochkada «nima sababdan rad etilgani» ko'rinsin — to'liq javobni saqlaymiz
    if comment:
        saved = f"{comment}\n— — — — —\n{notice}"
    else:
        saved = notice
    await q.set_application_comment(aid, saved)
    a = await q.get_application(aid)
    if not a:
        await target.answer("Ariza topilmadi.")
        return
    # Kanaldagi post statusini «❌ Rad etilgan» ga yangilaymiz
    await update_application_channel(bot, a)
    await q.add_log(me["tg_id"], me["full_name"], "ariza_rad", f"Ariza #{aid}")
    delivered = False
    if a.get("applicant_tg"):
        delivered = await safe_send(bot, a["applicant_tg"], notice)
    status = "📨 Nomzodga yuborildi." if delivered else "⚠️ Nomzodga yetkazilmadi."
    await target.answer(f"❌ Ariza #{aid} — <b>rad etildi</b>.\n{status}")


@router.callback_query(F.data.startswith("apprejt:"))
async def app_reject_template(call: CallbackQuery, bot: Bot):
    """Tayyor javob bilan rad etish (lotincha / kirillcha)."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, aid, lang = call.data.split(":")
    aid = int(aid)
    label, text = await effective_reject_template(lang)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    me = await actor(call.from_user.id)
    await _do_reject(
        bot, call.message, me, aid, text,
        comment=f"Standart rad javobi ({label})",
    )
    await call.answer("Rad etildi")


@router.callback_query(F.data.startswith("apprejw:"))
async def app_reject_write(call: CallbackQuery, state: FSMContext):
    """HR sababni o'zi yozadi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    await state.update_data(reject_aid=aid)
    await state.set_state(RejectForm.reason)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        "✍️ Rad etish sababini yozing (nomzodga yuboriladi). "
        "Sababsiz bo'lsa «-» deb yozing:"
    )
    await call.answer()


@router.message(RejectForm.reason, F.text)
async def app_reject_finish(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    aid = data.get("reject_aid")
    await state.clear()
    me = await actor(message.from_user.id)
    reason = message.text.strip()
    a = await q.get_application(aid)
    title = a.get("vacancy_title") if a else "-"
    extra = f"\n\nSabab: {reason}" if reason and reason != "-" else ""
    notice = (
        f"😔 «{title}» vakansiyasi bo'yicha arizangiz bu safar ma'qullanmadi."
        f"{extra}\n\n"
        "Boshqa vakansiyalarga ariza topshirishingiz mumkin. Omad tilaymiz!"
    )
    await _do_reject(
        bot, message, me, aid, notice,
        comment=reason if reason and reason != "-" else None,
    )


# ------- Tayyor javob matnini tahrirlash -------
LANG_TITLES = {"lat": "Lotincha", "cyr": "Кириллча"}


@router.callback_query(F.data == "rejtpl:menu")
async def reject_template_menu(call: CallbackQuery, state: FSMContext):
    """Tayyor rad javobi matnini boshqarish menyusi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await state.clear()
    lat_label, lat_text = await effective_reject_template("lat")
    cyr_label, cyr_text = await effective_reject_template("cyr")
    lat_custom = "✍️ tahrirlangan" if await q.get_reject_template("lat") else "📄 standart"
    cyr_custom = "✍️ tahrirlangan" if await q.get_reject_template("cyr") else "📄 standart"
    await call.message.answer(
        "✏️ <b>Rad etish — tayyor javob matni</b>\n\n"
        "Nomzod arizasi rad etilganda unga yuboriladigan matn. "
        "Uni istalgan vaqt o'zgartirishingiz yoki to'ldirishingiz mumkin.\n\n"
        f"🔤 <b>Lotincha</b> ({lat_custom}):\n<i>{_short(lat_text)}</i>\n\n"
        f"🔡 <b>Кириллча</b> ({cyr_custom}):\n<i>{_short(cyr_text)}</i>",
        reply_markup=kb.reject_template_menu_kb(),
    )
    await call.answer()


def _short(text, n=220):
    text = text or ""
    return text if len(text) <= n else text[:n] + "…"


@router.callback_query(F.data.startswith("rejtpl:edit:"))
async def reject_template_edit(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    lang = call.data.split(":")[2]
    label, text = await effective_reject_template(lang)
    await state.update_data(rejtpl_lang=lang)
    await state.set_state(RejectTemplateForm.text)
    await call.message.answer(
        f"✍️ <b>{LANG_TITLES.get(lang, lang)} tayyor javob</b>\n\n"
        "Hozirgi matn:\n"
        f"<code>{text}</code>\n\n"
        "Yangi matnni to'liq yuboring — u eski matn o'rniga saqlanadi.\n"
        "Bekor qilish uchun «❌ Bekor qilish» deb yozing."
    )
    await call.answer()


@router.message(RejectTemplateForm.text, F.text)
async def reject_template_save(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("rejtpl_lang", "lat")
    await state.clear()
    text = message.text.strip()
    if text in ("❌ Bekor qilish", "❌ Отмена", "/cancel"):
        await message.answer("↩️ Bekor qilindi. Matn o'zgarmadi.")
        return
    await q.set_reject_template(lang, text)
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "rad_javobi_tahrir", LANG_TITLES.get(lang, lang))
    await message.answer(
        f"✅ <b>{LANG_TITLES.get(lang, lang)}</b> tayyor javob yangilandi.\n\n"
        "Bundan keyin arizani rad etganingizda shu matn yuboriladi."
    )


@router.callback_query(F.data == "rejtpl:reset")
async def reject_template_reset_menu(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await call.message.answer(
        "♻️ Qaysi tildagi matnni standart holatga qaytaramiz?",
        reply_markup=kb.reject_template_reset_kb(),
    )
    await call.answer()


@router.callback_query(F.data.startswith("rejtpl:resetdo:"))
async def reject_template_reset_do(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    lang = call.data.split(":")[2]
    await q.set_reject_template(lang, "")  # bo'sh -> standart matn ishlatiladi
    await call.message.answer(
        f"♻️ <b>{LANG_TITLES.get(lang, lang)}</b> matn standart holatga qaytarildi."
    )
    await call.answer("Tiklandi")


# ------- Izoh qoldirish -------
@router.callback_query(F.data.startswith("appcom:"))
async def app_comment_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    await state.update_data(com_aid=aid)
    await state.set_state(CommentForm.text)
    await call.message.answer("📝 Izohingizni yozing (ichki, faqat HR ko'radi):")
    await call.answer()


@router.message(CommentForm.text, F.text)
async def app_comment_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    aid = data.get("com_aid")
    await state.clear()
    await q.set_application_comment(aid, message.text.strip())
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "ariza_izoh", f"Ariza #{aid}")
    await message.answer(f"✅ Izoh saqlandi (Ariza #{aid}).")


# ---------------- FORMA NAZORATI ----------------
@router.message(F.text == "👕 Forma nazorati")
async def hr_uniform(message: Message):
    if not await is_staff(message.from_user.id):
        return
    s = await q.uniform_stats()
    text = (
        "👕 <b>Forma nazorati</b>\n\n"
        f"👥 Jami profil: <b>{s.get('total') or 0}</b>\n"
        f"✅ Formasi bor: <b>{s.get('has_uniform') or 0}</b>\n"
        f"❌ Formasi yo'q: <b>{s.get('no_uniform') or 0}</b>\n"
        f"➖ Noma'lum: <b>{s.get('unknown') or 0}</b>"
    )
    await message.answer(text)
    profiles = await q.list_employee_profiles(uniform_status="no")
    profiles += await q.list_employee_profiles(uniform_status="unknown")
    if not profiles:
        await message.answer("Forma bo'yicha muammo yo'q.")
        return
    await message.answer(
        "Forma kerak yoki noma'lum bo'lgan xodimlar:\n"
        "Batafsil ko'rish uchun xodimni tanlang:",
        reply_markup=kb.employee_profiles_list_kb(profiles[:30], prefix="empview", search_cb="empsrch"),
    )


# ---------------- MA'LUMOT / DIPLOM STATISTIKASI (HR + Direktor) ----------------
@router.message(F.text == "🎓 Diplom statistikasi")
async def education_stats_report(message: Message):
    """Xodimlarning nechtasida diplom bor, nechtasida yo'q — HR va Direktor panelida."""
    user = await q.get_user(message.from_user.id)
    if not user or user["role"] not in (ROLE_HR, ROLE_ADMIN, ROLE_DIRECTOR):
        await message.answer("⛔ Sizda bu hisobotni ko'rish huquqi yo'q.")
        return
    s = await q.education_stats()
    lines = [
        "🎓 <b>Diplom / ma'lumot statistikasi</b>",
        "━━━━━━━━━━━━━━━━",
        f"👥 Jami xodimlar: <b>{s.get('total') or 0}</b>",
        f"✅ Diplomi bor: <b>{s.get('has_diploma') or 0}</b>   "
        f"❌ Yo'q: <b>{s.get('no_diploma') or 0}</b>   "
        f"➖ Noma'lum: <b>{s.get('unknown') or 0}</b>",
    ]
    # Ma'lumot darajasi bo'yicha — farmatsevt / boshqa soha ajratib
    breakdown = await q.education_breakdown()
    buckets = {
        "oliy": {"label": "🎓 Oliy ma'lumot", "pharm": 0, "other": 0},
        "orta_maxsus": {"label": "📘 O'rta maxsus", "pharm": 0, "other": 0},
        "umumiy": {"label": "📗 Umumiy o'rta", "pharm": 0, "other": 0},
        "yoq": {"label": "❌ Diplom yo'q", "pharm": 0, "other": 0},
        "other": {"label": "❔ Boshqa", "pharm": 0, "other": 0},
    }
    incomplete_total = 0
    for r in (breakdown or []):
        edu = r.get("education") or ""
        cnt = r.get("cnt") or 0
        low = edu.lower()
        if "diplom yo" in low or edu.strip().startswith("❌"):
            key = "yoq"
        elif "oliy" in low:
            key = "oliy"
        elif "maxsus" in low:
            key = "orta_maxsus"
        elif "umumiy" in low or "rta ta" in low:
            key = "umumiy"
        else:
            key = "other"
        sub = "pharm" if "farmatsevt" in low else "other"
        buckets[key][sub] += cnt
        if "tugallanmagan" in low:
            incomplete_total += cnt

    lines.append("\n<b>📚 Ma'lumot darajasi bo'yicha:</b>")
    any_level = False
    for key in ("oliy", "orta_maxsus", "umumiy", "yoq", "other"):
        bkt = buckets[key]
        total = bkt["pharm"] + bkt["other"]
        if not total:
            continue
        any_level = True
        detail = ""
        if bkt["pharm"] or bkt["other"]:
            detail = f"  (💊 farmatsevt: <b>{bkt['pharm']}</b> · boshqa: <b>{bkt['other']}</b>)"
        lines.append(f"  {bkt['label']}: <b>{total}</b>{detail}")
    if not any_level:
        lines.append("  <i>Ma'lumot kiritilmagan.</i>")
    if incomplete_total:
        lines.append(f"\n🕓 Shundan tugallanmagan (o'qimoqda): <b>{incomplete_total}</b>")

    by_branch = await q.education_by_branch()
    if by_branch:
        lines.append("\n<b>Filiallar bo'yicha:</b>")
        for r in by_branch:
            lines.append(
                f"  • {r['name']}: ✅ {r.get('has_diploma') or 0} · "
                f"❌ {r.get('no_diploma') or 0} (jami {r.get('total') or 0})"
            )
    await message.answer("\n".join(lines))

    without = await q.list_employees_without_diploma()
    if not without:
        return
    if user["role"] == ROLE_DIRECTOR:
        # Direktorda «empview» kartochkasi ochilmaydi — ro'yxatni matn bilan beramiz
        rows = "\n".join(
            f"  • {w.get('full_name') or w.get('tg_id')}"
            f" · {w.get('position') or '-'} · {w.get('branch_name') or '-'}"
            for w in without[:40]
        )
        await message.answer(
            f"❌ <b>Diplomi yo'q xodimlar</b> — {len(without)} ta\n{rows}"
        )
        return
    await message.answer(
        f"❌ <b>Diplomi yo'q xodimlar</b> — {len(without)} ta\n"
        "Batafsil ko'rish uchun tanlang:",
        reply_markup=kb.employee_profiles_list_kb(without[:30], prefix="empview", search_cb="empsrch"),
    )


@router.callback_query(F.data.startswith("empview:"))
async def employee_profile_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    # Jarima yozish (moliyaga boradi) + farmatsevt bo'lsa «Forma bor/yo'q»
    await send_employee_profile(
        call.message, profile, reply_markup=kb.hr_employee_kb(uid, profile)
    )
    await call.answer()


# ---------------- HR TASHABBUSLI ISHDAN BO'SHATISH ----------------
# HR paneldan: «🚫 Ishdan bo'shatish» -> filial -> xodim -> profil -> tasdiq.
# Rahbar so'roviga (staff.py -> tacc/trej) o'xshaydi, lekin bu yerda tashabbus
# HR da: xodim to'g'ridan-to'g'ri bo'shatiladi, xabar filial rahbari va IT ga boradi.

async def _notify_it_users(bot: Bot, text: str):
    """Barcha IT xodim va adminlarga xabar (takrorsiz)."""
    ids = set(await q.all_user_tg_ids(role=ROLE_IT))
    ids |= set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(bot, tid, text)


@router.message(F.text == "🚫 Ishdan bo'shatish")
async def hr_fire_branches(message: Message):
    if not await is_staff(message.from_user.id):
        return
    branches = await q.list_branches()
    if not branches:
        await message.answer("🏢 Hali filiallar yo'q.")
        return
    await message.answer(
        "🚫 <b>Ishdan bo'shatish</b>\n"
        "━━━━━━━━━━━━━\n"
        "Amalni kimga qo'llaymiz?\n\n"
        "👤 <b>Bitta xodim</b> — filial tanlanib, undan bitta xodim bo'shatiladi.\n"
        "👥 <b>Butun filial</b> — tanlangan filialdagi hamma xodim birdan.",
        reply_markup=kb.hr_fire_mode_kb(),
    )


@router.callback_query(F.data.startswith("hrfmode:"))
async def hr_fire_mode(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    mode = call.data.split(":")[1]
    branches = await q.list_branches()
    if not branches:
        await call.answer("Filiallar yo'q.", show_alert=True)
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    if mode == "all":
        head = ("👥 <b>Butun filial</b>\n\nQaysi filialning <b>hamma</b> xodimini "
                "ishdan bo'shatamiz? Filialni tanlang:")
    else:
        head = ("👤 <b>Bitta xodim</b>\n\nAvval filialni tanlang — so'ng o'sha "
                "filial xodimlari ro'yxati chiqadi:")
    await call.message.answer(head, reply_markup=kb.hr_fire_branch_kb(branches, mode=mode))
    await call.answer()


@router.callback_query(F.data.startswith("hrfallbr:"))
async def hr_fire_all_branch(call: CallbackQuery):
    """Butun filial tanlandi — nechta xodim borligini ko'rsatib tasdiq so'raymiz."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    branch = await q.get_branch(bid)
    bname = branch["name"] if branch else f"#{bid}"
    employees = await q.list_employee_profiles(branch_id=bid)
    if not employees:
        await call.message.answer(f"🏢 <b>{bname}</b> filialida xodim yo'q.")
        await call.answer()
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    names = "\n".join(
        f"  • {e.get('full_name') or e.get('tg_id')}" for e in employees[:30]
    )
    more = f"\n  … va yana {len(employees) - 30} ta" if len(employees) > 30 else ""
    await call.message.answer(
        f"⚠️ <b>DIQQAT — butun filialni ishdan bo'shatish!</b>\n"
        "━━━━━━━━━━━━━\n"
        f"🏢 Filial: <b>{bname}</b>\n"
        f"👥 Ishdan bo'shatiladigan xodimlar: <b>{len(employees)}</b> ta\n\n"
        f"{names}{more}\n\n"
        "Bu amalni <b>orqaga qaytarib bo'lmaydi</b>. Hammasini bo'shatasizmi?",
        reply_markup=kb.hr_fire_all_confirm_kb(bid),
    )
    await call.answer()


@router.callback_query(F.data == "hrfallno")
async def hr_fire_all_cancel(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer("❌ Bekor qilindi. Hech kim ishdan bo'shatilmadi.")
    await call.answer("Bekor qilindi")


@router.callback_query(F.data.startswith("hrfallyes:"))
async def hr_fire_all_confirm(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    branch = await q.get_branch(bid)
    bname = branch["name"] if branch else f"#{bid}"
    me = await actor(call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.answer("Bajarilmoqda…")
    # Kadrlar harakati yozuvlari — profil o'chishidan OLDIN
    victims = await q.list_employee_profiles(branch_id=bid)
    for v in victims:
        await q.add_hr_event(
            "left", user_id=v["user_id"], full_name=v.get("full_name"),
            branch_id=bid, details=f"HR: butun «{bname}» filiali bo'shatildi",
            created_by=me["id"] if me else None,
        )
    fired = await q.fire_all_in_branch(bid)
    await q.add_log(
        call.from_user.id, me["full_name"] if me else "?",
        "butun_filial_ishdan_boshatildi", f"{bname}: {len(fired)} ta",
    )
    # Bo'shatilgan xodimlarga xabar
    for v in fired:
        if v.get("tg_id"):
            await safe_send(
                bot, v["tg_id"],
                "ℹ️ Siz ishdan bo'shatildingiz. Batafsil ma'lumot uchun HR bilan "
                "bog'laning.",
            )
    # IT/adminlarga xabar
    await _notify_it_users(
        bot,
        f"🚫 <b>Butun filial ishdan bo'shatildi</b>\n"
        f"🏢 {bname}\n👥 {len(fired)} ta xodim\n"
        f"👤 Bajardi: {me['full_name'] if me else '?'}",
    )
    await call.message.answer(
        f"✅ <b>{bname}</b> filialidagi <b>{len(fired)}</b> ta xodim ishdan "
        "bo'shatildi."
    )


@router.callback_query(F.data.startswith("hrfbr:"))
async def hr_fire_by_branch(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    branch = await q.get_branch(bid)
    branch_name = branch["name"] if branch else "—"
    employees = await q.list_employee_profiles(branch_id=bid)
    if not employees:
        await call.message.answer(
            f"🏢 <b>{branch_name}</b> filialida ishdan bo'shatiladigan "
            "xodim profili yo'q."
        )
        await call.answer()
        return
    await call.message.answer(
        f"🏢 <b>{branch_name}</b>\n"
        "━━━━━━━━━━━━━\n"
        f"👥 Xodimlar: <b>{len(employees)}</b> ta\n\n"
        "Ishdan bo'shatmoqchi bo'lgan xodimni tanlang:",
        reply_markup=kb.hr_fire_employees_kb(employees[:30]),
    )
    await call.answer()


@router.callback_query(F.data.startswith("hrfemp:"))
async def hr_fire_employee_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    await send_employee_profile(
        call.message, profile,
        prefix="🚫 <b>Ishdan bo'shatish</b> — xodim ma'lumotlari:",
        reply_markup=kb.hr_fire_start_kb(uid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("hrfask:"))
async def hr_fire_ask(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        "⚠️ <b>Ishdan bo'shatishni tasdiqlaysizmi?</b>\n"
        "━━━━━━━━━━━━━\n"
        f"👤 Xodim: <b>{profile.get('full_name') or '-'}</b>\n"
        f"💼 Lavozim: {profile.get('position') or '-'}\n"
        f"🏢 Filial: {profile.get('branch_name') or '—'}\n\n"
        "Tasdiqlasangiz — xodim <b>darhol ishdan bo'shatiladi</b> va bu haqda "
        "filial rahbari hamda IT bo'limiga xabar yuboriladi.",
        reply_markup=kb.hr_fire_confirm_kb(uid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("hrfno:"))
async def hr_fire_cancel(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer("❌ Bekor qilindi. Xodim ishdan bo'shatilmadi.")
    await call.answer("Bekor qilindi")


@router.callback_query(F.data.startswith("hrfyes:"))
async def hr_fire_confirm(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi (allaqachon bo'shatilgan bo'lishi mumkin).",
                          show_alert=True)
        return
    me = await actor(call.from_user.id)
    emp_name = profile.get("full_name") or "Xodim"
    emp_tg = profile.get("tg_id")
    branch_id = profile.get("branch_id")
    branch_name = profile.get("branch_name") or "—"
    position = profile.get("position") or "-"

    # Kadrlar harakati (IT hisoboti) — profil o'chishidan OLDIN yozamiz
    await q.add_hr_event(
        "left", user_id=uid, full_name=emp_name, branch_id=branch_id,
        details="HR tomonidan ishdan bo'shatildi", created_by=me["id"] if me else None,
    )
    # Xodimni ishdan bo'shatamiz (profil arxivga ko'chadi, rol nomzodga qaytadi)
    await q.fire_employee(
        uid, reason="HR tomonidan ishdan bo'shatildi",
        dismissed_by=me["id"] if me else None,
    )
    await q.add_log(
        call.from_user.id, me["full_name"] if me else "?",
        "hr_ishdan_boshatdi", f"{emp_name} · {branch_name}",
    )
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        "✅ <b>Ishdan bo'shatildi</b>\n"
        "━━━━━━━━━━━━━\n"
        f"👤 Xodim: <b>{emp_name}</b>\n"
        f"🏢 Filial: {branch_name}\n\n"
        "📨 Filial rahbari va IT bo'limi xabardor qilindi."
    )
    await call.answer("Ishdan bo'shatildi ✅")

    # Xodimning o'ziga xabar
    if emp_tg:
        await safe_send(
            bot, emp_tg,
            f"😔 Hurmatli <b>{emp_name}</b>!\n\n"
            "Afsuski, siz HR bo'limi tomonidan ishdan bo'shatildingiz.\n"
            "Ko'rsatgan mehnatingiz uchun rahmat! 🙏",
            reply_markup=kb.main_menu(ROLE_CANDIDATE),
        )
    # Filial rahbariga xabar
    mgr_ids = await q.branch_manager_tg_ids(branch_id) if branch_id else []
    for tid in mgr_ids:
        await safe_send(
            bot, tid,
            "🚫 <b>Xodim ishdan bo'shatildi</b>\n"
            "━━━━━━━━━━━━━\n"
            f"Sizning <b>{branch_name}</b> filialingizdan <b>{emp_name}</b> "
            "(👤 " + position + ") xodim <b>HR bo'limi tomonidan</b> ishdan "
            "bo'shatildi.",
        )
    # IT bo'limiga xabar
    await _notify_it_users(
        bot,
        "🚫 <b>Xodim ishdan bo'shatildi (HR)</b>\n"
        "━━━━━━━━━━━━━\n"
        f"👤 Xodim: <b>{emp_name}</b>\n"
        f"💼 Lavozim: {position}\n"
        f"🏢 Filial: {branch_name}\n"
        f"🧑‍💼 Bo'shatdi: {me['full_name'] if me else '-'} (HR)",
    )


# ================= ISHDAN BO'SHAGANLAR (arxiv + ishga qayta olish) =================
def _dismissed_card(rec):
    """Bo'shatilgan xodim kartochkasi: boshida yuborgan/oldingi ma'lumotlari."""
    prof = rec.get("profile") or {}
    body = employee_profile_text(prof) if prof else (
        f"👤 <b>{rec.get('full_name') or '-'}</b>"
    )
    tail = [
        "",
        "━━━━━━━━━━━━",
        "🚫 <b>Ishdan bo'shatilgan</b>",
        f"🏢 Oldingi filial: <b>{rec.get('branch_name') or '—'}</b>",
        f"💰 Oldingi maosh: <b>{rec.get('monthly_salary') or '—'}</b>",
    ]
    if rec.get("reason"):
        tail.append(f"✍️ Sabab: {rec['reason']}")
    if rec.get("dismissed_at"):
        tail.append(f"🗓 Sana: {rec['dismissed_at']}")
    return body + "\n" + "\n".join(tail)


@router.message(F.text == "🧑‍💼 Ishdan bo'shaganlar")
async def dismissed_menu(message: Message, state: FSMContext):
    await state.clear()
    if not await is_staff(message.from_user.id):
        return
    rows = await q.list_dismissed_employees(limit=100)
    await message.answer(
        "🧑‍💼 <b>Ishdan bo'shaganlar</b>\n"
        "━━━━━━━━━━━━\n"
        f"Jami arxivda: <b>{len(rows)}</b> ta\n\n"
        "Xodimni filial yoki ism bo'yicha qidiring, kartochkaga kirib "
        "«♻️ Ishga qayta olish» tugmasi orqali qayta ishga oling.",
        reply_markup=kb.dismissed_root_kb(),
    )


async def _dismissed_show_list(target, rows, back_cb="dis:root", header=None):
    if not rows:
        await target.answer("🗂 Bu bo'yicha bo'shatilgan xodim topilmadi.")
        return
    await target.answer(
        header or f"🧑‍💼 <b>Bo'shatilganlar</b> — {len(rows)} ta\nTanlang:",
        reply_markup=kb.dismissed_list_kb(rows, back_cb=back_cb),
    )


@router.callback_query(F.data == "dis:root")
async def dismissed_root(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await state.clear()
    await call.message.answer(
        "🧑‍💼 <b>Ishdan bo'shaganlar</b>\nQidiruv turini tanlang:",
        reply_markup=kb.dismissed_root_kb(),
    )
    await call.answer()


@router.callback_query(F.data == "dis:all")
async def dismissed_all(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rows = await q.list_dismissed_employees(limit=100)
    await _dismissed_show_list(call.message, rows)
    await call.answer()


@router.callback_query(F.data == "dis:branches")
async def dismissed_branches(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    branches = await q.dismissed_branches()
    if not branches:
        await call.message.answer("🗂 Hozircha bo'shatilgan xodim yo'q.")
        await call.answer()
        return
    await call.message.answer(
        "🏢 <b>Filial bo'yicha</b>\nQaysi filial bo'shaganlarini ko'rasiz?",
        reply_markup=kb.dismissed_branches_kb(branches),
    )
    await call.answer()


@router.callback_query(F.data.startswith("dis:br:"))
async def dismissed_by_branch(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[2]) or None
    rows = await q.list_dismissed_employees(branch_id=bid, limit=100)
    await _dismissed_show_list(call.message, rows, back_cb="dis:branches")
    await call.answer()


@router.callback_query(F.data == "dis:search")
async def dismissed_search_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await state.set_state(DismissedForm.search)
    await call.message.answer(
        "🔍 Ishdan bo'shagan xodimning <b>ismini</b> (yoki bir qismini) yozing:"
    )
    await call.answer()


@router.message(DismissedForm.search, F.text)
async def dismissed_search_run(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    await state.clear()
    rows = await q.list_dismissed_employees(search=message.text, limit=100)
    await _dismissed_show_list(
        message, rows,
        header=f"🔍 <b>«{message.text.strip()}»</b> bo'yicha: {len(rows)} ta",
    )


@router.callback_query(F.data.startswith("dis:view:"))
async def dismissed_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    did = int(call.data.split(":")[2])
    rec = await q.get_dismissed_record(did)
    if not rec:
        await call.answer("Yozuv topilmadi.", show_alert=True)
        return
    prof = rec.get("profile") or {}
    photo = prof.get("photo_file_id")
    text = _dismissed_card(rec)
    if photo:
        try:
            await call.message.answer_photo(
                photo, caption=text, reply_markup=kb.dismissed_view_kb(did)
            )
            await call.answer()
            return
        except Exception:
            pass
    await call.message.answer(text, reply_markup=kb.dismissed_view_kb(did))
    await call.answer()


@router.callback_query(F.data.startswith("dis:rehire:"))
async def dismissed_rehire_start(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    did = int(call.data.split(":")[2])
    rec = await q.get_dismissed_record(did)
    if not rec:
        await call.answer("Yozuv topilmadi.", show_alert=True)
        return
    if rec.get("rehired"):
        await call.answer("Bu xodim allaqachon ishga qaytarilgan.", show_alert=True)
        return
    branches = await q.list_branches()
    if not branches:
        await call.answer("Avval filial qo'shing.", show_alert=True)
        return
    await call.message.answer(
        f"♻️ <b>Ishga qayta olish</b> — {rec.get('full_name') or '-'}\n"
        f"🏢 Oldingi filiali: <b>{rec.get('branch_name') or '—'}</b>\n\n"
        "Qaysi filialga qayta olamiz? (oldingisi ✅ bilan)",
        reply_markup=kb.dismissed_rehire_branch_kb(
            did, branches, prev_branch_id=rec.get("branch_id")
        ),
    )
    await call.answer()


@router.callback_query(F.data.startswith("dis:rb:"))
async def dismissed_rehire_branch(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, _, did, bid = call.data.split(":")
    did, bid = int(did), int(bid)
    rec = await q.get_dismissed_record(did)
    if not rec or rec.get("rehired"):
        await call.answer("Yozuv topilmadi yoki allaqachon qaytarilgan.", show_alert=True)
        return
    branch = await q.get_branch(bid)
    await state.set_state(DismissedForm.rehire_salary)
    await state.update_data(dis_did=did, dis_branch=bid)
    await call.message.answer(
        f"💰 <b>Yangi maosh</b>\n"
        f"👤 {rec.get('full_name') or '-'}\n"
        f"🏢 Filial: <b>{branch['name'] if branch else '—'}</b>\n"
        f"💵 Oldingi maoshi: <b>{rec.get('monthly_salary') or '—'}</b>\n\n"
        "Yangi maoshni kiriting (masalan: <b>3 500 000</b>):"
    )
    await call.answer()


@router.message(DismissedForm.rehire_salary, F.text)
async def dismissed_rehire_finish(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    await state.clear()
    did = data.get("dis_did")
    bid = data.get("dis_branch")
    salary = message.text.strip()
    rec = await q.get_dismissed_record(did)
    if not rec or rec.get("rehired"):
        await message.answer("⚠️ Yozuv topilmadi yoki allaqachon qaytarilgan.")
        return
    prof = rec.get("profile") or {}
    role = rec.get("role") or prof.get("role") or ROLE_EMPLOYEE
    uid = rec.get("user_id")
    branch = await q.get_branch(bid)
    me = await actor(message.from_user.id)

    # Rol + filialni tiklaymiz, so'ng profilni yangi maosh bilan qayta yaratamiz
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
    await q.mark_dismissed_rehired(did)
    await q.add_hr_event(
        "hired", user_id=uid, full_name=rec.get("full_name"), branch_id=bid,
        details="Ishga qayta olindi", created_by=me["id"] if me else None,
    )
    await q.add_log(
        message.from_user.id, me["full_name"] if me else "?",
        "ishga_qayta_oldi",
        f"{rec.get('full_name')} · {branch['name'] if branch else bid} · {salary}",
    )
    await message.answer(
        "✅ <b>Ishga qayta olindi!</b>\n"
        "━━━━━━━━━━━━\n"
        f"👤 Xodim: <b>{rec.get('full_name') or '-'}</b>\n"
        f"🏢 Filial: <b>{branch['name'] if branch else '—'}</b>\n"
        f"💼 Lavozim: {prof.get('position') or '-'}\n"
        f"💰 Yangi maosh: <b>{salary}</b>",
    )
    if rec.get("tg_id"):
        await safe_send(
            bot, rec["tg_id"],
            "🎉 <b>Xush kelibsiz!</b>\n\n"
            "Siz Gulnora Farm jamoasiga <b>qayta qabul qilindingiz</b>.\n"
            f"🏢 Filial: <b>{branch['name'] if branch else '—'}</b>\n"
            f"💰 Maosh: <b>{salary}</b>\n\n"
            "Menyuni yangilash uchun /start bosing.",
            reply_markup=kb.main_menu(role),
        )


@router.callback_query(F.data.startswith("ufset:"))
async def uniform_set(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, uid, status = call.data.split(":")
    uid = int(uid)
    await q.update_uniform_status(uid, status)
    profile = await q.get_employee_profile(uid)
    me = await actor(call.from_user.id)
    await q.add_log(call.from_user.id, me["full_name"], "forma_yangilandi", f"{uid} -> {status}")
    await call.answer("Forma holati yangilandi ✅")
    if profile:
        status_text = "bor" if status == "yes" else "yo'q"
        await call.message.answer("✅ Yangilandi:\n\n" + employee_profile_text(profile))
        await safe_send(
            bot, profile["tg_id"],
            f"👕 Forma holatingiz yangilandi: <b>{status_text}</b>."
        )


# ---------------- FARMATSEVTLAR: OYLIK VA JARIMA ----------------
@router.message(F.text == "💊 Farmatsevtlar")
async def hr_pharmacists(message: Message):
    if not await is_staff(message.from_user.id):
        return
    profiles = await q.list_employee_profiles(role=ROLE_PHARMACIST)
    if not profiles:
        await message.answer("Hali farmatsevt profillari yo'q.")
        return
    await message.answer(
        f"💊 <b>Farmatsevtlar</b>\n\nJami: <b>{len(profiles)}</b> ta\n"
        "Boshqarish uchun farmatsevtni tanlang:",
        reply_markup=kb.employee_profiles_list_kb(profiles, prefix="phview", search_cb="empsrch"),
    )


@router.callback_query(F.data.startswith("phview:"))
async def pharmacist_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Farmatsevt topilmadi.", show_alert=True)
        return
    await send_employee_profile(
        call.message, profile,
        reply_markup=kb.pharmacist_manage_kb(uid, profile.get("uniform_status")),
    )
    await call.answer()


@router.callback_query(F.data.startswith("phsal:"))
async def salary_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    await state.update_data(salary_user_id=uid)
    await state.set_state(SalaryForm.value)
    await call.message.answer("💰 Oylik summasini kiriting. Masalan: <b>4 500 000 so'm</b>")
    await call.answer()


@router.message(SalaryForm.value, F.text)
async def salary_save(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    uid = data.get("salary_user_id")
    await state.clear()
    await q.update_monthly_salary(uid, message.text.strip())
    profile = await q.get_employee_profile(uid)
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "oylik_belgilandi", f"{uid}: {message.text.strip()}")
    await message.answer("✅ Oylik saqlandi.\n\n" + employee_profile_text(profile))
    await safe_send(
        bot, profile["tg_id"],
        f"💰 Sizning oyligingiz belgilandi: <b>{message.text.strip()}</b>."
    )


@router.callback_query(F.data.startswith("phfine:"))
async def fine_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    await state.update_data(fine_user_id=uid)
    await state.set_state(FineForm.amount)
    await call.message.answer("💸 Jarima summasini kiriting. Masalan: <b>100 000 so'm</b>")
    await call.answer()


@router.message(FineForm.amount, F.text)
async def fine_amount(message: Message, state: FSMContext):
    # Avval istalgan matn (masalan «abc», «0») jarima bo'lib saqlanib, xodimga
    # ham shunday yuborilardi — endi faqat musbat summa qabul qilinadi.
    amount = parse_money(message.text)
    if not amount:
        await message.answer("❗️ Summani raqam bilan yozing. Masalan: <b>100 000</b>")
        return
    await state.update_data(fine_amount=fmt_money(amount))
    await state.set_state(FineForm.reason)
    await message.answer("✍️ Jarima sababini yozing:")


@router.message(FineForm.reason, F.text)
async def fine_save(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    uid = data.get("fine_user_id")
    amount = data.get("fine_amount")
    reason = message.text.strip()
    await state.clear()
    me = await actor(message.from_user.id)
    profile = await q.get_employee_profile(uid)
    branch_id = (profile or {}).get("branch_id")
    # HR yozgan jarima — moliyaga tegishli (source='hr'), yakuniy oylikdan ayiriladi
    fid = await q.add_fine(uid, amount, reason, me["id"],
                           branch_id=branch_id, source="hr")
    await q.add_log(message.from_user.id, me["full_name"], "jarima_yozildi", f"{uid}: {amount}")
    await message.answer(
        f"✅ Jarima saqlandi (#{fid}).\n\n"
        "<i>Jarima moliya bo'limiga yuborildi va yakuniy oylikdan ayiriladi.</i>"
    )
    if profile and profile.get("tg_id"):
        await safe_send(
            bot, profile["tg_id"],
            f"💸 Sizga jarima yozildi.\n\n💰 Summa: <b>{amount}</b>\n✍️ Sabab: {reason}"
            "\n\nBu summa oyligingizdan ayiriladi."
        )
    # Moliya bo'limiga xabar — «✅ Ijro etildi» / «🚫 Bekor qilish» tugmalari bilan
    from handlers.fines import notify_finance_new_fine
    await notify_finance_new_fine(bot, fid, "HR bo'limi")


@router.callback_query(F.data.startswith("phfines:"))
async def pharmacist_fines(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    fines = await q.list_fines(uid, include_cancelled=True)
    await call.answer()
    if not fines:
        await call.message.answer("Bu xodimga jarima yozilmagan.")
        return
    await call.message.answer(
        f"💸 <b>Jarimalar</b>\n\nJami: <b>{len(fines)}</b> ta\n"
        "Batafsil ko'rish uchun jarimani tanlang:",
        reply_markup=kb.fines_list_kb(fines, prefix="fineview"),
    )


@router.callback_query(F.data.startswith("fineview:"))
async def fine_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    fid = int(call.data.split(":")[1])
    fine = await q.get_fine(fid)
    if not fine:
        await call.answer("Jarima topilmadi.", show_alert=True)
        return
    await call.message.answer(fine_text(fine))
    await call.answer()


# ---------------- FILIAL RAHBARI SO'ROVLARI ----------------
@router.message(F.text == "📨 Rahbar so'rovlari")
async def manager_requests(message: Message):
    if not await is_staff(message.from_user.id):
        return
    reqs = await q.list_manager_requests(status="new", limit=30)
    title = "📨 <b>Yangi so'rovlar</b>"
    if not reqs:
        reqs = await q.list_manager_requests(limit=10)
        if not reqs:
            await message.answer("Rahbarlardan hali so'rov kelmagan.")
            return
        title = "📨 <b>Oxirgi so'rovlar</b>"
    await message.answer(
        f"{title}\n\nJami: <b>{len(reqs)}</b> ta\n"
        "Batafsil ko'rish uchun so'rovni tanlang:",
        reply_markup=kb.manager_requests_list_kb(reqs, prefix="mrview"),
    )


@router.callback_query(F.data.startswith("mrview:"))
async def manager_request_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    req = await q.get_manager_request(rid)
    if not req:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    markup = kb.manager_request_actions_kb(req["id"], req["kind"]) if req["status"] == "new" else None
    text = manager_request_text(req)
    if req["status"] != "new":
        info = await q.request_handler_info("manager_requests", rid) or {}
        text += "\n" + handled_by_text(info.get("status"), info.get("handler_name"))
    await call.message.answer(text, reply_markup=markup)
    await call.answer()


async def _already_handled(call: CallbackQuery, who=None, table=None, rid=None):
    """So'rov allaqachon ko'rib chiqilgan — tugmalarni olib tashlab, KIM va qanday
    ko'rib chiqqanini aytamiz."""
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    if table and rid:
        info = await q.request_handler_info(table, rid)
        await call.answer(handled_alert_text(info), show_alert=True)
        return
    suffix = f" ({who})" if who else ""
    await call.answer(
        f"Bu so'rov allaqachon boshqa xodim tomonidan ko'rib chiqilgan{suffix}.",
        show_alert=True,
    )


async def _assign_tech_task(call: CallbackQuery, bot: Bot, req, me, rid):
    """HR texnik nosozlikni tasdiqladi — topshiriqni barcha texnik xodimlarga
    yuboradi (media + progressiv tugmalar). Kim birinchi bo'lsa — u egallaydi."""
    task = await q.get_tech_task_by_request(rid)
    if not task:
        await call.message.answer(
            "⚠️ Bu so'rovga bog'liq texnik topshiriq topilmadi."
        )
        await call.answer()
        return
    tid = task["id"]
    # pending_hr -> assigned (ATOMIK)
    await q.approve_tech_task(tid, me["id"])
    task = await q.get_tech_task(tid)

    tech_ids = await q.all_user_tg_ids(role=ROLE_TECH)
    if not tech_ids:
        await call.message.answer(
            f"⚠️ So'rov #{rid} tasdiqlandi, lekin hozircha <b>texnik xodim yo'q</b>.\n"
            "Texnik xodim ro'yxatdan o'tgach, uni «👥 Xodimlar» orqali tasdiqlang — "
            "so'ng bu topshiriqni qayta yuboring."
        )
        await q.add_log(call.from_user.id, me["full_name"], "texnik_tasdiq_texniksiz", f"#{rid}")
        await call.answer("Texnik xodim topilmadi", show_alert=True)
        return

    header = tech_task_text(task, for_tech=True) + (
        "\n\n📎 Muammo tafsiloti (rasm/fayl) quyida 👇\n"
        "Ishni boshlaganingizda va tugatganingizda tugmalarni bosing."
    )
    markup = kb.tech_task_actions_kb(tid, "assigned")
    delivered = 0
    for tid_chat in set(tech_ids):
        try:
            msg = await bot.send_message(tid_chat, header, reply_markup=markup)
        except Exception:
            msg = None
        # Media manbasini (rahbar chatidagi asl xabar) texnik xodimga ko'chiramiz
        if msg is not None and task.get("src_chat_id") and task.get("src_message_id"):
            try:
                await bot.copy_message(
                    chat_id=tid_chat,
                    from_chat_id=task["src_chat_id"],
                    message_id=task["src_message_id"],
                )
            except Exception:
                pass
        if msg is not None:
            delivered += 1
            # Kim topshiriqni olsa — qolganlaridagi tugmalar o'chirilishi uchun yozamiz
            try:
                await q.add_request_notice("tech_task", tid, tid_chat, msg.message_id)
            except Exception:
                pass
    await q.add_log(call.from_user.id, me["full_name"], "texnik_topshiriq_yuborildi",
                    f"#{rid} -> {delivered} texnik")
    # Texnik ishlar kanaliga — OCHIQ kartochka (kim olgani keyin yangilanadi)
    await post_open_tech_task_to_channel(bot, tid)
    await call.message.answer(
        f"✅ So'rov #{rid} tasdiqlandi va <b>{delivered} ta texnik xodimga</b> yuborildi.\n"
        "Ular ishni boshlab/tugatgach sizga xabar keladi."
    )
    await safe_send(
        bot, req["manager_tg"],
        f"✅ Siz yuborgan texnik nosozlik (#{rid}) HR tomonidan tasdiqlandi va "
        "texnik xodimga yuborildi. Ish tugagach sizdan uni baholash so'raladi."
    )
    await call.answer("Yuborildi ✅")


@router.callback_query(F.data.startswith("mracc:"))
async def manager_request_accept(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    req = await q.get_manager_request(rid)
    if not req:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    me = await actor(call.from_user.id)
    # ATOMIK egallash — faqat bitta HR/admin qabul qila oladi
    if not await q.claim_request("manager_requests", rid, "accepted", me["id"], "new"):
        await _already_handled(call, table="manager_requests", rid=rid)
        return
    # Qolgan HR/adminlardagi shu so'rov xabarini o'chiramiz
    await close_request_notices(bot, "manager_request", rid,
                                keep_chat_id=call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    extra = ""
    if req["kind"] == "technical":
        await _assign_tech_task(call, bot, req, me, rid)
        return
    if req["kind"] == "vacancy":
        shift = req.get("shift") or "Kelishiladi"
        # Smena matnidan ish vaqtini ajratib olamiz (qavs ichidagi)
        work_time = shift
        if "(" in shift and ")" in shift:
            work_time = shift[shift.find("(") + 1:shift.find(")")].strip()
        req_lines = [f"Kerakli soni: {req.get('staff_count') or '-'} nafar"]
        if req.get("experience"):
            req_lines.append(f"Tajriba: {req['experience']}")
        if req.get("details"):
            req_lines.append(req["details"])
        vid = await q.add_vacancy(
            {
                "title": req.get("title") or "Yangi xodim",
                "branch_id": req.get("branch_id"),
                "job_type": "Filial rahbari so'rovi",
                "shift": shift,
                "salary": "Kelishiladi",
                "work_time": work_time,
                "staff_count": req.get("staff_count"),
                "experience": req.get("experience"),
                "gender": req.get("gender"),
                "manager_request_id": rid,
                "requirements": "\n".join(req_lines),
                "responsibilities": "HR suhbatida aniqlanadi.",
                "conditions": f"Rahbar so'rovi #{rid} asosida ochildi.",
                "is_active": True,
            },
            created_by=me["id"],
        )
        extra = f"\n💼 Vakansiya ochildi: #{vid}"
        # Vakansiya kanaliga joylash (bo'lmasa maxfiy kanalga)
        channel = await q.get_setting("vacancy_channel") or await q.get_setting("secret_channel")
        if channel:
            v = await q.get_vacancy(vid)
            chat_id, msg_id = await post_vacancy_to_channel(bot, channel, v)
            if msg_id:
                await q.set_vacancy_channel(vid, chat_id, msg_id)
                extra += " · 📣 kanalga joylandi"
            else:
                extra += " · ⚠️ kanalga joylab bo'lmadi (botni kanalga admin qiling)"
    await q.add_log(call.from_user.id, me["full_name"], "rahbar_sorovi_qabul", f"#{rid}")
    await call.message.answer(f"✅ So'rov #{rid} qabul qilindi.{extra}")
    await safe_send(
        bot, req["manager_tg"],
        f"✅ Siz yuborgan so'rov #{rid} HR tomonidan qabul qilindi.{extra}"
    )
    await call.answer("Qabul qilindi ✅")


@router.callback_query(F.data.startswith("mrclose:"))
async def manager_request_close(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    req = await q.get_manager_request(rid)
    if not req:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    me = await actor(call.from_user.id)
    if not await q.claim_request("manager_requests", rid, "closed", me["id"], "new"):
        await _already_handled(call, table="manager_requests", rid=rid)
        return
    await close_request_notices(bot, "manager_request", rid,
                                keep_chat_id=call.from_user.id)
    # Texnik nosozlik bo'lsa — bog'liq topshiriqni ham yopamiz (hali kutayotgan bo'lsa)
    if req.get("kind") == "technical":
        task = await q.get_tech_task_by_request(rid)
        if task and task.get("status") in ("pending_hr", "assigned"):
            await q.set_tech_task_status(task["id"], "closed")
            await close_request_notices(bot, "tech_task", task["id"])
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await q.add_log(call.from_user.id, me["full_name"], "rahbar_sorovi_yopildi", f"#{rid}")
    await call.message.answer(f"❌ So'rov #{rid} yopildi.")
    await safe_send(bot, req["manager_tg"], f"❌ Siz yuborgan so'rov #{rid} yopildi.")
    await call.answer("Yopildi")


# ------- Ishdan bo'shatish so'rovi (rahbar/direktor -> HR) -------
@router.callback_query(F.data.startswith("tacc:"))
async def termination_accept(call: CallbackQuery, bot: Bot):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    req = await q.get_termination_request(rid)
    if not req:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    if req.get("status") != "new":
        await _already_handled(call, table="termination_requests", rid=rid)
        return
    me = await actor(call.from_user.id)
    # ATOMIK egallash — bir marta tasdiqlanadi
    if not await q.claim_request("termination_requests", rid, "approved", me["id"], "new"):
        await _already_handled(call, table="termination_requests", rid=rid)
        return
    await close_request_notices(bot, "termination", rid, keep_chat_id=call.from_user.id)
    # Kadrlar harakati (IT hisoboti): ishdan ketdi — profil o'chishidan oldin yozamiz
    await q.add_hr_event(
        "left", user_id=req["employee_user_id"], full_name=req.get("employee_name"),
        branch_id=req.get("branch_id"), details=f"so'rov #{rid}", created_by=me["id"],
    )
    # Xodimni ishdan bo'shatamiz (profil arxivga ko'chadi, rol nomzodga qaytadi)
    await q.fire_employee(
        req["employee_user_id"],
        reason=req.get("reason") or f"So'rov #{rid} bo'yicha",
        dismissed_by=me["id"],
    )
    await q.add_log(
        call.from_user.id, me["full_name"], "ishdan_boshatish_tasdiq",
        f"#{rid} — {req.get('employee_name')}"
    )
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ Ishdan bo'shatish so'rovi #{rid} tasdiqlandi.\n"
        f"👤 {req.get('employee_name')} ishdan bo'shatildi."
    )
    await call.answer("Tasdiqlandi ✅")

    # Ishdan bo'shatilgan xodimga xabar (staj + sabab)
    since_phrase = req.get("employee_since") or "ishlagan davringiz davomida"
    await safe_send(
        bot, req["employee_tg"],
        f"😔 Hurmatli {req.get('employee_name')}!\n\n"
        f"Siz Gulnora Farmda <b>{since_phrase}</b> ishlaganingizdan mamnunmiz.\n"
        "Afsuski, siz quyidagi sabab bilan ishdan bo'shatildingiz:\n"
        f"✍️ <b>Sabab:</b> {req.get('reason') or '-'}\n\n"
        "Ko'rsatgan mehnatingiz uchun rahmat! 🙏",
        reply_markup=kb.main_menu(ROLE_CANDIDATE),
    )
    # So'rovchiga (rahbar/direktor) tasdiq haqida xabar
    await safe_send(
        bot, req["requester_tg"],
        f"✅ Siz yuborgan ishdan bo'shatish so'rovi (#{rid}) HR tomonidan tasdiqlandi.\n"
        f"👤 {req.get('employee_name')} ishdan bo'shatildi."
    )


@router.callback_query(F.data.startswith("trej:"))
async def termination_reject_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    req = await q.get_termination_request(rid)
    if not req:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    if req.get("status") != "new":
        await _already_handled(call, table="termination_requests", rid=rid)
        return
    await state.set_state(TerminationRejectForm.reason)
    await state.update_data(trej_rid=rid)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        "❌ Ishdan bo'shatish so'rovini <b>rad etyapsiz</b>.\n"
        "✍️ Rad etish sababini yozing (rahbarga yuboriladi):"
    )
    await call.answer()


@router.message(TerminationRejectForm.reason, F.text)
async def termination_reject_reason(message: Message, state: FSMContext, bot: Bot):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    await state.clear()
    rid = data.get("trej_rid")
    req = await q.get_termination_request(rid) if rid else None
    if not req:
        await message.answer("So'rov topilmadi.")
        return
    if req.get("status") != "new":
        await message.answer("Bu so'rov allaqachon ko'rib chiqilgan.")
        return
    me = await actor(message.from_user.id)
    reason = message.text.strip()
    if not await q.claim_request("termination_requests", rid, "rejected", me["id"], "new"):
        await message.answer("Bu so'rov allaqachon boshqa xodim tomonidan ko'rib chiqilgan.")
        return
    await close_request_notices(bot, "termination", rid, keep_chat_id=message.from_user.id)
    await q.set_termination_request_status(rid, "rejected", handled_by=me["id"], comment=reason)
    await q.add_log(
        message.from_user.id, me["full_name"], "ishdan_boshatish_rad",
        f"#{rid} — {req.get('employee_name')}"
    )
    await message.answer(f"❌ Ishdan bo'shatish so'rovi #{rid} rad etildi.")
    await safe_send(
        bot, req["requester_tg"],
        f"❌ Siz yuborgan ishdan bo'shatish so'rovingiz (#{rid}) rad etildi.\n"
        f"👤 Xodim: {req.get('employee_name')}\n"
        f"✍️ <b>HR sababi:</b> {reason}"
    )


# ------- Suhbatga chaqirish -------
@router.callback_query(F.data.startswith("appint:"))
async def interview_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    await state.update_data(int_aid=aid)
    await state.set_state(InterviewForm.date)
    await call.message.answer("📅 Suhbat sanasini kiriting (masalan: 10.07.2026):")
    await call.answer()


@router.message(InterviewForm.date, F.text)
async def interview_date(message: Message, state: FSMContext):
    await state.update_data(int_date=message.text.strip())
    await state.set_state(InterviewForm.time)
    await message.answer("🕐 Vaqtni kiriting (masalan: 14:00):")


@router.message(InterviewForm.time, F.text)
async def interview_time(message: Message, state: FSMContext):
    await state.update_data(int_time=message.text.strip())
    await state.set_state(InterviewForm.location)
    await message.answer("📍 Manzilni kiriting:")


@router.message(InterviewForm.location, F.text)
async def interview_loc(message: Message, state: FSMContext):
    await state.update_data(int_loc=message.text.strip())
    await state.set_state(InterviewForm.comment)
    await message.answer("💬 Qo'shimcha izoh (yoki «-»):")


@router.message(InterviewForm.comment, F.text)
async def interview_finish(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    aid = data["int_aid"]
    me = await actor(message.from_user.id)
    comment = message.text.strip()
    iid = await q.add_interview(
        aid, data["int_date"], data["int_time"], data["int_loc"],
        comment, created_by=me["id"],
    )
    await q.set_application_status(aid, ST_INTERVIEW, handled_by=me["id"])
    await state.clear()
    a = await q.get_application(aid)
    # Kanaldagi post statusini «📅 Suhbatga chaqirilgan» ga yangilaymiz
    await update_application_channel(bot, a)
    await q.add_log(message.from_user.id, me["full_name"], "suhbat_belgilandi", f"Ariza #{aid}")

    # Suhbat kanaliga (ulangan bo'lsa) nomzod kartochkasini joylaymiz
    interview = await q.get_interview(iid)
    int_channel = await q.get_setting("interview_channel")
    channel_note = ""
    if int_channel:
        chat_id, msg_id = await post_interview_to_channel(bot, int_channel, interview, a)
        if msg_id:
            await q.set_interview_channel(iid, chat_id, msg_id)
            channel_note = "\n🗣 Suhbat kanaliga joylandi."
        else:
            channel_note = ("\n⚠️ Suhbat kanaliga joylab bo'lmadi "
                            "(botni kanalga admin qiling).")
    await message.answer(
        f"✅ Suhbat belgilandi va nomzodga yuborildi (Ariza #{aid}).{channel_note}"
    )

    if a.get("applicant_tg"):
        extra = f"\n💬 Izoh: {comment}" if comment and comment != "-" else ""
        await safe_send(
            bot, a["applicant_tg"],
            f"📅 <b>Sizni suhbatga taklif qilamiz!</b>\n\n"
            f"💼 Vakansiya: {a['vacancy_title']}\n"
            f"📆 Sana: {data['int_date']}\n"
            f"🕐 Vaqt: {data['int_time']}\n"
            f"📍 Manzil: {data['int_loc']}{extra}\n\n"
            f"Iltimos, tasdiqlang yoki boshqa vaqt taklif qiling:",
            reply_markup=kb.confirm_interview_kb(iid),
        )


# ---------------- VAKANSIYALAR (HR) ----------------
@router.message(F.text == "💼 Vakansiyalar (HR)")
async def hr_vacancies(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "💼 <b>Vakansiyalarni boshqarish</b>",
        reply_markup=kb.hr_vacancies_kb(),
    )


@router.callback_query(F.data == "hrvac_list")
async def hr_vac_list(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vacs = await q.list_vacancies(active_only=False)
    await call.answer()
    if not vacs:
        await call.message.answer("Hali vakansiyalar yo'q. ➕ tugmasidan yarating.")
        return
    await call.message.answer(
        f"💼 <b>Vakansiyalar</b>\n\nJami: <b>{len(vacs)}</b> ta\n"
        "Boshqarish uchun vakansiyani tanlang:",
        reply_markup=kb.vacancies_manage_list_kb(vacs),
    )


@router.callback_query(F.data.startswith("vman:"))
async def vac_manage(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vid = int(call.data.split(":")[1])
    v = await q.get_vacancy(vid)
    if not v:
        await call.answer("Topilmadi.", show_alert=True)
        return
    await call.message.edit_text(
        vacancy_text(v), reply_markup=kb.vacancy_manage_kb(vid, v["is_active"])
    )
    await call.answer()


@router.callback_query(F.data.startswith("vclose:"))
async def vac_close(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vid = int(call.data.split(":")[1])
    await q.update_vacancy_field(vid, "is_active", 0)
    me = await actor(call.from_user.id)
    await q.add_log(call.from_user.id, me["full_name"], "vakansiya_yopildi", f"#{vid}")
    v = await q.get_vacancy(vid)
    await call.message.edit_text(vacancy_text(v), reply_markup=kb.vacancy_manage_kb(vid, 0))
    await call.answer("Vakansiya yopildi ❌")


@router.callback_query(F.data.startswith("vopen:"))
async def vac_open(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vid = int(call.data.split(":")[1])
    await q.update_vacancy_field(vid, "is_active", 1)
    me = await actor(call.from_user.id)
    await q.add_log(call.from_user.id, me["full_name"], "vakansiya_ochildi", f"#{vid}")
    v = await q.get_vacancy(vid)
    await call.message.edit_text(vacancy_text(v), reply_markup=kb.vacancy_manage_kb(vid, 1))
    await call.answer("Vakansiya qayta ochildi ♻️")


@router.callback_query(F.data.startswith("vdel:"))
async def vac_del_confirm(call: CallbackQuery):
    """O'chirishdan oldin tasdiq so'raymiz — amalni qaytarib bo'lmaydi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vid = int(call.data.split(":")[1])
    v = await q.get_vacancy(vid)
    if not v:
        await call.answer("Topilmadi.", show_alert=True)
        return
    await call.message.edit_text(
        f"🗑 <b>«{v['title']}» vakansiyasi butunlay o'chirilsinmi?</b>\n\n"
        "Bu amalni qaytarib bo'lmaydi. Vakansiyani vaqtincha berkitmoqchi bo'lsangiz, "
        "«❌ Yopish» dan foydalaning.",
        reply_markup=kb.vacancy_delete_confirm_kb(vid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("vdelok:"))
async def vac_del(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    vid = int(call.data.split(":")[1])
    await q.delete_vacancy(vid)
    me = await actor(call.from_user.id)
    await q.add_log(call.from_user.id, me["full_name"], "vakansiya_ochirildi", f"#{vid}")
    await call.message.edit_text("🗑 Vakansiya o'chirildi.")
    await call.answer("O'chirildi")


# ------- Vakansiyani tahrirlash -------
@router.callback_query(F.data.startswith("vedit:"))
async def vac_edit(call: CallbackQuery):
    vid = int(call.data.split(":")[1])
    await call.message.answer(
        "✏️ Qaysi maydonni tahrirlaysiz?",
        reply_markup=kb.vacancy_edit_fields_kb(vid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("vef:"))
async def vac_edit_field(call: CallbackQuery, state: FSMContext):
    _, vid, field = call.data.split(":")
    await state.update_data(edit_vid=int(vid), edit_field=field)
    await state.set_state(VacancyForm.edit_value)
    await call.message.answer("Yangi qiymatni kiriting:")
    await call.answer()


@router.message(VacancyForm.edit_value, F.text)
async def vac_edit_save(message: Message, state: FSMContext):
    data = await state.get_data()
    await q.update_vacancy_field(data["edit_vid"], data["edit_field"], message.text.strip())
    await state.clear()
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "vakansiya_tahrir", f"#{data['edit_vid']}")
    v = await q.get_vacancy(data["edit_vid"])
    await message.answer("✅ Yangilandi:\n\n" + vacancy_text(v),
                         reply_markup=kb.vacancy_manage_kb(v["id"], v["is_active"]))


# ------- Yangi vakansiya yaratish -------
@router.callback_query(F.data == "hrvac_new")
async def vac_new_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await state.set_state(VacancyForm.title)
    positions = [p["name"] for p in await q.list_positions()]
    await call.message.answer(
        "➕ <b>Yangi vakansiya</b>\n\n1️⃣ Lavozim nomini tanlang yoki yozing:",
        reply_markup=kb.vacancy_options_kb(positions) if positions else None,
    )
    await call.answer()


@router.message(VacancyForm.title, F.text)
async def vac_new_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    branches = await q.list_branches()
    await state.set_state(VacancyForm.branch)
    if branches:
        await message.answer("2️⃣ Filialni tanlang:", reply_markup=kb.branch_pick_kb(branches, "vnbr"))
    else:
        await message.answer("2️⃣ Filial (matn bilan yozing, hali filiallar qo'shilmagan):")


@router.callback_query(VacancyForm.branch, F.data.startswith("vnbr:"))
async def vac_new_branch_cb(call: CallbackQuery, state: FSMContext):
    bid = int(call.data.split(":")[1])
    await state.update_data(branch_id=bid if bid else None)
    await state.set_state(VacancyForm.job_type)
    await call.message.answer(
        "3️⃣ Ish turini tanlang yoki yozing:",
        reply_markup=kb.vacancy_options_kb(kb.VACANCY_JOB_TYPES),
    )
    await call.answer()


@router.message(VacancyForm.branch, F.text)
async def vac_new_branch_text(message: Message, state: FSMContext):
    await state.update_data(branch_id=None)
    await state.set_state(VacancyForm.job_type)
    await message.answer(
        "3️⃣ Ish turini tanlang yoki yozing:",
        reply_markup=kb.vacancy_options_kb(kb.VACANCY_JOB_TYPES),
    )


@router.message(VacancyForm.job_type, F.text)
async def vac_new_jobtype(message: Message, state: FSMContext):
    await state.update_data(job_type=message.text.strip())
    await state.set_state(VacancyForm.shift)
    await message.answer(
        "4️⃣ Smenani tanlang yoki yozing:",
        reply_markup=kb.vacancy_options_kb(kb.VACANCY_SHIFTS),
    )


@router.message(VacancyForm.shift, F.text)
async def vac_new_shift(message: Message, state: FSMContext):
    await state.update_data(shift=message.text.strip())
    await state.set_state(VacancyForm.salary)
    await message.answer("5️⃣ Oylik (masalan: 4 500 000 so'm):",
                         reply_markup=ReplyKeyboardRemove())


@router.message(VacancyForm.salary, F.text)
async def vac_new_salary(message: Message, state: FSMContext):
    await state.update_data(salary=message.text.strip())
    await state.set_state(VacancyForm.work_time)
    await message.answer(
        "6️⃣ Ish vaqtini tanlang yoki yozing:",
        reply_markup=kb.vacancy_options_kb(kb.VACANCY_WORK_TIMES),
    )


@router.message(VacancyForm.work_time, F.text)
async def vac_new_worktime(message: Message, state: FSMContext):
    await state.update_data(work_time=message.text.strip())
    await state.set_state(VacancyForm.requirements)
    await message.answer("7️⃣ Talablar:", reply_markup=ReplyKeyboardRemove())


@router.message(VacancyForm.requirements, F.text)
async def vac_new_req(message: Message, state: FSMContext):
    await state.update_data(requirements=message.text.strip())
    await state.set_state(VacancyForm.responsibilities)
    await message.answer("8️⃣ Mas'uliyatlar:")


@router.message(VacancyForm.responsibilities, F.text)
async def vac_new_resp(message: Message, state: FSMContext):
    await state.update_data(responsibilities=message.text.strip())
    await state.set_state(VacancyForm.conditions)
    await message.answer("9️⃣ Ish sharoiti:")


@router.message(VacancyForm.conditions, F.text)
async def vac_new_cond(message: Message, state: FSMContext):
    await state.update_data(conditions=message.text.strip())
    await message.answer("🔟 Holati:", reply_markup=kb.yes_no_active_kb())


@router.callback_query(F.data.startswith("vac_active:"))
async def vac_new_active(call: CallbackQuery, state: FSMContext):
    active = call.data.split(":")[1] == "1"
    data = await state.get_data()
    data["is_active"] = active
    me = await actor(call.from_user.id)
    vid = await q.add_vacancy(data, created_by=me["id"])
    await state.clear()
    await q.add_log(call.from_user.id, me["full_name"], "vakansiya_yaratildi", f"#{vid} {data.get('title')}")
    v = await q.get_vacancy(vid)
    menu = kb.admin_menu() if me and me["role"] == ROLE_ADMIN else kb.hr_menu()
    await call.message.answer("✅ <b>Vakansiya yaratildi!</b>\n\n" + vacancy_text(v),
                              reply_markup=menu)
    await call.answer("Yaratildi ✅")


# ---------------- XABARNOMA ----------------
@router.message(F.text == "📢 Xabarnoma")
async def broadcast_start(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        return
    await state.clear()
    await state.update_data(bc_trust=False)
    await message.answer(
        "📢 <b>Xabarnoma</b>\nKimga yubormoqchisiz?",
        reply_markup=kb.broadcast_target_kb(),
    )


@router.message(F.text == "🔐 Ishonch xabari")
async def trust_broadcast_start(message: Message, state: FSMContext):
    """«Ishonch xabari» — oddiy xabarnoma kabi, lekin har bir qabul qiluvchida
    xabar ostida «✅ Ko'rib chiqdim» tugmasi bo'ladi va kim ko'rgani qayd etiladi."""
    if not await is_staff(message.from_user.id):
        return
    await state.clear()
    await state.update_data(bc_trust=True)
    await message.answer(
        "🔐 <b>Ishonch xabari</b>\n\n"
        "Yuborilgan xabar (matn, rasm, ovozli xabar, video, PDF — hammasi) "
        "ostida «✅ Ko'rib chiqdim» tugmasi bo'ladi. Kim ko'rib chiqqanini "
        "«📊 Bildirishnoma statistika» bo'limidan kuzatasiz.\n\n"
        "Kimga yubormoqchisiz?",
        reply_markup=kb.broadcast_target_kb(),
    )


ASK_CONTENT = (
    "✍️ Yubormoqchi bo'lgan xabarni yuboring (matn, rasm, video, fayl):"
)


@router.callback_query(F.data.startswith("bc:"))
async def broadcast_target(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    target = call.data.split(":")[1]

    if target == "back":
        data = await state.get_data()
        trust = data.get("bc_trust", False)
        await state.clear()
        await state.update_data(bc_trust=trust)
        await call.message.answer(
            ("🔐 <b>Ishonch xabari</b>\nKimga yubormoqchisiz?" if trust
             else "📢 <b>Xabarnoma</b>\nKimga yubormoqchisiz?"),
            reply_markup=kb.broadcast_target_kb(),
        )
        await call.answer()
        return

    # Filial xodimlariga / bitta xodimga — ikkalasi ham avval filial so'raydi
    if target in ("branch", "one"):
        branches = await q.list_branches()
        if not branches:
            await call.answer("Filiallar yo'q.", show_alert=True)
            return
        await state.update_data(bc_mode=target)
        head = (
            "🏬 <b>Filial xodimlariga</b>\n\nQaysi filial xodimlariga yuboramiz?"
            if target == "branch" else
            "👤 <b>Bitta xodimga</b>\n\nAvval xodim qaysi filialda ekanini tanlang:"
        )
        await call.message.answer(
            head, reply_markup=kb.broadcast_branch_kb(branches)
        )
        await call.answer()
        return

    await state.update_data(bc_target=target, bc_branch=None, bc_user=None)
    await state.set_state(Broadcast.content)
    await call.message.answer(ASK_CONTENT)
    await call.answer()


@router.callback_query(F.data.startswith("bcbr:"))
async def broadcast_branch(call: CallbackQuery, state: FSMContext):
    """Filial tanlandi. «branch» rejimida darhol matn so'raymiz,
    «one» rejimida esa o'sha filial xodimlari ro'yxatini chiqaramiz."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    data = await state.get_data()
    mode = data.get("bc_mode", "branch")
    branch = await q.get_branch(bid)
    bname = branch["name"] if branch else f"#{bid}"

    if mode == "one":
        profiles = await q.search_employees(branch_id=bid)
        if not profiles:
            await call.message.answer(
                f"🏢 <b>{bname}</b> filialida xodim yo'q. Boshqa filialni tanlang."
            )
            await call.answer()
            return
        await state.update_data(bc_branch=bid)
        await call.message.answer(
            f"🏢 <b>{bname}</b> — <b>{len(profiles)}</b> ta xodim\n\n"
            "Xabar yuboriladigan xodimni tanlang:",
            reply_markup=kb.broadcast_employee_kb(profiles[:40], bid),
        )
        await call.answer()
        return

    await state.update_data(bc_target="branch", bc_branch=bid, bc_user=None)
    await state.set_state(Broadcast.content)
    await call.message.answer(
        f"🏬 Qabul qiluvchilar: <b>{bname}</b> filiali xodimlari\n\n{ASK_CONTENT}"
    )
    await call.answer()


@router.callback_query(F.data.startswith("bcemp:"))
async def broadcast_pick_employee(call: CallbackQuery, state: FSMContext):
    """Aynan bitta xodim tanlandi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    await state.update_data(bc_target="one", bc_user=uid)
    await state.set_state(Broadcast.content)
    await call.message.answer(
        f"👤 Qabul qiluvchi: <b>{profile.get('full_name') or '-'}</b>\n"
        f"💼 {profile.get('position') or '-'} · 🏢 {profile.get('branch_name') or '-'}\n\n"
        f"{ASK_CONTENT}"
    )
    await call.answer()


@router.message(Broadcast.content)
async def broadcast_send(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    target = data.get("bc_target")
    branch = data.get("bc_branch")
    bc_user = data.get("bc_user")
    trust = data.get("bc_trust", False)
    await state.clear()

    names = {}  # tg_id -> ism (ishonch statistikasi uchun)
    if target == "one":
        # Bitta xodim — profil orqali tg_id ni olamiz
        profile = await q.get_employee_profile(bc_user) if bc_user else None
        ids = [profile["tg_id"]] if profile and profile.get("tg_id") else []
        if profile and profile.get("tg_id"):
            names[profile["tg_id"]] = profile.get("full_name")
        label = f"bitta xodim ({profile.get('full_name') if profile else '-'})"
    elif target == "branch":
        # Filial XODIMLARI (nomzodlar emas) — profil jadvalidan olinadi
        profiles = await q.search_employees(branch_id=branch, limit=None)
        ids = [p["tg_id"] for p in profiles if p.get("tg_id")]
        names = {p["tg_id"]: p.get("full_name") for p in profiles if p.get("tg_id")}
        br = await q.get_branch(branch) if branch else None
        label = f"filial: {br['name'] if br else branch}"
    elif target == "staff":
        # Barcha xodimlar — profili bor hamma
        profiles = await q.search_employees(limit=None)
        ids = [p["tg_id"] for p in profiles if p.get("tg_id")]
        names = {p["tg_id"]: p.get("full_name") for p in profiles if p.get("tg_id")}
        label = "barcha xodimlar"
    elif target == "all":
        ids = await q.all_user_tg_ids()
        label = "barchaga"
    else:
        ids = await q.all_user_tg_ids(role=target)
        label = f"rol: {target}"

    ids = list(set(ids))
    if not ids:
        await message.answer("❗️ Bu guruhda foydalanuvchi topilmadi.")
        return

    me = await actor(message.from_user.id)

    if trust:
        # «Ishonch xabari» — har bir qabul qiluvchida «Ko'rib chiqdim» tugmasi
        title = (message.text or message.caption or "📎 Media xabar").strip()
        notice_id = await q.create_trust_notice(
            title[:120], label, me["id"], me["full_name"]
        )
        await message.answer(f"📤 Yuborilmoqda... ({len(ids)} ta)")
        recipients = [(tid, names.get(tid)) for tid in ids]
        ok = await broadcast_trust(bot, recipients, message, notice_id)
        await q.set_trust_notice_total(notice_id, ok)
        await q.add_log(
            message.from_user.id, me["full_name"], "ishonch_xabari", f"{label}: {ok} ta"
        )
        await message.answer(
            f"✅ <b>Ishonch xabari yuborildi</b>\n\n"
            f"🎯 Qabul qiluvchilar: <b>{label}</b>\n"
            f"📨 Yuborildi: <b>{ok}</b> ta\n"
            f"❌ Yuborilmadi: <b>{len(ids) - ok}</b> ta\n\n"
            "Kim «✅ Ko'rib chiqdim» bosganini «📊 Bildirishnoma statistika» "
            "bo'limidan kuzatib borishingiz mumkin."
        )
        return

    await message.answer(f"📤 Yuborilmoqda... ({len(ids)} ta)")
    ok, fail = await broadcast(bot, ids, message)
    await q.add_log(message.from_user.id, me["full_name"], "xabarnoma", f"{label}: {ok} ta")
    await message.answer(
        f"✅ <b>Xabarnoma yakunlandi</b>\n\n"
        f"🎯 Qabul qiluvchilar: <b>{label}</b>\n"
        f"✅ Yuborildi: <b>{ok}</b> ta\n"
        f"❌ Yuborilmadi: <b>{fail}</b> ta"
    )


# ---------------- ISHONCH XABARI: KO'RIB CHIQDIM + STATISTIKA ----------------
@router.callback_query(F.data.startswith("trustack:"))
async def trust_ack(call: CallbackQuery):
    """Qabul qiluvchi «✅ Ko'rib chiqdim» ni bosdi."""
    notice_id = int(call.data.split(":")[1])
    first = await q.mark_trust_notice_seen(notice_id, call.from_user.id)
    try:
        await call.message.edit_reply_markup(reply_markup=kb.trust_ack_done_kb())
    except Exception:
        pass
    if first:
        await call.answer("Rahmat! Ko'rib chiqilgani belgilandi ✅", show_alert=False)
    else:
        await call.answer("Allaqachon belgilangan ✅")


@router.callback_query(F.data == "trustnoop")
async def trust_noop(call: CallbackQuery):
    await call.answer("Allaqachon ko'rib chiqilgan ✅")


@router.message(F.text == "📊 Bildirishnoma statistika")
async def trust_stats_list(message: Message):
    """HR: yuborilgan ishonch xabarlari ro'yxati (statistika uchun)."""
    if not await is_staff(message.from_user.id):
        return
    notices = await q.list_trust_notices(limit=30)
    if not notices:
        await message.answer(
            "📊 <b>Bildirishnoma statistika</b>\n\n"
            "Hozircha «🔐 Ishonch xabari» yuborilmagan."
        )
        return
    await message.answer(
        "📊 <b>Bildirishnoma statistika</b>\n\n"
        "Ishonch xabarlari ro'yxati. Batafsil ko'rish uchun birini tanlang 👇\n"
        "<i>(✅ — ko'rib chiqdi / yuborilgan)</i>",
        reply_markup=kb.trust_notices_list_kb(notices),
    )


@router.callback_query(F.data.startswith("trustst:"))
async def trust_stats_detail(call: CallbackQuery):
    """Bitta ishonch xabarining batafsil statistikasi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    notice_id = int(call.data.split(":")[1])
    notice = await q.get_trust_notice(notice_id)
    if not notice:
        await call.answer("Topilmadi.", show_alert=True)
        return
    readers = await q.get_trust_notice_readers(notice_id)
    total = len(readers)
    seen = [r for r in readers if r.get("seen")]
    unseen = [r for r in readers if not r.get("seen")]
    pct = round(len(seen) * 100 / total) if total else 0

    lines = [
        "📊 <b>Ishonch xabari statistikasi</b>\n",
        f"📝 <b>Xabar:</b> {notice.get('title') or '-'}",
        f"🎯 <b>Qabul qiluvchilar:</b> {notice.get('target_label') or '-'}",
        f"👤 <b>Yuborgan:</b> {notice.get('sender_name') or '-'}",
        f"🕒 {notice.get('created_at') or '-'}",
        "━━━━━━━━━━━━",
        f"📨 <b>Yetkazildi:</b> {total} ta",
        f"✅ <b>Ko'rib chiqdi:</b> {len(seen)} ta ({pct}%)",
        f"⌛ <b>Hali ko'rmagan:</b> {len(unseen)} ta",
    ]
    if seen:
        lines.append("\n✅ <b>Ko'rib chiqqanlar:</b>")
        for r in seen[:30]:
            nm = r.get("full_name") or f"ID {r.get('chat_id')}"
            at = (r.get("seen_at") or "")[11:16]
            lines.append(f"   • {nm}" + (f" ({at})" if at else ""))
    if unseen:
        lines.append("\n⌛ <b>Hali ko'rmaganlar:</b>")
        for r in unseen[:30]:
            nm = r.get("full_name") or f"ID {r.get('chat_id')}"
            lines.append(f"   • {nm}")
    await call.message.answer("\n".join(lines))
    await call.answer()


# ---------------- QIDIRUV ----------------
# ---------------- RAD ETILGAN MUROJAATLAR ----------------
@router.message(F.text == "❌ Rad etilgan murojaatlar")
async def rejected_requests(message: Message):
    """Rad etilgan ishga arizalar + rad etilgan xodim so'rovlari."""
    if not await is_staff(message.from_user.id):
        return
    apps = await q.list_rejected_applications(limit=30)
    regs = await q.list_rejected_staff_regs(limit=30)
    if not apps and not regs:
        await message.answer("✅ Rad etilgan murojaatlar yo'q.")
        return
    await message.answer(
        "❌ <b>Rad etilgan murojaatlar</b>\n\n"
        f"📄 Ishga arizalar: <b>{len(apps)}</b> ta\n"
        f"🧾 Xodim so'rovlari: <b>{len(regs)}</b> ta\n\n"
        "Batafsil ko'rish uchun tanlang:",
        reply_markup=kb.rejected_requests_kb(apps, regs),
    )


@router.callback_query(F.data.startswith("rejreg:"))
async def rejected_staff_reg_view(call: CallbackQuery):
    """Rad etilgan xodim so'rovi kartochkasi (sabab bilan)."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    rid = int(call.data.split(":")[1])
    reg = await q.get_staff_reg(rid)
    if not reg:
        await call.answer("So'rov topilmadi.", show_alert=True)
        return
    text = staff_reg_text(reg) + "\n" + handled_by_text(
        reg.get("status"), reg.get("handled_by_name"), reg.get("handled_at"))
    # Rad etilgan so'rovni ham «🔄 Boshidan tasdiqlash» mumkin
    markup = kb.staff_reg_handled_kb(
        rid, can_reapprove=reg.get("status") in ("approved", "rejected"))
    photo = reg.get("photo_file_id")
    if photo and len(text) <= 1024:
        try:
            await call.message.answer_photo(photo, caption=text, reply_markup=markup)
            await call.answer()
            return
        except Exception:
            pass
    await call.message.answer(text, reply_markup=markup)
    await call.answer()


# ---------------- XODIMLAR VA QIDIRUV ----------------
@router.message(F.text == "👥 Xodimlar")
async def hr_employees(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        # Xuddi shu tugma IT panelida ham bor (handlers/it.py) — u ishlasin
        raise SkipHandler()
    await state.clear()
    total = len(await q.list_employee_profiles())
    if not total:
        await message.answer("👥 Hali xodimlar yo'q.")
        return
    await message.answer(
        f"👥 <b>Xodimlar</b> — jami <b>{total}</b> ta\n\n"
        "Kerakli xodimni qanday topamiz?",
        reply_markup=kb.employee_search_kb(),
    )


@router.callback_query(F.data == "empsrch")
async def employee_search_menu(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    await state.clear()
    await call.message.answer(
        "🔍 <b>Xodim qidirish</b>\n\nQaysi usulda qidiramiz?",
        reply_markup=kb.employee_search_kb(),
    )
    await call.answer()


async def _send_employee_results(target, profiles, title):
    if not profiles:
        await target.answer(
            f"{title}\n\n😔 Hech kim topilmadi. Boshqa so'z bilan urinib ko'ring.",
            reply_markup=kb.employee_search_kb(),
        )
        return
    await target.answer(
        f"{title}\n\n👥 Topildi: <b>{len(profiles)}</b> ta\n"
        "Batafsil ko'rish uchun xodimni tanlang:",
        reply_markup=kb.employee_profiles_list_kb(profiles[:30], search_cb="empsrch"),
    )


@router.callback_query(F.data.startswith("empsrch:"))
async def employee_search_pick(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    mode = call.data.split(":")[1]
    if mode == "text":
        await state.set_state(EmployeeSearchForm.query)
        await call.message.answer(
            "🔤 Xodimning <b>ismi</b>, <b>@username</b>, <b>telefoni</b> yoki "
            "<b>lavozimini</b> yozing.\n"
            "<i>To'liq yozish shart emas — bir qismi ham yetadi.</i>"
        )
    elif mode == "branch":
        branches = await q.list_branches()
        await call.message.answer(
            "🏢 Qaysi filial xodimlarini ko'rmoqchisiz?",
            reply_markup=kb.employee_search_branch_kb(branches),
        )
    elif mode == "role":
        await call.message.answer(
            "💼 Qaysi lavozim bo'yicha qidiramiz?",
            reply_markup=kb.employee_search_role_kb(),
        )
    else:  # all
        profiles = await q.search_employees()
        await _send_employee_results(call.message, profiles, "👥 <b>Barcha xodimlar</b>")
    await call.answer()


@router.callback_query(F.data.startswith("empsrchb:"))
async def employee_search_by_branch(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1])
    branch = await q.get_branch(bid)
    profiles = await q.search_employees(branch_id=bid)
    await _send_employee_results(
        call.message, profiles,
        f"🏢 <b>{branch['name'] if branch else 'Filial'}</b> xodimlari",
    )
    await call.answer()


@router.callback_query(F.data.startswith("empsrchr:"))
async def employee_search_by_role(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    role = call.data.split(":")[1]
    label = dict(kb.EMP_SEARCH_ROLES).get(role, role)
    profiles = await q.search_employees(role=role)
    await _send_employee_results(call.message, profiles, f"💼 <b>{label}</b>")
    await call.answer()


@router.message(EmployeeSearchForm.query, F.text)
async def employee_search_run(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        await state.clear()
        return
    await state.clear()
    text = message.text.strip()
    profiles = await q.search_employees(text=text)
    await _send_employee_results(message, profiles, f"🔍 <b>Qidiruv:</b> {text}")


@router.message(F.text == "🔍 Qidiruv")
async def search_start(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer("🔍 Nima bo'yicha qidiramiz?", reply_markup=kb.search_field_kb())


@router.callback_query(F.data.startswith("srch:"))
async def search_field(call: CallbackQuery, state: FSMContext):
    field = call.data.split(":")[1]
    await state.update_data(search_field=field)
    await state.set_state(SearchForm.query)
    labels = {"full_name": "ism", "phone": "telefon", "branch": "filial", "vacancy": "lavozim"}
    await call.message.answer(f"🔎 Qidiruv so'zini kiriting ({labels.get(field)}):")
    await call.answer()


@router.message(SearchForm.query, F.text)
async def search_run(message: Message, state: FSMContext):
    data = await state.get_data()
    field = data.get("search_field")
    await state.clear()
    results = await q.search_applications(field, message.text.strip())
    await send_application_results(
        message,
        results,
        f"🔍 <b>Qidiruv natijasi:</b> {message.text.strip()}",
    )


# ---------------- SUHBATLAR KALENDARI ----------------
INT_STATUS = {
    "pending": "⏳ Kutilmoqda",
    "confirmed": "✅ Tasdiqlangan",
    "reschedule": "🔄 Boshqa vaqt so'ralgan",
}


@router.message(F.text == "📅 Suhbatlar")
async def hr_interviews(message: Message):
    if not await is_staff(message.from_user.id):
        return
    interviews = await q.list_upcoming_interviews(limit=30)
    if not interviews:
        await message.answer("📅 Hozircha rejalashtirilgan suhbatlar yo'q.")
        return
    came = sum(1 for i in interviews if i.get("attendance") == "came")
    absent = sum(1 for i in interviews if i.get("attendance") == "absent")
    unmarked = len(interviews) - came - absent
    await message.answer(
        f"📅 <b>Suhbatlar</b>\n\n"
        f"✅ Keldi: <b>{came}</b> | ❌ Kelmadi: <b>{absent}</b> | "
        f"🟡 Belgilanmagan: <b>{unmarked}</b>\n\n"
        "Nomzodni tanlab, «✅ Keldi / ❌ Kelmadi» ni belgilang:",
        reply_markup=kb.interviews_list_kb(interviews),
    )


@router.callback_query(F.data.startswith("intview:"))
async def interview_view(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    iid = int(call.data.split(":")[1])
    i = await q.get_interview(iid)
    if not i:
        await call.answer("Suhbat topilmadi.", show_alert=True)
        return
    a = await q.get_application(i["application_id"])
    text = (
        f"📅 <b>Suhbat #{i['id']}</b>\n"
        "━━━━━━━━━━━━\n"
        f"👤 Nomzod: {a.get('full_name') if a else '-'}\n"
        f"💼 Lavozim: {a.get('vacancy_title') if a else '-'}\n"
        f"📱 Telefon: {a.get('phone') if a else '-'}\n"
        f"📆 Sana: {i.get('date') or '-'}\n"
        f"🕐 Vaqt: {i.get('time') or '-'}\n"
        f"📍 Manzil: {i.get('location') or '-'}\n"
        f"💬 Izoh: {i.get('comment') or '-'}\n"
        f"📩 Nomzod javobi: {interview_confirm_label(i)}\n"
        f"🚦 Kelish holati: {interview_attendance_label(i)}"
    )
    markup = kb.interview_attendance_kb(
        i["id"], a["id"], attendance=i.get("attendance")
    ) if a else None
    await call.message.answer(text, reply_markup=markup)
    await call.answer()


async def _mark_attendance(call: CallbackQuery, bot: Bot, attendance):
    """Suhbatga kelish holatini belgilaydi va kanaldagi postni yangilaydi."""
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    iid = int(call.data.split(":")[1])
    i = await q.get_interview(iid)
    if not i:
        await call.answer("Suhbat topilmadi.", show_alert=True)
        return
    await q.set_interview_attendance(iid, attendance)
    me = await actor(call.from_user.id)
    await q.add_log(
        call.from_user.id, me["full_name"], "suhbat_kelish",
        f"#{iid}: {'keldi' if attendance == 'came' else 'kelmadi'}",
    )
    i = await q.get_interview(iid)
    a = await q.get_application(i["application_id"])
    # Kanaldagi postni yangilaymiz
    if a:
        await update_interview_channel(bot, i, a)
    # Tugmalarni yangilash (Keldi bosilsa keyingi bosqich chiqadi)
    try:
        await call.message.edit_reply_markup(
            reply_markup=kb.interview_attendance_kb(
                iid, a["id"], attendance=attendance
            ) if a else None
        )
    except Exception:
        pass
    if attendance == "came":
        await call.answer("✅ Keldi deb belgilandi")
    else:
        await call.answer("❌ Kelmadi deb belgilandi")


@router.callback_query(F.data.startswith("intcame:"))
async def interview_came(call: CallbackQuery, bot: Bot):
    await _mark_attendance(call, bot, "came")


@router.callback_query(F.data.startswith("intabsent:"))
async def interview_absent(call: CallbackQuery, bot: Bot):
    await _mark_attendance(call, bot, "absent")


# ---------------- SARALANGAN (SHORTLIST) ----------------
@router.message(F.text == "⭐ Saralanganlar")
async def hr_favorites(message: Message):
    if not await is_staff(message.from_user.id):
        return
    apps = await q.list_favorite_applications(limit=30)
    if not apps:
        await message.answer(
            "⭐ Saralangan nomzodlar yo'q.\n\n"
            "Arizani ochib «⭐ Saralashga qo'shish» tugmasini bosing."
        )
        return
    await message.answer(
        f"⭐ <b>Saralangan nomzodlar</b>\n\nJami: <b>{len(apps)}</b> ta\nTanlang:",
        reply_markup=kb.applications_list_kb(apps, prefix="appview"),
    )


@router.callback_query(F.data.startswith("appfav:"))
async def app_favorite_toggle(call: CallbackQuery):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    fav = await q.toggle_favorite(aid)
    a = await q.get_application(aid) or {}
    try:
        await call.message.edit_reply_markup(
            reply_markup=kb.application_actions_kb(
                aid, favorite=fav, accepted=a.get("status") == ST_ACCEPTED,
            )
        )
    except Exception:
        pass
    await call.answer("⭐ Saralanganlarga qo'shildi" if fav else "Saralanganlardan olindi")


# ---------------- NOMZODGA XABAR ----------------
@router.callback_query(F.data.startswith("appmsg:"))
async def app_message_start(call: CallbackQuery, state: FSMContext):
    if not await is_staff(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    aid = int(call.data.split(":")[1])
    a = await q.get_application(aid)
    if not a or not a.get("applicant_tg"):
        await call.answer("Nomzodning Telegram hisobi topilmadi.", show_alert=True)
        return
    await state.update_data(msg_aid=aid, msg_tg=a["applicant_tg"])
    await state.set_state(CandidateMessageForm.text)
    await call.message.answer(
        f"💬 Nomzod <b>{a.get('full_name')}</b> ga yubormoqchi bo'lgan xabaringizni yozing:"
    )
    await call.answer()


@router.message(CandidateMessageForm.text, F.text)
async def app_message_send(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    tg = data.get("msg_tg")
    aid = data.get("msg_aid")
    await state.clear()
    if not tg:
        await message.answer("Sessiya tugagan. Qaytadan urinib ko'ring.")
        return
    ok = await safe_send(
        bot, tg,
        f"✉️ <b>Gulnora Farm HR xabari</b> (ariza #{aid}):\n\n{message.text.strip()}",
    )
    me = await actor(message.from_user.id)
    await q.add_log(message.from_user.id, me["full_name"], "nomzodga_xabar", f"#{aid}")
    await message.answer(
        "✅ Xabar nomzodga yuborildi." if ok
        else "❌ Yuborib bo'lmadi (nomzod botni bloklagan bo'lishi mumkin)."
    )


# ---------------- EXCEL EKSPORT ----------------
@router.message(F.text == "📊 Excel eksport")
async def hr_export(message: Message):
    if not await is_staff(message.from_user.id):
        return
    await message.answer(
        "📊 <b>Excel eksport</b>\nQaysi ma'lumotni yuklab olasiz?",
        reply_markup=kb.export_kb("hr"),
    )


@router.callback_query(F.data.startswith("exp:"))
async def export_data(call: CallbackQuery, bot: Bot):
    user = await q.get_user(call.from_user.id)
    if not user or user["role"] not in (ROLE_HR, ROLE_ADMIN, ROLE_DIRECTOR):
        await call.answer("⛔", show_alert=True)
        return
    kind = call.data.split(":")[1]
    if kind == "users" and user["role"] != ROLE_ADMIN:
        await call.answer("⛔ Faqat admin.", show_alert=True)
        return
    await call.answer("⏳ Tayyorlanmoqda...")
    if kind == "apps":
        doc = export.build_applications_xlsx(await q.list_applications(limit=2000))
        caption = "📄 Arizalar ro'yxati (Excel)"
    elif kind == "users":
        doc = export.build_users_xlsx(await q.list_users(limit=5000))
        caption = "👥 Foydalanuvchilar (Excel)"
    else:
        stats = await q.stats_counts()
        branches = await q.stats_by_branch()
        vacs = await q.stats_by_vacancy()
        doc = export.build_report_xlsx(stats, branches, vacs)
        caption = "📊 Umumiy hisobot (Excel)"
    try:
        await bot.send_document(call.message.chat.id, doc, caption=caption)
    except Exception:
        await call.message.answer("❌ Faylni yuborib bo'lmadi.")
