"""Anketa qoralamalari — Telegram ID bo'yicha qulay yordamchilar.

Qoralama `form_drafts` jadvalida (users.id bo'yicha) turadi; bot handlerlari va
middleware'lar Telegram ID bilan ishlaydi, shuning uchun bu yerda o'giriladi.
"""
import logging

from database import queries as q
from services import forms

logger = logging.getLogger("hrbot.drafts")


async def _uid(tg_id):
    if not tg_id:
        return None
    user = await q.get_user(tg_id)
    return user["id"] if user else None


async def save(tg_id, form, data):
    """Qoralamani yozadi. Xato anketa oqimini to'xtatmasligi kerak — faqat log."""
    if not form:
        return
    try:
        uid = await _uid(tg_id)
        if uid:
            await q.save_form_draft(uid, form, forms.draft_payload(data))
    except Exception:
        logger.exception("Qoralamani saqlab bo'lmadi (tg=%s, form=%s)", tg_id, form)


async def load(tg_id, form):
    uid = await _uid(tg_id)
    return await q.get_form_draft(uid, form) if uid else None


async def delete(tg_id, form):
    try:
        uid = await _uid(tg_id)
        if uid:
            await q.delete_form_draft(uid, form)
    except Exception:
        logger.exception("Qoralamani o'chirib bo'lmadi (tg=%s, form=%s)", tg_id, form)


async def save_state(tg_id, raw_state, data):
    """FSM holatidan qoralama turini aniqlab saqlaydi (menyuga chiqib ketilganda).

    Faqat haqiqiy javob bo'lsa yoziladi — bo'sh anketa eski qoralamani o'chirmasin."""
    form = forms.form_of(raw_state, data)
    if form and forms.has_progress(form, data):
        await sync(tg_id, form, data)


# FSM ichida «oxirgi sinxronlangan holat» nusxasi. Qoralamaga yozilmaydi
# (draft_payload dict qiymatlarni tashlaydi).
SYNC_KEY = "_synced"
_MISSING = object()


async def sync(tg_id, form, fsm_data):
    """Bot FSM ↔ qoralama sinxroni. Birlashgan ma'lumotni qaytaradi va saqlaydi.

    Faqat bot OXIRGI sinxrondan beri o'zgartirgan kalitlar qoralama ustiga
    yoziladi; qolgani qoralamadan olinadi. Shunda:
      * Mini App'da o'zgartirilgan javob botdagi eski qiymat bilan bosilmaydi;
      * Mini App'da «Boshidan boshlash» bosilsa (qoralama o'chdi) — bot eski
        javoblarni qaytarib yozmaydi."""
    fsm_data = dict(fsm_data or {})
    snapshot = fsm_data.pop(SYNC_KEY, None)
    draft = await load(tg_id, form)
    if snapshot is None or draft is None and not snapshot:
        merged = {**(draft or {}), **fsm_data}       # birinchi sinxron — bot ustun
    else:
        changed = {k: v for k, v in fsm_data.items() if snapshot.get(k, _MISSING) != v}
        merged = {**(draft or {}), **changed}
    await save(tg_id, form, merged)
    return {**merged, SYNC_KEY: forms.draft_payload(merged)}


async def merge_into(tg_id, form, fsm_data):
    """Eski nom — `sync` ga qarang (saqlab ham qo'yadi)."""
    return await sync(tg_id, form, fsm_data)
