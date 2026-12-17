"""Mini App — botdan ko'chirilgan HR amallari (services/hiring.py, bot bilan umumiy):
✅/🧪/🎓 qabul (+ 🔄 boshidan), ⏳ kutish, 📅 suhbat (+ keldi/kelmadi), 💰 oylik
kelishuvi, 🔁 sinovni uzaytirish, ♻️ ishga qayta olish, 💰 oylik belgilash,
🪪 hujjat / 📎 rasmni bot chatiga yuborish.

Har amal atomik: ilovada bajarilgan amalning botdagi tugmasi qayta ishlamaydi."""
import json

import pytest

from conftest import sql
from test_hr_flows import FakeCall, buttons
from test_miniapp_api import H
from test_miniapp_more import PNG, CopyBot

APP = "/api/v1/app"
HR_TG, MGR_TG, MGR2_TG, TECH_TG, EMP_TG, ACC_TG, CAND_TG, DIR_TG = (
    790001, 790002, 790003, 790004, 790005, 790006, 790007, 790008)


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = CopyBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    return b


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (941,'Chilonzor'), (942,'Sergeli')")
    for uid, tg, name, role, bid in (
            (7901, HR_TG, "HR Xodim", "hr", None), (7902, MGR_TG, "Rahbar Bir", "manager", 941),
            (7903, MGR2_TG, "Rahbar Ikki", "manager", 942), (7904, TECH_TG, "Texnik", "tech", None),
            (7905, EMP_TG, "Xodim Ali", "pharmacist", 941), (7906, ACC_TG, "Moliya", "accountant", None),
            (7907, CAND_TG, "Nomzod Vali", "candidate", None),
            (7908, DIR_TG, "Direktor", "director", 942)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
            (uid, tg, name, role, bid))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,passport_front,"
             "diploma_file) VALUES (7905,'pharmacist','Farmatsevt',941,'PASS-1','DIP-1')")


def _app(env, aid=451, status="new", user_id=7907):
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,branch_id,status,phone)"
             " VALUES (?,?,?,?,?,?,?)",
        (aid, user_id, "Nomzod <b>Vali</b>", "Farmatsevt", 941, status, "+998901234567"))


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


def _post(env, path, tg=HR_TG, body=None):
    return env.post(f"{APP}{path}", headers=H(tg), json=body or {})


# ======================= ✅ QABUL =======================
def test_trial_accept_from_app_waits_for_manager_and_blocks_bot(env, bot):
    from handlers import hr
    _seed(env)
    _app(env)
    d = env.get(f"{APP}/hr/applications/451", headers=H(HR_TG)).json()["data"]
    assert d["can_accept"] and d["can_wait"] and d["can_interview"] and not d["can_reaccept"]
    assert len(d["accept"]["shifts"]) == 3 and d["accept"]["branch_id"] == 941
    assert d["salary"]["state"] == "none" and d["interview"] is None
    # Noto'g'ri ma'lumot — hech narsa o'zgarmaydi
    base = {"kind": "trial", "branch_id": 941, "start_date": "2026-12-10", "shift": 0}
    assert _post(env, "/hr/applications/451/accept", body={**base, "kind": "x"}).status_code == 422
    assert _post(env, "/hr/applications/451/accept", body={**base, "shift": 7}).status_code == 422
    assert _post(env, "/hr/applications/451/accept",
                 body={**base, "start_date": "ertaga emas"}).status_code == 422
    assert _post(env, "/hr/applications/451/accept",
                 body={**base, "kind": "learner"}).status_code == 422      # kun soni yo'q
    assert sql(env, "SELECT status FROM applications WHERE id=451")[0]["status"] == "new"
    # 🧪 Sinovga qabul
    r = _post(env, "/hr/applications/451/accept", body=base)
    assert r.status_code == 200, r.json()
    res = r.json()["data"]
    assert res["defer"] is True and res["days"] == 15 and res["end_date"] == "24.12.2026"
    assert res["shift"].startswith("🌞") and res["manager_unreached"] is False
    # Rahbarga «Ishga keldi?» so'rovi, nomzodga tabrik (ism ekranlangan)
    mgr = _to(bot, MGR_TG)[-1]
    assert f"probarr:ok:{res['pid']}" in buttons(mgr["markup"])
    assert "Nomzod &lt;b&gt;Vali" in mgr["text"]
    assert any("Tabriklaymiz" in (m["text"] or "") for m in _to(bot, CAND_TG))
    # Ikkinchi marta — 409; botdagi eski qabul tugmasi oqimni boshlamaydi
    assert _post(env, "/hr/applications/451/accept", body=base).status_code == 409
    call = FakeCall(HR_TG, "apptrial:451")

    class St:
        st = None

        async def set_state(self, s):
            self.st = s

        async def update_data(self, **kw):
            pass
    st = St()
    env.portal.call(lambda: hr.app_accept_trial(call, st))
    assert st.st is None and "allaqachon" in call.alerts[0]
    # Tafsilotda — holat «rahbar tasdig'i kutilmoqda»
    d = env.get(f"{APP}/hr/applications/451", headers=H(HR_TG)).json()["data"]
    assert d["presence"]["key"] == "awaiting" and d["can_reaccept"] and not d["can_accept"]


