"""Gulnora Farm — HR / Ishga qabul qilish Telegram boti.

Ishga tushirish:
    1. python -m venv venv && venv\\Scripts\\activate   (Windows)
    2. pip install -r requirements.txt
    3. .env.example dan .env yarating va BOT_TOKEN, SUPER_ADMINS ni to'ldiring
    4. python bot.py
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher, BaseMiddleware
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand, BotCommandScopeAllPrivateChats, CallbackQuery, MenuButtonWebApp, WebAppInfo,
)

from config import BOT_TOKEN, SUPER_ADMINS, DB_PATH, MINIAPP_URL
from database.db import init_db
from database.fsm_storage import SQLiteStorage, default_fsm_path
from aiogram.fsm.storage.memory import SimpleEventIsolation
from services import drafts
from database import queries as q
from handlers import register_all
import keyboards as kb
from keyboards import MENU_ESCAPE_BUTTONS
from i18n import norm_lang
from utils import PROFILE_UPDATE_NOTICE
from services.reminders import (
    interview_reminder_loop, probation_reminder_loop,
    advance_prompt_loop, it_report_loop, dayoff_prompt_loop, dayoff_report_loop,
    dayoff_reminder_loop,
    attendance_reminder_loop, salary_report_loop,
    tech_deadline_loop, tech_recurring_loop, monthly_reports_loop,
    finance_loop, ai_loop, it_events_loop,
)


class BlockMiddleware(BaseMiddleware):
    """Bloklangan foydalanuvchilarning barcha so'rovlarini to'xtatadi."""

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user and user.id not in SUPER_ADMINS:
            try:
                if await q.is_user_blocked(user.id):
                    return None
            except Exception:
                pass
        return await handler(event, data)

class ProfileUpdateMiddleware(BaseMiddleware):
    """Admin «🔄 Ma'lumotlarni yangilash» ni ishga tushirgan bo'lsa — xodim
    ma'lumotlarini yangilamaguncha botning boshqa bo'limlariga kirmaydi.

    Faqat «Gulnora Farm hodimi» anketasi (StaffReg) va yangilash tugmalari
    o'tkaziladi. Admin/HR/IT belgilanmaydi — ular kampaniyani boshqaradi."""

    ALLOWED_CALLBACKS = {"profupd_start", "sreg_confirm", "sreg_cancel",
                         "draft_restart:staff_update"}

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)
        try:
            if not await q.needs_profile_update(user.id):
                return await handler(event, data)
        except Exception:
            return await handler(event, data)

        state = data.get("state")
        current = await state.get_state() if state else None
        if current and current.startswith("StaffReg:"):
            return await handler(event, data)  # anketa to'ldirilmoqda
        if isinstance(event, CallbackQuery):
            if event.data in self.ALLOWED_CALLBACKS:
                return await handler(event, data)
            await event.answer(
                "🔄 Avval ma'lumotlaringizni yangilang.", show_alert=True
            )
            return None
        # Yarim qolgan boshqa oqim bo'lsa — tozalaymiz (aks holda qulflanib qoladi).
        # Ishga ariza bo'lsa javoblari qoralamada qoladi.
        if current and state:
            await drafts.save_state(user.id, current, await state.get_data())
            await state.clear()
        await event.answer(
            PROFILE_UPDATE_NOTICE, reply_markup=kb.profile_update_start_kb()
        )
        return None


class FormConfigMiddleware(BaseMiddleware):
    """📝 Anketa sozlamalari (savollar, tugmalar, smenalar) — admin/HR Mini App'da
    o'zgartirsa ham bot bir necha soniyada yangisini ishlatadi (TTL kesh)."""

    async def __call__(self, handler, event, data):
        from services import form_config
        await form_config.refresh()
        return await handler(event, data)


class LangMiddleware(BaseMiddleware):
    """Har bir handlerga foydalanuvchi tilini (`lang`) uzatadi.

    Handler `lang: str` parametrini qabul qilsa — o'sha tilda javob beradi.
    Til tanlanmagan bo'lsa standart til (o'zbekcha) ishlatiladi."""

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        lang = None
        if user:
            try:
                lang = await q.get_user_lang(user.id)
            except Exception:
                lang = None
        data["lang"] = norm_lang(lang)
        data["lang_chosen"] = bool(lang)
        return await handler(event, data)


class MenuEscapeMiddleware(BaseMiddleware):
    """Asosiy menyu tugmasi bosilsa — yarim qolgan anketani (FSM) bekor qiladi.

    Aks holda, masalan, xodim anketani tugatmay «⏸ Tanaffus» ni bossa, tugma
    matni ochiq savolga javob sifatida qabul qilinib, tugma ishlamay qolardi."""

    async def __call__(self, handler, event, data):
        text = getattr(event, "text", None)
        state = data.get("state")
        if text and text in MENU_ESCAPE_BUTTONS and state is not None:
            current = await state.get_state()
            if current is not None and not await self._is_answer(current, text):
                # Yarim anketa o'chmasin — qoralama sifatida saqlanadi
                await drafts.save_state(state.key.user_id, current, await state.get_data())
                await state.clear()
                # aiogram holatni (raw_state) bu middleware'dan OLDIN o'qib qo'ygan.
                # Uni ham tozalamasak, eski holat handleri baribir ishlab ketadi va
                # tozalangan anketaga javob yoziladi (ism/telefon yo'qoladi).
                data["raw_state"] = None
        return await handler(event, data)

    @staticmethod
    async def _is_answer(current_state, text):
        """Matn shu holatda kutilayotgan javob (masalan lavozim tanlovi)mi?"""
        if current_state not in kb.MENU_TEXT_ANSWER_STATES:
            return False
        if text in kb.position_answer_texts():
            return True
        try:
            return text in kb.position_answer_texts(await q.list_position_names())
        except Exception:
            return False


