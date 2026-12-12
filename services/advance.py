"""💵 Avans — bot va Mini App uchun UMUMIY mantiq.

Xodim tomoni: shu oy avans so'roviga javob (miqdor + karta yoki «kerak emas").
HR tomoni: ro'yxat holati, Excel, moliyaga yuborish, so'rovni boshidan yuborish,
sozlamalar. Bot handlerlari (handlers/advance.py) ham shu funksiyalarni chaqiradi —
qoidalar ikki joyda bir xil bo'lsin.

Qulf: HR ro'yxatni moliya bo'limiga yuborgach (`avans_released_period`) o'sha oy
javoblari o'zgarmaydi — aks holda buxgalter yuklab olgan ro'yxat jimgina eskiradi.
HR «🔄 Boshidan yuborish» qilsa qulf ochiladi.
"""
import re

from database import queries as q
from database.db import ROLE_ACCOUNTANT, ROLE_ADMIN, ROLE_HR
from services.manager import ActionError
from utils import esc, now_tk, safe_send

DEFAULT_ADVANCE_AMOUNTS = (1_320_000, 2_640_000, 3_520_000, 4_400_000)
AMOUNTS_SETTING = "avans_amounts"
SUMMASIZ_SETTING = "avans_summasiz"
RELEASED_SETTING = "avans_released_period"

# O'zbekiston milliy to'lov tizimlari. Ipak Yo'li Bank kartalari ham shu
# tizimlarda (Uzcard — 8600, Humo — 9860) chiqariladi.
UZCARD_PREFIXES = ("8600", "5614")
HUMO_PREFIXES = ("9860",)

HR_ROLES = (ROLE_HR, ROLE_ADMIN)


# ---------------- yordamchilar (bot ham ishlatadi) ----------------
def period_now():
    return now_tk().strftime("%Y-%m")


def _int_setting(raw, default):
    try:
        return int(raw or default)
    except (TypeError, ValueError):
        return default


async def pay_day():
    return _int_setting(await q.get_setting("avans_day", "15"), 15)


async def prompt_day():
    return _int_setting(await q.get_setting("avans_prompt_day", "13"), 13)


async def pay_date_str(period):
    """period='YYYY-MM' + sozlamadagi to'lov kuni -> 'DD.MM.YYYY'."""
    year, month = period.split("-")
    return f"{await pay_day():02d}.{month}.{year}"


def normalize_card(text):
    """Karta raqamidan faqat raqamlar ('' — 16 xonali bo'lmasa)."""
    digits = re.sub(r"\D", "", text or "")
    return digits if len(digits) == 16 else ""


def card_type(digits):
    """'Uzcard' / 'Humo' yoki '' — qo'llab-quvvatlanmaydi (Visa/Mastercard va h.k.)."""
    if len(digits or "") != 16:
        return ""
    if digits.startswith(UZCARD_PREFIXES):
        return "Uzcard"
    if digits.startswith(HUMO_PREFIXES):
        return "Humo"
    return ""


def pretty_card(digits):
    return " ".join(digits[i:i + 4] for i in range(0, len(digits), 4))


def mask_card(card):
    digits = "".join(c for c in str(card or "") if c.isdigit())
    return f"•••• {digits[-4:]}" if len(digits) >= 4 else None


def fmt_sum(value):
    return f"{int(value):,}".replace(",", " ")


def parse_money_value(text):
    return int(re.sub(r"\D", "", str(text) if text is not None else "") or 0)


def profile_salary(profile):
    return parse_money_value((profile or {}).get("monthly_salary"))


def normalize_amounts(amounts):
    cleaned, seen = [], set()
    for amount in amounts or []:
        try:
            value = int(re.sub(r"\D", "", str(amount)) or 0)
        except (TypeError, ValueError):
            continue
        if value <= 0 or value in seen:
            continue
        seen.add(value)
        cleaned.append(value)
    return sorted(cleaned)


def parse_amounts(raw):
    if not raw:
        return []
    text = str(raw).strip()
    parts = re.split(r"[;\n]+", text)
    if len(parts) == 1:
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+", text):
            parts = [text]
        else:
            parts = re.split(r",+", text)
    return normalize_amounts(parts)


async def summasiz_mode():
    """True — summa so'ralmaydi (xodim faqat karta bilan ro'yxatga qo'shiladi)."""
    return str(await q.get_setting(SUMMASIZ_SETTING, "1")) == "1"


