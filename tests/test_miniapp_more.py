"""Mini App — 4-bosqich: rahbarning 🔧 texnik nosozligi, 📋 so'rovlari, 📢 vakansiyalari,
📥 filial arizalari, 💬 HR ga xabar; HR ning 📨 rahbar so'rovlari va 📢 xabarnomasi;
bosh sahifa hisoblagichlari (/badges).

Har oqim bot bilan bir xil servisdan o'tadi: Mini App'da hal qilingan so'rovning
botdagi tugmasi qayta ishlamaydi (atomik claim)."""
import base64

import pytest

from conftest import sql
from test_hr_flows import FakeCall, buttons
from test_miniapp_api import H, UploadBot

APP = "/api/v1/app"
HR_TG, MGR_TG, MGR2_TG, TECH_TG, EMP_TG, ACC_TG = 780001, 780002, 780003, 780004, 780005, 780006
PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()


class CopyBot(UploadBot):
    """copy_message ham yoziladi (asl xabar HR/texnikka ko'chiriladi)."""

    def __init__(self):
        super().__init__()
        self.copies = []

    async def copy_message(self, chat_id, from_chat_id, message_id, **kw):
        self.copies.append({"chat_id": chat_id, "from": from_chat_id, "mid": message_id})
        return self._next()


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = CopyBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    return b


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (931,'Markaz'), (932,'Yunusobod')")
    for uid, tg, name, role, bid in (
            (7801, HR_TG, "HR Xodim", "hr", None), (7802, MGR_TG, "Rahbar <i>Aziz</i>", "manager", 931),
            (7803, MGR2_TG, "Rahbar Ikki", "manager", 932), (7804, TECH_TG, "Texnik Olim", "tech", None),
            (7805, EMP_TG, "Xodim Ali", "pharmacist", 931), (7806, ACC_TG, "Moliya", "accountant", None)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
            (uid, tg, name, role, bid))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id) VALUES "
             "(7805,'pharmacist','Farmatsevt',931)")


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


def _tech_issue(env, **over):
    body = {"details": "Konditsioner <ishlamayapti> & oqyapti", "category": "❄️ Konditsioner",
            "priority": "urgent", "deadline": "⏱ Bugun"}
    body.update(over)
    return env.post(f"{APP}/manager/tech-issue", headers=H(MGR_TG), json=body)


# ======================= 🔧 TEXNIK NOSOZLIK =======================
def test_tech_issue_flow_manager_to_hr_to_tech(env, bot):
    from handlers import hr
    _seed(env)
    opts = env.get(f"{APP}/manager/tech-options", headers=H(MGR_TG)).json()["data"]
    assert "❄️ Konditsioner" in opts["categories"] and "⏱ Bugun" in opts["deadlines"]
    r = _tech_issue(env)
    assert r.status_code == 200, r.json()
    rid = r.json()["data"]["id"]
    # Asl xabar rahbar chatida (tozalangan) — u HR ga ko'chiriladi
    src = _to(bot, MGR_TG)[-1]["text"]
    assert "&lt;ishlamayapti&gt; &amp; oqyapti" in src
    task = sql(env, "SELECT status, priority, category, src_chat_id, deadline_at "
                    "FROM tech_tasks WHERE manager_request_id=?", (rid,))[0]
    assert task["status"] == "pending_hr" and task["priority"] == "urgent"
    assert task["src_chat_id"] == MGR_TG and task["deadline_at"]
    card = _to(bot, HR_TG)[-1]
    assert f"mracc:{rid}" in buttons(card["markup"]) and "SHOSHILINCH" in card["text"]
    assert "Rahbar &lt;i&gt;Aziz" in card["text"]                      # ism tozalangan
    assert any(c["chat_id"] == HR_TG and c["from"] == MGR_TG for c in bot.copies)
    # HR ro'yxatida — kategoriya va shoshilinchlik bilan
    lst = env.get(f"{APP}/hr/manager-requests", headers=H(HR_TG)).json()["data"]
    assert lst[0]["id"] == rid and lst[0]["urgent"] and lst[0]["category"] == "❄️ Konditsioner"
    # HR Mini App'da tasdiqlaydi -> texnikka (sarlavha + asl xabar)
    r = env.post(f"{APP}/hr/manager-requests/{rid}", headers=H(HR_TG), json={"approve": True})
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["delivered"] == 1
    assert sql(env, "SELECT status FROM tech_tasks WHERE manager_request_id=?", (rid,))[0][
        "status"] == "assigned"
    assert _to(bot, TECH_TG), "texnikka xabar bormadi"
    assert any(c["chat_id"] == TECH_TG for c in bot.copies)
    assert any("tasdiqlandi" in (m["text"] or "") for m in _to(bot, MGR_TG))
    # Botdagi eski «✅ Tasdiqlash» tugmasi endi ishlamaydi
    call = FakeCall(HR_TG, f"mracc:{rid}")
    env.portal.call(lambda: hr.manager_request_accept(call, bot))
    assert call.alerts and "allaqachon" in call.alerts[-1].lower()
    assert len(_to(bot, TECH_TG)) == 1
    # Rahbar «so'rovlarim» da bosqichni ko'radi
    mine = env.get(f"{APP}/manager/my-requests", headers=H(MGR_TG)).json()["data"]
    assert mine[0]["id"] == rid and mine[0]["task_status"] == "assigned"
    assert mine[0]["can_rate"] is False