def test_hire_then_reaccept_as_learner(env, bot):
    _seed(env)
    _app(env, status="interview")
    r = _post(env, "/hr/applications/451/accept",
              body={"kind": "hire", "start_date": "2026-12-08", "shift": 2})
    assert r.status_code == 200, r.json()
    res = r.json()["data"]
    assert res["defer"] is False and res["end_date"] is None and res["branch"] == "Chilonzor"
    assert sql(env, "SELECT branch_id FROM employee_profiles WHERE user_id=7907")[0]["branch_id"] == 941
    # Boshidan qabul — faqat qabul qilingan arizada
    body = {"kind": "learner", "start_date": "08.12.2026", "shift": 1, "days": 10,
            "branch_id": 942, "reaccept": True}
    r = _post(env, "/hr/applications/451/accept", body=body)
    assert r.status_code == 200, r.json()
    res = r.json()["data"]
    assert res["in_list"] is True and res["days"] == 10 and res["end_date"] == "17.12.2026"
    prof = sql(env, "SELECT branch_id, emp_status FROM employee_profiles WHERE user_id=7907")[0]
    assert prof["branch_id"] == 942 and prof["emp_status"] == "learner"


# ======================= ⏳ KUTISH · 📅 SUHBAT =======================
def test_wait_interview_and_attendance(env, bot):
    _seed(env)
    _app(env)
    r = _post(env, "/hr/applications/451/wait")
    assert r.status_code == 200 and r.json()["data"]["delivered"] is True
    assert "kutuv" in _to(bot, CAND_TG)[-1]["text"]
    assert _post(env, "/hr/applications/451/wait").status_code == 409
    # Bo'sh manzil — 422
    assert _post(env, "/hr/applications/451/interview",
                 body={"date": "2026-12-10", "time": "14:00", "location": " "}).status_code == 422
    r = _post(env, "/hr/applications/451/interview",
              body={"date": "2026-12-10", "time": "14:00", "location": "Bosh ofis <2-qavat>",
                    "comment": "Pasport olib keling"})
    assert r.status_code == 200, r.json()
    iid = r.json()["data"]["interview_id"]
    invite = _to(bot, CAND_TG)[-1]
    assert "10.12.2026" in invite["text"] and "&lt;2-qavat&gt;" in invite["text"]
    assert buttons(invite["markup"])
    d = env.get(f"{APP}/hr/applications/451", headers=H(HR_TG)).json()["data"]
    assert d["status"] == "interview" and d["interview"]["id"] == iid
    assert d["interview"]["date"] == "10.12.2026" and d["interview"]["attendance"] is None
    r = _post(env, f"/hr/interviews/{iid}/attendance", body={"came": True})
    assert r.status_code == 200 and r.json()["data"]["attendance"] == "came"
    # Qabul qilingan arizani kutish / suhbatga tushirib bo'lmaydi
    sql(env, "UPDATE applications SET status='accepted' WHERE id=451")
    assert _post(env, "/hr/applications/451/wait").status_code == 409
    assert _post(env, "/hr/applications/451/interview",
                 body={"date": "2026-12-11", "time": "10:00", "location": "Ofis"}).status_code == 409


