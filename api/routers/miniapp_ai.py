"""Telegram Mini App — 🤖 AI bo'limlari (/api/v1/app/...):

  * nomzod: saralash suhbati (bot bilan umumiy yozishma);
  * HR: arizadagi AI xulosasi, qayta baholash, «AI to'g'ri baholadimi?», nomzodlar zaxirasi;
  * admin: «🤖 AI sozlamalari» — Claude / ChatGPT / Gemini kaliti, modeli, sinov, mezonlar;
  * direktor: oylik AI tahlil.

Kalitlar hech qachon javobda qaytarilmaydi — faqat niqoblangan ko'rinishi (sk-ant…1234).
"""
import logging
import re
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field

from api.core import ApiError, ok
from api.routers import miniapp as base
from api.routers.miniapp import _rate_limit, current_user
from api.routers.miniapp_panels import section
from database import ai_queries as aq
from database import queries as q
from services import ai_client as ai
from services import ai_insights
from services import ai_interview as svc
from utils import now_tk

router = APIRouter(prefix="/app", tags=["Mini App AI"])
logger = logging.getLogger("hrbot.api.miniapp.ai")

# AI chaqiruvi qimmat — alohida chegara (HR qayta baholash, sinov, direktor tahlili)
base.RATE_LIMITS.setdefault("ai", (30, 600))
base.RATE_LIMITS.setdefault("chat", (40, 600))
PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _bot():
    return base.get_bot()


def _err(e):
    if isinstance(e, svc.InterviewError):
        status = {"not_found": 404, "closed": 409, "handled": 409, "busy": 423,
                  "invalid": 422, "ai": 503}.get(e.code, 400)
        return ApiError(status, e.code, e.message)
    if isinstance(e, ai.AIError):
        return ApiError(422 if e.code in ("auth", "model", "not_configured") else 503,
                        f"ai_{e.code}", e.text)
    return e


async def _evaluate_bg(iid):
    try:
        await svc.evaluate(iid, _bot())
    except Exception:
        logger.exception("AI baholashda xato (suhbat %s)", iid)


# =====================================================================
#                       NOMZOD: SARALASH SUHBATI
# =====================================================================
class AnswerBody(BaseModel):
    text: str = Field("", max_length=4000)


@router.get("/interview", summary="Nomzod: HR bo'limi savollari (yozishma)")
async def interview_get(me=Depends(current_user)):
    s = await ai.get_settings()
    iv = await aq.latest_for_tg(me["tg"])
    return ok({"interview": svc.candidate_view(iv, s)})


@router.post("/interview/start", summary="Nomzod: suhbatni boshlash / davom ettirish")
async def interview_start(me=Depends(current_user)):
    _rate_limit(me["tg"], "chat")
    iv = await aq.open_for_tg(me["tg"])
    if not iv:
        raise ApiError(404, "not_found", "Ochiq suhbat yo'q.")
    try:
        iv, _reply = await svc.start(iv["id"], me["tg"], "app")
    except svc.InterviewError as e:
        raise _err(e)
    return ok({"interview": svc.candidate_view(iv, await ai.get_settings())})


@router.post("/interview/answer", summary="Nomzod: javob yuborish → keyingi savol")
async def interview_answer(body: AnswerBody, tasks: BackgroundTasks, me=Depends(current_user)):
    _rate_limit(me["tg"], "chat")
    iv = await aq.open_for_tg(me["tg"])
    if not iv:
        raise ApiError(409, "closed", "Suhbat yakunlangan.")
    try:
        res = await svc.answer(iv["id"], me["tg"], body.text, "app")
    except svc.InterviewError as e:
        raise _err(e)
    if res["finished"]:
        tasks.add_task(_evaluate_bg, iv["id"])
        await _clear_ai_state(me["tg"])
    view = svc.candidate_view(res["interview"], await ai.get_settings())
    return ok({"interview": view, "delayed": res["delayed"], "finished": res["finished"]})


