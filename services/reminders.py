"""Suhbat va sinov muddati eslatmalarini yuboradigan background loop."""
import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot

from database import queries as q
from database.db import ROLE_HR, ROLE_ADMIN, ROLE_IT, ROLE_MANAGER, ROLE_TECH
import keyboards as kb
from utils import (
    safe_send, days_left_until, probation_text, iso_to_display, now_tk,
    tech_task_text, post_open_tech_task_to_channel,
)


def _time_reached(now, hhmm, default="00:00"):
    """now (Toshkent) belgilangan HH:MM ga yetgan yoki o'tganini tekshiradi."""
    try:
        h, m = (hhmm or default).strip().split(":")
        return (now.hour, now.minute) >= (int(h), int(m))
    except (ValueError, AttributeError):
        return False

logger = logging.getLogger("hrbot.reminders")


def _parse_interview_datetime(date_text, time_text):
    date_text = (date_text or "").strip().replace("/", ".")
    time_text = (time_text or "").strip().replace(".", ":")
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%y %H:%M"):
        try:
            return datetime.strptime(f"{date_text} {time_text}", fmt)
        except ValueError:
            continue
    return None


def _reminder_text(interview, title):
    return (
        f"{title}\n\n"
        f"👤 Nomzod: <b>{interview.get('full_name') or '-'}</b>\n"
        f"💼 Vakansiya: {interview.get('vacancy_title') or '-'}\n"
        f"📆 Sana: {interview.get('date') or '-'}\n"
        f"🕐 Vaqt: {interview.get('time') or '-'}\n"
        f"📍 Manzil: {interview.get('location') or '-'}\n\n"
        "Iltimos, suhbat vaqtini unutmang."
    )


async def _send_due_reminders(bot: Bot):
    now = now_tk()
    interviews = await q.interviews_for_reminders()
    for interview in interviews:
        dt = _parse_interview_datetime(interview.get("date"), interview.get("time"))
        if not dt:
            continue
        delta = dt - now
        if delta <= timedelta(0):
            continue

        applicant_tg = interview.get("applicant_tg")
        if not applicant_tg:
            continue

        if not interview.get("reminder_2h_sent") and delta <= timedelta(hours=2):
            ok = await safe_send(
                bot,
                applicant_tg,
                _reminder_text(interview, "⏰ <b>Suhbatga 2 soatdan kam vaqt qoldi</b>"),
            )
            if ok:
                await q.mark_interview_reminder_sent(interview["id"], "2h")
            continue

        if (
            not interview.get("reminder_day_sent")
            and timedelta(hours=2) < delta <= timedelta(days=1)
        ):
            ok = await safe_send(
                bot,
                applicant_tg,
                _reminder_text(interview, "📅 <b>Suhbat eslatmasi</b>"),
            )
            if ok:
                await q.mark_interview_reminder_sent(interview["id"], "day")


