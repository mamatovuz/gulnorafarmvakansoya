"""💬 AI nomzod chatlari (HR paneli) va «AI o'zi boshlaydi» oqimi:
ariza kelishi bilan AI arizani tahlil qiladi va birinchi savolni o'zi yuboradi, nomzodning
bot xabari to'g'ridan-to'g'ri suhbatga tushadi, HR Telegram uslubidagi ro'yxatda hammasini
ko'radi (o'qilmaganlar, filtr, qidiruv), AI tiqilib qolsa qayta turtadi yoki yakunlaydi.
Shuningdek: eski rad yozuvlari («sarlavha — — — matn») migratsiyada ajratiladi."""
import json

import pytest

from conftest import run, sql
from test_ai_features import (APP, CAND_TG, HR_TG, FakeAI, _app, _invite, _seed,
                              _to, bot)  # noqa: F401  (bot — fixture)
from test_miniapp_api import H

ANALYSIS = {"fit": 62, "summary": "Dorixona tajribasi bor, retsept bilimi noma'lum.",
            "gaps": ["Retseptli dorilar bo'yicha bilimi"], "plan": ["Tajriba", "Vaziyatli savol"]}


class PlanAI(FakeAI):
    """Birinchi savolda dastlabki tahlilni ham qaytaradi."""

    async def __call__(self, cfg, system, messages, *, schema, **kw):
        res = await super().__call__(cfg, system, messages, schema=schema, **kw)
        if "analysis" in (schema or {}).get("properties", {}):
            data = json.loads(res.text)
            data["analysis"] = ANALYSIS
            res.text = json.dumps(data, ensure_ascii=False)
        return res


@pytest.fixture
def fake(env, monkeypatch):
    from services import ai_client
    f = PlanAI()
    monkeypatch.setattr(ai_client, "_dispatch", f)
    return f


def _state(env, tg):
    from services import ai_interview as svc

    async def get():
        storage = svc._fsm_storage()
        try:
            key = svc._fsm_key(tg)
            return await storage.get_state(key), await storage.get_data(key)
        finally:
            await storage.close()
    return run(env, get)


def test_autostart_analyzes_and_asks_first_question(env, bot, fake):
    _seed(env, autostart=True)
    _app(env)
    iid = _invite(env, bot)
    msgs = _to(bot, CAND_TG)
    # «Arizangiz qabul qilindi» + AI ning birinchi savoli (⏹ Yakunlash tugmasi bilan)
    assert "Arizangiz qabul qilindi" in msgs[-2]["text"]
    assert msgs[-1]["text"].startswith("Savol 1") and "aiiv:end" in str(msgs[-1]["markup"])
    row = sql(env, "SELECT status, analysis, last_at FROM ai_interviews WHERE id=?", (iid,))[0]
    assert row["status"] == "active" and row["last_at"]
    assert json.loads(row["analysis"])["fit"] == 62
    # Nomzodning keyingi bot xabari suhbatga tushadi
    state, data = _state(env, CAND_TG)
    assert state == "AIInterview:chat" and data == {"ai_iid": iid}
    first = fake.of("interview")[0]
    assert "analyze the application" in json.dumps(first["messages"], ensure_ascii=False)

    # Keyingi savollar tahlildagi reja asosida (interview_plan)
    r = env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": "2 yil ishladim"})
    assert r.status_code == 200, r.json()
    second = json.dumps(fake.of("interview")[1]["messages"], ensure_ascii=False)
    assert "<interview_plan>" in second and "Retseptli dorilar" in second
    # 🔐 Himoyalangan ma'lumotlar baribir yuborilmaydi
    dump = fake.dump()
    for secret in ("+998901112233", "Qatortol", "01.02.1999", "Valiyev Vali"):
        assert secret not in dump


def test_autostart_falls_back_to_invite_when_ai_fails(env, bot, fake):
    _seed(env, autostart=True)
    _app(env)
    fake.fail = "rate_limit"
    iid = _invite(env, bot)
    last = _to(bot, CAND_TG)[-1]
    assert "aiiv:start" in str(last["markup"])            # «▶️ Boshlash» bilan oddiy taklif
    assert sql(env, "SELECT status FROM ai_interviews WHERE id=?", (iid,))[0]["status"] in (
        "invited", "active")