@router.post("/interview/finish", summary="Nomzod: suhbatni yakunlash")
async def interview_finish(tasks: BackgroundTasks, me=Depends(current_user)):
    iv = await aq.open_for_tg(me["tg"])
    if not iv:
        raise ApiError(409, "closed", "Suhbat yakunlangan.")
    try:
        iv = await svc.finish_early(iv["id"], me["tg"], "app")
    except svc.InterviewError as e:
        raise _err(e)
    if iv["status"] == "finished":
        tasks.add_task(_evaluate_bg, iv["id"])
    await _clear_ai_state(me["tg"])
    return ok({"interview": svc.candidate_view(iv, await ai.get_settings())})


async def _clear_ai_state(tg):
    """Ilovada tugatilgan suhbat — botdagi «javob kutish» holati ham yopilsin."""
    await svc.set_bot_state(tg, None)


# =====================================================================
#                       HR: AI XULOSASI VA ZAXIRA
# =====================================================================
class FeedbackBody(BaseModel):
    value: str = Field(..., max_length=10)


class PoolInviteBody(BaseModel):
    vacancy_id: int
    application_ids: List[int] = Field(..., min_length=1, max_length=50)


@router.get("/hr/applications/{aid}/ai", summary="HR: arizaning AI xulosasi")
async def hr_ai(aid: int, me=section("hr")):
    return ok(await svc.hr_view(aid))


@router.get("/hr/ai-chats", summary="HR: 💬 nomzodlar chatlari (Telegram uslubida ro'yxat)")
async def hr_ai_chats(filter: str = "all", q: Optional[str] = Query(None, max_length=100),
                      me=section("hr")):
    return ok(await svc.chat_list(filter, q))


@router.get("/hr/ai-chats/{aid}", summary="HR: bitta nomzod chati — ariza, AI yozishmasi, "
                                          "tahlil va ball (o'qildi deb belgilanadi)")
async def hr_ai_chat(aid: int, me=section("hr")):
    from services.manager import ActionError
    try:
        return ok(await svc.hr_chat(aid))
    except ActionError as e:
        raise ApiError(404 if e.code == "not_found" else 409, e.code, e.message)


@router.post("/hr/applications/{aid}/ai/resume", summary="HR: AI keyingi savolni yozolmay "
                                                         "qolgan bo'lsa — qayta urinish")
async def hr_ai_resume(aid: int, me=section("hr")):
    _rate_limit(me["tg"], "ai")
    try:
        return ok(await svc.hr_resume(_bot(), aid))
    except svc.InterviewError as e:
        raise _err(e)


@router.post("/hr/applications/{aid}/ai/close", summary="HR: suhbatni yakunlab baholash")
async def hr_ai_close(aid: int, me=section("hr")):
    _rate_limit(me["tg"], "ai")
    try:
        return ok(await svc.hr_close(_bot(), aid))
    except svc.InterviewError as e:
        raise _err(e)


@router.post("/hr/applications/{aid}/ai/invite", summary="HR: 🤖 nomzodni AI suhbatga taklif")
async def hr_ai_invite(aid: int, me=section("hr")):
    _rate_limit(me["tg"], "ai")
    try:
        await svc.invite_for_hr(_bot(), aid, me["user"]["id"])
    except svc.InterviewError as e:
        raise _err(e)
    return ok(await svc.hr_view(aid))


@router.post("/hr/applications/{aid}/ai/evaluate", summary="HR: 🤖 AI tahlil / qayta baholash")
async def hr_ai_evaluate(aid: int, me=section("hr")):
    _rate_limit(me["tg"], "ai")
    try:
        await svc.evaluate_application(_bot(), aid, me["user"]["id"])
    except svc.InterviewError as e:
        raise _err(e)
    return ok(await svc.hr_view(aid))


@router.post("/hr/applications/{aid}/ai/feedback", summary="HR: AI to'g'ri baholadimi?")
async def hr_ai_feedback(aid: int, body: FeedbackBody, me=section("hr")):
    if body.value not in ("correct", "wrong"):
        raise ApiError(422, "invalid", "Qiymat: correct yoki wrong.")
    iv = await aq.latest_for_application(aid)
    if not iv or not await aq.set_feedback(iv["id"], body.value, me["user"]["id"]):
        raise ApiError(409, "handled", "Baholangan AI xulosasi yo'q.")
    return ok(await svc.hr_view(aid))


