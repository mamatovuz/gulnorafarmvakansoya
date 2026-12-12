"""🤖 AI provayderlari — Claude (Anthropic), ChatGPT (OpenAI), Gemini (Google), Groq bitta interfeysda.

Admin ilovadagi «🤖 AI sozlamalari»da provayderni tanlaydi, kalitni (token) kiritadi va
modelni tanlaydi — kod shu sozlamalar bilan ishlaydi. Kalit bazada bo'lmasa muhit
o'zgaruvchisidan olinadi (ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY / GROQ_API_KEY).

💰 Tejamkor rejim (standart yoqilgan): suhbat savollari arzon «tezkor» modelda, javob
uzunligi va fikrlash darajasi cheklangan; oylik token limiti oshsa AI to'xtaydi.

Hamma chaqiruvlar `generate()` orqali o'tadi: xabarlar provayder formatiga o'giriladi,
JSON javob talab qilinsa tekshiriladi, tokenlar `ai_usage` ga yoziladi, xatolar
foydalanuvchiga tushunarli `AIError` ga aylantiriladi.
"""
import asyncio
import base64
import json
import logging
import os
import re
import time
from dataclasses import dataclass

import httpx

from database import ai_queries as aq
from database import queries as q

logger = logging.getLogger("hrbot.ai")

PROVIDERS = {
    "claude": {"label": "Claude", "vendor": "Anthropic", "default_model": "claude-opus-5-5",
               "env": "ANTHROPIC_API_KEY", "key_hint": "sk-ant-…",
               "console": "https://console.anthropic.com/settings/keys"},
    "openai": {"label": "ChatGPT", "vendor": "OpenAI", "default_model": "",
               "env": "OPENAI_API_KEY", "key_hint": "sk-…",
               "console": "https://platform.openai.com/api-keys"},
    "gemini": {"label": "Gemini", "vendor": "Google", "default_model": "",
               "env": "GEMINI_API_KEY", "key_hint": "AIza…",
               "console": "https://aistudio.google.com/apikey"},
    # Groq — OpenAI bilan mos API, juda tez va arzon (Llama, Qwen, GPT-OSS…); ovoz: Whisper
    "groq": {"label": "Groq", "vendor": "Groq", "default_model": "",
             "env": "GROQ_API_KEY", "key_hint": "gsk_…",
             "console": "https://console.groq.com/keys"},
}
# Ovozli javobni matnga aylantira oladiganlar (Claude audio qabul qilmaydi)
VOICE_PROVIDERS = ("openai", "groq", "gemini")
# 💰 Tejamkor rejimda suhbat savollari uchun standart tezkor model (admin o'zgartira oladi)
FAST_DEFAULTS = {"claude": "claude-haiku-5-5"}

SETTING_DEFAULTS = {
    "ai_enabled": "0",               # umumiy kalit
    "ai_provider": "claude",
    "ai_interview_enabled": "1",     # nomzod bilan saralash suhbati
    "ai_interview_auto": "1",        # ariza kelishi bilan avtomatik taklif
    "ai_interview_autostart": "1",   # AI arizani tahlil qilib birinchi savolni o'zi yuboradi
    "ai_max_questions": "7",
    "ai_strong_threshold": "80",     # «🔥 kuchli nomzod» chegarasi
    "ai_pool_threshold": "65",       # nomzodlar zaxirasi chegarasi
    "ai_monthly_limit": "300",       # oyiga nechta suhbat
    "ai_voice": "1",                 # ovozli javoblar (ChatGPT yoki Gemini kaliti kerak)
    "ai_director_report": "1",       # direktorga oylik AI tahlil
    "ai_voice_model_openai": "whisper-1",
    "ai_voice_model_groq": "whisper-large-v3-turbo",
    "ai_economy": "1",               # 💰 tejamkor rejim
    "ai_monthly_tokens": "0",        # oylik token limiti (0 — cheklanmagan)
}
INT_SETTINGS = {"ai_max_questions": (3, 12), "ai_strong_threshold": (50, 100),
                "ai_pool_threshold": (30, 100), "ai_monthly_limit": (0, 100000),
                "ai_monthly_tokens": (0, 2_000_000_000)}