async def advance_amounts():
    return parse_amounts(await q.get_setting(AMOUNTS_SETTING)) or list(DEFAULT_ADVANCE_AMOUNTS)


async def save_advance_amounts(amounts):
    cleaned = normalize_amounts(amounts)
    await q.set_setting(AMOUNTS_SETTING, ";".join(str(a) for a in cleaned))
    return cleaned


def valid_day(text):
    val = str(text if text is not None else "").strip()
    return int(val) if val.isdigit() and 1 <= int(val) <= 28 else None


async def enabled():
    return str(await q.get_setting("avans_enabled", "1")) == "1"


async def prompt_sent(period):
    return str(await q.get_setting(f"avans_prompt_sent:{period}", "0")) == "1"


async def released_period():
    return (await q.get_setting(RELEASED_SETTING, "") or "") or None


# ---------------- XODIM ----------------
async def _profile(user):
    profile = await q.get_employee_profile(user["id"]) if user else None
    if not profile:
        raise ActionError("forbidden", "Avans faqat xodimlar uchun.")
    return profile


async def _check_answerable(period):
    """Javob qabul qilinadimi: shu oy so'rovi ochiq va ro'yxat hali moliyaga ketmagan."""
    if period != period_now():
        raise ActionError("invalid", "Bu avans so'rovining muddati o'tgan.")
    if not await prompt_sent(period):
        raise ActionError("invalid", f"Bu oy avans so'rovi hali boshlanmagan — har oy "
                                     f"{await prompt_day()}-sanada ochiladi.")
    if await released_period() == period:
        raise ActionError("locked", "Avans ro'yxati moliya bo'limiga yuborilgan — "
                                    "o'zgartirish uchun HR bo'limiga murojaat qiling.")


async def employee_status(user):
    """Xodimning shu oydagi avans holati (ilova sahifasi uchun)."""
    profile = await _profile(user)
    period = period_now()
    is_on = await enabled()
    sent = await prompt_sent(period)
    locked = await released_period() == period
    if not is_on and not sent:
        state = "disabled"
    elif not sent:
        state = "not_started"
    elif locked:
        state = "locked"
    else:
        state = "open"
    mine = await q.get_advance_request(user["id"], period)
    last_card = await q.last_advance_card(user["id"])
    summasiz = await summasiz_mode()
    salary = profile_salary(profile)
    return {
        "period": period, "state": state, "pay_date": await pay_date_str(period),
        "prompt_day": await prompt_day(), "summasiz": summasiz,
        "amounts": [] if summasiz else await advance_amounts(),
        "salary": salary, "allow_custom": (not summasiz) and salary > 0,
        "saved_card": mask_card(last_card), "saved_card_type": card_type(last_card or ""),
        "mine": None if not mine or mine.get("status") not in ("confirmed", "declined") else {
            "status": mine["status"], "amount": mine.get("amount"),
            "card": mask_card(mine.get("card_number")),
            "card_type": card_type(mine.get("card_number") or ""),
            "updated_at": mine.get("updated_at"),
        },
    }


async def needs_answer(user):
    """Bosh sahifa eslatmasi: so'rov ochiq, xodim hali javob bermagan."""
    if not user or not await q.get_employee_profile(user["id"]):
        return False
    period = period_now()
    if not await prompt_sent(period) or await released_period() == period:
        return False
    mine = await q.get_advance_request(user["id"], period)
    return not mine or mine.get("status") not in ("confirmed", "declined")


async def resolve_amount(user, amount, custom=False):
    """Miqdorni tekshiradi: summasiz rejimda None; aks holda sozlangan summalardan
    biri yoki («Boshqa») 0 < summa ≤ oylik."""
    if await summasiz_mode():
        return None
    value = parse_money_value(amount)
    if value <= 0:
        raise ActionError("invalid", "Avans miqdorini tanlang.")
    if custom:
        salary = profile_salary(await _profile(user))
        if salary <= 0:
            raise ActionError("invalid", "Oylik miqdoringiz tizimda ko'rsatilmagan — "
                                         "tayyor miqdorlardan birini tanlang.")
        if value > salary:
            raise ActionError("invalid", f"Oyligingizdan ({fmt_sum(salary)} so'm) ko'p avans "
                                         "yoza olmaysiz.")
        return value
    if value not in await advance_amounts():
        raise ActionError("invalid", "Bu miqdor hozirgi sozlamalarda yo'q.")
    return value