def test_tech_issue_photo_and_validation(env, bot):
    _seed(env)
    sent_before = len(bot.sent)
    # Noto'g'ri ma'lumot — Telegram'ga hech narsa yuborilmaydi
    assert _tech_issue(env, category="Nimadir").status_code == 422
    assert _tech_issue(env, details="").status_code == 422
    assert _tech_issue(env, photo=base64.b64encode(b"not an image").decode()).status_code == 422
    assert len(bot.sent) == sent_before
    # Rasm bilan — izohsiz ham bo'ladi
    r = _tech_issue(env, details="", photo=PNG, priority="normal")
    assert r.status_code == 200, r.json()
    task = sql(env, "SELECT kind FROM tech_tasks ORDER BY id DESC LIMIT 1")[0]
    assert task["kind"] == "🖼 Rasm"
    # Rahbar bo'lmagan — 403
    assert env.post(f"{APP}/manager/tech-issue", headers=H(EMP_TG),
                    json={"details": "xxx", "category": "📦 Boshqa", "priority": "normal",
                          "deadline": "Ertaga"}).status_code == 403


def test_hr_closes_tech_request_and_task(env, bot):
    _seed(env)
    rid = _tech_issue(env).json()["data"]["id"]
    r = env.post(f"{APP}/hr/manager-requests/{rid}", headers=H(HR_TG), json={"approve": False})
    assert r.status_code == 200
    assert sql(env, "SELECT status FROM tech_tasks WHERE manager_request_id=?", (rid,))[0][
        "status"] == "closed"
    assert env.post(f"{APP}/hr/manager-requests/{rid}", headers=H(HR_TG),
                    json={"approve": True}).status_code == 409
    assert not _to(bot, TECH_TG)
    assert any("yopildi" in (m["text"] or "") for m in _to(bot, MGR_TG))


# ======================= ➕ VAKANSIYA: HR ochadi, rahbar yakunlaydi =======================
def test_vacancy_request_accept_then_manager_finishes(env, bot):
    _seed(env)
    r = env.post(f"{APP}/manager/vacancy-request", headers=H(MGR_TG),
                 json={"position": "Farmatsevt", "staff_count": "2", "gender": "any"})
    assert r.status_code == 200, r.json()
    rid = r.json()["data"]["id"]
    r = env.post(f"{APP}/hr/manager-requests/{rid}", headers=H(HR_TG), json={"approve": True})
    assert r.status_code == 200, r.json()
    vid = r.json()["data"]["vacancy_id"]
    assert r.json()["data"]["channel"] == "no_channel"
    vacs = env.get(f"{APP}/manager/vacancies", headers=H(MGR_TG)).json()["data"]
    assert [v["id"] for v in vacs] == [vid] and vacs[0]["state"] == "active"
    assert env.get(f"{APP}/manager/vacancies", headers=H(MGR2_TG)).json()["data"] == []
    # Boshqa rahbar birovning vakansiyasini yopa olmaydi
    assert env.post(f"{APP}/manager/vacancies/{vid}/finish", headers=H(MGR2_TG)).status_code == 403
    assert env.post(f"{APP}/manager/vacancies/{vid}/finish", headers=H(MGR_TG)).status_code == 200
    assert sql(env, "SELECT filled, is_active FROM vacancies WHERE id=?", (vid,))[0]["filled"] == 1
    assert env.post(f"{APP}/manager/vacancies/{vid}/finish", headers=H(MGR_TG)).status_code == 409
    mine = env.get(f"{APP}/manager/my-requests", headers=H(MGR_TG)).json()["data"]
    assert mine[0]["kind"] == "vacancy" and mine[0]["status"] == "accepted"