BOOL_SETTINGS = ("ai_enabled", "ai_interview_enabled", "ai_interview_auto",
                 "ai_interview_autostart", "ai_voice", "ai_director_report", "ai_economy")

# Claude narxlari ($ / 1M token: kirish, chiqish) — taxminiy xarajatni ko'rsatish uchun
CLAUDE_PRICES = {
    "claude-fable-5-2": (8.0, 40.0), "claude-opus-5-5": (4.0, 20.0), "claude-opus-5": (5.0, 25.0),
    "claude-opus-4-8": (5.0, 25.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-sonnet-5": (2.0, 10.0),
    "claude-sonnet-4-6": (3.0, 15.0), "claude-haiku-5-5": (0.10, 0.50), "claude-haiku-4-5": (1.0, 5.0),
}
# Rad etilsa (refusal) server o'zi zaxira modelda qayta urinadi — shu modellar uchun
CLAUDE_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5",
                          "claude-opus-5", "claude-sonnet-5-5"}

OPENAI_BASE = "https://api.openai.com/v1"
GROQ_BASE = "https://api.groq.com/openai/v1"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"

ERROR_TEXT = {
    "not_configured": "AI ulanmagan: admin «🤖 AI sozlamalari»da kalit va modelni kiritsin.",
    "disabled": "AI o'chirilgan.",
    "auth": "Kalit (token) noto'g'ri yoki ruxsati yo'q.",
    "model": "Bu model topilmadi yoki kalitga ochiq emas — boshqa modelni tanlang.",
    "rate_limit": "Provayder so'rovlar chegarasiga yetdi — birozdan keyin qayta urinib ko'ring.",
    "quota": "Provayder hisobida mablag' (limit) tugagan.",
    "refused": "AI bu so'rovga javob berishdan bosh tortdi.",
    "timeout": "AI javobi kechikdi — qayta urinib ko'ring.",
    "network": "AI serveriga ulanib bo'lmadi (internet).",
    "bad_response": "AI javobini o'qib bo'lmadi — qayta urinib ko'ring.",
    "unsupported": "Bu amal tanlangan provayderda ishlamaydi.",
    "budget": "Shu oyning AI token limiti tugadi — admin «🤖 AI sozlamalari»da limitni oshirishi mumkin.",
    "api": "AI xizmatida xatolik.",
}


class AIError(Exception):
    def __init__(self, code, detail=None):
        self.code = code
        self.detail = (str(detail) if detail else "")[:300]
        super().__init__(ERROR_TEXT.get(code, ERROR_TEXT["api"]))

    @property
    def text(self):
        return str(self)


@dataclass
class AIResult:
    text: str
    data: object = None
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = ""
    model: str = ""


# ================= SOZLAMALAR =================
async def get_settings():
    out = {}
    for key, default in SETTING_DEFAULTS.items():
        val = await q.get_setting(key, default)
        out[key] = default if val is None else val
    for key in BOOL_SETTINGS:
        out[key] = str(out[key]) == "1"
    for key, (lo, hi) in INT_SETTINGS.items():
        try:
            out[key] = max(lo, min(hi, int(out[key])))
        except (TypeError, ValueError):
            out[key] = int(SETTING_DEFAULTS[key])
    if out["ai_provider"] not in PROVIDERS:
        out["ai_provider"] = "claude"
    return out


async def provider_key(provider):
    key = (await q.get_setting(f"ai_key_{provider}", "") or "").strip()
    if not key:
        key = (os.getenv(PROVIDERS[provider]["env"]) or "").strip()
    return key


async def key_source(provider):
    if (await q.get_setting(f"ai_key_{provider}", "") or "").strip():
        return "db"
    return "env" if (os.getenv(PROVIDERS[provider]["env"]) or "").strip() else None


async def provider_model(provider):
    model = (await q.get_setting(f"ai_model_{provider}", "") or "").strip()
    return model or PROVIDERS[provider]["default_model"]


