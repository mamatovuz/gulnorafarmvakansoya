"""IT xodim paneli: kadrlar harakati oylik hisoboti (har oyning 14-sanasidan),
xodim ism-familiyasini o'zgartirish va boshqa filialga ko'chirish.

Hisobot davri — har oyning 14-sanasidan keyingi 14-sanasigacha. Panelda joriy
davr ma'lumoti ko'rsatiladi, har oyning 14-sanasida esa tugagan davr bo'yicha
hisobot barcha IT xodimlarga avtomatik yuboriladi (services/reminders.py).
"""
from datetime import datetime

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from database import queries as q
from database.db import ROLE_ADMIN, ROLE_IT
from states import ITForm
import keyboards as kb
from utils import safe_send, now_tk

router = Router()


# ---------------- HISOBOT DAVRI (14 -> 14) ----------------
def period_start_for(dt):
    """dt tegishli bo'lgan hisobot davrining boshlanish sanasi (14-sana, 00:00)."""
    if dt.day >= 14:
        return datetime(dt.year, dt.month, 14)
    if dt.month == 1:
        return datetime(dt.year - 1, 12, 14)
    return datetime(dt.year, dt.month - 1, 14)


def prev_period_start(period_start):
    """Berilgan davr boshidan bir oy oldingi 14-sana."""
    if period_start.month == 1:
        return datetime(period_start.year - 1, 12, 14)
    return datetime(period_start.year, period_start.month - 1, 14)


