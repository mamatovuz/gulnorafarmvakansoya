"""⚡ Groq provayderi va 💰 token tejash:
Groq OpenAI bilan mos API orqali ishlaydi (fayl yuborilmaydi, <think> tozalanadi, ovoz — Whisper),
tejamkor rejimda suhbat savollari arzon tezkor modelda, baholash asosiy modelda; tezkor model
ishlamasa asosiy modelga qaytadi; oylik token limiti oshsa AI to'xtaydi; admin sarfni
maqsad bo'yicha ko'radi."""
import json

import pytest

from conftest import run, sql
from test_ai_features import (ADMIN_TG, APP, CAND_TG, FakeAI, _app, _invite, _seed, _to,
                              bot)  # noqa: F401  (bot — fixture)
from test_miniapp_api import H


class ModelAI(FakeAI):
    """Qaysi model chaqirilganini ham yozib oladi; kerak bo'lsa tezkor modelni «yo'q» qiladi."""

    def __init__(self):
        super().__init__()
        self.models = []
        self.missing = set()

    async def __call__(self, cfg, system, messages, **kw):
        from services.ai_client import AIError
        self.models.append(cfg["model"])
        if cfg["model"] in self.missing:
            raise AIError("model", "soxta: model topilmadi")
        return await super().__call__(cfg, system, messages, **kw)


@pytest.fixture
def fake(env, monkeypatch):
    from services import ai_client
    f = ModelAI()
    monkeypatch.setattr(ai_client, "_dispatch", f)
    return f


def test_economy_interview_on_fast_model_evaluation_on_main(env, bot, fake):
    _seed(env, autostart=True, max_q=3)
    _app(env)
    _invite(env, bot)
    assert fake.models[0] == "claude-haiku-5-5"          # 1-savol: tezkor model
    for _ in range(3):
        env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": "Javob"})
    if sql(env, "SELECT status FROM ai_interviews")[0]["status"] == "active":
        from services import ai_interview
        run(env, ai_interview.hr_close, None, 601)
    evals = [m for m, c in zip(fake.models, fake.calls) if c["kind"] == "evaluate"]
    assert evals and set(evals) == {"claude-opus-5-5"}   # baholash — asosiy modelda
    assert set(m for m, c in zip(fake.models, fake.calls) if c["kind"] == "interview") \
        == {"claude-haiku-5-5"}


def test_fast_model_missing_falls_back_to_main(env, bot, fake):
    _seed(env, autostart=True)
    _app(env)
    fake.missing = {"claude-haiku-5-5"}
    _invite(env, bot)
    assert fake.models[:2] == ["claude-haiku-5-5", "claude-opus-5-5"]
    assert _to(bot, CAND_TG)[-1]["text"].startswith("Savol 1")


def test_economy_off_uses_main_model(env, bot, fake):
    _seed(env, autostart=True)
    sql(env, "INSERT INTO settings (key,value) VALUES ('ai_economy','0')")
    _app(env)
    _invite(env, bot)
    assert fake.models == ["claude-opus-5-5"]


def test_monthly_token_budget_stops_ai(env, bot, fake):
    _seed(env, autostart=True)
    sql(env, "INSERT INTO settings (key,value) VALUES ('ai_monthly_tokens','1000')")
    sql(env, "INSERT INTO ai_usage (purpose,provider,model,input_tokens,output_tokens,ok,created_at) "
             "VALUES ('interview','claude','m',900,200,1,datetime('now','+5 hours'))")
    _app(env)
    iid = _invite(env, bot)
    assert fake.models == []                              # AI umuman chaqirilmadi
    assert "aiiv:start" in str(_to(bot, CAND_TG)[-1]["markup"])   # oddiy taklif qoldi
    row = sql(env, "SELECT error FROM ai_usage WHERE ok=0 ORDER BY id DESC LIMIT 1")[0]
    assert row["error"].startswith("budget")
    assert iid


