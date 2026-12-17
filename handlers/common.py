"""Umumiy handlerlar: /start, majburiy obuna, yordam, asosiy menyu."""
from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from database import queries as q
from database.db import (
    ROLE_CANDIDATE, ROLE_HR, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_DIRECTOR,
    ROLE_MANAGER, ROLE_IT, ROLE_PHARMACIST,
)
from states import Reg, GenericEmpSearch
import keyboards as kb
from i18n import t, tf, norm_lang
from utils import check_subscription
from config import MINIAPP_URL

router = Router()


# ---------------- 📱 TELEGRAM MINI APP ----------------
@router.message(Command("app"))
@router.message(F.text == kb.MINIAPP_BTN)
async def open_miniapp(message: Message):
    """Ilovani ochish tugmasi (inline WebApp — foydalanuvchi ma'lumoti bilan ochiladi)."""
    if not MINIAPP_URL:
        await message.answer("📱 Ilova hali sozlanmagan. Botdan foydalanishda davom eting.")
        return
    await message.answer(
        "📱 <b>Gulnora Farm ilovasi</b>\n\n"
        "Anketa to'ldirish, ma'lumotlarni yangilash va filial rahbari paneli — "
        "hammasi bitta oynada. Bot ham avvalgidek ishlayveradi; botda boshlagan "
        "anketangizni ilovada davom ettirishingiz mumkin (va aksincha).",
        reply_markup=kb.miniapp_open_kb(),
    )

# Xodim qidiruvidan foydalana oladigan panel rollari
PANEL_ROLES = {
    ROLE_HR, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_DIRECTOR, ROLE_MANAGER,
    ROLE_IT, ROLE_PHARMACIST,
}


# ---------------- UMUMIY XODIM QIDIRUVI (ism bo'yicha, panelga mos) ----------------
@router.callback_query(F.data.startswith("empfind:"))
async def emp_find_start(call: CallbackQuery, state: FSMContext):
    """«🔍 Xodim qidirish» — moliya/IT/rahbar/direktor panellari uchun.

    Natija tugmalari qaysi panel chaqirganiga qarab (prefix) ochiladi."""
    user = await q.get_user(call.from_user.id)
    if not user or user.get("role") not in PANEL_ROLES:
        await call.answer("⛔", show_alert=True)
        return
    prefix = call.data.split(":")[1]
    await state.set_state(GenericEmpSearch.query)
    await state.update_data(emp_find_prefix=prefix)
    await call.message.answer(
        "🔤 Xodimning <b>ismi</b>, <b>@username</b>, <b>telefoni</b> yoki "
        "<b>ID</b> sini yozing.\n"
        "<i>To'liq yozish shart emas — bir qismi ham yetadi.</i>"
    )
    await call.answer()


@router.message(GenericEmpSearch.query, F.text)
async def emp_find_run(message: Message, state: FSMContext):
    data = await state.get_data()
    prefix = data.get("emp_find_prefix", "empview")
    await state.clear()
    user = await q.get_user(message.from_user.id)
    if not user or user.get("role") not in PANEL_ROLES:
        return
    # Filial rahbari faqat o'z filiali xodimlarini qidiradi
    branch_id = user.get("branch_id") if user.get("role") == ROLE_MANAGER else None
    text = message.text.strip()
    profiles = await q.search_employees(text=text, branch_id=branch_id)
    if not profiles:
        await message.answer(
            f"😔 «{text}» bo'yicha xodim topilmadi. Boshqa so'z bilan urinib ko'ring."
        )
        return
    await message.answer(
        f"🔍 <b>Qidiruv:</b> {text} — <b>{len(profiles)}</b> ta topildi\nTanlang:",
        reply_markup=kb.employee_profiles_list_kb(
            profiles[:30], prefix=prefix, with_search=False
        ),
    )


@router.callback_query(F.data.startswith("empdocs:"))
async def emp_docs_view(call: CallbackQuery):
    """«🪪 Hujjatlar» — xodimning pasport/ID oldi-orqa va diplom rasmini ko'rsatadi.
    Faqat HR / admin / filial rahbari / direktor uchun (maxfiy — kanalga chiqmaydi)."""
    # Ruxsat (rahbar — o'z filiali, direktor — o'z filiallari) va yuborish —
    # services/hiring.py da (Mini App «🪪 Hujjatlar» tugmasi bilan umumiy)
    from services.hiring import send_employee_documents
    from services.manager import ActionError
    user = await q.get_user(call.from_user.id)
    uid = int(call.data.split(":")[1])
    try:
        await send_employee_documents(call.bot, user, call.message.chat.id, uid)
    except ActionError as e:
        await call.answer(e.message, show_alert=True)
        return
    await call.answer()


async def show_subscription(message: Message):
    channels = await q.list_channels(active_only=True)
    if not channels:
        return False
    await message.answer(
        "📢 <b>Botdan foydalanish uchun quyidagi kanal(lar)ga obuna bo'ling:</b>\n\n"
        "Obuna bo'lgach «✅ Tekshirish» tugmasini bosing.",
        reply_markup=kb.subscription_kb(channels),
    )
    return True