def _iso(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


async def report_data(start_dt, end_dt=None):
    """Kadrlar harakati hisobot ma'lumotlari (bot matni va Mini App uchun umumiy).
    end_dt=None bo'lsa — hozirgacha."""
    counts = await q.hr_event_counts(_iso(start_dt), _iso(end_dt) if end_dt else None)
    return {
        "start": start_dt, "end": end_dt, "counts": counts,
        "trial": await q.count_active_probations(kind="trial"),
        "learner": await q.count_active_probations(kind="learner"),
    }


async def build_report_text(start_dt, end_dt=None):
    """Kadrlar harakati hisobot matni. end_dt=None bo'lsa — hozirgacha."""
    data = await report_data(start_dt, end_dt)
    counts = data["counts"]
    active_prob = data["trial"]
    active_learner = data["learner"]

    if end_dt:
        period_line = (
            f"🗓 Davr: <b>{start_dt.strftime('%d.%m.%Y')} — "
            f"{end_dt.strftime('%d.%m.%Y')}</b>"
        )
    else:
        period_line = (
            f"🗓 Davr: <b>{start_dt.strftime('%d.%m.%Y')} — hozirgacha</b>"
        )

    lines = [
        "📊 <b>Kadrlar harakati hisoboti</b>",
        period_line,
        "━━━━━━━━━━━━",
        f"🟢 Ishga kirdi: <b>{counts['hired']}</b>",
        f"🔴 Ishdan ketdi: <b>{counts['left']}</b>",
        f"🔄 Boshqa filialga ko'chirildi: <b>{counts['transferred']}</b>",
        f"🧪 Sinovdagi xodimlar (hozirda): <b>{active_prob}</b>",
        f"🎓 O'rganuvchilar (hozirda): <b>{active_learner}</b>",
        f"✏️ Ism o'zgartirishlar: <b>{counts['name_changed']}</b>",
    ]
    return "\n".join(lines)


async def notify_it_users(bot: Bot, text: str):
    """Barcha IT xodim va adminlarga xabar yuboradi (takrorsiz)."""
    ids = set(await q.all_user_tg_ids(role=ROLE_IT))
    ids |= set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(bot, tid, text)


async def _is_it(tg_id):
    u = await q.get_user(tg_id)
    return u and u["role"] in (ROLE_IT, ROLE_ADMIN)


# ---------------- PANEL ----------------
@router.message(F.text == "🖥 IT xodim panel")
async def it_panel(message: Message, state: FSMContext):
    if not await _is_it(message.from_user.id):
        await message.answer("⛔ Sizda IT xodim paneli uchun ruxsat yo'q.")
        return
    await state.clear()
    trial_cnt = await q.count_active_probations(kind="trial")
    learner_cnt = await q.count_active_probations(kind="learner")
    ev = await q.it_event_counts()
    await message.answer(
        "🖥 <b>IT xodim paneli</b>\n"
        "━━━━━━━━━━━━\n"
        f"⏳ Dasturlarga kiritish kutilmoqda: <b>{ev['pending']}</b> ta "
        f"(🟢 {ev['pending_hired']} · 🔴 {ev['pending_left']})\n"
        f"🧪 Sinov muddatidagilar: <b>{trial_cnt}</b> ta\n"
        f"🎓 O'rganuvchilar: <b>{learner_cnt}</b> ta\n"
        "━━━━━━━━━━━━\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=kb.it_menu(),
    )


@router.message(F.text == "📊 Oylik hisobot (14-sana)")
async def it_report(message: Message):
    if not await _is_it(message.from_user.id):
        return
    start = period_start_for(now_tk())
    text = await build_report_text(start, end_dt=None)
    await message.answer(text)


# ---------------- XODIMLAR (filial -> filial xodimlari) ----------------
@router.message(F.text == "👥 Xodimlar")
async def it_employees(message: Message):
    if not await _is_it(message.from_user.id):
        return
    branches = await q.list_branches()
    if not branches:
        await message.answer("Hali filiallar yo'q.")
        return
    await message.answer(
        "👥 <b>Xodimlar</b>\n\nAvval <b>filialni</b> tanlang — so'ng o'sha "
        "filial xodimlari ro'yxati chiqadi:",
        reply_markup=kb.it_employee_branch_kb(branches),
    )


@router.callback_query(F.data.startswith("itempbr:"))
async def it_employees_by_branch(call: CallbackQuery):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    bid = int(call.data.split(":")[1]) or None
    if bid:
        branch = await q.get_branch(bid)
        branch_name = branch["name"] if branch else "—"
        employees = await q.list_employee_profiles(branch_id=bid)
    else:
        branch_name = "Filialsiz"
        # Filialsizlar — SQL da (avval barcha profillar yuklanib Python'da saralanardi)
        employees = await q.search_employees(no_branch=True, limit=None)
    if not employees:
        await call.message.answer(
            f"🏢 <b>{branch_name}</b> filialida xodim profillari yo'q."
        )
        await call.answer()
        return
    await call.message.answer(
        f"🏢 <b>{branch_name}</b>\n\nXodimlar: <b>{len(employees)}</b> ta\n"
        "Ism yoki filialni o'zgartirish uchun xodimni tanlang:",
        reply_markup=kb.employee_profiles_list_kb(employees[:30], prefix="itemp"),
    )
    await call.answer()


@router.callback_query(F.data.startswith("itemp:"))
async def it_employee_view(call: CallbackQuery):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    text = (
        f"👤 <b>{profile.get('full_name') or '-'}</b>\n"
        f"💼 Lavozim: {profile.get('position') or '-'}\n"
        f"🏢 Filial: {profile.get('branch_name') or '—'}"
    )
    await call.message.answer(text, reply_markup=kb.it_employee_kb(uid))
    await call.answer()


# ---- Ismni o'zgartirish ----
@router.callback_query(F.data.startswith("itren:"))
async def it_rename_start(call: CallbackQuery, state: FSMContext):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    await state.update_data(it_uid=uid)
    await state.set_state(ITForm.rename)
    await call.message.answer(
        f"✏️ <b>{profile.get('full_name') or 'Xodim'}</b> uchun yangi ism-familiyani yozing:"
    )
    await call.answer()


@router.message(ITForm.rename, F.text)
async def it_rename_save(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    uid = data.get("it_uid")
    await state.clear()
    new_name = message.text.strip()
    if len(new_name) < 3:
        await message.answer("❗️ Ism juda qisqa. Qayta urinib ko'ring.")
        return
    me = await q.get_user(message.from_user.id)
    old_name = await q.rename_user(uid, new_name)
    await q.add_hr_event(
        "name_changed", user_id=uid, full_name=new_name,
        old_value=old_name, new_value=new_name, created_by=me["id"] if me else None,
    )
    await q.add_log(
        message.from_user.id, me["full_name"] if me else "?",
        "ism_ozgartirdi", f"user#{uid}: {old_name} -> {new_name}",
    )
    await message.answer(
        f"✅ Ism o'zgartirildi:\n<s>{old_name or '-'}</s> → <b>{new_name}</b>"
    )
    # IT paneliga (barcha IT xodim/adminlarga) yangi ism haqida xabar
    await notify_it_users(
        bot,
        "✏️ <b>Xodim ism-familiyasi o'zgardi</b>\n"
        f"Eski: {old_name or '-'}\n"
        f"Yangi: <b>{new_name}</b>\n"
        f"O'zgartirdi: {me['full_name'] if me else '-'}",
    )
    # Xodimning o'ziga ham xabar
    profile = await q.get_employee_profile(uid)
    if profile and profile.get("tg_id"):
        await safe_send(
            bot, profile["tg_id"],
            f"ℹ️ Sizning ism-familiyangiz yangilandi: <b>{new_name}</b>",
        )


# ---- Boshqa filialga ko'chirish ----
@router.callback_query(F.data.startswith("itmove:"))
async def it_move_start(call: CallbackQuery):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    uid = int(call.data.split(":")[1])
    branches = await q.list_branches()
    if not branches:
        await call.answer("Filiallar yo'q.", show_alert=True)
        return
    await call.message.answer(
        "🔄 Xodim <b>qaysi filialga</b> ko'chiriladi?",
        reply_markup=kb.it_branch_pick_kb(branches, uid),
    )
    await call.answer()


@router.callback_query(F.data.startswith("itmovebr:"))
async def it_move_save(call: CallbackQuery, bot: Bot):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    _, uid, bid = call.data.split(":")
    uid, bid = int(uid), int(bid)
    profile = await q.get_employee_profile(uid)
    if not profile:
        await call.answer("Xodim topilmadi.", show_alert=True)
        return
    old_branch_id = profile.get("branch_id")
    old_branch = await q.get_branch(old_branch_id) if old_branch_id else None
    new_branch = await q.get_branch(bid)
    if old_branch_id == bid:
        await call.answer("Xodim allaqachon shu filialda.", show_alert=True)
        return
    me = await q.get_user(call.from_user.id)
    await q.set_employee_branch(uid, bid)
    old_name = old_branch["name"] if old_branch else "—"
    new_name = new_branch["name"] if new_branch else "—"
    await q.add_hr_event(
        "transferred", user_id=uid, full_name=profile.get("full_name"),
        old_value=old_name, new_value=new_name, branch_id=bid,
        created_by=me["id"] if me else None,
    )
    await q.add_log(
        call.from_user.id, me["full_name"] if me else "?",
        "filial_kochirdi", f"user#{uid}: {old_name} -> {new_name}",
    )
    await call.message.answer(
        f"✅ <b>{profile.get('full_name') or 'Xodim'}</b> ko'chirildi:\n"
        f"{old_name} → <b>{new_name}</b>"
    )
    await call.answer("Ko'chirildi ✅")
    if profile.get("tg_id"):
        await safe_send(
            bot, profile["tg_id"],
            f"🔄 Siz <b>{new_name}</b> filialiga ko'chirildingiz.",
        )


# ---------------- ISM O'ZGARTIRISHLAR TARIXI ----------------
@router.message(F.text == "✏️ Ism o'zgartirishlar")
async def it_name_changes(message: Message):
    if not await _is_it(message.from_user.id):
        return
    start = period_start_for(now_tk())
    events = await q.list_hr_events("name_changed", _iso(start), limit=50)
    if not events:
        await message.answer(
            "✏️ <b>Ism o'zgartirishlar</b>\n\nJoriy davrda o'zgartirishlar yo'q."
        )
        return
    lines = ["✏️ <b>Ism o'zgartirishlar (joriy davr)</b>", "━━━━━━━━━━━━"]
    for e in events:
        lines.append(
            f"• {e.get('old_value') or '-'} → <b>{e.get('new_value') or '-'}</b>"
            f"  ({(e.get('created_at') or '')[:16]})"
        )
    await message.answer("\n".join(lines))


# ---------------- ✅ ISHGA OLINDI / BO'SHATILDI — IT VAZIFASI ----------------
# Yangi xodim ishga olinsa — IT uni dasturlarga kiritadi, bo'shatilsa — o'chiradi.
# Bajarilgach ✅ qo'yiladi (moliyadagi «⏳ → ✅ ijro etildi» kabi). Yangi voqea
# haqida IT ga xabar avtomatik keladi (services/reminders.py · it_events_loop).
IT_EVENTS_BTN = kb.IT_EVENTS_BTN
_ST_LABELS = {"pending": "⏳ Kutilmoqda", "done": "✅ Bajarilgan", "all": "📋 Hammasi"}


def it_event_kb(e, back_status=None):
    """Voqea kartochkasi tugmalari: ✅ Bajarildi / ↩️ Qaytarish (+ ro'yxatga)."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    b = InlineKeyboardBuilder()
    suffix = f":{back_status}" if back_status else ""
    if e.get("it_done"):
        b.button(text="↩️ Bajarilmagan deb qaytarish", callback_data=f"itev:undo:{e['id']}{suffix}")
    else:
        b.button(text="✅ Bajarildi", callback_data=f"itev:done:{e['id']}{suffix}")
    if back_status:
        b.button(text="⬅️ Ro'yxatga", callback_data=f"itevl:{back_status}:0")
    b.adjust(1)
    return b.as_markup()


def _events_list_kb(data):
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from services import it_panel
    b = InlineKeyboardBuilder()
    c = data["counts"]
    status, page = data["status"], data["page"]
    tabs = (("pending", c["pending"]), ("done", c["done"]), ("all", None))
    for st, n in tabs:
        mark = "• " if st == status else ""
        label = _ST_LABELS[st] + (f" ({n})" if n is not None else "")
        b.button(text=mark + label, callback_data=f"itevl:{st}:0")
    for e in data["items"]:
        icon = "✅" if e["done"] else "⏳"
        kind = "🟢" if e["type"] == "hired" else "🔴"
        name = (e["full_name"] or "—")[:28]
        b.button(text=f"{icon} {kind} {name} · {it_panel._dt(e['created_at'])[:10]}",
                 callback_data=f"itev:view:{e['id']}:{status}")
    nav = []
    if page > 0:
        b.button(text="‹ Oldingi", callback_data=f"itevl:{status}:{page - 1}")
        nav.append(1)
    if data["has_next"]:
        b.button(text="Keyingi ›", callback_data=f"itevl:{status}:{page + 1}")
        nav.append(1)
    b.adjust(3, *([1] * len(data["items"])), *([len(nav)] if nav else []))
    return b.as_markup()


def _events_list_text(data):
    c = data["counts"]
    lines = [
        "✅ <b>Ishga olindi / ishdan bo'shatildi</b>",
        "━━━━━━━━━━━━",
        "Yangi xodim ishga olinsa — uni dasturlarga kiriting; bo'shatilsa — "
        "dasturlardan o'chiring. Bajargach «✅ Bajarildi» ni bosing.",
        "",
        f"⏳ Kutilmoqda: <b>{c['pending']}</b>  "
        f"(🟢 {c['pending_hired']} ishga olindi · 🔴 {c['pending_left']} bo'shatildi)",
        f"✅ Bajarilgan: <b>{c['done']}</b>",
    ]
    if not data["items"]:
        lines += ["", "🎉 Kutilayotgan ish yo'q." if data["status"] == "pending"
                  else "Hozircha ro'yxat bo'sh."]
    return "\n".join(lines)


@router.message(F.text == IT_EVENTS_BTN)
async def it_events_menu(message: Message):
    if not await _is_it(message.from_user.id):
        return
    from services import it_panel
    data = await it_panel.events("pending", 0)
    await message.answer(_events_list_text(data), reply_markup=_events_list_kb(data))


@router.callback_query(F.data.startswith("itevl:"))
async def it_events_list(call: CallbackQuery):
    if not await _is_it(call.from_user.id):
        await call.answer("⛔", show_alert=True)
        return
    from services import it_panel
    _, status, page = call.data.split(":")
    data = await it_panel.events(status, int(page))
    try:
        await call.message.edit_text(_events_list_text(data), reply_markup=_events_list_kb(data))
    except Exception:
        await call.message.answer(_events_list_text(data), reply_markup=_events_list_kb(data))
    await call.answer()


@router.callback_query(F.data.startswith("itev:"))
async def it_event_action(call: CallbackQuery):
    """itev:<view|done|undo>:<id>[:<ro'yxat holati>]"""
    from services import it_panel
    from services.manager import ActionError
    parts = call.data.split(":")
    action, eid = parts[1], int(parts[2])
    back = parts[3] if len(parts) > 3 else None
    user = await q.get_user(call.from_user.id)
    if not user or user["role"] not in it_panel.IT_ROLES:
        await call.answer("⛔ Faqat IT xodim uchun.", show_alert=True)
        return
    note = None
    if action in ("done", "undo"):
        try:
            await it_panel.set_done(user, eid, done=(action == "done"))
            note = "✅ Bajarildi deb belgilandi" if action == "done" else "↩️ Qaytarildi"
        except ActionError as err:
            note = err.message
    e = await q.get_it_event(eid)
    if not e:
        await call.answer("Voqea topilmadi.", show_alert=True)
        return
    try:
        await call.message.edit_text(it_panel.event_text(e), reply_markup=it_event_kb(e, back))
    except Exception:
        pass   # matn o'zgarmagan (masalan, boshqa IT xodim allaqachon belgilagan)
    await call.answer(note or "")
