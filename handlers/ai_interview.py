"""🤖 AI saralash suhbati — bot tomoni.

  * «▶️ Boshlash / Davom etish» (aiiv:start) — suhbat ochiladi, AIInterview.chat holati;
  * nomzod matn yoki 🎙 ovozli javob yozadi — keyingi savol shu yerda chiqadi;
  * «⏹ Yakunlash» (aiiv:end) — bor javoblar bilan baholanadi;
  * zaxiradan vakansiya taklifi: «✅ Qiziqaman / ❌ Yo'q» (pool:yes|no).

Yozishma bazada saqlanadi — nomzod botda boshlab ilovada davom ettirishi mumkin (va aksincha).
"""
import asyncio
import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatAction
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import ai_queries as aq
from services import ai_client as ai
from services import ai_insights
from services import ai_interview as svc
from states import AIInterview
from utils import esc

logger = logging.getLogger("hrbot.ai")
router = Router()


async def _typing_loop(bot, chat_id, stop):
    while not stop.is_set():
        try:
            await bot.send_chat_action(chat_id, ChatAction.TYPING)
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop.wait(), 4.5)
        except asyncio.TimeoutError:
            pass


async def _with_typing(bot, chat_id, coro):
    """AI javob yozguncha «yozmoqda…» ko'rinib turadi."""
    stop = asyncio.Event()
    task = asyncio.create_task(_typing_loop(bot, chat_id, stop))
    try:
        return await coro
    finally:
        stop.set()
        task.cancel()


def _iid(data):
    try:
        return int(data.split(":")[2])
    except (IndexError, ValueError):
        return None


@router.callback_query(F.data.startswith("aiiv:start:"))
async def iv_start(call: CallbackQuery, state: FSMContext, bot: Bot):
    iid = _iid(call.data)
    tg = call.from_user.id
    await call.answer()
    try:
        iv, reply = await _with_typing(bot, tg, svc.start(iid, tg, "bot"))
    except svc.InterviewError as e:
        if e.code == "ai":
            # Javoblar saqlanadi — nomzod yozishda davom etsa, keyingi savol keyin chiqadi
            await state.set_state(AIInterview.chat)
            await state.set_data({"ai_iid": iid})
        await call.message.answer(esc(e.message))
        return
    await state.set_state(AIInterview.chat)
    await state.set_data({"ai_iid": iid})
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    text = reply or (iv["messages"][-1]["text"] if iv["messages"] else "")
    if text:
        await call.message.answer(esc(text), reply_markup=svc.chat_kb(iid, iv.get("lang")))


@router.callback_query(F.data.startswith("aiiv:end:"))
async def iv_end(call: CallbackQuery, state: FSMContext, bot: Bot):
    iid = _iid(call.data)
    try:
        iv = await svc.finish_early(iid, call.from_user.id, "bot")
    except svc.InterviewError as e:
        await state.clear()
        await call.answer(e.message, show_alert=True)
        return
    await state.clear()
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(esc(iv["messages"][-1]["text"]))
    if iv["status"] == "finished":
        svc.spawn_evaluation(bot, iid)


async def _answer(message: Message, state: FSMContext, bot: Bot, text, voice=False):
    iid = (await state.get_data()).get("ai_iid")
    if not iid:
        await state.clear()
        return
    try:
        res = await _with_typing(bot, message.chat.id,
                                 svc.answer(iid, message.from_user.id, text, "bot", voice))
    except svc.InterviewError as e:
        if e.code in ("closed", "not_found"):
            await state.clear()
        await message.answer(esc(e.message))
        return
    iv = res["interview"]
    lang = iv.get("lang") or "uz"
    if res["delayed"]:
        await message.answer(svc.tx(lang, "delay"),
                             reply_markup=svc.invite_kb(iid, lang, started=True))
        return
    if res["finished"]:
        await state.clear()
        await message.answer(esc(res["reply"]))
        svc.spawn_evaluation(bot, iid)
        return
    await message.answer(esc(res["reply"]), reply_markup=svc.chat_kb(iid, lang))


@router.message(AIInterview.chat, F.text)
async def iv_text(message: Message, state: FSMContext, bot: Bot):
    await _answer(message, state, bot, message.text)


@router.message(AIInterview.chat, F.voice)
async def iv_voice(message: Message, state: FSMContext, bot: Bot):
    iid = (await state.get_data()).get("ai_iid")
    iv = await aq.get_interview(iid) if iid else None
    lang = (iv or {}).get("lang") or "uz"
    if not await ai.voice_config():
        await message.answer(svc.tx(lang, "voice_off"))
        return
    if (message.voice.duration or 0) > 300:
        await message.answer(svc.tx(lang, "too_long", n=svc.MAX_ANSWER))
        return
    try:
        text = await _with_typing(bot, message.chat.id,
                                  svc.transcribe_voice(bot, message.voice.file_id, ref=iid))
    except Exception as e:
        logger.warning("Ovozni matnga aylantirib bo'lmadi: %s", e)
        text = ""
    if not text:
        await message.answer(svc.tx(lang, "voice_fail"))
        return
    await message.answer(f"🎙 <i>{esc(text[:400])}</i>")
    await _answer(message, state, bot, text[:svc.MAX_ANSWER], voice=True)


@router.message(AIInterview.chat)
async def iv_other(message: Message, state: FSMContext):
    iid = (await state.get_data()).get("ai_iid")
    iv = await aq.get_interview(iid) if iid else None
    await message.answer(svc.tx((iv or {}).get("lang") or "uz", "empty"))


# ---------------- Zaxiradan vakansiya taklifi ----------------
@router.callback_query(F.data.regexp(r"^pool:(yes|no):\d+$"))
async def pool_answer(call: CallbackQuery, bot: Bot):
    _, ans, pid = call.data.split(":")
    res = await ai_insights.answer_invite(bot, int(pid), call.from_user.id, ans == "yes")
    if res is None:
        await call.answer("Taklif topilmadi.", show_alert=True)
        return
    if res is False:
        await call.answer("Javobingiz allaqachon qabul qilingan.", show_alert=True)
        return
    await call.answer("Rahmat!")
    note = ("✅ <b>Javobingiz HR bo'limiga yuborildi — tez orada siz bilan bog'lanamiz.</b>"
            if ans == "yes" else "Rahmat, javobingiz qabul qilindi.")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(note)


async def resume_markup(tg_id):
    """«📄 Mening arizalarim» ostida — tugallanmagan suhbat bo'lsa davom ettirish tugmasi."""
    iv = await aq.open_for_tg(tg_id)
    if not iv:
        return None
    return iv, svc.invite_kb(iv["id"], iv.get("lang") or "uz", started=iv["status"] == "active")
