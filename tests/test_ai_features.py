"""🤖 AI funksiyalari (soxta provayder bilan — haqiqiy kalit va tarmoq kerak emas):
nomzod bilan HR savollari → baholash → kuchli nomzod xabari, himoyalangan ma'lumotlar
AI ga ketmasligi, AI xatosida javob yo'qolmasligi, HR kartasi / saralash / fikr,
🧲 zaxira va taklif, admin kalitini tekshirib saqlash (yashirin), direktor tahlili."""
import json

import pytest

from conftest import run, sql
from test_miniapp_api import H
from test_miniapp_more import CopyBot

APP = "/api/v1/app"
HR_TG, CAND_TG, CAND2_TG, ADMIN_TG, DIR_TG = 830001, 830002, 830003, 999000111, 830005
SECRET_KEY = "sk-ant-api03-SUPERSECRET-1234567890-abcd"


class FakeAI:
    """services.ai_client._dispatch o'rnida: so'rovlarni yozib oladi, sxemaga mos javob beradi."""

    def __init__(self):
        self.calls = []
        self.fail = None
        self.score = 86

    async def __call__(self, cfg, system, messages, *, schema, max_tokens, effort, timeout, cache):
        from services.ai_client import AIError, AIResult
        props = (schema or {}).get("properties", {})
        kind = ("interview" if "reply" in props else "evaluate" if "criteria" in props
                else "report" if "headline" in props else "text")
        self.calls.append({"kind": kind, "system": system, "messages": messages})
        if self.fail:
            raise AIError(self.fail, "soxta xato")
        if kind == "interview":
            n = sum(1 for c in self.calls if c["kind"] == "interview")
            data = {"reply": f"Savol {n}: tajribangiz haqida aytib bering?", "finished": False}
        elif kind == "evaluate":
            data = {"score": self.score, "summary": "Tajribali, muloqoti yaxshi.",
                    "criteria": [{"key": k, "score": 8, "evidence": "2 yil dorixonada ishladim",
                                  "comment": "Yaxshi"} for k in
                                 ("communication", "experience", "motivation", "knowledge",
                                  "reliability")],
                    "strengths": ["Retsept qoidalarini biladi"], "risks": ["Qisqa tajriba"],
                    "contradictions": [], "hr_questions": ["Nega oldingi ishdan ketdingiz?"],
                    "manipulation_attempt": False, "resume_notes": ""}
        elif kind == "report":
            data = {"headline": "Chilonzorda kadrlar oqimi yuqori.",
                    "sections": [{"title": "Oqim", "points": ["1 xodim ketdi."]}],
                    "risk_branches": [{"branch": "Chilonzor", "why": "1 xodim ketdi"}],
                    "recommendations": ["Smenalarni ko'rib chiqing."]}
        else:
            data = None
        text = json.dumps(data, ensure_ascii=False) if data is not None else "OK"
        return AIResult(text=text, input_tokens=120, output_tokens=40,
                        provider=cfg["provider"], model=cfg["model"])

    def of(self, kind):
        return [c for c in self.calls if c["kind"] == kind]

    def dump(self):
        return json.dumps(self.calls, ensure_ascii=False, default=str)


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = CopyBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    return b


@pytest.fixture
def fake(env, monkeypatch):
    from services import ai_client
    f = FakeAI()
    monkeypatch.setattr(ai_client, "_dispatch", f)
    return f


def _seed(env, enabled=True, max_q=3, autostart=False):
    sql(env, "INSERT INTO branches (id,name) VALUES (931,'Chilonzor')")
    for uid, tg, name, role in ((8301, HR_TG, "HR Xodim", "hr"),
                                (8302, CAND_TG, "Nomzod Vali", "candidate"),
                                (8303, CAND2_TG, "Nomzod Laylo", "candidate"),
                                (8305, DIR_TG, "Direktor", "director")):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
            (uid, tg, name, role))
    for k, v in (("ai_enabled", "1" if enabled else "0"), ("ai_provider", "claude"),
                 ("ai_key_claude", SECRET_KEY), ("ai_model_claude", "claude-opus-5-5"),
                 ("ai_max_questions", str(max_q)),
                 ("ai_interview_autostart", "1" if autostart else "0")):
        sql(env, "INSERT INTO settings (key,value) VALUES (?,?)", (k, v))


def _app(env, aid=601, user_id=8302, status="new"):
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,branch_id,status,phone,"
             "address,birth_date,gender,marital,children,criminal,exp_years,reason) "
             "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (aid, user_id, "Valiyev Vali", "Farmatsevt", 931, status, "+998901112233",
         "Qatortol ko'chasi 77-uy", "01.02.1999", "Erkak", "Uylangan", "2 nafar", "Yo'q",
         "3 yil", "Katta tarmoqda o'sish"))


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


