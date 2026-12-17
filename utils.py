"""Yordamchi funksiyalar: obuna tekshirish, matn formatlash."""
import html
import re
from math import radians, sin, cos, asin, sqrt
from difflib import SequenceMatcher
from datetime import datetime, timedelta, date, timezone

from aiogram import Bot
from database import queries as q
from database.db import (
    application_status_label, branch_short, request_status_label,
)


def _fmt_sum(v):
    """12345 -> '12 345 so'm' (xarajatlar uchun)."""
    try:
        return f"{int(v):,}".replace(",", " ") + " so'm"
    except (TypeError, ValueError):
        return "-"


# O'zbekiston vaqti — UTC+5, yozgi/qishki almashuvsiz (doimiy).
TASHKENT_OFFSET = timedelta(hours=5)


def now_tk():
    """Hozirgi Toshkent vaqti (naive datetime). Server vaqt mintaqasiga bog'liq emas."""
    return datetime.now(timezone.utc).replace(tzinfo=None) + TASHKENT_OFFSET


def now_tk_hm():
    """Hozirgi Toshkent vaqti 'HH:MM' ko'rinishida."""
    return now_tk().strftime("%H:%M")


def fmt_date(value):
    """Sanani foydalanuvchiga 'kun.oy.yil' (DD.MM.YYYY) ko'rinishida chizadi.

    Baza ichida sanalar 'YYYY-MM-DD' saqlanadi; bu funksiya faqat ko'rsatish
    uchun. Vaqt qismi bo'lsa (YYYY-MM-DD HH:MM) — u ham saqlanadi.
    None yoki notanish format o'zgarishsiz qaytadi."""
    if not value:
        return value or "-"
    s = str(value).strip()
    # Vaqt qismini ajratib olamiz (bo'lsa)
    datepart, sep, rest = s.partition(" ")
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", datepart)
    if not m:
        return s
    y, mo, d = m.groups()
    out = f"{d}.{mo}.{y}"
    return f"{out} {rest}" if sep and rest else out


# ---------------- TELEFON RAQAM ----------------
# Majburiy format: +998 va 9 ta raqam, orada bo'sh joysiz, faqat BITTA raqam.
PHONE_RE = re.compile(r"^\+998\d{9}$")
PHONE_HINT = (
    "📱 Telefon raqamni <b>+998</b> bilan, bo'sh joysiz va bitta raqam qilib yozing.\n"
    "Misol: <code>+998932303410</code>"
)


def normalize_phone(text):
    """Qo'lda yozilgan raqamni tekshiradi (QAT'IY).

    Faqat `+998XXXXXXXXX` ko'rinishi — orada bo'sh joy yo'q, bitta raqam.
    To'g'ri bo'lsa o'zini, aks holda None qaytaradi."""
    t = (text or "").strip()
    return t if PHONE_RE.match(t) else None


def phone_from_contact(number):
    """Telegram contact raqamini `+998XXXXXXXXX` ko'rinishiga keltiradi.

    Contact raqamini foydalanuvchi yozmaydi — Telegram beradi, shuning uchun
    formatlashga yo'l qo'yiladi. O'zbek raqami bo'lmasa None."""
    digits = "".join(c for c in str(number or "") if c.isdigit())
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    return None


def parse_money(text):
    """Matndan pul miqdorini ajratib oladi: «4 000 000 so'm» -> 4000000.

    Oylik bazada erkin matn sifatida saqlanadi, shuning uchun faqat raqamlar
    olinadi. Raqam topilmasa None qaytadi."""
    digits = "".join(c for c in str(text or "") if c.isdigit())
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def fmt_money(amount):
    """4000000 -> «4 000 000 so'm» (uch xonalik ajratgich bilan)."""
    if amount is None:
        return "-"
    return f"{int(amount):,}".replace(",", " ") + " so'm"


def fmt_duration(seconds):
    """Sekundlarni 'X soat Y daqiqa' ko'rinishiga o'giradi."""
    seconds = int(seconds or 0)
    h, m = seconds // 3600, (seconds % 3600) // 60
    if h and m:
        return f"{h} soat {m} daqiqa"
    if h:
        return f"{h} soat"
    return f"{m} daqiqa"