async def fast_model(provider):
    """💰 Tejamkor rejimda suhbat savollari uchun model (bo'sh — asosiy model)."""
    model = (await q.get_setting(f"ai_fast_model_{provider}", "") or "").strip()
    if model == "-":          # admin «asosiy model bilan» ni tanlagan
        return ""
    return model or FAST_DEFAULTS.get(provider, "")


async def task_config(task):
    """Vazifaga mos sozlama. Tejamkor rejimda nomzod bilan suhbat (eng ko'p chaqiriladigan
    qism) arzon tezkor modelda ketadi; baholash va hisobot — asosiy modelda."""
    cfg = await active_config()
    if task in ("interview", "voice") and (await get_settings())["ai_economy"]:
        fm = await fast_model(cfg["provider"])
        if fm and fm != cfg["model"]:
            return {**cfg, "model": fm, "main_model": cfg["model"]}
    return cfg


def mask_key(key):
    key = (key or "").strip()
    if not key:
        return None
    if len(key) <= 10:
        return "•" * len(key)
    return f"{key[:6]}…{key[-4:]}"


async def config_for(provider):
    if provider not in PROVIDERS:
        raise AIError("not_configured")
    key = await provider_key(provider)
    model = await provider_model(provider)
    if not key or not model:
        raise AIError("not_configured")
    return {"provider": provider, "key": key, "model": model}


async def active_config(require_enabled=True):
    s = await get_settings()
    if require_enabled and not s["ai_enabled"]:
        raise AIError("disabled")
    return await config_for(s["ai_provider"])


async def is_ready():
    try:
        await active_config()
        return True
    except AIError:
        return False


def estimate_cost(provider, model, input_tokens, output_tokens):
    """Faqat Claude uchun ($) — boshqa provayderlarda narx modelga qarab o'zgaradi."""
    if provider != "claude":
        return None
    price = CLAUDE_PRICES.get(model or "")
    if not price:
        return None
    return round((input_tokens * price[0] + output_tokens * price[1]) / 1_000_000, 4)


# ================= XABAR QISMLARI =================
def part_text(text):
    return {"type": "text", "text": str(text)}


def part_image(data, mime="image/jpeg"):
    return {"type": "image", "mime": mime, "data": base64.b64encode(data).decode()}


def part_pdf(data):
    return {"type": "pdf", "data": base64.b64encode(data).decode()}


def _parts(content):
    if isinstance(content, str):
        return [part_text(content)]
    return list(content or [])


def parse_json(text):
    """Model javobidan JSON obyektni ajratadi (```json ...``` o'ramlari ham)."""
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    try:
        val = json.loads(t)
        return val if isinstance(val, dict) else None
    except ValueError:
        pass
    start, end = t.find("{"), t.rfind("}")
    if start >= 0 and end > start:
        try:
            val = json.loads(t[start:end + 1])
            return val if isinstance(val, dict) else None
        except ValueError:
            return None
    return None


def _json_hint(schema):
    return ("\n\nRespond with ONLY one JSON object (no prose, no code fences) that matches "
            "this JSON Schema:\n" + json.dumps(schema, ensure_ascii=False))


# ================= ASOSIY CHAQIRUV =================
async def generate(system, messages, *, schema=None, max_tokens=4000, effort="medium",
                   purpose="general", ref=None, cfg=None, timeout=120, cache=False):
    """Bitta AI so'rovi. `messages` — [{"role": "user"|"assistant", "content": str | [qism]}].
    `schema` berilsa — javob JSON (AIResult.data) bo'lishi shart."""
    cfg = cfg or await active_config()
    provider, model = cfg["provider"], cfg["model"]
    if purpose != "test":
        limit = (await get_settings())["ai_monthly_tokens"]
        if limit and await aq.month_tokens() >= limit:
            await aq.log_usage(purpose, provider, model, ok=False, error="budget: oylik limit", ref=ref)
            raise AIError("budget")
    try:
        res = await _dispatch(cfg, system, messages, schema=schema, max_tokens=max_tokens,
                              effort=effort, timeout=timeout, cache=cache)
    except AIError as e:
        await aq.log_usage(purpose, provider, model, ok=False,
                           error=f"{e.code}: {e.detail}".strip(": "), ref=ref)
        raise
    except Exception as e:  # kutilmagan — foydalanuvchiga umumiy xato
        logger.exception("AI so'rovida kutilmagan xato (%s/%s)", provider, model)
        await aq.log_usage(purpose, provider, model, ok=False, error=f"api: {e}", ref=ref)
        raise AIError("api", e) from e
    if schema is not None:
        res.data = parse_json(res.text)
        if res.data is None:
            await aq.log_usage(purpose, provider, model, res.input_tokens, res.output_tokens,
                               ok=False, error="bad_response: JSON emas", ref=ref)
            raise AIError("bad_response", res.text[:200])
    await aq.log_usage(purpose, provider, model, res.input_tokens, res.output_tokens, ref=ref)
    return res


