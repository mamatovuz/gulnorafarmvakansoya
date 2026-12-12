"""📄 Nomzod kabineti ilovada (botdagi «Mening arizalarim» bilan bir xil amallar):
suhbatni tasdiqlash / boshqa vaqt, HR oylik taklifiga rozilik / qarshi taklif,
🌐 tilni almashtirish. Har amal atomik — bot va ilova bir vaqtda bosilsa ham bir marta."""
from conftest import run, sql
from test_miniapp_api import H
from test_miniapp_more import CopyBot  # noqa: F401  (bot fixture CopyBot dan)
from test_miniapp_more import bot  # noqa: F401  pytest fixture

APP = "/api/v1/app"
HR_TG, CAND_TG, OTHER_TG = 840001, 840002, 840003


def _seed(env, salary=("pending", "hr", "4 500 000 so'm")):
    sql(env, "INSERT INTO branches (id,name) VALUES (941,'Sergeli')")
    for uid, tg, name, role in ((8401, HR_TG, "HR Xodim", "hr"),
                                (8402, CAND_TG, "Nomzod <b>Ali</b>", "candidate"),
                                (8403, OTHER_TG, "Boshqa Nomzod", "candidate")):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)", (uid, tg, name, role))
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,branch_id,status,"
             "salary_status,salary_offer_by,offered_salary) VALUES (701,8402,'Ali <b>Valiyev</b>',"
             "'Farmatsevt',941,'interview',?,?,?)", salary)
    sql(env, "INSERT INTO interviews (id,application_id,date,time,location,status,created_by) "
             "VALUES (51,701,'20.12.2026','10:00','Bosh ofis','pending',8401)")


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


def test_my_applications_and_badges(env, bot):
    _seed(env)
    d = env.get(f"{APP}/my/applications", headers=H(CAND_TG)).json()["data"]
    assert len(d) == 1
    a = d[0]
    assert a["title"] == "Farmatsevt" and a["branch"] == "Sergeli"
    assert a["interview"]["can_respond"] and a["interview"]["location"] == "Bosh ofis"
    assert a["salary"] == {"state": "hr_offered", "amount": "4 500 000 so'm", "can_answer": True}
    me = env.get(f"{APP}/badges", headers=H(CAND_TG)).json()["data"]["me"]
    assert {i["key"]: i["count"] for i in me["items"]} == {"my_interview": 1, "my_salary": 1}
    # Boshqa nomzod — bo'sh ro'yxat, begona arizaga amal yo'q
    assert env.get(f"{APP}/my/applications", headers=H(OTHER_TG)).json()["data"] == []
    assert env.post(f"{APP}/my/interviews/51/confirm", headers=H(OTHER_TG)).status_code == 404
    assert env.post(f"{APP}/my/applications/701/salary/agree", headers=H(OTHER_TG)).status_code == 404


def test_interview_confirm_once_and_hr_notified(env, bot):
    _seed(env)
    r = env.post(f"{APP}/my/interviews/51/confirm", headers=H(CAND_TG))
    assert r.status_code == 200, r.json()
    assert sql(env, "SELECT status FROM interviews WHERE id=51")[0]["status"] == "confirmed"
    msg = _to(bot, HR_TG)[-1]["text"]
    assert "suhbatni tasdiqladi" in msg and "&lt;b&gt;Valiyev" in msg      # ism ekranlangan
    # Ikkinchi marta (yoki botdagi tugma) — 409, xabar takrorlanmaydi
    assert env.post(f"{APP}/my/interviews/51/confirm", headers=H(CAND_TG)).status_code == 409
    assert len([m for m in _to(bot, HR_TG) if "tasdiqladi" in m["text"]]) == 1
    a = env.get(f"{APP}/my/applications", headers=H(CAND_TG)).json()["data"][0]
    assert a["interview"]["status"] == "confirmed" and a["interview"]["can_respond"]
    assert env.get(f"{APP}/badges", headers=H(CAND_TG)).json()["data"]["me"]["items"] == \
        [{"key": "my_salary", "count": 1, "href": "#/my"}]          # suhbat endi kutmaydi
    # Fikrini o'zgartirishi mumkin (botdagidek), suhbat o'tgach — yo'q
    assert env.post(f"{APP}/my/interviews/51/reschedule", headers=H(CAND_TG),
                    json={"value": "Ertaga"}).status_code == 200
    sql(env, "UPDATE interviews SET attendance='came' WHERE id=51")
    assert env.post(f"{APP}/my/interviews/51/confirm", headers=H(CAND_TG)).status_code == 409
    a = env.get(f"{APP}/my/applications", headers=H(CAND_TG)).json()["data"][0]
    assert not a["interview"]["can_respond"]