def _invite(env, bot, aid=601):
    from services import ai_interview
    return run(env, ai_interview.maybe_invite, bot, aid)


# ======================= SUHBAT → BAHOLASH =======================
def test_interview_flow_scores_and_alerts_hr(env, bot, fake):
    _seed(env)
    _app(env)
    iid = _invite(env, bot)
    assert iid
    invite = _to(bot, CAND_TG)[-1]
    assert "HR bo'limi" in invite["text"] and "aiiv:start" in str(invite["markup"])

    v = env.get(f"{APP}/interview", headers=H(CAND_TG)).json()["data"]["interview"]
    assert v["status"] == "invited" and v["can_answer"] and v["max"] == 3
    r = env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["interview"]["messages"][-1]["role"] == "ai"
    # HR bo'limi nomidan gapiradi, lekin so'ralsa — avtomatik yordamchi ekanini aytadi
    system = fake.of("interview")[0]["system"]
    assert "Never claim to be a human" in system and "answer honestly" in system

    for i in range(3):
        r = env.post(f"{APP}/interview/answer", headers=H(CAND_TG),
                     json={"text": f"Javob {i}: 2 yil dorixonada ishladim"})
        assert r.status_code == 200, r.json()
    d = r.json()["data"]
    assert d["finished"] is True and d["interview"]["can_answer"] is False
    # Fon baholash bajarildi → ball saqlandi, HR ga «kuchli nomzod» xabari
    row = sql(env, "SELECT status, score, verdict FROM ai_interviews WHERE id=?", (iid,))[0]
    assert (row["status"], row["score"], row["verdict"]) == ("evaluated", 86, "strong")
    alert = [m for m in _to(bot, HR_TG) if "Kuchli nomzod" in (m["text"] or "")]
    assert alert and "86/100" in alert[0]["text"]
    # Yakunlangan suhbatga yangi javob qabul qilinmaydi
    assert env.post(f"{APP}/interview/answer", headers=H(CAND_TG),
                    json={"text": "yana"}).status_code == 409

    # 🔐 Himoyalangan ma'lumotlar AI ga yuborilmagan
    dump = fake.dump()
    for secret in ("+998901112233", "Qatortol", "01.02.1999", "Uylangan", "2 nafar",
                   "Valiyev Vali", "Nomzod Vali"):
        assert secret not in dump, secret
    assert "3 yil" in dump                       # kasbiy ma'lumot esa bor
    assert sql(env, "SELECT COUNT(*) n FROM ai_usage WHERE ok=1")[0]["n"] >= 4


def test_ai_failure_keeps_answer_and_recovers(env, bot, fake):
    _seed(env)
    _app(env)
    _invite(env, bot)
    env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    fake.fail = "rate_limit"
    r = env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": "Mening javobim"})
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["delayed"] is True and d["interview"]["waiting"] is True
    assert d["interview"]["messages"][-1]["text"] == "Mening javobim"     # javob yo'qolmadi
    fake.fail = None
    r = env.post(f"{APP}/interview/start", headers=H(CAND_TG))
    assert r.status_code == 200
    iv = r.json()["data"]["interview"]
    assert iv["messages"][-1]["role"] == "ai" and not iv["waiting"]
    assert sql(env, "SELECT busy_at FROM ai_interviews")[0]["busy_at"] is None
    assert sql(env, "SELECT COUNT(*) n FROM ai_usage WHERE ok=0")[0]["n"] == 1


def test_ai_disabled_no_invite(env, bot, fake):
    _seed(env, enabled=False)
    _app(env)
    assert _invite(env, bot) is None
    assert not _to(bot, CAND_TG)
    assert env.get(f"{APP}/interview", headers=H(CAND_TG)).json()["data"]["interview"] is None


def test_finish_early_without_answers_expires(env, bot, fake):
    _seed(env)
    _app(env)
    _invite(env, bot)
    r = env.post(f"{APP}/interview/finish", headers=H(CAND_TG))
    assert r.status_code == 200
    assert r.json()["data"]["interview"]["status"] == "expired"
    assert not fake.of("evaluate")               # javobsiz — baholanmaydi


