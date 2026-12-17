"""Telegram Mini App API — /api/v1/app/*

Autentifikatsiya: `Authorization: tma <initData>`. Telegram imzolagan initData bot
token bilan tekshiriladi — frontend yuborgan ID ga ishonilmaydi. API kalit (gfk_)
kerak emas: har kim faqat o'z anketasi / o'z filiali bilan ishlaydi.

Mantiq botdan ko'chirilmagan — `services.forms` (anketa qadamlari va tekshiruv),
`services.submit` (yuborish + HR ga xabar), `services.manager` (rahbar amallari)
bot handlerlari bilan UMUMIY. Shuning uchun Mini App'dan qilingan ish bot bilan
aynan bir xil natija beradi (HR botda tasdiqlaydi, eski tugmalar tozalanadi).
"""
import base64
import binascii
import logging
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

import config
from api import settings, telegram
from api.core import ApiError, now_tk, ok
from api.routers.integration import verify_init_data
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_CANDIDATE, ROLE_MANAGER
import keyboards as kb
from i18n import norm_lang
from services import forms
from services import manager as mgr
from services import submit as submit_svc
from utils import esc, safe_send

router = APIRouter(prefix="/app", tags=["Mini App"])
logger = logging.getLogger("hrbot.api.miniapp")

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_UPLOAD_B64 = (MAX_UPLOAD_BYTES * 4) // 3 + 8   # base64 matn uzunligi chegarasi
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")
DOC_TYPES = IMAGE_TYPES + ("application/pdf",)

# Har foydalanuvchiga so'rov chegarasi (jarayon xotirasida): bucket -> (soni, soniya).
# Yuklash har safar Telegramga yuboriladi; yuborish HR ga kartochka tarqatadi —
# cheklovsiz bo'lsa bot Telegram limitiga tushib, hamma uchun sekinlashardi.
RATE_LIMITS = {"upload": (20, 600), "submit": (5, 3600), "write": (120, 60)}
_hits = {}