def haversine_m(lat1, lon1, lat2, lon2):
    """Ikki koordinata orasidagi masofani metrda qaytaradi."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    r = 6371000  # Yer radiusi (metr)
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return int(2 * r * asin(sqrt(a)))


DEFAULT_WELCOME = (
    "🌿 <b>Assalomu alaykum!</b>\n\n"
    "Bu — <b>Gulnora Farm</b> botiga xush kelibsiz.\n"
    "Bu yerda siz bo'sh ish o'rniga <b>ariza topshirishingiz</b> yoki "
    "<b>Gulnora Farm hodimi</b> sifatida ro'yxatdan o'tishingiz mumkin.\n\n"
    "Quyidagi tugmalardan birini tanlang 👇"
)


# Admin «🔄 Ma'lumotlarni yangilash» ni ishga tushirganda xodimlarga boradigan xabar
PROFILE_UPDATE_NOTICE = (
    "🔄 <b>Ma'lumotlaringizni yangilang</b>\n\n"
    "Hurmatli xodim! Biz sizning ma'lumotlaringiz eskirganini sezib qoldik.\n"
    "Iltimos, ma'lumotlaringizni yangilang — savollarga boshidan javob berasiz, "
    "bu bir necha daqiqa vaqt oladi.\n\n"
    "⚠️ Ma'lumotlaringizni yangilamaguningizcha botning boshqa bo'limlaridan "
    "foydalana olmaysiz.\n\n"
    "Quyidagi «🔄 Yangilash» tugmasini bosing 👇"
)


async def get_welcome_text():
    text = await q.get_setting("welcome_text")
    return text if text else DEFAULT_WELCOME


async def check_subscription(bot: Bot, tg_id: int):
    """Foydalanuvchi barcha faol kanallarga obuna bo'lganmi?
    Obuna bo'lmagan kanallar ro'yxatini qaytaradi (bo'sh bo'lsa - hammasi ok)."""
    # Admin majburiy obunani o'chirib qo'ygan bo'lsa - tekshirmaymiz
    if (await q.get_setting("require_subscription", "1")) == "0":
        return []
    channels = await q.list_channels(active_only=True)
    if not channels:
        return []
    not_joined = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch["chat_id"], tg_id)
            if member.status in ("left", "kicked"):
                not_joined.append(ch)
        except Exception:
            # Bot kanalda admin bo'lmasa yoki chat_id noto'g'ri bo'lsa - o'tkazib yuboramiz
            # (aks holda foydalanuvchi qamalib qoladi)
            continue
    return not_joined


def vacancy_text(v):
    parts = [f"💼 <b>{v['title']}</b>"]
    if v.get("branch_name"):
        parts.append(f"🏢 Filial: {v['branch_name']}")
    if v.get("job_type"):
        parts.append(f"📋 Ish turi: {v['job_type']}")
    if v.get("shift"):
        parts.append(f"🕐 Smena: {v['shift']}")
    if v.get("work_time"):
        parts.append(f"⏰ Ish vaqti: {v['work_time']}")
    if v.get("salary"):
        parts.append(f"💰 Oylik: {v['salary']}")
    if v.get("requirements"):
        parts.append(f"\n📌 <b>Talablar:</b>\n{v['requirements']}")
    if v.get("responsibilities"):
        parts.append(f"\n🎯 <b>Mas'uliyatlar:</b>\n{v['responsibilities']}")
    if v.get("conditions"):
        parts.append(f"\n🏷 <b>Ish sharoiti:</b>\n{v['conditions']}")
    status = "🟢 Faol" if v.get("is_active") else "🔴 Nofaol"
    parts.append(f"\nHolati: {status}")
    return "\n".join(parts)


def esc(value):
    """Foydalanuvchi yozgan matnni HTML xabar uchun xavfsiz qiladi.

    Bot HTML rejimida ishlaydi: ism/manzil/sababda «<», «>» yoki «&» bo'lsa,
    Telegram butun xabarni rad etardi (anketa tasdig'i chiqmay qolardi)."""
    return html.escape(str(value), quote=False)


def _v(a, key):
    value = a.get(key)
    return esc(value) if value else "-"


def uniform_label(status):
    return {
        "yes": "✅ Bor",
        "no": "❌ Yo'q",
        "unknown": "➖ Noma'lum",
        None: "➖ Noma'lum",
    }.get(status, status or "➖ Noma'lum")


def is_pharmacist_like(data):
    """Forma (uniform) faqat farmatsevtlarga tegishli. Xodim/ariza/registratsiya
    ma'lumotidan farmatsevtligini aniqlaydi (rol yoki lavozim nomi bo'yicha)."""
    from database.db import ROLE_PHARMACIST
    role = (data.get("role") or "").strip().lower()
    if role == ROLE_PHARMACIST:
        return True
    pos = (data.get("position") or "").lower()
    return "farm" in pos


def computer_level_label(a):
    """Kompyuter savodxonligi. Eski arizalarda Word/Excel alohida yozilgan —
    ular ham ko'rinsin (yangi ustun bo'sh bo'lsa)."""
    level = a.get("computer_level")
    if level:
        return level
    old = [x for x in (a.get("word_level"), a.get("excel_level")) if x]
    return " · ".join(old) if old else "-"


def application_text(a, full=False):
    status = application_status_label(a)
    parts = [
        f"📄 <b>Ariza #{a['id']}</b>  |  {status}",
        "━━━━━━━━━━━━",
        f"👤 Ism: {_v(a, 'full_name')}",
        f"💼 Lavozim: {_v(a, 'vacancy_title')}",
        f"🏢 Filial: {branch_short(_v(a, 'branch_name'))}",
        f"📱 Telefon: {_v(a, 'phone')}",
    ]
    if full:
        parts += [
            "\n<b>Shaxsiy ma'lumotlar</b>",
            f"📅 Tug'ilgan sana: {_v(a, 'birth_date')}",
            f"🌆 Shahar/viloyat: {_v(a, 'city')}",
            f"📍 Tuman: {_v(a, 'district')}",
            f"📍 Manzil: {_v(a, 'address')}",
            "\n<b>Ish bo'yicha</b>",
            f"🧩 Lavozim savoli: {_v(a, 'position_extra')}",
            f"🕒 Smena: {_v(a, 'shift')}",
            f"🎓 Ma'lumoti: {_v(a, 'education')}",
            f"💼 Umumiy tajriba: {_v(a, 'exp_years')}",
            f"🏢 Oldingi ish joyida: {_v(a, 'prev_years')}",
            "\n<b>Qo'shimcha</b>",
            f"⚖️ Sudlanganligi: {_v(a, 'criminal')}",
            f"👨‍👩‍👧 Oilaviy holati: {_v(a, 'marital')}",
            f"👶 Farzandlari: {_v(a, 'children')}",
            f"💰 Oldingi maosh: {_v(a, 'prev_salary')}",
            f"💻 Kompyuter savodxonligi: {computer_level_label(a)}",
            f"🌍 Tillar: {_v(a, 'languages')}",
            f"📅 Ishlash niyati: {_v(a, 'work_intent')}",
            f"✍️ Sababi: {_v(a, 'reason')}",
        ]
        if a.get("hr_comment"):
            is_rejected = (a.get("status") == "rejected")
            heading = "❌ <b>Rad etish javobi</b>" if is_rejected else "🗒 <b>HR izohi</b>"
            why = (f"📌 Sabab: {esc(a['reject_reason'])}\n"
                   if is_rejected and a.get("reject_reason") else "")
            parts.append(f"\n━━━━━━━━━━━━\n{heading}\n{why}{esc(a['hr_comment'])}")
    parts.append(f"\n🗓 Yuborilgan: {_v(a, 'created_at')}")
    return "\n".join(parts)


# Arizada MAJBURIY to'ldirilishi shart bo'lgan maydonlar.
# (FSM kaliti, tahrirlash kaliti, ko'rsatiladigan nomi)
# Faqat rezyume ixtiyoriy — qolgan hamma savolga javob berilishi shart.
APPLICATION_REQUIRED = [
    ("full_name", "full_name", "👤 Ism-sharif"),
    ("birth_date", "birth_date", "📅 Tug'ilgan sana"),
    ("gender", "gender", "🚻 Jinsi"),
    ("city", "city", "🌆 Shahar/viloyat"),
    ("district", "district", "📍 Tuman"),
    ("address", "address", "🏠 Aniq manzil"),
    ("_branch_id", "branch", "🏢 Filial"),
    ("position", "position", "💼 Lavozim"),
    ("position_extra", "position_extra", "🧩 Lavozim savoli"),
    ("shift", "shift", "🕒 Smena"),
    ("education", "education", "🎓 Ma'lumot"),
    ("exp_years", "exp_years", "💼 Umumiy tajriba"),
    ("prev_years", "prev_years", "🏢 Oldingi ish joyida"),
    ("criminal", "criminal", "⚖️ Sudlanganligi"),
    ("marital", "marital", "👨‍👩‍👧 Oilaviy holati"),
    ("children", "children", "👶 Farzandlari"),
    ("prev_salary", "prev_salary", "💰 Oldingi maosh"),
    ("computer_level", "computer_level", "💻 Kompyuter savodxonligi"),
    ("languages", "languages", "🌍 Tillar"),
    ("work_intent", "work_intent", "📅 Ishlash niyati"),
    ("reason", "reason", "✍️ Sababi"),
    ("phone", "phone", "📱 Telefon"),
    ("photo_file_id", "photo", "📸 Rasm (oxirgi 10 kun)"),
]


def missing_application_fields(d):
    """Arizada to'ldirilmagan majburiy maydonlar: [(tahrir_kaliti, nomi), ...]."""
    missing = []
    for key, edit_key, label in APPLICATION_REQUIRED:
        value = d.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append((edit_key, label))
    return missing


def application_summary(d):
    """FSM data asosida yakuniy tasdiqlash matni.

    To'ldirilmagan majburiy maydonlar ⚠️ bilan belgilanadi va oxirida
    ro'yxat qilib ko'rsatiladi — nomzod tasdiqlashdan oldin tuzatsin."""
    NOT_SET = "⚠️ <b>to'ldirilmagan</b>"

    def g(k):
        value = d.get(k)
        if value is None or (isinstance(value, str) and not value.strip()):
            return NOT_SET
        return esc(value)

    # Filial faqat haqiqiy filialga bog'langan bo'lsa to'ldirilgan hisoblanadi
    branch_val = esc(d.get("branch") or "-") if d.get("_branch_id") else NOT_SET
    missing = missing_application_fields(d)

    text = (
        "📋 <b>Arizangizni tekshiring:</b>\n\n"
        f"👤 Ism: {g('full_name')}\n"
        f"📅 Tug'ilgan sana: {g('birth_date')}\n"
        f"🚻 Jinsi: {gender_label(d.get('gender')) or NOT_SET}\n"
        f"🌆 Shahar/viloyat: {g('city')}\n"
        f"📍 Tuman: {g('district')}\n"
        f"🏠 Aniq manzil: {g('address')}\n"
        f"🏢 Filial: {branch_val}\n"
        f"💼 Lavozim: {g('position')}\n"
        f"🧩 Lavozim savoli: {g('position_extra')}\n"
        f"🕒 Smena: {g('shift')}\n"
        f"🎓 Ma'lumoti: {g('education')}\n"
        f"💼 Umumiy tajriba: {g('exp_years')}\n"
        f"🏢 Oldingi ish joyida: {g('prev_years')}\n"
        f"⚖️ Sudlanganligi: {g('criminal')}\n"
        f"👨‍👩‍👧 Oilaviy holati: {g('marital')}\n"
        f"👶 Farzandlari: {g('children')}\n"
        f"💰 Oldingi maosh: {g('prev_salary')}\n"
        f"💻 Kompyuter savodxonligi: {g('computer_level')}\n"
        f"🌍 Tillar: {g('languages')}\n"
        f"📅 Ishlash niyati: {g('work_intent')}\n"
        f"✍️ Sababi: {g('reason')}\n"
        f"📱 Telefon: {g('phone')}\n"
        f"📸 Rasm (oxirgi 10 kun): "
        f"{'✅ biriktirilgan' if d.get('photo_file_id') else '⚠️ <b>yuborilmagan</b>'}\n"
        f"📄 Rezyume: "
        f"{'✅ biriktirilgan' if d.get('resume_file_id') else '— yo`q (ixtiyoriy)'}"
    )
    if missing:
        text += (
            "\n\n⚠️ <b>Quyidagilar to'ldirilmagan:</b>\n"
            + "\n".join(f"  • {label}" for _, label in missing)
            + "\n\n«✏️ Tahrirlash» tugmasi orqali to'ldiring — "
            "aks holda ariza yuborilmaydi."
        )
    return text


def employee_profile_text(profile):
    from database.db import EMP_STATUS_LABELS, ES_REGULAR
    parts = [
        f"👤 <b>{_v(profile, 'full_name')}</b>",
        "━━━━━━━━━━━━",
        f"💼 Lavozim: {_v(profile, 'position')}",
        f"🏢 Filial: {_v(profile, 'branch_name')}",
        f"📱 Telefon: {_v(profile, 'phone')}",
    ]
    if profile.get("parent_phone"):
        parts.append(f"👪 Ota/ona telefoni: {profile['parent_phone']}")
    username = profile.get("username")
    if username:
        parts.append(f"🔗 Username: @{username}")
    status = profile.get("emp_status") or ES_REGULAR
    if status and status != ES_REGULAR:
        parts.append(f"🏷 Maqom: {EMP_STATUS_LABELS.get(status, status)}")
    if profile.get("birth_date"):
        parts.append(f"📅 Tug'ilgan sana: {profile['birth_date']}")
    if profile.get("address"):
        parts.append(f"📍 Manzil: {profile['address']}")
    if profile.get("work_hours"):
        parts.append(f"🕒 Ish vaqti: {profile['work_hours']}")
    if profile.get("shift"):
        parts.append(f"🔁 Smena: {profile['shift']}")
    if profile.get("rest_day"):
        parts.append(f"🛌 Dam olish kuni: {profile['rest_day']}")
    # Forma faqat farmatsevtlar uchun ko'rsatiladi
    if is_pharmacist_like(profile):
        parts.append(f"👕 Forma: {uniform_label(profile.get('uniform_status'))}")
    if profile.get("education"):
        parts.append(f"🎓 Ma'lumoti: {profile['education']}")
    docs = []
    if profile.get("passport_front") or profile.get("passport_back"):
        docs.append("🪪 pasport/ID")
    if profile.get("diploma_file"):
        docs.append("🎓 diplom")
    if docs:
        parts.append("📎 Hujjatlar: " + ", ".join(docs) + " (🪪 tugma orqali)")
    parts.append(f"💰 Oylik: {_v(profile, 'monthly_salary')}")
    if profile.get("since"):
        parts.append(f"⏳ Gulnora Farmda: {profile['since']}")
    if profile.get("extra_info"):
        parts.append(f"🧩 Qo'shimcha: {profile['extra_info']}")
    return "\n".join(parts)


async def send_employee_profile(target, profile, reply_markup=None, prefix="",
                                suffix=""):
    """Xodim profilini RASM bilan yuboradi (rasm bo'lsa — caption ichida matn).

    `target` — Message yoki bot.send_* chaqirilishi mumkin bo'lgan obyekt
    (Message.answer ishlatiladi). Rasm yo'q bo'lsa oddiy matn ketadi."""
    text = employee_profile_text(profile)
    if prefix:
        text = f"{prefix}\n\n{text}"
    if suffix:
        text = f"{text}{suffix}"
    file_id = profile.get("photo_file_id")
    if file_id:
        # Telegram caption chegarasi — matn uzun bo'lsa qisqartiramiz
        caption = _fit_caption(text)
        try:
            msg = await target.answer_photo(
                file_id, caption=caption, reply_markup=reply_markup
            )
            # Caption qisqartirilgan bo'lsa — to'liq matnni ortidan yuboramiz
            if caption != text:
                await target.answer(text)
            return msg
        except Exception:
            pass  # file_id eskirgan — matn bilan davom etamiz
    return await target.answer(text, reply_markup=reply_markup)


def staff_reg_text(reg):
    """Gulnora Farm hodimi self-registratsiyasi matni (HR uchun)."""
    parts = [
        f"🧾 <b>Xodim so'rovi #{reg['id']}</b>  |  {request_status_label(reg.get('status'))}",
        "━━━━━━━━━━━━",
        f"👤 Ism-familiya: {_v(reg, 'full_name')}",
        f"📅 Tug'ilgan sana: {_v(reg, 'birth_date')}",
        f"📱 Telefon: {_v(reg, 'phone')}",
        f"👪 Ota/ona telefoni: {_v(reg, 'parent_phone')}",
        f"💼 Lavozim: {_v(reg, 'position')}",
        f"📍 Manzil: {_v(reg, 'address')}",
        f"🏢 Filial: {_v(reg, 'branch_name')}",
        f"🕒 Ish vaqti: {_v(reg, 'work_hours')}",
        f"💰 Oylik: {_v(reg, 'salary')}",
        f"🛌 Dam olish kuni: {_v(reg, 'rest_day')}",
    ]
    # Forma faqat farmatsevtlar uchun
    if is_pharmacist_like(reg):
        parts.append(f"👕 Forma: {uniform_label(reg.get('uniform_status'))}")
    parts.append(f"🎓 Ma'lumoti: {_v(reg, 'education')}")
    docs = []
    if reg.get("passport_front") or reg.get("passport_back"):
        docs.append("🪪 pasport/ID")
    if reg.get("diploma_file"):
        docs.append("🎓 diplom")
    if docs:
        parts.append("📎 Hujjatlar (maxfiy): " + ", ".join(docs))
    if reg.get("since"):
        parts.append(f"⏳ Gulnora Farmda: {reg['since']}")
    if reg.get("extra_info"):
        parts.append(f"🧩 Qo'shimcha: {reg['extra_info']}")
    if reg.get("reject_reason"):
        parts.append(f"✍️ Rad etish sababi: {reg['reject_reason']}")
    parts.append(f"\n🗓 Yuborilgan: {_v(reg, 'created_at')}")
    return "\n".join(parts)


# So'rovni kim, qanday ko'rib chiqqani — «allaqachon ko'rib chiqilgan» holatlarida
_HANDLED_VERBS = {
    "approved": "✅ Tasdiqladi",
    "accepted": "✅ Qabul qildi",
    "agreed": "✅ Tasdiqladi",
    "confirmed": "✅ Tasdiqladi",
    "rejected": "❌ Rad etdi",
    "closed": "🔒 Yopdi",
    "cancelled": "🚫 Bekor qildi",
    "waiting": "⏳ Kutuvga qo'shdi",
    "interview": "📅 Suhbatga chaqirdi",
}


def handled_by_text(status, name=None, at=None):
    """«✅ Tasdiqladi: Ali Valiyev · 2026-10-12 14:05» ko'rinishidagi qator.
    Kim ekani noma'lum bo'lsa ham holat aniq aytiladi."""
    if status == "updated":
        return "✏️ Xodimning o'zi ma'lumotlarini yangilagan"
    verb = _HANDLED_VERBS.get(status, "👤 Ko'rib chiqdi")
    who = name or "noma'lum (eski yozuv)"
    when = f" · {str(at)[:16]}" if at else ""
    return f"{verb}: <b>{who}</b>{when}"


def handled_alert_text(info):
    """Callback alert uchun qisqa matn (200 belgidan oshmasin)."""
    if not info:
        return "Bu so'rov allaqachon ko'rib chiqilgan."
    st = request_status_label(info.get("status"))
    who = info.get("handler_name")
    when = f" ({str(info['handled_at'])[:16]})" if info.get("handled_at") else ""
    if who:
        return f"Bu so'rov allaqachon ko'rib chiqilgan: {st} — {who}{when}."[:200]
    return f"Bu so'rov allaqachon ko'rib chiqilgan: {st}."[:200]


def employee_state(pres):
    """Xodim hozir ro'yxatdami — (kalit, matn).

    kalit: in_list / awaiting / no_show / dismissed / missing."""
    from database.db import EMP_STATUS_LABELS, ES_REGULAR
    pres = pres or {}
    profile = pres.get("profile")
    prob = pres.get("probation") or {}
    if profile:
        st = profile.get("emp_status") or ES_REGULAR
        tag = "" if st == ES_REGULAR else f" · {EMP_STATUS_LABELS.get(st, st)}"
        return "in_list", (
            "✅ Xodimlar ro'yxatida <b>bor</b> — "
            f"🏢 {profile.get('branch_name') or 'filialsiz'} · "
            f"💼 {profile.get('position') or '-'}{tag}"
        )
    if prob.get("status") == "awaiting":
        return "awaiting", (
            "⏳ Hali ro'yxatda <b>yo'q</b> — filial rahbari «✅ Ishga keldi» ni "
            "tasdiqlashi kutilmoqda."
        )
    if prob.get("status") == "no_show":
        return "no_show", "❌ Rahbar «Ishga kelmadi» deb belgilagan — ro'yxatda <b>yo'q</b>."
    dis = pres.get("dismissed")
    if dis:
        reason = f" · sabab: {dis['reason']}" if dis.get("reason") else ""
        return "dismissed", (
            f"🚫 Ishdan bo'shatilgan ({str(dis.get('dismissed_at') or '-')[:16]}){reason}"
        )
    return "missing", (
        "⚠️ Xodimlar ro'yxatida <b>YO'Q</b> — tasdiqlash oxiriga yetmagan. "
        "«🔄 Boshidan tasdiqlash» bilan ro'yxatga qo'shing."
    )


FINE_SOURCE_LABELS = {
    "finance": "Moliya bo'limi",
    "hr": "HR bo'limi",
    "director": "Direktor",
    "manager": "Filial rahbari",
}

FINE_STATUS_LABELS = {
    "pending": "⏳ Moliya ijrosini kutmoqda",
    "executed": "✅ Ijro etildi",
    "cancelled": "🚫 Bekor qilindi",
}


def fine_status(fine):
    """'pending' / 'executed' / 'cancelled' (eski yozuvlar uchun ham)."""
    if fine.get("cancelled") or fine.get("status") == "cancelled":
        return "cancelled"
    return "executed" if fine.get("status") == "executed" else "pending"


def fine_status_lines(fine):
    """Jarima holati qatorlari (kim, qachon, bekor qilish sababi)."""
    st = fine_status(fine)
    lines = [f"📌 Holat: <b>{FINE_STATUS_LABELS[st]}</b>"]
    if st == "executed":
        lines.append(f"   🧮 {_v(fine, 'executed_by_name')} · {_v(fine, 'executed_at')}")
    elif st == "cancelled":
        lines.append(f"   🧮 {_v(fine, 'cancelled_by_name')} · {_v(fine, 'cancelled_at')}")
        lines.append(f"   📝 Bekor qilish sababi: <i>{_v(fine, 'cancel_reason')}</i>")
    return lines


def fine_text(fine):
    who = _v(fine, "created_by_name")
    src = FINE_SOURCE_LABELS.get(fine.get("source"))
    if src:
        who += f" ({src})"
    lines = [f"💸 <b>Jarima #{fine['id']}</b>", "━━━━━━━━━━━━"]
    if fine.get("employee_name"):
        lines.append(f"👤 Xodim: <b>{esc(fine['employee_name'])}</b>")
    if fine.get("branch_name"):
        lines.append(f"🏢 Filial: {esc(fine['branch_name'])}")
    lines += [
        f"💰 Summa: <b>{_v(fine, 'amount')}</b>",
        f"✍️ Sabab: {_v(fine, 'reason')}",
        f"🧑‍💼 Yozgan: {who}",
        f"🕐 Sana: {_v(fine, 'created_at')}",
    ]
    lines += fine_status_lines(fine)
    return "\n".join(lines)


# ---------------- 10 KUNLIK DAVR (moliya jarimalar ro'yxati) ----------------
# Oy uchta 10 kunlikka bo'linadi: 1–10, 11–20, 21–oy oxiri.
def decade_start(d):
    """Sana qaysi 10 kunlikka tegishli — o'sha davrning birinchi kuni."""
    return d.replace(day=1 if d.day <= 10 else 11 if d.day <= 20 else 21)


def decade_end(start):
    """10 kunlikning oxirgi kuni (3-davr — oyning oxirgi kuni)."""
    from calendar import monthrange
    if start.day >= 21:
        return start.replace(day=monthrange(start.year, start.month)[1])
    return start.replace(day=start.day + 9)


def decade_prev(start):
    return decade_start(start - timedelta(days=1))


def decade_next(start):
    return decade_end(start) + timedelta(days=1)


def last_finished_decade(today):
    """Bugungi kunga qadar to'liq tugagan oxirgi 10 kunlik (boshlanish sanasi)."""
    return decade_prev(decade_start(today))


def decade_tag(start):
    """Callback uchun qisqa belgi: 2026-10-11 -> '261011'."""
    return start.strftime("%y%m%d")


def decade_from_tag(tag):
    """'261011' -> date(2026, 10, 11); noto'g'ri bo'lsa None."""
    try:
        d = datetime.strptime(tag, "%y%m%d").date()
    except (TypeError, ValueError):
        return None
    return d if d.day in (1, 11, 21) else None


def decade_label(start):
    return f"{start:%d.%m.%Y} — {decade_end(start):%d.%m.%Y}"


def short_person_name(full_name, limit=18):
    """Tugma uchun ism: qisqa bo'lsa to'liq, aks holda «Familiya I.»."""
    parts = (full_name or "").split()
    if not parts:
        return "-"
    full = " ".join(parts)
    if len(full) <= limit or len(parts) == 1:
        return full[:limit + 6]
    return f"{parts[0]} {parts[1][0].upper()}."


_BRANCH_WORD_RE = re.compile(r"\b(filiali|filial|филиали|филиал)\b", re.IGNORECASE)


def short_branch_name(name):
    """«Asaka filiali» -> «Asaka f.», «Yangi bozor filiali №2» -> «Yangi bozor f. №2»."""
    s = " ".join(str(name or "").split())
    if not s:
        return "filialsiz"
    return _BRANCH_WORD_RE.sub("f.", s)


def manager_request_text(req):
    is_vacancy = req.get("kind") == "vacancy"
    kind = "➕ Xodim kerak" if is_vacancy else "🔧 Texnik nosozlik"
    lines = [
        f"📨 <b>So'rov #{req['id']}</b>",
        "━━━━━━━━━━━━",
        kind,
        f"🏢 Filial: {_v(req, 'branch_name')}",
        f"👤 Rahbar: {_v(req, 'manager_name')}",
        f"📌 {'Lavozim' if is_vacancy else 'Mavzu'}: {_v(req, 'title')}",
    ]
    if is_vacancy:
        lines.append(f"👥 Kerakli soni: {_v(req, 'staff_count')}")
        if gender_label(req.get("gender")):
            lines.append(f"🚻 Kimlar kerak: {gender_label(req['gender'])}")
        if req.get("shift"):
            lines.append(f"🕒 Smena: {req['shift']}")
        if req.get("experience"):
            lines.append(f"📈 Tajriba: {req['experience']}")
    lines += [
        f"📝 Tafsilot: {_v(req, 'details')}",
        f"Holati: {request_status_label(req.get('status'))}",
        f"🕐 Sana: {_v(req, 'created_at')}",
    ]
    return "\n".join(lines)


TECH_STATUS_LABELS = {
    "pending_hr": "⏳ HR tasdig'i kutilmoqda",
    "assigned": "🆕 Yangi (hali qabul qilinmagan)",
    "accepted": "🤝 Qabul qilingan",
    "tomorrow": "🕗 Ertaga boshlanadi",
    "in_progress": "🔧 Bajarilmoqda",
    "done": "✅ Tugatildi (baho kutilmoqda)",
    "rated": "⭐ Yakunlandi (baholandi)",
    "cancelled": "🚫 Bekor qilingan",
    "closed": "🔒 Yopilgan",
}


def tech_status_label(status):
    return TECH_STATUS_LABELS.get(status, status or "-")


def _parse_dt(s):
    """Baza vaqt satri (YYYY-MM-DD HH:MM:SS) -> datetime yoki None."""
    if not s:
        return None
    from datetime import datetime
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(str(s)[:19], fmt)
        except (ValueError, TypeError):
            continue
    return None


def human_duration(start, end):
    """Ikki vaqt orasidagi farqni «2 kun 3 soat 15 daqiqa» ko'rinishida qaytaradi."""
    a, b = _parse_dt(start), _parse_dt(end)
    if not a or not b:
        return "-"
    secs = int((b - a).total_seconds())
    if secs < 0:
        secs = 0
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, _ = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days} kun")
    if hours:
        parts.append(f"{hours} soat")
    if mins:
        parts.append(f"{mins} daqiqa")
    if not parts:
        parts.append(f"{secs} soniya")
    return " ".join(parts)