# ======================= 💰 OYLIK KELISHUVI =======================
def test_salary_negotiation_is_atomic(env, bot):
    from handlers import hr
    _seed(env)
    _app(env)
    assert _post(env, "/hr/applications/451/salary-offer", body={"amount": "kelishamiz"}).status_code == 422
    r = _post(env, "/hr/applications/451/salary-offer", body={"amount": "4 500 000 so'm"})
    assert r.status_code == 200 and r.json()["data"]["delivered"] is True
    offer = _to(bot, CAND_TG)[-1]
    assert "4 500 000" in offer["text"] and buttons(offer["markup"])
    # Navbat nomzodda — HR «rozi» bo'la olmaydi
    assert _post(env, "/hr/applications/451/salary-agree").status_code == 409
    d = env.get(f"{APP}/hr/applications/451", headers=H(HR_TG)).json()["data"]
    assert d["salary"] == {"state": "hr_offered", "amount": "4 500 000 so'm"}
    # Nomzod qarshi taklif berdi
    sql(env, "UPDATE applications SET offered_salary='5 000 000', salary_offer_by='candidate',"
             " salary_status='pending' WHERE id=451")
    r = _post(env, "/hr/applications/451/salary-agree")
    assert r.status_code == 200 and r.json()["data"]["amount"] == "5 000 000"
    assert _post(env, "/hr/applications/451/salary-agree").status_code == 409
    # Botdagi eski «✅ Tasdiqlash» — ikkinchi marta kelishilmaydi
    call = FakeCall(HR_TG, "hrsal_ok:451")
    env.portal.call(lambda: hr.hr_salary_agree(call, bot))
    assert call.alerts and "Kelishiladigan taklif yo'q" in call.alerts[-1]
    assert sum("tasdiqladi" in (m["text"] or "") for m in _to(bot, CAND_TG)) == 1


# ======================= 📝 · ⭐ · 💬 · 📨 =======================
def test_comment_favorite_message_and_card(env, bot):
    _seed(env)
    _app(env)
    assert _post(env, "/hr/applications/451/comment", body={"text": "Tajribali"}).status_code == 200
    assert _post(env, "/hr/applications/451/favorite").json()["data"]["favorite"] is True
    assert _post(env, "/hr/applications/451/favorite").json()["data"]["favorite"] is False
    r = _post(env, "/hr/applications/451/message", body={"text": "Ertaga <keling>"})
    assert r.status_code == 200
    assert "Ertaga &lt;keling&gt;" in _to(bot, CAND_TG)[-1]["text"]
    r = _post(env, "/hr/applications/451/send-card")
    assert r.status_code == 200, r.json()
    assert "appint:451" in buttons(_to(bot, HR_TG)[-1]["markup"])
    d = env.get(f"{APP}/hr/applications/451", headers=H(HR_TG)).json()["data"]
    assert d["hr_comment"] == "Tajribali" and d["favorite"] is False
    # Faqat HR
    assert _post(env, "/hr/applications/451/comment", tg=MGR_TG,
                 body={"text": "x"}).status_code == 403


# ======================= 🔁 UZAYTIRISH · ♻️ QAYTA OLISH =======================
def test_extend_probation_and_rehire(env, bot):
    from utils import add_days_iso, today_tk
    _seed(env)
    today = today_tk().isoformat()
    sql(env, "INSERT INTO probations (id,user_id,branch_id,full_name,start_date,end_date,status)"
             " VALUES (61,7905,941,'Xodim Ali',?,?,'finished')",
        (add_days_iso(today, -20), add_days_iso(today, -6)))
    assert _post(env, "/hr/probations/61/extend", body={"days": 0}).status_code == 422
    r = _post(env, "/hr/probations/61/extend", body={"days": 7})
    assert r.status_code == 200, r.json()
    new_end = add_days_iso(add_days_iso(today, -1), 7)          # muddat o'tgan — kechadan
    row = sql(env, "SELECT end_date, status FROM probations WHERE id=61")[0]
    assert (row["end_date"], row["status"]) == (new_end, "active")
    assert "uzaytirildi" in _to(bot, EMP_TG)[-1]["text"]
    sql(env, "UPDATE probations SET status='passed' WHERE id=61")
    assert _post(env, "/hr/probations/61/extend", body={"days": 3}).status_code == 409

    prof = {"role": "pharmacist", "position": "Farmatsevt", "passport_front": "PASS-9"}
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (7909,790009,'Eski Xodim','candidate')")
    sql(env, "INSERT INTO dismissed_employees (id,user_id,tg_id,full_name,branch_id,branch_name,"
             "position,monthly_salary,role,profile_json) VALUES (81,7909,790009,'Eski Xodim',941,"
             "'Chilonzor','Farmatsevt','3 000 000','pharmacist',?)", (json.dumps(prof),))
    lst = env.get(f"{APP}/hr/dismissed", headers=H(HR_TG)).json()["data"]
    assert lst[0]["id"] == 81 and lst[0]["branch_id"] == 941
    assert _post(env, "/hr/dismissed/81/rehire", body={"branch_id": 999, "salary": "4 000 000"}
                 ).status_code == 422
    r = _post(env, "/hr/dismissed/81/rehire", body={"branch_id": 942, "salary": "4 000 000"})
    assert r.status_code == 200, r.json()
    p = sql(env, "SELECT branch_id, monthly_salary, passport_front FROM employee_profiles "
                 "WHERE user_id=7909")[0]
    assert (p["branch_id"], p["monthly_salary"], p["passport_front"]) == (942, "4 000 000", "PASS-9")
    assert sql(env, "SELECT role FROM users WHERE id=7909")[0]["role"] == "pharmacist"
    assert "qayta qabul" in _to(bot, 790009)[-1]["text"]
    assert _post(env, "/hr/dismissed/81/rehire", body={"branch_id": 942, "salary": "1"}
                 ).status_code == 409
    assert not env.get(f"{APP}/hr/dismissed", headers=H(HR_TG)).json()["data"]