def test_interview_reschedule(env, bot):
    _seed(env)
    assert env.post(f"{APP}/my/interviews/51/reschedule", headers=H(CAND_TG),
                    json={"value": "a"}).status_code == 422
    r = env.post(f"{APP}/my/interviews/51/reschedule", headers=H(CAND_TG),
                 json={"value": "21-dekabr <soat 15:00>"})
    assert r.status_code == 200, r.json()
    assert sql(env, "SELECT status FROM interviews WHERE id=51")[0]["status"] == "reschedule"
    assert "&lt;soat 15:00&gt;" in _to(bot, HR_TG)[-1]["text"]


def test_salary_agree_once(env, bot):
    _seed(env)
    r = env.post(f"{APP}/my/applications/701/salary/agree", headers=H(CAND_TG))
    assert r.status_code == 200 and r.json()["data"]["amount"] == "4 500 000 so'm"
    assert sql(env, "SELECT salary_status FROM applications WHERE id=701")[0]["salary_status"] == "agreed"
    assert "Oylik kelishildi" in _to(bot, HR_TG)[-1]["text"]
    assert env.post(f"{APP}/my/applications/701/salary/agree", headers=H(CAND_TG)).status_code == 409
    assert env.post(f"{APP}/my/applications/701/salary/counter", headers=H(CAND_TG),
                    json={"value": "6 000 000"}).status_code == 409


def test_salary_counter_passes_turn_to_hr(env, bot):
    _seed(env)
    assert env.post(f"{APP}/my/applications/701/salary/counter", headers=H(CAND_TG),
                    json={"value": "ko'proq"}).status_code == 422          # raqamsiz
    r = env.post(f"{APP}/my/applications/701/salary/counter", headers=H(CAND_TG),
                 json={"value": "5 500 000 so'm"})
    assert r.status_code == 200, r.json()
    row = sql(env, "SELECT offered_salary, salary_offer_by, salary_status FROM applications WHERE id=701")[0]
    assert (row["offered_salary"], row["salary_offer_by"], row["salary_status"]) == \
        ("5 500 000 so'm", "candidate", "pending")
    hr = _to(bot, HR_TG)[-1]
    assert "Nomzoddan oylik taklifi" in hr["text"] and hr["markup"] is not None
    # Navbat HR da — nomzod o'zi «rozi» bo'la olmaydi
    assert env.post(f"{APP}/my/applications/701/salary/agree", headers=H(CAND_TG)).status_code == 409
    a = env.get(f"{APP}/my/applications", headers=H(CAND_TG)).json()["data"][0]
    assert a["salary"]["state"] == "candidate_offered" and not a["salary"]["can_answer"]


def test_bot_callbacks_use_same_atomic_actions(env, bot):
    """Botdagi «✅ Tasdiqlash» ilovada allaqachon bosilgan bo'lsa — ogohlantiradi."""
    _seed(env)
    assert env.post(f"{APP}/my/applications/701/salary/agree", headers=H(CAND_TG)).status_code == 200
    from services import candidate_actions as ca
    from services.manager import ActionError
    user = sql(env, "SELECT * FROM users WHERE tg_id=?", (CAND_TG,))[0]
    try:
        run(env, ca.agree_salary, bot, dict(user), 701)
        raise AssertionError("ikkinchi rozilik o'tib ketdi")
    except ActionError as e:
        assert e.code == "handled"


def test_lang_switch_updates_bot_menu(env, bot):
    _seed(env)
    assert env.put(f"{APP}/me/lang", headers=H(CAND_TG), json={"lang": "de"}).status_code == 422
    r = env.put(f"{APP}/me/lang", headers=H(CAND_TG), json={"lang": "ru"})
    assert r.status_code == 200 and r.json()["data"]["lang"] == "ru"
    assert sql(env, "SELECT lang FROM users WHERE tg_id=?", (CAND_TG,))[0]["lang"] == "ru"
    assert env.get(f"{APP}/me", headers=H(CAND_TG)).json()["data"]["lang"] == "ru"
    msg = _to(bot, CAND_TG)[-1]
    assert msg["markup"] is not None                               # yangi tildagi bot menyusi
    n = len(bot.sent)
    env.put(f"{APP}/me/lang", headers=H(CAND_TG), json={"lang": "ru"})   # o'zgarmadi — xabar yo'q
    assert len(bot.sent) == n
