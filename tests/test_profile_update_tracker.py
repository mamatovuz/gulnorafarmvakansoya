"""Mini App — «🔄 Ma'lumot yangilash» kampaniyasi kuzatuvi (admin va HR):
kim yangiladi / kim yangilamadi (ism-familiya + filial), filiallar kesimi,
⏰ eslatma (bitta / filial / hammasi, 30 daqiqalik himoya) va 🚫 so'rovni bekor qilish."""
import pytest

from conftest import run, sql
from test_hr_flows import buttons
from test_miniapp_api import H, UploadBot

APP = "/api/v1/app"
ADM_TG, HR_TG, EMP1_TG, EMP2_TG, EMP3_TG, MGR_TG, ACC_TG = (
    760001, 760002, 760003, 760004, 760005, 760006, 760007)


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = UploadBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    return b


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (961,'Markaz'), (962,'Sergeli')")
    for uid, tg, name, role, bid in (
            (7601, ADM_TG, "Admin", "admin", None), (7602, HR_TG, "HR Xodim", "hr", None),
            (7603, EMP1_TG, "Ali <b>Valiyev</b>", "pharmacist", 961),
            (7604, EMP2_TG, "Zarina Karimova", "pharmacist", 961),
            (7605, EMP3_TG, "Bobur Sobirov", "employee", 962),
            (7606, MGR_TG, "Rahbar Markaz", "manager", 961),
            (7607, ACC_TG, "Moliya", "accountant", None)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id,phone) VALUES (?,?,?,?,?,?)",
            (uid, tg, name, role, bid, f"+99890{uid}"))
    for uid, pos, bid in ((7603, "Farmatsevt", 961), (7604, "Farmatsevt", 961),
                          (7605, "Kassir", 962), (7606, "Filial rahbari", 961)):
        sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id) "
                 "VALUES (?,?,?,?)", (uid, "pharmacist", pos, bid))


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


def _start(env):
    """Admin hamma xodimdan ma'lumot yangilashni so'raydi (mavjud oqim)."""
    r = env.post(f"{APP}/admin/profile-update", headers=H(ADM_TG), json={"scope": "all"})
    assert r.status_code == 200, r.json()
    return r.json()["data"]["total"]


def _tracker(env, tg=ADM_TG, sec="admin", **params):
    r = env.get(f"{APP}/{sec}/profile-update/tracker", headers=H(tg), params=params)
    assert r.status_code == 200, r.json()
    return r.json()["data"]


def test_tracker_shows_who_updated_with_name_and_branch(env, bot):
    from database import queries as q
    _seed(env)
    assert _start(env) >= 4
    d = _tracker(env, state="all")
    names = {i["full_name"]: i for i in d["items"]}
    ali = names["Ali <b>Valiyev</b>"]
    assert ali["branch"] == "Markaz" and ali["position"] == "Farmatsevt"
    assert ali["state"] == "waiting" and ali["requested_at"] and ali["updated_at"] is None
    assert ali["phone"] == "+998907603"
    assert d["summary"]["done"] == 0 and d["summary"]["percent"] == 0

    # Ali o'zi yangiladi — «yangiladi» ro'yxatiga o'tadi
    run(env, q.clear_profile_update, 7603)
    d = _tracker(env, state="done")
    assert [i["full_name"] for i in d["items"]] == ["Ali <b>Valiyev</b>"]
    assert d["items"][0]["updated_at"]
    waiting = _tracker(env, state="waiting")
    assert "Ali <b>Valiyev</b>" not in {i["full_name"] for i in waiting["items"]}
    assert waiting["summary"]["done"] == 1
    assert waiting["summary"]["total"] == waiting["summary"]["done"] + waiting["summary"]["waiting"]

    # Filiallar kesimi va filtrlar
    br = {b["id"]: b for b in d["branches"]}
    assert br[961]["done"] == 1 and br[961]["waiting"] == 2 and br[962]["waiting"] == 1
    only = _tracker(env, state="waiting", branch_id=962)
    assert [i["full_name"] for i in only["items"]] == ["Bobur Sobirov"]
    # Qidiruv — katta-kichik harf, ism yoki telefon bo'yicha
    assert [i["full_name"] for i in _tracker(env, state="all", q="zarina")["items"]] == [
        "Zarina Karimova"]
    assert [i["full_name"] for i in _tracker(env, state="all", q="907605")["items"]] == [
        "Bobur Sobirov"]
    # Admin home'dagi umumiy raqamlar kuzatuv bilan mos
    home = env.get(f"{APP}/admin", headers=H(ADM_TG)).json()["data"]["profile_update"]
    assert home["done"] == 1 and home["waiting"] == waiting["summary"]["waiting"]


def test_tracker_permissions_and_validation(env, bot):
    _seed(env)
    _start(env)
    # HR ham ko'radi (o'z bo'limi orqali), boshqalar — yo'q
    assert _tracker(env, HR_TG, "hr", state="waiting")["summary"]["waiting"] >= 4
    for tg, sec in ((EMP1_TG, "admin"), (ACC_TG, "hr"), (HR_TG, "admin"), (MGR_TG, "hr")):
        r = env.get(f"{APP}/{sec}/profile-update/tracker", headers=H(tg))
        assert r.status_code == 403
        r = env.post(f"{APP}/{sec}/profile-update/remind", headers=H(tg), json={})
        assert r.status_code == 403
    r = env.get(f"{APP}/admin/profile-update/tracker", headers=H(ADM_TG), params={"state": "x"})
    assert r.status_code == 422