async def resolve_card(user, card):
    """'saved' — oxirgi ishlatilgan karta; aks holda 16 xonali Uzcard/Humo."""
    if str(card or "").strip().lower() == "saved":
        digits = await q.last_advance_card(user["id"]) or ""
    else:
        digits = normalize_card(card)
    if not digits:
        raise ActionError("invalid", "Karta raqami noto'g'ri — 16 xonali raqamni yozing.")
    if not card_type(digits):
        raise ActionError("invalid", "Avans faqat Uzcard (8600…), Humo (9860…) yoki "
                                     "Ipak Yo'li Bank kartasiga o'tkaziladi.")
    return digits


async def submit(user, amount=None, card=None, custom=False, period=None):
    """«✅ Avans olaman» — tekshiradi va yozadi. Qaytaradi: {amount, card}."""
    await _profile(user)
    period = period or period_now()
    await _check_answerable(period)
    value = await resolve_amount(user, amount, custom)
    digits = await resolve_card(user, card)
    await q.upsert_advance_request(user["id"], period, user.get("full_name"), digits,
                                   "confirmed", amount=value)
    await q.add_log(user.get("tg_id"), user.get("full_name"), "avans_soradi",
                    period + (f" — {fmt_sum(value)} so'm" if value else ""))
    return {"amount": value, "card": mask_card(digits), "card_type": card_type(digits),
            "period": period}


async def decline(user, period=None):
    """«Bu oy kerak emas»."""
    profile = await _profile(user)
    period = period or period_now()
    await _check_answerable(period)
    # Karta raqami saqlanib qoladi — fikr o'zgarsa «oldingi karta» bilan bir bosishda
    prev = await q.get_advance_request(user["id"], period)
    await q.upsert_advance_request(user["id"], period, profile.get("full_name")
                                   or user.get("full_name"),
                                   (prev or {}).get("card_number"), "declined")
    await q.add_log(user.get("tg_id"), user.get("full_name"), "avans_rad", period)
    return {"status": "declined", "period": period}


# ---------------- HR ----------------
def check_hr(user):
    if (user or {}).get("role") not in HR_ROLES:
        raise ActionError("forbidden", "Bu amal faqat HR uchun.")


async def settings_view():
    return {
        "enabled": await enabled(), "summasiz": await summasiz_mode(),
        "prompt_day": await prompt_day(), "pay_day": await pay_day(),
        "amounts": await advance_amounts(),
    }


async def hr_overview(user):
    """HR: shu oy avans holati — javoblar, ro'yxat, moliyaga yuborilganmi."""
    check_hr(user)
    period = period_now()
    rows = await q.list_advances(period, "confirmed")
    declined = await q.count_advances(period, "declined")
    eligible = len(await q.advance_employee_tg_ids())
    answered = len(rows) + declined
    return {
        "period": period, "pay_date": await pay_date_str(period),
        "prompt_sent": await prompt_sent(period),
        "released": await released_period() == period,
        "counts": {"confirmed": len(rows), "declined": declined,
                   "no_answer": max(eligible - answered, 0), "employees": eligible},
        "total": sum(int(r.get("amount") or 0) for r in rows),
        "settings": await settings_view(),
        "items": [{
            "user_id": r["user_id"], "full_name": r.get("full_name"),
            "branch": r.get("branch_name"), "position": r.get("position"),
            "amount": int(r.get("amount") or 0) or None, "card": mask_card(r.get("card_number")),
            "card_type": card_type(r.get("card_number") or ""),
        } for r in rows],
    }


async def send_xlsx(bot, user, actor_tg):
    """Shu oy ro'yxatining Excel faylini so'ragan odamning bot chatiga yuboradi."""
    from services.export import build_advance_xlsx
    check_hr(user)
    period = period_now()
    rows = await q.list_advances(period, "confirmed")
    if not rows:
        raise ActionError("invalid", f"Bu oy ({period}) uchun hali hech kim avans so'ramagan.")
    pay_date = await pay_date_str(period)
    try:
        await bot.send_document(
            actor_tg, build_advance_xlsx(rows, period, pay_date),
            caption=("💵 <b>Avans oluvchilar ro'yxati</b>\n"
                     f"📆 Davr: <b>{period}</b>\n"
                     f"💳 To'lov sanasi: <b>{pay_date}</b>\n"
                     f"👥 Jami: <b>{len(rows)}</b> nafar"),
        )
    except Exception:
        raise ActionError("invalid", "Faylni yuborib bo'lmadi. Botni ishga tushirganingizni "
                                     "(/start) tekshiring.")
    return len(rows)


