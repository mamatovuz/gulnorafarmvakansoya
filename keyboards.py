"""Barcha klaviaturalar (reply va inline)."""
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from i18n import t, choices as i18n_choices, LANG_NAMES, LANGS, TEXTS as I18N_TEXTS
from config import MINIAPP_URL

# Telegram Mini App — menyudagi tugma (bosilsa ilovani ochish tugmasi yuboriladi).
# MINIAPP_URL sozlanmagan bo'lsa tugma umuman ko'rsatilmaydi.
MINIAPP_BTN = "📱 Ilova"
from database.db import (
    ROLE_ADMIN, ROLE_HR, ROLE_MANAGER, ROLE_EMPLOYEE, ROLE_PHARMACIST,
    ROLE_DIRECTOR, ROLE_ACCOUNTANT, ROLE_IT, ROLE_TECH, ROLE_CANDIDATE,
    application_list_label, request_status_label,
    TECH_CATEGORIES, TECH_RECUR_PERIODS,
)


def phone_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


EMPLOYEE_ROLES = (
    ROLE_MANAGER, ROLE_PHARMACIST, ROLE_DIRECTOR, ROLE_EMPLOYEE, ROLE_ACCOUNTANT,
)

# Xodim menyusidagi «HR ga murojaat» tugmasi (ish vaqti / maosh / boshqa masala)
HR_REQUEST_BTN = "📩 HR ga murojaat"

# Har qanday xodim o'z jarimalarini ko'radigan tugma (shu oy + o'tgan oy)
MY_FINES_BTN = "💸 Mening jarimalarim"
FINES_REPORT_BTN = "📊 Hisobot olish"  # Moliya paneli — jarimalar Excel hisoboti
DIRECTOR_REPORTS_BTN = "📑 Hisobotlar"  # Direktor paneli — Excel hisobotlar menyusi
# Moliya: jarimalarni ijro etish / bekor qilish (sabab bilan) paneli
FINES_CONTROL_BTN = "⚖️ Jarimalar nazorati"
# HR / direktor / rahbar: qaysi jarima ijro etilgan, qaysisi bekor qilingan
FINES_STATUS_BTN = "📋 Jarimalar holati"
# Filial rahbari: o'z filiali xodimiga jarima qo'llash
MANAGER_FINE_BTN = "💸 Jarima qo'llash"
# Moliya: har 10 kunda keladigan jarimalar ro'yxati (qo'lda ham ochiladi)
FINE_DIGEST_BTN = "🗓 10 kunlik jarimalar"

# Admin panelidagi «Ma'lumotlarni yangilash» kampaniyasi tugmasi
PROFILE_UPDATE_BTN = "🔄 Ma'lumotlarni yangilash"

# Admin/HR panelidagi «Ma'lumotlarni o'zgartirish» — xodim rol/filialini
# to'g'ridan-to'g'ri tahrirlash oqimi (empmanage.py)
EMP_MANAGE_BTN = "🛠 Ma'lumotlarni o'zgartirish"

# Asosiy menyu tugmalari — bosilganda yarim qolgan FSM oqimi bekor qilinadi
# (aks holda tugma matni ochiq anketa savoliga javob sifatida ketib qoladi).
# 📝 Anketa savollari va tugmalari muharriri (admin + HR) — handlers/formcfg.py
FORMCFG_BTN = "📝 Anketa savollari"

MENU_ESCAPE_BUTTONS = {
    FORMCFG_BTN,
    "👤 Mening profilim", "🔄 Dam olish kunini almashtirish", HR_REQUEST_BTN,
    MY_FINES_BTN,
    "💸 HR ga so'rov",  # eski nomdagi tugma (kesh qolgan klaviaturalar uchun)
    "💼 Vakansiyalar", "📄 Mening arizalarim", "🏠 Asosiy menyu",
    "👨‍💼 HR panel", "👑 Admin panel", "📈 Direktor panel", "🧮 Moliya bo'limi",
    "❌ Rad etilgan murojaatlar", "👥 Xodimlar",
    "🔐 Ishonch xabari", "📊 Bildirishnoma statistika",
    "🖥 IT xodim panel", "🏢 Filial rahbari panel", "💊 Farmatsevt panel",
    "🔧 Texnik xodim panel", "🆕 Yangi topshiriqlar", "🔧 Jarayondagi ishlar",
    "✅ Bajarilgan ishlar", "🔧 Texnik ishlar",
    EMP_MANAGE_BTN, "🔀 Filial almashtirish", "🧑‍💼 Ishdan bo'shaganlar",
    FINES_REPORT_BTN, DIRECTOR_REPORTS_BTN, "📑 Hisobot (Excel)",
    FINES_CONTROL_BTN, FINES_STATUS_BTN, MANAGER_FINE_BTN, "🚫 Jarimani bekor qilish",
    FINE_DIGEST_BTN,
    "📋 Kunlik dam olish tasdiqlari", "🛌 Kunlik dam olish",
    "🛌 Dam olish / sinov",
    MINIAPP_BTN,
    "✅ Ishga olindi / bo'shatildi",   # IT_EVENTS_BTN (pastda e'lon qilingan)
}
# Tarjima qilinadigan asosiy menyu tugmalari — BARCHA tillardagi ko'rinishi.
# Avval faqat o'zbekchasi bor edi: rus tilidagi xodim anketa o'rtasida
# «👤 Мой профиль» yoki «🌐 Язык» ni bossa, tugma matni savolga javob bo'lib
# yozilib qolardi (masalan ism-familiya o'rniga).
for _menu_key in ("btn.apply", "btn.staffreg", "btn.vacancies", "btn.my_apps",
                  "btn.profile", "btn.dayoff", "btn.hr_request", "btn.main_menu",
                  "btn.lang", "btn.settings"):
    MENU_ESCAPE_BUTTONS.update(I18N_TEXTS[_menu_key].values())


def main_menu(role, has_applied=False, lang=None):
    """Rolga qarab asosiy menyu (foydalanuvchi tilida).

    Yangi foydalanuvchi (nomzod, hali ariza topshirmagan) uchun faqat 2 ta tugma
    ko'rinadi. Ariza topshirgach yoki rol berilgach to'liq menyu chiqadi.
    """
    b = ReplyKeyboardBuilder()
    # «Ishga ariza topshirish» va «Gulnora Farm hodimi» tugmalari faqat nomzodga
    # ko'rinadi. Xodim sifatida tasdiqlangach (rol berilgach) ular olib tashlanadi.
    if role == ROLE_CANDIDATE:
        b.button(text=t("btn.apply", lang))
        b.button(text=t("btn.staffreg", lang))
        # Nomzod hali ariza topshirmagan bo'lsa — shu 2 ta tugma + til
        if not has_applied:
            if MINIAPP_URL:
                b.button(text=MINIAPP_BTN)
            b.button(text=t("btn.lang", lang))
            b.adjust(1)
            return b.as_markup(resize_keyboard=True)
    b.button(text=t("btn.vacancies", lang))
    # Ro'yxatdan o'tgan (tasdiqlangan) xodimlar uchun asosiy tugmalar
    if role in EMPLOYEE_ROLES:
        b.button(text=t("btn.profile", lang))
        b.button(text=t("btn.dayoff", lang))
        b.button(text=t("btn.hr_request", lang))
        b.button(text=MY_FINES_BTN)
        b.button(text=t("btn.lang", lang))
    if role == ROLE_MANAGER:
        b.button(text="🏢 Filial rahbari panel")
    if role == ROLE_PHARMACIST:
        b.button(text="💊 Farmatsevt panel")
    if role == ROLE_DIRECTOR:
        b.button(text="📈 Direktor panel")
        b.button(text="👑 Admin panel")   # direktor — administratorning barcha funksiyalari
    if role == ROLE_ACCOUNTANT:
        b.button(text="🧮 Moliya bo'limi")
    if role == ROLE_IT:
        b.button(text="🖥 IT xodim panel")
    if role == ROLE_TECH:
        b.button(text="🔧 Texnik xodim panel")
        b.button(text=t("btn.profile", lang))
        b.button(text=t("btn.hr_request", lang))
        b.button(text=MY_FINES_BTN)
        b.button(text=t("btn.lang", lang))
    if role == ROLE_HR:
        b.button(text="👨‍💼 HR panel")
    if role == ROLE_ADMIN:
        b.button(text="👨‍💼 HR panel")
        b.button(text="👑 Admin panel")
        b.button(text="📈 Direktor panel")
        b.button(text="🧮 Moliya bo'limi")
        b.button(text="🖥 IT xodim panel")
        b.button(text="🏢 Filial rahbari panel")
        b.button(text="🔧 Texnik xodim panel")
    # ⚙️ Sozlamalar — Verifiks / ish vaqti eslatmalarini xodim o'zi yoqadi-o'chiradi
    if role != ROLE_CANDIDATE:
        b.button(text=t("btn.settings", lang))
    if MINIAPP_URL:
        b.button(text=MINIAPP_BTN)
    b.adjust(2, 2, 2, 2, 2, 2)
    return b.as_markup(resize_keyboard=True)


def reminder_settings_kb(prefs, lang=None):
    """⚙️ Sozlamalar: har eslatma uchun bitta tugma — bosilsa holati almashadi."""
    b = InlineKeyboardBuilder()
    for kind, key in (("verifix", "set.verifix"), ("work", "set.work")):
        state = t("set.on" if prefs.get(kind, True) else "set.off", lang)
        b.button(text=f"{t(key, lang)}: {state}", callback_data=f"remset:{kind}")
    b.adjust(1)
    return b.as_markup()


def miniapp_open_kb(label="📱 Ilovani ochish"):
    """Inline WebApp tugmasi — Telegram initData (foydalanuvchi) bilan ochiladi."""
    from aiogram.types import WebAppInfo
    b = InlineKeyboardBuilder()
    b.button(text=label, web_app=WebAppInfo(url=MINIAPP_URL))
    return b.as_markup()


def miniapp_route_kb(label, route):
    """Ilovaning aniq sahifasini ochuvchi tugma (?go=form/apply). URL yo'q bo'lsa — None."""
    if not MINIAPP_URL:
        return None
    from aiogram.types import WebAppInfo
    sep = "&" if "?" in MINIAPP_URL else "?"
    b = InlineKeyboardBuilder()
    b.button(text=label, web_app=WebAppInfo(url=f"{MINIAPP_URL}{sep}go={route}"))
    return b.as_markup()


# ---------------- ARIZA klaviaturalari ----------------
CANCEL_BTN = "❌ Bekor qilish"          # kanonik (o'zbekcha) variant
# Bekor qilish tugmasining barcha tildagi ko'rinishlari — filtrlar uchun
CANCEL_BUTTONS = {CANCEL_BTN, "❌ Отмена"}


def cancel_text(lang=None):
    return t("btn.cancel", lang)


def _choices(options, row=2, lang=None):
    b = ReplyKeyboardBuilder()
    for o in options:
        b.button(text=o)
    b.button(text=cancel_text(lang))
    b.adjust(row)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def _group_kb(group, row=2, lang=None):
    """i18n tanlov guruhi bo'yicha klaviatura (foydalanuvchi tilida)."""
    return _choices(i18n_choices(group, lang), row=row, lang=lang)


def cancel_kb(lang=None):
    b = ReplyKeyboardBuilder()
    b.button(text=cancel_text(lang))
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def lang_pick_kb():
    """Til tanlash (inline) — /start da va «🌐 Til» tugmasida."""
    b = InlineKeyboardBuilder()
    for code in LANGS:
        b.button(text=LANG_NAMES[code], callback_data=f"setlang:{code}")
    b.adjust(1)
    return b.as_markup()


REGION_DISTRICTS = {
    "Toshkent shahri": [
        "Bektemir", "Chilonzor", "Mirobod", "Mirzo Ulug'bek", "Olmazor",
        "Sergeli", "Shayxontohur", "Uchtepa", "Yakkasaroy", "Yashnobod",
        "Yunusobod", "Yangihayot",
    ],
    "Toshkent viloyati": [
        "Angren", "Bekobod", "Bo'ka", "Bo'stonliq", "Chinoz", "Chirchiq",
        "Ohangaron", "Olmaliq", "Oqqo'rg'on", "Parkent", "Piskent",
        "Qibray", "Quyichirchiq", "Toshkent tumani", "Yangiyo'l",
        "Yuqorichirchiq", "Zangiota",
    ],
    "Andijon": [
        "Andijon shahri", "Andijon tumani", "Asaka", "Baliqchi", "Bo'ston",
        "Buloqboshi", "Izboskan", "Jalaquduq", "Marhamat", "Oltinko'l",
        "Paxtaobod", "Qo'rg'ontepa", "Shahrixon", "Ulug'nor", "Xo'jaobod",
    ],
    "Farg'ona": [
        "Farg'ona shahri", "Beshariq", "Bog'dod", "Buvayda", "Dang'ara",
        "Furqat", "Marg'ilon", "Oltiariq", "Qo'qon", "Quva", "Rishton",
        "So'x", "Toshloq", "Uchko'prik", "Yozyovon",
    ],
    "Namangan": [
        "Namangan shahri", "Chortoq", "Chust", "Kosonsoy", "Mingbuloq",
        "Norin", "Pop", "To'raqo'rg'on", "Uchqo'rg'on", "Uychi",
        "Yangiqo'rg'on",
    ],
    "Samarqand": [
        "Samarqand shahri", "Bulung'ur", "Ishtixon", "Jomboy", "Kattaqo'rg'on",
        "Narpay", "Nurobod", "Oqdaryo", "Paxtachi", "Pastdarg'om",
        "Payariq", "Qo'shrabot", "Toyloq", "Urgut",
    ],
    "Buxoro": [
        "Buxoro shahri", "Buxoro tumani", "G'ijduvon", "Jondor", "Kogon",
        "Olot", "Peshku", "Qorako'l", "Qorovulbozor", "Romitan",
        "Shofirkon", "Vobkent",
    ],
    "Jizzax": [
        "Jizzax shahri", "Arnasoy", "Baxmal", "Do'stlik", "Forish",
        "G'allaorol", "Mirzacho'l", "Paxtakor", "Yangiobod", "Zafarobod",
        "Zarbdor", "Zomin",
    ],
    "Sirdaryo": [
        "Guliston", "Boyovut", "Mirzaobod", "Oqoltin", "Sardoba",
        "Sayxunobod", "Sirdaryo", "Xovos", "Yangiyer", "Shirin",
    ],
    "Qashqadaryo": [
        "Qarshi", "Chiroqchi", "Dehqonobod", "G'uzor", "Kasbi", "Kitob",
        "Koson", "Mirishkor", "Muborak", "Nishon", "Qamashi", "Shahrisabz",
        "Yakkabog'",
    ],
    "Surxondaryo": [
        "Termiz", "Angor", "Bandixon", "Boysun", "Denov", "Jarqo'rg'on",
        "Muzrabot", "Oltinsoy", "Qiziriq", "Qumqo'rg'on", "Sariosiyo",
        "Sherobod", "Sho'rchi", "Uzun",
    ],
    "Navoiy": [
        "Navoiy shahri", "Karmana", "Konimex", "Navbahor", "Nurota",
        "Qiziltepa", "Tomdi", "Uchquduq", "Xatirchi", "Zarafshon",
    ],
    "Xorazm": [
        "Urganch", "Bog'ot", "Gurlan", "Hazorasp", "Xiva", "Qo'shko'pir",
        "Shovot", "Tuproqqal'a", "Xonqa", "Yangiariq", "Yangibozor",
    ],
    "Qoraqalpog'iston": [
        "Nukus", "Amudaryo", "Beruniy", "Chimboy", "Ellikqal'a", "Kegeyli",
        "Mo'ynoq", "Qanliko'l", "Qo'ng'irot", "Qorao'zak", "Shumanay",
        "Taxtako'pir", "To'rtko'l", "Xo'jayli",
    ],
}


def apply_city_kb():
    return _choices(list(REGION_DISTRICTS.keys()), row=2)


def apply_district_kb(region):
    districts = REGION_DISTRICTS.get(region, [])
    return _choices(districts or ["Tuman ro'yxatda yo'q"], row=2)


def apply_branch_kb(branches):
    b = ReplyKeyboardBuilder()
    for br in branches:
        b.button(text=f"📍 {br['name']}")
    b.button(text=CANCEL_BTN)
    b.adjust(2)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


POSITIONS = [
    "💊 Farmatsevt", "👨‍💼 Filial rahbari", "👔 Direktor", "🧮 Moliya bo'limi",
    "🧹 Tozalik xodimi", "📦 Omborchi", "🚚 Haydovchi",
]


def apply_position_kb(names=None):
    """names — bazadagi yo'nalishlar; bo'sh bo'lsa standart ro'yxat."""
    return _choices(list(names) if names else POSITIONS, row=2)


def positions_manage_kb(positions):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Lavozim qo'shish", callback_data="pos_add")
    for p in positions:
        b.button(text=f"🗑 {p['name']}", callback_data=f"pos_del:{p['id']}")
    b.adjust(1)
    return b.as_markup()


def apply_shift_kb(lang=None):
    return _group_kb("shift", row=1, lang=lang)


# Sinov/ishga qabulda smena tanlash (inline)
PROBATION_SHIFTS = ["🌞 Ertalabgi smena", "🌙 Kechki smena", "🔄 Farqi yo'q"]


def tech_issue_confirm_kb():
    """Texnik nosozlikni HR ga yuborishdan oldin tasdiqlash."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, HR ga yuborilsin", callback_data="techissue:send")
    b.button(text="❌ Yo'q, bekor qilish", callback_data="techissue:cancel")
    b.adjust(1)
    return b.as_markup()


def probation_shift_kb():
    b = InlineKeyboardBuilder()
    for i, s in enumerate(PROBATION_SHIFTS):
        b.button(text=s, callback_data=f"probshift:{i}")
    b.adjust(1)
    return b.as_markup()


def probation_arrival_kb(pid):
    """Filial rahbari uchun — sinov/o'rganuvchi xodim ishga keldimi?
    «✅ Ishga keldi» bosilsagina xodim xodimlar ro'yxatiga qo'shiladi."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ishga keldi", callback_data=f"probarr:ok:{pid}")
    b.button(text="❌ Kelmadi", callback_data=f"probarr:no:{pid}")
    b.adjust(2)
    return b.as_markup()


def apply_gender_kb(lang=None):
    return _group_kb("gender", row=2, lang=lang)


def apply_criminal_kb(lang=None):
    return _group_kb("criminal", row=2, lang=lang)


def apply_marital_kb(lang=None):
    return _group_kb("marital", row=1, lang=lang)


def apply_children_kb(lang=None):
    return _group_kb("children", row=2, lang=lang)


def apply_level_kb(lang=None):
    return _choices(["❌ Bilmayman", "🟡 Bazaviy", "🟠 O'rtacha", "🟢 Yaxshi"],
                    row=2, lang=lang)


# Kompyuter savodxonligi — Word/Excel savollari o'rniga bitta savol
COMPUTER_LEVELS = ["✅ Ha", "🟠 O'rtacha", "❌ Yo'q"]


def apply_computer_kb(lang=None):
    return _group_kb("computer", row=3, lang=lang)


def apply_experience_kb(lang=None):
    return _group_kb("experience", row=2, lang=lang)


def apply_prev_years_kb(lang=None):
    return _group_kb("prev_years", row=2, lang=lang)