# ======================= HR: KARTA, SARALASH, FIKR =======================
def test_hr_card_sort_and_feedback(env, bot, fake):
    _seed(env)
    _app(env, 601)
    _app(env, 602, user_id=8303)
    fake.score = 91
    r = env.post(f"{APP}/hr/applications/601/ai/evaluate", headers=H(HR_TG))
    assert r.status_code == 200, r.json()
    card = r.json()["data"]
    assert card["status"] == "evaluated" and card["score"] == 91 and card["verdict"] == "strong"
    assert len(card["report"]["criteria"]) == 5 and card["report"]["hr_questions"]
    fake.score = 40
    assert env.post(f"{APP}/hr/applications/602/ai/evaluate", headers=H(HR_TG)).status_code == 200

    lst = env.get(f"{APP}/hr/applications?status=new&sort=score", headers=H(HR_TG)).json()["data"]
    assert [a["id"] for a in lst] == [601, 602] and lst[0]["ai_score"] == 91
    strong = env.get(f"{APP}/hr/applications?status=new&ai=strong", headers=H(HR_TG)).json()["data"]
    assert [a["id"] for a in strong] == [601]

    assert env.post(f"{APP}/hr/applications/601/ai/feedback", headers=H(HR_TG),
                    json={"value": "maybe"}).status_code == 422
    r = env.post(f"{APP}/hr/applications/601/ai/feedback", headers=H(HR_TG),
                 json={"value": "correct"})
    assert r.status_code == 200 and r.json()["data"]["feedback"] == "correct"
    env.post(f"{APP}/hr/applications/602/ai/feedback", headers=H(HR_TG), json={"value": "wrong"})
    adm = env.get(f"{APP}/admin/ai", headers=H(ADMIN_TG)).json()["data"]
    assert adm["feedback"]["correct"] == 1 and adm["feedback"]["wrong"] == 1
    # Nomzod HR kartasini ko'ra olmaydi
    assert env.get(f"{APP}/hr/applications/601/ai", headers=H(CAND_TG)).status_code == 403


def test_hr_invite_only_once(env, bot, fake):
    _seed(env)
    _app(env)
    r = env.post(f"{APP}/hr/applications/601/ai/invite", headers=H(HR_TG))
    assert r.status_code == 200 and r.json()["data"]["status"] == "invited"
    assert env.post(f"{APP}/hr/applications/601/ai/invite", headers=H(HR_TG)).status_code == 409


def test_rubric_reaches_prompt(env, bot, fake):
    _seed(env)
    _app(env)
    sql(env, "INSERT INTO ai_rubrics (position,title,requirements) VALUES "
             "('farmatsevt','Farmatsevt','Kassa apparati bilan ishlash shart')")
    assert env.post(f"{APP}/hr/applications/601/ai/evaluate", headers=H(HR_TG)).status_code == 200
    assert "Kassa apparati bilan ishlash shart" in fake.dump()


# ======================= 🧲 ZAXIRA =======================
def test_pool_lists_good_rejected_and_invites_once(env, bot, fake):
    _seed(env)
    _app(env, 601, status="rejected")
    _app(env, 602, user_id=8303, status="rejected")
    fake.score = 80
    env.post(f"{APP}/hr/applications/601/ai/evaluate", headers=H(HR_TG))
    fake.score = 30
    env.post(f"{APP}/hr/applications/602/ai/evaluate", headers=H(HR_TG))
    sql(env, "INSERT INTO vacancies (id,title,branch_id,is_active) VALUES (71,'Farmatsevt',931,1)")
    d = env.get(f"{APP}/hr/pool?vacancy_id=71", headers=H(HR_TG)).json()["data"]
    assert [it["id"] for it in d["items"]] == [601]            # 30 ball — zaxiraga kirmaydi
    assert d["vacancies"][0]["id"] == 71
    r = env.post(f"{APP}/hr/pool/invite", headers=H(HR_TG),
                 json={"vacancy_id": 71, "application_ids": [601]})
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["sent"] == 1
    msg = _to(bot, CAND_TG)[-1]
    assert "Farmatsevt" in msg["text"] and "pool:yes" in str(msg["markup"])
    again = env.post(f"{APP}/hr/pool/invite", headers=H(HR_TG),
                     json={"vacancy_id": 71, "application_ids": [601]}).json()["data"]
    assert again["sent"] == 0 and again["skipped"] == 1