def test_remind_one_sends_named_message_and_respects_cooldown(env, bot):
    _seed(env)
    _start(env)
    before = len(_to(bot, EMP1_TG))
    r = env.post(f"{APP}/hr/profile-update/remind", headers=H(HR_TG), json={"user_id": 7603})
    assert r.status_code == 200, r.json()
    res = r.json()["data"]
    assert res["total"] == 1 and res["delivered"] is True and res["queued"] is False
    msgs = _to(bot, EMP1_TG)
    assert len(msgs) == before + 1
    assert "Eslatma" in msgs[-1]["text"] and "tasdiqlang" in msgs[-1]["text"]
    assert "Ali &lt;b&gt;Valiyev" in msgs[-1]["text"]                  # ism ekranlangan
    assert "profupd_start" in buttons(msgs[-1]["markup"])
    row = sql(env, "SELECT update_remind_count, update_reminded_at FROM employee_profiles "
                   "WHERE user_id=7603")[0]
    assert row["update_remind_count"] == 1 and row["update_reminded_at"]
    item = next(i for i in _tracker(env, state="waiting")["items"] if i["user_id"] == 7603)
    assert item["remind_count"] == 1 and item["reminded_at"]

    # 30 daqiqa ichida qayta — 423, xabar ketmaydi
    r = env.post(f"{APP}/hr/profile-update/remind", headers=H(HR_TG), json={"user_id": 7603})
    assert r.status_code == 423 and len(_to(bot, EMP1_TG)) == before + 1
    # Vaqt o'tgach — yana mumkin
    sql(env, "UPDATE employee_profiles SET update_reminded_at=datetime('now','+5 hours',"
             "'-31 minutes') WHERE user_id=7603")
    r = env.post(f"{APP}/hr/profile-update/remind", headers=H(HR_TG), json={"user_id": 7603})
    assert r.status_code == 200
    assert sql(env, "SELECT update_remind_count FROM employee_profiles WHERE user_id=7603")[0][
        "update_remind_count"] == 2


def test_remind_branch_and_all_skip_updated(env, bot):
    from database import queries as q
    _seed(env)
    _start(env)
    run(env, q.clear_profile_update, 7604)           # Zarina yangiladi — eslatma bormaydi
    before = {tg: len(_to(bot, tg)) for tg in (EMP1_TG, EMP2_TG, EMP3_TG, MGR_TG)}
    r = env.post(f"{APP}/admin/profile-update/remind", headers=H(ADM_TG), json={"branch_id": 961})
    assert r.status_code == 200, r.json()
    res = r.json()["data"]
    assert res["queued"] is True and res["total"] == 2 and "Markaz" in res["label"]
    assert len(_to(bot, EMP1_TG)) == before[EMP1_TG] + 1
    assert len(_to(bot, MGR_TG)) == before[MGR_TG] + 1
    assert len(_to(bot, EMP2_TG)) == before[EMP2_TG]           # yangilagan
    assert len(_to(bot, EMP3_TG)) == before[EMP3_TG]           # boshqa filial
    # Hammasiga — yaqinda eslatilganlar o'tkazib yuboriladi (faqat Bobur)
    r = env.post(f"{APP}/admin/profile-update/remind", headers=H(ADM_TG), json={})
    assert r.status_code == 200 and r.json()["data"]["total"] >= 1
    assert len(_to(bot, EMP3_TG)) == before[EMP3_TG] + 1
    assert len(_to(bot, EMP1_TG)) == before[EMP1_TG] + 1
    # Endi hech kim qolmadi — 409
    assert env.post(f"{APP}/admin/profile-update/remind", headers=H(ADM_TG),
                    json={"branch_id": 961}).status_code == 409
    # Yangilagan xodimga bittalik eslatma — 409
    assert env.post(f"{APP}/admin/profile-update/remind", headers=H(ADM_TG),
                    json={"user_id": 7604}).status_code == 409
    logs = sql(env, "SELECT action FROM audit_logs WHERE action='malumot_yangilash_eslatma'")
    assert len(logs) == 2


def test_cancel_request_unblocks_employee_once(env, bot):
    from database import queries as q
    _seed(env)
    _start(env)
    assert run(env, q.needs_profile_update, EMP3_TG) is True
    r = env.post(f"{APP}/hr/profile-update/7605/cancel", headers=H(HR_TG))
    assert r.status_code == 200 and r.json()["data"]["cancelled"] is True
    assert run(env, q.needs_profile_update, EMP3_TG) is False
    assert "bekor qilindi" in _to(bot, EMP3_TG)[-1]["text"]
    # Kuzatuvdan chiqib ketadi; ikkinchi marta — 409
    assert 7605 not in {i["user_id"] for i in _tracker(env, state="all")["items"]}
    assert env.post(f"{APP}/hr/profile-update/7605/cancel", headers=H(HR_TG)).status_code == 409
    # Eslatma ham bormaydi
    assert env.post(f"{APP}/hr/profile-update/remind", headers=H(HR_TG),
                    json={"user_id": 7605}).status_code == 409
    # Keyingi kampaniya hisoblagichni nolga qaytaradi
    sql(env, "UPDATE employee_profiles SET update_remind_count=3 WHERE user_id=7603")
    _start(env)
    assert sql(env, "SELECT update_remind_count, update_reminded_at FROM employee_profiles "
                    "WHERE user_id=7603")[0] == {"update_remind_count": 0,
                                                  "update_reminded_at": None}