def apply_work_intent_kb(lang=None):
    return _group_kb("work_intent", row=2, lang=lang)


def apply_uniform_kb(lang=None):
    return _group_kb("uniform", row=1, lang=lang)


def position_extra_options(position, lang=None):
    """«Lavozim savoli» variantlari — bot tugmalari va Mini App uchun bitta ro'yxat."""
    p = (position or "").lower()
    if "farm" in p:
        # Ma'lumot ro'yxati bilan bir xil + sertifikat varianti
        extra = "✅ Sertifikatim bor" if (lang or "uz") == "uz" else "✅ Есть сертификат"
        return i18n_choices("education", lang) + [extra]
    if "filial rahbari" in p:
        return ["🚫 Tajribam yo'q", "👥 1-5 xodim", "👥 6-15 xodim", "👥 15+ xodim"]
    if "direktor" in p or "director" in p:
        return ["🟡 1-3 yil", "🟠 3-5 yil", "🟢 5+ yil", "🚫 Tajribam yo'q"]
    return i18n_choices("experience", lang)


def apply_position_extra_kb(position, lang=None):
    p = (position or "").lower()
    row = 1 if "farm" in p else 2
    return _choices(position_extra_options(position, lang), row=row, lang=lang)


def apply_phone_kb(lang=None):
    b = ReplyKeyboardBuilder()
    share = ("📲 Отправить номер телефона" if (lang or "uz") == "ru"
             else "📲 Telefon raqamni yuborish")
    b.button(text=share, request_contact=True)
    b.button(text=cancel_text(lang))
    b.adjust(1)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def apply_resume_kb(lang=None):
    b = ReplyKeyboardBuilder()
    b.button(text=t("btn.skip", lang))
    b.button(text=cancel_text(lang))
    b.adjust(1)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def apply_confirm_kb():
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data="app_confirm")
    b.button(text="✏️ Tahrirlash", callback_data="app_edit")
    b.button(text="❌ Bekor qilish", callback_data="app_cancel")
    b.adjust(1)
    return b.as_markup()


# Tahrirlash uchun maydonlar ro'yxati
EDIT_FIELDS = [
    ("full_name", "👤 Ism-sharif"),
    ("birth_date", "📅 Tug'ilgan sana"),
    ("city", "🌆 Shahar/viloyat"),
    ("district", "📍 Tuman"),
    ("address", "🏠 Aniq manzil"),
    ("branch", "🏢 Filial"),
    ("position", "💼 Lavozim"),
    ("position_extra", "🧩 Lavozim savoli"),
    ("shift", "🕒 Smena"),
    ("education", "🎓 Ma'lumot"),
    ("exp_years", "💼 Umumiy tajriba"),
    ("prev_years", "🏢 Oldingi ish yili"),
    ("criminal", "⚖️ Sudlanganlik"),
    ("marital", "👨‍👩‍👧 Oilaviy holat"),
    ("children", "👶 Farzand"),
    ("prev_salary", "💰 Oldingi maosh"),
    ("computer_level", "💻 Kompyuter savodxonligi"),
    ("languages", "🌍 Tillar"),
    ("work_intent", "📅 Ishlash niyati"),
    ("reason", "✍️ Sabab"),
    ("phone", "📱 Telefon"),
]


def apply_edit_fields_kb():
    b = InlineKeyboardBuilder()
    for key, label in EDIT_FIELDS:
        b.button(text=label, callback_data=f"ef:{key}")
    b.button(text="📸 Rasm", callback_data="ef:photo")
    b.button(text="⬅️ Orqaga", callback_data="ef_back")
    b.adjust(2)
    return b.as_markup()


def reject_reason_kb(aid):
    """Arizani rad etishda: tayyor javoblar ro'yxati yoki o'z matni."""
    b = InlineKeyboardBuilder()
    b.button(text="📋 Tayyor javoblar", callback_data=f"apprejlist:{aid}")
    b.button(text="🔤 Umumiy (lotincha)", callback_data=f"apprejt:{aid}:lat")
    b.button(text="🔡 Умумий (кириллча)", callback_data=f"apprejt:{aid}:cyr")
    b.button(text="✍️ O'zim yozaman", callback_data=f"apprejw:{aid}")
    b.button(text="✏️ Umumiy javobni tahrirlash", callback_data="rejtpl:menu")
    b.adjust(1)
    return b.as_markup()


def reject_templates_kb(aid):
    """Bir nechta tayyor rad javoblari ro'yxati — bittasini tanlab yuboriladi."""
    from utils import REJECT_REASON_TEMPLATES
    b = InlineKeyboardBuilder()
    for key, (label, _text) in REJECT_REASON_TEMPLATES.items():
        b.button(text=label, callback_data=f"apprejpick:{aid}:{key}")
    b.button(text="⬅️ Orqaga", callback_data=f"apprejback:{aid}")
    b.adjust(1)
    return b.as_markup()


def reject_template_menu_kb():
    """Tayyor javob matnini tahrirlash — qaysi tildagi matn tahrirlanadi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔤 Lotincha matnni tahrirlash", callback_data="rejtpl:edit:lat")
    b.button(text="🔡 Кириллча matnni tahrirlash", callback_data="rejtpl:edit:cyr")
    b.button(text="♻️ Standart matnni tiklash", callback_data="rejtpl:reset")
    b.adjust(1)
    return b.as_markup()


def reject_template_reset_kb():
    """Standart matnni tiklashda til tanlash."""
    b = InlineKeyboardBuilder()
    b.button(text="🔤 Lotincha", callback_data="rejtpl:resetdo:lat")
    b.button(text="🔡 Кириллча", callback_data="rejtpl:resetdo:cyr")
    b.button(text="⬅️ Orqaga", callback_data="rejtpl:menu")
    b.adjust(2, 1)
    return b.as_markup()


def apply_missing_fields_kb(missing):
    """To'ldirilmagan majburiy maydonlar uchun tugmalar.

    missing — [(tahrir_kaliti, nomi), ...]"""
    b = InlineKeyboardBuilder()
    for key, label in missing:
        b.button(text=f"✏️ {label}", callback_data=f"ef:{key}")
    b.adjust(1)
    return b.as_markup()


def subscription_kb(channels):
    b = InlineKeyboardBuilder()
    for ch in channels:
        url = ch.get("url") or (f"https://t.me/{ch['chat_id'].lstrip('@')}" if ch.get("chat_id", "").startswith("@") else "https://t.me/")
        b.button(text=f"📢 {ch.get('title') or 'Kanal'}", url=url)
    b.button(text="✅ Tekshirish", callback_data="check_sub")
    b.adjust(1)
    return b.as_markup()


# ---------------- NOMZOD ----------------
def vacancies_list_kb(vacancies, prefix="vac"):
    b = InlineKeyboardBuilder()
    for v in vacancies:
        branch = f" · {v['branch_name']}" if v.get("branch_name") else ""
        b.button(text=f"💼 {v['title']}{branch}", callback_data=f"{prefix}:{v['id']}")
    b.adjust(1)
    return b.as_markup()


def applications_list_kb(apps, prefix="appview"):
    b = InlineKeyboardBuilder()
    for a in apps:
        b.button(
            text=application_list_label(a),
            callback_data=f"{prefix}:{a['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def waiters_list_kb(apps, page=0, per_page=10):
    """Kutuvchi nomzodlar ro'yxati. 10 tadan ko'p bo'lsa ◀️▶️ paginatsiya chiqadi."""
    b = InlineKeyboardBuilder()
    pages = max(1, (len(apps) + per_page - 1) // per_page)
    page = max(0, min(page, pages - 1))
    for a in apps[page * per_page:(page + 1) * per_page]:
        b.row(InlineKeyboardButton(
            text=application_list_label(a), callback_data=f"appview:{a['id']}"
        ))
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton(
                text="◀️ Oldingi", callback_data=f"waitpage:{page - 1}"))
        nav.append(InlineKeyboardButton(
            text=f"{page + 1}/{pages}", callback_data="waitnoop"))
        if page < pages - 1:
            nav.append(InlineKeyboardButton(
                text="Keyingi ▶️", callback_data=f"waitpage:{page + 1}"))
        b.row(*nav)
    return b.as_markup()


def vacancy_detail_kb(vid):
    b = InlineKeyboardBuilder()
    b.button(text="📝 Ariza topshirish", callback_data=f"apply:{vid}")
    b.button(text="⬅️ Orqaga", callback_data="vac_back")
    b.adjust(1)
    return b.as_markup()


def confirm_interview_kb(interview_id):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"iok:{interview_id}")
    b.button(text="🔄 Boshqa vaqt taklif qilish", callback_data=f"ire:{interview_id}")
    b.adjust(1)
    return b.as_markup()


# ---------------- HR PANEL ----------------
# HR panelidagi bo'lim (submenu) tugmalari — bosilganda ichki tugmalar chiqadi
HR_SEC_REQUESTS = "📨 So'rovlar"
HR_SEC_APPS = "📋 Arizalar / nomzodlar"
HR_SEC_ATT = "🛌 Dam olish / sinov"
HR_SEC_ADVANCE = "💵 Avans / maosh"
HR_SEC_BROADCAST = "📢 Xabarnomalar"
HR_SEC_MANAGE = "🛠 Xodimlarni boshqarish"
HR_BACK_BTN = "👨‍💼 HR panel"
# Filiallar kunlik dam olish rejasini tasdiqladimi — ✅/❌ ro'yxat
DAYOFF_STATUS_BTN = "📋 Kunlik dam olish tasdiqlari"


def hr_menu():
    """HR bosh menyusi — tugmalar bo'limlarga (submenu) yig'ilgan."""
    b = ReplyKeyboardBuilder()
    b.button(text="📊 Dashboard")
    b.button(text=HR_SEC_APPS)
    b.button(text=HR_SEC_REQUESTS)
    b.button(text=HR_SEC_MANAGE)
    b.button(text=HR_SEC_ATT)
    b.button(text=HR_SEC_ADVANCE)
    b.button(text=HR_SEC_BROADCAST)
    b.button(text="💼 Vakansiyalar (HR)")
    b.button(text="🏷 Lavozimlar")
    b.button(text="👕 Forma nazorati")
    b.button(text="🎓 Diplom statistikasi")
    b.button(text="🔧 Texnik ishlar")
    b.button(text="🔍 Qidiruv")
    b.button(text=FORMCFG_BTN)
    b.button(text="🏠 Asosiy menyu")
    b.adjust(2, 2, 2, 2, 2, 2, 2, 1)
    return b.as_markup(resize_keyboard=True)


def _hr_section_kb(buttons):
    b = ReplyKeyboardBuilder()
    for txt in buttons:
        b.button(text=txt)
    b.button(text=HR_BACK_BTN)
    # tugmalarni 2 ustunga joylaymiz, oxirgi «orqaga» alohida
    rows = [2] * (len(buttons) // 2)
    if len(buttons) % 2:
        rows.append(1)
    rows.append(1)
    b.adjust(*rows)
    return b.as_markup(resize_keyboard=True)


def hr_requests_menu():
    return _hr_section_kb([
        "📨 Rahbar so'rovlari",
        "🧾 Xodim so'rovlari",
        "💸 Maosh so'rovlari",
        "🕒 Ish vaqti so'rovlari",
        "🏢 Filial o'zgartirish so'rovlari",
    ])


def hr_applications_menu():
    return _hr_section_kb([
        "📥 Arizalar",
        "⏳ Kutuvchilar",
        "📅 Suhbatlar",
        "⭐ Saralanganlar",
        "💊 Farmatsevtlar",
        "❌ Rad etilgan murojaatlar",
    ])


def hr_attendance_menu():
    return _hr_section_kb([
        "🛌 Dam olish so'rovlari",
        DAYOFF_STATUS_BTN,
        "🛌 Kunlik dam olish",
        "🧪 Sinov muddati",
    ])


def hr_advance_menu():
    return _hr_section_kb([
        "💵 Avans",
        "💵 Avans sozlamalari",
        "🔄 Avans so'rovini boshidan yuborish",
    ])


def hr_broadcast_menu():
    return _hr_section_kb([
        "📢 Xabarnoma",
        "🔐 Ishonch xabari",
        "📊 Bildirishnoma statistika",
        "📊 Excel eksport",
    ])


def hr_manage_menu():
    return _hr_section_kb([
        "👥 Xodimlar",
        EMP_MANAGE_BTN,
        "🔀 Filial almashtirish",
        "🚫 Ishdan bo'shatish",
        "🧑‍💼 Ishdan bo'shaganlar",
        FINES_STATUS_BTN,
    ])


def rejected_requests_kb(apps, regs):
    """Rad etilgan arizalar va xodim so'rovlari — bitta inline ro'yxatda."""
    b = InlineKeyboardBuilder()
    for a in apps:
        name = a.get("full_name") or "Nomzod"
        pos = a.get("vacancy_title") or a.get("position") or "-"
        b.button(text=f"📄 #{a['id']} {name} · {pos}", callback_data=f"appview:{a['id']}")
    for r in regs:
        name = r.get("full_name") or "Xodim"
        pos = r.get("position") or "-"
        b.button(text=f"🧾 #{r['id']} {name} · {pos}", callback_data=f"rejreg:{r['id']}")
    b.adjust(1)
    return b.as_markup()


def _probation_btn_tail(p):
    """Ro'yxat tugmasi oxiri: necha kun qoldi / qachon tugadi / qachon chiqadi."""
    from utils import days_left_until, iso_to_display
    st = p.get("status")
    if st == "awaiting":
        return f"chiqishi: {iso_to_display(p.get('start_date'))[:5]}"
    if st == "active":
        left = days_left_until(p.get("end_date"))
        if left is not None and left >= 0:
            return "bugun tugaydi" if left == 0 else f"{left} kun qoldi"
    if st in ("active", "finished"):
        return f"{iso_to_display(p.get('end_date'))[:5]} tugadi"
    return {
        "passed": "doimiy", "no_show": "kelmadi", "dismissed": "bo'shatilgan",
        "replaced": "qayta qabul",
    }.get(st, st or "-")


def probations_list_kb(probations, prefix="probview", mark=None):
    """Sinov/o'rganish ro'yxati. `mark` — barcha tugmalar uchun bitta belgi
    (toifa: ⚠️ / 🟢 / ⏳ / 🏁). Berilmasa holatdan aniqlanadi."""
    b = InlineKeyboardBuilder()
    for p in probations:
        m = mark or {"finished": "🏁", "awaiting": "⏳"}.get(p.get("status"), "🟢")
        kind = "🎓" if p.get("kind") == "learner" else ""
        name = p.get("full_name") or "-"
        branch = p.get("branch_name") or "-"
        b.button(
            text=f"{m}{kind} {name} · {branch} · {_probation_btn_tail(p)}",
            callback_data=f"{prefix}:{p['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def probation_panel_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🗂 Yakunlanganlar arxivi", callback_data="probarch")
    b.adjust(1)
    return b.as_markup()


def probation_actions_kb(p):
    """Sinov kartochkasi ostidagi amallar — holatga qarab."""
    b = InlineKeyboardBuilder()
    pid = p["id"]
    st = p.get("status")
    if st == "awaiting":
        b.button(text="✅ Ishga keldi (HR tasdiqlaydi)", callback_data=f"probarr:ok:{pid}")
        b.button(text="❌ Kelmadi", callback_data=f"probarr:no:{pid}")
        b.button(text="🔔 Rahbarga qayta yuborish", callback_data=f"probnudge:{pid}")
        b.adjust(2, 1)
        return b.as_markup()
    if st in ("active", "finished") and p.get("has_profile", 1):
        b.button(text="✅ Doimiy xodim qilish", callback_data=f"probpass:{pid}")
        b.button(text="🔁 Muddatni uzaytirish", callback_data=f"probext:{pid}")
        b.button(text="🚫 Ishdan bo'shatish", callback_data=f"hrfask:{p['user_id']}")
        b.adjust(1)
        return b.as_markup()
    return None


def probation_pass_confirm_kb(pid):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, doimiy xodim", callback_data=f"probpassok:{pid}")
    b.button(text="❌ Bekor qilish", callback_data=f"probpassno:{pid}")
    b.adjust(1)
    return b.as_markup()


def applications_filter_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🧭 Kanban", callback_data="apps:kanban")
    b.button(text="🔎 Keng filter", callback_data="apps:filter")
    b.button(text="🆕 Yangi", callback_data="apps:new")
    b.button(text="📅 Suhbatga", callback_data="apps:interview")
    b.button(text="✅ Qabul", callback_data="apps:accepted")
    b.button(text="❌ Rad", callback_data="apps:rejected")
    b.button(text="📋 Barchasi", callback_data="apps:all")
    b.adjust(2, 2, 2, 1)
    return b.as_markup()


def kanban_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🆕 Yangi arizalar", callback_data="apps:new")
    b.button(text="📅 Suhbatdagilar", callback_data="apps:interview")
    b.button(text="✅ Qabul qilinganlar", callback_data="apps:accepted")
    b.button(text="❌ Rad etilganlar", callback_data="apps:rejected")
    b.button(text="🔎 Keng filter", callback_data="apps:filter")
    b.adjust(2, 2, 1)
    return b.as_markup()


def application_advanced_filter_kb(branches):
    b = InlineKeyboardBuilder()
    b.button(text="🆕 Status: yangi", callback_data="fltstatus:new")
    b.button(text="📅 Status: suhbat", callback_data="fltstatus:interview")
    b.button(text="✅ Status: qabul", callback_data="fltstatus:accepted")
    b.button(text="❌ Status: rad", callback_data="fltstatus:rejected")
    b.button(text="👕 Forma bor", callback_data="fltuniform:yes")
    b.button(text="👕 Forma yo'q", callback_data="fltuniform:no")
    b.button(text="➖ Forma noma'lum", callback_data="fltuniform:unknown")
    b.button(text="💼 Lavozim yozish", callback_data="flttxt:position")
    b.button(text="🌆 Shahar yozish", callback_data="flttxt:city")
    b.button(text="📍 Tuman yozish", callback_data="flttxt:district")
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"fltbr:{br['id']}")
    b.adjust(2)
    return b.as_markup()


def application_branch_filter_kb(branch_id):
    """Tanlangan filial ichidagi arizalarni holat va ma'lumot bo'yicha ajratish."""
    b = InlineKeyboardBuilder()
    b.button(text="📋 Barcha arizalar", callback_data=f"fltbrall:{branch_id}")
    b.button(text="🆕 Yangi", callback_data=f"fltbrstatus:{branch_id}:new")
    b.button(text="📅 Suhbat", callback_data=f"fltbrstatus:{branch_id}:interview")
    b.button(text="✅ Qabul", callback_data=f"fltbrstatus:{branch_id}:accepted")
    b.button(text="❌ Rad etilgan", callback_data=f"fltbrstatus:{branch_id}:rejected")
    b.button(text="⏳ Kutuvda", callback_data=f"fltbrstatus:{branch_id}:waiting")
    b.button(text="🟢 Doimiy qabul", callback_data=f"fltbrkind:{branch_id}:hire")
    b.button(text="🧪 Sinovga qabul", callback_data=f"fltbrkind:{branch_id}:trial")
    b.button(text="🎓 O'rganuvchi", callback_data=f"fltbrkind:{branch_id}:learner")
    for index, option in enumerate(EDUCATION_OPTIONS):
        b.button(text=option, callback_data=f"fltbred:{branch_id}:{index}")
    b.button(text="⬅️ Filiallar", callback_data="apps:filter")
    b.adjust(1, 2, 2, 1, 2, 1)
    return b.as_markup()