async def send_to_finance(bot, user, actor_tg, period=None):
    """Ro'yxatni moliya bo'limiga uzatadi (javoblar qulflanadi). Qaytaradi: soni."""
    check_hr(user)
    period = period or period_now()
    cnt = await q.count_advances(period, "confirmed")
    if not cnt:
        raise ActionError("invalid", "Ro'yxat bo'sh.")
    if await released_period() == period:
        raise ActionError("handled", "Bu ro'yxat moliya bo'limiga allaqachon yuborilgan.")
    await q.set_setting(RELEASED_SETTING, period)
    await q.add_log(actor_tg, user.get("full_name"), "avans_buxgalterga", f"{period}: {cnt} ta")
    ids = set(await q.all_user_tg_ids(role=ROLE_ACCOUNTANT)) | set(
        await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(
            bot, tid,
            "💵 <b>Yangi avans ro'yxati keldi!</b>\n"
            f"📆 Davr: <b>{esc(period)}</b>\n"
            f"👥 Jami: <b>{cnt}</b> nafar\n\n"
            "Moliya bo'limi panelidagi «💵 Avans oluvchilar» tugmasi (yoki ilovadagi "
            "«💵 Avans» bo'limi) orqali Excel faylni yuklab oling.",
        )
    return cnt


async def reset_period(user, actor_tg):
    """«🔄 Boshidan» — shu oy javoblarini o'chiradi va qulfni ochadi. So'rovni
    xodimlarga qayta yuborish chaqiruvchida (`send_prompt`). Qaytaradi: (o'chgan, oy)."""
    check_hr(user)
    period = period_now()
    deleted = await q.reset_advance_period(period)
    await q.set_setting(f"avans_prompt_sent:{period}", "0")
    if await released_period() == period:
        await q.set_setting(RELEASED_SETTING, "")
    await q.add_log(actor_tg, user.get("full_name"), "avans_boshidan_yuborildi",
                    f"{period}: {deleted} ta eski yozuv o'chdi")
    return deleted, period


async def update_settings(user, actor_tg, enabled_=None, summasiz=None, prompt_day_=None,
                          pay_day_=None, amounts=None):
    """Sozlamalarni saqlaydi (faqat berilganlarini). Noto'g'ri qiymat — 422."""
    check_hr(user)
    changes = []
    if prompt_day_ is not None:
        day = valid_day(prompt_day_)
        if day is None:
            raise ActionError("invalid", "So'rov kuni 1 dan 28 gacha bo'lsin.")
        await q.set_setting("avans_prompt_day", str(day))
        changes.append(f"so'rov kuni={day}")
    if pay_day_ is not None:
        day = valid_day(pay_day_)
        if day is None:
            raise ActionError("invalid", "To'lov kuni 1 dan 28 gacha bo'lsin.")
        await q.set_setting("avans_day", str(day))
        changes.append(f"to'lov kuni={day}")
    if amounts is not None:
        cleaned = normalize_amounts(amounts if isinstance(amounts, (list, tuple))
                                    else parse_amounts(amounts))
        if not cleaned:
            raise ActionError("invalid", "Kamida bitta avans miqdorini kiriting.")
        if len(cleaned) > 12:
            raise ActionError("invalid", "Ko'pi bilan 12 ta miqdor.")
        await save_advance_amounts(cleaned)
        changes.append("miqdorlar=" + ", ".join(fmt_sum(a) for a in cleaned))
    if enabled_ is not None:
        await q.set_setting("avans_enabled", "1" if enabled_ else "0")
        changes.append("yoqildi" if enabled_ else "o'chirildi")
    if summasiz is not None:
        await q.set_setting(SUMMASIZ_SETTING, "1" if summasiz else "0")
        changes.append("summasiz" if summasiz else "summa so'raladi")
    if changes:
        await q.add_log(actor_tg, user.get("full_name"), "sozlama_avans", "; ".join(changes))
    return await settings_view()