def tech_task_text(task, for_tech=False, for_admin=False):
    """Texnik topshiriq kartochkasi matni.

    for_tech=True  — texnik xodimga ko'rsatiladigan ko'rinish (nima qilish kerak).
    for_admin=True — HR/Direktor paneli: to'liq statistika (qabul vaqti, davomiylik,
                     otziv/baho, bekor sababi)."""
    lines = [
        f"🔧 <b>Texnik topshiriq #{task['id']}</b>",
        "━━━━━━━━━━━━",
    ]
    if (task.get("priority") or "normal") == "urgent":
        lines.append("🚨 <b>SHOSHILINCH</b>")
    lines += [
        f"🏢 Filial: {_v(task, 'branch_name')}",
        f"👤 Rahbar: {_v(task, 'manager_name')}",
        f"🗂 Turi: {_v(task, 'kind')}",
    ]
    if task.get("category"):
        lines.append(f"🏷 Kategoriya: {esc(task['category'])}")
    if task.get("details"):
        lines.append(f"📝 Muammo: {esc(task['details'])}")
    lines.append(f"⏰ Muddat: {_v(task, 'deadline')}")
    # Texnik xodimga baho/holat ochib berilmaydi: «done» ham «rated» ham oddiy
    # «✅ Bajarildi» ko'rinishida bo'ladi (yulduz soni sezilmasin).
    _status = task.get("status")
    if for_tech and _status in ("done", "rated"):
        lines.append("📌 Holati: ✅ Bajarildi")
    else:
        lines.append(f"📌 Holati: {tech_status_label(_status)}")
    if task.get("tech_name") and not for_tech:
        lines.append(f"🔧 Texnik xodim: {esc(task['tech_name'])}")

    # Statistika — HR/Direktor panelida (va texnik xodimning yakunlangan ishida)
    if for_admin:
        if task.get("accepted_at"):
            lines.append(f"🤝 Qabul qilingan: {task['accepted_at']}")
        if task.get("started_at"):
            lines.append(f"▶️ Ish boshlangan: {task['started_at']}")
        if task.get("done_at"):
            lines.append(f"✅ Tugatilgan: {task['done_at']}")
            base = task.get("accepted_at") or task.get("started_at")
            if base:
                lines.append(
                    f"⏱ Bajarish davomiyligi: "
                    f"{human_duration(base, task['done_at'])}"
                )

    # Sarflangan xarajat — texnik xodimga ham, HR ga ham ko'rsatiladi
    if task.get("cost"):
        lines.append(f"💸 Xarajat: {_fmt_sum(task['cost'])}")
    if task.get("result_file_id"):
        lines.append("📸 Natija: rasm/video biriktirilgan")

    # Baho va otziv FAQAT HR/Direktor/Admin panelida ko'rinadi — texnik xodimga hech qachon
    if for_admin and task.get("rating"):
        lines.append(f"⭐ Baho (otziv): {'⭐' * int(task['rating'])} ({task['rating']}/5)")
    if for_admin and task.get("manager_review"):
        lines.append(f"💬 Rahbar otzivi: {task['manager_review']}")

    if task.get("status") == "cancelled":
        if task.get("cancel_reason"):
            lines.append(f"🚫 Bekor sababi: {task['cancel_reason']}")
        if task.get("cancelled_at"):
            lines.append(f"🕐 Bekor qilingan: {task['cancelled_at']}")

    lines.append(f"🕐 So'rov sanasi: {_v(task, 'created_at')}")
    return "\n".join(lines)