def application_actions_kb(aid, favorite=False, accepted=False):
    """Ariza tugmalari. Qabul qilingan arizada 3 ta qabul tugmasi o'rniga bitta
    «🔄 Boshidan qabul qilish» chiqadi (kim qabul qilgani alohida ko'rsatiladi)."""
    b = InlineKeyboardBuilder()
    b.button(text="👁 Batafsil", callback_data=f"appview:{aid}")
    b.button(text="📅 Suhbatga chaqirish", callback_data=f"appint:{aid}")
    if accepted:
        b.button(text="🔄 Boshidan qabul qilish", callback_data=f"appagain:{aid}")
    else:
        b.button(text="✅ Ishga qabul", callback_data=f"apphire:{aid}")
        b.button(text="🧪 Sinovga qabul", callback_data=f"apptrial:{aid}")
        b.button(text="🎓 O'rganuvchi qilib qabul", callback_data=f"applearn:{aid}")
    b.button(text="💰 Oylik taklif qilish", callback_data=f"appsal:{aid}")
    b.button(text="⏳ Kutish (bazaga qo'shish)", callback_data=f"appwait:{aid}")
    b.button(text="❌ Rad etish", callback_data=f"apprej:{aid}")
    b.button(text="📝 Izoh qoldirish", callback_data=f"appcom:{aid}")
    b.button(text="💬 Nomzodga xabar", callback_data=f"appmsg:{aid}")
    fav_label = "⭐ Saralangan ✓" if favorite else "⭐ Saralashga qo'shish"
    b.button(text=fav_label, callback_data=f"appfav:{aid}")
    if accepted:
        b.adjust(1, 1, 1, 2)
    else:
        b.adjust(1, 2, 2, 2, 2, 2)
    return b.as_markup()


def application_accepted_kb(aid, pid=None, awaiting=False, with_reaccept=True):
    """Qabul qilingan ariza holati ostidagi tugmalar (bo'lmasa None)."""
    b = InlineKeyboardBuilder()
    rows = []
    if awaiting and pid:
        b.button(text="✅ Ishga keldi (HR tasdiqlaydi)", callback_data=f"probarr:ok:{pid}")
        b.button(text="❌ Kelmadi", callback_data=f"probarr:no:{pid}")
        rows.append(2)
    if with_reaccept:
        b.button(text="🔄 Boshidan qabul qilish", callback_data=f"appagain:{aid}")
        rows.append(1)
    if not rows:
        return None
    b.adjust(*rows)
    return b.as_markup()


def application_reaccept_kb(aid):
    """«🔄 Boshidan qabul qilish» — qaysi maqomda qayta qabul qilinadi."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ishga (doimiy)", callback_data=f"appagk:hire:{aid}")
    b.button(text="🧪 Sinovga", callback_data=f"appagk:trial:{aid}")
    b.button(text="🎓 O'rganuvchi", callback_data=f"appagk:learner:{aid}")
    b.button(text="❌ Bekor qilish", callback_data=f"appagno:{aid}")
    b.adjust(1, 2, 1)
    return b.as_markup()


def candidate_salary_offer_kb(aid):
    """Nomzodga: HR taklif qilgan oylikni tasdiqlash yoki boshqa summa taklif qilish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"candsal_ok:{aid}")
    b.button(text="✏️ Boshqa summa", callback_data=f"candsal_other:{aid}")
    b.adjust(2)
    return b.as_markup()


def hr_salary_offer_kb(aid):
    """HR ga: nomzod taklif qilgan boshqa summani tasdiqlash yoki qarshi taklif berish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"hrsal_ok:{aid}")
    b.button(text="✏️ Boshqa summa", callback_data=f"hrsal_other:{aid}")
    b.adjust(2)
    return b.as_markup()


# ---------------- MA'LUMOTLARNI YANGILASH (admin kampaniyasi) ----------------
def profile_update_scope_kb():
    """Kimdan ma'lumot yangilash so'ralsin: hammadan / filialdan / bitta xodimdan."""
    b = InlineKeyboardBuilder()
    b.button(text="👥 Barcha xodimlardan", callback_data="profupd_scope:all")
    b.button(text="🏢 Filial bo'yicha", callback_data="profupd_scope:branch")
    b.button(text="👤 Bitta xodimdan", callback_data="profupd_scope:one")
    b.button(text="🧑‍💼 HR xodimlaridan", callback_data="profupd_scope:hr")
    b.button(text="❌ Bekor qilish", callback_data="profupd_no")
    b.adjust(1)
    return b.as_markup()


def profile_update_branch_kb(branches, for_one=False):
    """Qaysi filial xodimlaridan yangilash so'ralsin?

    for_one=True — «👤 Bitta xodimdan» oqimida filial tanlanadi, so'ng shu
    filial xodimlaridan bittasi tanlanadi (butun filialga emas)."""
    prefix = "profupd_onebr" if for_one else "profupd_br"
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.button(text="❌ Bekor qilish", callback_data="profupd_no")
    b.adjust(1)
    return b.as_markup()


def profile_update_employee_kb(profiles):
    """Aynan qaysi xodimdan yangilash so'ralsin?"""
    b = InlineKeyboardBuilder()
    for p in profiles:
        name = p.get("full_name") or "Nomsiz"
        branch = p.get("branch_name") or "filialsiz"
        b.button(text=f"👤 {name} · {branch}", callback_data=f"profupd_emp:{p['user_id']}")
    b.button(text="❌ Bekor qilish", callback_data="profupd_no")
    b.adjust(1)
    return b.as_markup()


def profile_update_confirm_kb(scope="all", ref_id=None):
    """Adminga: tanlangan qamrovda ma'lumot yangilashni so'raymizmi?"""
    b = InlineKeyboardBuilder()
    payload = f"profupd_yes:{scope}" + (f":{ref_id}" if ref_id else "")
    b.button(text="✅ Ha", callback_data=payload)
    b.button(text="❌ Yo'q", callback_data="profupd_no")
    b.adjust(2)
    return b.as_markup()


def profile_update_start_kb():
    """Xodimga keladigan xabar ostidagi «Yangilash» tugmasi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔄 Yangilash", callback_data="profupd_start")
    b.adjust(1)
    return b.as_markup()


def draft_restart_kb(form, lang=None):
    """Saqlangan anketadan davom etilganda — «🔄 Boshidan boshlash» tugmasi."""
    b = InlineKeyboardBuilder()
    b.button(text=t("draft.restart", lang), callback_data=f"draft_restart:{form}")
    return b.as_markup()


# ---------------- HR GA MUROJAAT (xodim) ----------------
def hr_request_menu_kb():
    """Xodim «📩 HR ga murojaat» tugmasini bosganda chiqadigan yo'nalishlar."""
    b = InlineKeyboardBuilder()
    b.button(text="🕒 Ish soatini o'zgartirish", callback_data="hrreq:hours")
    b.button(text="💸 Maoshni oshirishni so'rash", callback_data="hrreq:salary")
    b.button(text="🏢 Boshqa filialga ko'chirish", callback_data="hrreq:branch")
    b.button(text="✉️ Boshqa masalada", callback_data="hrreq:other")
    b.adjust(1)
    return b.as_markup()


# ---------------- BOSHQA FILIALGA O'TISH SO'ROVI (xodim ⇄ HR) ----------------
def transfer_start_confirm_kb():
    """Xodimga: rostan ham boshqa filialga o'tish so'rovini yubormoqchimisiz?"""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha", callback_data="btr_yes")
    b.button(text="❌ Yo'q", callback_data="btr_no")
    b.adjust(2)
    return b.as_markup()


def transfer_branch_pick_kb(branches):
    """Xodimga: o'tmoqchi bo'lgan filialni tanlash (hozirgisi ro'yxatda bo'lmaydi)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"btrbr:{br['id']}")
    b.button(text="❌ Bekor qilish", callback_data="btr_no")
    b.adjust(1)
    return b.as_markup()


def transfer_final_confirm_kb():
    """Xodimga: tanlangan filialni tasdiqlash yoki qayta tanlash."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha", callback_data="btr_ok")
    b.button(text="✏️ Tahrirlash", callback_data="btr_edit")
    b.adjust(2)
    return b.as_markup()