def test_groq_request_shape(env, monkeypatch):
    from services import ai_client as ai
    seen = {}

    async def fake_request(method, url, *, headers, timeout, provider, json_body=None, **kw):
        seen.update(url=url, body=json_body, provider=provider, auth=headers["Authorization"])
        return {"model": "qwen/qwen3-32b",
                "choices": [{"finish_reason": "stop", "message": {
                    "content": "<think>{\"x\": 1} o'ylayapman</think>\n{\"reply\": \"Salom\", \"finished\": false}"}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 9}}
    monkeypatch.setattr(ai, "_request", fake_request)
    cfg = {"provider": "groq", "key": "gsk_test", "model": "qwen/qwen3-32b"}
    msgs = [{"role": "user", "content": [
        ai.part_text("Ariza"), ai.part_pdf(b"%PDF-1.4 test"), ai.part_image(b"img")]}]
    schema = {"type": "object", "properties": {"reply": {"type": "string"}}}
    res = run(env, lambda: ai.generate("sys", msgs, schema=schema, cfg=cfg))
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["provider"] == "groq" and seen["auth"] == "Bearer gsk_test"
    content = seen["body"]["messages"][1]["content"]
    assert isinstance(content, str) and "omitted" in content and "%PDF" not in content
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert res.data == {"reply": "Salom", "finished": False} and res.provider == "groq"
    row = sql(env, "SELECT provider, input_tokens, output_tokens FROM ai_usage")[-1]
    assert (row["provider"], row["input_tokens"], row["output_tokens"]) == ("groq", 50, 9)


def test_groq_models_and_voice(env, monkeypatch):
    from services import ai_client as ai
    calls = []

    async def fake_request(method, url, *, headers, timeout, provider, **kw):
        calls.append((method, url, kw.get("data")))
        if url.endswith("/models"):
            return {"data": [{"id": "llama-3.3-70b-versatile"}, {"id": "whisper-large-v3-turbo"},
                             {"id": "meta-llama/llama-guard-4-12b"}, {"id": "openai/gpt-oss-120b"},
                             {"id": "old-model", "active": False}]}
        return {"text": " Salom, men tayyorman "}
    monkeypatch.setattr(ai, "_request", fake_request)
    models = run(env, ai.list_models, "groq", "gsk_test")
    assert models == ["llama-3.3-70b-versatile", "openai/gpt-oss-120b"]
    for k, v in (("ai_enabled", "1"), ("ai_provider", "groq"), ("ai_key_groq", "gsk_test")):
        sql(env, "INSERT INTO settings (key,value) VALUES (?,?)", (k, v))
    assert run(env, ai.transcribe, b"OggS", "audio/ogg") == "Salom, men tayyorman"
    method, url, data = calls[-1]
    assert url == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert data == {"model": "whisper-large-v3-turbo"}


def test_admin_sees_groq_purposes_and_sets_economy(env, bot, fake):
    _seed(env)
    sql(env, "INSERT INTO ai_usage (purpose,provider,model,input_tokens,output_tokens,ok,created_at) "
             "VALUES ('interview','claude','claude-haiku-5-5',300,100,1,datetime('now','+5 hours')),"
             "('evaluate','claude','claude-opus-5-5',1000,500,1,datetime('now','+5 hours'))")
    d = env.get(f"{APP}/admin/ai", headers=H(ADMIN_TG)).json()["data"]
    prov = {p["id"]: p for p in d["providers"]}
    assert prov["groq"]["label"] == "Groq" and prov["groq"]["voice"] is True
    assert prov["claude"]["fast_model"] == "claude-haiku-5-5"
    assert prov["groq"]["key_masked"] is None
    assert d["usage"]["tokens"] == 1900
    assert [p["purpose"] for p in d["usage"]["purposes"]] == ["evaluate", "interview"]
    assert d["settings"]["ai_economy"] is True

    r = env.put(f"{APP}/admin/ai/fast-model", headers=H(ADMIN_TG),
                json={"provider": "claude", "model": ""})
    assert r.status_code == 200
    assert {p["id"]: p for p in r.json()["data"]["providers"]}["claude"]["fast_model"] == ""
    r = env.put(f"{APP}/admin/ai/settings", headers=H(ADMIN_TG),
                json={"ai_economy": False, "ai_monthly_tokens": 500000})
    s = r.json()["data"]["settings"]
    assert s["ai_economy"] is False and s["ai_monthly_tokens"] == 500000
    assert r.json()["data"]["usage"]["token_limit"] == 500000
    # Kalit hech qachon to'liq qaytmaydi
    assert "SUPERSECRET" not in json.dumps(r.json())