@router.get("/hr/pool", summary="HR: 🧲 nomzodlar zaxirasi (vakansiyaga moslik bilan)")
async def hr_pool(vacancy_id: Optional[int] = None, position: Optional[str] = None,
                  me=section("hr")):
    try:
        data = await ai_insights.pool(position=(position or "").strip()[:80] or None,
                                      vacancy_id=vacancy_id)
    except svc.InterviewError as e:
        raise _err(e)
    data["vacancies"] = [{"id": v["id"], "title": v.get("title"),
                          "branch": v.get("branch_name")}
                         for v in await q.list_vacancies(active_only=True) if not v.get("filled")]
    return ok(data)


@router.post("/hr/pool/invite", summary="HR: zaxiradagi nomzodlarga vakansiya taklifi")
async def hr_pool_invite(body: PoolInviteBody, me=section("hr")):
    _rate_limit(me["tg"], "write")
    try:
        res = await ai_insights.invite_from_pool(_bot(), me["user"], body.vacancy_id,
                                                 body.application_ids)
    except svc.InterviewError as e:
        raise _err(e)
    return ok(res)


# =====================================================================
#                       ADMIN: 🤖 AI SOZLAMALARI
# =====================================================================
class SettingsBody(BaseModel):
    ai_enabled: Optional[bool] = None
    ai_provider: Optional[str] = Field(None, max_length=10)
    ai_interview_enabled: Optional[bool] = None
    ai_interview_auto: Optional[bool] = None
    ai_interview_autostart: Optional[bool] = None
    ai_voice: Optional[bool] = None
    ai_director_report: Optional[bool] = None
    ai_max_questions: Optional[int] = None
    ai_strong_threshold: Optional[int] = None
    ai_pool_threshold: Optional[int] = None
    ai_monthly_limit: Optional[int] = None
    ai_economy: Optional[bool] = None
    ai_monthly_tokens: Optional[int] = None


class KeyBody(BaseModel):
    provider: str = Field(..., max_length=10)
    key: str = Field("", max_length=400)


class ModelBody(BaseModel):
    provider: str = Field(..., max_length=10)
    model: str = Field(..., max_length=120)


class FastModelBody(BaseModel):
    provider: str = Field(..., max_length=10)
    model: str = Field("", max_length=120)


class ProviderBody(BaseModel):
    provider: str = Field(..., max_length=10)


class RubricBody(BaseModel):
    position: str = Field(..., max_length=120)
    requirements: str = Field("", max_length=4000)


def _provider(name):
    if name not in ai.PROVIDERS:
        raise ApiError(422, "invalid", "Noma'lum provayder.")
    return name


def _pick_default_model(provider, models):
    """Kalit ulanganda model tanlanmagan bo'lsa — eng mos variant (admin keyin o'zgartiradi)."""
    if not models:
        return None
    if provider == "claude":
        for m in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5"):
            if m in models:
                return m
        return models[0]
    full = [m for m in models if not re.search(r"mini|nano|lite|preview|exp|audio|tts", m)]
    pool = full or models
    if provider == "openai":
        gpt = sorted([m for m in pool if re.match(r"^gpt-\d", m)], reverse=True)
        return (gpt or pool)[0]
    if provider == "groq":
        best = [m for m in pool if "versatile" in m or "120b" in m or "70b" in m]
        return sorted(best or pool, reverse=True)[0]
    pro = sorted([m for m in pool if "pro" in m], reverse=True)
    flash = sorted([m for m in pool if "flash" in m], reverse=True)
    return (pro or flash or pool)[0]