def test_hr_chat_list_detail_and_unread(env, bot, fake):
    _seed(env, autostart=True)
    _app(env, 601)
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,branch_id,status) "
             "VALUES (602,8303,'Karimova Laylo','Kassir',931,'new')")
    _invite(env, bot, 601)
    # Nomzod — ko'ra olmaydi
    assert env.get(f"{APP}/hr/ai-chats", headers=H(CAND_TG)).status_code == 403

    d = env.get(f"{APP}/hr/ai-chats", headers=H(HR_TG)).json()["data"]
    assert d["counts"]["all"] == 2 and d["counts"]["active"] == 1 and d["counts"]["none"] == 1
    assert d["counts"]["unread"] == 1
    it = {x["aid"]: x for x in d["items"]}
    assert it[601]["last"]["role"] == "ai" and it[601]["fit"] == 62 and it[601]["unread"] >= 1
    assert it[602]["iid"] is None and it[602]["app_status_label"]
    # Qidiruv (Unicode, kichik harf) va filtr
    found = env.get(f"{APP}/hr/ai-chats?q=laylo", headers=H(HR_TG)).json()["data"]["items"]
    assert [x["aid"] for x in found] == [602]
    active = env.get(f"{APP}/hr/ai-chats?filter=active", headers=H(HR_TG)).json()["data"]
    assert [x["aid"] for x in active["items"]] == [601]

    # Chat ochildi: ariza + AI yozishmasi + tahlil; endi o'qilgan
    c = env.get(f"{APP}/hr/ai-chats/601", headers=H(HR_TG)).json()["data"]
    assert c["app"]["full_name"] == "Valiyev Vali" and c["app"]["reject_templates"]
    assert c["ai"]["messages"][0]["role"] == "ai" and c["ai"]["analysis"]["fit"] == 62
    d = env.get(f"{APP}/hr/ai-chats", headers=H(HR_TG)).json()["data"]
    assert d["counts"]["unread"] == 0
    assert env.get(f"{APP}/hr", headers=H(HR_TG)).json()["data"]["counts"]["ai_unread"] == 0
    # Nomzod javob berdi → yana o'qilmagan
    env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": "Javobim"})
    d = env.get(f"{APP}/hr/ai-chats?filter=unread", headers=H(HR_TG)).json()["data"]
    assert [x["aid"] for x in d["items"]] == [601] and d["items"][0]["unread"] == 2
    assert env.get(f"{APP}/hr", headers=H(HR_TG)).json()["data"]["counts"]["ai_unread"] == 1
    assert env.get(f"{APP}/hr/ai-chats/999", headers=H(HR_TG)).status_code == 404


def test_hr_resume_stuck_ai_then_close_and_evaluate(env, bot, fake):
    _seed(env, autostart=True, max_q=5)
    _app(env)
    iid = _invite(env, bot)
    fake.fail = "rate_limit"
    r = env.post(f"{APP}/interview/answer", headers=H(CAND_TG), json={"text": "Javob 1"})
    assert r.json()["data"]["delayed"] is True
    v = env.get(f"{APP}/hr/applications/601/ai", headers=H(HR_TG)).json()["data"]
    assert v["awaiting_ai"] and v["can_resume"] and v["error"]
    fake.fail = None
    before = len(_to(bot, CAND_TG))
    r = env.post(f"{APP}/hr/applications/601/ai/resume", headers=H(HR_TG))
    assert r.status_code == 200, r.json()
    v = r.json()["data"]
    assert v["messages"][-1]["role"] == "ai" and not v["awaiting_ai"]
    assert len(_to(bot, CAND_TG)) == before + 1            # yangi savol nomzodga bordi
    # Savol allaqachon yuborilgan — qayta turtish 409
    assert env.post(f"{APP}/hr/applications/601/ai/resume", headers=H(HR_TG)).status_code == 409

    r = env.post(f"{APP}/hr/applications/601/ai/close", headers=H(HR_TG))
    assert r.status_code == 200, r.json()
    v = r.json()["data"]
    assert v["status"] == "evaluated" and v["score"] == 86
    assert "Rahmat" in _to(bot, CAND_TG)[-1]["text"]          # nomzodga yakuniy xabar
    assert _state(env, CAND_TG)[0] is None                     # bot «javob kutish» holati yopildi
    assert sql(env, "SELECT status FROM ai_interviews WHERE id=?", (iid,))[0]["status"] == "evaluated"
    assert env.post(f"{APP}/hr/applications/601/ai/close", headers=H(HR_TG)).status_code == 409


def test_admin_can_toggle_autostart(env, bot, fake):
    from test_ai_features import ADMIN_TG
    _seed(env)
    r = env.put(f"{APP}/admin/ai/settings", headers=H(ADMIN_TG),
                json={"ai_interview_autostart": True})
    assert r.status_code == 200 and r.json()["data"]["settings"]["ai_interview_autostart"] is True


def test_old_reject_comments_are_split_by_migration(env):
    import aiosqlite
    from database import db as botdb
    old = ("Tayyor rad javobi: 🚫 Bo'sh o'rin yo'q" + botdb.REJECT_SEPARATOR
           + "Assalomu alaykum!\n\nRahmat.")
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8801,880001,'N','candidate')")
    sql(env, "INSERT INTO applications (id,user_id,full_name,status,hr_comment) "
             "VALUES (701,8801,'N','rejected',?)", (old,))

    async def migrate():
        async with aiosqlite.connect(env.dbfile) as db:
            await botdb._split_old_reject_comments(db)
            await db.commit()
    run(env, migrate)
    row = sql(env, "SELECT hr_comment, reject_reason FROM applications WHERE id=701")[0]
    assert row["hr_comment"] == "Assalomu alaykum!\n\nRahmat."
    assert row["reject_reason"] == "🚫 Bo'sh o'rin yo'q"