async def safe_send(bot: Bot, chat_id: int, text: str, **kwargs):
    try:
        await bot.send_message(chat_id, text, **kwargs)
        return True
    except Exception:
        return False


# ---------------- BIR NECHTA HR GA YUBORILGAN SO'ROV ----------------
# Bir so'rov barcha HR/adminlarga boradi. Kimdir birinchi bo'lib tasdiqlasa/rad
# etsa — qolganlaridagi xabar keraksiz bo'lib qoladi va ular ham bosishga urinadi.
# Shu sabab yuborilgan xabarlar bazaga yozib boriladi va so'rov ko'rib chiqilgach
# qolganlaridan avtomatik o'chiriladi.
async def broadcast_request(bot: Bot, kind, ref_id, tg_ids, text,
                            reply_markup=None, photo=None):
    """So'rov kartochkasini bir nechta xodimga yuboradi va xabar id larini yozadi.

    Yuborilgan xabarlar soni qaytadi."""
    sent = 0
    for tid in tg_ids:
        msg = None
        if photo:
            try:
                msg = await bot.send_photo(
                    tid, photo, caption=text, reply_markup=reply_markup
                )
            except Exception:
                msg = None  # file_id eskirgan / caption uzun — matn bilan urinamiz
        if msg is None:
            try:
                msg = await bot.send_message(tid, text, reply_markup=reply_markup)
            except Exception:
                continue  # bloklagan yoki botni ishga tushirmagan
        sent += 1
        try:
            await q.add_request_notice(kind, ref_id, tid, msg.message_id)
        except Exception:
            pass
    return sent


async def close_request_notices(bot: Bot, kind, ref_id, keep_chat_id=None):
    """So'rov ko'rib chiqilgach qolgan xodimlardagi xabarni o'chiradi.

    `keep_chat_id` — so'rovni ko'rib chiqqan xodim (uning xabari qoladi, unga
    handlerning o'zi natijani yozadi). O'chirib bo'lmasa (Telegram 48 soatdan
    eski xabarni o'chirtirmaydi) — hech bo'lmasa tugmalar olib tashlanadi."""
    try:
        rows = await q.pop_request_notices(kind, ref_id)
    except Exception:
        return 0
    removed = 0
    for row in rows:
        chat_id, message_id = row["chat_id"], row["message_id"]
        if keep_chat_id is not None and int(chat_id) == int(keep_chat_id):
            continue
        try:
            await bot.delete_message(chat_id, message_id)
            removed += 1
            continue
        except Exception:
            pass
        try:
            await bot.edit_message_reply_markup(
                chat_id=chat_id, message_id=message_id, reply_markup=None
            )
        except Exception:
            pass
    return removed


async def mark_request_notices_taken(bot: Bot, kind, ref_id, text, keep_chat_id=None):
    """So'rov egallangach — qolgan xodimlardagi xabarni O'CHIRMAY, «boshqa oldi»
    matniga almashtiradi (tugmalar olib tashlanadi). `keep_chat_id` — egallagan
    xodim (uning xabarini handlerning o'zi yangilaydi)."""
    try:
        rows = await q.pop_request_notices(kind, ref_id)
    except Exception:
        return 0
    changed = 0
    for row in rows:
        chat_id, message_id = row["chat_id"], row["message_id"]
        if keep_chat_id is not None and int(chat_id) == int(keep_chat_id):
            continue
        try:
            await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id)
            changed += 1
            continue
        except Exception:
            pass
        try:
            await bot.edit_message_reply_markup(
                chat_id=chat_id, message_id=message_id, reply_markup=None
            )
        except Exception:
            pass
    return changed


# ---------------- TEXNIK ISHLAR KANALIDAGI OCHIQ KARTOCHKA ----------------
# Topshiriq HR tomonidan tasdiqlanib texniklarga yuborilganda kanalga OCHIQ
# kartochka joylanadi. Kim olgani/holati keyin text-edit bilan yangilanadi.
# Rahbar baho + sharh bergach — shu kartochkaga REPLY qilib javob beriladi.
def _tech_channel_owner_line(task):
    tech_name = task.get("tech_name")
    if not tech_name:
        return "🕓 Ishni olgan: <i>hali hech kim olmagan</i>"
    prev = task.get("prev_tech_name")
    if prev:
        return f"✅ Ishni olgan: <s>{prev}</s> → <b>{tech_name}</b>"
    return f"✅ Ishni olgan: <b>{tech_name}</b>"


def _tech_channel_status_line(status):
    labels = {
        "assigned": "🆕 Kutilmoqda",
        "accepted": "🔧 Bajarilmoqda",
        "tomorrow": "🔧 Bajarilmoqda",
        "in_progress": "🔧 Bajarilmoqda",
        "done": "✅ Bajarildi (baho kutilmoqda)",
        "rated": "⭐ Yakunlandi",
        "cancelled": "🚫 Bekor qilindi",
        "closed": "🔒 Yopildi",
    }
    return f"📌 Holati: {labels.get(status, status or '-')}"