# ======================= 📥 ARIZALAR, 💬 HR GA XABAR =======================
def test_branch_applications_scoped_and_message_escaped(env, bot):
    _seed(env)
    sql(env, "INSERT INTO applications (user_id,full_name,status,branch_id) VALUES "
             "(7805,'Nomzod Bir','new',931), (7805,'Nomzod Ikki','interview',932)")
    data = env.get(f"{APP}/manager/applications", headers=H(MGR_TG)).json()["data"]
    assert [a["full_name"] for a in data["items"]] == ["Nomzod Bir"]
    assert data["counts"]["new"] == 1
    r = env.post(f"{APP}/manager/message", headers=H(MGR_TG),
                 json={"text": "Kassa <b>buzildi</b> & yordam kerak"})
    assert r.status_code == 200
    msg = _to(bot, HR_TG)[-1]["text"]
    assert "Kassa &lt;b&gt;buzildi&lt;/b&gt; &amp; yordam" in msg and "Markaz" in msg
    assert env.post(f"{APP}/manager/message", headers=H(MGR_TG),
                    json={"text": " "}).status_code == 422


# ======================= 📢 XABARNOMA =======================
def test_hr_broadcast_branch_trust(env, bot):
    _seed(env)
    r = env.post(f"{APP}/hr/broadcast", headers=H(HR_TG),
                 json={"target": "branch", "branch_id": 931, "text": "Ertaga <yig'ilish>",
                       "trust": True})
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["queued"] == 1 and r.json()["data"]["trust"] is True
    got = _to(bot, EMP_TG)[-1]
    assert got["text"] == "Ertaga &lt;yig'ilish&gt;"
    assert got["markup"] is not None
    notice = sql(env, "SELECT total FROM trust_notices ORDER BY id DESC LIMIT 1")[0]
    assert notice["total"] == 1
    assert "yuborildi" in _to(bot, HR_TG)[-1]["text"].lower()
    # Tekshiruvlar
    assert env.post(f"{APP}/hr/broadcast", headers=H(HR_TG),
                    json={"target": "branch", "text": "salom"}).status_code == 422
    assert env.post(f"{APP}/hr/broadcast", headers=H(HR_TG),
                    json={"target": "hammaga", "text": "salom"}).status_code == 422
    assert env.post(f"{APP}/hr/broadcast", headers=H(MGR_TG),
                    json={"target": "all", "text": "salom"}).status_code == 403


# ======================= BOSH SAHIFA HISOBLAGICHLARI =======================
def test_badges_per_role(env, bot):
    _seed(env)
    _tech_issue(env)
    sql(env, "INSERT INTO staff_regs (user_id,full_name,status) VALUES (7805,'X','new')")
    hr_b = env.get(f"{APP}/badges", headers=H(HR_TG)).json()["data"]
    keys = {i["key"]: i["count"] for i in hr_b["hr"]["items"]}
    assert keys["manager_requests"] == 1 and keys["staff_regs"] == 1
    assert hr_b["hr"]["total"] == sum(keys.values())
    assert "finance" not in hr_b
    assert set(env.get(f"{APP}/badges", headers=H(ACC_TG)).json()["data"]) <= {"finance"}
    assert env.get(f"{APP}/badges", headers=H(EMP_TG)).json()["data"] == {}