async def _dispatch(cfg, system, messages, *, schema, max_tokens, effort, timeout, cache):
    provider = cfg["provider"]
    if provider == "claude":
        return await _claude(cfg, system, messages, schema, max_tokens, effort, timeout, cache)
    if provider == "openai":
        return await _openai(cfg, system, messages, schema, max_tokens, timeout)
    if provider == "gemini":
        return await _gemini(cfg, system, messages, schema, max_tokens, timeout)
    if provider == "groq":
        return await _openai(cfg, system, messages, schema, max_tokens, timeout,
                             base=GROQ_BASE, provider="groq")
    raise AIError("not_configured")


# ---------------- Claude (Anthropic SDK) ----------------
def _claude_supports_effort(model):
    m = model or ""
    if re.match(r"claude-(opus|sonnet|haiku|fable|mythos)-5", m):
        return True
    return bool(re.match(r"claude-opus-4-[5-8]", m) or m.startswith("claude-sonnet-4-6"))


def _claude_content(content):
    out = []
    for p in _parts(content):
        if p["type"] == "text":
            out.append({"type": "text", "text": p["text"]})
        elif p["type"] == "image":
            out.append({"type": "image", "source": {"type": "base64", "media_type": p["mime"],
                                                    "data": p["data"]}})
        elif p["type"] == "pdf":
            out.append({"type": "document", "source": {"type": "base64",
                                                       "media_type": "application/pdf",
                                                       "data": p["data"]}})
    return out


async def _claude(cfg, system, messages, schema, max_tokens, effort, timeout, cache):
    import anthropic

    model = cfg["model"]
    kwargs = {"model": model, "max_tokens": max_tokens, "system": system,
              "messages": [{"role": m["role"], "content": _claude_content(m["content"])}
                           for m in messages]}
    output_config = {}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    if effort and _claude_supports_effort(model):
        output_config["effort"] = effort
    if output_config:
        kwargs["output_config"] = output_config
    if cache:
        kwargs["cache_control"] = {"type": "ephemeral"}

    client = anthropic.AsyncAnthropic(api_key=cfg["key"], timeout=timeout, max_retries=2)

    async def call(kw):
        if model in CLAUDE_FALLBACK_MODELS:
            # Rad etilsa (refusal) — server o'zi mos zaxira modelda qayta urinadi
            return await client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
        return await client.messages.create(**kw)

    try:
        try:
            resp = await call(kwargs)
        except anthropic.BadRequestError as e:
            # Eski modellar JSON sxema / effort ni qo'llamasligi mumkin — oddiy so'rov bilan
            if "output_config" not in kwargs or "credit" in str(e).lower():
                raise
            kw = dict(kwargs)
            kw.pop("output_config")
            if schema is not None:
                kw["system"] = system + _json_hint(schema)
            logger.info("Claude: output_config qabul qilinmadi (%s) — oddiy so'rov", e)
            resp = await call(kw)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise AIError("auth", e) from e
    except anthropic.NotFoundError as e:
        raise AIError("model", e) from e
    except anthropic.RateLimitError as e:
        raise AIError("rate_limit", e) from e
    except anthropic.APITimeoutError as e:
        raise AIError("timeout", e) from e
    except anthropic.APIConnectionError as e:
        raise AIError("network", e) from e
    except anthropic.BadRequestError as e:
        raise AIError("quota" if "credit" in str(e).lower() else "api", e) from e
    except anthropic.APIStatusError as e:
        raise AIError("api", e) from e
    finally:
        await client.close()

    if getattr(resp, "stop_reason", None) == "refusal":
        raise AIError("refused")
    text = "".join(getattr(b, "text", "") or "" for b in resp.content
                   if getattr(b, "type", "") == "text")
    u = resp.usage
    tin = (getattr(u, "input_tokens", 0) or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0) \
        + (getattr(u, "cache_read_input_tokens", 0) or 0)
    return AIResult(text=text, input_tokens=tin, output_tokens=getattr(u, "output_tokens", 0) or 0,
                    provider="claude", model=getattr(resp, "model", None) or model)


