"""7-bosqich: 💵 avans ilovada (xodim javobi + HR boshqaruvi), 💼 vakansiyalar,
🔍 umumiy qidiruv, 🎂 tug'ilgan kunlar."""
from datetime import timedelta

from conftest import run, sql
from test_miniapp_api import H
from test_miniapp_more import CopyBot  # noqa: F401  (bot fixture CopyBot dan)
from test_miniapp_more import bot  # noqa: F401  pytest fixture

APP = "/api/v1/app"
HR_TG, EMP_TG, EMP2_TG, ACC_TG, MGR_TG, MGR2_TG, DIR_TG, CAND_TG = (
    850001, 850002, 850003, 850004, 850005, 850006, 850007, 850008)
UZCARD = "8600 1234 5678 9012"
VISA = "4111 1111 1111 1111"


def _period():
    from utils import now_tk
    return now_tk().strftime("%Y-%m")


def _today():
    from utils import now_tk
    return now_tk().date()


def _bd(days_from_today, age=30):
    d = _today() + timedelta(days=days_from_today)
    try:
        d = d.replace(year=d.year - age)
    except ValueError:                       # 29-fevral
        d = d.replace(year=d.year - age, day=28)
    return d.strftime("%d.%m.%Y")


def _seed(env, birthdays=(None, None)):
    sql(env, "INSERT INTO branches (id,name) VALUES (951,'Chilonzor'), (952,'Olmazor')")
    for uid, tg, name, role, bid in (
            (8501, HR_TG, "HR Xodim", "hr", None), (8502, EMP_TG, "Ali Valiyev", "pharmacist", 951),
            (8503, EMP2_TG, "Vali <b>Aliyev</b>", "employee", 952), (8504, ACC_TG, "Moliya", "accountant", None),
            (8505, MGR_TG, "Rahbar Bir", "manager", 951), (8506, MGR2_TG, "Rahbar Ikki", "manager", 952),
            (8507, DIR_TG, "Direktor", "director", None), (8508, CAND_TG, "Nomzod", "candidate", None)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id,phone) VALUES (?,?,?,?,?,?)",
            (uid, tg, name, role, bid, f"+99890{tg}"))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,monthly_salary,birth_date) "
             "VALUES (8502,'pharmacist','Farmatsevt',951,'5 000 000',?), "
             "(8503,'employee','Kassir',952,NULL,?)", birthdays)


def _open_advance(env, summasiz="1", amounts=None):
    sql(env, "INSERT OR REPLACE INTO settings (key,value) VALUES (?, '1')",
        (f"avans_prompt_sent:{_period()}",))
    sql(env, "INSERT OR REPLACE INTO settings (key,value) VALUES ('avans_summasiz', ?)", (summasiz,))
    if amounts:
        sql(env, "INSERT OR REPLACE INTO settings (key,value) VALUES ('avans_amounts', ?)", (amounts,))


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


# ======================= 💵 AVANS — XODIM =======================
def test_advance_not_started_and_not_employee(env, bot):
    _seed(env)
    st = env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]
    assert st["state"] == "not_started" and st["mine"] is None
    r = env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": UZCARD})
    assert r.status_code == 422 and "boshlanmagan" in r.json()["error"]["message"]
    assert env.get(f"{APP}/employee/advance", headers=H(CAND_TG)).status_code == 403
    assert "employee" not in env.get(f"{APP}/badges", headers=H(EMP_TG)).json()["data"]