async def interview_reminder_loop(bot: Bot, interval_seconds=60):
    while True:
        try:
            await _send_due_reminders(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Suhbat eslatmalarini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- SINOV MUDDATI ESLATMALARI ----------------
async def _hr_admin_ids():
    hr = await q.all_user_tg_ids(role=ROLE_HR)
    admin = await q.all_user_tg_ids(role=ROLE_ADMIN)
    return set(hr + admin)


async def _check_probations(bot: Bot):
    probations = await q.list_active_probations()
    if not probations:
        return
    hr_ids = await _hr_admin_ids()
    for p in probations:
        # Xodim ro'yxatda yo'q (ishdan bo'shatilgan / o'chirilgan) — eski yozuv.
        # Aks holda HR ga keraksiz «muddat tugadi» xabari borardi va yozuv
        # «🧪 Sinov muddati» panelida osilib qolardi.
        if not p.get("has_profile"):
            await q.set_probation_status_if(p["id"], "dismissed", "active")
            continue
        left = days_left_until(p.get("end_date"))
        if left is None:
            continue

        noun = "O'rganish muddati" if p.get("kind") == "learner" else "Sinov muddati"
        # Tugashiga 3 kun (yoki kamroq) qolganda — bir marta HR ga xabar
        if 0 < left <= 3 and not p.get("hr_3day_sent"):
            text = (
                f"⏳ <b>{noun} tugashiga oz qoldi</b>\n\n"
                f"👤 <b>{p.get('full_name') or '-'}</b>\n"
                f"💼 Lavozim: {p.get('position') or '-'}\n"
                f"🏢 Filial: {p.get('branch_name') or '-'}\n"
                f"🏁 Tugash sanasi: <b>{iso_to_display(p.get('end_date'))}</b>\n"
                f"📆 Qolgan: <b>{left} kun</b>\n\n"
                "Muddat tugashidan oldin xodim bo'yicha qaror qabul qiling: doimiy "
                "qilish, uzaytirish yoki bo'shatish («🧪 Sinov muddati» bo'limida ham bor)."
            )
            markup = kb.probation_actions_kb(p)
            for tid in hr_ids:
                await safe_send(bot, tid, text, reply_markup=markup)
            await q.mark_probation_flag(p["id"], "hr_3day_sent")

        # Sinov muddati tugadi — HR ga xabar (qaror tugmalari bilan). Holat
        # «finished» ga o'tadi va panelda «🏁 Muddati tugagan» bo'limida chiqadi.
        elif left <= 0:
            if not p.get("hr_end_sent"):
                header = f"🏁 <b>{noun} tugadi</b>\n\n"
                ended = {**p, "status": "finished"}
                body = probation_text(ended)
                markup = kb.probation_actions_kb(ended)
                for tid in hr_ids:
                    await safe_send(bot, tid, header + body, reply_markup=markup)
                await q.mark_probation_flag(p["id"], "hr_end_sent")
            await q.set_probation_status_if(p["id"], "finished", "active")


async def probation_reminder_loop(bot: Bot, interval_seconds=3600):
    while True:
        try:
            await _check_probations(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Sinov muddati eslatmalarini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- AVANS SO'ROVI (har oy belgilangan kunda) ----------------
async def _advance_prompt_text_effective(pay_day, summasiz=True):
    """Avans so'rovi matni. HR sozlamada o'z matnini kiritgan bo'lsa — o'shani
    ishlatadi ({kun} o'rniga to'lov sanasi qo'yiladi). Aks holda standart matn."""
    custom = (await q.get_setting("avans_prompt_text", "") or "").strip()
    if custom:
        return custom.replace("{kun}", str(pay_day)).replace("{sana}", str(pay_day))
    return _advance_prompt_text(pay_day, summasiz)


def _advance_prompt_text(pay_day, summasiz=True):
    if summasiz:
        return (
            "💵 <b>Avans so'rovi</b>\n\n"
            "Assalomu alaykum! <b>\"Gulnora Farm\"</b> dorixonalar tarmog'i "
            "xodimlari uchun avans ro'yxatini shakllantirish boshlandi.\n\n"
            "<b>Siz avans oluvchilar ro'yxatiga qo'shilishni xohlaysizmi?</b>\n\n"
            f"«Ha» tugmasini bossangiz, karta raqamingizni yuborasiz va har oyning "
            f"<b>{pay_day}-sanasida</b> avans o'sha kartaga o'tkaziladi.\n\n"
            "Quyidagi tugmalardan birini tanlang 👇"
        )
    return (
        "💵 <b>Avans so'rovi</b>\n\n"
        "Assalomu alaykum! <b>\"Gulnora Farm\"</b> dorixonalar tarmog'i "
        "xodimlari uchun avans ro'yxatini shakllantirish boshlandi.\n\n"
        f"Iltimos, har oyning <b>{pay_day}-sanasida</b> kartangizga tushadigan "
        "avans miqdorlaridan mos keladiganini tanlash uchun <b>«Ha»</b> "
        "tugmasini bosing.\n\n"
        "Quyidagi tugmalardan birini tanlang 👇"
    )


async def send_advance_prompt(bot: Bot, period=None, mark_sent=True):
    period = period or now_tk().strftime("%Y-%m")
    try:
        pay_day = int(await q.get_setting("avans_day", "15") or 15)
    except (TypeError, ValueError):
        pay_day = 15

    summasiz = str(await q.get_setting("avans_summasiz", "1")) == "1"
    ids = await q.advance_employee_tg_ids()
    text = await _advance_prompt_text_effective(pay_day, summasiz)
    yes_label = (await q.get_setting("avans_yes_label", "") or "").strip() or None
    no_label = (await q.get_setting("avans_no_label", "") or "").strip() or None
    markup = kb.advance_yes_no_kb(period, yes_label, no_label)
    # Bayroq yuborishdan OLDIN: birinchi xabarni olganlar darhol javob bera olsin
    # (javob «so'rov ochiq» bo'lishini talab qiladi — services/advance.py)
    if mark_sent:
        await q.set_setting(f"avans_prompt_sent:{period}", "1")
    sent = 0
    for tid in ids:
        if await safe_send(bot, tid, text, reply_markup=markup):
            sent += 1
    logger.info(
        "Avans so'rovi %s/%s ta xodimga yuborildi (%s)", sent, len(ids), period
    )
    return sent, len(ids), period


async def _run_advance_prompt(bot: Bot):
    enabled = await q.get_setting("avans_enabled", "1")
    if str(enabled) != "1":
        return
    now = now_tk()
    try:
        prompt_day = int(await q.get_setting("avans_prompt_day", "13") or 13)
    except (TypeError, ValueError):
        prompt_day = 13
    if now.day != prompt_day:
        return

    period = now.strftime("%Y-%m")
    flag_key = f"avans_prompt_sent:{period}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return  # bu oy allaqachon yuborilgan

    await send_advance_prompt(bot, period)


# ---------------- IT KADRLAR HISOBOTI (har oy 14-sanada) ----------------
async def _run_it_report(bot: Bot):
    """Har oyning 14-sanasida tugagan davr (o'tgan 14 -> shu 14) bo'yicha
    kadrlar harakati hisobotini barcha IT xodim va adminlarga yuboradi."""
    now = now_tk()
    if now.day != 14:
        return
    period = now.strftime("%Y-%m")
    flag_key = f"it_report_sent:{period}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return  # bu oy allaqachon yuborilgan

    # Lazy import — servis handlerlarga bog'liq bo'lib qolmasligi uchun
    from handlers.it import (
        period_start_for, prev_period_start, build_report_text,
    )
    current_start = period_start_for(now)          # shu oy 14-sanasi
    start = prev_period_start(current_start)        # o'tgan oy 14-sanasi
    text = "🗓 <b>Oylik kadrlar hisoboti (14-sana)</b>\n\n" + \
        await build_report_text(start, end_dt=current_start)

    ids = set(await q.all_user_tg_ids(role=ROLE_IT))
    ids |= set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for tid in ids:
        await safe_send(bot, tid, text)
    await q.set_setting(flag_key, "1")
    logger.info("IT kadrlar hisoboti %s ta oluvchiga yuborildi (%s)", len(ids), period)


async def it_report_loop(bot: Bot, interval_seconds=3600):
    while True:
        try:
            await _run_it_report(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("IT kadrlar hisobotini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


async def it_events_loop(bot: Bot, interval_seconds=60):
    """Yangi «ishga olindi / ishdan bo'shatildi» hodisalarini IT bo'limiga
    darhol yuboradi (✅ belgilash tugmasi bilan). Hodisa qayerda yaratilgani
    (bot, Mini App, API) muhim emas — hr_events.it_notified bo'yicha olinadi."""
    from services import it_panel
    while True:
        try:
            await it_panel.notify_new_events(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("IT ga yangi kadr hodisalarini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


async def advance_prompt_loop(bot: Bot, interval_seconds=3600):
    while True:
        try:
            await _run_advance_prompt(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Avans so'rovini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- OY OXIRI OYLIK HISOBOTI (xodimlarga) ----------------
async def _run_salary_reports(bot: Bot):
    """Oyning oxirgi kunida har bir xodimga o'z oylik hisobotini yuboradi:
    nimaga qancha summa ayirilgani (kelmagan kun, kechikish, jarima, avans, dori)."""
    from calendar import monthrange
    now = now_tk()
    last_day = monthrange(now.year, now.month)[1]
    if now.day != last_day:
        return
    # Soat sozlamasi (standart 19:00)
    if not _time_reached(now, await q.get_setting("salary_report_time", "19:00")):
        return
    period = now.strftime("%Y-%m")
    flag_key = f"salary_report_sent:{period}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return  # bu oy allaqachon yuborilgan

    # Lazy import — hisoblash mantig'i moliya handlerida
    from handlers.accountant import _compute_final_salary, _final_salary_text

    profiles = await q.list_employee_profiles()
    sent = 0
    for p in profiles:
        if not p.get("tg_id"):
            continue
        try:
            r = await _compute_final_salary(p["user_id"])
        except Exception:
            logger.exception("Oylik hisoblashda xatolik (user #%s)", p.get("user_id"))
            continue
        if not r.get("base"):
            continue  # oyligi belgilanmagan — hisobot yuborilmaydi
        text = _final_salary_text(r, p.get("full_name") or "-", for_employee=True)
        if await safe_send(bot, p["tg_id"], text):
            sent += 1
    await q.set_setting(flag_key, "1")
    logger.info("Oy oxiri oylik hisoboti %s ta xodimga yuborildi (%s)", sent, period)


async def salary_report_loop(bot: Bot, interval_seconds=1800):
    while True:
        try:
            await _run_salary_reports(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Oylik hisobotini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- OY OXIRI EXCEL HISOBOTLARI (direktor + moliya) ----------------
def monthly_report_day(year, month):
    """Hisobot kuni — oyning oxirgi kunidan bir kun oldin (31 -> 30, 30 -> 29, 28 -> 27)."""
    from calendar import monthrange
    return monthrange(year, month)[1] - 1


async def _run_monthly_reports(bot: Bot):
    """Direktorga barcha «📑 Hisobotlar», moliya bo'limiga jarimalar hisoboti —
    joriy oy uchun Excel. Soat `monthly_reports_time` sozlamasi (standart 06:00)."""
    now = now_tk()
    if now.day != monthly_report_day(now.year, now.month):
        return
    if not _time_reached(now, await q.get_setting("monthly_reports_time", "06:00"), "06:00"):
        return
    period = now.strftime("%Y-%m")
    flag_key = f"monthly_reports_sent:{period}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return
    # Avval bayroq — xatolik/qayta ishga tushishda ikki marta yuborilmasin
    await q.set_setting(flag_key, "1")
    from handlers.reports import send_monthly_reports
    sent = await send_monthly_reports(bot)
    logger.info("Oy oxiri Excel hisobotlari yuborildi: %s ta fayl (%s)", sent, period)


# ---------------- MOLIYA: 10 KUNLIK JARIMALAR + OYLIK EXCEL ----------------
FINE_DIGEST_CATCHUP_DAYS = 3  # bot o'chiq bo'lsa — davr tugagach shuncha kungacha yuboriladi


async def _run_fine_digest(bot: Bot, now=None):
    """Har 10 kunda (1–10, 11–20, 21–oy oxiri) tugagan davr jarimalarini moliyaga
    yuboradi: keyingi kuni `fine_digest_time` (standart 09:00) da. True — yuborildi."""
    from utils import last_finished_decade, decade_end
    now = now or now_tk()
    today = now.date()
    start = last_finished_decade(today)
    late = (today - decade_end(start)).days  # 1 — davrdan keyingi kun
    if late > FINE_DIGEST_CATCHUP_DAYS:
        return False
    if late == 1 and not _time_reached(
            now, await q.get_setting("fine_digest_time", "09:00"), "09:00"):
        return False
    flag_key = f"fine_digest_sent:{start.isoformat()}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return False
    # Avval bayroq — qayta ishga tushishda ikki marta yuborilmasin
    await q.set_setting(flag_key, "1")
    from handlers.fines import send_fine_digest
    sent = await send_fine_digest(bot, start)
    logger.info("10 kunlik jarimalar ro'yxati %s ta moliya xodimiga yuborildi (%s)",
                sent, start)
    return True


async def _run_finance_month_report(bot: Bot, now=None):
    """Oy oxiridan admin belgilagan kun oldin (`finance_report_days_before`)
    moliyaga Excel hisobot. Bot o'chiq bo'lgan bo'lsa — keyingi kunlarda yuboriladi."""
    from handlers.reports import (
        finance_report_days, finance_report_day, send_finance_month_report,
    )
    now = now or now_tk()
    day = finance_report_day(now.year, now.month, await finance_report_days())
    if now.day < day:
        return False
    if now.day == day and not _time_reached(
            now, await q.get_setting("finance_report_time", "09:00"), "09:00"):
        return False
    flag_key = f"finance_report_sent:{now:%Y-%m}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return False
    await q.set_setting(flag_key, "1")
    sent = await send_finance_month_report(bot)
    logger.info("Moliya oylik Excel hisoboti yuborildi: %s ta (%s)", sent, f"{now:%Y-%m}")
    return True


async def finance_loop(bot: Bot, interval_seconds=300):
    while True:
        for job, name in ((_run_fine_digest, "10 kunlik jarimalar"),
                          (_run_finance_month_report, "moliya oylik hisoboti")):
            try:
                await job(bot)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Moliya: %s yuborishda xatolik", name)
        await asyncio.sleep(interval_seconds)


async def monthly_reports_loop(bot: Bot, interval_seconds=300):
    while True:
        try:
            await _run_monthly_reports(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Oy oxiri Excel hisobotlarini yuborishda xatolik")
        await asyncio.sleep(interval_seconds)



# ---------------- 🤖 AI: SUHBAT NAZORATI + DIREKTORGA OYLIK TAHLIL ----------------
async def _run_ai_director_report(bot: Bot):
    """Har oyning 1-kuni (soat `ai_report_time`, standart 09:00) — o'tgan oy tahlili."""
    from services import ai_client, ai_insights
    now = now_tk()
    if now.day != 1 or not _time_reached(now, await q.get_setting("ai_report_time", "09:00"),
                                         "09:00"):
        return False
    s = await ai_client.get_settings()
    if not (s["ai_enabled"] and s["ai_director_report"]) or not await ai_client.is_ready():
        return False
    period = ai_insights.prev_period(now.strftime("%Y-%m"))
    flag_key = f"ai_director_report_sent:{period}"
    if await q.get_setting(flag_key):
        return False
    await q.set_setting(flag_key, "1")   # avval belgi — qayta ishga tushsa ikki marta ketmasin
    sent = await ai_insights.send_director_report(bot, period)
    logger.info("Direktorga oylik AI tahlil yuborildi: %s ta (%s)", sent, period)
    return True


async def ai_loop(bot: Bot, interval_seconds=300):
    from services import ai_interview
    while True:
        for job, name in ((ai_interview.maintenance, "AI suhbatlar nazorati"),
                          (_run_ai_director_report, "direktor AI tahlili")):
            try:
                await job(bot)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("AI: %s da xatolik", name)
        await asyncio.sleep(interval_seconds)

# ---------------- KUNLIK DAM OLISH: 17:00 RAHBARGA SO'ROV ----------------
async def _run_dayoff_prompt(bot: Bot):
    now = now_tk()
    hhmm = await q.get_setting("dayoff_prompt_time", "17:00")
    if not _time_reached(now, hhmm, "17:00"):
        return
    plan_dt = now + timedelta(days=1)
    plan_date = plan_dt.strftime("%Y-%m-%d")
    flag_key = f"dayoff_prompt_sent:{plan_date}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return
    from handlers.dayoff_plan import (
        weekday_uz, plan_prompt_text, expected_day_status, branch_manager_tg_ids,
    )
    weekday = weekday_uz(plan_dt)
    branches = await q.list_branches()
    for br in branches:
        # Har bir filial uchun reja yaratamiz — rahbari yo'q filial ham
        # hisobotda ko'rinishi uchun (avval o'tkazib yuborilardi).
        plan_id = await q.create_dayoff_plan(br["id"], plan_date, weekday)
        if plan_id is None:
            continue  # allaqachon yaratilgan (qayta yubormaymiz)
        profiles = await q.list_employee_profiles(branch_id=br["id"])
        # Filialning BARCHA xodimini rejaga qo'shamiz: doimiy dam kuni ertangi
        # kunga to'g'ri kelsa 🔴 dam oladi, aks holda 🟢 ishga keladi.
        # Rahbar hammasini ko'rib, kerak bo'lsa tahrirlaydi.
        for p in profiles:
            status = expected_day_status(p.get("rest_day"), weekday)
            await q.add_dayoff_plan_item(
                plan_id, p["user_id"], p.get("full_name"), p.get("position"),
                day_status=status,
            )
        mgr_ids = await branch_manager_tg_ids(br["id"])
        if not profiles:
            # Xodimsiz filialda tasdiqlaydigan ma'lumot yo'q.
            await q.set_dayoff_plan_status(plan_id, "confirmed")
            continue
        if not mgr_ids:
            # Rahbarsiz filialni avtomatik tasdiqlamaymiz: HR hisobotida pending
            # deb ko'rinadi va tasdiqlanmagan ma'lumot rasmiy Excelga kirmaydi.
            continue
        plan = await q.get_dayoff_plan(plan_id)
        items = await q.list_dayoff_plan_items(plan_id)
        for tid in mgr_ids:
            # Xabar id sini saqlaymiz — rahbar tasdiqlagach barcha (so'rov +
            # eslatma) xabarlaridagi tugmalar avtomatik o'chirilishi uchun.
            try:
                msg = await bot.send_message(
                    tid, plan_prompt_text(plan, items),
                    reply_markup=kb.dayoff_plan_edit_kb(plan_id, items),
                )
                await q.add_request_notice("dayoff_plan", plan_id, tid, msg.message_id)
            except Exception:
                pass
        # Eslatma taymerini boshlaymiz — birinchi eslatma ~30 daqiqadan keyin
        await q.set_setting(
            f"dayoff_remind_at:{plan_id}", now.strftime("%Y-%m-%d %H:%M:%S")
        )
    await q.set_setting(flag_key, "1")
    logger.info("Kunlik dam olish so'rovi yuborildi (%s)", plan_date)


async def dayoff_prompt_loop(bot: Bot, interval_seconds=60):
    while True:
        try:
            await _run_dayoff_prompt(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Kunlik dam olish so'rovida xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- KUNLIK DAM OLISH: 08:30 HR GA EXCEL HISOBOT ----------------
async def _run_dayoff_report(bot: Bot):
    now = now_tk()
    hhmm = await q.get_setting("dayoff_report_time", "08:30")
    if not _time_reached(now, hhmm, "08:30"):
        return
    date_iso = now.strftime("%Y-%m-%d")
    flag_key = f"dayoff_report_sent:{date_iso}"
    if str(await q.get_setting(flag_key, "0")) == "1":
        return
    from handlers.dayoff_plan import send_dayoff_report
    ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    if not ids:
        return
    sent = await send_dayoff_report(bot, ids, date_iso, note_empty=False)
    if not sent:
        return  # Telegram xatosida keyingi loop qayta urinadi
    await q.set_setting(flag_key, "1")
    logger.info("Kunlik dam olish hisoboti HR ga yuborildi (%s)", date_iso)


async def dayoff_report_loop(bot: Bot, interval_seconds=60):
    while True:
        try:
            await _run_dayoff_report(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Kunlik dam olish hisobotida xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- KUNLIK DAM OLISH: HAR 30 DAQIQADA TASDIQLASH ESLATMASI ----------------
def _in_quiet_hours(now, start, end):
    """now tungi jim oynada (masalan 22:00–07:00) ekanligini tekshiradi."""
    def mins(s, d):
        try:
            h, m = (s or d).split(":")
            return int(h) * 60 + int(m)
        except (ValueError, AttributeError):
            h, m = d.split(":")
            return int(h) * 60 + int(m)
    cur = now.hour * 60 + now.minute
    s = mins(start, "22:00")
    e = mins(end, "07:00")
    if s == e:
        return False
    if s < e:
        return s <= cur < e
    return cur >= s or cur < e  # yarim tundan o'tadi


async def _run_dayoff_reminders(bot: Bot):
    """Tasdiqlanmagan filial rejalari uchun rahbarga har 30 daqiqada eslatma."""
    now = now_tk()
    if _in_quiet_hours(
        now,
        await q.get_setting("dayoff_reminder_quiet_start", "22:00"),
        await q.get_setting("dayoff_reminder_quiet_end", "07:00"),
    ):
        return
    try:
        interval = int(await q.get_setting("dayoff_reminder_min", "30") or 30)
    except (TypeError, ValueError):
        interval = 30
    from handlers.dayoff_plan import plan_prompt_text, branch_manager_tg_ids
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    for date_iso in (today, tomorrow):
        # Hisobot yuborilgan bo'lsa — o'sha kun uchun eslatma kerak emas
        if str(await q.get_setting(f"dayoff_report_sent:{date_iso}", "0")) == "1":
            continue
        # Hisobotdan chiqarilgan filiallar (Bosh ofis, sklad) uchun tasdiq
        # ixtiyoriy — 17:00 so'rovi boradi, lekin 30 daqiqalik eslatma bormaydi.
        pending = await q.list_dayoff_plans_for_date(
            date_iso, status="pending", in_report=True
        )
        for plan in pending:
            key = f"dayoff_remind_at:{plan['id']}"
            last = await q.get_setting(key, "")
            if last:
                try:
                    last_dt = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
                    if (now - last_dt).total_seconds() < interval * 60:
                        continue
                except ValueError:
                    pass
            mgr_ids = await branch_manager_tg_ids(plan["branch_id"])
            items = await q.list_dayoff_plan_items(plan["id"])
            if not mgr_ids or not items:
                continue
            sent = False
            for tid in mgr_ids:
                try:
                    msg = await bot.send_message(
                        tid, plan_prompt_text(plan, items, reminder=True),
                        reply_markup=kb.dayoff_plan_edit_kb(plan["id"], items),
                    )
                    # Eslatma xabarini ham qayd etamiz — tasdiqlagach o'chadi.
                    await q.add_request_notice(
                        "dayoff_plan", plan["id"], tid, msg.message_id
                    )
                    sent = True
                except Exception:
                    pass
            if sent:
                await q.set_setting(key, now.strftime("%Y-%m-%d %H:%M:%S"))


async def dayoff_reminder_loop(bot: Bot, interval_seconds=120):
    while True:
        try:
            await _run_dayoff_reminders(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Kunlik dam olish eslatmasida xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- TEXNIK ISH: MUDDAT ESLATMALARI ----------------
async def _run_tech_deadline_reminders(bot: Bot):
    """Muddati bugun (due) yoki o'tib ketgan (overdue) topshiriqlar bo'yicha
    ega texnik xodim(lar)ga va HR/Adminga avtomatik eslatma."""
    now = now_tk()
    # Faqat kunduzi (08:00–21:00) bezovta qilamiz
    if not (8 <= now.hour < 21):
        return
    today = now.strftime("%Y-%m-%d")
    tasks = await q.list_tech_tasks_due(today)
    if not tasks:
        return
    hr_admin = set(await q.all_user_tg_ids(role=ROLE_HR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    for task in tasks:
        tid = task["id"]
        overdue = task.get("deadline_at") < today
        marker = "overdue" if overdue else "due"
        if overdue:
            head = f"⏰🚨 <b>Texnik ish muddati O'TIB KETDI — #{tid}</b>"
        else:
            head = f"⏰ <b>Texnik ish muddati BUGUN — #{tid}</b>"
        body = (
            f"{head}\n"
            "━━━━━━━━━━━━\n"
            f"🏢 Filial: {task.get('branch_name') or '-'}\n"
            f"🏷 Kategoriya: {task.get('category') or '-'}\n"
            f"📝 Muammo: {task.get('details') or '-'}\n"
            f"📆 Muddat: {task.get('deadline') or '-'}"
        )
        # Ega texnik xodim (bor bo'lsa) — aks holda barcha texniklar
        targets = set()
        if task.get("tech_tg"):
            targets.add(task["tech_tg"])
        elif task.get("status") == "assigned":
            targets |= set(await q.all_user_tg_ids(role=ROLE_TECH))
        for tid_chat in targets:
            await safe_send(bot, tid_chat, body)
        for tid_chat in hr_admin:
            await safe_send(bot, tid_chat, body)
        await q.mark_tech_deadline_reminded(tid, marker)


async def tech_deadline_loop(bot: Bot, interval_seconds=1800):
    while True:
        try:
            await _run_tech_deadline_reminders(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Texnik muddat eslatmasida xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- TEXNIK ISH: REJALI (TAKRORLANUVCHI) XIZMAT ----------------
async def _run_tech_recurring(bot: Bot):
    """Muddati kelgan rejali shablonlardan avtomatik texnik topshiriq yaratadi."""
    now = now_tk()
    today = now.strftime("%Y-%m-%d")
    due = await q.list_due_tech_recurring(today)
    if not due:
        return
    tech_ids = set(await q.all_user_tg_ids(role=ROLE_TECH))
    for rec in due:
        every = int(rec.get("every_days") or 30)
        # Filial(lar): shablon filialга bog'liq bo'lsa — o'sha; aks holda barcha filial
        if rec.get("branch_id"):
            branches = [{"id": rec["branch_id"], "name": rec.get("branch_name")}]
        else:
            branches = await q.list_branches()
        for br in branches:
            deadline_at = (now.date() + timedelta(days=every)).strftime("%Y-%m-%d")
            tid = await q.add_tech_task({
                "branch_id": br["id"],
                "title": rec.get("title") or "Rejali texnik xizmat",
                "details": rec.get("details") or rec.get("title"),
                "kind": "🔁 Rejali",
                "category": rec.get("category"),
                "priority": "normal",
                "deadline": f"{iso_to_display(deadline_at)} gacha",
                "deadline_at": deadline_at,
                "status": "assigned",
                "assigned_by": rec.get("created_by"),
                "recurring_id": rec["id"],
            })
            task = await q.get_tech_task(tid)
            header = tech_task_text(task, for_tech=True) + (
                "\n\n🔁 Bu — rejali (takrorlanuvchi) texnik xizmat.\n"
                "Ishni boshlaganingizda va tugatganingizda tugmalarni bosing."
            )
            markup = kb.tech_task_actions_kb(tid, "assigned")
            for tid_chat in tech_ids:
                try:
                    msg = await bot.send_message(tid_chat, header, reply_markup=markup)
                    await q.add_request_notice("tech_task", tid, tid_chat, msg.message_id)
                except Exception:
                    pass
            await post_open_tech_task_to_channel(bot, tid)
        # Keyingi safarga suramiz
        next_date = (now.date() + timedelta(days=every)).strftime("%Y-%m-%d")
        await q.bump_tech_recurring(rec["id"], next_date, today)
        logger.info("Rejali texnik xizmat yaratildi (shablon #%s)", rec["id"])


async def tech_recurring_loop(bot: Bot, interval_seconds=3600):
    while True:
        try:
            await _run_tech_recurring(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Rejali texnik xizmatda xatolik")
        await asyncio.sleep(interval_seconds)


# ---------------- ISH VAQTI ESLATMALARI (ish boshi / ish oxiri) ----------------
def _clamp_hm(hh, mm):
    """Soatni 00:00–23:59 oralig'iga keltiradi. «24:00» (yarim tun) => «23:59»,
    aks holda strpt("24:00") ValueError beradi va eslatma hech qachon ketmaydi."""
    h, m = int(hh), int(mm)
    if h >= 24 or (h == 23 and m == 60):
        return "23:59"
    if m >= 60:
        m = 59
    return f"{h:02d}:{m:02d}"


def _parse_work_hours(work_hours):
    """«09:00 - 18:00» dan (start, end) HH:MM. Aniqlanmasa (None, None)."""
    if not work_hours:
        return None, None
    import re
    times = re.findall(r"(\d{1,2}):(\d{2})", work_hours)
    if len(times) < 2:
        return None, None
    return _clamp_hm(*times[0]), _clamp_hm(*times[1])


def _within_window(now_hm, target_hm, window_min=30):
    """now target dan keyin, lekin window_min ichida bo'lsa True.

    Eslatma bir marta yuboriladi (flag orqali); oyna esa bot qayta ishga
    tushsa ham eslatma o'tkazib yuborilmasligi uchun."""
    from datetime import datetime
    try:
        n = datetime.strptime(now_hm, "%H:%M")
        t = datetime.strptime(target_hm, "%H:%M")
    except ValueError:
        return False
    diff = (n - t).total_seconds() / 60
    return 0 <= diff <= window_min


def _shift_hm(hm, minutes):
    """«HH:MM» ni belgilangan daqiqaga suradi. Manfiy — orqaga, musbat — oldinga.
    Natija 00:00–23:59 oralig'ida bo'lsa «HH:MM», tun chegarasidan chiqsa None."""
    from datetime import datetime, timedelta
    try:
        base = datetime.strptime(hm, "%H:%M")
    except (ValueError, TypeError):
        return None
    shifted = base + timedelta(minutes=minutes)
    if shifted.date() != base.date():
        return None  # yarim tundan o'tib ketdi — eslatma yubormaymiz
    return shifted.strftime("%H:%M")


# Verifiks eslatmalari uchun oyna (daqiqa). Kichik — eslatmalar bir-biriga
# qorishib ketmasligi va noto'g'ri vaqtda ketib qolmasligi uchun.
_VERIFIKS_WINDOW = 4

_ATT_IN_TEXT = (
    "⏰ <b>Ish vaqtingiz boshlandi!</b>\n\n"
    "Xayrli, barakali ish tilaymiz! 🌿"
)
_ATT_OUT_TEXT = (
    "🌇 <b>Ish vaqtingiz tugadi!</b>\n\n"
    "Mehnatingiz uchun rahmat. Xayrli dam oling! 🌙"
)

# --- Verifiks (kirish/chiqish qayd etish) eslatmalari ---
_VERIFIKS_IN_BEFORE_TEXT = (
    "⏰ <b>Ish vaqtingiz boshlanishiga 5 daqiqa qoldi!</b>\n\n"
    "Iltimos, <b>Verifiks</b> ilovasini oching va <b>kirish</b> qayd etib qo'ying. ✅\n\n"
    "Kirishni o'z vaqtida belgilashni unutmang."
)
_VERIFIKS_IN_AFTER_TEXT = (
    "❗️ <b>Diqqat!</b>\n\n"
    "Ish vaqtingiz boshlanganiga 5 daqiqa bo'ldi. "
    "<b>Verifiks</b> ilovasidan <b>kirish</b> qilishni esingizdan chiqarmadingizmi?\n\n"
    "Agar hali kirmagan bo'lsangiz, iltimos hoziroq <b>Verifiks</b> ilovasiga kirib qo'ying. ✅"
)
_VERIFIKS_OUT_BEFORE_TEXT = (
    "🌇 <b>Ish vaqtingiz tugashiga 5 daqiqa qoldi!</b>\n\n"
    "<b>Verifiks</b> ilovasidan <b>chiqish</b> qayd etishni esdan chiqarmang. ✅"
)
_VERIFIKS_OUT_AFTER_TEXT = (
    "❓ <b>Ish vaqtingiz tugadi.</b>\n\n"
    "<b>Verifiks</b> ilovasidan <b>chiqish</b> qildingizmi?\n\n"
    "Agar hali chiqmagan bo'lsangiz, iltimos <b>Verifiks</b> ilovasidan chiqishni belgilab qo'ying. ✅"
)


async def _run_attendance_reminders(bot: Bot):
    """Ish boshi/oxiri eslatmasi — faqat oddiy xabar (davomat belgilanmaydi)."""
    now = now_tk()
    now_hm = now.strftime("%H:%M")
    date_iso = now.strftime("%Y-%m-%d")

    # Kuniga bir marta — eski kunlik/oylik «yuborildi» flaglarini tozalaymiz
    # (settings jadvali cheksiz o'sib ketmasligi uchun).
    if str(await q.get_setting("flags_cleaned_on", "")) != date_iso:
        try:
            await q.cleanup_old_flags(date_iso, now.strftime("%Y-%m"))
        except Exception:
            logger.exception("Eski flaglarni tozalashda xatolik")
        await q.set_setting("flags_cleaned_on", date_iso)

    if str(await q.get_setting("att_reminder_enabled", "1")) != "1":
        return
    from handlers.dayoff_plan import weekday_uz, canonical_weekday
    today = weekday_uz(now)

    profiles = await q.list_employee_profiles()
    # ⚙️ Xodim o'zi o'chirgan eslatmalar (Sozlamalar: Verifiks / ish vaqti xabari)
    opt_outs = await q.reminder_opt_outs()
    branch_wh = {}  # branch_id -> work_hours (kesh)
    for p in profiles:
        tg = p.get("tg_id")
        if not tg:
            continue
        prefs = opt_outs.get(tg) or {"verifix": True, "work": True}
        if not prefs["verifix"] and not prefs["work"]:
            continue
        # Dam olish kuni bo'lsa — eslatma yubormaymiz
        if canonical_weekday(p.get("rest_day")) == today:
            continue
        wh = p.get("work_hours")
        if not wh:
            bid = p.get("branch_id")
            if bid not in branch_wh:
                br = await q.get_branch(bid) if bid else None
                branch_wh[bid] = (br or {}).get("work_hours")
            wh = branch_wh[bid]
        start, end = _parse_work_hours(wh)

        # --- Ish boshi eslatmasi ---
        if prefs["work"] and start and _within_window(now_hm, start):
            flag = f"att_in_rem:{date_iso}:{tg}"
            if str(await q.get_setting(flag, "0")) != "1":
                await safe_send(bot, tg, _ATT_IN_TEXT)
                await q.set_setting(flag, "1")

        # --- Ish oxiri eslatmasi ---
        if prefs["work"] and end and _within_window(now_hm, end):
            flag = f"att_out_rem:{date_iso}:{tg}"
            if str(await q.get_setting(flag, "0")) != "1":
                await safe_send(bot, tg, _ATT_OUT_TEXT)
                await q.set_setting(flag, "1")

        # --- Verifiks eslatmalari (kirish/chiqish qayd etish) ---
        # Har biri o'z target vaqtiga (ish boshi/oxiridan ±5 daqiqa) yetganda
        # bir marta yuboriladi. Kichik oyna — noto'g'ri vaqtda ketib qolmasin.
        for suffix, target, text in (
            ("vf_in_before", _shift_hm(start, -5), _VERIFIKS_IN_BEFORE_TEXT),
            ("vf_in_after",  _shift_hm(start, 5),  _VERIFIKS_IN_AFTER_TEXT),
            ("vf_out_before", _shift_hm(end, -5),  _VERIFIKS_OUT_BEFORE_TEXT),
            ("vf_out_after",  _shift_hm(end, 5),   _VERIFIKS_OUT_AFTER_TEXT),
        ):
            if not prefs["verifix"] or not target:
                continue
            if not _within_window(now_hm, target, _VERIFIKS_WINDOW):
                continue
            flag = f"{suffix}:{date_iso}:{tg}"
            if str(await q.get_setting(flag, "0")) != "1":
                await safe_send(bot, tg, text)
                await q.set_setting(flag, "1")


async def attendance_reminder_loop(bot: Bot, interval_seconds=60):
    while True:
        try:
            await _run_attendance_reminders(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Davomat eslatmalarida xatolik")
        await asyncio.sleep(interval_seconds)