# ---------------- HTTP yordamchi (OpenAI / Gemini) ----------------
def _http_error(status, body_text, provider):
    low = (body_text or "").lower()
    if status in (401, 403) or "api key not valid" in low or "invalid_api_key" in low \
            or "api_key_invalid" in low:
        return AIError("auth", body_text)
    if status == 404 or "model_not_found" in low:
        return AIError("model", body_text)
    if status == 429:
        return AIError("quota" if "quota" in low or "billing" in low else "rate_limit", body_text)
    if status == 400 and "model" in low and ("not exist" in low or "unknown" in low
                                             or "not found" in low):
        return AIError("model", body_text)
    return AIError("api", f"{provider} HTTP {status}: {body_text}")


async def _request(method, url, *, headers, timeout, provider, json_body=None, files=None,
                   data=None, params=None):
    """Bitta HTTP so'rov; 429/5xx/uzilishda bir marta qayta urinadi."""
    last = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.request(method, url, headers=headers, json=json_body,
                                            files=files, data=data, params=params)
        except httpx.TimeoutException as e:
            last = AIError("timeout", e)
        except httpx.HTTPError as e:
            last = AIError("network", e)
        else:
            if resp.status_code < 400:
                try:
                    return resp.json()
                except ValueError as e:
                    raise AIError("bad_response", resp.text[:200]) from e
            last = _http_error(resp.status_code, resp.text[:500], provider)
            if resp.status_code not in (429, 500, 502, 503, 504) or last.code == "quota":
                raise last
        if attempt == 0:
            await asyncio.sleep(1.5)
    raise last


# ---------------- ChatGPT (OpenAI) ----------------
def _groq_vision(model):
    m = (model or "").lower()
    return any(x in m for x in ("vision", "llama-4", "scout", "maverick"))


def _openai_content(content, provider="openai", model=""):
    parts = _parts(content)
    if provider == "groq":
        # Groq fayl (PDF) qabul qilmaydi, rasmni faqat vision modellar o'qiydi — qolganlari
        # o'rniga qisqa izoh (aks holda so'rov xato bilan qaytadi va token behuda ketadi)
        keep = []
        for p in parts:
            if p["type"] == "text" or (p["type"] == "image" and _groq_vision(model)):
                keep.append(p)
            elif not any(k.get("_skip") for k in keep):
                keep.append({"type": "text", "_skip": True,
                             "text": "[Attached resume file omitted: this AI model cannot read files.]"})
        parts = keep
    if all(p["type"] == "text" for p in parts):
        return "\n\n".join(p["text"] for p in parts)
    out = []
    for p in parts:
        if p["type"] == "text":
            out.append({"type": "text", "text": p["text"]})
        elif p["type"] == "image":
            out.append({"type": "image_url",
                        "image_url": {"url": f"data:{p['mime']};base64,{p['data']}"}})
        elif p["type"] == "pdf":
            out.append({"type": "file", "file": {
                "filename": "resume.pdf", "file_data": f"data:application/pdf;base64,{p['data']}"}})
    return out