def test_advance_summasiz_submit_saved_card_and_badge(env, bot):
    _seed(env)
    _open_advance(env)
    b = env.get(f"{APP}/badges", headers=H(EMP_TG)).json()["data"]["employee"]
    assert b["items"] == [{"key": "advance", "count": 1, "href": "#/employee/advance"}]
    st = env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]
    assert st["state"] == "open" and st["summasiz"] and st["amounts"] == [] and st["saved_card"] is None
    # Visa / noto'g'ri raqam — qabul qilinmaydi
    assert env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": VISA}).status_code == 422
    assert env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": "8600 12"}).status_code == 422
    r = env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": UZCARD})
    assert r.status_code == 200, r.json()
    assert r.json()["data"] == {"amount": None, "card": "•••• 9012", "card_type": "Uzcard",
                                "period": _period()}
    row = sql(env, "SELECT * FROM advance_requests WHERE user_id=8502")[0]
    assert (row["status"], row["card_number"], row["amount"]) == ("confirmed", "8600123456789012", None)
    assert "employee" not in env.get(f"{APP}/badges", headers=H(EMP_TG)).json()["data"]
    st = env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]
    assert st["mine"]["status"] == "confirmed" and st["saved_card"] == "•••• 9012"
    assert "8600123456789012" not in str(st)                   # to'liq karta qaytmaydi
    # Fikrini o'zgartiradi → «kerak emas», keyin saqlangan karta bilan qayta
    assert env.post(f"{APP}/employee/advance/decline", headers=H(EMP_TG)).status_code == 200
    assert sql(env, "SELECT status FROM advance_requests WHERE user_id=8502")[0]["status"] == "declined"
    r = env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": "saved"})
    assert r.status_code == 200 and r.json()["data"]["card"] == "•••• 9012"
    # Saqlangan kartasi yo'q xodim — 'saved' ishlamaydi
    assert env.post(f"{APP}/employee/advance", headers=H(EMP2_TG), json={"card": "saved"}).status_code == 422


def test_advance_amount_modes(env, bot):
    _seed(env)
    _open_advance(env, summasiz="0", amounts="1000000;2000000")
    st = env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]
    assert st["amounts"] == [1000000, 2000000] and st["allow_custom"] and st["salary"] == 5000000
    post = lambda tg, **body: env.post(f"{APP}/employee/advance", headers=H(tg), json={"card": UZCARD, **body})
    assert post(EMP_TG).status_code == 422                               # miqdorsiz
    assert post(EMP_TG, amount=1500000).status_code == 422               # ro'yxatda yo'q
    assert post(EMP_TG, amount=6000000, custom=True).status_code == 422  # oylikdan ko'p
    r = post(EMP_TG, amount="3 000 000", custom=True)
    assert r.status_code == 200 and r.json()["data"]["amount"] == 3000000
    assert post(EMP_TG, amount=2000000).json()["data"]["amount"] == 2000000
    # Oyligi kiritilmagan xodim «Boshqa» summa yoza olmaydi
    st2 = env.get(f"{APP}/employee/advance", headers=H(EMP2_TG)).json()["data"]
    assert not st2["allow_custom"]
    assert post(EMP2_TG, amount=500000, custom=True).status_code == 422


# ======================= 💵 AVANS — HR =======================
def test_hr_advance_release_lock_and_restart(env, bot):
    _seed(env)
    _open_advance(env)
    assert env.post(f"{APP}/employee/advance", headers=H(EMP_TG), json={"card": UZCARD}).status_code == 200
    assert env.post(f"{APP}/employee/advance/decline", headers=H(EMP2_TG)).status_code == 200
    assert env.get(f"{APP}/hr/advance", headers=H(EMP_TG)).status_code == 403
    ov = env.get(f"{APP}/hr/advance", headers=H(HR_TG)).json()["data"]
    assert ov["counts"] == {"confirmed": 1, "declined": 1, "no_answer": 0, "employees": 2}
    assert ov["items"][0]["card"] == "•••• 9012" and ov["prompt_sent"] and not ov["released"]
    # Excel — HR ning bot chatiga
    assert env.post(f"{APP}/hr/advance/xlsx", headers=H(HR_TG)).json()["data"]["count"] == 1
    assert "Avans oluvchilar" in _to(bot, HR_TG)[-1]["text"]
    # Moliyaga yuborish → buxgalter xabar oladi, javoblar qulflanadi
    assert env.post(f"{APP}/hr/advance/release", headers=H(HR_TG)).json()["data"]["count"] == 1
    assert "Yangi avans ro'yxati" in _to(bot, ACC_TG)[-1]["text"]
    assert env.post(f"{APP}/hr/advance/release", headers=H(HR_TG)).status_code == 409
    assert env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]["state"] == "locked"
    r = env.post(f"{APP}/employee/advance/decline", headers=H(EMP_TG))
    assert r.status_code == 423
    # Bot orqali ham o'sha qoida (umumiy servis)
    from services import advance as adv
    from services.manager import ActionError
    user = dict(sql(env, "SELECT * FROM users WHERE tg_id=?", (EMP_TG,))[0])
    try:
        run(env, adv.submit, user, None, UZCARD)
        raise AssertionError("qulflangan ro'yxatga yozildi")
    except ActionError as e:
        assert e.code == "locked"
    assert env.get(f"{APP}/finance/advances", headers=H(ACC_TG)).json()["data"]["period"] == _period()
    # Boshidan → eski javoblar o'chadi, qulf ochiladi, so'rov xodimlarga qayta boradi
    before = len(_to(bot, EMP2_TG))
    r = env.post(f"{APP}/hr/advance/restart", headers=H(HR_TG))
    assert r.status_code == 200 and r.json()["data"]["deleted"] == 2
    assert sql(env, "SELECT COUNT(*) c FROM advance_requests")[0]["c"] == 0
    assert len(_to(bot, EMP2_TG)) == before + 1 and "Avans so'rovi" in _to(bot, EMP2_TG)[-1]["text"]
    assert env.get(f"{APP}/employee/advance", headers=H(EMP_TG)).json()["data"]["state"] == "open"