BOT_COMMANDS = [
    BotCommand(command="start", description="🏠 Botni ishga tushirish"),
    BotCommand(command="app", description="📱 Ilovani ochish (Mini App)"),
]


async def setup_bot_commands(bot: Bot):
    """Telegram menyusidagi komandalar ro'yxatini kod orqali o'rnatadi.

    BotFather kerak emas — bot har safar ishga tushganda ro'yxat yangilanadi.
    MINIAPP_URL bo'lsa, chat yonidagi menyu tugmasi «📱 Ilova» bo'ladi (Mini App)."""
    await bot.set_my_commands(
        BOT_COMMANDS, scope=BotCommandScopeAllPrivateChats()
    )
    if MINIAPP_URL:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="📱 Ilova", web_app=WebAppInfo(url=MINIAPP_URL))
        )
        logger.info("Mini App menyu tugmasi o'rnatildi: %s", MINIAPP_URL)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("hrbot")


async def main():
    await init_db()
    logger.info("Ma'lumotlar bazasi tayyor.")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    # Anketa holati diskda — deploy/restartdan keyin yarim anketa yo'qolmaydi
    fsm_storage = SQLiteStorage(default_fsm_path(DB_PATH))
    # Bitta foydalanuvchining xabarlari ketma-ket ishlanadi — albom qilib yuborilgan
    # pasport (oldi+orqa) bir vaqtda kelib, bittasi yo'qolib qolmasin.
    dp = Dispatcher(storage=fsm_storage, events_isolation=SimpleEventIsolation())
    dp.update.outer_middleware(BlockMiddleware())
    # Til hamma joyda kerak — eng birinchi bo'lib aniqlanadi
    dp.message.outer_middleware(LangMiddleware())
    dp.callback_query.outer_middleware(LangMiddleware())
    # Anketa savollari/tugmalari — bazadagi tahrirlangan holat (5 soniyalik kesh)
    dp.message.outer_middleware(FormConfigMiddleware())
    dp.callback_query.outer_middleware(FormConfigMiddleware())
    # Yangilash talabi menyu tugmalaridan oldin tekshiriladi
    dp.message.outer_middleware(ProfileUpdateMiddleware())
    dp.callback_query.outer_middleware(ProfileUpdateMiddleware())
    dp.message.outer_middleware(MenuEscapeMiddleware())
    register_all(dp)

    me = await bot.get_me()
    logger.info("Bot ishga tushdi: @%s", me.username)

    try:
        await setup_bot_commands(bot)
        logger.info("Komandalar menyusi o'rnatildi: %s",
                    ", ".join("/" + c.command for c in BOT_COMMANDS))
    except Exception as e:  # tarmoq xatosi bot ishga tushishiga to'sqinlik qilmasin
        logger.warning("Komandalar menyusini o'rnatib bo'lmadi: %s", e)

    await bot.delete_webhook(drop_pending_updates=True)
    reminder_task = asyncio.create_task(interview_reminder_loop(bot))
    probation_task = asyncio.create_task(probation_reminder_loop(bot))
    advance_task = asyncio.create_task(advance_prompt_loop(bot))
    it_report_task = asyncio.create_task(it_report_loop(bot))
    dayoff_prompt_task = asyncio.create_task(dayoff_prompt_loop(bot))
    dayoff_report_task = asyncio.create_task(dayoff_report_loop(bot))
    dayoff_reminder_task = asyncio.create_task(dayoff_reminder_loop(bot))
    attendance_reminder_task = asyncio.create_task(attendance_reminder_loop(bot))
    salary_report_task = asyncio.create_task(salary_report_loop(bot))
    tech_deadline_task = asyncio.create_task(tech_deadline_loop(bot))
    tech_recurring_task = asyncio.create_task(tech_recurring_loop(bot))
    monthly_reports_task = asyncio.create_task(monthly_reports_loop(bot))
    finance_task = asyncio.create_task(finance_loop(bot))
    ai_task = asyncio.create_task(ai_loop(bot))
    it_events_task = asyncio.create_task(it_events_loop(bot))
    try:
        await dp.start_polling(bot)
    finally:
        for task in (reminder_task, probation_task, advance_task,
                     it_report_task, dayoff_prompt_task, dayoff_report_task,
                     dayoff_reminder_task, attendance_reminder_task,
                     salary_report_task, tech_deadline_task, tech_recurring_task,
                     monthly_reports_task, finance_task, ai_task,
                     it_events_task):
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        await fsm_storage.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")