async def _openai(cfg, system, messages, schema, max_tokens, timeout, base=OPENAI_BASE,
                  provider="openai"):
    sys_text = system + (_json_hint(schema) if schema is not None else "")
    body = {"model": cfg["model"],
            "messages": [{"role": "system", "content": sys_text}] + [
                {"role": m["role"], "content": _openai_content(m["content"], provider, cfg["model"])}
                for m in messages],
            "max_completion_tokens": max_tokens}
    if schema is not None:
        body["response_format"] = {"type": "json_object"}
    data = await _request("POST", f"{base}/chat/completions", json_body=body,
                          headers={"Authorization": f"Bearer {cfg['key']}"}, timeout=timeout,
                          provider=provider)
    choices = data.get("choices") or []
    if not choices:
        raise AIError("bad_response", json.dumps(data)[:200])
    msg = choices[0].get("message") or {}
    # Fikrlovchi modellar (Qwen va b.) javob boshiga <think>…</think> qo'yishi mumkin
    text = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
    if choices[0].get("finish_reason") == "content_filter" or (not text and msg.get("refusal")):
        raise AIError("refused", msg.get("refusal"))
    usage = data.get("usage") or {}
    return AIResult(text=text, input_tokens=usage.get("prompt_tokens") or 0,
                    output_tokens=usage.get("completion_tokens") or 0,
                    provider=provider, model=data.get("model") or cfg["model"])


# ---------------- Gemini (Google) ----------------
def _gemini_model(model):
    return (model or "").removeprefix("models/")


def _gemini_parts(content):
    out = []
    for p in _parts(content):
        if p["type"] == "text":
            out.append({"text": p["text"]})
        elif p["type"] in ("image", "audio"):
            out.append({"inlineData": {"mimeType": p["mime"], "data": p["data"]}})
        elif p["type"] == "pdf":
            out.append({"inlineData": {"mimeType": "application/pdf", "data": p["data"]}})
    return out


async def _gemini(cfg, system, messages, schema, max_tokens, timeout):
    sys_text = system + (_json_hint(schema) if schema is not None else "")
    gen = {"maxOutputTokens": max_tokens}
    if schema is not None:
        gen["responseMimeType"] = "application/json"
    body = {"systemInstruction": {"parts": [{"text": sys_text}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": _gemini_parts(m["content"])} for m in messages],
            "generationConfig": gen}
    data = await _request(
        "POST", f"{GEMINI_BASE}/models/{_gemini_model(cfg['model'])}:generateContent",
        json_body=body, headers={"x-goog-api-key": cfg["key"]}, timeout=timeout,
        provider="gemini")
    if (data.get("promptFeedback") or {}).get("blockReason"):
        raise AIError("refused", data["promptFeedback"]["blockReason"])
    cands = data.get("candidates") or []
    if not cands:
        raise AIError("bad_response", json.dumps(data)[:200])
    cand = cands[0]
    if cand.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
        raise AIError("refused", cand.get("finishReason"))
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", [])
                   if not p.get("thought"))
    um = data.get("usageMetadata") or {}
    return AIResult(text=text, input_tokens=um.get("promptTokenCount") or 0,
                    output_tokens=(um.get("candidatesTokenCount") or 0)
                    + (um.get("thoughtsTokenCount") or 0),
                    provider="gemini", model=cfg["model"])


# ================= MODELLAR RO'YXATI / ULANISHNI TEKSHIRISH =================
_GROQ_SKIP = ("whisper", "tts", "guard", "orpheus", "playai", "distil")
_OPENAI_SKIP = ("embedding", "tts", "whisper", "dall-e", "transcribe", "audio", "realtime",
                "image", "moderation", "search", "davinci", "babbage", "instruct", "codex")


async def list_models(provider, key):
    """Kalit bilan ochiq bo'lgan suhbat modellari (kalitni tekshirish ham shu)."""
    if provider == "claude":
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=key, timeout=30, max_retries=1)
        try:
            ids = [m.id async for m in client.models.list(limit=100)]
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            raise AIError("auth", e) from e
        except anthropic.APIConnectionError as e:
            raise AIError("network", e) from e
        except anthropic.APIStatusError as e:
            raise AIError("api", e) from e
        finally:
            await client.close()
        return [i for i in ids if i.startswith("claude")]
    if provider == "openai":
        data = await _request("GET", f"{OPENAI_BASE}/models", timeout=30, provider="openai",
                              headers={"Authorization": f"Bearer {key}"})
        ids = sorted({m.get("id", "") for m in data.get("data") or []}, reverse=True)
        return [i for i in ids if i.startswith(("gpt", "o", "chatgpt"))
                and not any(s in i for s in _OPENAI_SKIP)]
    if provider == "gemini":
        data = await _request("GET", f"{GEMINI_BASE}/models", timeout=30, provider="gemini",
                              headers={"x-goog-api-key": key}, params={"pageSize": 1000})
        out = []
        for m in data.get("models") or []:
            name = _gemini_model(m.get("name", ""))
            if "generateContent" in (m.get("supportedGenerationMethods") or []) \
                    and name.startswith("gemini") and "embedding" not in name:
                out.append(name)
        return sorted(set(out), reverse=True)
    if provider == "groq":
        data = await _request("GET", f"{GROQ_BASE}/models", timeout=30, provider="groq",
                              headers={"Authorization": f"Bearer {key}"})
        ids = sorted({m.get("id", "") for m in data.get("data") or []
                      if m.get("active", True) is not False})
        return [i for i in ids if i and not any(x in i.lower() for x in _GROQ_SKIP)]
    raise AIError("not_configured")