def tech_channel_text(task):
    """Kanaldagi ochiq kartochka matni (kim olgani + holati bilan)."""
    lines = [
        f"🔧 <b>Texnik ish #{task['id']}</b>",
        "━━━━━━━━━━━━",
    ]
    if (task.get("priority") or "normal") == "urgent":
        lines.append("🚨 <b>SHOSHILINCH</b>")
    lines += [
        f"🏢 Filial: {_v(task, 'branch_name')}",
        f"👤 Rahbar: {_v(task, 'manager_name')}",
        f"🗂 Turi: {_v(task, 'kind')}",
    ]
    if task.get("category"):
        lines.append(f"🏷 Kategoriya: {esc(task['category'])}")
    if task.get("details"):
        lines.append(f"📝 Muammo: {esc(task['details'])}")
    lines.append(f"⏰ Muddat: {_v(task, 'deadline')}")
    if task.get("cost"):
        lines.append(f"💸 Xarajat: {_fmt_sum(task['cost'])}")
    lines.append("━━━━━━━━━━━━")
    lines.append(_tech_channel_owner_line(task))
    lines.append(_tech_channel_status_line(task.get("status")))
    lines.append(f"🕐 So'rov sanasi: {_v(task, 'created_at')}")
    return "\n".join(lines)


async def post_open_tech_task_to_channel(bot: Bot, tid):
    """Topshiriq texniklarga yuborilganda — texnik ishlar kanaliga OCHIQ kartochka
    joylaydi (kim olgani keyin text-edit bilan yangilanadi)."""
    channel = await q.get_setting("tech_channel")
    if not channel:
        return
    task = await q.get_tech_task(tid)
    if not task:
        return
    try:
        msg = await bot.send_message(channel, tech_channel_text(task))
    except Exception:
        return
    try:
        await q.set_tech_task_channel(tid, channel, msg.message_id)
    except Exception:
        pass
    # Muammo media (rasm/video) — kartochka tagiga bir marta ko'chiramiz
    if task.get("src_chat_id") and task.get("src_message_id"):
        try:
            await bot.copy_message(
                chat_id=channel,
                from_chat_id=task["src_chat_id"],
                message_id=task["src_message_id"],
                reply_to_message_id=msg.message_id,
            )
        except Exception:
            pass


async def update_tech_channel_card(bot: Bot, tid):
    """Kanaldagi ochiq kartochkani (kim olgani / holati) yangilaydi."""
    task = await q.get_tech_task(tid)
    if not task or not task.get("channel_chat_id") or not task.get("channel_message_id"):
        return
    try:
        await bot.edit_message_text(
            tech_channel_text(task),
            chat_id=task["channel_chat_id"],
            message_id=task["channel_message_id"],
        )
    except Exception:
        pass


async def reply_tech_channel_rating(bot: Bot, tid, review=None):
    """Rahbar baho + sharh bergach — kanaldagi asl kartochkaga REPLY qilib
    baho/sharhni joylaydi (aynan shu murojaatga bog'lab)."""
    task = await q.get_tech_task(tid)
    if not task:
        return
    channel = task.get("channel_chat_id") or await q.get_setting("tech_channel")
    if not channel:
        return
    stars = int(task.get("rating") or 0)
    text = (
        "⭐ <b>Baho qo'yildi</b>\n"
        f"👷 Texnik xodim: <b>{_v(task, 'tech_name')}</b>\n"
        f"👤 Baholadi (rahbar): {_v(task, 'manager_name')}\n"
        f"⭐ Baho: {'⭐' * stars} ({stars}/5)"
    )
    if review:
        text += f"\n💬 Sharh: {review}"
    kwargs = {}
    if task.get("channel_message_id"):
        kwargs["reply_to_message_id"] = task["channel_message_id"]
    try:
        await bot.send_message(channel, text, **kwargs)
    except Exception:
        try:
            await bot.send_message(channel, text)
        except Exception:
            pass


async def send_tech_result_media(bot: Bot, chat_id, task, caption=None):
    """Texnik xodim biriktirgan yakuniy natija rasmi/videosini yuboradi."""
    fid = task.get("result_file_id")
    if not fid:
        return False
    ftype = task.get("result_file_type") or "photo"
    try:
        if ftype == "photo":
            await bot.send_photo(chat_id, fid, caption=caption)
        elif ftype == "video":
            await bot.send_video(chat_id, fid, caption=caption)
        elif ftype == "video_note":
            await bot.send_video_note(chat_id, fid)
        elif ftype == "document":
            await bot.send_document(chat_id, fid, caption=caption)
        else:
            await bot.send_photo(chat_id, fid, caption=caption)
        return True
    except Exception:
        return False


async def post_tech_result_to_channel(bot: Bot, tid):
    """Yakuniy natija rasmini texnik ishlar kanalidagi kartochkaga REPLY qilib joylaydi."""
    task = await q.get_tech_task(tid)
    if not task or not task.get("result_file_id"):
        return
    channel = task.get("channel_chat_id") or await q.get_setting("tech_channel")
    if not channel:
        return
    fid = task.get("result_file_id")
    ftype = task.get("result_file_type") or "photo"
    cap = f"📸 #{tid} — bajarilgan ish natijasi"
    kwargs = {}
    if task.get("channel_message_id"):
        kwargs["reply_to_message_id"] = task["channel_message_id"]
    try:
        if ftype == "video":
            await bot.send_video(channel, fid, caption=cap, **kwargs)
        elif ftype == "video_note":
            await bot.send_video_note(channel, fid, **kwargs)
        elif ftype == "document":
            await bot.send_document(channel, fid, caption=cap, **kwargs)
        else:
            await bot.send_photo(channel, fid, caption=cap, **kwargs)
    except Exception:
        pass


async def send_application_resume(bot: Bot, chat_id: int, app):
    """Ariza rezyume (CV/diplom) fayli bo'lsa yuboradi."""
    file_id = app.get("resume_file_id")
    if not file_id:
        return False
    caption = f"📄 Ariza #{app['id']} rezyumesi"
    try:
        if app.get("resume_type") == "photo":
            await bot.send_photo(chat_id, file_id, caption=caption)
        else:
            await bot.send_document(chat_id, file_id, caption=caption)
        return True
    except Exception:
        return False


async def send_application_photo(bot: Bot, chat_id: int, app):
    """Arizadagi oxirgi 10 kunda tushgan rasmni yuboradi (bo'lsa)."""
    file_id = app.get("photo_file_id")
    if not file_id:
        return False
    try:
        await bot.send_photo(
            chat_id, file_id, caption=f"📸 Ariza #{app['id']} — nomzod rasmi (oxirgi 10 kun)"
        )
        return True
    except Exception:
        return False


async def broadcast(bot: Bot, tg_ids, message):
    """message - kelgan Message obyekti. copy_message orqali yuboramiz."""
    ok = 0
    fail = 0
    for tid in tg_ids:
        try:
            await message.copy_to(chat_id=tid)
            ok += 1
        except Exception:
            fail += 1
    return ok, fail


def short_fio(full_name):
    """«Мусаев Собиржон Алишерович» → «Мусаев С.» (familiya to'liq + ism bosh harfi).
    Bitta so'zli ism o'zgarmaydi; bo'sh — ""."""
    parts = str(full_name or "").split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    first = next((ch for ch in parts[1] if ch.isalpha()), "")
    return f"{parts[0]} {first.upper()}." if first else f"{parts[0]} {parts[1]}"


_FILIAL_SUFFIX_RE = re.compile(r"\s+(?:filiali|filial|филиали|филиал)\s*$", re.IGNORECASE)
_FILIAL_PREFIX_RE = re.compile(r"^\s*(?:filial|филиал)\s+", re.IGNORECASE)


def branch_short(name):
    """«Chilonzor filiali» → «Chilonzor f.», «Филиал Чиланзар» → «Чиланзар ф.».
    «filial» so'zi bo'lmagan nom (Bosh ofis, Sklad) o'zgarmaydi."""
    name = " ".join(str(name or "").split())
    if not name:
        return ""
    if _FILIAL_SUFFIX_RE.search(name):
        base = _FILIAL_SUFFIX_RE.sub("", name)
        return f"{base} {'ф' if re.search('[а-яё]', base, re.I) else 'f'}."
    if _FILIAL_PREFIX_RE.search(name):
        base = _FILIAL_PREFIX_RE.sub("", name)
        return f"{base} {'ф' if re.search('[а-яё]', base, re.I) else 'f'}."
    return name


def person_label(full_name, branch_name=None, fallback=""):
    """Ro'yxatlar uchun qisqa yozuv: «Мусаев С. — Chilonzor f.» (HTML-xavfsiz)."""
    who = short_fio(full_name) or str(fallback or "")
    br = branch_short(branch_name)
    return html.escape(f"{who} — {br}" if br else who, quote=False)


async def broadcast_trust(bot: Bot, recipients, message, notice_id):
    """«Ishonch xabari» ni yuboradi: har bir qabul qiluvchiga xabar nusxasi
    «✅ Ko'rib chiqdim» tugmasi bilan boradi va yozib qo'yiladi.

    recipients — [(tg_id, full_name), ...]. Yuborilgan (yetkazilgan) soni qaytadi."""
    from keyboards import trust_ack_kb  # aylanma importdan qochish uchun ichkarida
    markup = trust_ack_kb(notice_id)
    ok = 0
    for tid, name in recipients:
        try:
            sent = await message.copy_to(chat_id=tid, reply_markup=markup)
        except Exception:
            continue  # bloklagan / botni ishga tushirmagan
        ok += 1
        try:
            await q.add_trust_notice_read(notice_id, tid, sent.message_id, name)
        except Exception:
            pass
    return ok


async def effective_reject_template(lang):
    """Rad etish tayyor javobi: HR tahrirlagan matn bo'lsa o'shani, aks holda
    standart matnni qaytaradi. (label, text) qaytadi."""
    label, default_text = REJECT_TEMPLATES.get(lang, REJECT_TEMPLATES["lat"])
    text = await q.get_reject_template(lang)
    return label, (text if text else default_text)


# ---------------- MAXFIY KANAL ----------------
def normalize_chat_id(val):
    """Kanal ID sini to'g'ri turga keltiradi: @username -> str, raqam -> int."""
    if val is None:
        return None
    val = str(val).strip()
    if not val:
        return None
    if val.startswith("@"):
        return val
    try:
        return int(val)
    except ValueError:
        return val


# ---------------- RAD ETISH: TAYYOR JAVOBLAR ----------------
# HR arizani rad etganda nomzodga yuboriladigan standart matnlar.
REJECT_TEMPLATE_LAT = (
    "Assalomu alaykum!\n\n"
    "Afsuski, hozirgi vaqtda sizning tajribangiz va malakangizga mos bo'sh ish "
    "o'rni mavjud emas. Shu sababli, arizangiz ushbu bosqichda rad etildi.\n\n"
    "Sizga kelgusi ish faoliyatingizda muvaffaqiyat tilaymiz. Kelgusida mos "
    "bo'sh ish o'rinlari paydo bo'lsa, sizni yana hamkorlikka taklif qilishdan "
    "mamnun bo'lamiz."
)