async def send_main_menu(message: Message, user, lang=None):
    has_applied = False
    if user.get("role") == ROLE_CANDIDATE:
        has_applied = await q.count_applications(user["id"]) > 0
    lang = lang or user.get("lang")
    await message.answer(
        t("menu.main", lang),
        reply_markup=kb.main_menu(user["role"], has_applied, lang),
    )


# ---------------- TIL TANLASH ----------------
@router.message(tf("btn.lang"))
async def change_lang(message: Message, state: FSMContext, lang: str = None):
    """«🌐 Til» tugmasi — istalgan paytda tilni almashtirish."""
    await state.clear()
    await message.answer(t("lang.ask", lang), reply_markup=kb.lang_pick_kb())


@router.callback_query(F.data.startswith("setlang:"))
async def set_lang(call: CallbackQuery, state: FSMContext, bot: Bot):
    """Til tanlandi — saqlaymiz va menyuni yangi tilda qayta chiqaramiz."""
    new_lang = norm_lang(call.data.split(":")[1])
    await q.get_or_create_user(
        call.from_user.id, call.from_user.full_name, call.from_user.username,
    )
    await q.set_user_lang(call.from_user.id, new_lang)
    await state.clear()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(t("lang.changed", new_lang))

    user = await q.get_user(call.from_user.id)
    # Majburiy obuna tekshiruvi tildan keyin
    not_joined = await check_subscription(bot, call.from_user.id)
    if not_joined:
        await show_subscription(call.message)
        await call.answer()
        return
    has_applied = (
        user.get("role") == ROLE_CANDIDATE
        and await q.count_applications(user["id"]) > 0
    )
    await call.message.answer(
        t("start.welcome", new_lang),
        reply_markup=kb.main_menu(user["role"], has_applied, new_lang),
    )
    await call.answer()


# ---------------- ⚙️ SOZLAMALAR: eslatmalarni yoqish / o'chirish ----------------
def _settings_text(prefs, lang):
    on, off = t("set.on", lang), t("set.off", lang)
    return t("set.head", lang, verifix=on if prefs["verifix"] else off,
             work=on if prefs["work"] else off)


@router.message(tf("btn.settings"))
async def reminder_settings(message: Message, state: FSMContext, lang: str = None):
    """Xodim Verifiks (±5 daqiqa) va «ish vaqti boshlandi/tugadi» eslatmalarini
    o'zi yoqadi yoki o'chiradi. Standart — ikkalasi yoqilgan."""
    await state.clear()
    user = await q.get_user(message.from_user.id)
    if not user or user.get("role") == ROLE_CANDIDATE:
        await message.answer(t("menu.main", lang))
        return
    prefs = await q.get_reminder_prefs(message.from_user.id)
    await message.answer(_settings_text(prefs, lang),
                         reply_markup=kb.reminder_settings_kb(prefs, lang))


@router.callback_query(F.data.startswith("remset:"))
async def reminder_toggle(call: CallbackQuery, lang: str = None):
    kind = call.data.split(":", 1)[1]
    if kind not in q.REMINDER_KINDS:
        await call.answer()
        return
    user = await q.get_user(call.from_user.id)
    if not user or user.get("role") == ROLE_CANDIDATE:
        await call.answer("⛔", show_alert=True)
        return
    prefs = await q.get_reminder_prefs(call.from_user.id)
    prefs = await q.set_reminder_pref(call.from_user.id, kind, not prefs[kind])
    try:
        await call.message.edit_text(_settings_text(prefs, lang),
                                     reply_markup=kb.reminder_settings_kb(prefs, lang))
    except Exception:
        pass   # matn o'zgarmagan (tez-tez bosilgan)
    await call.answer(t("set.toggled_on" if prefs[kind] else "set.toggled_off", lang))


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot: Bot,
                    command: CommandObject = None, lang: str = None,
                    lang_chosen: bool = False):
    await state.clear()
    user = await q.get_or_create_user(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username,
    )
    await q.add_log(message.from_user.id, message.from_user.full_name, "start", "Botga kirdi")

    # Bloklangan foydalanuvchi
    if user.get("blocked"):
        await message.answer(t("start.blocked", lang))
        return

    # Til hali tanlanmagan (yangi odam) — avval tilni so'raymiz.
    # Til tanlangach `set_lang` menyuni o'zi chiqaradi.
    if not lang_chosen:
        await message.answer(t("lang.ask", lang), reply_markup=kb.lang_pick_kb())
        return

    # Majburiy obuna
    not_joined = await check_subscription(bot, message.from_user.id)
    if not_joined:
        await show_subscription(message)
        return

    # Kanaldagi vakansiya tagidagi «📝 Ishga ariza yuborish» tugmasi botni
    # `/start vac_<id>` deep-link bilan ochadi — anketa darhol boshlanadi.
    payload = (command.args if command else None) or ""
    if payload.strip().startswith("vac_"):
        from handlers.candidate import start_apply_from_deeplink

        if await start_apply_from_deeplink(message, state, payload.strip()):
            return

    # Rolga qarab turli xil xabarni ko'rsatish
    role = user.get("role", ROLE_CANDIDATE)

    # Agar hodim (employee, pharmacist, manager, director, accountant, it, admin, hr)
    # yoki HR tomonidan tasdiqlangan nomzod => asosiy menyu
    if role != ROLE_CANDIDATE:
        await send_main_menu(message, user, lang)
        return

    # Agar nomzod => arizalarining holati tekshiriladi
    applications = await q.user_applications(user["id"])

    if not applications:
        # Birinchi marta — xush kelibsiz xabari
        await message.answer(
            t("start.welcome", lang),
            reply_markup=kb.main_menu(ROLE_CANDIDATE, False, lang),
        )
    else:
        # Arizalar bor — oxirgi arizaning holati tekshiriladi
        latest_app = applications[0]  # eng yangi ariza
        if latest_app.get("status") == "accepted":
            # Tasdiqlangan — hodim paneli ko'rsatiladi
            await send_main_menu(message, user, lang)
        else:
            # Tasdiqlanmagan (new/interview/waiting) — kutish xabari
            await message.answer(
                t("start.pending", lang),
                reply_markup=kb.main_menu(ROLE_CANDIDATE, True, lang),
            )