async def test_connection(provider, key=None, model=None):
    """Kalitni tekshiradi (modellar ro'yxati) va model berilsa — qisqa sinov so'rovi."""
    key = key or await provider_key(provider)
    if not key:
        raise AIError("not_configured")
    started = time.monotonic()
    models = await list_models(provider, key)
    reply = None
    if model:
        res = await generate(
            "You are a connectivity check. Answer with one word.",
            [{"role": "user", "content": "Reply with the single word: OK"}],
            max_tokens=1024, effort="low", purpose="test",
            cfg={"provider": provider, "key": key, "model": model}, timeout=60)
        reply = (res.text or "").strip()[:40]
    return {"ok": True, "models": models[:200], "reply": reply,
            "latency_ms": int((time.monotonic() - started) * 1000)}


# ================= OVOZ → MATN =================
async def voice_config():
    """Ovozli javoblarni matnga aylantirish uchun provayder (Claude audio qabul qilmaydi):
    faol provayder ChatGPT/Gemini bo'lsa — o'sha, aks holda kaliti bor birinchisi."""
    s = await get_settings()
    if not s["ai_enabled"] or not s["ai_voice"]:
        return None
    order = [s["ai_provider"]] + [p for p in VOICE_PROVIDERS if p != s["ai_provider"]]
    for p in order:
        if p not in VOICE_PROVIDERS:
            continue
        key = await provider_key(p)
        if not key:
            continue
        if p in ("openai", "groq"):
            return {"provider": p, "key": key,
                    "model": s[f"ai_voice_model_{p}"] or ("whisper-1" if p == "openai"
                                                          else "whisper-large-v3-turbo")}
        model = await provider_model("gemini")
        if model:
            return {"provider": "gemini", "key": key, "model": model}
    return None


async def transcribe(audio, mime="audio/ogg", ref=None):
    cfg = await voice_config()
    if not cfg:
        raise AIError("unsupported")
    if cfg["provider"] in ("openai", "groq"):
        prov = cfg["provider"]
        base = OPENAI_BASE if prov == "openai" else GROQ_BASE
        try:
            data = await _request(
                "POST", f"{base}/audio/transcriptions", timeout=90, provider=prov,
                headers={"Authorization": f"Bearer {cfg['key']}"},
                files={"file": ("voice.ogg", audio, mime)}, data={"model": cfg["model"]})
        except AIError as e:
            await aq.log_usage("voice", prov, cfg["model"], ok=False,
                               error=f"{e.code}: {e.detail}", ref=ref)
            raise
        await aq.log_usage("voice", prov, cfg["model"], ref=ref)
        return (data.get("text") or "").strip()
    res = await generate(
        "Transcribe the audio verbatim in its original language (Uzbek or Russian). "
        "Return only the transcript text.",
        [{"role": "user", "content": [
            {"type": "audio", "mime": mime, "data": base64.b64encode(audio).decode()},
            part_text("Transcribe this voice message.")]}],
        max_tokens=1500, purpose="voice", ref=ref, cfg=cfg, timeout=90)
    return (res.text or "").strip()