REJECT_TEMPLATE_CYR = (
    "Ассалому алайкум!\n\n"
    "Афсуски, ҳозирги вақтда сизнинг тажрибангиз ва малакангизга мос бўш иш "
    "ўрни мавжуд эмас. Шу сабабли, аризангиз ушбу босқичда рад этилди.\n\n"
    "Сизга келгуси иш фаолиятингизда муваффақият тилаймиз. Келгусида мос бўш "
    "иш ўринлари пайдо бўлса, сизни яна ҳамкорликка таклиф қилишдан мамнун "
    "бўламиз."
)

REJECT_TEMPLATES = {
    "lat": ("Lotincha", REJECT_TEMPLATE_LAT),
    "cyr": ("Кириллча", REJECT_TEMPLATE_CYR),
}


# Bir nechta tayyor rad javoblari — HR ariza rad etganda tanlab yuboradi.
# Har biri: key -> (tugma matni, nomzodga yuboriladigan to'liq matn).
REJECT_REASON_TEMPLATES = {
    "no_vacancy": (
        "🚫 Bo'sh o'rin yo'q",
        "Assalomu alaykum!\n\n"
        "Murojaatingiz uchun rahmat. Afsuski, hozirda siz murojaat qilgan "
        "lavozim bo'yicha bo'sh ish o'rni mavjud emas. Shu sababli arizangiz "
        "rad etildi.\n\nKelgusida mos o'rin paydo bo'lsa, sizni yana taklif "
        "qilishdan mamnun bo'lamiz. Ishlaringizga omad!",
    ),
    "experience": (
        "📉 Tajriba yetarli emas",
        "Assalomu alaykum!\n\n"
        "Arizangiz ko'rib chiqildi. Afsuski, hozirgi bosqichda ish tajribangiz "
        "va malakangiz talab qilinayotgan darajaga to'liq mos kelmadi. Shu "
        "sababli arizangiz rad etildi.\n\nTajribangizni oshirib, kelgusida qayta "
        "murojaat qilishingiz mumkin. Sizga omad tilaymiz!",
    ),
    "other_selected": (
        "👥 Boshqa nomzod tanlandi",
        "Assalomu alaykum!\n\n"
        "Arizangiz uchun rahmat. Ushbu lavozimga boshqa nomzod tanlangani "
        "sababli, afsuski, arizangiz rad etildi.\n\nSizning malakangiz e'tiborga "
        "olindi — kelgusida mos o'rin bo'lsa siz bilan bog'lanamiz. Omad!",
    ),
    "documents": (
        "📄 Hujjatlar to'liq emas",
        "Assalomu alaykum!\n\n"
        "Arizangizni ko'rib chiqdik. Afsuski, taqdim etilgan ma'lumot/hujjatlar "
        "to'liq bo'lmagani sababli arizangiz rad etildi.\n\nMa'lumotlaringizni "
        "to'ldirib, qayta murojaat qilishingiz mumkin. Rahmat!",
    ),
    "diploma_mismatch": (
        "🎓 Diplom mutaxassisligi mos emas",
        "Assalomu alaykum!\n\n"
        "Arizangizni ko'rib chiqdik. Afsuski, diplomingizdagi mutaxassislik "
        "murojaat qilgan lavozim talablariga mos kelmagani sababli arizangiz "
        "rad etildi.\n\nMos mutaxassislik bo'yicha o'rin bo'lsa, sizni yana "
        "ko'rib chiqishdan mamnun bo'lamiz. Omad tilaymiz!",
    ),
    "location": (
        "📍 Manzil mos emas",
        "Assalomu alaykum!\n\n"
        "Arizangiz uchun rahmat. Afsuski, yashash manzilingiz ish joyidan uzoq "
        "bo'lgani sababli arizangiz rad etildi.\n\nSizga yaqin filialda o'rin "
        "bo'lsa, albatta ko'rib chiqamiz. Omad tilaymiz!",
    ),
    "requirements": (
        "❌ Talablarga mos emas",
        "Assalomu alaykum!\n\n"
        "Arizangiz ko'rib chiqildi. Afsuski, ba'zi asosiy talablarga mos "
        "kelmaganingiz sababli arizangiz rad etildi.\n\nE'tiboringiz uchun "
        "rahmat. Sizga kelgusi faoliyatingizda omad tilaymiz!",
    ),
}


# ---------------- KERAKLI XODIM JINSI ----------------
GENDER_LABELS = {
    "male": "👨 Erkak",
    "female": "👩 Ayol",
    "any": "👥 Erkak va ayol (farqi yo'q)",
}


def gender_label(value):
    """Bazadagi male/female/any qiymatini o'qiladigan matnga aylantiradi."""
    return GENDER_LABELS.get((value or "").strip().lower())


def vacancy_channel_text(v):
    """Kanalga joylash uchun chiroyli vakansiya matni."""
    lines = [
        "🆕 <b>YANGI VAKANSIYA</b>",
        "━━━━━━━━━━━━",
        f"💼 <b>Lavozim:</b> {_v(v, 'title')}",
        f"🏢 <b>Filial:</b> {_v(v, 'branch_name')}",
    ]
    if v.get("staff_count"):
        lines.append(f"👥 <b>Kerakli xodim:</b> {v['staff_count']} nafar")
    if gender_label(v.get("gender")):
        lines.append(f"🚻 <b>Kimlar uchun:</b> {gender_label(v['gender'])}")
    if v.get("shift"):
        lines.append(f"🕒 <b>Smena:</b> {v['shift']}")
    if v.get("work_time") and v.get("work_time") != v.get("shift"):
        lines.append(f"⏰ <b>Ish vaqti:</b> {v['work_time']}")
    if v.get("experience"):
        lines.append(f"📈 <b>Tajriba:</b> {v['experience']}")
    if v.get("salary"):
        lines.append(f"💰 <b>Maosh:</b> {v['salary']}")
    if v.get("requirements"):
        lines.append(f"\n📋 <b>Talablar:</b>\n{v['requirements']}")
    if v.get("responsibilities") and v["responsibilities"] != "HR suhbatida aniqlanadi.":
        lines.append(f"\n🎯 <b>Vazifalar:</b>\n{v['responsibilities']}")
    lines.append("\n📩 <b>Ariza berish:</b> quyidagi tugmani bosing — bot ochiladi va "
                 "«📝 Ishga ariza topshirish» anketasi boshlanadi.")
    return "\n".join(lines)


# Bot username i o'zgarmaydi — bir marta so'rab keshlaymiz (deep-link uchun kerak).
_bot_username = None


async def get_bot_username(bot: Bot):
    global _bot_username
    if _bot_username is None:
        try:
            me = await bot.get_me()
            _bot_username = me.username
        except Exception:
            return None
    return _bot_username


async def vacancy_apply_kb(bot: Bot, vacancy_id):
    """Kanaldagi e'lon tagidagi «Ishga ariza yuborish» tugmasi.

    Tugma botni `/start vac_<id>` deep-link bilan ochadi — anketa o'sha
    vakansiya uchun (filial va lavozim to'ldirilgan holda) boshlanadi."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder

    username = await get_bot_username(bot)
    if not username:
        return None
    b = InlineKeyboardBuilder()
    b.button(
        text="📝 Ishga ariza yuborish",
        url=f"https://t.me/{username}?start=vac_{vacancy_id}",
    )
    return b.as_markup()


async def post_vacancy_to_channel(bot: Bot, chat_id, vacancy):
    """Vakansiyani kanalga joylaydi. (chat_id, message_id) yoki (None, None) qaytaradi."""
    chat_id = normalize_chat_id(chat_id)
    if not chat_id:
        return None, None
    markup = await vacancy_apply_kb(bot, vacancy["id"])
    try:
        msg = await bot.send_message(
            chat_id, vacancy_channel_text(vacancy), reply_markup=markup
        )
        return chat_id, msg.message_id
    except Exception:
        return None, None


async def mark_vacancy_channel_filled(bot: Bot, vacancy):
    """Kanaldagi vakansiya postini «hodimlar soni to'ldi» holatiga yangilaydi.

    Ariza tugmasi ham olib tashlanadi — yopilgan vakansiyaga ariza kelmasin."""
    chat_id = vacancy.get("channel_chat_id")
    msg_id = vacancy.get("channel_message_id")
    if not chat_id or not msg_id:
        return False
    chat_id = normalize_chat_id(chat_id)
    text = (
        vacancy_channel_text(vacancy)
        + "\n\n✅ <b>HODIMLAR SONI TO'LDI — vakansiya yopildi.</b>"
    )
    try:
        await bot.edit_message_text(
            text, chat_id=chat_id, message_id=int(msg_id), reply_markup=None
        )
        return True
    except Exception:
        return False


async def post_application_to_channel(bot: Bot, chat_id, app, header=None):
    """Arizani maxfiy kanalga joylashtiradi — rasm + captionda ma'lumot (bitta post)."""
    chat_id = normalize_chat_id(chat_id)
    if not chat_id:
        return False
    msg = await send_application_card(bot, chat_id, app, header=header)
    if not msg:
        return False
    await send_application_resume(bot, chat_id, app)
    return True


# ---------------- ARIZA KARTOCHKASI (rasm + caption, BITTA xabar) ----------------
CAPTION_LIMIT = 1024          # Telegram rasm captioni chegarasi
CANDIDATE_HEADER = "📇 <b>NOMZOD — ISH QIDIRUVCHI</b>"


def _tg_len(text):
    """Telegram belgilarni UTF-16 birligida sanaydi (ko'p emoji = 2 birlik)."""
    return len(text.encode("utf-16-le")) // 2


def _fit_caption(text, limit=CAPTION_LIMIT):
    """Matnni caption chegarasiga sig'diradi — oxirgi qatorlarni olib tashlaydi."""
    if _tg_len(text) <= limit:
        return text
    lines = text.split("\n")
    while lines and _tg_len("\n".join(lines) + "\n…") > limit:
        lines.pop()
    return "\n".join(lines) + "\n…"


SEP = "━━━━━━━━━━"