def test_hr_advance_settings(env, bot):
    _seed(env)
    put = lambda body: env.put(f"{APP}/hr/advance/settings", headers=H(HR_TG), json=body)
    assert put({"prompt_day": 31}).status_code == 422
    assert put({"amounts": []}).status_code == 422
    r = put({"enabled": False, "summasiz": False, "prompt_day": 10, "pay_day": 12,
             "amounts": [3000000, 1000000, 1000000]})
    assert r.status_code == 200, r.json()
    assert r.json()["data"] == {"enabled": False, "summasiz": False, "prompt_day": 10,
                                "pay_day": 12, "amounts": [1000000, 3000000]}
    assert env.put(f"{APP}/hr/advance/settings", headers=H(EMP_TG), json={"enabled": True}).status_code == 403


# ======================= 💼 VAKANSIYALAR =======================
def test_hr_vacancies_crud(env, bot):
    _seed(env)
    assert env.get(f"{APP}/hr/vacancies", headers=H(EMP_TG)).status_code == 403
    opts = env.get(f"{APP}/hr/vacancies/options", headers=H(HR_TG)).json()["data"]
    assert opts["shifts"] and {"Chilonzor", "Olmazor"} <= {b["name"] for b in opts["branches"]}
    assert env.post(f"{APP}/hr/vacancies", headers=H(HR_TG), json={"salary": "5 mln"}).status_code == 422
    assert env.post(f"{APP}/hr/vacancies", headers=H(HR_TG),
                    json={"title": "Kassir", "branch_id": 999}).status_code == 422
    r = env.post(f"{APP}/hr/vacancies", headers=H(HR_TG),
                 json={"title": "Farmatsevt", "branch_id": 951, "salary": "6 000 000 so'm",
                       "requirements": "Farmatsevtika ma'lumoti"})
    assert r.status_code == 200, r.json()
    v = r.json()["data"]
    assert v["is_active"] and v["branch"] == "Chilonzor" and v["apps"] == 0
    vid = v["id"]
    # Nomzodlarga darhol ko'rinadi
    assert any(x["id"] == vid for x in env.get(f"{APP}/vacancies", headers=H(CAND_TG)).json()["data"])
    # Tahrir — faqat yuborilgan maydon
    v = env.put(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG), json={"salary": "7 000 000"}).json()["data"]
    assert v["salary"] == "7 000 000" and v["requirements"] == "Farmatsevtika ma'lumoti"
    assert env.put(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG), json={"title": ""}).status_code == 422
    # Yopish atomik: ikkinchi marta 409
    assert env.post(f"{APP}/hr/vacancies/{vid}/active", headers=H(HR_TG), json={"active": False}).status_code == 200
    assert env.post(f"{APP}/hr/vacancies/{vid}/active", headers=H(HR_TG), json={"active": False}).status_code == 409
    lst = env.get(f"{APP}/hr/vacancies?status=closed", headers=H(HR_TG)).json()["data"]
    assert [i["id"] for i in lst["items"]] == [vid] and lst["totals"] == {"active": 0, "closed": 1}
    assert not any(x["id"] == vid for x in env.get(f"{APP}/vacancies", headers=H(CAND_TG)).json()["data"])
    # Arizasi bor vakansiya o'chirilmaydi
    sql(env, "INSERT INTO applications (id,user_id,vacancy_id,full_name,status) VALUES (801,8508,?,'Nomzod','new')",
        (vid,))
    assert env.get(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG)).json()["data"]["apps_new"] == 1
    assert env.delete(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG)).status_code == 422
    sql(env, "DELETE FROM applications WHERE id=801")
    assert env.delete(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG)).status_code == 200
    assert env.get(f"{APP}/hr/vacancies/{vid}", headers=H(HR_TG)).status_code == 404


