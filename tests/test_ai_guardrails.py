"""🛡 AI suhbat cheklovlari va qisqa HR xulosasi:
- nomzod mavzudan tashqari narsa so'rasa (aholi soni, dori maslahati…) AI javob bermaydi,
  bunday xabar savollar hisobiga kirmaydi, HR yozishmada belgisini ko'radi;
- mavzudan tashqari xabarlar ko'payib ketsa suhbat muloyim yakunlanadi;
- baholash hisoboti qisqa: tavsiya + bir gaplik xulosa + 3 tadan kuchli/xavfli tomon."""
import json

import pytest

from conftest import sql
from test_ai_features import APP, CAND_TG, HR_TG, FakeAI, _app, _invite, _seed, bot  # noqa: F401
from test_miniapp_api import H

OFF_WORDS = ("aholi", "paracetamol", "hazil")


class TopicAI(FakeAI):
    """Nomzodning oxirgi xabariga qarab `kind` qaytaradi (haqiqiy model o'rnida)."""

    async def __call__(self, cfg, system, messages, *, schema, **kw):
        res = await super().__call__(cfg, system, messages, schema=schema, **kw)
        if "kind" in (schema or {}).get("properties", {}):
            text = json.dumps(messages[-1]["content"], ensure_ascii=False).lower()
            data = json.loads(res.text)
            if any(w in text for w in OFF_WORDS):
                data["kind"] = "off_topic"
                data["reply"] = "Bu suhbat faqat arizangiz bo'yicha. Tajribangiz haqida aytib bering?"
            elif "maosh" in text:
                data["kind"] = "job_question"
            else:
                data["kind"] = "answer"
            res.text = json.dumps(data, ensure_ascii=False)
        return res


@pytest.fixture
def fake(env, monkeypatch):
    from services import ai_client
    f = TopicAI()
    monkeypatch.setattr(ai_client, "_dispatch", f)
    return f


def _say(env, text):
    r = env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": text})
    assert r.status_code == 200, r.json()
    return r.json()["data"]


def _turns(env):
    return sql(env, "SELECT turns FROM ai_interviews")[0]["turns"]


def test_system_prompt_has_strict_topic_rules(env, bot, fake):
    from services import ai_interview as svc
    _seed(env)
    _app(env)
    _invite(env, bot)
    env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    _say(env, "2 yil dorixonada ishladim")
    call = fake.of("interview")[-1]
    system = call["system"]
    assert "Stay on topic" in system and "how many people live in Uzbekistan" in system
    assert "do NOT answer it" in system and "medical advice" in system
    assert "Never claim to be a human" in system            # persona qarori o'zgarmagan
    # Lavozimga mos savol yo'nalishlari (admin mezon kiritmagan bo'lsa ham)
    ctx = json.dumps(call["messages"], ensure_ascii=False)
    assert "Typical focus for this position" in ctx and "prescription" in ctx
    assert svc.INTERVIEW_SCHEMA["properties"]["kind"]["enum"] == list(svc.ANSWER_KINDS)


def test_off_topic_does_not_count_and_hr_sees_it(env, bot, fake):
    _seed(env, max_q=3)
    _app(env)
    _invite(env, bot)
    env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    _say(env, "3 yil dorixonada ishladim")
    assert _turns(env) == 1
    d = _say(env, "O'zbekistonda qancha aholi bor?")
    assert d["finished"] is False and _turns(env) == 1          # savol hisobiga kirmadi
    assert "faqat arizangiz" in d["interview"]["messages"][-1]["text"]
    d = _say(env, "Maosh qancha bo'ladi?")                       # ish haqida savol — ham kirmaydi
    assert _turns(env) == 1 and d["finished"] is False
    _say(env, "Retseptsiz antibiotik bermayman")
    d = _say(env, "Kunduzgi smenaga tayyorman")
    assert d["finished"] is True and _turns(env) == 3            # 3 ta haqiqiy javobdan keyin

    msgs = json.loads(sql(env, "SELECT messages FROM ai_interviews")[0]["messages"])
    kinds = [m.get("kind") for m in msgs if m["role"] == "candidate"]
    assert kinds == [None, "off_topic", "job_question", None, None]

    # HR: yozishmada belgisi va soni; baholash matnida (off-topic) belgisi
    r = env.get(f"{APP}/hr/applications/601/ai", headers=H(HR_TG))
    assert r.status_code == 200, r.json()
    view = r.json()["data"]
    assert view["offtopic"] == 1
    assert [m["kind"] for m in view["messages"] if m["role"] == "candidate"][1] == "off_topic"
    rep = view["report"]
    assert rep["recommendation"] in ("trial", "invite", "clarify", "reject")
    assert rep["headline"] and len(rep["strengths"]) <= 3
    ev = fake.of("evaluate")[-1]
    assert "Candidate (off-topic): O'zbekistonda qancha aholi bor?" in json.dumps(
        ev["messages"], ensure_ascii=False)


def test_firm_note_and_polite_end_after_many_off_topic(env, bot, fake):
    from services import ai_interview as svc
    _seed(env, max_q=5)
    _app(env)
    _invite(env, bot)
    env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    texts = ["Aholi soni qancha?", "Paracetamol nechta ichsam bo'ladi?", "Hazil aytib bering",
             "Yana aholi haqida", "Paracetamol narxi?"]
    for i, t in enumerate(texts):
        d = _say(env, t)
        if i == 2:
            note = json.dumps(fake.of("interview")[-1]["messages"][-1], ensure_ascii=False)
            assert "previous 2 messages were off topic" in note
        if i < svc.OFFTOPIC_LIMIT - 1:
            assert d["finished"] is False
    assert d["finished"] is True
    assert d["interview"]["messages"][-1]["text"] == svc.tx("uz", "offtopic_end")
    assert _turns(env) == 0


def test_short_report_normalization():
    from services import ai_interview as svc
    long = "So'z " * 80
    rep = svc.normalize_report({
        "score": 74, "recommendation": "invite", "confidence": "medium",
        "headline": "Tajribali farmatsevt, retsept qoidalarini biladi.",
        "summary": long,
        "strengths": ["a", "b", "c", "d", "e"], "risks": ["x", "y", "z", "w"],
        "contradictions": ["1", "2", "3"], "hr_questions": ["q1", "q2", "q3", "q4"],
        "criteria": [{"key": "knowledge", "score": 8, "evidence": long, "comment": "ok"}],
    })
    assert rep["recommendation"] == "invite" and rep["recommendation_label"].startswith("📞")
    assert rep["confidence"] == "medium" and rep["confidence_label"] == "O'rtacha"
    assert len(rep["summary"]) <= 280 and rep["summary"].endswith("…")
    assert len(rep["strengths"]) == 3 and len(rep["risks"]) == 3
    assert len(rep["contradictions"]) == 2 and len(rep["hr_questions"]) == 3
    knowledge = next(c for c in rep["criteria"] if c["key"] == "knowledge")
    assert len(knowledge["evidence"]) <= 120

    # Eski / sodda javob: headline yo'q → xulosaning birinchi gapi; tavsiya balldan
    old = svc.normalize_report({"score": 40, "summary": "Tajriba yo'q. Javoblari juda qisqa."},
                               answers=1)
    assert old["headline"] == "Tajriba yo'q."
    assert old["recommendation"] == "reject" and old["confidence"] == "low"
    assert svc.normalize_report({"score": 90})["recommendation"] == "invite"
    assert "MUST be short" in svc.EVAL_SYSTEM and "recommendation" in svc.EVAL_SCHEMA["required"]