def _clip(text, limit=140):
    """Uzun erkin matnni qisqartiradi (kartochka tartibi buzilmasligi uchun)."""
    text = " ".join(str(text or "").split())
    if not text:
        return "-"
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def application_caption(a, header=None, for_candidate=False):
    """Rasm captioni uchun TARTIBLI ariza kartochkasi.

    Har bir ma'lumot alohida qatorda, bloklarga ajratilgan — kanaldagi post
    o'qish uchun qulay bo'lsin. To'liq matn «👁 Batafsil» da.

    for_candidate — nomzod o'z arizasini ko'rmoqda: HR ichki izohi ko'rsatilmaydi,
    rad etilgan bo'lsa — unga yuborilgan javob matnining O'ZI (sarlavhasiz)."""
    status = application_status_label(a)
    lines = [
        f"📄 <b>Ariza #{a['id']}</b> · {status}",
        SEP,
        f"👤 <b>{_v(a, 'full_name')}</b>",
        f"🎂 Tug'ilgan: {_v(a, 'birth_date')}",
        f"🚻 Jinsi: {gender_label(a.get('gender')) or '-'}",
        f"📱 Telefon: {_v(a, 'phone')}",
        f"📍 Manzil: {_v(a, 'city')}, {_v(a, 'district')}, {_v(a, 'address')}",
        SEP,
        f"💼 Lavozim: {_v(a, 'vacancy_title')}",
        f"🏢 Filial: {branch_short(_v(a, 'branch_name'))}",
        f"🕒 Smena: {_v(a, 'shift')}",
        f"🧩 Hujjat/tajriba: {_v(a, 'position_extra')}",
        SEP,
        f"🎓 Ma'lumoti: {_v(a, 'education')}",
        f"💼 Umumiy tajriba: {_v(a, 'exp_years')}",
        f"🏢 Oldingi ish joyida: {_v(a, 'prev_years')}",
        f"💻 Kompyuter savodxonligi: {computer_level_label(a)}",
        f"🌍 Tillar: {_clip(a.get('languages'), 90)}",
        SEP,
        f"⚖️ Sudlanganligi: {_v(a, 'criminal')}",
        f"👨‍👩‍👧 Oilaviy holati: {_v(a, 'marital')}",
        f"👶 Farzandlari: {_v(a, 'children')}",
        SEP,
        f"💰 Oldingi maosh: {_v(a, 'prev_salary')}",
        f"📅 Ishlash niyati: {_v(a, 'work_intent')}",
        f"✍️ Sababi: {_clip(a.get('reason'))}",
    ]
    rejected = a.get("status") == "rejected"
    if for_candidate:
        if rejected and a.get("hr_comment"):
            lines += [SEP, "❌ <b>Javob:</b>", esc(a["hr_comment"].strip())]
    elif rejected and a.get("reject_reason"):
        lines.append(f"❌ Rad sababi: {esc(_clip(a['reject_reason']))}")
    elif a.get("hr_comment"):
        lines.append(f"🗒 HR izohi: {esc(_clip(a.get('hr_comment')))}")
    if a.get("resume_file_id"):
        lines.append("📎 Rezyume biriktirilgan")
    lines += [SEP, f"🗓 {_v(a, 'created_at')}"]
    text = "\n".join(lines)
    if header:
        text = f"{header}\n{text}"
    return _fit_caption(text)


async def send_application_card(bot: Bot, chat_id, app, reply_markup=None, header=None,
                                for_candidate=False):
    """Arizani BITTA xabarda yuboradi: rasm + captionda ma'lumot + tugmalar.
    Rasm bo'lmasa oddiy matn yuboradi. Yuborilgan Message (yoki None) qaytadi."""
    caption = application_caption(app, header=header, for_candidate=for_candidate)
    file_id = app.get("photo_file_id")
    if file_id:
        try:
            return await bot.send_photo(
                chat_id, file_id, caption=caption, reply_markup=reply_markup
            )
        except Exception:
            pass  # file_id eskirgan bo'lishi mumkin — matn bilan urinamiz
    try:
        return await bot.send_message(chat_id, caption, reply_markup=reply_markup)
    except Exception:
        return None


# ---------------- KANDIDATLAR (KUTUVCHILAR) KANALI ----------------
async def post_application_channel(bot: Bot, chat_id, app):
    """Arizani kandidatlar kanaliga BITTA post qilib joylaydi.
    (chat_id, message_id) yoki (None, None) qaytaradi — keyin status yangilash uchun."""
    chat_id = normalize_chat_id(chat_id)
    if not chat_id:
        return None, None
    msg = await send_application_card(bot, chat_id, app, header=CANDIDATE_HEADER)
    if not msg:
        return None, None
    # Rezyume fayl — Telegram uni rasm bilan bitta xabarga qo'sha olmaydi
    await send_application_resume(bot, chat_id, app)
    return chat_id, msg.message_id


async def update_application_channel(bot: Bot, app):
    """Kanaldagi ariza postining status matnini yangilaydi (post tahrirlanadi)."""
    chat_id = app.get("channel_chat_id")
    msg_id = app.get("channel_message_id")
    if not chat_id or not msg_id:
        return False
    chat_id = normalize_chat_id(chat_id)
    caption = application_caption(app, header=CANDIDATE_HEADER)
    try:
        await bot.edit_message_caption(
            chat_id=chat_id, message_id=int(msg_id), caption=caption
        )
        return True
    except Exception:
        pass
    # Post rasmsiz (oddiy matn) bo'lsa — matnni tahrirlaymiz
    try:
        await bot.edit_message_text(caption, chat_id=chat_id, message_id=int(msg_id))
        return True
    except Exception:
        return False


# ---------------- SUHBAT KANALI ----------------
INTERVIEW_CONFIRM_LABELS = {
    "pending": "🟡 Kutilmoqda",
    "confirmed": "✅ Nomzod tasdiqladi",
    "reschedule": "🔄 Boshqa vaqt so'radi",
}
INTERVIEW_ATTENDANCE_LABELS = {
    None: "⏳ Belgilanmagan",
    "": "⏳ Belgilanmagan",
    "came": "✅ Keldi",
    "absent": "❌ Kelmadi",
}


def interview_confirm_label(interview):
    return INTERVIEW_CONFIRM_LABELS.get(interview.get("status"), interview.get("status") or "-")


def interview_attendance_label(interview):
    return INTERVIEW_ATTENDANCE_LABELS.get(interview.get("attendance") or None, "⏳ Belgilanmagan")


def interview_channel_header(interview):
    """Suhbat kartochkasi tepasidagi sarlavha: sana/vaqt/manzil + holatlar."""
    lines = [
        "🗣 <b>SUHBATGA CHAQIRILDI</b>",
        f"📆 Sana: {interview.get('date') or '-'}   🕐 Vaqt: {interview.get('time') or '-'}",
        f"📍 Manzil: {interview.get('location') or '-'}",
    ]
    if interview.get("comment") and interview["comment"] != "-":
        lines.append(f"💬 Izoh: {interview['comment']}")
    lines.append(f"📩 Nomzod javobi: {interview_confirm_label(interview)}")
    lines.append(f"🚦 Kelish holati: {interview_attendance_label(interview)}")
    return "\n".join(lines)


async def post_interview_to_channel(bot: Bot, chat_id, interview, app):
    """Suhbat kartochkasini (to'liq ariza + rasm) suhbat kanaliga joylaydi.

    (chat_id, message_id) yoki (None, None) qaytaradi. Kanal ulanmagan bo'lsa
    ham (None, None) — bu xato emas."""
    chat_id = normalize_chat_id(chat_id)
    if not chat_id:
        return None, None
    header = interview_channel_header(interview)
    msg = await send_application_card(bot, chat_id, app, header=header)
    if not msg:
        return None, None
    return chat_id, msg.message_id


async def update_interview_channel(bot: Bot, interview, app):
    """Kanaldagi suhbat postini yangilaydi (holat o'zgarganda tahrirlanadi)."""
    chat_id = interview.get("channel_chat_id")
    msg_id = interview.get("channel_message_id")
    if not chat_id or not msg_id:
        return False
    chat_id = normalize_chat_id(chat_id)
    caption = application_caption(app, header=interview_channel_header(interview))
    try:
        await bot.edit_message_caption(
            chat_id=chat_id, message_id=int(msg_id), caption=caption
        )
        return True
    except Exception:
        pass
    # Rasmsiz (oddiy matn) post bo'lsa — matnni tahrirlaymiz
    try:
        await bot.edit_message_text(caption, chat_id=chat_id, message_id=int(msg_id))
        return True
    except Exception:
        return False


async def post_staff_reg_to_channel(bot: Bot, chat_id, reg, header=None):
    """Tasdiqlangan «Gulnora Farm hodimi» ma'lumotlarini kanalga joylaydi.

    Rasm bo'lsa — rasm + caption bitta post. Kanal ulanmagan bo'lsa None
    (xato emas), yuborib bo'lmasa False qaytadi."""
    chat_id = normalize_chat_id(chat_id)
    if not chat_id:
        return None
    text = staff_reg_text(reg)
    if header:
        text = f"{header}\n{text}"
    file_id = reg.get("photo_file_id")
    if file_id:
        try:
            await bot.send_photo(chat_id, file_id, caption=_fit_caption(text))
            return True
        except Exception:
            pass  # file_id eskirgan yoki caption uzun — matn bilan urinamiz
    try:
        await bot.send_message(chat_id, text)
        return True
    except Exception:
        return False


# ---------------- ARIZA ↔ VAKANSIYA MOSLIGI ----------------
_NORM_RE = re.compile(r"[^\w\s']", flags=re.UNICODE)


def _norm(text):
    """Emoji/tinish belgilarni olib tashlab, kichik harfga keltiradi."""
    if not text:
        return ""
    text = _NORM_RE.sub(" ", str(text).lower())
    return " ".join(text.split())


def text_similarity(a, b):
    """0..1 — ikki matnning o'xshashligi (belgi va so'z darajasida)."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    union = ta | tb
    jac = len(ta & tb) / len(union) if union else 0.0
    return max(seq, jac)


def branch_matches(app, vacancy):
    """Ariza filiali vakansiya filialiga to'g'ri keladimi?

    Uchta holat qaytadi:
      True  — ikkalasida ham filial bor va bir xil
      False — ikkalasida ham filial bor, lekin BOSHQA filial
      None  — biror tomonda filial ko'rsatilmagan (umumiy vakansiya)"""
    ab, vb = app.get("branch_id"), vacancy.get("branch_id")
    if not ab or not vb:
        return None
    return ab == vb


def gender_matches(app, vacancy):
    """Nomzod jinsi vakansiya talabiga mos keladimi?

      True  — mos (yoki vakansiya «farqi yo'q» deb belgilangan)
      False — vakansiya aniq jins so'ragan, nomzod boshqa jinsda
      None  — biror tomonda ma'lumot yo'q"""
    want = (vacancy.get("gender") or "").strip().lower()
    have = (app.get("gender") or "").strip().lower()
    if not want or want == "any":
        return True if have else None
    if not have:
        return None
    return want == have