# ======================= 🔍 QIDIRUV =======================
def test_global_search(env, bot):
    _seed(env)
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,phone,status) "
             "VALUES (802,8508,'Валиев Шерзод','Kassir','+998 93 777 11 22','new')")
    sql(env, "INSERT INTO vacancies (id,title,is_active) VALUES (61,'Kassir-operator',1)")
    me = env.get(f"{APP}/me", headers=H(HR_TG)).json()["data"]
    assert "search" in me["sections"]
    assert "search" not in env.get(f"{APP}/me", headers=H(EMP_TG)).json()["data"]["sections"]
    assert env.get(f"{APP}/search?q=Ali", headers=H(EMP_TG)).status_code == 403
    assert env.get(f"{APP}/search?q=A", headers=H(HR_TG)).status_code == 422
    d = env.get(f"{APP}/search?q=aliyev", headers=H(HR_TG)).json()["data"]
    assert {e["href"] for e in d["employees"]} == {"#/hr/emp/8503", "#/hr/emp/8502"}
    d = env.get(f"{APP}/search?q=ali valiyev", headers=H(HR_TG)).json()["data"]
    assert [e["href"] for e in d["employees"]] == ["#/hr/emp/8502"]
    d = env.get(f"{APP}/search?q=валиев", headers=H(HR_TG)).json()["data"]     # kirill, kichik harf
    assert [a["href"] for a in d["applications"]] == ["#/hr/app/802"]
    d = env.get(f"{APP}/search?q=7771122", headers=H(HR_TG)).json()["data"]    # telefon raqamlari
    assert [a["id"] for a in d["applications"]] == [802]
    d = env.get(f"{APP}/search?q=kassir", headers=H(HR_TG)).json()["data"]
    assert [v["href"] for v in d["vacancies"]] == ["#/hr/vacancies/61"]
    # Direktor — faqat xodimlar, o'z sahifasiga havola
    d = env.get(f"{APP}/search?q=valiyev", headers=H(DIR_TG)).json()["data"]
    assert [e["href"] for e in d["employees"]] == ["#/director/emp/8502"]
    assert d["applications"] == [] and d["vacancies"] == []