async def _admin_state():
    s = await ai.get_settings()
    period = now_tk().strftime("%Y-%m")
    usage, last_error = await aq.usage_period(period)
    purposes = await aq.usage_by_purpose(period)
    tokens = sum(u["input_tokens"] + u["output_tokens"] for u in usage)
    providers = []
    for pid, p in ai.PROVIDERS.items():
        key = await ai.provider_key(pid)
        providers.append({
            "id": pid, "label": p["label"], "vendor": p["vendor"],
            "key_masked": ai.mask_key(key), "key_source": await ai.key_source(pid),
            "model": await ai.provider_model(pid), "console": p["console"],
            "key_hint": p["key_hint"], "active": s["ai_provider"] == pid,
            "voice": pid in ai.VOICE_PROVIDERS, "fast_model": await ai.fast_model(pid),
        })
    for u in usage:
        u["cost_usd"] = ai.estimate_cost(u["provider"], u["model"], u["input_tokens"],
                                         u["output_tokens"])
    positions = [p["name"] for p in await q.list_positions()]
    return {
        "settings": s, "providers": providers, "ready": await ai.is_ready(),
        "voice_ready": bool(await ai.voice_config()),
        "usage": {"period": period, "rows": usage,
                  "calls": sum(u["calls"] for u in usage),
                  "cost_usd": round(sum(u["cost_usd"] or 0 for u in usage), 2),
                  "tokens": tokens, "token_limit": s["ai_monthly_tokens"],
                  "purposes": purposes, "last_error": last_error},
        "interviews": await aq.interviews_in_period(period),
        "feedback": await aq.feedback_stats(),
        "rubrics": await aq.list_rubrics(),
        "positions": [{"name": n, "key": svc.position_key(n)} for n in positions],
    }


@router.get("/admin/ai", summary="Admin: 🤖 AI sozlamalari, ulanishlar, sarf")
async def admin_ai(me=section("admin")):
    return ok(await _admin_state())


@router.put("/admin/ai/settings", summary="Admin: AI sozlamalarini saqlash")
async def admin_ai_settings(body: SettingsBody, me=section("admin")):
    _rate_limit(me["tg"], "write")
    data = body.model_dump(exclude_none=True)
    if "ai_provider" in data:
        _provider(data["ai_provider"])
    if data.get("ai_enabled") or ("ai_provider" in data and
                                  (await ai.get_settings())["ai_enabled"]):
        prov = data.get("ai_provider") or (await ai.get_settings())["ai_provider"]
        try:
            await ai.config_for(prov)
        except ai.AIError:
            raise ApiError(422, "ai_not_configured",
                           f"Avval {ai.PROVIDERS[prov]['label']} kalitini ulang.")
    for key, value in data.items():
        if key in ai.BOOL_SETTINGS:
            value = "1" if value else "0"
        elif key in ai.INT_SETTINGS:
            lo, hi = ai.INT_SETTINGS[key]
            value = str(max(lo, min(hi, int(value))))
        await q.set_setting(key, str(value))
    return ok(await _admin_state())


@router.post("/admin/ai/key", summary="Admin: provayder kalitini ulash (tekshirib saqlanadi) "
                                     "yoki o'chirish (bo'sh kalit)")
async def admin_ai_key(body: KeyBody, me=section("admin")):
    _rate_limit(me["tg"], "ai")
    prov = _provider(body.provider)
    key = re.sub(r"\s+", "", body.key or "")
    if not key:
        await q.set_setting(f"ai_key_{prov}", "")
        s = await ai.get_settings()
        if s["ai_provider"] == prov and s["ai_enabled"] and not await ai.provider_key(prov):
            await q.set_setting("ai_enabled", "0")
        return ok({**await _admin_state(), "models": []})
    try:
        models = await ai.list_models(prov, key)
    except ai.AIError as e:
        raise _err(e)
    await q.set_setting(f"ai_key_{prov}", key)
    current = (await q.get_setting(f"ai_model_{prov}", "") or "").strip()
    if not current or (models and current not in models):
        pick = _pick_default_model(prov, models)
        if pick:
            await q.set_setting(f"ai_model_{prov}", pick)
    return ok({**await _admin_state(), "models": models})