# ======================= 💰 OYLIK BELGILASH · 🪪 HUJJATLAR =======================
def test_salary_set_and_documents_permissions(env, bot):
    _seed(env)
    r = _post(env, "/finance/employees/7905/salary/set", tg=ACC_TG, body={"value": "5 500 000"})
    assert r.status_code == 200, r.json()
    assert sql(env, "SELECT monthly_salary FROM employee_profiles WHERE user_id=7905")[0][
        "monthly_salary"] == "5 500 000"
    assert "5 500 000" in _to(bot, EMP_TG)[-1]["text"]
    assert _post(env, "/finance/employees/7905/salary/set", tg=ACC_TG,
                 body={"value": "ko'p"}).status_code == 422
    assert _post(env, "/hr/employees/7905/salary", body={"value": "6 000 000"}).status_code == 200
    assert _post(env, "/finance/employees/7905/salary/set", tg=HR_TG,
                 body={"value": "1"}).status_code == 403
    # 🪪 Hujjatlar — HR, o'z filiali rahbari, direktor (admin kabi — barcha filiallar);
    # boshqa filial rahbari — yo'q
    r = _post(env, "/hr/employees/7905/documents")
    assert r.status_code == 200 and r.json()["data"]["sent"] == 2
    assert any((m["text"] or "").startswith("🎓 Diplom") for m in _to(bot, HR_TG))
    assert _post(env, "/manager/employees/7905/documents", tg=MGR_TG).status_code == 200
    assert _post(env, "/manager/employees/7905/documents", tg=MGR2_TG).status_code == 403
    assert _post(env, "/director/employees/7905/documents", tg=DIR_TG).status_code == 200
    emps = env.get(f"{APP}/manager/employees", headers=H(MGR_TG)).json()["data"]
    assert emps[0]["has_documents"] is True and "passport_front" not in emps[0]


# ======================= 🔧 TEXNIK: natija rasmi · 📎 media =======================
def test_tech_finish_with_photo_and_media(env, bot):
    _seed(env)
    sql(env, "INSERT INTO tech_tasks (id,branch_id,manager_user_id,tech_user_id,details,kind,"
             "src_chat_id,src_message_id,status) VALUES (71,941,7902,7904,'Chiroq','🖼 Rasm',"
             "?,555,'in_progress')", (MGR_TG,))
    # Boshqa odam / bajarilmayotgan topshiriqqa rasm Telegramga yuklanmaydi
    sent_before = len(bot.sent)
    r = _post(env, "/tech/tasks/71/finish", tg=HR_TG, body={"photo": PNG})
    assert r.status_code == 403 and len(bot.sent) == sent_before
    r = _post(env, "/tech/tasks/71/finish", tg=TECH_TG, body={"cost": "50 000", "photo": PNG})
    assert r.status_code == 200, r.json()
    t = sql(env, "SELECT status, result_file_id, result_file_type FROM tech_tasks WHERE id=71")[0]
    assert t["status"] == "done" and t["result_file_id"] and t["result_file_type"] == "photo"
    assert r.json()["data"]["has_result"] is True
    # 📎 Rahbar: asl xabar + natija rasmi o'z chatiga
    r = _post(env, "/tech/tasks/71/media", tg=MGR_TG)
    assert r.status_code == 200 and r.json()["data"]["sent"] == 2
    assert any(c["chat_id"] == MGR_TG and c["mid"] == 555 for c in bot.copies)
    # Begona rahbar — topshiriq ko'rinmaydi
    assert _post(env, "/tech/tasks/71/media", tg=MGR2_TG).status_code == 404