# ======================= 🎂 TUG'ILGAN KUNLAR =======================
def test_birthdays_list_scope_and_greet_once(env, bot):
    _seed(env, birthdays=(_bd(0, 25), _bd(5, 40)))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (8509,850009,'Uzoq','employee',951)")
    sql(env, "INSERT INTO employee_profiles (user_id,role,branch_id,birth_date) VALUES (8509,'employee',951,?)",
        (_bd(45),))
    assert "birthdays" in env.get(f"{APP}/me", headers=H(MGR_TG)).json()["data"]["sections"]
    assert "birthdays" not in env.get(f"{APP}/me", headers=H(EMP_TG)).json()["data"]["sections"]
    assert env.get(f"{APP}/birthdays", headers=H(EMP_TG)).status_code == 403
    d = env.get(f"{APP}/birthdays", headers=H(HR_TG)).json()["data"]
    assert [(i["user_id"], i["age"]) for i in d["today"]] == [(8502, 25)]
    assert [(i["user_id"], i["days_left"]) for i in d["week"]] == [(8503, 5)]
    assert d["later"] == [] and d["today"][0]["can_greet"] and not d["week"][0]["can_greet"]
    assert len(env.get(f"{APP}/birthdays?days=60", headers=H(HR_TG)).json()["data"]["later"]) == 1
    # Rahbar — faqat o'z filiali
    d = env.get(f"{APP}/birthdays", headers=H(MGR2_TG)).json()["data"]
    assert d["today"] == [] and [i["user_id"] for i in d["week"]] == [8503]
    assert env.post(f"{APP}/birthdays/8502/greet", headers=H(MGR2_TG), json={}).status_code == 403
    # Bosh sahifa eslatmasi → tabrik → eslatma yo'qoladi, ikkinchi marta 409
    b = env.get(f"{APP}/badges", headers=H(MGR_TG)).json()["data"]["birthdays"]
    assert b["items"] == [{"key": "birthday_today", "count": 1, "href": "#/birthdays"}]
    r = env.post(f"{APP}/birthdays/8502/greet", headers=H(MGR_TG), json={"text": "Tabriklaymiz <3"})
    assert r.status_code == 200 and r.json()["data"]["age"] == 25
    msg = _to(bot, EMP_TG)[-1]["text"]
    assert "Tug'ilgan kuningiz bilan" in msg and "&lt;3" in msg and "Rahbar Bir, Filial rahbari" in msg
    assert env.post(f"{APP}/birthdays/8502/greet", headers=H(MGR_TG), json={}).status_code == 409
    assert "birthdays" not in env.get(f"{APP}/badges", headers=H(MGR_TG)).json()["data"]
    d = env.get(f"{APP}/birthdays", headers=H(HR_TG)).json()["data"]
    assert d["today"][0]["greetings"] == 1 and not d["today"][0]["greeted_by_me"]
    # HR ham alohida tabriklay oladi; tug'ilgan kuni hali kelmagan — yo'q
    assert env.post(f"{APP}/birthdays/8502/greet", headers=H(HR_TG), json={}).status_code == 200
    assert env.post(f"{APP}/birthdays/8503/greet", headers=H(HR_TG), json={}).status_code == 422


def test_birthday_recent_window_and_failed_delivery(env, bot, monkeypatch):
    _seed(env, birthdays=(_bd(-2, 30), _bd(-5, 30)))
    d = env.get(f"{APP}/birthdays", headers=H(HR_TG)).json()["data"]
    assert [(i["user_id"], i["days_left"]) for i in d["recent"]] == [(8502, -2)]   # 3 kun ichida
    assert all(i["user_id"] != 8503 or i["days_left"] > 300 for i in d["later"] + d["week"])
    # Xabar yetmasa — qayd bekor, keyin qayta urinish mumkin
    from services import birthdays as bmod

    async def fail(*a, **kw):
        return None
    real = bmod.safe_send
    monkeypatch.setattr(bmod, "safe_send", fail)
    assert env.post(f"{APP}/birthdays/8502/greet", headers=H(HR_TG), json={}).status_code == 422
    assert sql(env, "SELECT COUNT(*) c FROM birthday_greetings")[0]["c"] == 0
    monkeypatch.setattr(bmod, "safe_send", real)
    assert env.post(f"{APP}/birthdays/8502/greet", headers=H(HR_TG), json={}).status_code == 200


def test_next_birthday_edges():
    from datetime import date
    from services.birthdays import next_birthday
    # 29-fevral kabisa bo'lmagan yilda 28-fevralda nishonlanadi
    when, left, age = next_birthday(date(2000, 2, 29), date(2027, 2, 27))
    assert when == date(2027, 2, 28) and left == 1 and age == 27
    # Yil boshida o'tgan yilning 31-dekabri «yaqinda o'tgan»
    when, left, age = next_birthday(date(1990, 12, 31), date(2027, 1, 2))
    assert when == date(2026, 12, 31) and left == -2 and age == 36