@router.get("/admin/ai/models", summary="Admin: kalit bilan ochiq modellar")
async def admin_ai_models(provider: str, me=section("admin")):
    prov = _provider(provider)
    key = await ai.provider_key(prov)
    if not key:
        raise ApiError(422, "ai_not_configured", "Avval kalitni ulang.")
    try:
        return ok({"models": await ai.list_models(prov, key)})
    except ai.AIError as e:
        raise _err(e)


@router.put("/admin/ai/model", summary="Admin: provayder modelini tanlash")
async def admin_ai_model(body: ModelBody, me=section("admin")):
    prov = _provider(body.provider)
    model = body.model.strip()
    if not re.match(r"^[\w.\-:/]+$", model):
        raise ApiError(422, "invalid", "Model nomi noto'g'ri.")
    await q.set_setting(f"ai_model_{prov}", model)
    return ok(await _admin_state())


@router.put("/admin/ai/fast-model", summary="Admin: 💰 tejamkor rejimda suhbat savollari "
                                          "uchun tezkor model (bo'sh — asosiy model)")
async def admin_ai_fast_model(body: FastModelBody, me=section("admin")):
    prov = _provider(body.provider)
    model = body.model.strip()
    if model and not re.match(r"^[\w.\-:/]+$", model):
        raise ApiError(422, "invalid", "Model nomi noto'g'ri.")
    # Bo'sh qiymat ham saqlanadi: «asosiy model bilan» degani (standart tezkor model o'rniga)
    await q.set_setting(f"ai_fast_model_{prov}", model or "-")
    return ok(await _admin_state())


@router.post("/admin/ai/test", summary="Admin: ulanishni sinash (qisqa so'rov)")
async def admin_ai_test(body: ProviderBody, me=section("admin")):
    _rate_limit(me["tg"], "ai")
    prov = _provider(body.provider)
    try:
        res = await ai.test_connection(prov, model=await ai.provider_model(prov))
    except ai.AIError as e:
        raise _err(e)
    return ok({"reply": res["reply"], "latency_ms": res["latency_ms"],
               "models": len(res["models"])})


@router.put("/admin/ai/rubrics", summary="Admin: lavozim bo'yicha baholash mezonlari "
                                        "(bo'sh matn — o'chirish)")
async def admin_ai_rubric(body: RubricBody, me=section("admin")):
    title = body.position.strip()
    key = "*" if title == "*" else svc.position_key(title)
    if not key:
        raise ApiError(422, "invalid", "Lavozim nomi bo'sh.")
    text = body.requirements.strip()
    if not text:
        await aq.delete_rubric(key)
    else:
        await aq.upsert_rubric(key, "Umumiy (barcha lavozimlar)" if key == "*" else title, text,
                               me["user"]["id"])
    return ok({"rubrics": await aq.list_rubrics()})


# =====================================================================
#                       DIREKTOR: 📈 OYLIK AI TAHLIL
# =====================================================================
class PeriodBody(BaseModel):
    period: str = Field(..., max_length=7)


@router.get("/director/ai-report", summary="Direktor: oylik AI tahlil")
async def director_ai_report(period: Optional[str] = None, me=section("director")):
    default = ai_insights.prev_period(now_tk().strftime("%Y-%m"))
    period = period if period and PERIOD_RE.match(period) else default
    return ok({
        "period": period, "default_period": default,
        "current_period": now_tk().strftime("%Y-%m"),
        "report": await ai_insights.get_director_report(period),
        "history": await aq.list_reports(),
        "ready": await ai.is_ready(),
    })


@router.post("/director/ai-report", summary="Direktor: tahlilni hozir tuzish / yangilash")
async def director_ai_report_build(body: PeriodBody, me=section("director")):
    _rate_limit(me["tg"], "ai")
    if not PERIOD_RE.match(body.period):
        raise ApiError(422, "invalid", "Oy formati: YYYY-MM.")
    if body.period > now_tk().strftime("%Y-%m"):
        raise ApiError(422, "invalid", "Kelajak oyi uchun tahlil yo'q.")
    try:
        report = await ai_insights.build_director_report(body.period, me["user"]["id"])
    except ai.AIError as e:
        raise _err(e)
    return ok({"period": body.period, "report": report, "history": await aq.list_reports(),
               "ready": True})