def _rate_limit(tg, bucket):
    import time as _time
    limit, window = RATE_LIMITS[bucket]
    now = _time.monotonic()
    key = (tg, bucket)
    recent = [ts for ts in _hits.get(key, ()) if now - ts < window]
    if len(recent) >= limit:
        raise ApiError(429, "rate_limited", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.")
    recent.append(now)
    _hits[key] = recent
    if len(_hits) > 50000:   # xotira o'smasin
        _hits.clear()


def _sniff(raw):
    """Fayl turi mijoz aytganiga emas, baytlariga qarab aniqlanadi."""
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw.startswith(b"%PDF-"):
        return "application/pdf"
    return None

# Rol panellari (3-bosqich): bo'lim nomi -> ruxsat etilgan rollar
PANEL_SECTIONS = {
    "hr": ("hr", "admin"),
    "finance": ("accountant", "admin"),
    "director": ("director", "admin"),
    "admin": ("admin",),
    "it": ("it", "admin"),
    "tech": ("tech", "admin"),
}

ROLE_TITLES = {
    "candidate": "Nomzod", "employee": "Xodim", "pharmacist": "Farmatsevt",
    "manager": "Filial rahbari", "director": "Direktor", "accountant": "Moliya bo'limi",
    "hr": "HR", "admin": "Administrator", "it": "IT xodim", "tech": "Texnik xodim",
}


def get_bot():
    """API jarayonining o'z Bot obyekti (faqat yuboradi, polling qilmaydi).
    Testlarda almashtiriladi."""
    return telegram._get_bot()


# ================= AUTENTIFIKATSIYA =================
async def current_user(request: Request):
    auth = request.headers.get("authorization") or ""
    init_data = auth[4:].strip() if auth.lower().startswith("tma ") else \
        (request.headers.get("x-telegram-init-data") or "").strip()
    if not init_data:
        raise ApiError(401, "no_init_data", "Ilovani Telegram ichida oching.")
    import time as _time
    max_age = settings.TELEGRAM_INIT_DATA_MAX_AGE or 86400   # 0 = cheksiz bo'lmasin
    res = verify_init_data(init_data, config.BOT_TOKEN, max_age)
    if not res or not res["user"].get("id") or res["auth_date"] > _time.time() + 300:
        raise ApiError(401, "invalid_init_data",
                       "Sessiya eskirgan. Ilovani yopib, qaytadan oching.")
    tg_user = res["user"]
    tg = int(tg_user["id"])
    if await q.is_user_blocked(tg):
        raise ApiError(403, "blocked", "Sizning kirishingiz cheklangan.")
    name = " ".join(x for x in (tg_user.get("first_name"), tg_user.get("last_name")) if x)
    user = await q.get_user(tg)
    if not user:
        # Botda /start bosmagan, lekin ilovani ochgan — bot kabi ro'yxatga olinadi
        user = await q.get_or_create_user(tg, name or None, tg_user.get("username"))
    lang = await q.get_user_lang(tg) or \
        ("ru" if str(tg_user.get("language_code") or "").startswith("ru") else "uz")
    return {"tg": tg, "tg_name": name or user.get("full_name") or str(tg),
            "user": user, "lang": norm_lang(lang)}


def _http_error(e: mgr.ActionError):
    status = {"not_found": 404, "forbidden": 403, "handled": 409, "invalid": 422,
              "locked": 423}.get(e.code, 400)
    return ApiError(status, e.code, e.message)


# ================= MEN (bosh sahifa) =================
async def _draft_summary(uid, form):
    data = await q.get_form_draft(uid, form)
    if not data or not forms.has_progress(form, data):
        return None
    done, total = forms.progress(form, data)
    return {"done": done, "total": total}


async def _interview_brief(tg):
    """Bosh sahifa uchun: nomzodning so'nggi AI suhbati (bo'lsa)."""
    from database import ai_queries as aq
    iv = await aq.latest_for_tg(tg)
    if not iv:
        return None
    return {"id": iv["id"], "status": iv["status"],
            "open": iv["status"] in ("invited", "active")}


@router.get("/me", summary="Foydalanuvchi, roli va mavjud bo'limlar")
async def me_info(me=Depends(current_user)):
    user = me["user"]
    role = user.get("role") or ROLE_CANDIDATE
    profile = await q.get_employee_profile(user["id"])
    needs_update = await q.needs_profile_update(me["tg"])
    sections = ["vacancies"]
    if role == ROLE_CANDIDATE:
        sections += ["apply", "staff_reg"]
    if profile:
        sections += ["employee", "staff_update"]
    if role in mgr.MANAGER_ROLES:
        sections.append("manager")
    # 3-bosqich panellari (api/routers/miniapp_panels.py) — rolga qarab
    for name, roles in PANEL_SECTIONS.items():
        if role in roles:
            sections.append(name)
    # 7-bosqich: 🎂 tug'ilgan kunlar (rahbar — o'z filiali) va 🔍 umumiy qidiruv
    from services import birthdays as bday, search as search_svc
    if await bday.can_view(user):
        sections.append("birthdays")
    if search_svc.can_search(user):
        sections.append("search")
    return ok({
        "tg_id": me["tg"], "lang": me["lang"],
        "name": user.get("full_name") or me["tg_name"],
        "role": role, "role_title": ROLE_TITLES.get(role, role),
        "branch": (profile or {}).get("branch_name"),
        "position": (profile or {}).get("position"),
        "needs_update": needs_update,
        "has_applied": await q.count_applications(user["id"]) > 0,
        "interview": await _interview_brief(me["tg"]),
        "sections": sections,
        "drafts": {f: await _draft_summary(user["id"], f) for f in forms.FORMS},
    })


@router.get("/vacancies", summary="Faol vakansiyalar")
async def vacancies(me=Depends(current_user)):
    rows = await q.list_vacancies(active_only=True)
    return ok([{
        "id": v["id"], "title": v.get("title"), "branch": v.get("branch_name"),
        "salary": v.get("salary"), "work_time": v.get("work_time"),
        "requirements": v.get("requirements"), "conditions": v.get("conditions"),
    } for v in rows if not v.get("filled")])


# ================= ANKETALAR =================
async def _form_ctx():
    # Admin/HR tahrirlagan savollar, tugmalar va smenalar (bot bilan umumiy sozlama)
    from services import form_config
    await form_config.refresh()
    return {"branches": await q.list_branches(), "positions": await q.list_position_names()}


async def _check_form(me, form):
    """Bosh sahifadagi bo'limlar bilan bir xil qoida: ariza va xodim ro'yxati —
    faqat nomzodga (mavjud xodim/rahbar tasdiqlangach rolini yo'qotmasin),
    ma'lumot yangilash — faqat profili borga."""
    if form not in forms.FORMS:
        raise ApiError(404, "not_found", "Bunday anketa yo'q.")
    if form == forms.STAFF_UPDATE:
        if not await q.get_employee_profile(me["user"]["id"]):
            raise ApiError(403, "no_profile", "Xodim profili topilmadi.")
    elif (me["user"].get("role") or ROLE_CANDIDATE) != ROLE_CANDIDATE:
        raise ApiError(403, "not_candidate",
                       "Siz allaqachon xodimsiz — «Ma'lumotlarimni yangilash» bo'limidan foydalaning.")


async def _load(me, form):
    data = await q.get_form_draft(me["user"]["id"], form) or {}
    if form != forms.APPLY:
        data["_update_mode"] = form == forms.STAFF_UPDATE
    elif "_vacancy_id" not in data:
        data.update(_vacancy_id=None, _from_vacancy=False)
    return data


async def _save(me, form, data):
    await q.save_form_draft(me["user"]["id"], form, forms.draft_payload(data))


def _state(form, data, lang, ctx):
    nxt = forms.next_step(form, data)
    done, total = forms.progress(form, data)
    return {
        "form": form,
        "steps": forms.schema(form, lang, ctx, data),
        "answers": {st.key: forms.display_value(form, st.key, data) for st in forms.steps(form)},
        "values": {k: v for k, v in data.items()
                   if not k.startswith("_") and k not in forms.FILE_KEYS},
        "vacancy": data.get("_vacancy_id"),
        "next_step": nxt,
        "progress": {"done": done, "total": total},
        "complete": nxt is None,
    }


@router.get("/forms/{form}", summary="Anketa holati (qoralama bilan)")
async def form_get(form: str, me=Depends(current_user)):
    await _check_form(me, form)
    data = await _load(me, form)
    return ok(_state(form, data, me["lang"], await _form_ctx()))


class Answer(BaseModel):
    step: str = Field(..., max_length=40)
    value: Optional[str] = Field(None, max_length=600)


@router.post("/forms/{form}/answer", summary="Bitta savolga javob (qoralamaga yoziladi)")
async def form_answer(form: str, body: Answer, me=Depends(current_user)):
    await _check_form(me, form)
    _rate_limit(me["tg"], "write")
    data = await _load(me, form)
    ctx = await _form_ctx()
    try:
        update = forms.validate(form, body.step, body.value, data, ctx, me["lang"])
    except forms.Invalid as e:
        raise ApiError(422, "invalid_answer", str(e), {"step": body.step})
    data.update(update)
    await _save(me, form, data)
    return ok(_state(form, data, me["lang"], ctx))


class VacancyPick(BaseModel):
    vacancy_id: int


@router.post("/forms/apply/vacancy", summary="Aniq vakansiyaga ariza (filial va lavozim tayyor)")
async def form_pick_vacancy(body: VacancyPick, me=Depends(current_user)):
    v = await q.get_vacancy(body.vacancy_id)
    if not v or not v.get("is_active") or v.get("filled"):
        raise ApiError(404, "not_found", "Vakansiya yopilgan yoki topilmadi.")
    data = await _load(me, forms.APPLY)
    data.update(_vacancy_id=v["id"], _branch_id=v.get("branch_id"),
                branch=v.get("branch_name") or "-", position=v["title"], _from_vacancy=True)
    await _save(me, forms.APPLY, data)
    return ok(_state(forms.APPLY, data, me["lang"], await _form_ctx()))


class Upload(BaseModel):
    step: str = Field(..., max_length=40)
    filename: str = Field("file", max_length=120)
    mime: str = Field("", max_length=80)
    data: str = Field(..., max_length=MAX_UPLOAD_B64, description="Fayl, base64 (maks. 8 MB)")


def decode_image(b64):
    """Ilovadan kelgan rasm (base64) → baytlar. Hajm va turi serverda tekshiriladi
    (mijoz yuborgan mime ga ishonilmaydi)."""
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(422, "bad_file", "Rasm buzilgan.")
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise ApiError(413, "too_large", "Rasm juda katta (maks. 8 MB).")
    if _sniff(raw) not in IMAGE_TYPES:
        raise ApiError(422, "bad_type", "Faqat rasm (JPG/PNG) yuklang.")
    return raw


async def _store_file(tg, raw, filename, as_photo):
    """Faylni foydalanuvchining bot chatiga yuborib, Telegram file_id ni oladi va
    xabarni darrov o'chiradi — bot bilan bir xil (file_id) saqlanadi."""
    from aiogram.types import BufferedInputFile
    bot = get_bot()
    f = BufferedInputFile(raw, filename=filename or "file")
    try:
        if as_photo:
            msg = await bot.send_photo(tg, f, caption="📎 Ilovadan yuklandi")
            file_id = msg.photo[-1].file_id
        else:
            msg = await bot.send_document(tg, f, caption="📎 Ilovadan yuklandi")
            file_id = msg.document.file_id
    except Exception:
        logger.warning("Mini App faylini Telegramga yuklab bo'lmadi (tg=%s)", tg, exc_info=True)
        raise ApiError(502, "upload_failed",
                       "Faylni yuklab bo'lmadi. Botni ishga tushirganingizni (/start) "
                       "tekshiring yoki boshqa rasm tanlang.")
    try:
        await bot.delete_message(tg, msg.message_id)
    except Exception:
        pass
    return file_id


@router.post("/forms/{form}/upload", summary="Rasm / hujjat yuklash")
async def form_upload(form: str, body: Upload, me=Depends(current_user)):
    await _check_form(me, form)
    _rate_limit(me["tg"], "upload")
    st = forms.get_step(form, body.step)
    if not st or st.kind not in ("photo", "file", "files"):
        raise ApiError(422, "invalid_step", "Bu savolga fayl yuklanmaydi.")
    try:
        raw = base64.b64decode(body.data, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(422, "bad_file", "Fayl buzilgan.")
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise ApiError(413, "too_large", "Fayl juda katta (maks. 8 MB).")
    mime = _sniff(raw)   # mijoz yuborgan `mime` ga ishonilmaydi
    allowed = IMAGE_TYPES if st.kind == "photo" else DOC_TYPES
    if mime not in allowed:
        raise ApiError(422, "bad_type", "Faqat rasm (JPG/PNG) yoki PDF yuklang."
                       if st.kind != "photo" else "Faqat rasm (JPG/PNG) yuklang.")
    as_photo = mime in IMAGE_TYPES
    filename = {"image/jpeg": "upload.jpg", "image/png": "upload.png",
                "image/webp": "upload.webp", "application/pdf": "hujjat.pdf"}[mime]
    file_id = await _store_file(me["tg"], raw, filename, as_photo)
    # Qoralama Telegram so'rovidan KEYIN o'qiladi — orada botda berilgan javob yo'qolmasin
    data = await _load(me, form)
    if body.step == "photo":
        data["photo_file_id"] = file_id
    elif body.step == "resume":
        data.update(resume_file_id=file_id, resume_type="photo" if as_photo else "document")
    elif body.step == "passport":
        files = list(data.get("passport_files") or [])[:forms.MAX_PASSPORT_FILES - 1]
        files.append(file_id)
        data["passport_files"] = files
        if len(files) >= forms.MAX_PASSPORT_FILES:
            data["_passport_done"] = True
    elif body.step == "diploma":
        data["diploma_file"] = file_id
    await _save(me, form, data)
    return ok(_state(form, data, me["lang"], await _form_ctx()))


@router.post("/forms/{form}/restart", summary="Qoralamani o'chirib, boshidan boshlash")
async def form_restart(form: str, me=Depends(current_user)):
    await _check_form(me, form)
    await q.delete_form_draft(me["user"]["id"], form)
    await _clear_bot_state(me["tg"])   # botdagi yarim anketa ham boshidan boshlansin
    return ok(_state(form, await _load(me, form), me["lang"], await _form_ctx()))


async def _clear_bot_state(tg):
    """Anketa Mini App'da yuborildi — botda ochiq qolgan shu anketa holati
    tozalanadi (aks holda eski «✅ Tasdiqlash» tugmasi ikkinchi ariza yuborardi)."""
    try:
        from aiogram.fsm.storage.base import StorageKey
        from database.fsm_storage import SQLiteStorage, default_fsm_path
        bot_id = int(str(config.BOT_TOKEN).split(":")[0])
        storage = SQLiteStorage(default_fsm_path(config.DB_PATH), ttl_days=0)
        key = StorageKey(bot_id=bot_id, chat_id=tg, user_id=tg)
        try:
            if (await storage.get_state(key) or "").startswith(("Apply:", "StaffReg:")):
                await storage.set_state(key, None)
                await storage.set_data(key, {})
        finally:
            await storage.close()
    except Exception:
        logger.warning("Bot FSM holatini tozalab bo'lmadi (tg=%s)", tg, exc_info=True)


@router.post("/forms/{form}/submit", summary="Anketani yuborish")
async def form_submit(form: str, me=Depends(current_user)):
    await _check_form(me, form)
    _rate_limit(me["tg"], "submit")
    data = await _load(me, form)
    tg, user = me["tg"], me["user"]
    bot = get_bot()
    old_profile = None
    try:
        if form == forms.APPLY:
            aid, user = await submit_svc.create_application(tg, me["tg_name"], data)
            result = {"kind": "application", "id": aid}
        else:
            rid, reg, user = await submit_svc.create_staff_reg(tg, me["tg_name"], data,
                                                              strict=True)
            result = {"kind": "staff_update" if form == forms.STAFF_UPDATE else "staff_reg",
                      "id": rid}
            if form == forms.STAFF_UPDATE:
                old_profile = await submit_svc.finish_staff_update(rid, reg, user)
    except submit_svc.Incomplete as e:
        raise ApiError(422, "incomplete", "Hamma savolga javob berilmagan.",
                       {"missing": [k for k, _label in e.missing]})
    await _clear_bot_state(tg)
    # Xabarnomalar — ariza allaqachon saqlangan; Telegram xatosi uni bekor qilmasin
    try:
        if form == forms.APPLY:
            await submit_svc.notify_new_application(bot, result["id"])
            await safe_send(
                bot, tg,
                f"✅ <b>Arizangiz qabul qilindi!</b> (#{result['id']})\n"
                "HR bo'limi ko'rib chiqib, siz bilan bog'lanadi.",
                reply_markup=kb.main_menu(user["role"], has_applied=True),
            )
            # 🤖 HR bo'limi savollari (AI yoqilgan bo'lsa) — tasdiq xabaridan keyin
            from services import ai_interview
            iid = await ai_interview.maybe_invite(bot, result["id"], background=True)
            if iid:
                result["interview_id"] = iid
        elif form == forms.STAFF_UPDATE:
            await submit_svc.notify_staff_update(bot, result["id"], old_profile or {})
            await safe_send(bot, tg, "✅ <b>Ma'lumotlaringiz yangilandi. Rahmat!</b>",
                            reply_markup=kb.main_menu(user["role"]))
        else:
            await submit_svc.notify_staff_reg(bot, result["id"])
            await safe_send(
                bot, tg,
                f"✅ <b>So'rovingiz HR bo'limiga yuborildi!</b> (#{result['id']})\n"
                "Tasdiqlangach sizga xodim menyusi ochiladi.",
            )
    except Exception:
        logger.exception("Mini App: yuborishdan keyingi xabarnomada xato (%s)", result)
    return ok(result)


# ================= FILIAL RAHBARI PANELI =================
async def _manager(me, branch_id=None):
    """(user, filial id). Rahbar — faqat o'z filiali; admin — tanlagan filial."""
    user = me["user"]
    if user.get("role") == ROLE_MANAGER:
        bid = await mgr.manager_branch_id(user)
        if not bid:
            raise ApiError(403, "no_branch",
                           "Siz filialga biriktirilmagansiz — HR ga murojaat qiling.")
        return user, bid
    if user.get("role") == ROLE_ADMIN:
        if not branch_id:
            raise ApiError(422, "branch_required", "Filialni tanlang.")
        return user, int(branch_id)
    raise ApiError(403, "forbidden", "Bu bo'lim faqat filial rahbari uchun.")


async def _plans(user, bid):
    from handlers.dayoff_plan import _editing_locked, dayoff_plan_mismatches
    out = []
    now = now_tk()
    for d in (now, now + timedelta(days=1)):
        row = await q.get_dayoff_plan_by_branch_date(bid, d.strftime("%Y-%m-%d"))
        if not row:
            continue
        plan = await q.get_dayoff_plan(row["id"])
        items = await q.list_dayoff_plan_items(plan["id"])
        mismatch = {it["id"] for it in dayoff_plan_mismatches(plan, items)}
        out.append({
            "id": plan["id"], "date": plan["plan_date"], "weekday": plan.get("weekday"),
            "status": plan.get("status"), "locked": await _editing_locked(user, plan),
            "items": [{
                "id": it["id"], "full_name": it.get("full_name"), "position": it.get("position"),
                "rest_day": it.get("rest_day"), "status": it.get("day_status"),
                "mismatch": it["id"] in mismatch,
            } for it in items],
        })
    return out


@router.get("/manager", summary="Rahbar paneli: filial va kutayotgan ishlar")
async def manager_home(branch_id: Optional[int] = None, me=Depends(current_user)):
    if me["user"].get("role") == ROLE_ADMIN and not branch_id:
        return ok({"branch": None, "branches": [
            {"id": b["id"], "name": b["name"]} for b in await q.list_branches()]})
    user, bid = await _manager(me, branch_id)
    branch = await q.get_branch(bid)
    counts = await q.branch_dashboard_counts(bid)   # bitta so'rov
    plans = await _plans(user, bid)
    counts["plans_pending"] = sum(1 for p in plans if p["status"] != "confirmed"
                                  and not p["locked"])
    return ok({"branch": {"id": bid, "name": (branch or {}).get("name")}, "counts": counts})


@router.get("/manager/employees", summary="Filial xodimlari")
async def manager_employees(branch_id: Optional[int] = None, me=Depends(current_user)):
    _user, bid = await _manager(me, branch_id)
    rows = await q.list_employee_profiles(branch_id=bid)
    return ok([{
        "user_id": p["user_id"], "full_name": p.get("full_name"), "position": p.get("position"),
        "phone": p.get("phone"), "rest_day": p.get("rest_day"),
        "work_hours": p.get("work_hours"), "emp_status": p.get("emp_status"),
        # Fayllar berilmaydi (maxfiy) — faqat bor-yo'qligi; ko'rish «🪪» → bot chatiga
        "has_documents": bool(p.get("passport_front") or p.get("passport_back")
                              or p.get("diploma_file")),
    } for p in sorted(rows, key=lambda r: (r.get("full_name") or "").lower())])


@router.post("/manager/employees/{uid}/documents",
             summary="🪪 Filial xodimining pasport/diplomini bot chatiga yuborish")
async def manager_employee_documents(uid: int, me=Depends(current_user)):
    from services.hiring import send_employee_documents
    user = _manager_only(me)
    _rate_limit(me["tg"], "write")
    return ok(await _mgr(send_employee_documents(get_bot(), user, me["tg"], uid)))


@router.get("/manager/plans", summary="Kunlik dam olish rejalari (bugun/ertaga)")
async def manager_plans(branch_id: Optional[int] = None, me=Depends(current_user)):
    user, bid = await _manager(me, branch_id)
    return ok(await _plans(user, bid))


@router.post("/manager/plans/{plan_id}/items/{item_id}/toggle",
             summary="Xodim: 🟢 keladi ⇄ 🔴 kelmaydi")
async def manager_plan_toggle(plan_id: int, item_id: int, branch_id: Optional[int] = None,
                              me=Depends(current_user)):
    user, bid = await _manager(me, branch_id)
    _rate_limit(me["tg"], "write")
    item = await q.get_dayoff_plan_item(item_id)
    if not item or item["plan_id"] != plan_id:
        raise ApiError(404, "not_found", "Topilmadi.")
    try:
        await mgr.toggle_plan_item(user, me["tg"], item_id)
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok(await _plans(user, bid))


class PlanConfirm(BaseModel):
    force: bool = False


@router.post("/manager/plans/{plan_id}/confirm", summary="Rejani tasdiqlash")
async def manager_plan_confirm(plan_id: int, body: PlanConfirm, branch_id: Optional[int] = None,
                               me=Depends(current_user)):
    user, bid = await _manager(me, branch_id)
    _rate_limit(me["tg"], "write")
    try:
        res = await mgr.confirm_plan(get_bot(), user, me["tg"], plan_id, force=body.force)
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok({"confirmed": res["confirmed"],
               "mismatches": [{"full_name": m.get("full_name"), "rest_day": m.get("rest_day"),
                               "status": m.get("day_status")} for m in res["mismatches"]],
               "plans": await _plans(user, bid)})


@router.get("/manager/dayoff-requests", summary="Dam olish kunini almashtirish so'rovlari")
async def manager_dayoff_requests(branch_id: Optional[int] = None, me=Depends(current_user)):
    _user, bid = await _manager(me, branch_id)
    rows = await q.list_dayoff_requests(status="new", branch_id=bid, limit=100)
    return ok([{
        "id": r["id"], "full_name": r.get("full_name"), "from_day": r.get("from_day"),
        "to_day": r.get("to_day"), "reason": r.get("reason"), "created_at": r.get("created_at"),
    } for r in rows])


class Decision(BaseModel):
    approve: bool


@router.post("/manager/dayoff-requests/{rid}", summary="So'rovni tasdiqlash / rad etish")
async def manager_dayoff_decide(rid: int, body: Decision, branch_id: Optional[int] = None,
                                me=Depends(current_user)):
    user, _bid = await _manager(me, branch_id)
    _rate_limit(me["tg"], "write")
    try:
        await mgr.decide_dayoff_request(get_bot(), user, me["tg"], rid, body.approve)
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok({"id": rid, "status": "approved" if body.approve else "rejected"})


@router.get("/manager/probations", summary="«Ishga keldi» tasdig'ini kutayotganlar")
async def manager_probations(branch_id: Optional[int] = None, me=Depends(current_user)):
    _user, bid = await _manager(me, branch_id)
    rows = await q.list_probations(status="awaiting", limit=100, branch_id=bid)
    return ok([{
        "id": p["id"], "full_name": p.get("full_name"), "position": p.get("position"),
        "start_date": p.get("start_date"), "kind": p.get("kind"), "shift": p.get("shift"),
    } for p in rows])


class Arrival(BaseModel):
    arrived: bool


@router.post("/manager/probations/{pid}", summary="Ishga keldi / kelmadi")
async def manager_probation_decide(pid: int, body: Arrival, branch_id: Optional[int] = None,
                                   me=Depends(current_user)):
    user, _bid = await _manager(me, branch_id)
    _rate_limit(me["tg"], "write")
    try:
        await mgr.decide_probation_arrival(get_bot(), user, me["tg"], pid, body.arrived)
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok({"id": pid, "arrived": body.arrived})


@router.get("/manager/vacancy-options", summary="«Xodim kerak» so'rovi uchun variantlar")
async def manager_vacancy_options(me=Depends(current_user)):
    if me["user"].get("role") not in mgr.MANAGER_ROLES:
        raise ApiError(403, "forbidden", "Bu bo'lim faqat filial rahbari uchun.")
    names = await q.list_position_names()
    return ok({
        "positions": [label for label, _r, _p in kb.staff_role_options(names)],
        "genders": [{"value": v, "label": label} for label, v in kb.MGR_GENDER_VALUES.items()],
        "shifts": [kb.MGR_SHIFT_MORNING, kb.MGR_SHIFT_EVENING],
    })


class VacancyRequest(BaseModel):
    position: str = Field(..., max_length=200)
    staff_count: str = Field(..., max_length=50)
    gender: str = Field(..., max_length=10)
    shift: Optional[str] = Field(None, max_length=200)
    experience: Optional[str] = Field(None, max_length=200)
    details: Optional[str] = Field(None, max_length=1500)


@router.post("/manager/vacancy-request", summary="➕ Xodim kerak (HR ga so'rov)")
async def manager_vacancy_request(body: VacancyRequest, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    try:
        rid = await mgr.create_vacancy_request(get_bot(), me["user"], me["tg"],
                                               me["tg_name"], body.model_dump())
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok({"id": rid})


class FineCreate(BaseModel):
    user_id: int
    amount: str = Field(..., max_length=40)
    reason: str = Field(..., max_length=500)


@router.post("/manager/fines", summary="💸 Jarima qo'llash (o'z filiali xodimiga)")
async def manager_fine(body: FineCreate, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    try:
        fid = await mgr.create_manager_fine(get_bot(), me["user"], me["tg"], body.user_id,
                                            body.amount, body.reason)
    except mgr.ActionError as e:
        raise _http_error(e)
    return ok({"id": fid})


# ================= RAHBAR: 🔧 nosozlik, so'rovlarim, vakansiyalarim, arizalar, HR ga xabar =====
def _manager_only(me):
    if me["user"].get("role") not in mgr.MANAGER_ROLES:
        raise ApiError(403, "forbidden", "Bu bo'lim faqat filial rahbari uchun.")
    return me["user"]


async def _mgr(coro):
    try:
        return await coro
    except mgr.ActionError as e:
        raise _http_error(e)


@router.get("/manager/tech-options", summary="🔧 Texnik nosozlik formasi variantlari")
async def manager_tech_options(me=Depends(current_user)):
    _manager_only(me)
    return ok(mgr.tech_issue_options())


class TechIssue(BaseModel):
    details: str = Field("", max_length=2000)
    category: str = Field(..., max_length=60)
    priority: str = Field(..., max_length=10)
    deadline: str = Field(..., max_length=100)
    photo: Optional[str] = Field(None, max_length=MAX_UPLOAD_B64,
                                 description="Rasm, base64 (ixtiyoriy, maks. 8 MB)")


@router.post("/manager/tech-issue", summary="🔧 Texnik nosozlik (HR tasdig'iga)")
async def manager_tech_issue(body: TechIssue, me=Depends(current_user)):
    """Asl xabar (rasm yoki matn) rahbarning bot chatiga yuboriladi va o'sha xabar
    HR ga, tasdiqdan keyin texniklarga ko'chiriladi — bot oqimi bilan bir xil."""
    from aiogram.types import BufferedInputFile
    user = _manager_only(me)
    _rate_limit(me["tg"], "submit")
    details = (body.details or "").strip()
    # Telegram'ga hech narsa yuborilmasidan oldin tekshiruv
    await _mgr(mgr.validate_tech_issue(details, body.category, body.priority, body.deadline,
                                       has_photo=bool(body.photo)))
    raw = decode_image(body.photo) if body.photo else None
    bot = get_bot()
    text = "🔧 <b>Texnik nosozlik</b> (ilovadan)" + (f"\n\n{esc(details)}" if details else "")
    try:
        if raw:
            msg = await bot.send_photo(me["tg"], BufferedInputFile(raw, filename="nosozlik.jpg"),
                                       caption=text[:1000])
        else:
            msg = await bot.send_message(me["tg"], text)
    except Exception:
        logger.warning("Texnik nosozlik xabarini yuborib bo'lmadi (tg=%s)", me["tg"], exc_info=True)
        raise ApiError(502, "send_failed", "Xabarni yuborib bo'lmadi. Botni ishga tushirganingizni "
                                           "(/start) tekshiring.")
    res = await _mgr(mgr.submit_tech_issue(
        bot, user, me["tg"], details=details, category=body.category, priority=body.priority,
        deadline=body.deadline, src_chat_id=me["tg"], src_message_id=msg.message_id,
        kind=mgr.TECH_KIND_PHOTO if raw else mgr.TECH_KIND_TEXT))
    return ok(res)


@router.get("/manager/my-requests", summary="📋 Mening so'rovlarim (vakansiya + texnik)")
async def manager_my_requests(me=Depends(current_user)):
    return ok(await _mgr(mgr.my_requests(_manager_only(me))))


@router.get("/manager/vacancies", summary="📢 Mening vakansiyalarim")
async def manager_my_vacancies(me=Depends(current_user)):
    return ok(await _mgr(mgr.my_vacancies(_manager_only(me))))


@router.post("/manager/vacancies/{vid}/finish", summary="✅ Xodim topildi — vakansiyani yopish")
async def manager_vacancy_finish(vid: int, me=Depends(current_user)):
    user = _manager_only(me)
    _rate_limit(me["tg"], "write")
    return ok(await _mgr(mgr.finish_vacancy(get_bot(), user, me["tg"], vid)))


@router.get("/manager/applications", summary="📥 Filialga kelgan arizalar")
async def manager_applications(branch_id: Optional[int] = None, me=Depends(current_user)):
    user, bid = await _manager(me, branch_id)
    return ok(await _mgr(mgr.branch_applications(user, bid)))


class MessageBody(BaseModel):
    text: str = Field(..., max_length=3500)


@router.post("/manager/message", summary="💬 HR ga xabar")
async def manager_message(body: MessageBody, me=Depends(current_user)):
    user = _manager_only(me)
    _rate_limit(me["tg"], "submit")
    bid = await mgr.manager_branch_id(user)
    branch = await q.get_branch(bid) if bid else None
    return ok(await _mgr(mgr.message_hr(get_bot(), user, me["tg"], body.text,
                                        branch_name=(branch or {}).get("name"))))


# ================= BOSH SAHIFA: kutayotgan ishlar soni =================
@router.get("/badges", summary="Bosh sahifa: bo'limlardagi kutayotgan ishlar")
async def badges(me=Depends(current_user)):
    """Har bo'lim uchun {"total", "items": [{"key", "count", "href"}]} — bosh sahifada
    «Bugun nima qilish kerak» ro'yxati va bo'lim tugmalaridagi raqamlar uchun."""
    user = me["user"]
    role = user.get("role") or ""
    out = {}

    def pack(name, items):
        items = [{"key": k, "count": int(n or 0), "href": h} for k, n, h in items if n]
        out[name] = {"total": sum(i["count"] for i in items), "items": items}

    # Filialga biriktirilgan admin ham shu filial rahbari (kunlik reja tasdig'i va h.k.)
    if role == ROLE_MANAGER or role == ROLE_ADMIN:
        bid = await mgr.manager_branch_id(user)
        if bid:
            c = await q.branch_dashboard_counts(bid)
            plans = await _plans(user, bid)
            pending = sum(1 for p in plans if p["status"] != "confirmed" and not p["locked"])
            to_rate = sum(1 for r in await q.list_manager_requests_detailed(user["id"], limit=40)
                          if r.get("task_status") == "done")
            pack("manager", [("plans", pending, "#/manager/plans"),
                             ("dayoff", c.get("dayoff_requests"), "#/manager/requests"),
                             ("probation", c.get("probations"), "#/manager/requests"),
                             ("rate", to_rate, "#/manager/myreq")])
    from database import ai_queries as aq
    iv = await aq.open_for_tg(me["tg"])
    mine = await q.candidate_pending_counts(user["id"])
    if iv or mine["interviews"] or mine["salary"]:      # bo'sh bo'lim qaytarilmaydi
        pack("me", [("interview", 1 if iv else 0, "#/interview"),
                    ("my_interview", mine["interviews"], "#/my"),
                    ("my_salary", mine["salary"], "#/my")])
    from services import advance as adv, birthdays as bday
    if await adv.needs_answer(user):
        pack("employee", [("advance", 1, "#/employee/advance")])
    greet = await bday.today_to_greet(user)
    if greet:
        pack("birthdays", [("birthday_today", greet, "#/birthdays")])
    if role in PANEL_SECTIONS["hr"]:
        c = await q.hr_dashboard_counts()
        strong = 0
        if (await q.get_setting("ai_enabled", "0")) == "1":
            strong = await aq.strong_waiting_count(
                int(await q.get_setting("ai_strong_threshold", "80") or 80))
        pack("hr", [("ai_strong", strong, "#/hr/apps"),
                    ("staff_regs", c.get("staff_regs"), "#/hr/regs"),
                    ("hr_requests", (c.get("work_hours") or 0) + (c.get("transfers") or 0)
                     + (c.get("raises") or 0) + (c.get("dayoff") or 0), "#/hr/requests"),
                    ("manager_requests", c.get("manager_requests"), "#/hr/mreq"),
                    ("apps", c.get("apps_new"), "#/hr/apps"),
                    ("prob_awaiting", c.get("prob_awaiting"), "#/hr/probation")])
    if role in PANEL_SECTIONS["finance"]:
        counts = await q.fines_status_counts(period=now_tk().strftime("%Y-%m"))
        pack("finance", [("fines_pending", (counts.get("pending") or (0, 0))[0],
                          "#/finance/control")])
    if role in PANEL_SECTIONS["tech"]:
        c = await q.tech_task_counts(tech_user_id=None if role == ROLE_ADMIN else user["id"])
        pack("tech", [("tech_new", c.get("new"), "#/tech/new"),
                      ("tech_active", c.get("active"), "#/tech/active")])
    if role in PANEL_SECTIONS["it"]:
        c = await q.it_event_counts()
        pack("it", [("it_events", c.get("pending"), "#/it/events")])
    return ok(out)


# ================= XODIM (2-bosqich): profil, jarimalar, murojaatlar =================
from services import employee as emp_svc  # noqa: E402


async def _emp(call, *args):
    try:
        return await call(*args)
    except mgr.ActionError as e:
        raise _http_error(e)


@router.get("/employee/profile", summary="Mening profilim")
async def employee_profile(me=Depends(current_user)):
    return ok(await _emp(emp_svc.profile, me["user"]))


@router.get("/employee/fines", summary="Mening jarimalarim (joriy va o'tgan oy)")
async def employee_fines(me=Depends(current_user)):
    return ok(await _emp(emp_svc.my_fines, me["user"]))


@router.get("/employee/requests", summary="Mening so'rovlarim holati")
async def employee_requests(me=Depends(current_user)):
    return ok(await _emp(emp_svc.my_requests, me["user"]))


@router.get("/employee/transfer-branches", summary="Ko'chish mumkin bo'lgan filiallar")
async def employee_transfer_branches(me=Depends(current_user)):
    return ok(await _emp(emp_svc.transfer_branches, me["user"]))


class TextBody(BaseModel):
    value: str = Field(..., max_length=3000)


class BranchBody(BaseModel):
    branch_id: int


class DayoffBody(BaseModel):
    to_day: str = Field(..., max_length=40)
    reason: Optional[str] = Field(None, max_length=500)


@router.post("/employee/work-hours", summary="🕒 Ish vaqtini o'zgartirish so'rovi")
async def employee_work_hours(body: TextBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    return ok({"id": await _emp(emp_svc.submit_work_hours, get_bot(), me["user"], body.value)})


@router.post("/employee/raise", summary="💸 Maosh oshirish so'rovi")
async def employee_raise(body: TextBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    return ok({"id": await _emp(emp_svc.submit_raise, get_bot(), me["user"], body.value)})


@router.post("/employee/transfer", summary="🏢 Boshqa filialga ko'chirish so'rovi")
async def employee_transfer(body: BranchBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    return ok({"id": await _emp(emp_svc.submit_transfer, get_bot(), me["user"], body.branch_id)})


@router.post("/employee/message", summary="✉️ HR ga boshqa masalada murojaat")
async def employee_message(body: TextBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    return ok({"sent": await _emp(emp_svc.submit_hr_message, get_bot(), me["user"], body.value)})


@router.post("/employee/dayoff", summary="🔄 Dam olish kunini almashtirish so'rovi")
async def employee_dayoff(body: DayoffBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "submit")
    return ok({"id": await _emp(emp_svc.submit_dayoff, get_bot(), me["user"],
                                body.to_day, body.reason)})


# ---- ⚙️ Sozlamalar: Verifiks (±5 daqiqa) va ish vaqti eslatmalari — xodim o'zi ----
class RemindersBody(BaseModel):
    verifix: Optional[bool] = None
    work: Optional[bool] = None


def _not_candidate(me):
    if (me["user"].get("role") or ROLE_CANDIDATE) == ROLE_CANDIDATE:
        raise ApiError(403, "forbidden", "Sozlamalar faqat xodimlar uchun.")


@router.get("/employee/reminders", summary="⚙️ Eslatma sozlamalari (Verifiks, ish vaqti)")
async def employee_reminders(me=Depends(current_user)):
    _not_candidate(me)
    return ok(await q.get_reminder_prefs(me["tg"]))


@router.put("/employee/reminders", summary="⚙️ Eslatmani yoqish / o'chirish")
async def employee_reminders_set(body: RemindersBody, me=Depends(current_user)):
    _not_candidate(me)
    _rate_limit(me["tg"], "write")
    for kind in q.REMINDER_KINDS:
        value = getattr(body, kind, None)
        if value is not None:
            await q.set_reminder_pref(me["tg"], kind, value)
    return ok(await q.get_reminder_prefs(me["tg"]))


# ================= 📄 MENING ARIZALARIM (nomzod) · 🌐 TIL =================
from services import candidate_actions as cand_svc  # noqa: E402


@router.get("/my/applications", summary="📄 Mening arizalarim (holat, suhbat, oylik)")
async def my_applications(me=Depends(current_user)):
    return ok(await cand_svc.my_applications(me["user"]))


@router.post("/my/interviews/{iid}/confirm", summary="✅ Suhbatga kelishni tasdiqlash")
async def my_interview_confirm(iid: int, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _emp(cand_svc.confirm_interview, get_bot(), me["user"], iid))


@router.post("/my/interviews/{iid}/reschedule", summary="🔄 Boshqa vaqt taklif qilish")
async def my_interview_reschedule(iid: int, body: TextBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _emp(cand_svc.reschedule_interview, get_bot(), me["user"], iid,
                         body.value))


@router.post("/my/applications/{aid}/salary/agree", summary="✅ HR oylik taklifiga rozilik")
async def my_salary_agree(aid: int, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _emp(cand_svc.agree_salary, get_bot(), me["user"], aid))


@router.post("/my/applications/{aid}/salary/counter", summary="✏️ O'z summamni taklif qilish")
async def my_salary_counter(aid: int, body: TextBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _emp(cand_svc.counter_salary, get_bot(), me["user"], aid, body.value))


class LangBody(BaseModel):
    lang: str = Field(..., max_length=5)


@router.put("/me/lang", summary="🌐 Interfeys tili (bot menyusi ham yangilanadi)")
async def me_lang(body: LangBody, me=Depends(current_user)):
    from i18n import LANGS, t as tr
    import keyboards as kb_mod
    lang = (body.lang or "").strip().lower()
    if lang not in LANGS:
        raise ApiError(422, "invalid", "Noma'lum til.")
    await q.set_user_lang(me["tg"], lang)
    user = me["user"]
    if lang != me["lang"]:
        # Botdagi pastki menyu ham yangi tilda bo'lsin
        has_applied = await q.count_applications(user["id"]) > 0
        await safe_send(get_bot(), me["tg"], tr("lang.changed", lang),
                        reply_markup=kb_mod.main_menu(user.get("role") or ROLE_CANDIDATE,
                                                      has_applied, lang))
    return ok({"lang": lang})