# ======================= ADMIN: KALIT, SOZLAMALAR =======================
def test_admin_key_validated_and_masked(env, bot, fake, monkeypatch):
    from services import ai_client
    _seed(env, enabled=False)
    sql(env, "DELETE FROM settings WHERE key='ai_key_claude'")

    async def list_models(provider, key):
        if "BAD" in key:
            raise ai_client.AIError("auth", "401")
        return ["gpt-5.5", "gpt-5.5-mini"] if provider == "openai" else ["claude-opus-5-5"]
    monkeypatch.setattr(ai_client, "list_models", list_models)

    # Kalitsiz yoqib bo'lmaydi
    assert env.put(f"{APP}/admin/ai/settings", headers=H(ADMIN_TG),
                   json={"ai_enabled": True}).status_code == 422
    # Noto'g'ri kalit saqlanmaydi
    r = env.post(f"{APP}/admin/ai/key", headers=H(ADMIN_TG),
                 json={"provider": "openai", "key": "sk-BAD-0000000000"})
    assert r.status_code >= 400
    assert not sql(env, "SELECT value FROM settings WHERE key='ai_key_openai' AND value<>''")
    # To'g'ri kalit — saqlanadi, model avtomatik tanlanadi, javobda kalit yashirin
    r = env.post(f"{APP}/admin/ai/key", headers=H(ADMIN_TG),
                 json={"provider": "openai", "key": "sk-proj-GOODKEY-1234567890-wxyz"})
    assert r.status_code == 200, r.json()
    assert "GOODKEY" not in r.text
    p = {x["id"]: x for x in r.json()["data"]["providers"]}["openai"]
    assert p["key_masked"].endswith("wxyz") and p["model"] == "gpt-5.5" and p["key_source"] == "db"
    r = env.put(f"{APP}/admin/ai/settings", headers=H(ADMIN_TG),
                json={"ai_provider": "openai", "ai_enabled": True, "ai_max_questions": 99})
    assert r.status_code == 200, r.json()
    s = r.json()["data"]["settings"]
    assert s["ai_enabled"] and s["ai_provider"] == "openai" and s["ai_max_questions"] == 12
    assert "GOODKEY" not in env.get(f"{APP}/admin/ai", headers=H(ADMIN_TG)).text
    # Mezonlar: qo'shish va o'chirish (bo'sh matn)
    assert env.put(f"{APP}/admin/ai/rubrics", headers=H(ADMIN_TG),
                   json={"position": "Farmatsevt",
                         "requirements": "Retsept qoidalari"}).status_code == 200
    assert sql(env, "SELECT COUNT(*) n FROM ai_rubrics")[0]["n"] == 1
    env.put(f"{APP}/admin/ai/rubrics", headers=H(ADMIN_TG),
            json={"position": "Farmatsevt", "requirements": ""})
    assert sql(env, "SELECT COUNT(*) n FROM ai_rubrics")[0]["n"] == 0
    # Faol provayder kaliti o'chirilsa — AI ham o'chadi
    env.post(f"{APP}/admin/ai/key", headers=H(ADMIN_TG), json={"provider": "openai", "key": ""})
    assert not env.get(f"{APP}/admin/ai", headers=H(ADMIN_TG)).json()["data"]["settings"]["ai_enabled"]
    # Admin bo'lmagan — ruxsat yo'q
    assert env.get(f"{APP}/admin/ai", headers=H(HR_TG)).status_code == 403


# ======================= DIREKTOR: OYLIK TAHLIL =======================
def _dismissed(env, period):
    sql(env, "INSERT INTO dismissed_employees (user_id,full_name,phone,branch_id,branch_name,"
             "position,reason,dismissed_at) VALUES (8399,'Ketgan Xodim','+998907776655',931,"
             "'Chilonzor','Farmatsevt','Maosh kam',?)", (f"{period}-15 10:00:00",))


def test_director_report_build_and_read(env, bot, fake):
    _seed(env)
    from services import ai_insights
    from utils import now_tk
    period = ai_insights.prev_period(now_tk().strftime("%Y-%m"))
    _dismissed(env, period)
    g = env.get(f"{APP}/director/ai-report", headers=H(DIR_TG)).json()["data"]
    assert g["period"] == period and g["report"] is None and g["ready"] is True
    assert env.post(f"{APP}/director/ai-report", headers=H(DIR_TG),
                    json={"period": "2999-01"}).status_code == 422
    r = env.post(f"{APP}/director/ai-report", headers=H(DIR_TG), json={"period": period})
    assert r.status_code == 200, r.json()
    g = env.get(f"{APP}/director/ai-report?period={period}", headers=H(DIR_TG)).json()["data"]
    assert g["report"]["report"]["headline"].startswith("Chilonzor")
    assert g["report"]["data"]["totals"]["left"] == 1
    dump = fake.dump()
    assert "Maosh kam" in dump                                   # sabab tahlilga kiradi
    assert "Ketgan Xodim" not in dump and "+998907776655" not in dump
    assert env.get(f"{APP}/director/ai-report", headers=H(HR_TG)).status_code == 403


def test_director_report_scheduler_runs_once(env, bot, fake, monkeypatch):
    _seed(env)
    from services import ai_insights, reminders
    from utils import now_tk
    first = now_tk().replace(day=1, hour=10, minute=0)
    monkeypatch.setattr(reminders, "now_tk", lambda: first)
    _dismissed(env, ai_insights.prev_period(first.strftime("%Y-%m")))
    assert run(env, reminders._run_ai_director_report, bot) is True
    assert run(env, reminders._run_ai_director_report, bot) is False      # qayta yuborilmaydi
    got = [m for m in bot.sent if "Oylik AI tahlil" in (m["text"] or "")]
    assert {m["chat_id"] for m in got} == {DIR_TG, ADMIN_TG} or {m["chat_id"] for m in got} == {DIR_TG}
    assert len(got) == len({m["chat_id"] for m in got})
    assert len(fake.of("report")) == 1
