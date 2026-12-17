"""📝 Anketa savollari va tugmalari — admin va HR uchun bot muharriri.

«📝 Anketa savollari» tugmasi (admin va HR menyusi):
  * 📝 Ishga ariza / 🏢 Xodim ro'yxati → savollar ro'yxati → savol:
      - savol matnini o'zgartirish (o'zbekcha / ruscha) yoki standartga qaytarish;
      - savol ostidagi tugmalar: matnini o'zgartirish, qo'shish, o'chirish, tartibi;
  * 🕒 Smenalar va ish vaqti — xodim ro'yxatidagi smenalar (nomi, tayyor vaqtlari).

Hamma o'zgarish `services/form_config` orqali saqlanadi — Mini App bilan bitta
sozlama, shuning uchun botda yoki ilovada qilingan tahrir ikkalasida ham ko'rinadi.
Callback ma'lumotlari: fc:<amal>:... (anketa: a — ariza, s — xodim ro'yxati).
"""
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import i18n
import keyboards as kb
from config import SUPER_ADMINS
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_DIRECTOR, ROLE_HR
from services import form_config as fc
from services import forms
from states import FormCfgEdit
from utils import esc

router = Router()
logger = logging.getLogger("hrbot.formcfg")

FORM_CODES = {"a": forms.APPLY, "s": forms.STAFF}
FORM_TITLES = {"a": "📝 Ishga ariza", "s": "🏢 Xodim ro'yxati"}
LANG_TITLES = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Ruscha"}
SAME_AS_UZ = "-"


# ================= RUXSAT =================
async def _me(tg_id):
    """Admin/HR bo'lsa — foydalanuvchi, aks holda None."""
    u = await q.get_user(tg_id)
    if tg_id in SUPER_ADMINS or (u and u.get("role") in (ROLE_ADMIN, ROLE_HR, ROLE_DIRECTOR)):
        return u or {"full_name": str(tg_id)}
    return None


def _actor(tg_id, u):
    return {"tg_id": tg_id, "name": (u or {}).get("full_name") or str(tg_id)}


async def _guard(call: CallbackQuery):
    me = await _me(call.from_user.id)
    if not me:
        await call.answer("⛔ Faqat admin va HR uchun.", show_alert=True)
    return me


async def _show(call: CallbackQuery, text, markup):
    """Joriy xabarni yangilaydi (bo'lmasa — yangi xabar)."""
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except Exception:
        await call.message.answer(text, reply_markup=markup)


def _clip(text, n=60):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 1] + "…"


# ================= BOSH SAHIFA =================
def _home():
    b = InlineKeyboardBuilder()
    b.button(text="📝 Ishga ariza savollari", callback_data="fc:f:a")
    b.button(text="🏢 Xodim ro'yxati savollari", callback_data="fc:f:s")
    b.button(text="🕒 Smenalar va ish vaqti", callback_data="fc:sh")
    b.adjust(1)
    text = (
        "📝 <b>Anketa savollari va tugmalari</b>\n"
        "━━━━━━━━━━━━━━━━\n"
        "Nomzod <b>ishga ariza</b> topshirganda va xodim <b>Gulnora Farm hodimi</b> "
        "sifatida ro'yxatdan o'tganda chiqadigan:\n"
        "• savollar matnini (o'zbekcha va ruscha),\n"
        "• savol ostidagi tugmalarni,\n"
        "• smenalar va ularning ish vaqtini (nechidan nechigacha)\n"
        "shu yerda o'zgartirasiz. O'zgarish botda ham, ilovada ham darrov ishlaydi.\n\n"
        "Nimani o'zgartiramiz? 👇"
    )
    return text, b.as_markup()


@router.message(F.text == kb.FORMCFG_BTN)
async def fc_entry(message: Message, state: FSMContext):
    if not await _me(message.from_user.id):
        return
    await state.clear()
    text, markup = _home()
    await message.answer(text, reply_markup=markup)
    app_kb = kb.miniapp_route_kb("📱 Ilovada tahrirlash", "hr/forms")
    if app_kb:
        await message.answer("⚡ Ilovada tahrirlash qulayroq — hamma tugma bitta ekranda.",
                             reply_markup=app_kb)