def hr_transfer_actions_kb(rid):
    """HR ga: filial o'zgartirish so'rovini tasdiqlash / bekor qilish / xabar yozish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"hrbtr_ok:{rid}")
    b.button(text="❌ Bekor qilish", callback_data=f"hrbtr_no:{rid}")
    b.button(text="✉️ Xodimga xabar yozish", callback_data=f"hrbtr_msg:{rid}")
    b.adjust(2, 1)
    return b.as_markup()


def emp_transfer_reply_kb(rid):
    """Xodimga: HR xabariga javob yozish."""
    b = InlineKeyboardBuilder()
    b.button(text="✍️ Javob yozish", callback_data=f"btr_reply:{rid}")
    b.adjust(1)
    return b.as_markup()


def branch_transfer_requests_list_kb(requests, prefix="btrview"):
    """HR paneli: ochiq filial o'zgartirish so'rovlari ro'yxati."""
    b = InlineKeyboardBuilder()
    for r in requests:
        b.button(
            text=(f"🏢 {r.get('full_name') or '-'} · "
                  f"{r.get('from_branch_name') or '-'} → {r.get('to_branch_name') or '-'}"),
            callback_data=f"{prefix}:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


# ---------------- ISH VAQTINI O'ZGARTIRISH SO'ROVI (xodim ⇄ HR) ----------------
def work_hours_confirm_kb():
    """Xodim yozgan ish vaqtini: tasdiqlash / tahrirlash / bekor qilish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data="wh_ok")
    b.button(text="✏️ Tahrirlash", callback_data="wh_edit")
    b.button(text="❌ Bekor qilish", callback_data="wh_cancel")
    b.adjust(2, 1)
    return b.as_markup()


def hr_work_hours_actions_kb(rid):
    """HR ga: ish vaqti so'rovini tasdiqlash / rad etish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"hrwh_ok:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"hrwh_rej:{rid}")
    b.adjust(2)
    return b.as_markup()


def work_hour_requests_list_kb(requests, prefix="whview"):
    """HR paneli: ochiq ish vaqti so'rovlari ro'yxati."""
    b = InlineKeyboardBuilder()
    for r in requests:
        b.button(
            text=f"🕒 {r.get('full_name') or '-'} · {r.get('requested_hours') or '-'}",
            callback_data=f"{prefix}:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


# ---------------- MAOSH OSHIRISH SO'ROVI (xodim ⇄ HR) ----------------
def raise_confirm_change_kb():
    """Xodimga: hozirgi maoshni o'zgartirishni xohlaysizmi?"""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha", callback_data="raise_yes")
    b.button(text="❌ Yo'q", callback_data="raise_no")
    b.adjust(2)
    return b.as_markup()


def raise_amount_confirm_kb():
    """Xodim kiritgan summani: tasdiqlash / tahrirlash / bekor qilish.
    Summa FSM holatida saqlanadi (so'rov hali yaratilmagan bo'lishi mumkin)."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data="raise_amt_ok")
    b.button(text="✏️ Tahrirlash", callback_data="raise_amt_edit")
    b.button(text="❌ Bekor qilish", callback_data="raise_amt_cancel")
    b.adjust(2, 1)
    return b.as_markup()


def hr_raise_actions_kb(rid, waiting_employee=False):
    """HR ga: xodim so'rovini tasdiqlash / taklif berish / rad etish.
    waiting_employee — HR taklif bergan, xodim javobi kutilmoqda: faqat rad etish."""
    b = InlineKeyboardBuilder()
    if not waiting_employee:
        b.button(text="✅ Tasdiqlash", callback_data=f"hrraise_ok:{rid}")
        b.button(text="💬 Taklif berish", callback_data=f"hrraise_offer:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"hrraise_rej:{rid}")
    b.adjust(2, 1)
    return b.as_markup()


def hr_raise_offer_confirm_kb(rid):
    """HR taklif summasini: tasdiqlash / tahrirlash / rad etish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"hrraise_sendoffer:{rid}")
    b.button(text="✏️ Tahrirlash", callback_data=f"hrraise_editoffer:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"hrraise_rej:{rid}")
    b.adjust(2, 1)
    return b.as_markup()


def emp_raise_counter_kb(rid):
    """Xodimga: HR qarshi taklifini tasdiqlash yoki yangi summa taklif qilish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"empraise_ok:{rid}")
    b.button(text="💬 Taklif berish", callback_data=f"empraise_counter:{rid}")
    b.adjust(2)
    return b.as_markup()


def raise_requests_list_kb(requests):
    """HR paneli: ochiq maosh so'rovlari ro'yxati."""
    b = InlineKeyboardBuilder()
    for r in requests:
        b.button(
            text=f"💸 {r.get('full_name') or '-'} · {r.get('branch_name') or '-'}",
            callback_data=f"raiseview:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def hr_vacancies_kb():
    b = InlineKeyboardBuilder()
    b.button(text="➕ Vakansiya yaratish", callback_data="hrvac_new")
    b.button(text="📋 Ro'yxat / boshqarish", callback_data="hrvac_list")
    b.adjust(1)
    return b.as_markup()


def vacancy_manage_kb(vid, is_active):
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Tahrirlash", callback_data=f"vedit:{vid}")
    if is_active:
        b.button(text="❌ Yopish", callback_data=f"vclose:{vid}")
    else:
        b.button(text="♻️ Qayta ochish", callback_data=f"vopen:{vid}")
    b.button(text="🗑 O'chirish", callback_data=f"vdel:{vid}")
    b.button(text="⬅️ Orqaga", callback_data="hrvac_list")
    b.adjust(2, 1, 1)
    return b.as_markup()


def vacancy_delete_confirm_kb(vid):
    b = InlineKeyboardBuilder()
    b.button(text="🗑 Ha, o'chirilsin", callback_data=f"vdelok:{vid}")
    b.button(text="⬅️ Bekor qilish", callback_data=f"vman:{vid}")
    b.adjust(1)
    return b.as_markup()


def vacancy_edit_fields_kb(vid):
    fields = [
        ("Lavozim nomi", "title"),
        ("Ish turi", "job_type"),
        ("Smena", "shift"),
        ("Oylik", "salary"),
        ("Ish vaqti", "work_time"),
        ("Talablar", "requirements"),
        ("Mas'uliyatlar", "responsibilities"),
        ("Ish sharoiti", "conditions"),
    ]
    b = InlineKeyboardBuilder()
    for label, f in fields:
        b.button(text=f"✏️ {label}", callback_data=f"vef:{vid}:{f}")
    b.button(text="⬅️ Orqaga", callback_data=f"vman:{vid}")
    b.adjust(2)
    return b.as_markup()


def trust_ack_kb(notice_id):
    """«Ishonch xabari» ostidagi «Ko'rib chiqdim» tugmasi (qabul qiluvchi bosadi)."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ko'rib chiqdim", callback_data=f"trustack:{notice_id}")
    return b.as_markup()


def trust_ack_done_kb():
    """Tugma bosilgach ko'rsatiladigan tasdiq (qayta bosib bo'lmaydi)."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ko'rib chiqildi", callback_data="trustnoop")
    return b.as_markup()


def trust_notices_list_kb(notices):
    """Bildirishnoma statistikasi — ishonch xabarlari ro'yxati (inline)."""
    b = InlineKeyboardBuilder()
    for n in notices:
        title = (n.get("title") or "Xabar").strip()
        if len(title) > 30:
            title = title[:30] + "…"
        seen = n.get("seen_count", 0)
        total = n.get("delivered", 0)
        b.button(
            text=f"📨 {title} · {seen}/{total} ✅",
            callback_data=f"trustst:{n['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def broadcast_target_kb():
    b = InlineKeyboardBuilder()
    b.button(text="👥 Barchaga", callback_data="bc:all")
    b.button(text="👷 Barcha xodimlarga", callback_data="bc:staff")
    b.button(text="🧑‍💼 Nomzodlarga", callback_data="bc:candidate")
    b.button(text="🏢 Filial rahbarlariga", callback_data="bc:manager")
    b.button(text="🏬 Filial xodimlariga", callback_data="bc:branch")
    b.button(text="👤 Bitta xodimga", callback_data="bc:one")
    b.adjust(2, 2, 2)
    return b.as_markup()


def broadcast_branch_kb(branches, prefix="bcbr"):
    """Xabarnoma uchun filial tanlash (filialsiz varianti yo'q)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="bc:back")
    b.adjust(1)
    return b.as_markup()


def broadcast_employee_kb(profiles, branch_id):
    """Tanlangan filial xodimlari — bittasiga xabar yuborish uchun."""
    b = InlineKeyboardBuilder()
    for p in profiles:
        name = p.get("full_name") or str(p.get("tg_id"))
        pos = p.get("position") or p.get("role") or "-"
        b.button(text=f"👤 {name} · {pos}", callback_data=f"bcemp:{p['user_id']}")
    b.button(text="⬅️ Filialni qayta tanlash", callback_data="bc:one")
    b.adjust(1)
    return b.as_markup()


def search_field_kb():
    b = InlineKeyboardBuilder()
    b.button(text="👤 Ism", callback_data="srch:full_name")
    b.button(text="📞 Telefon", callback_data="srch:phone")
    b.button(text="🏢 Filial", callback_data="srch:branch")
    b.button(text="💼 Lavozim", callback_data="srch:vacancy")
    b.adjust(2, 2)
    return b.as_markup()


# Vakansiya yaratishda tayyor variantlar (qo'lda yozish ham mumkin)
VACANCY_JOB_TYPES = ["To'liq stavka", "Yarim stavka", "Smenali ish", "Amaliyot (stajirovka)"]
VACANCY_SHIFTS = ["🌞 Ertalabki smena", "🌙 Kechki smena", "🔄 Ikki smenali", "🕘 Kunduzgi (1 smena)"]
VACANCY_WORK_TIMES = ["08:00 - 17:00", "09:00 - 18:00", "08:00 - 20:00", "14:00 - 00:00"]


def vacancy_options_kb(options, row=2):
    """Vakansiya maydoni uchun tayyor variantlar (reply tugmalar)."""
    b = ReplyKeyboardBuilder()
    for o in options:
        b.button(text=o)
    b.adjust(row)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True,
                       input_field_placeholder="Tanlang yoki o'zingiz yozing")


def yes_no_active_kb():
    b = InlineKeyboardBuilder()
    b.button(text="✅ Faol", callback_data="vac_active:1")
    b.button(text="⛔ Nofaol", callback_data="vac_active:0")
    b.adjust(2)
    return b.as_markup()


def branch_pick_kb(branches, prefix="pickbr"):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.button(text="➖ Filialsiz", callback_data=f"{prefix}:0")
    b.adjust(2)
    return b.as_markup()


def vacancies_manage_list_kb(vacancies, prefix="vman"):
    b = InlineKeyboardBuilder()
    for v in vacancies:
        status = "🟢" if v.get("is_active") else "🔴"
        branch = f" · {v['branch_name']}" if v.get("branch_name") else ""
        b.button(
            text=f"{status} #{v['id']} · {v['title']}{branch}",
            callback_data=f"{prefix}:{v['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def employee_profiles_list_kb(profiles, prefix="empview", with_search=True,
                              search_cb=None):
    """Xodimlar ro'yxati. `with_search` — tepasida «🔍 Xodim qidirish» tugmasi.

    `search_cb` — qidiruv tugmasining callback'i. Berilmasa, panelga mos
    umumiy qidiruv (`empfind:<prefix>`) ishlatiladi — natija tugmalari shu
    panelning (prefix) kartochkasini ochadi."""
    b = InlineKeyboardBuilder()
    if with_search:
        b.button(
            text="🔍 Xodim qidirish (ism/username/ID)",
            callback_data=search_cb or f"empfind:{prefix}",
        )
    for p in profiles:
        role = p.get("role") or "xodim"
        branch = f" · {p['branch_name']}" if p.get("branch_name") else ""
        b.button(
            text=f"{p.get('full_name') or p.get('tg_id')} · {role}{branch}",
            callback_data=f"{prefix}:{p['user_id']}",
        )
    b.adjust(1)
    return b.as_markup()


# ---------------- XODIM QIDIRUVI ----------------
EMP_SEARCH_ROLES = [
    (ROLE_PHARMACIST, "💊 Farmatsevt"),
    (ROLE_MANAGER, "👨‍💼 Filial rahbari"),
    (ROLE_DIRECTOR, "👔 Direktor"),
    (ROLE_ACCOUNTANT, "🧮 Moliya bo'limi"),
    (ROLE_EMPLOYEE, "👷 Oddiy xodim"),
    (ROLE_HR, "🧑‍💼 HR"),
]


def employee_search_kb():
    """Xodim qidirish usullari."""
    b = InlineKeyboardBuilder()
    b.button(text="🔤 Ism / username / telefon", callback_data="empsrch:text")
    b.button(text="🏢 Filial bo'yicha", callback_data="empsrch:branch")
    b.button(text="💼 Lavozim bo'yicha", callback_data="empsrch:role")
    b.button(text="👥 Barcha xodimlar", callback_data="empsrch:all")
    b.adjust(1)
    return b.as_markup()


def employee_search_branch_kb(branches):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"empsrchb:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="empsrch")
    b.adjust(1)
    return b.as_markup()


def employee_search_role_kb():
    b = InlineKeyboardBuilder()
    for role, label in EMP_SEARCH_ROLES:
        b.button(text=label, callback_data=f"empsrchr:{role}")
    b.button(text="⬅️ Orqaga", callback_data="empsrch")
    b.adjust(1)
    return b.as_markup()


# ---------------- DIREKTOR «👥 FILIAL XODIMLARI» QIDIRUVI ----------------
def director_search_kb(show_branch=True):
    """Direktor xodimlarni qidirish usullari.
    `show_branch` — direktor bitta filialga biriktirilgan bo'lsa, filial
    tanlash ma'nosiz, shu sababli tugma ko'rsatilmaydi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔤 Ism / username / telefon", callback_data="dirsrch:text")
    if show_branch:
        b.button(text="🏢 Filial bo'yicha", callback_data="dirsrch:branch")
    b.button(text="💼 Lavozim bo'yicha", callback_data="dirsrch:role")
    b.button(text="👥 Barcha xodimlar", callback_data="dirsrch:all")
    b.adjust(1)
    return b.as_markup()


def director_search_branch_kb(branches):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"dirsrchb:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="dirsrch:home")
    b.adjust(1)
    return b.as_markup()


def director_search_role_kb():
    b = InlineKeyboardBuilder()
    for role, label in EMP_SEARCH_ROLES:
        b.button(text=label, callback_data=f"dirsrchr:{role}")
    b.button(text="⬅️ Orqaga", callback_data="dirsrch:home")
    b.adjust(1)
    return b.as_markup()


# ---------------- MOLIYA «👥 XODIMLAR» QIDIRUVI ----------------
def accountant_search_kb():
    """Moliya bo'limi xodimlarni qidirish usullari (HR/direktor kabi)."""
    b = InlineKeyboardBuilder()
    b.button(text="🔤 Ism / username / telefon", callback_data="accsrch:text")
    b.button(text="🏢 Filial bo'yicha", callback_data="accsrch:branch")
    b.button(text="💼 Lavozim bo'yicha", callback_data="accsrch:role")
    b.button(text="👥 Barcha xodimlar", callback_data="accsrch:all")
    b.adjust(1)
    return b.as_markup()


def accountant_search_branch_kb(branches):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"accsrchb:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="accsrch:home")
    b.adjust(1)
    return b.as_markup()


def accountant_search_role_kb():
    b = InlineKeyboardBuilder()
    for role, label in EMP_SEARCH_ROLES:
        b.button(text=label, callback_data=f"accsrchr:{role}")
    b.button(text="⬅️ Orqaga", callback_data="accsrch:home")
    b.adjust(1)
    return b.as_markup()


def manager_requests_list_kb(requests, prefix="mrview"):
    b = InlineKeyboardBuilder()
    for r in requests:
        kind = "Xodim" if r.get("kind") == "vacancy" else "Texnik"
        title = r.get("title") or "So'rov"
        b.button(
            text=f"#{r['id']} · {kind} · {title} · {request_status_label(r.get('status'))}",
            callback_data=f"{prefix}:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def fines_list_kb(fines, prefix="fineview"):
    b = InlineKeyboardBuilder()
    for fine in fines:
        if fine.get("cancelled") or fine.get("status") == "cancelled":
            mark = "🚫 "
        elif fine.get("status") == "executed":
            mark = "✅ "
        else:
            mark = "⏳ "
        b.button(
            text=f"{mark}#{fine['id']} · {fine['amount']} · {fine.get('created_at') or ''}",
            callback_data=f"{prefix}:{fine['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def uniform_employee_kb(user_id, current_status=None):
    b = InlineKeyboardBuilder()
    if current_status != "yes":
        b.button(text="✅ Forma bor", callback_data=f"ufset:{user_id}:yes")
    if current_status != "no":
        b.button(text="❌ Forma yo'q", callback_data=f"ufset:{user_id}:no")
    b.adjust(2)
    return b.as_markup()


def pharmacist_manage_kb(user_id, uniform_status=None):
    b = InlineKeyboardBuilder()
    b.button(text="💰 Oylik belgilash", callback_data=f"phsal:{user_id}")
    b.button(text="💸 Jarima yozish", callback_data=f"phfine:{user_id}")
    b.button(text="📋 Jarimalar", callback_data=f"phfines:{user_id}")
    if uniform_status != "yes":
        b.button(text="👕 Forma berildi", callback_data=f"ufset:{user_id}:yes")
    else:
        b.button(text="👕 Forma yo'q deb belgilash", callback_data=f"ufset:{user_id}:no")
    b.adjust(1, 2, 1)
    return b.as_markup()


def staff_fire_kb(user_id, with_fine=False):
    """Xodim profili tagida «Hujjatlar» va «Ishdan bo'shatish» tugmalari (rahbar/direktor).

    with_fine=True — filial rahbari uchun «💸 Jarima qo'llash» ham chiqadi."""
    b = InlineKeyboardBuilder()
    b.button(text="🪪 Hujjatlar (ID/diplom)", callback_data=f"empdocs:{user_id}")
    if with_fine:
        b.button(text="💸 Jarima qo'llash", callback_data=f"mgrfine:{user_id}")
    b.button(text="🚫 Ishdan bo'shatish", callback_data=f"fire:{user_id}")
    b.adjust(1)
    return b.as_markup()


def termination_actions_kb(rid):
    """HR uchun: ishdan bo'shatish so'rovini tasdiqlash / rad etish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"tacc:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"trej:{rid}")
    b.adjust(2)
    return b.as_markup()


# ---- HR tashabbusli ishdan bo'shatish (filial -> xodim -> tasdiq) ----
def hr_fire_mode_kb():
    """«Ishdan bo'shatish» — bitta xodim yoki butun filial?"""
    b = InlineKeyboardBuilder()
    b.button(text="👤 Bitta xodim", callback_data="hrfmode:one")
    b.button(text="👥 Butun filial (hammasi)", callback_data="hrfmode:all")
    b.adjust(1)
    return b.as_markup()


def hr_fire_branch_kb(branches, mode="one"):
    """HR «Ishdan bo'shatish» — filiallar ro'yxati.

    mode='one'  → filialni ochib bitta xodim tanlanadi (hrfbr).
    mode='all'  → butun filial birdan bo'shatiladi (hrfallbr)."""
    prefix = "hrfallbr" if mode == "all" else "hrfbr"
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.adjust(2)
    return b.as_markup()


def hr_fire_all_confirm_kb(branch_id):
    """Butun filialni ishdan bo'shatish — qo'shimcha tasdiq."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, BUTUN filialni bo'shatish",
             callback_data=f"hrfallyes:{branch_id}")
    b.button(text="❌ Yo'q, bekor qilish", callback_data="hrfallno")
    b.adjust(1)
    return b.as_markup()


def hr_fire_employees_kb(profiles):
    """Tanlangan filial xodimlari — bittasini bosib ishdan bo'shatish."""
    b = InlineKeyboardBuilder()
    for p in profiles:
        role = p.get("role") or "xodim"
        b.button(
            text=f"👤 {p.get('full_name') or p.get('tg_id')} · {role}",
            callback_data=f"hrfemp:{p['user_id']}",
        )
    b.adjust(1)
    return b.as_markup()


def hr_fire_start_kb(user_id):
    """Xodim profili tagida «Ishdan bo'shatish» tugmasi (HR)."""
    b = InlineKeyboardBuilder()
    b.button(text="🚫 Ishdan bo'shatish", callback_data=f"hrfask:{user_id}")
    b.adjust(1)
    return b.as_markup()


def hr_fire_confirm_kb(user_id):
    """«Ishdan bo'shatmoqchimisiz?» — tasdiqlash / rad etish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, ishdan bo'shatish", callback_data=f"hrfyes:{user_id}")
    b.button(text="❌ Yo'q, bekor qilish", callback_data=f"hrfno:{user_id}")
    b.adjust(1)
    return b.as_markup()


# ---------------- ISHDAN BO'SHAGANLAR (arxiv + ishga qayta olish) ----------------
def dismissed_root_kb():
    """Ishdan bo'shaganlar bosh menyusi — qidiruv turi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔍 Ism bo'yicha qidirish", callback_data="dis:search")
    b.button(text="🏢 Filial bo'yicha", callback_data="dis:branches")
    b.button(text="🗂 Barchasi", callback_data="dis:all")
    b.adjust(1)
    return b.as_markup()


def dismissed_branches_kb(branches):
    """Bo'shatilganlar bor filiallar ro'yxati."""
    b = InlineKeyboardBuilder()
    for br in branches:
        name = br.get("branch_name") or "—"
        b.button(
            text=f"🏢 {name} · {br.get('cnt', 0)} ta",
            callback_data=f"dis:br:{br.get('branch_id') or 0}",
        )
    b.button(text="⬅️ Orqaga", callback_data="dis:root")
    b.adjust(1)
    return b.as_markup()


def dismissed_list_kb(rows, back_cb="dis:root"):
    """Bo'shatilgan xodimlar ro'yxati — har biri kartochkaga o'tadi."""
    b = InlineKeyboardBuilder()
    for r in rows:
        name = r.get("full_name") or "Xodim"
        br = r.get("branch_name") or "—"
        b.button(text=f"👤 {name} · 🏢 {br}", callback_data=f"dis:view:{r['id']}")
    b.button(text="⬅️ Orqaga", callback_data=back_cb)
    b.adjust(1)
    return b.as_markup()


def dismissed_view_kb(did):
    """Bo'shatilgan xodim kartochkasi tagida «Ishga qayta olish»."""
    b = InlineKeyboardBuilder()
    b.button(text="♻️ Ishga qayta olish", callback_data=f"dis:rehire:{did}")
    b.adjust(1)
    return b.as_markup()


def dismissed_rehire_branch_kb(did, branches, prev_branch_id=None):
    """Ishga qayta olishda yangi filialni tanlash (oldingisi ✅ bilan)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        mark = "✅ " if prev_branch_id and br["id"] == prev_branch_id else ""
        b.button(text=f"{mark}🏢 {br['name']}", callback_data=f"dis:rb:{did}:{br['id']}")
    b.button(text="❌ Bekor qilish", callback_data=f"dis:view:{did}")
    b.adjust(1)
    return b.as_markup()


def manager_request_actions_kb(request_id, kind):
    b = InlineKeyboardBuilder()
    if kind == "vacancy":
        b.button(text="✅ Vakansiya ochish", callback_data=f"mracc:{request_id}")
    elif kind == "technical":
        b.button(text="✅ Tasdiqlab texnik xodimga yuborish",
                 callback_data=f"mracc:{request_id}")
    else:
        b.button(text="✅ Qabul qilindi", callback_data=f"mracc:{request_id}")
    b.button(text="❌ Yopish", callback_data=f"mrclose:{request_id}")
    b.adjust(1)
    return b.as_markup()


# ---------------- TEXNIK XODIM (topshiriqlar) ----------------
TECH_MENU_NEW = "🆕 Yangi topshiriqlar"
TECH_MENU_ACTIVE = "🔧 Jarayondagi ishlar"
TECH_MENU_DONE = "✅ Bajarilgan ishlar"

# Rahbar texnik nosozlik uchun muddat kiritadi — tez tanlov + qo'lda yozish
TECH_DEADLINE_TODAY = "⏱ Bugun"
TECH_DEADLINE_TOMORROW = "📅 Ertaga"
TECH_DEADLINE_2 = "🗓 2 kun ichida"
TECH_DEADLINE_3 = "🗓 3 kun ichida"
TECH_DEADLINE_WEEK = "🗓 1 hafta ichida"


def tech_menu():
    b = ReplyKeyboardBuilder()
    b.button(text=TECH_MENU_NEW)
    b.button(text=TECH_MENU_ACTIVE)
    b.button(text=TECH_MENU_DONE)
    b.button(text="🏠 Asosiy menyu")
    b.adjust(1, 2, 1)
    return b.as_markup(resize_keyboard=True)


def tech_deadline_kb():
    return _choices(
        [TECH_DEADLINE_TODAY, TECH_DEADLINE_TOMORROW, TECH_DEADLINE_2,
         TECH_DEADLINE_3, TECH_DEADLINE_WEEK],
        row=2,
    )


# ---- Texnik nosozlik: muammo turi (kategoriya) va shoshilinchlik ----
def tech_category_kb():
    """Rahbar muammo turini tanlaydi (reply klaviatura)."""
    return _choices(TECH_CATEGORIES, row=2)


TECH_PRIO_URGENT = "🚨 Shoshilinch"
TECH_PRIO_NORMAL = "🔹 Oddiy"


def tech_priority_kb():
    return _choices([TECH_PRIO_URGENT, TECH_PRIO_NORMAL], row=2)


# ---- Texnik ishni yakunlash: natija rasmi + xarajat (ixtiyoriy) ----
def tech_done_skip_photo_kb(task_id):
    b = InlineKeyboardBuilder()
    b.button(text="⏭ Rasmsiz davom etish", callback_data=f"ttdnp:{task_id}")
    return b.as_markup()


def tech_done_skip_cost_kb(task_id):
    b = InlineKeyboardBuilder()
    b.button(text="⏭ Xarajatsiz yakunlash", callback_data=f"ttdnc:{task_id}")
    return b.as_markup()


def tech_task_actions_kb(task_id, status):
    """Texnik xodim topshiriq tagidagi tugmalar — holatga qarab progressiv."""
    b = InlineKeyboardBuilder()
    if status == "assigned":
        # Hali egasiz — qabul qilish / men bandman / e'tiborsiz qoldirish
        # («men bandman» va «e'tiborsiz» — faqat shu xodimdan olib tashlaydi,
        #  umumiy topshiriq bekor bo'lmaydi).
        b.button(text="✅ Qabul qilish", callback_data=f"ttaccept:{task_id}")
        b.button(text="🙅 Men bandman", callback_data=f"ttbusy:{task_id}")
        b.button(text="🙈 E'tiborsiz qoldirish", callback_data=f"ttignore:{task_id}")
    elif status in ("accepted", "tomorrow"):
        b.button(text="▶️ Ishni boshladim", callback_data=f"ttstart:{task_id}")
        b.button(text="🔁 Boshqaga o'tkazish", callback_data=f"ttxfer:{task_id}")
        b.button(text="💬 Javob berish", callback_data=f"ttreply:{task_id}")
        b.button(text="🚫 Bekor qilish", callback_data=f"ttcancel:{task_id}")
    elif status == "in_progress":
        b.button(text="✅ Tugatdim", callback_data=f"ttdone:{task_id}")
        b.button(text="🔁 Boshqaga o'tkazish", callback_data=f"ttxfer:{task_id}")
        b.button(text="💬 Javob berish", callback_data=f"ttreply:{task_id}")
        b.button(text="🚫 Bekor qilish", callback_data=f"ttcancel:{task_id}")
    elif status in ("done", "rated"):
        b.button(text="💬 Javob berish", callback_data=f"ttreply:{task_id}")
    b.adjust(1)
    return b.as_markup()


def tech_transfer_list_kb(task_id, techs):
    """Ishni o'tkazish uchun boshqa texnik xodimlar ro'yxati (ism-familiya bilan)."""
    b = InlineKeyboardBuilder()
    for u in techs:
        name = u.get("full_name") or f"ID {u.get('id')}"
        b.button(text=f"👷 {name}", callback_data=f"ttxferto:{task_id}:{u['id']}")
    b.button(text="⬅️ Bekor qilish", callback_data=f"ttxfercancel:{task_id}")
    b.adjust(1)
    return b.as_markup()


def tech_transfer_confirm_kb(task_id):
    """Qabul qiluvchi texnik: ishni o'tkazishni tasdiqlash / rad etish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlayman", callback_data=f"ttxferok:{task_id}")
    b.button(text="❌ Rad etaman", callback_data=f"ttxferno:{task_id}")
    b.adjust(2)
    return b.as_markup()


def tech_rating_kb(task_id):
    """Filial rahbari texnik xodim ishini 1..5 yulduz bilan baholaydi."""
    b = InlineKeyboardBuilder()
    for n in range(1, 6):
        b.button(text="⭐" * n, callback_data=f"ttrate:{task_id}:{n}")
    b.adjust(1)
    return b.as_markup()


def tech_review_skip_kb(task_id):
    """Baho qo'yilgach — qo'shimcha otziv yozish yoki o'tkazib yuborish."""
    b = InlineKeyboardBuilder()
    b.button(text="⏭ Otzivsiz yakunlash", callback_data=f"ttrevskip:{task_id}")
    return b.as_markup()


def tech_tasks_list_kb(tasks, prefix="ttview", for_tech=False):
    b = InlineKeyboardBuilder()
    marks = {
        "assigned": "🆕", "accepted": "🤝", "tomorrow": "🕗", "in_progress": "🔧",
        "done": "✅", "rated": "⭐", "cancelled": "🚫", "closed": "🔒",
        "pending_hr": "⏳",
    }
    for tk in tasks:
        status = tk.get("status")
        # Texnik xodimga baholangan ish ham oddiy «✅» — yulduz bilan ajralib turmasin
        if for_tech and status == "rated":
            status = "done"
        mark = marks.get(status, "•")
        title = (tk.get("title") or tk.get("details") or "Topshiriq")[:28]
        b.button(
            text=f"{mark} #{tk['id']} · {tk.get('branch_name') or '-'} · {title}",
            callback_data=f"{prefix}:{tk['id']}",
        )
    b.adjust(1)
    return b.as_markup()


# ---------------- HR / DIREKTOR «🔧 Texnik ishlar» paneli ----------------
def tech_admin_menu_kb(counts):
    """HR/Direktor uchun texnik ishlar bo'yicha 4 xil holat (raqamlar bilan)."""
    b = InlineKeyboardBuilder()
    b.button(text=f"🆕 Yangi ({counts.get('new', 0)})", callback_data="techadm:new")
    b.button(text=f"🔧 Bajarilmoqda ({counts.get('active', 0)})",
             callback_data="techadm:active")
    b.button(text=f"✅ Tugatilgan ({counts.get('done', 0)})",
             callback_data="techadm:done")
    b.button(text=f"🚫 Bekor qilingan ({counts.get('cancelled', 0)})",
             callback_data="techadm:cancelled")
    b.button(text="📊 Statistika", callback_data="techstats:open")
    b.button(text="🔁 Rejali ishlar", callback_data="techrecur:open")
    b.adjust(1)
    return b.as_markup()


# ---- Texnik ishlar statistikasi (HR/Direktor) ----
def tech_stats_menu_kb():
    b = InlineKeyboardBuilder()
    b.button(text="📊 Shu oy", callback_data="techstats:month")
    b.button(text="📈 Umumiy (hammasi)", callback_data="techstats:all")
    b.button(text="📥 Excel (shu oy)", callback_data="techstats:xlsx")
    b.adjust(2, 1)
    return b.as_markup()


# ---- Rejali (takrorlanuvchi) texnik xizmat ----
def tech_recurring_menu_kb(items):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Yangi rejali ish", callback_data="techrecur:add")
    for r in items:
        st = "🟢" if r.get("active") else "⚪️"
        name = r.get("title") or r.get("category") or "Rejali ish"
        b.button(text=f"{st} #{r['id']} · {name}",
                 callback_data=f"techrecur:view:{r['id']}")
    b.adjust(1)
    return b.as_markup()


def tech_recurring_item_kb(rec):
    b = InlineKeyboardBuilder()
    if rec.get("active"):
        b.button(text="⏸ To'xtatish", callback_data=f"techrecur:toggle:{rec['id']}")
    else:
        b.button(text="▶️ Faollashtirish",
                 callback_data=f"techrecur:toggle:{rec['id']}")
    b.button(text="🗑 O'chirish", callback_data=f"techrecur:del:{rec['id']}")
    b.button(text="⬅️ Orqaga", callback_data="techrecur:open")
    b.adjust(1)
    return b.as_markup()


def tech_recur_branch_kb(branches):
    b = InlineKeyboardBuilder()
    b.button(text="🏢 Barcha filiallar", callback_data="trecbr:all")
    for br in branches:
        b.button(text=br["name"], callback_data=f"trecbr:{br['id']}")
    b.button(text="⬅️ Bekor qilish", callback_data="techrecur:open")
    b.adjust(1)
    return b.as_markup()


def tech_recur_category_kb():
    b = InlineKeyboardBuilder()
    for i, c in enumerate(TECH_CATEGORIES):
        b.button(text=c, callback_data=f"treccat:{i}")
    b.adjust(2)
    return b.as_markup()


def tech_recur_period_kb():
    b = InlineKeyboardBuilder()
    for i, (label, _days) in enumerate(TECH_RECUR_PERIODS):
        b.button(text=f"🔁 {label}", callback_data=f"trecper:{i}")
    b.adjust(2)
    return b.as_markup()


# ---- Filial rahbari vakansiya (xodim kerak) so'rovi ----
MGR_SHIFT_MORNING = "☀️ Ertalabki smena (08:00 - 17:00)"
MGR_SHIFT_EVENING = "🌙 Kechki smena (14:00 - 00:00)"
MGR_VAC_SKIP = "⏭️ O'tkazib yuborish"


def manager_vacancy_position_kb(positions=None):
    b = ReplyKeyboardBuilder()
    for label, _role, _pos in staff_role_options(positions):
        b.button(text=label)
    b.button(text=CANCEL_BTN)
    b.adjust(2)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def manager_vacancy_shift_kb():
    return _choices([MGR_SHIFT_MORNING, MGR_SHIFT_EVENING], row=1)


# Vakansiyaga qanday xodim kerak: erkak / ayol / ikkalasi ham
MGR_GENDER_MALE = "👨 Erkak"
MGR_GENDER_FEMALE = "👩 Ayol"
MGR_GENDER_ANY = "👥 Ikkalasi ham"

MGR_GENDER_VALUES = {
    MGR_GENDER_MALE: "male",
    MGR_GENDER_FEMALE: "female",
    MGR_GENDER_ANY: "any",
}


def manager_vacancy_gender_kb():
    return _choices(
        [MGR_GENDER_MALE, MGR_GENDER_FEMALE, MGR_GENDER_ANY], row=2
    )


def manager_vacancy_skip_kb():
    b = ReplyKeyboardBuilder()
    b.button(text=MGR_VAC_SKIP)
    b.button(text=CANCEL_BTN)
    b.adjust(1)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def manager_vacancy_confirm_kb():
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlab HR ga yuborish", callback_data="mgrvac_confirm")
    b.button(text="❌ Bekor qilish", callback_data="mgrvac_cancel")
    b.adjust(1)
    return b.as_markup()


def manager_my_vacancies_kb(vacancies, prefix="mymgrvac"):
    b = InlineKeyboardBuilder()
    for v in vacancies:
        if v.get("filled"):
            mark = "✅ to'ldi"
        elif v.get("is_active"):
            mark = "🟢 faol"
        else:
            mark = "🔴 yopiq"
        b.button(
            text=f"{mark} · {v.get('title') or '-'} ({v.get('staff_count') or '-'})",
            callback_data=f"{prefix}:{v['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def manager_vacancy_finish_kb(vid):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Yakunlash (hodimlar soni to'ldi)", callback_data=f"mgrvacfin:{vid}")
    b.adjust(1)
    return b.as_markup()


def manager_menu():
    b = ReplyKeyboardBuilder()
    b.button(text="➕ Xodim kerak")
    b.button(text="📢 Mening vakansiyalarim")
    b.button(text="🔧 Texnik nosozlik")
    b.button(text="👥 Filial xodimlari")
    b.button(text="📊 Filial statistikasi")
    b.button(text="👕 Formasi yo'q xodimlar")
    b.button(text="📋 Filial arizalari")
    b.button(text="🛌 Dam olish so'rovlari")
    b.button(text="📋 Mening so'rovlarim")
    b.button(text="💬 HR ga xabar")
    b.button(text=MANAGER_FINE_BTN)
    b.button(text=FINES_STATUS_BTN)
    if MINIAPP_URL:
        b.button(text=MINIAPP_BTN)
    b.button(text="🏠 Asosiy menyu")
    b.adjust(2, 2, 2, 2, 2, 2, 1, 1)
    return b.as_markup(resize_keyboard=True)


def pharmacist_menu():
    b = ReplyKeyboardBuilder()
    b.button(text="📊 Mening profilim")
    b.button(text="💸 Jarimalarim")
    b.button(text="🏠 Asosiy menyu")
    b.adjust(1)
    return b.as_markup(resize_keyboard=True)


def director_menu():
    b = ReplyKeyboardBuilder()
    b.button(text="📊 Direktor statistikasi")
    b.button(text="👥 Xodimlar statistikasi")
    b.button(text="🎓 Diplom statistikasi")
    b.button(text="👥 Filial xodimlari")
    b.button(text="🏢 Filiallar kesimi")
    b.button(text="📥 Arizalar kesimi")
    b.button(text="🏆 Filiallar reytingi")
    b.button(text="📈 Taqqoslash")
    b.button(text="🔧 Texnik ishlar")
    b.button(text="💸 Jarima qo'llash")
    b.button(text=FINES_STATUS_BTN)
    b.button(text=DIRECTOR_REPORTS_BTN)
    b.button(text="👑 Admin panel")
    b.button(text="🏠 Asosiy menyu")
    b.adjust(2, 2, 2, 2, 2, 2, 1, 1)
    return b.as_markup(resize_keyboard=True)


# Direktor «💸 Jarima qo'llash» — bo'lim/yo'nalish tugmalari.
# (label, kalit) — kalit queries.FINE_TARGET_FILTERS bilan mos.
DIRECTOR_FINE_TARGETS = [
    ("💊 Farmatsevtlar", "pharmacist"),
    ("🧑‍💼 HR bo'limi", "hr"),
    ("👨‍💼 Filial rahbarlari", "manager"),
    ("🧮 Moliya bo'limi", "accountant"),
    ("🖥 IT bo'limi", "it"),
    ("🔧 Texnik xodimlar", "tech"),
    ("📦 Ombor", "ombor"),
    ("🚚 Логистика", "logistika"),
]
DIRECTOR_FINE_LABELS = {key: label for label, key in DIRECTOR_FINE_TARGETS}


def director_fine_target_kb():
    """Direktor kimni jarima qiladi — bo'lim/yo'nalishni tanlaydi."""
    b = InlineKeyboardBuilder()
    for label, key in DIRECTOR_FINE_TARGETS:
        b.button(text=label, callback_data=f"dfine:cat:{key}")
    b.adjust(1)
    return b.as_markup()


def director_fine_branches_kb(branches, category):
    """Tanlangan jarima yo'nalishida xodimi bor filiallar."""
    b = InlineKeyboardBuilder()
    for branch in branches:
        branch_id = branch.get("id")
        callback_id = branch_id if branch_id is not None else 0
        name = branch.get("name") or "Filialsiz"
        count = branch.get("staff_count") or 0
        b.button(
            text=f"🏢 {name} · {count} ta",
            callback_data=f"dfine:br:{category}:{callback_id}",
        )
    b.button(text="⬅️ Bo'limlar", callback_data="dfine:back")
    b.adjust(1)
    return b.as_markup()


def director_fine_people_kb(people, category):
    """Tanlangan bo'lim xodimlari — har biri yonida jarima tugmasi."""
    b = InlineKeyboardBuilder()
    for p in people:
        name = p.get("full_name") or "Xodim"
        branch = p.get("branch_name")
        pos = p.get("position")
        extra = f" · 🏢 {branch}" if branch else (f" · {pos}" if pos else "")
        b.button(
            text=f"👤 {name}{extra}",
            callback_data=f"dfine:pick:{p['user_id']}",
        )
    b.button(text="⬅️ Filiallar", callback_data=f"dfine:branches:{category}")
    b.adjust(1)
    return b.as_markup()


def director_application_status_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🆕 Yangi", callback_data="dirapps:new")
    b.button(text="📅 Suhbat", callback_data="dirapps:interview")
    b.button(text="✅ Qabul", callback_data="dirapps:accepted")
    b.button(text="❌ Rad", callback_data="dirapps:rejected")
    b.button(text="📋 Barchasi", callback_data="dirapps:all")
    b.adjust(2, 2, 1)
    return b.as_markup()


# ---------------- ADMIN PANEL ----------------
def admin_menu():
    b = ReplyKeyboardBuilder()
    b.button(text="📊 Statistika")
    b.button(text="🏢 Filiallar")
    b.button(text="📢 Kanallar")
    b.button(text="👥 Adminlar")
    b.button(text="🧑‍💼 HR xodimlari")
    b.button(text="🎭 Rollar")
    b.button(text="👤 Foydalanuvchilar")
    b.button(text="💼 Vakansiyalar (Admin)")
    b.button(text="🏷 Lavozimlar")
    b.button(text="📢 Xabarnoma")
    b.button(text="📤 Eksport")
    b.button(text="⚙️ Sozlamalar")
    b.button(text="💵 Avans sozlamalari")
    b.button(text="🧾 Audit log")
    b.button(text=PROFILE_UPDATE_BTN)
    b.button(text=EMP_MANAGE_BTN)
    b.button(text="🔀 Filial almashtirish")
    b.button(text="🚫 Ishdan bo'shatish")
    b.button(text="♻️ Dublikatlar")
    b.button(text=FORMCFG_BTN)
    b.button(text="🏠 Asosiy menyu")
    b.adjust(2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1)
    return b.as_markup(resize_keyboard=True)


def admin_duplicates_kb(groups):
    """Dublikat guruhlari ro'yxati — har biri uchun bitta tugma (vakil user_id bilan)."""
    b = InlineKeyboardBuilder()
    for name_key, rows in groups.items():
        if not rows:
            continue
        rep = rows[0]
        name = rep.get("full_name") or name_key or "—"
        b.button(text=f"👤 {name} ({len(rows)} ta)", callback_data=f"dupgrp:{rep['user_id']}")
    b.adjust(1)
    return b.as_markup()


def admin_dup_group_kb(rows):
    """Bitta dublikat guruhidagi har bir yozuv uchun «🗑 O'chirish» tugmasi."""
    b = InlineKeyboardBuilder()
    for r in rows:
        name = r.get("full_name") or str(r.get("tg_id"))
        br = r.get("branch_name") or "—"
        b.button(
            text=f"🗑 O'chirish: {name} · {br} · ID{r['user_id']}",
            callback_data=f"dupdel:{r['user_id']}",
        )
    b.button(text="⬅️ Orqaga", callback_data="dupback")
    b.adjust(1)
    return b.as_markup()


def admin_dup_confirm_kb(uid):
    b = InlineKeyboardBuilder()
    b.button(text="🗑 Ha, shu yozuvni o'chirish", callback_data=f"dupdelok:{uid}")
    b.button(text="❌ Bekor qilish", callback_data="dupback")
    b.adjust(1)
    return b.as_markup()


def export_kb(scope="admin"):
    b = InlineKeyboardBuilder()
    b.button(text="📄 Arizalar (Excel)", callback_data="exp:apps")
    if scope == "admin":
        b.button(text="👥 Foydalanuvchilar (Excel)", callback_data="exp:users")
    b.button(text="📊 Umumiy hisobot (Excel)", callback_data="exp:report")
    b.adjust(1)
    return b.as_markup()


def users_list_kb(users, prefix="usrview"):
    b = InlineKeyboardBuilder()
    for u in users:
        mark = "🚫 " if u.get("blocked") else ""
        name = u.get("full_name") or u.get("username") or u.get("tg_id")
        b.button(text=f"{mark}{name} · {u.get('role') or '-'}", callback_data=f"{prefix}:{u['tg_id']}")
    b.adjust(1)
    return b.as_markup()


def user_manage_kb(tg_id, blocked=False):
    b = InlineKeyboardBuilder()
    if blocked:
        b.button(text="✅ Blokdan chiqarish", callback_data=f"usrunblock:{tg_id}")
    else:
        b.button(text="🚫 Bloklash", callback_data=f"usrblock:{tg_id}")
    b.button(text="🎭 Rol berish", callback_data=f"usrrole:{tg_id}")
    b.adjust(1)
    return b.as_markup()


def admin_settings_kb(require_sub=True, secret_channel=None, match_threshold=60,
                      vacancy_channel=None, candidate_channel=None,
                      interview_channel=None, tech_channel=None):
    b = InlineKeyboardBuilder()
    if require_sub:
        b.button(text="📢 Majburiy obuna: 🟢 YOQILGAN", callback_data="setsub:off")
    else:
        b.button(text="📢 Majburiy obuna: 🔴 O'CHIQ", callback_data="setsub:on")
    b.button(text="✍️ Xush kelibsiz matnini o'zgartirish", callback_data="setwelcome")
    b.button(text="♻️ Xush kelibsiz matnini tiklash", callback_data="setwelcome_reset")
    if secret_channel:
        b.button(text="🔒 Maxfiy kanal: 🟢 ULANGAN (o'zgartirish)", callback_data="setsecret")
        b.button(text="🗑 Maxfiy kanalni uzish", callback_data="setsecret_clear")
    else:
        b.button(text="🔒 Maxfiy kanal: 🔴 ULANMAGAN (ulash)", callback_data="setsecret")
    if vacancy_channel:
        b.button(text="📣 Vakansiya kanali: 🟢 ULANGAN (o'zgartirish)", callback_data="setvac")
        b.button(text="🗑 Vakansiya kanalini uzish", callback_data="setvac_clear")
    else:
        b.button(text="📣 Vakansiya kanali: 🔴 ULANMAGAN (ulash)", callback_data="setvac")
    if candidate_channel:
        b.button(text="📇 Nomzodlar kanali: 🟢 ULANGAN (o'zgartirish)", callback_data="setcand")
        b.button(text="🗑 Nomzodlar kanalini uzish", callback_data="setcand_clear")
    else:
        b.button(text="📇 Nomzodlar kanali: 🔴 ULANMAGAN (ulash)", callback_data="setcand")
    if interview_channel:
        b.button(text="🗣 Suhbat kanali: 🟢 ULANGAN (o'zgartirish)", callback_data="setint")
        b.button(text="🗑 Suhbat kanalini uzish", callback_data="setint_clear")
    else:
        b.button(text="🗣 Suhbat kanali: 🔴 ULANMAGAN (ulash)", callback_data="setint")
    if tech_channel:
        b.button(text="🔧 Texnik ishlar kanali: 🟢 ULANGAN (o'zgartirish)",
                 callback_data="settech")
        b.button(text="🗑 Texnik ishlar kanalini uzish", callback_data="settech_clear")
    else:
        b.button(text="🔧 Texnik ishlar kanali: 🔴 ULANMAGAN (ulash)",
                 callback_data="settech")
    b.button(text=f"🎯 Moslik chegarasi: {match_threshold}%", callback_data="setmatch")
    b.button(text="🧮 Moliya oylik hisoboti sanasi", callback_data="setfinrep")
    b.adjust(1)
    return b.as_markup()


def interviews_list_kb(interviews, prefix="intview"):
    b = InlineKeyboardBuilder()
    att_marks = {"came": "✅", "absent": "❌"}
    conf_marks = {"pending": "🟡", "confirmed": "☑️", "reschedule": "🔄"}
    for i in interviews:
        # Kelish belgilangan bo'lsa uni, aks holda nomzod javobini ko'rsatamiz
        mark = att_marks.get(i.get("attendance")) or conf_marks.get(i.get("status"), "📅")
        when = f"{i.get('date') or '-'} {i.get('time') or ''}".strip()
        b.button(
            text=f"{mark} {i.get('full_name') or '-'} · {when}",
            callback_data=f"{prefix}:{i['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def interview_attendance_kb(iid, aid, attendance=None):
    """Suhbat kartochkasi ostidagi tugmalar.

    Kelish belgilanmagan bo'lsa: «✅ Keldi» / «❌ Kelmadi».
    «Keldi» belgilangach — keyingi bosqich: «✅ Ishga qabul» / «❌ Rad etish»."""
    b = InlineKeyboardBuilder()
    if attendance == "came":
        b.button(text="✅ Keldi ✓", callback_data=f"intcame:{iid}")
        b.button(text="↩️ Kelmadi deb o'zgartirish", callback_data=f"intabsent:{iid}")
        b.button(text="✅ Ishga qabul", callback_data=f"apphire:{aid}")
        b.button(text="🧪 Sinovga qabul", callback_data=f"apptrial:{aid}")
        b.button(text="❌ Rad etish", callback_data=f"apprej:{aid}")
        b.button(text="👁 Batafsil ariza", callback_data=f"appview:{aid}")
        b.adjust(2, 2, 1, 1)
    elif attendance == "absent":
        b.button(text="❌ Kelmadi ✓", callback_data=f"intabsent:{iid}")
        b.button(text="↩️ Keldi deb o'zgartirish", callback_data=f"intcame:{iid}")
        b.button(text="👁 Batafsil ariza", callback_data=f"appview:{aid}")
        b.adjust(2, 1)
    else:
        b.button(text="✅ Keldi", callback_data=f"intcame:{iid}")
        b.button(text="❌ Kelmadi", callback_data=f"intabsent:{iid}")
        b.button(text="👁 Batafsil ariza", callback_data=f"appview:{aid}")
        b.adjust(2, 1)
    return b.as_markup()


def director_app_actions_kb(aid):
    b = InlineKeyboardBuilder()
    b.button(text="💬 Izoh qoldirish", callback_data=f"dircom:{aid}")
    b.adjust(1)
    return b.as_markup()


def channels_manage_kb(channels):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Kanal qo'shish", callback_data="ch_add")
    for ch in channels:
        status = "🟢" if ch["active"] else "🔴"
        b.button(
            text=f"{status} {ch['title'] or ch['chat_id']} | almashtirish",
            callback_data=f"ch_tog:{ch['id']}",
        )
        b.button(text="🗑", callback_data=f"ch_del:{ch['id']}")
    b.adjust(1)
    return b.as_markup()


def branches_root_kb():
    """Admin «🏢 Filiallar» — ikki yo'nalish: tahrirlash / xodimlar kesimi."""
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Filial tahrirlash", callback_data="brroot:edit")
    b.button(text="👥 Filial xodimlari bo'yicha ko'rish", callback_data="brroot:staff")
    b.adjust(1)
    return b.as_markup()


# ================= XODIM MA'LUMOTLARINI O'ZGARTIRISH (admin/HR) =================
# Oqim: qidiruv usuli -> filial/ism -> xodim -> profil -> rol/filial/maqom o'zgartirish
def emp_manage_entry_kb():
    """«🛠 Ma'lumotlarni o'zgartirish» — qidiruv usuli."""
    b = InlineKeyboardBuilder()
    b.button(text="🏢 Filial bo'yicha (bitta xodim)", callback_data="emm:branch")
    b.button(text="🔤 Ism / username / telefon", callback_data="emm:text")
    b.button(text="⚠️ Filialsiz xodimlar", callback_data="emm:nobranch")
    b.button(text="👥 Butun filial — maqom belgilash", callback_data="emm:allstatus")
    b.adjust(1)
    return b.as_markup()


def emp_manage_allstatus_branch_kb(branches):
    """Butun filialga maqom belgilash — avval filial tanlanadi."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"emmallst:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="emm:home")
    b.adjust(1)
    return b.as_markup()


def emp_manage_allstatus_kb(bid):
    """Butun filialga qo'yiladigan maqomni tanlash."""
    b = InlineKeyboardBuilder()
    b.button(text="🟢 Doimiy xodim", callback_data=f"emmallsts:{bid}:regular")
    b.button(text="🧪 Sinovda", callback_data=f"emmallsts:{bid}:trial")
    b.button(text="🎓 O'rganuvchi", callback_data=f"emmallsts:{bid}:learner")
    b.button(text="⬅️ Orqaga", callback_data="emm:allstatus")
    b.adjust(1)
    return b.as_markup()


def emp_manage_branch_kb(branches):
    """Filial tanlash (xodim tahrirlash oqimi uchun)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"emmbr:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="emm:home")
    b.adjust(1)
    return b.as_markup()


def emp_manage_list_kb(profiles, prefix="emmemp"):
    """Xodimlar ro'yxati — filial rahbari (👑) ro'yxat boshida ajratiladi."""
    b = InlineKeyboardBuilder()
    for p in profiles:
        role = p.get("role")
        if role == ROLE_MANAGER:
            mark = "👑"
        elif role == ROLE_DIRECTOR:
            mark = "👔"
        else:
            mark = "👤"
        name = p.get("full_name") or p.get("tg_id")
        b.button(text=f"{mark} {name}", callback_data=f"{prefix}:{p['user_id']}")
    b.button(text="⬅️ Orqaga", callback_data="emm:home")
    b.adjust(1)
    return b.as_markup()


def emp_manage_edit_kb(uid):
    """Bitta xodim kartochkasi ostidagi tahrirlash tugmalari."""
    b = InlineKeyboardBuilder()
    b.button(text="🪪 Hujjatlar (ID/diplom)", callback_data=f"empdocs:{uid}")
    b.button(text="✏️ Ma'lumotni tahrirlash", callback_data=f"emmedit:{uid}")
    b.button(text="🎭 Rolni almashtirish", callback_data=f"emmrole:{uid}")
    b.button(text="🏢 Filialni almashtirish", callback_data=f"emmbranch:{uid}")
    b.button(text="🏷 Maqomni belgilash", callback_data=f"emmstatus:{uid}")
    b.button(text="🔄 Yangilashni so'rash (xodim o'zi)", callback_data=f"emmreqfresh:{uid}")
    b.adjust(1)
    return b.as_markup()


# Tahrirlanadigan maydonlar: (kalit, tugma matni, so'rov matni)
# kalit «name» / «phone» — users jadvali; «photo» / «passport» — fayl; qolganlari employee_profiles.
EMP_EDIT_FIELDS = [
    ("photo", "🖼 Rasm", "🖼 Xodimning yangi rasmini yuboring:"),
    ("name", "👤 Ism familiya", "👤 Yangi ism familiyani yozing:"),
    ("phone", "📱 Telefon", "📱 Yangi telefon raqamni yozing (masalan +998901234567):"),
    ("parent_phone", "👪 Ota/ona telefoni", "👪 Ota yoki onasining yangi telefon raqamini yozing:"),
    ("passport", "🪪 ID karta / pasport", "🪪 Pasport yoki ID karta oldi va orqa tomonini rasm/fayl qilib yuboring:"),
    ("position", "💼 Lavozim", "💼 Yangi lavozimni yozing:"),
    ("birth_date", "📅 Tug'ilgan sana", "📅 Tug'ilgan sanani yozing (kun.oy.yil):"),
    ("address", "📍 Manzil", "📍 Yangi manzilni yozing:"),
    ("work_hours", "🕒 Ish vaqti", "🕒 Ish vaqtini yozing (masalan 08:00 - 17:00):"),
    ("rest_day", "🛌 Dam olish kuni", "🛌 Dam olish kunini tanlang:"),
    ("monthly_salary", "💰 Oylik", "💰 Oylik miqdorini yozing:"),
    ("education", "🎓 Ma'lumoti", "🎓 Ma'lumoti / diplomini yozing:"),
    ("since", "⏳ Gulnora Farmda", "⏳ Necha yildan beri ishlashini yozing:"),
    ("extra_info", "🧩 Qo'shimcha", "🧩 Qo'shimcha ma'lumotni yozing:"),
]

EMP_EDIT_PROMPTS = {k: prompt for k, _label, prompt in EMP_EDIT_FIELDS}


# Qo'lda yozish o'rniga tugma bilan tanlanadigan maydonlar (emmopt:{uid}:{field}:{i}).
# Qiymat bazaga aynan shu matn bilan yoziladi (dam kuni — kanonik o'zbekcha nom).
EMP_EDIT_CHOICES = {
    "rest_day": i18n_choices("rest_day", "uz"),
    "work_hours": [
        "08:00 - 17:00", "09:00 - 18:00", "08:00 - 20:00",
        "14:00 - 00:00", "20:00 - 08:00",
    ],
    "since": i18n_choices("since", "uz"),
}
# Tugmalardan tashqari «✍️ Qo'lda yozish» ham ruxsat etilgan maydonlar
EMP_EDIT_ALLOW_TYPING = {"work_hours", "since", "position"}

EMP_EDIT_CHOICE_TITLES = {
    "rest_day": "🛌 <b>Dam olish kunini tanlang:</b>",
    "work_hours": "🕒 <b>Ish vaqtini tanlang</b> (ro'yxatda bo'lmasa «✍️ Qo'lda yozish»):",
    "since": "⏳ <b>Gulnora Farmda qancha vaqtdan beri ishlaydi?</b>",
    "position": "💼 <b>Lavozimni tanlang</b> (ro'yxatda bo'lmasa «✍️ Qo'lda yozish»):",
}


def emp_manage_choice_kb(uid, field, current=None):
    """Maydon qiymatini tugmalardan tanlash (joriy qiymat ✅ bilan belgilanadi)."""
    b = InlineKeyboardBuilder()
    options = EMP_EDIT_CHOICES.get(field, [])
    for i, opt in enumerate(options):
        mark = "✅ " if current and current.strip() == opt else ""
        b.button(text=f"{mark}{opt}", callback_data=f"emmopt:{uid}:{field}:{i}")
    sizes = [2] * (len(options) // 2) + ([1] if len(options) % 2 else [])
    if field in EMP_EDIT_ALLOW_TYPING:
        b.button(text="✍️ Qo'lda yozish", callback_data=f"emmtype:{uid}:{field}")
        sizes.append(1)
    b.button(text="⬅️ Orqaga", callback_data=f"emmedit:{uid}")
    sizes.append(1)
    b.adjust(*sizes)
    return b.as_markup()


def emp_manage_position_kb(uid, positions, current=None):
    """Lavozimni «🏷 Lavozimlar» ro'yxatidan tanlash."""
    b = InlineKeyboardBuilder()
    for p in positions:
        name = p.get("name") or "-"
        mark = "✅ " if current and current.strip() == name else ""
        b.button(text=f"{mark}{name}", callback_data=f"emmpos:{uid}:{p['id']}")
    b.button(text="✍️ Qo'lda yozish", callback_data=f"emmtype:{uid}:position")
    b.button(text="⬅️ Orqaga", callback_data=f"emmedit:{uid}")
    b.adjust(1)
    return b.as_markup()


def emp_manage_field_kb(uid):
    """«✏️ Tahrirlash» — har bir maydon uchun alohida tugma."""
    b = InlineKeyboardBuilder()
    for key, label, _prompt in EMP_EDIT_FIELDS:
        b.button(text=label, callback_data=f"emmf:{uid}:{key}")
    b.button(text="⬅️ Orqaga", callback_data=f"emmemp:{uid}")
    b.adjust(2)
    return b.as_markup()


def emp_manage_passport_kb(uid):
    """Pasport/ID tahririda bitta fayl bilan yakunlash uchun inline tugma."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tayyor", callback_data=f"emmpassdone:{uid}")
    b.button(text="⬅️ Orqaga", callback_data=f"emmedit:{uid}")
    b.adjust(1)
    return b.as_markup()


# Ma'lumot (education) tanlash tugmalari — qo'lda yozish o'rniga
EDUCATION_OPTIONS = [
    "📘 O'rta maxsus farmatsevt",
    "🕓 Tugallanmagan o'rta maxsus farmatsevt",
    "📘 O'rta maxsus — boshqa soha",
    "🕓 Tugallanmagan o'rta maxsus — boshqa soha",
    "🎓 Oliy ma'lumotli farmatsevt",
    "🕗 Tugallanmagan oliy ma'lumotli farmatsevt",
    "🎓 Oliy ma'lumotli — boshqa soha",
    "🕗 Tugallanmagan oliy ma'lumotli — boshqa soha",
    "📗 Umumiy o'rta ta'lim",
    "❌ Diplom yo'q",
]


def emp_manage_education_kb(uid):
    """Xodim ma'lumotini (oliy/o'rta/farmatsevt...) tugma orqali tanlash."""
    b = InlineKeyboardBuilder()
    for i, opt in enumerate(EDUCATION_OPTIONS):
        b.button(text=opt, callback_data=f"emmedu:{uid}:{i}")
    b.button(text="⬅️ Orqaga", callback_data=f"emmedit:{uid}")
    b.adjust(1)
    return b.as_markup()


# Rol tanlash — o'rganuvchi/sinov maqom sifatida (rolni o'zgartirmaydi)
EMP_MANAGE_ROLES = [
    (ROLE_PHARMACIST, "💊 Farmatsevt"),
    (ROLE_MANAGER, "🏢 Filial rahbari"),
    (ROLE_DIRECTOR, "👔 Direktor"),
    (ROLE_ACCOUNTANT, "🧮 Moliya bo'limi"),
    (ROLE_IT, "🖥 IT xodim"),
    (ROLE_HR, "🧑‍💼 HR"),
    (ROLE_EMPLOYEE, "👷 Oddiy xodim"),
]


def emp_manage_role_kb(uid):
    b = InlineKeyboardBuilder()
    for role, label in EMP_MANAGE_ROLES:
        b.button(text=label, callback_data=f"emmsetrole:{uid}:{role}")
    b.button(text="⬅️ Orqaga", callback_data=f"emmemp:{uid}")
    b.adjust(1)
    return b.as_markup()


def emp_manage_status_kb(uid):
    """Xodim maqomi: doimiy / sinovda / o'rganuvchi."""
    b = InlineKeyboardBuilder()
    b.button(text="🟢 Doimiy xodim", callback_data=f"emmsetstatus:{uid}:regular")
    b.button(text="🧪 Sinovda", callback_data=f"emmsetstatus:{uid}:trial")
    b.button(text="🎓 O'rganuvchi", callback_data=f"emmsetstatus:{uid}:learner")
    b.button(text="⬅️ Orqaga", callback_data=f"emmemp:{uid}")
    b.adjust(1)
    return b.as_markup()


def emp_manage_branch_pick_kb(uid, branches):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"emmsetbr:{uid}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data=f"emmemp:{uid}")
    b.adjust(1)
    return b.as_markup()


def branches_manage_kb(branches):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Filial qo'shish", callback_data="br_add")
    b.button(text="📍 Koordinatalarni sozlash", callback_data="br_locmenu")
    b.button(text="📋 Dam olish hisobotiga kiradigan filiallar", callback_data="br_dorep")
    for br in branches:
        geo = "📍" if br.get("latitude") is not None else "❌"
        b.button(text=f"✏️ {geo} {br['name']}", callback_data=f"br_edit:{br['id']}")
        b.button(text="🗑", callback_data=f"br_del:{br['id']}")
    b.adjust(2, 1, *([2] * len(branches)))
    return b.as_markup()


def admins_manage_kb(admins):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Admin qo'shish", callback_data="adm_add")
    for a in admins:
        b.button(
            text=f"🗑 {a['full_name'] or a['tg_id']}",
            callback_data=f"adm_del:{a['tg_id']}",
        )
    b.adjust(1)
    return b.as_markup()


def hrs_manage_kb(hrs):
    b = InlineKeyboardBuilder()
    b.button(text="➕ HR qo'shish", callback_data="hr_add")
    for h in hrs:
        b.button(
            text=f"🗑 {h['full_name'] or h['tg_id']}",
            callback_data=f"hr_del:{h['tg_id']}",
        )
    b.adjust(1)
    return b.as_markup()


def roles_pick_kb():
    b = InlineKeyboardBuilder()
    b.button(text="👑 Administrator", callback_data="setrole:admin")
    b.button(text="🧑‍💼 HR", callback_data="setrole:hr")
    b.button(text="👔 Direktor", callback_data="setrole:director")
    b.button(text="🧮 Moliya bo'limi", callback_data="setrole:accountant")
    b.button(text="🖥 IT xodim", callback_data="setrole:it")
    b.button(text="🏢 Filial rahbari", callback_data="setrole:manager")
    b.button(text="💊 Farmatsevt", callback_data="setrole:pharmacist")
    b.button(text="👷 Oddiy xodim", callback_data="setrole:employee")
    b.button(text="🧑 Nomzod (default)", callback_data="setrole:candidate")
    b.adjust(1)
    return b.as_markup()


def role_branch_pick_kb(role, branches):
    """Xodim-tipidagi rol (rahbar/farmatsevt/xodim...) berilganda filial tanlash."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"rolebr:{role}:{br['id']}")
    b.button(text="➖ Filialsiz (o'zgarmasin)", callback_data=f"rolebr:{role}:0")
    b.adjust(1)
    return b.as_markup()


# ================= GULNORA FARM HODIMI (SELF-REGISTRATSIYA) =================
# Yo'nalish (rol) tugmalari — matn -> (role, position)
STAFF_ROLES = [
    ("💊 Farmatsevt", ROLE_PHARMACIST, "Farmatsevt"),
    ("👨‍💼 Filial rahbari", ROLE_MANAGER, "Filial rahbari"),
    ("👔 Direktor", ROLE_DIRECTOR, "Direktor"),
    ("🧮 Moliya bo'limi", ROLE_ACCOUNTANT, "Moliya bo'limi"),
    # HR ham xodim sifatida ro'yxatdan o'ta oladi (HR/Admin tasdiqlagach HR paneli)
    ("🧑‍💼 HR bo'limi", ROLE_HR, "HR bo'limi"),
    ("📦 Omborchi", ROLE_EMPLOYEE, "Omborchi"),
    ("🚚 Haydovchi", ROLE_EMPLOYEE, "Haydovchi"),
    ("🔧 Texnik xodim", ROLE_TECH, "Texnik xodim"),
]

# Asosiy menyu tugmasi bilan BIR XIL matnli javob kutiladigan holatlar.
# Masalan «🧮 Moliya bo'limi» — ham Moliya paneli tugmasi, ham lavozim tanlovi.
# Bu holatlarda MenuEscapeMiddleware anketani tozalamaydi: aks holda xodim
# «Moliya bo'limi»ni tanlaganda ism/sana/telefon o'chib, oxirida
# «Sessiya tugagan» chiqardi.
MENU_TEXT_ANSWER_STATES = {
    "StaffReg:role", "Apply:position", "Apply:edit_field",
    "ManagerVacancyForm:position",
}


def position_answer_texts(db_positions=()):
    """Lavozim/yo'nalish tanlovida tugma bo'lib chiqadigan barcha matnlar."""
    texts = {label for label, _r, _p in STAFF_ROLES}
    texts.update(POSITIONS)
    texts.update(db_positions or ())
    return texts


def staff_role_options(positions=None):
    """Standart STAFF_ROLES + admin «🏷 Lavozimlar»da qo'shgan lavozimlar.
    Har bir element — (label, role, position). Admin qo'shgan yangi yo'nalishlar
    oddiy xodim (ROLE_EMPLOYEE) sifatida maplanadi va davomat panelini oladi.
    Dublikat label (standart ro'yxatda bor bo'lsa) qayta qo'shilmaydi."""
    opts = list(STAFF_ROLES)
    seen = {label for label, _r, _p in opts}
    for name in (positions or []):
        if name in seen:
            continue
        seen.add(name)
        opts.append((name, ROLE_EMPLOYEE, name))
    return opts


def staff_role_kb(positions=None):
    b = ReplyKeyboardBuilder()
    for label, _role, _pos in staff_role_options(positions):
        b.button(text=label)
    b.button(text=CANCEL_BTN)
    b.adjust(2)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


# Smena tugmalari va ularga mos standart ish vaqti
STAFF_SHIFT_DAY = "☀️ Kunduzgi smena"
STAFF_SHIFT_NIGHT = "🌙 Kechki smena"
STAFF_SHIFT_DOUBLE = "🔄 Qo'sh smenali"
STAFF_HOURS_CUSTOM = "✏️ Boshqa vaqt (custom)"

# Smena -> (standart ish vaqti tugmasi matni, toza vaqt)
SHIFT_PRESETS = {
    STAFF_SHIFT_DAY: ("🕗 08:00 - 17:00", "08:00 - 17:00"),
    STAFF_SHIFT_NIGHT: ("🕑 14:00 - 00:00", "14:00 - 00:00"),
}


def staff_shift_kb(lang=None):
    """Xodim smenalari — admin/HR «📝 Anketa savollari»da tahrirlaydi."""
    from services import form_config as fc
    return _choices(fc.staff_shift_labels(lang), row=2, lang=lang)


def staff_work_hours_kb(shift=None, lang=None):
    """Tanlangan smenaning tayyor ish vaqtlari (sozlamadan) + «Boshqa vaqt» tugmasi."""
    from services import form_config as fc
    options = [f"🕒 {h}" for h in fc.shift_hours(shift)] + [STAFF_HOURS_CUSTOM]
    return _choices(options, row=2, lang=lang)


def staff_rest_day_kb(lang=None):
    return _group_kb("rest_day", row=2, lang=lang)


# ---------------- MA'LUMOT (DIPLOM) TURLARI ----------------
# Bitta ro'yxat — nomzod anketasi, xodim self-registratsiyasi va farmatsevt
# savolida bir xil variantlar chiqsin (avval har joyda boshqacha edi).
STAFF_NO_DIPLOMA = "❌ Diplom yo'q"
EDUCATION_OPTIONS = [
    "📘 O'rta maxsus farmatsevt",
    "🕓 Tugallanmagan o'rta maxsus farmatsevt",
    "📘 O'rta maxsus — boshqa soha",
    "🕓 Tugallanmagan o'rta maxsus — boshqa soha",
    "🎓 Oliy ma'lumotli farmatsevt",
    "🕗 Tugallanmagan oliy ma'lumotli farmatsevt",
    "🎓 Oliy ma'lumotli — boshqa soha",
    "🕗 Tugallanmagan oliy ma'lumotli — boshqa soha",
    "📗 Umumiy o'rta ta'lim",
    STAFF_NO_DIPLOMA,
]
STAFF_EDUCATION = EDUCATION_OPTIONS  # eski nom — mos kelishi uchun qoldirilgan

# Diplomsiz hisoblanadigan javoblar statistika uchun `queries.NO_DIPLOMA_VALUES`
# da turadi — bu ro'yxatni o'zgartirsangiz, o'shanisini ham yangilang.


def staff_education_kb(lang=None):
    return _group_kb("education", row=1, lang=lang)


def apply_education_kb(lang=None):
    return _group_kb("education", row=1, lang=lang)


def staff_since_kb(lang=None):
    return _group_kb("since", row=2, lang=lang)


def staff_photo_kb(lang=None):
    b = ReplyKeyboardBuilder()
    b.button(text=cancel_text(lang))
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


# Pasport/ID va diplom yig'ish tugmalari (matnlar handlerda taqqoslanadi)
STAFF_DOCS_DONE = "✅ Tayyor"
STAFF_DIPLOMA_SKIP = "⏭ Diplomsiz davom etish"


def staff_passport_kb(lang=None):
    """Pasport/ID rasmlarini yig'ishda — «✅ Tayyor» va «Bekor qilish»."""
    b = ReplyKeyboardBuilder()
    b.button(text=STAFF_DOCS_DONE)
    b.button(text=cancel_text(lang))
    b.adjust(1)
    return b.as_markup(resize_keyboard=True)


def staff_diploma_kb(lang=None):
    """Diplom rasmini yig'ishda — «Diplomsiz davom etish» va «Bekor qilish»."""
    b = ReplyKeyboardBuilder()
    b.button(text=STAFF_DIPLOMA_SKIP)
    b.button(text=cancel_text(lang))
    b.adjust(1)
    return b.as_markup(resize_keyboard=True)


def staff_confirm_kb(update_mode=False):
    b = InlineKeyboardBuilder()
    b.button(
        text="✅ Ha, ma'lumotlarim yangilansin" if update_mode
        else "✅ Ha, HR panelga yuborilsin",
        callback_data="sreg_confirm",
    )
    b.button(text="❌ Bekor qilish", callback_data="sreg_cancel")
    b.adjust(1)
    return b.as_markup()


def staff_reg_actions_kb(rid):
    b = InlineKeyboardBuilder()
    b.button(text="🪪 Hujjatlar (ID/diplom)", callback_data=f"srdocs:{rid}")
    b.button(text="✅ Tasdiqlash", callback_data=f"sracc:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"srrej:{rid}")
    b.adjust(1, 2)
    return b.as_markup()


def staff_reg_handled_kb(rid, can_reapprove=True):
    """Ko'rib chiqilgan xodim so'rovi: hujjatlar + «🔄 Boshidan tasdiqlash»."""
    b = InlineKeyboardBuilder()
    b.button(text="🪪 Hujjatlar (ID/diplom)", callback_data=f"srdocs:{rid}")
    if can_reapprove:
        b.button(text="🔄 Boshidan tasdiqlash", callback_data=f"sragain:{rid}")
    b.adjust(1)
    return b.as_markup()


def staff_reg_reapprove_confirm_kb(rid):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, boshidan tasdiqlash", callback_data=f"sragok:{rid}")
    b.button(text="❌ Bekor qilish", callback_data=f"sragno:{rid}")
    b.adjust(1)
    return b.as_markup()


def staff_regs_overview_kb():
    """«🧾 Xodim so'rovlari» — ko'rib chiqilganlar tarixi."""
    b = InlineKeyboardBuilder()
    b.button(text="🗂 Ko'rib chiqilganlar (oxirgi 20)", callback_data="srlist:done")
    b.adjust(1)
    return b.as_markup()


def staff_regs_list_kb(regs, prefix="srview"):
    b = InlineKeyboardBuilder()
    for r in regs:
        b.button(
            text=f"#{r['id']} · {r.get('full_name') or '-'} · {r.get('position') or '-'} · {request_status_label(r.get('status'))}",
            callback_data=f"{prefix}:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


# ---- Admin: filialga koordinata biriktirish ----
def branch_location_request_kb():
    b = ReplyKeyboardBuilder()
    b.button(text="📍 Filial joylashuvini yuborish", request_location=True)
    b.button(text="⏭️ O'tkazib yuborish")
    b.adjust(1)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def branch_setloc_kb(branches):
    b = InlineKeyboardBuilder()
    for br in branches:
        mark = "✅" if br.get("latitude") is not None else "➖"
        b.button(text=f"{mark} {br['name']}", callback_data=f"br_loc:{br['id']}")
    b.adjust(1)
    return b.as_markup()


def branch_dayoff_report_kb(branches):
    """Admin: filial kunlik dam olish TASDIQLARI hisobotiga kiradimi?
    ✅ — kiradi, 🚫 — kirmaydi (so'rov baribir boradi). Bosilsa almashadi."""
    b = InlineKeyboardBuilder()
    for br in branches:
        excluded = bool(br.get("dayoff_report_exclude"))
        mark = "🚫" if excluded else "✅"
        b.button(text=f"{mark} {br['name']}", callback_data=f"br_dorep_t:{br['id']}")
    b.adjust(1)
    return b.as_markup()


# ================= BUXGALTER PANELI =================
def accountant_menu():
    b = ReplyKeyboardBuilder()
    b.button(text="🏢 Filial tanlab ko'rish")
    b.button(text="👥 Xodimlar (oylik/jarima)")
    b.button(text="✂️ Oylik kesish")
    b.button(text=FINES_CONTROL_BTN)
    b.button(text=FINE_DIGEST_BTN)
    b.button(text="🛌 Dam olish so'rovlari")
    b.button(text="💵 Avans oluvchilar")
    b.button(text=FINES_REPORT_BTN)
    b.button(text="🏠 Asosiy menyu")
    b.adjust(2, 2, 2, 2, 1)
    return b.as_markup(resize_keyboard=True)


# ---------------- EXCEL HISOBOTLAR (direktor + moliya) ----------------
# Davr: 1/2/3 oylik yoki «🗓 Sana bo'yicha» (qaysi kundan qaysi kungacha).
REPORT_MONTHS = (1, 2, 3)


def reports_menu_kb():
    """Direktor «📑 Hisobotlar» — hisobot turlari."""
    from services.reports import DIRECTOR_REPORTS
    b = InlineKeyboardBuilder()
    for kind, title, _ in DIRECTOR_REPORTS:
        b.button(text=title, callback_data=f"rep:{kind}")
    b.button(text="📦 Barcha hisobotlar", callback_data="rep:all")
    b.adjust(1)
    return b.as_markup()


def report_period_kb(kind, back=True):
    """Hisobot davrini tanlash: 1/2/3 oylik yoki sana oralig'i."""
    b = InlineKeyboardBuilder()
    for n in REPORT_MONTHS:
        b.button(text=f"📅 {n} oylik", callback_data=f"repp:{kind}:{n}")
    b.button(text="🗓 Sana bo'yicha (kundan — kungacha)", callback_data=f"repd:{kind}")
    sizes = [3, 1]
    if back:
        b.button(text="⬅️ Orqaga", callback_data="rep:menu")
        sizes.append(1)
    b.adjust(*sizes)
    return b.as_markup()


def report_cancel_kb():
    b = InlineKeyboardBuilder()
    b.button(text="❌ Bekor qilish", callback_data="repcancel")
    return b.as_markup()


# ---------------- OYLIKDAN FOIZ KESISH ----------------
# Kimdan qancha foiz kesiladi
DEDUCTION_PERCENT = {"manager": 10, "employee": 5}
DEDUCTION_LABELS = {
    "manager": "👨‍💼 Filial rahbaridan",
    "employee": "👷 Xodimdan",
}


def deduction_target_kb():
    """Oylik kesish — kimdan kesiladi?"""
    b = InlineKeyboardBuilder()
    for kind, label in DEDUCTION_LABELS.items():
        pct = DEDUCTION_PERCENT[kind]
        b.button(text=f"{label} ({pct}%)", callback_data=f"ded:{kind}")
    b.adjust(1)
    return b.as_markup()


def deduction_branch_kb(branches, kind):
    """Filial tanlash (kesish oqimi uchun)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"dedbr:{kind}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="ded:back")
    b.adjust(1)
    return b.as_markup()


def deduction_people_kb(profiles, kind):
    """Filialdagi odamlar ro'yxati (rahbar yoki xodim)."""
    b = InlineKeyboardBuilder()
    for p in profiles:
        name = p.get("full_name") or str(p.get("tg_id"))
        pos = p.get("position") or p.get("role") or "-"
        b.button(text=f"👤 {name} · {pos}", callback_data=f"dedemp:{kind}:{p['user_id']}")
    b.button(text="⬅️ Orqaga", callback_data=f"ded:{kind}")
    b.adjust(1)
    return b.as_markup()


def deduction_confirm_kb(user_id, kind):
    """Profil kartochkasi tagidagi «N% kesish» tugmasi."""
    pct = DEDUCTION_PERCENT.get(kind, 5)
    b = InlineKeyboardBuilder()
    b.button(text=f"✂️ Oylikdan {pct}% kesish", callback_data=f"dedgo:{kind}:{user_id}")
    b.button(text="❌ Bekor qilish", callback_data="ded:back")
    b.adjust(1)
    return b.as_markup()


def accountant_branch_kb(branches, prefix="accbr"):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.adjust(2)
    return b.as_markup()


def accountant_employee_kb(user_id):
    b = InlineKeyboardBuilder()
    b.button(text="💰 Oylik belgilash", callback_data=f"accsal:{user_id}")
    b.button(text="⬆️ Oylik oshirish", callback_data=f"accraise:{user_id}")
    b.button(text="✅ Oylik berildi", callback_data=f"accpaid:{user_id}:paid")
    b.button(text="❌ Oylik berilmadi", callback_data=f"accpaid:{user_id}:unpaid")
    b.button(text="💸 Jarima yozish", callback_data=f"accfine:{user_id}")
    b.button(text="📋 Jarimalar", callback_data=f"accfines:{user_id}")
    b.button(text="💊 Dori yozish", callback_data=f"accmed:{user_id}")
    b.button(text="📋 Dorilar", callback_data=f"accmeds:{user_id}")
    b.button(text="🧮 Yakuniy oylik", callback_data=f"accfinal:{user_id}")
    b.button(text="📨 Hisobotni yuborish", callback_data=f"accsendreport:{user_id}")
    b.button(text="🧾 To'lovlar tarixi", callback_data=f"accpayhist:{user_id}")
    b.adjust(2, 2, 2, 2, 2, 1)
    return b.as_markup()


# ================= FILIAL ALMASHTIRISH (admin/HR) =================
def branch_change_entry_kb():
    """«🔀 Filial almashtirish» — bitta xodim yoki butun filial?"""
    b = InlineKeyboardBuilder()
    b.button(text="🔍 Qidirish (bitta xodim)", callback_data="bch:find")
    b.button(text="🏢 Filial bo'yicha (bitta xodim)", callback_data="bch:branch")
    b.button(text="👥 Butun filialni ko'chirish", callback_data="bch:allsrc")
    b.adjust(1)
    return b.as_markup()


def branch_change_all_target_kb(from_bid, branches):
    """Butun filialni ko'chirish — qaysi filialga? (manba filial ko'rsatilmaydi)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        if br["id"] == from_bid:
            continue
        b.button(text=f"🏢 {br['name']}", callback_data=f"bchallto:{from_bid}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="bch:home")
    b.adjust(2)
    return b.as_markup()


def branch_change_all_confirm_kb(from_bid, to_bid):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, butun filialni ko'chirish",
             callback_data=f"bchallgo:{from_bid}:{to_bid}")
    b.button(text="❌ Yo'q, bekor qilish", callback_data="bch:home")
    b.adjust(1)
    return b.as_markup()


def branch_change_branches_kb(branches, prefix="bchbr"):
    """Filiallar ro'yxati (xodim tanlash uchun)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"{prefix}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data="bch:home")
    b.adjust(2)
    return b.as_markup()


def branch_change_people_kb(profiles, prefix="bchemp"):
    """Filial/qidiruv natijasidagi xodimlar — tanlab kartochkasi ochiladi."""
    b = InlineKeyboardBuilder()
    for p in profiles:
        name = p.get("full_name") or str(p.get("tg_id"))
        br = f" · 🏢 {p['branch_name']}" if p.get("branch_name") else ""
        b.button(text=f"👤 {name}{br}", callback_data=f"{prefix}:{p['user_id']}")
    b.adjust(1)
    return b.as_markup()


def branch_change_card_kb(user_id):
    """Xodim kartochkasi tagidagi «Filialni almashtirish» tugmasi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔀 Filialni almashtirish", callback_data=f"bchmove:{user_id}")
    b.adjust(1)
    return b.as_markup()


def branch_change_target_kb(user_id, branches, current_branch_id=None):
    """Yangi filialni tanlash (joriy filial ro'yxatda ko'rsatilmaydi)."""
    b = InlineKeyboardBuilder()
    for br in branches:
        if current_branch_id and br["id"] == current_branch_id:
            continue
        b.button(text=f"🏢 {br['name']}", callback_data=f"bchto:{user_id}:{br['id']}")
    b.button(text="⬅️ Orqaga", callback_data=f"bchemp:{user_id}")
    b.adjust(2)
    return b.as_markup()


def branch_change_confirm_kb(user_id, branch_id):
    """«Shu hodimni shu filialga o'tkazmoqchimisiz?» — Ha / Yo'q."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, o'tkazilsin", callback_data=f"bchgo:{user_id}:{branch_id}")
    b.button(text="❌ Yo'q", callback_data=f"bchemp:{user_id}")
    b.adjust(1)
    return b.as_markup()


def hr_employee_kb(user_id, profile=None):
    """HR panelidagi xodim kartochkasi tugmalari — jarima (moliyaga boradi)
    va (farmatsevt bo'lsa) forma holati."""
    b = InlineKeyboardBuilder()
    b.button(text="🪪 Hujjatlar (ID/diplom)", callback_data=f"empdocs:{user_id}")
    b.button(text="💸 Jarima yozish", callback_data=f"phfine:{user_id}")
    b.button(text="📋 Jarimalar", callback_data=f"phfines:{user_id}")
    sizes = [1, 2]
    from utils import is_pharmacist_like
    if profile and is_pharmacist_like(profile):
        status = profile.get("uniform_status")
        if status != "yes":
            b.button(text="✅ Forma bor", callback_data=f"ufset:{user_id}:yes")
        if status != "no":
            b.button(text="❌ Forma yo'q", callback_data=f"ufset:{user_id}:no")
        sizes.append(2)
    b.adjust(*sizes)
    return b.as_markup()


def fine_cancel_people_kb(rows, prefix="fcperson"):
    """Jarimasi bor xodimlar ro'yxati (bekor qilish uchun) + qidiruv tugmasi."""
    b = InlineKeyboardBuilder()
    b.button(text="🔍 Qidirish (filial/ism/username/ID)", callback_data="fcfind")
    for p in rows:
        name = p.get("full_name") or str(p.get("tg_id"))
        br = p.get("branch_name") or "-"
        cnt = p.get("fine_cnt") or 0
        b.button(
            text=f"👤 {name} · 🏢 {br} · 💸 {cnt} ta",
            callback_data=f"{prefix}:{p['user_id']}",
        )
    b.adjust(1)
    return b.as_markup()


def fine_cancel_list_kb(fines, user_id):
    """Bitta xodimning faol jarimalari — har biri bosilsa «✅ Ijro etildi» /
    «🚫 Bekor qilish» tugmalari bilan to'liq ma'lumoti ochiladi."""
    b = InlineKeyboardBuilder()
    for f in fines:
        amt = f.get("amount") or "-"
        d = (f.get("created_at") or "")[:10]
        mark = "✅" if f.get("status") == "executed" else "⏳"
        b.button(text=f"{mark} #{f['id']} · {amt} · {d}", callback_data=f"fsv:{f['id']}")
    b.adjust(1)
    return b.as_markup()


# ---------------- JARIMA: IJRO ETILDI / BEKOR QILISH ----------------
def fine_decision_kb(fid, status="pending"):
    """Moliya uchun: kutilayotgan jarimada ikkala tugma, ijro etilganda —
    faqat «🚫 Bekor qilish» (xato bo'lsa qaytarish uchun)."""
    b = InlineKeyboardBuilder()
    if status == "pending":
        b.button(text="✅ Ijro etildi", callback_data=f"fexec:{fid}")
    if status in ("pending", "executed"):
        b.button(text="🚫 Bekor qilish", callback_data=f"fcanc:{fid}")
    b.adjust(2)
    return b.as_markup()


def fine_cancel_abort_kb():
    b = InlineKeyboardBuilder()
    b.button(text="↩️ Bekor qilmaslik", callback_data="fcx:abort")
    return b.as_markup()


# ---------------- 🗓 10 KUNLIK JARIMALAR (moliya) ----------------
# Callbacklar: fdl:{davr}:{sahifa} — ro'yxat, fdu:{davr}:{uid}:{sahifa} — xodim,
# fdx:{davr}:{uid}:{fid}:{sahifa} — amalga oshirildi, fdxa:{davr}:{uid}:{sahifa} —
# barchasi, fdc:{davr}:{uid}:{fid}:{sahifa} — bekor qilish. {davr} = YYMMDD.
FINE_DIGEST_MARKS = {"pending": "⏳", "executed": "✅", "cancelled": "🚫"}


def _num(n):
    return f"{int(n or 0):,}".replace(",", " ")


def fine_digest_kb(tag, people, page, pages, prev_tag=None, next_tag=None,
                   older_pending=0):
    """10 kunlik ro'yxat: har bir xodim — «⏳ Familiya I. · Asaka f. · 200 000»."""
    from utils import short_person_name, short_branch_name
    b = InlineKeyboardBuilder()
    sizes = []
    for p in people:
        amount = (_num(p["active_sum"]) if p["state"] != "cancelled" else "bekor")
        b.button(
            text=(f"{FINE_DIGEST_MARKS[p['state']]} {short_person_name(p['name'])} · "
                  f"{short_branch_name(p['branch'])} · {amount}"),
            callback_data=f"fdu:{tag}:{p['uid']}:{page}",
        )
        sizes.append(1)
    if pages > 1:
        nav = 0
        if page > 0:
            b.button(text="⬅️", callback_data=f"fdl:{tag}:{page - 1}")
            nav += 1
        b.button(text=f"📄 {page + 1}/{pages}", callback_data=f"fdl:{tag}:{page}")
        nav += 1
        if page < pages - 1:
            b.button(text="➡️", callback_data=f"fdl:{tag}:{page + 1}")
            nav += 1
        sizes.append(nav)
    dec = 0
    if prev_tag:
        b.button(text="⏪ Oldingi 10 kun", callback_data=f"fdl:{prev_tag}:0")
        dec += 1
    if next_tag:
        b.button(text="Keyingi 10 kun ⏩", callback_data=f"fdl:{next_tag}:0")
        dec += 1
    if dec:
        sizes.append(dec)
    if older_pending:
        b.button(text=f"⏳ Oldingi davrlardan kutilayotganlar ({older_pending})",
                 callback_data="fst:pending:all:0")
        sizes.append(1)
    b.button(text="🔄 Yangilash", callback_data=f"fdl:{tag}:{page}")
    sizes.append(1)
    b.adjust(*sizes)
    return b.as_markup()


def fine_digest_card_kb(tag, uid, page, fines, pending_total=None):
    """Xodim kartochkasi: har bir jarima uchun «✅ Amalga oshirildi» /
    «🚫 Bekor qilish», bir nechta kutilayotgan bo'lsa — «Barchasini», «⬅️ Orqaga».

    pending_total — davrdagi barcha kutilayotgan jarimalar soni (kartochkada
    hammasi ko'rinmasa ham «Barchasini» ularning hammasini amalga oshiradi)."""
    from utils import fine_status
    b = InlineKeyboardBuilder()
    sizes = []
    single = len(fines) == 1 and not (pending_total or 0) > 1
    pending = 0
    for i, f in enumerate(fines, start=1):
        st = fine_status(f)
        num = "" if single else f"{i}) "
        row = 0
        if st == "pending":
            pending += 1
            b.button(text=f"✅ {num}Amalga oshirildi",
                     callback_data=f"fdx:{tag}:{uid}:{f['id']}:{page}")
            row += 1
        if st in ("pending", "executed"):
            b.button(text=f"🚫 {num}Bekor qilish",
                     callback_data=f"fdc:{tag}:{uid}:{f['id']}:{page}")
            row += 1
        if row:
            sizes.append(row)
    if pending_total is not None:
        pending = pending_total
    if pending > 1:
        b.button(text=f"✅ Barchasini amalga oshirish ({pending} ta)",
                 callback_data=f"fdxa:{tag}:{uid}:{page}")
        sizes.append(1)
    b.button(text="⬅️ Orqaga", callback_data=f"fdl:{tag}:{page}")
    sizes.append(1)
    b.adjust(*sizes)
    return b.as_markup()


FINE_STATUS_TABS = (
    ("pending", "⏳ Ijro kutilayotganlar"),
    ("executed", "✅ Ijro etilganlar"),
    ("cancelled", "🚫 Bekor qilinganlar"),
)


def fines_status_home_kb(counts, scope, with_search=False):
    """Jarimalar holati: 3 ta bo'lim + davr almashtirish (shu oy / barcha)."""
    b = InlineKeyboardBuilder()
    for st, label in FINE_STATUS_TABS:
        cnt = counts.get(st, (0, 0))[0]
        b.button(text=f"{label} ({cnt})", callback_data=f"fst:{st}:{scope}:0")
    if scope == "all":
        b.button(text="📅 Faqat shu oy", callback_data="fsth:cur")
    else:
        b.button(text="🗂 Barcha davr", callback_data="fsth:all")
    if with_search:
        b.button(text=FINE_DIGEST_BTN, callback_data="fdl:cur:0")
        b.button(text="🔍 Xodim bo'yicha qidirish", callback_data="fcpeople")
    b.adjust(1)
    return b.as_markup()


def fines_status_list_kb(fines, status, scope, page, has_next):
    b = InlineKeyboardBuilder()
    for f in fines:
        name = f.get("employee_name") or "-"
        b.button(
            text=f"#{f['id']} · {name} · {f.get('amount') or '-'}",
            callback_data=f"fsv:{f['id']}",
        )
    nav = []
    if page > 0:
        b.button(text="⬅️ Oldingi", callback_data=f"fst:{status}:{scope}:{page - 1}")
        nav.append(1)
    if has_next:
        b.button(text="Keyingi ➡️", callback_data=f"fst:{status}:{scope}:{page + 1}")
        nav.append(1)
    b.button(text="🔙 Jarimalar holati", callback_data=f"fsth:{scope}")
    rows = [1] * len(fines)
    if nav:
        rows.append(len(nav))
    rows.append(1)
    b.adjust(*rows)
    return b.as_markup()


# ================= IT XODIM PANELI =================
# Ishga olingan / bo'shatilgan xodimni dasturlarga kiritish — ✅ belgilanadi
IT_EVENTS_BTN = "✅ Ishga olindi / bo'shatildi"


def it_menu():
    b = ReplyKeyboardBuilder()
    b.button(text=IT_EVENTS_BTN)
    b.button(text="📊 Oylik hisobot (14-sana)")
    b.button(text="👥 Xodimlar")
    b.button(text="✏️ Ism o'zgartirishlar")
    b.button(text="🏠 Asosiy menyu")
    b.adjust(1, 1, 2, 1)
    return b.as_markup(resize_keyboard=True)


def it_employee_branch_kb(branches):
    """IT panel — «Xodimlar» bosilganda filiallar ro'yxati."""
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"itempbr:{br['id']}")
    b.button(text="➖ Filialsiz xodimlar", callback_data="itempbr:0")
    b.adjust(2)
    return b.as_markup()


def it_employee_kb(user_id):
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Ismini o'zgartirish", callback_data=f"itren:{user_id}")
    b.button(text="🔄 Filialga ko'chirish", callback_data=f"itmove:{user_id}")
    b.adjust(1)
    return b.as_markup()


def it_branch_pick_kb(branches, user_id):
    b = InlineKeyboardBuilder()
    for br in branches:
        b.button(text=f"🏢 {br['name']}", callback_data=f"itmovebr:{user_id}:{br['id']}")
    b.adjust(2)
    return b.as_markup()


# ================= AVANS (oldindan to'lov) =================
def advance_yes_no_kb(period, yes_label=None, no_label=None):
    b = InlineKeyboardBuilder()
    b.button(text=yes_label or "✅ Ha", callback_data=f"avns_yes:{period}")
    b.button(text=no_label or "❌ Yo'q", callback_data=f"avns_no:{period}")
    if MINIAPP_URL:   # ilovada bir ekranda: miqdor + saqlangan karta + tasdiq
        from aiogram.types import WebAppInfo
        sep = "&" if "?" in MINIAPP_URL else "?"
        b.button(text="📱 Ilovada javob berish",
                 web_app=WebAppInfo(url=f"{MINIAPP_URL}{sep}go=employee/advance"))
        b.adjust(2, 1)
    else:
        b.adjust(2)
    return b.as_markup()


def advance_restart_confirm_kb():
    """«Avans so'rovini boshidan yuborish» — tasdiqlash/bekor qilish."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, boshidan boshlansin", callback_data="avrestart:yes")
    b.button(text="❌ Yo'q, bekor qilish", callback_data="avrestart:no")
    b.adjust(1)
    return b.as_markup()


def _fmt_amount(value):
    """123456 -> '123 456' (minglar probel bilan)."""
    return f"{int(value):,}".replace(",", " ")


def advance_amount_kb(options):
    """Avans miqdori tugmalari.

    options — [amount, ...] yoki eski [(amount, percent), ...] ko'rinishida.
    """
    b = InlineKeyboardBuilder()
    for item in options:
        amount = item[0] if isinstance(item, (list, tuple)) else item
        b.button(
            text=f"💵 {_fmt_amount(amount)} so'm",
            callback_data=f"avns_amt:{int(amount)}",
        )
    # «Boshqa» — xodim o'zi summa yozadi (oylik miqdoridan oshmasligi tekshiriladi)
    b.button(text="✏️ Boshqa (o'zim yozaman)", callback_data="avns_amt_other")
    b.adjust(1)
    return b.as_markup()


def advance_confirm_kb():
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data="avns_confirm")
    b.button(text="✏️ Tahrirlash", callback_data="avns_edit")
    b.adjust(2)
    return b.as_markup()


def advance_send_acc_kb(period):
    b = InlineKeyboardBuilder()
    b.button(text="📤 Moliya bo'limiga yuborish", callback_data=f"avns_send:{period}")
    return b.as_markup()


def advance_settings_kb(prompt_day, pay_day, enabled=True, amounts_count=None,
                        summasiz=True):
    b = InlineKeyboardBuilder()
    if enabled:
        b.button(text="💵 Avans so'rovi: 🟢 YOQILGAN", callback_data="avset:toggle")
    else:
        b.button(text="💵 Avans so'rovi: 🔴 O'CHIQ", callback_data="avset:toggle")
    if summasiz:
        b.button(text="💰 Summa so'rash: 🔴 O'CHIQ", callback_data="avset:summasiz")
    else:
        b.button(text="💰 Summa so'rash: 🟢 YOQILGAN", callback_data="avset:summasiz")
    b.button(
        text=f"📨 So'rov yuboriladigan kun: {prompt_day}-sana",
        callback_data="avset:promptday",
    )
    b.button(
        text=f"💳 To'lov sanasi: {pay_day}-sana",
        callback_data="avset:payday",
    )
    if not summasiz:
        suffix = f": {amounts_count} ta" if amounts_count is not None else ""
        b.button(text=f"💵 Avans miqdorlari{suffix}", callback_data="avset:amounts")
    b.button(text="✍️ So'rov matnini o'zgartirish", callback_data="avset:text")
    b.button(text="🔘 Tugma matnlari (Ha / Yo'q)", callback_data="avset:labels")
    b.adjust(1)
    return b.as_markup()


def advance_text_settings_kb(is_custom):
    """Avans so'rovi matnini tahrirlash menyusi."""
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Matnni o'zgartirish", callback_data="avset:textedit")
    if is_custom:
        b.button(text="↩️ Standart matnga qaytarish", callback_data="avset:textreset")
    b.button(text="⬅️ Ortga", callback_data="avset:back")
    b.adjust(1)
    return b.as_markup()


def advance_labels_settings_kb():
    """«Ha» / «Yo'q» tugma matnlarini tahrirlash menyusi."""
    b = InlineKeyboardBuilder()
    b.button(text="✏️ «Ha» tugmasi matni", callback_data="avset:yeslabel")
    b.button(text="✏️ «Yo'q» tugmasi matni", callback_data="avset:nolabel")
    b.button(text="↩️ Standart tugma matnlari", callback_data="avset:labelsreset")
    b.button(text="⬅️ Ortga", callback_data="avset:back")
    b.adjust(1)
    return b.as_markup()


def advance_amount_settings_kb(amounts):
    b = InlineKeyboardBuilder()
    b.button(text="➕ Miqdor qo'shish", callback_data="avset:amtadd")
    for amount in amounts:
        b.button(
            text=f"✏️ {_fmt_amount(amount)} so'm",
            callback_data=f"avset:amtedit:{int(amount)}",
        )
        b.button(text="🗑", callback_data=f"avset:amtdel:{int(amount)}")
    b.button(text="⬅️ Ortga", callback_data="avset:back")
    b.adjust(1, 2)
    return b.as_markup()


# ================= DAM OLISH KUNINI ALMASHTIRISH =================
WEEK_DAYS = [
    "Dushanba", "Seshanba", "Chorshanba", "Payshanba",
    "Juma", "Shanba", "Yakshanba",
]


def dayoff_day_kb():
    b = ReplyKeyboardBuilder()
    for day in WEEK_DAYS:
        b.button(text=day)
    b.button(text=CANCEL_BTN)
    b.adjust(2)
    return b.as_markup(resize_keyboard=True, one_time_keyboard=True)


def dayoff_actions_kb(rid):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"doacc:{rid}")
    b.button(text="❌ Rad etish", callback_data=f"dorej:{rid}")
    b.adjust(2)
    return b.as_markup()


def dayoff_list_kb(reqs, prefix="doview"):
    b = InlineKeyboardBuilder()
    for r in reqs:
        b.button(
            text=f"#{r['id']} · {r.get('full_name') or '-'} · {r.get('from_day')}→{r.get('to_day')} · {request_status_label(r.get('status'))}",
            callback_data=f"{prefix}:{r['id']}",
        )
    b.adjust(1)
    return b.as_markup()


def dayoff_edit_actions_kb(rid):
    """Tasdiqlangan dam olish so'rovi tagida — dam kunini o'zgartirish."""
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Dam kunini o'zgartirish", callback_data=f"doedit:{rid}")
    b.adjust(1)
    return b.as_markup()


def dayoff_edit_days_kb(rid):
    """Ishga qaytarish / yangi dam olish kunini tanlash (inline)."""
    b = InlineKeyboardBuilder()
    for i, day in enumerate(WEEK_DAYS):
        b.button(text=day, callback_data=f"doeday:{rid}:{i}")
    b.button(text="⬅️ Orqaga", callback_data=f"doview:{rid}")
    b.adjust(2)
    return b.as_markup()


# ---------------- KUNLIK DAM OLISH REJASI (17:00 tasdiq) ----------------
def dayoff_plan_confirm_kb(plan_id):
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"dopl_ok:{plan_id}")
    b.button(text="✏️ Tahrirlash", callback_data=f"dopl_edit:{plan_id}")
    b.adjust(2)
    return b.as_markup()


def dayoff_plan_edit_again_kb(plan_id):
    """Tasdiqdan keyin ham xatoni tuzatish uchun (08:30 hisobotgacha)."""
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Tahrirlash", callback_data=f"dopl_edit:{plan_id}")
    b.adjust(1)
    return b.as_markup()


def dayoff_plan_edit_kb(plan_id, items):
    """Har bir xodim uchun holat tugmasi. Bosilsa 🟢 keladi ⇄ 🔴 kelmaydi almashadi.
    So'rovning o'zida ko'rsatiladi — alohida «Tahrirlash» rejimi kerak emas."""
    b = InlineKeyboardBuilder()
    for it in items:
        if it.get("day_status") == "work":
            label = f"🟢 {it.get('full_name') or '-'} · KELADI ⇄"
        else:
            label = f"🔴 {it.get('full_name') or '-'} · DAM OLADI ⇄"
        b.button(text=label, callback_data=f"dopl_tog:{it['id']}")
    b.button(text="✅ Tasdiqlash", callback_data=f"dopl_ok:{plan_id}")
    b.adjust(1)
    return b.as_markup()


def dayoff_plan_override_confirm_kb(plan_id):
    """Doimiy jadvaldan farq qiladigan holatlar uchun ikkinchi tasdiq."""
    b = InlineKeyboardBuilder()
    b.button(text="✅ Ha, o'zgarishlar to'g'ri", callback_data=f"dopl_force:{plan_id}")
    b.button(text="✏️ Yo'q, tekshiraman", callback_data=f"dopl_edit:{plan_id}")
    b.adjust(1)
    return b.as_markup()


def dayoff_plan_branch_pick_kb(plans):
    """HR/Admin uchun — qaysi filial rejasini tahrirlashni tanlash."""
    b = InlineKeyboardBuilder()
    for p in plans:
        st = "✅" if p.get("status") == "confirmed" else "⏳"
        label = f"{st} {p.get('branch_name') or 'Filialsiz'}"
        d = (p.get("plan_date") or "")[5:]  # MM-DD (bugun/ertaga farqlanishi uchun)
        if d:
            label += f" · {d}"
        b.button(text=label, callback_data=f"dopl_edit:{p['id']}")
    b.adjust(1)
    return b.as_markup()


# ---------------- HR: FILIALLAR KUNLIK TASDIG'I (✅ / ❌) ----------------
def dayoff_status_list_kb(rows, date_iso, other_date=None, other_label=None):
    """Filiallar ro'yxati: ✅ tasdiqlagan / ❌ tasdiqlamagan / ⚪ reja yo'q.

    rows: [{"label": str, "cb": str}]"""
    b = InlineKeyboardBuilder()
    for r in rows:
        b.button(text=r["label"], callback_data=r["cb"])
    b.button(text="🔄 Yangilash", callback_data=f"dolst:{date_iso}")
    if other_date:
        b.button(text=other_label or other_date, callback_data=f"dolst:{other_date}")
    b.adjust(*([1] * len(rows)), 2 if other_date else 1)
    return b.as_markup()


def dayoff_status_confirmed_kb(plan_id, date_iso):
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Tahrirlash", callback_data=f"dopl_edit:{plan_id}")
    b.button(text="⬅️ Filiallar", callback_data=f"dolst:{date_iso}")
    b.adjust(1)
    return b.as_markup()


def dayoff_status_pending_kb(plan_id, date_iso, has_manager=True):
    b = InlineKeyboardBuilder()
    if has_manager:
        b.button(text="✉️ Filial rahbariga xabar yuborish", callback_data=f"dolmsg:{plan_id}")
        b.button(text="🔔 Tasdiqlash so'rovini qayta yuborish", callback_data=f"dolrem:{plan_id}")
    b.button(text="✏️ O'zim tahrirlab tasdiqlayman", callback_data=f"dopl_edit:{plan_id}")
    b.button(text="⬅️ Filiallar", callback_data=f"dolst:{date_iso}")
    b.adjust(1)
    return b.as_markup()


def dayoff_nudge_cancel_kb():
    b = InlineKeyboardBuilder()
    b.button(text="❌ Bekor qilish", callback_data="dolcancel")
    return b.as_markup()


def dayoff_nudge_confirm_kb():
    b = InlineKeyboardBuilder()
    b.button(text="📤 Yuborish", callback_data="dolsend")
    b.button(text="✏️ Qayta yozish", callback_data="dolretype")
    b.button(text="❌ Bekor qilish", callback_data="dolcancel")
    b.adjust(1, 2)
    return b.as_markup()


def dayoff_nudge_manager_kb(plan_id):
    """Rahbarga borgan HR xabari ostida: rejani ochish + HR ga javob."""
    b = InlineKeyboardBuilder()
    b.button(text="🛌 Rejani ochib tasdiqlash", callback_data=f"dopl_edit:{plan_id}")
    b.button(text="✍️ HR ga javob yozish", callback_data="dolreply")
    b.adjust(1)
    return b.as_markup()