@router.message(Reg.phone, F.contact)
async def reg_phone_contact(message: Message, state: FSMContext, bot: Bot):
    await q.update_phone(message.from_user.id, message.contact.phone_number)
    await state.clear()
    await message.answer("✅ Rahmat! Ma'lumotlaringiz saqlandi.")
    not_joined = await check_subscription(bot, message.from_user.id)
    if not_joined:
        await show_subscription(message)
        return
    user = await q.get_user(message.from_user.id)
    await send_main_menu(message, user)


@router.message(Reg.phone, F.text)
async def reg_phone_text(message: Message, state: FSMContext, bot: Bot):
    text = message.text.strip()
    # oddiy tekshiruv
    digits = "".join(c for c in text if c.isdigit())
    if len(digits) < 7:
        await message.answer(
            "❗️ Iltimos, «📱 Telefon raqamni yuborish» tugmasidan foydalaning "
            "yoki to'g'ri raqam kiriting.",
            reply_markup=kb.phone_kb(),
        )
        return
    await q.update_phone(message.from_user.id, text)
    await state.clear()
    await message.answer("✅ Rahmat! Ma'lumotlaringiz saqlandi.")
    not_joined = await check_subscription(bot, message.from_user.id)
    if not_joined:
        await show_subscription(message)
        return
    user = await q.get_user(message.from_user.id)
    await send_main_menu(message, user)


@router.callback_query(F.data == "check_sub")
async def check_sub_cb(call: CallbackQuery, bot: Bot):
    not_joined = await check_subscription(bot, call.from_user.id)
    if not_joined:
        await call.answer("❌ Siz hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
        return
    await call.message.delete()
    user = await q.get_user(call.from_user.id)
    await call.message.answer("✅ Obuna tasdiqlandi!")
    await send_main_menu(call.message, user)
    await call.answer()


@router.message(tf("btn.main_menu"))
async def to_main(message: Message, state: FSMContext, lang: str = None):
    await state.clear()
    user = await q.get_user(message.from_user.id)
    await send_main_menu(message, user, lang)


@router.message(tf("btn.help"))
@router.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "ℹ️ <b>Yordam</b>\n\n"
        "📝 <b>Ishga ariza topshirish</b> — yangi nomzod uchun to'liq anketa.\n"
        "🏢 <b>Gulnora Farm hodimi</b> — allaqachon ishlayotgan xodim o'zini ro'yxatdan "
        "o'tkazadi (ism, sana, yo'nalish, filial, ish vaqti, oylik, dam kuni, forma, rasm). "
        "So'rov HR tomonidan tasdiqlanadi.\n"
        "💼 <b>Vakansiyalar</b> — bo'sh ish o'rinlari.\n"
        "📄 <b>Mening arizalarim</b> — arizalaringiz holati.\n\n"
        "<b>Tasdiqlangan xodimlar uchun:</b>\n"
        "🔄 <b>Dam olish kunini almashtirish</b> — filial rahbari/HR tasdiqlaydi.\n"
        "📩 <b>HR ga murojaat</b> — ish vaqti, maosh yoki boshqa masala bo'yicha.\n"
        "👤 <b>Mening profilim</b> — shaxsiy ma'lumotlaringiz.\n\n"
        "Rolingizga qarab Farmatsevt, Filial rahbari, Direktor, Moliya bo'limi, HR yoki "
        "Admin paneli menyuda ko'rinadi.\n\n"
        "Savollar bo'lsa administrator bilan bog'laning."
    )