def shift_matches(app, vacancy):
    """Smena mos keladimi? (None — biror tomonda ko'rsatilmagan)"""
    a, v = _norm(app.get("shift")), _norm(vacancy.get("shift"))
    if not a or not v:
        return None
    # «Farqi yo'q» tanlagan nomzod istalgan smenaga mos (tugma nomi admin/HR
    # tomonidan o'zgartirilgan bo'lsa ham — variant id si «any»)
    from i18n import option_id
    ia, iv = option_id("shift", app.get("shift")), option_id("shift", vacancy.get("shift"))
    if "farqi yo" in a or ia == "any":
        return True
    if ia and iv:   # tugma qayta nomlangan bo'lsa ham eski/yangi matn bir xil variant
        return ia == iv
    return a == v


def match_score(app, vacancy):
    """0..100 — nomzod arizasi vakansiyaga qanchalik mos kelishi (foizda).

    Muhimlik tartibi:
      1. FILIAL  — hal qiluvchi shart. Boshqa filial bo'lsa 0 qaytadi.
      2. JINSI   — vakansiya aniq jins so'ragan bo'lsa, mos kelmasa 0.
      3. SMENA   — mos kelsa ball qo'shiladi.
    Lavozim o'xshashligi shundan keyin hisobga olinadi."""
    # 1) Filial
    same_branch = branch_matches(app, vacancy)
    if same_branch is False:
        return 0  # boshqa filial — tavsiya qilinmaydi

    # 2) Jins
    same_gender = gender_matches(app, vacancy)
    if same_gender is False:
        return 0  # vakansiya boshqa jinsdagi xodim so'ragan

    # 3) Smena
    same_shift = shift_matches(app, vacancy)

    pos_sim = text_similarity(
        app.get("position") or app.get("vacancy_title"),
        vacancy.get("title"),
    )
    # Ma'lum bo'lmagan mezon yarim ball oladi — noaniqlik jazolanmasin
    branch_pt = 1.0 if same_branch is True else 0.5
    gender_pt = 1.0 if same_gender is True else 0.5
    shift_pt = 1.0 if same_shift is True else (0.5 if same_shift is None else 0.0)

    score = 0.40 * branch_pt + 0.25 * gender_pt + 0.15 * shift_pt + 0.20 * pos_sim
    return round(score * 100)


def match_rank(app, vacancy):
    """Saralash kaliti — kichikroq qiymat yuqorida turadi.

    Tartib: filiali mos → jinsi mos → smenasi mos."""
    return (
        0 if branch_matches(app, vacancy) is True else 1,
        0 if gender_matches(app, vacancy) is True else 1,
        0 if shift_matches(app, vacancy) is True else 1,
    )


def best_vacancy_matches(app, vacancies, threshold=60, limit=3):
    """Chegaradan yuqori mos vakansiyalar ro'yxati [(vacancy, score), ...].

    Saralash: avval filiali mos kelganlar, keyin jinsi, keyin smenasi —
    har bir guruh ichida foiz bo'yicha."""
    scored = []
    for v in vacancies or []:
        s = match_score(app, v)
        if s >= threshold:
            scored.append((match_rank(app, v), s, v))
    scored.sort(key=lambda x: (x[0], -x[1]))
    return [(v, s) for rank, s, v in scored[:limit]]


# ---------------- SINOV MUDDATI (PROBATION) ----------------
def parse_date_input(text):
    """'kun.oy.yil' yoki 'bugun' -> (iso 'YYYY-MM-DD', display 'dd.mm.yyyy') yoki None."""
    text = (text or "").strip().lower()
    if text in ("bugun", "today", "hozir", "shu kun"):
        d = today_tk()
        return d.isoformat(), d.strftime("%d.%m.%Y")
    if text in ("erta", "ertaga", "tomorrow"):
        d = today_tk() + timedelta(days=1)
        return d.isoformat(), d.strftime("%d.%m.%Y")
    t = text.replace("/", ".").replace("-", ".")
    for fmt in ("%d.%m.%Y", "%d.%m.%y"):
        try:
            d = datetime.strptime(t, fmt).date()
            return d.isoformat(), d.strftime("%d.%m.%Y")
        except ValueError:
            continue
    return None


def iso_to_display(iso):
    try:
        return date.fromisoformat(iso).strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return iso or "-"


def add_days_iso(iso, days):
    """ISO sanaga kun qo'shadi -> yangi ISO."""
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


def today_tk():
    """Bugungi sana — Toshkent vaqti bo'yicha (server boshqa zonada bo'lsa ham)."""
    return now_tk().date()


def days_between_iso(a_iso, b_iso):
    """Ikki ISO sana orasidagi kunlar soni (b - a)."""
    return (date.fromisoformat(b_iso) - date.fromisoformat(a_iso)).days


def days_left_until(iso):
    """Bugundan (Toshkent) berilgan ISO sanagacha necha kun qolganini qaytaradi."""
    try:
        return (date.fromisoformat(iso) - today_tk()).days
    except (ValueError, TypeError):
        return None


# Sinov/o'rganish muddati shu kun yoki kamroq qolganda «yaqinda tugaydi» hisoblanadi
PROBATION_SOON_DAYS = 3

PROBATION_STATUS_LABELS = {
    "awaiting": "⏳ Ishga kelishi kutilmoqda",
    "finished": "🏁 Muddati tugadi — HR qarori kutilmoqda",
    "passed": "✅ Doimiy xodim qilindi",
    "no_show": "❌ Ishga kelmadi",
    "dismissed": "🚫 Ishdan bo'shatilgan",
    "replaced": "🔄 Boshidan qabul qilingan (eski yozuv)",
}


def probation_bucket(p):
    """Panel uchun toifa: awaiting / soon / active / ended / closed."""
    st = p.get("status")
    if st == "awaiting":
        return "awaiting"
    if st == "finished":
        return "ended"
    if st == "active":
        left = days_left_until(p.get("end_date"))
        if left is not None and left < 0:
            return "ended"      # eslatma tsikli hali yetib kelmagan
        if left is not None and left <= PROBATION_SOON_DAYS:
            return "soon"
        return "active"
    return "closed"


def probation_state_label(p):
    st = p.get("status")
    if st in PROBATION_STATUS_LABELS:
        return PROBATION_STATUS_LABELS[st]
    left = days_left_until(p.get("end_date"))
    if left is None:
        return "🟢 Davom etmoqda"
    if left < 0:
        return "🏁 Muddati tugadi — HR qarori kutilmoqda"
    if left == 0:
        return "⚠️ Bugun tugaydi"
    if left <= PROBATION_SOON_DAYS:
        return f"⚠️ Yaqinda tugaydi ({left} kun qoldi)"
    return f"🟢 Davom etmoqda ({left} kun qoldi)"


def probation_text(p, stats=None):
    """Sinov / o'rganuvchi muddati kartochkasi.

    Eslatma: `stats` parametri eskilik uchun qoldirilgan, lekin endi ishlatilmaydi
    (kunlik davomat tizimi olib tashlangan)."""
    if p.get("kind") == "learner":
        title = f"🎓 <b>O'rganuvchi #{p['id']}</b>"
    else:
        title = f"🧪 <b>Sinov muddati #{p['id']}</b>"
    lines = [
        title,
        f"📌 Holati: <b>{probation_state_label(p)}</b>",
        "━━━━━━━━━━━━",
        f"👤 Xodim: <b>{p.get('full_name') or '-'}</b>",
        f"💼 Lavozim: {p.get('position') or '-'}",
        f"🏢 Filial: {p.get('branch_name') or '-'}",
        f"📅 Boshlanishi: {iso_to_display(p.get('start_date'))}",
        f"🏁 Tugashi: {iso_to_display(p.get('end_date'))} ({p.get('days', 15)} kun)",
    ]
    if p.get("created_by_name"):
        lines.append(f"🧑‍💼 Qabul qildi (HR): {p['created_by_name']}")
    if p.get("arrived_by_name"):
        at = f" · {p['arrived_at']}" if p.get("arrived_at") else ""
        lines.append(f"✅ «Ishga keldi» ni tasdiqladi: {p['arrived_by_name']}{at}")
    if p.get("decided_by_name") and p.get("status") in (
            "passed", "no_show", "replaced", "active", "finished"):
        at = f" · {p['decided_at']}" if p.get("decided_at") else ""
        verb = {
            "passed": "Doimiy qildi",
            "no_show": "«Kelmadi» deb belgiladi",
            "replaced": "Boshidan qabul qildi",
        }.get(p.get("status"), "Muddatni o'zgartirdi")
        lines.append(f"🖊 {verb}: {p['decided_by_name']}{at}")
    if p.get("status") == "awaiting":
        lines.append(
            "\nℹ️ Xodim hali <b>xodimlar ro'yxatida emas</b> — filial rahbari "
            "«✅ Ishga keldi» ni bosgach qo'shiladi. Rahbar javob bermasa, quyidagi "
            "tugma bilan o'zingiz tasdiqlashingiz mumkin."
        )
    elif p.get("status") in ("active", "finished") and not p.get("has_profile", 1):
        lines.append("\n⚠️ Xodim profili topilmadi (ishdan bo'shatilgan bo'lishi mumkin).")
    return "\n".join(lines)


def recommendation_text(matches, app=None):
    """HR uchun avtomatik tavsiya bloki.

    `app` berilsa — filiali aynan mos kelgan vakansiyalar ✅ bilan belgilanadi."""
    if not matches:
        return ""
    lines = [
        "",
        "⭐ <b>Avtomatik tavsiya</b>",
        "Bu nomzod quyidagi ochiq vakansiya(lar)ga mos keladi:",
    ]
    def _mark(fn):
        if app is None:
            return ""
        r = fn(app, v)
        return " ✅" if r is True else (" ❔" if r is None else " ❌")

    for v, sc in matches:
        branch = v.get("branch_name") or "ko'rsatilmagan"
        lines.append(f"• <b>{v['title']}</b> — <b>{sc}%</b> mos (vak #{v['id']})")
        lines.append(f"    🏢 Filial: {branch}{_mark(branch_matches)}")
        want_g = gender_label(v.get("gender")) or "farqi yo'q"
        lines.append(f"    🚻 Jinsi: {want_g}{_mark(gender_matches)}")
        lines.append(f"    🕒 Smena: {v.get('shift') or '—'}{_mark(shift_matches)}")
    lines.append(
        "\n👉 Tartib: <b>1) filial · 2) jinsi · 3) smena</b>. Filiali yoki "
        "jinsi mos kelmagan vakansiyalar ro'yxatga umuman kirmaydi."
    )
    return "\n".join(lines)