@router.callback_query(F.data == "fc:home")
async def fc_home(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    text, markup = _home()
    await _show(call, text, markup)
    await call.answer()


# ================= SAVOLLAR RO'YXATI =================
def _form_view(code):
    form = FORM_CODES[code]
    b = InlineKeyboardBuilder()
    for num, st in enumerate(forms.steps(form), 1):
        mark = ""
        if forms.is_custom_prompt(form, st.key, "uz") or forms.is_custom_prompt(form, st.key, "ru"):
            mark += " ✏️"
        group = fc.step_group(form, st)
        if (group in i18n.CHOICES and fc.is_custom_group(group)) or \
                (group in ("staff_shifts", "staff_hours") and fc.staff_shifts_custom()):
            mark += " 🔘"
        b.button(text=_clip(f"{num}. {st.label_uz}{mark}", 60),
                 callback_data=f"fc:q:{code}:{st.key}")
    b.button(text="⬅️ Orqaga", callback_data="fc:home")
    b.adjust(1)
    text = (f"{FORM_TITLES[code]} — <b>savollar</b>\n\n"
            "Savolni tanlang: matnini yoki tugmalarini o'zgartirasiz.\n"
            "✏️ — savol matni o'zgartirilgan · 🔘 — tugmalari o'zgartirilgan")
    return text, b.as_markup()


@router.callback_query(F.data.regexp(r"^fc:f:[as]$"))
async def fc_form(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    text, markup = _form_view(call.data.split(":")[2])
    await _show(call, text, markup)
    await call.answer()


# ================= BITTA SAVOL =================
def _question_view(code, key):
    form = FORM_CODES[code]
    st = forms.get_step(form, key)
    if st is None:
        return None, None
    num = [s.key for s in forms.steps(form)].index(key) + 1
    group = fc.step_group(form, st)
    lines = [f"{FORM_TITLES[code]} · <b>{num}-savol</b>", f"<b>{esc(st.label_uz)}</b>", ""]
    custom = False
    for lang in ("uz", "ru"):
        own = fc.question(form, key, lang)
        custom = custom or bool(own)
        state_mark = "✏️ o'zgartirilgan" if own else "📄 standart"
        shown = own or forms.default_prompt(form, key, lang)
        lines.append(f"{LANG_TITLES[lang]} ({state_mark}):")
        lines.append(f"<i>{esc(_clip(shown, 700))}</i>")
        lines.append("")
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Savol matni (o'zbekcha)", callback_data=f"fc:qe:{code}:{key}:uz")
    b.button(text="✏️ Savol matni (ruscha)", callback_data=f"fc:qe:{code}:{key}:ru")
    if custom:
        b.button(text="↩️ Standart matnga qaytarish", callback_data=f"fc:qr:{code}:{key}")
    if group in i18n.CHOICES:
        opts = i18n.options(group)
        lines.append(f"🔘 <b>Tugmalar</b> ({len(opts)} ta): "
                     + esc(", ".join(o["uz"] for o in opts)))
        b.button(text=f"🔘 Tugmalarni o'zgartirish ({len(opts)})",
                 callback_data=f"fc:g:{code}:{key}")
    elif group in ("staff_shifts", "staff_hours"):
        lines.append("🕒 <b>Smenalar va ish vaqti:</b>\n" + esc(fc.shift_lines("uz")))
        b.button(text="🕒 Smenalar va ish vaqtini o'zgartirish", callback_data="fc:sh")
    else:
        note = fc.editor_model("uz")["forms"][fc.form_key(form)][num - 1].get("options_note")
        if note:
            lines.append(f"🔘 Tugmalar: <i>{esc(note)}</i>")
    b.button(text="⬅️ Savollar ro'yxati", callback_data=f"fc:f:{code}")
    b.adjust(1)
    return "\n".join(lines), b.as_markup()


async def _send_question(target: Message, code, key, edit_call=None):
    text, markup = _question_view(code, key)
    if text is None:
        return
    if edit_call is not None:
        await _show(edit_call, text, markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.callback_query(F.data.startswith("fc:q:"))
async def fc_question(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    _, _, code, key = call.data.split(":", 3)
    if code not in FORM_CODES or forms.get_step(FORM_CODES[code], key) is None:
        await call.answer("Savol topilmadi.", show_alert=True)
        return
    await _send_question(call.message, code, key, edit_call=call)
    await call.answer()


@router.callback_query(F.data.startswith("fc:qe:"))
async def fc_question_edit(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    _, _, code, key, lang = call.data.split(":", 4)
    form = FORM_CODES.get(code)
    if not form or forms.get_step(form, key) is None or lang not in ("uz", "ru"):
        await call.answer("Savol topilmadi.", show_alert=True)
        return
    current = fc.question(form, key, lang) or forms.default_prompt(form, key, lang)
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "q", "c": code, "k": key, "lang": lang})
    await call.message.answer(
        f"✏️ <b>Yangi savol matnini yuboring</b> ({LANG_TITLES[lang]})\n\n"
        f"Hozirgi matn:\n<code>{esc(current)}</code>\n\n"
        "<i>Oddiy matn yozing (emoji ham mumkin). Bot shu matnni so'raydi, ilovada esa "
        "savol sarlavhasi bo'ladi.</i>",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


@router.callback_query(F.data.startswith("fc:qr:"))
async def fc_question_reset(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    _, _, code, key = call.data.split(":", 3)
    form = FORM_CODES.get(code)
    if not form:
        return await call.answer()
    await fc.set_question(form, key, "", "", actor=_actor(call.from_user.id, me))
    await call.answer("↩️ Standart matn tiklandi")
    await _send_question(call.message, code, key, edit_call=call)


# ================= TUGMALAR =================
def _group_of(code, key):
    form = FORM_CODES.get(code)
    st = forms.get_step(form, key) if form else None
    group = fc.step_group(form, st) if st else None
    return group if group in i18n.CHOICES else None


def _group_view(code, key):
    group = _group_of(code, key)
    opts = i18n.options(group)
    locked = group in i18n.LOCKED_CHOICE_GROUPS
    used = fc.editor_model("uz")["groups"][group]["used_in"]
    lines = [f"🔘 <b>{esc(fc.group_title(group))}</b> — tugmalar", ""]
    for i, o in enumerate(opts, 1):
        ru = f"  ·  🇷🇺 {esc(o['ru'])}" if o.get("ru") and o["ru"] != o["uz"] else ""
        lines.append(f"{i}. {esc(o['uz'])}{ru}")
    lines.append("")
    if len(used) > 1:
        lines.append("ℹ️ Bu tugmalar <b>ikkala anketada</b> (ariza va xodim ro'yxati) umumiy.")
    if locked:
        lines.append("🔒 Javob ma'nosi tizimda ishlatiladi — faqat <b>matnini</b> "
                     "o'zgartirish mumkin (qo'shish/o'chirish yo'q).")
    if group == "shift":
        lines.append("💡 Ish vaqtini tugmaning o'ziga yozsangiz bo'ladi, masalan: "
                     "<i>🌞 Ertalabki smena (08:00 - 17:00)</i>.")
    lines.append("O'zgartirish uchun tugmani tanlang 👇")
    b = InlineKeyboardBuilder()
    for i, o in enumerate(opts, 1):
        b.button(text=_clip(f"✏️ {i}. {o['uz']}", 60), callback_data=f"fc:o:{code}:{key}:{o['id']}")
    if not locked and len(opts) < fc.MAX_OPTIONS:
        b.button(text="➕ Tugma qo'shish", callback_data=f"fc:oa:{code}:{key}")
    if fc.is_custom_group(group):
        b.button(text="↩️ Standart tugmalarga qaytarish", callback_data=f"fc:gr:{code}:{key}")
    b.button(text="⬅️ Savolga", callback_data=f"fc:q:{code}:{key}")
    b.adjust(1)
    return "\n".join(lines), b.as_markup()


@router.callback_query(F.data.startswith("fc:g:"))
async def fc_group(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    _, _, code, key = call.data.split(":", 3)
    if not _group_of(code, key):
        await call.answer("Bu savolda tahrirlanadigan tugma yo'q.", show_alert=True)
        return
    text, markup = _group_view(code, key)
    await _show(call, text, markup)
    await call.answer()


@router.callback_query(F.data.startswith("fc:gr:"))
async def fc_group_reset(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    _, _, code, key = call.data.split(":", 3)
    group = _group_of(code, key)
    if not group:
        return await call.answer()
    await fc.reset_options(group, actor=_actor(call.from_user.id, me))
    await call.answer("↩️ Standart tugmalar tiklandi")
    text, markup = _group_view(code, key)
    await _show(call, text, markup)


def _option_view(code, key, oid):
    group = _group_of(code, key)
    opts = i18n.options(group)
    idx = next((i for i, o in enumerate(opts) if o["id"] == oid), None)
    if idx is None:
        return None, None
    o = opts[idx]
    locked = group in i18n.LOCKED_CHOICE_GROUPS
    text = (f"🔘 <b>{esc(fc.group_title(group))}</b> · {idx + 1}-tugma\n\n"
            f"🇺🇿 {esc(o['uz'])}\n🇷🇺 {esc(o.get('ru') or o['uz'])}")
    b = InlineKeyboardBuilder()
    b.button(text="✏️ O'zbekcha matn", callback_data=f"fc:oe:{code}:{key}:{oid}:uz")
    b.button(text="✏️ Ruscha matn", callback_data=f"fc:oe:{code}:{key}:{oid}:ru")
    if idx > 0:
        b.button(text="⬆️ Yuqoriga", callback_data=f"fc:ou:{code}:{key}:{oid}")
    if not locked and len(opts) > 1:
        b.button(text="🗑 O'chirish", callback_data=f"fc:od:{code}:{key}:{oid}")
    b.button(text="⬅️ Tugmalar", callback_data=f"fc:g:{code}:{key}")
    b.adjust(2, 1, 1, 1)
    return text, b.as_markup()


@router.callback_query(F.data.startswith("fc:o:"))
async def fc_option(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    _, _, code, key, oid = call.data.split(":", 4)
    if not _group_of(code, key):
        return await call.answer()
    text, markup = _option_view(code, key, oid)
    if text is None:
        await call.answer("Tugma topilmadi — ro'yxat yangilandi.", show_alert=True)
        text, markup = _group_view(code, key)
    await _show(call, text, markup)
    await call.answer()


async def _save_options(me, tg_id, code, key, new_opts):
    """Guruhni saqlaydi; xato bo'lsa matnini qaytaradi."""
    try:
        await fc.set_options(_group_of(code, key), new_opts, actor=_actor(tg_id, me))
    except fc.Invalid as e:
        return str(e)
    return None


@router.callback_query(F.data.startswith("fc:ou:"))
async def fc_option_up(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    _, _, code, key, oid = call.data.split(":", 4)
    group = _group_of(code, key)
    if not group:
        return await call.answer()
    await fc.refresh(force=True)
    opts = [dict(o) for o in i18n.options(group)]
    idx = next((i for i, o in enumerate(opts) if o["id"] == oid), None)
    if idx:
        opts[idx - 1], opts[idx] = opts[idx], opts[idx - 1]
        err = await _save_options(me, call.from_user.id, code, key, opts)
        if err:
            return await call.answer(err, show_alert=True)
    await call.answer("⬆️ Joyi o'zgardi")
    text, markup = _group_view(code, key)
    await _show(call, text, markup)


@router.callback_query(F.data.startswith("fc:od:"))
async def fc_option_delete(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    _, _, code, key, oid = call.data.split(":", 4)
    group = _group_of(code, key)
    if not group:
        return await call.answer()
    await fc.refresh(force=True)
    opts = [dict(o) for o in i18n.options(group) if o["id"] != oid]
    err = await _save_options(me, call.from_user.id, code, key, opts)
    if err:
        return await call.answer(err, show_alert=True)
    await call.answer("🗑 Tugma o'chirildi")
    text, markup = _group_view(code, key)
    await _show(call, text, markup)


@router.callback_query(F.data.startswith("fc:oe:"))
async def fc_option_edit(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    _, _, code, key, oid, lang = call.data.split(":", 5)
    group = _group_of(code, key)
    o = next((x for x in i18n.options(group) if x["id"] == oid), None) if group else None
    if not o or lang not in ("uz", "ru"):
        return await call.answer("Tugma topilmadi.", show_alert=True)
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "o", "c": code, "k": key, "id": oid, "lang": lang})
    await call.message.answer(
        f"✏️ <b>Tugmaning yangi matnini yuboring</b> ({LANG_TITLES[lang]})\n\n"
        f"Hozir: <code>{esc(o.get(lang) or o['uz'])}</code>\n"
        f"<i>{fc.MAX_LABEL} belgigacha, bir qatorda. Emoji bilan boshlasangiz chiroyli chiqadi "
        "(masalan: 🌞 Ertalabki smena).</i>",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


@router.callback_query(F.data.startswith("fc:oa:"))
async def fc_option_add(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    _, _, code, key = call.data.split(":", 3)
    group = _group_of(code, key)
    if not group or group in i18n.LOCKED_CHOICE_GROUPS:
        return await call.answer("Bu guruhga tugma qo'shib bo'lmaydi.", show_alert=True)
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "oa", "c": code, "k": key, "stage": "uz"})
    await call.message.answer(
        "➕ <b>Yangi tugma</b>\n\n1/2. Tugmaning <b>o'zbekcha</b> matnini yuboring.\n"
        "<i>Masalan: 🌗 Aralash smena</i>",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


# ================= SMENALAR VA ISH VAQTI =================
def _shifts_view():
    shifts = fc.staff_shifts()
    lines = ["🕒 <b>Smenalar va ish vaqti</b> (xodim ro'yxati)", "",
             "Xodim avval smenani, keyin shu smenaning ish vaqtini tanlaydi "
             "(yoki «✏️ Boshqa vaqt» bilan o'zi yozadi).", ""]
    for i, s in enumerate(shifts, 1):
        ru = f"  ·  🇷🇺 {esc(s['ru'])}" if s.get("ru") and s["ru"] != s["uz"] else ""
        lines.append(f"{i}. <b>{esc(s['uz'])}</b>{ru}\n    ⏰ {esc(' / '.join(s['hours']))}")
    lines.append("\nO'zgartirish uchun smenani tanlang 👇")
    b = InlineKeyboardBuilder()
    for i, s in enumerate(shifts, 1):
        b.button(text=_clip(f"✏️ {i}. {s['uz']}", 60), callback_data=f"fc:s:{s['id']}")
    if len(shifts) < fc.MAX_SHIFTS:
        b.button(text="➕ Smena qo'shish", callback_data="fc:sa")
    if fc.staff_shifts_custom():
        b.button(text="↩️ Standart smenalarga qaytarish", callback_data="fc:sr")
    b.button(text="⬅️ Orqaga", callback_data="fc:home")
    b.adjust(1)
    return "\n".join(lines), b.as_markup()


def _shift_view(sid):
    shifts = fc.staff_shifts()
    idx = next((i for i, s in enumerate(shifts) if s["id"] == sid), None)
    if idx is None:
        return None, None
    s = shifts[idx]
    text = (f"🕒 <b>{idx + 1}-smena</b>\n\n"
            f"🇺🇿 {esc(s['uz'])}\n🇷🇺 {esc(s.get('ru') or s['uz'])}\n\n"
            f"⏰ Tayyor ish vaqtlari:\n" + "\n".join(f"• {esc(h)}" for h in s["hours"]))
    b = InlineKeyboardBuilder()
    b.button(text="✏️ Nomi (o'zbekcha)", callback_data=f"fc:se:{sid}:uz")
    b.button(text="✏️ Nomi (ruscha)", callback_data=f"fc:se:{sid}:ru")
    b.button(text="⏰ Ish vaqtlarini o'zgartirish", callback_data=f"fc:sh_h:{sid}")
    if idx > 0:
        b.button(text="⬆️ Yuqoriga", callback_data=f"fc:su:{sid}")
    if len(shifts) > 1:
        b.button(text="🗑 Smenani o'chirish", callback_data=f"fc:sd:{sid}")
    b.button(text="⬅️ Smenalar", callback_data="fc:sh")
    b.adjust(2, 1, 1, 1, 1)
    return text, b.as_markup()


@router.callback_query(F.data == "fc:sh")
async def fc_shifts(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    text, markup = _shifts_view()
    await _show(call, text, markup)
    await call.answer()


@router.callback_query(F.data.startswith("fc:s:"))
async def fc_shift(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.clear()
    text, markup = _shift_view(call.data.split(":", 2)[2])
    if text is None:
        await call.answer("Smena topilmadi — ro'yxat yangilandi.", show_alert=True)
        text, markup = _shifts_view()
    await _show(call, text, markup)
    await call.answer()


async def _save_shifts(me, tg_id, shifts):
    try:
        await fc.set_shifts(shifts, actor=_actor(tg_id, me))
    except fc.Invalid as e:
        return str(e)
    return None


@router.callback_query(F.data == "fc:sr")
async def fc_shifts_reset(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    updated = await fc.reset_shifts(actor=_actor(call.from_user.id, me))
    await call.answer("↩️ Standart smenalar tiklandi"
                      + (f" · {updated} ta xodim ish vaqti yangilandi" if updated else ""))
    text, markup = _shifts_view()
    await _show(call, text, markup)


@router.callback_query(F.data.startswith("fc:su:"))
async def fc_shift_up(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    sid = call.data.split(":", 2)[2]
    await fc.refresh(force=True)
    shifts = fc.staff_shifts()
    idx = next((i for i, s in enumerate(shifts) if s["id"] == sid), None)
    if idx:
        shifts[idx - 1], shifts[idx] = shifts[idx], shifts[idx - 1]
        err = await _save_shifts(me, call.from_user.id, shifts)
        if err:
            return await call.answer(err, show_alert=True)
    await call.answer("⬆️ Joyi o'zgardi")
    text, markup = _shifts_view()
    await _show(call, text, markup)


@router.callback_query(F.data.startswith("fc:sd:"))
async def fc_shift_delete(call: CallbackQuery):
    me = await _guard(call)
    if not me:
        return
    sid = call.data.split(":", 2)[2]
    await fc.refresh(force=True)
    shifts = [s for s in fc.staff_shifts() if s["id"] != sid]
    err = await _save_shifts(me, call.from_user.id, shifts)
    if err:
        return await call.answer(err, show_alert=True)
    await call.answer("🗑 Smena o'chirildi")
    text, markup = _shifts_view()
    await _show(call, text, markup)


@router.callback_query(F.data.startswith("fc:se:"))
async def fc_shift_name_edit(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    _, _, sid, lang = call.data.split(":", 3)
    s = next((x for x in fc.staff_shifts() if x["id"] == sid), None)
    if not s or lang not in ("uz", "ru"):
        return await call.answer("Smena topilmadi.", show_alert=True)
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "sn", "id": sid, "lang": lang})
    await call.message.answer(
        f"✏️ <b>Smenaning yangi nomini yuboring</b> ({LANG_TITLES[lang]})\n\n"
        f"Hozir: <code>{esc(s.get(lang) or s['uz'])}</code>\n"
        "<i>Masalan: ☀️ Kunduzgi smena</i>",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


HOURS_HELP = ("<i>Bir yoki bir nechta vaqtni vergul bilan yozing.\n"
              "Masalan: <code>08:00 - 17:00, 09:00 - 18:00</code>\n"
              "Qisqa yozsangiz ham bo'ladi: <code>8-17</code></i>")


@router.callback_query(F.data.startswith("fc:sh_h:"))
async def fc_shift_hours_edit(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    sid = call.data.split(":", 2)[2]
    s = next((x for x in fc.staff_shifts() if x["id"] == sid), None)
    if not s:
        return await call.answer("Smena topilmadi.", show_alert=True)
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "sh", "id": sid})
    await call.message.answer(
        f"⏰ <b>{esc(s['uz'])}</b> — ish vaqtlarini yuboring (nechidan nechigacha)\n\n"
        f"Hozir: <code>{esc(', '.join(s['hours']))}</code>\n\n{HOURS_HELP}",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


@router.callback_query(F.data == "fc:sa")
async def fc_shift_add(call: CallbackQuery, state: FSMContext):
    if not await _guard(call):
        return
    await state.set_state(FormCfgEdit.text)
    await state.update_data(fc_edit={"t": "sa", "stage": "uz"})
    await call.message.answer(
        "➕ <b>Yangi smena</b>\n\n1/3. Smenaning <b>o'zbekcha</b> nomini yuboring.\n"
        "<i>Masalan: 🌗 Kechki-tungi smena</i>",
        reply_markup=kb.cancel_kb(),
    )
    await call.answer()


# ================= MATN KIRITISH (barcha tahrirlar) =================
async def _menu_for(tg_id):
    u = await q.get_user(tg_id)
    is_admin = tg_id in SUPER_ADMINS or (u and u.get("role") in (ROLE_ADMIN, ROLE_DIRECTOR))
    return kb.admin_menu() if is_admin else kb.hr_menu()


async def _return_to(message: Message, ed):
    """Tahrirdan keyin tegishli kartochkani qayta ko'rsatadi."""
    t = ed.get("t")
    if t == "q":
        await _send_question(message, ed["c"], ed["k"])
    elif t in ("o", "oa") and _group_of(ed.get("c"), ed.get("k")):
        text, markup = _group_view(ed["c"], ed["k"])
        await message.answer(text, reply_markup=markup)
    elif t in ("sn", "sh") and ed.get("id"):
        text, markup = _shift_view(ed["id"])
        if text is None:
            text, markup = _shifts_view()
        await message.answer(text, reply_markup=markup)
    elif t == "sa":
        text, markup = _shifts_view()
        await message.answer(text, reply_markup=markup)


@router.message(FormCfgEdit.text, F.text.in_(kb.CANCEL_BUTTONS))
async def fc_text_cancel(message: Message, state: FSMContext):
    ed = (await state.get_data()).get("fc_edit") or {}
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=await _menu_for(message.from_user.id))
    await _return_to(message, ed)


async def _apply_text(ed, value, actor, state: FSMContext, message: Message):
    """Bitta tahrirni saqlaydi. Ko'p bosqichli qo'shishda keyingi savolni so'rab,
    None qaytaradi; saqlansa — natija matni."""
    t = ed.get("t")
    if t == "q":
        form = FORM_CODES[ed["c"]]
        other = "ru" if ed["lang"] == "uz" else "uz"
        texts = {ed["lang"]: value, other: fc.question(form, ed["k"], other) or ""}
        await fc.set_question(form, ed["k"], texts["uz"], texts["ru"], actor=actor)
        return "✅ Savol matni saqlandi."
    if t == "o":
        group = _group_of(ed["c"], ed["k"])
        opts = [dict(o) for o in i18n.options(group)]
        for o in opts:
            if o["id"] == ed["id"]:
                o[ed["lang"]] = value
        await fc.set_options(group, opts, actor=actor)
        return "✅ Tugma matni saqlandi."
    if t == "oa":
        group = _group_of(ed["c"], ed["k"])
        if ed.get("stage") == "uz":
            if len(value) > fc.MAX_LABEL:
                raise fc.Invalid(f"Tugma matni {fc.MAX_LABEL} belgidan oshmasin.")
            ed.update(stage="ru", uz=value)
            await state.update_data(fc_edit=ed)
            await message.answer(
                "2/2. Endi <b>ruscha</b> matnini yuboring.\n"
                f"<i>Ruscha alohida kerak bo'lmasa «{SAME_AS_UZ}» yuboring — "
                "o'zbekchasi ko'rsatiladi.</i>")
            return None
        ru = "" if value == SAME_AS_UZ else value
        opts = [dict(o) for o in i18n.options(group)] + [{"uz": ed["uz"], "ru": ru}]
        await fc.set_options(group, opts, actor=actor)
        return "✅ Yangi tugma qo'shildi."
    if t in ("sn", "sh"):
        shifts = fc.staff_shifts()
        for s in shifts:
            if s["id"] == ed["id"]:
                if t == "sn":
                    s[ed["lang"]] = value
                else:
                    s["hours"] = value
        res = await fc.set_shifts(shifts, actor=actor)
        done = "✅ Smena nomi saqlandi." if t == "sn" else "✅ Ish vaqtlari saqlandi."
        if res["updated"]:
            done += (f"\n👥 Shu smenadagi {res['updated']} ta xodimning ish vaqti "
                     "ham yangilandi.")
        return done
    if t == "sa":
        stage = ed.get("stage")
        if stage == "uz":
            if len(value) > fc.MAX_LABEL or "·" in value:
                raise fc.Invalid(f"Smena nomi {fc.MAX_LABEL} belgigacha bo'lsin («·» belgisisiz).")
            ed.update(stage="ru", uz=value)
            await state.update_data(fc_edit=ed)
            await message.answer("2/3. Smenaning <b>ruscha</b> nomini yuboring.\n"
                                 f"<i>Kerak bo'lmasa «{SAME_AS_UZ}» yuboring.</i>")
            return None
        if stage == "ru":
            ed.update(stage="hours", ru="" if value == SAME_AS_UZ else value)
            await state.update_data(fc_edit=ed)
            await message.answer(f"3/3. ⏰ Shu smenaning ish vaqtini yuboring.\n\n{HOURS_HELP}")
            return None
        shifts = fc.staff_shifts() + [{"uz": ed["uz"], "ru": ed.get("ru"), "hours": value}]
        await fc.set_shifts(shifts, actor=actor)
        return "✅ Yangi smena qo'shildi."
    raise KeyError(t)


@router.message(FormCfgEdit.text, F.text)
async def fc_text(message: Message, state: FSMContext):
    me = await _me(message.from_user.id)
    if not me:
        await state.clear()
        return
    ed = dict((await state.get_data()).get("fc_edit") or {})
    await fc.refresh(force=True)
    try:
        done = await _apply_text(ed, message.text.strip(), _actor(message.from_user.id, me),
                                 state, message)
    except fc.Invalid as e:
        await message.answer(f"❗️ {esc(str(e))}\n\nQaytadan yuboring yoki «❌ Bekor qilish».",
                             reply_markup=kb.cancel_kb())
        return
    except (KeyError, TypeError):
        logger.warning("formcfg: noto'g'ri tahrir holati %s", ed, exc_info=True)
        await state.clear()
        await message.answer("⚠️ Tahrir eskirgan — qaytadan boshlang.",
                             reply_markup=await _menu_for(message.from_user.id))
        return
    if done is None:
        return   # ko'p bosqichli qo'shish davom etmoqda
    await state.clear()
    await message.answer(done + " Bot va ilovada darrov ishlaydi.",
                         reply_markup=await _menu_for(message.from_user.id))
    await _return_to(message, ed)


@router.message(FormCfgEdit.text)
async def fc_text_other(message: Message):
    await message.answer("✍️ Iltimos, matn yuboring yoki «❌ Bekor qilish».",
                         reply_markup=kb.cancel_kb())
