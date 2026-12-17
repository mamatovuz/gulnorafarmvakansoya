"""Mini App rol panellari (3-bosqich): /api/v1/app/{hr,finance,director,admin,it,tech}.

Har panel uchun: ruxsat (boshqa rol — 403), kamida bitta to'liq amal
(xabarnomalar bilan) va atomiklik (ikkinchi qaror — 409, bot tugmasi ham
qayta ishlamaydi)."""
import pytest

from conftest import run, sql
from test_hr_flows import FakeCall, buttons
from test_miniapp_api import H, UploadBot

APP = "/api/v1/app"
HR_TG, ACC_TG, DIR_TG, ADM_TG, IT_TG, TECH_TG = 770001, 770002, 770003, 770004, 770005, 770006
EMP_TG, MGR_TG, MGR2_TG, CAND_TG, EMP2_TG, TECH2_TG = (770007, 770008, 770009, 770010,
                                                      770011, 770012)
PANELS = ("hr", "finance", "director", "admin", "it", "tech")


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = UploadBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    return b


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (991,'Markaz filiali'), (992,'Chilonzor')")
    users = (
        (7701, HR_TG, "HR Xodim", "hr", None), (7702, ACC_TG, "Moliya Xodim", "accountant", None),
        (7703, DIR_TG, "Direktor", "director", 991), (7704, ADM_TG, "Admin", "admin", None),
        (7705, IT_TG, "IT Xodim", "it", None), (7706, TECH_TG, "Texnik Bir", "tech", None),
        (7707, EMP_TG, "Xodim <b>Ali</b>", "pharmacist", 991),
        (7708, MGR_TG, "Rahbar Markaz", "manager", 991),
        (7709, MGR2_TG, "Rahbar Chilonzor", "manager", 992),
        (7710, CAND_TG, "Nomzod Vali", "candidate", None),
        (7711, EMP2_TG, "Boshqa Xodim", "employee", 992),
        (7712, TECH2_TG, "Texnik Ikki", "tech", None),
    )
    for uid, tg, name, role, bid in users:
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
            (uid, tg, name, role, bid))
    for uid, role, pos, bid, salary in ((7707, "pharmacist", "Farmatsevt", 991, "5 000 000"),
                                        (7711, "employee", "Kassir", 992, "3 000 000"),
                                        (7708, "manager", "Filial rahbari", 991, None)):
        sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,monthly_salary,"
                 "work_hours) VALUES (?,?,?,?,?,?)",
            (uid, role, pos, bid, salary, "☀️ Kunduzgi smena · 09:00 - 18:00"))


def _to(bot, tg):
    return [m for m in bot.sent if m["chat_id"] == tg]


# ======================= RUXSATLAR =======================
def test_every_panel_denies_other_roles(env, bot):
    _seed(env)
    owners = {"hr": HR_TG, "finance": ACC_TG, "director": DIR_TG, "admin": ADM_TG,
              "it": IT_TG, "tech": TECH_TG}
    for panel in PANELS:
        assert env.get(f"{APP}/{panel}").status_code == 401           # initData yo'q
        assert env.get(f"{APP}/{panel}", headers=H(owners[panel])).status_code == 200, panel
        assert env.get(f"{APP}/{panel}", headers=H(ADM_TG)).status_code == 200, panel
        for tg in (EMP_TG, CAND_TG, MGR_TG):
            assert env.get(f"{APP}/{panel}", headers=H(tg)).status_code == 403, (panel, tg)
    # Rol boshqa bo'limga kira olmaydi (amallar ham)
    assert env.get(f"{APP}/finance", headers=H(HR_TG)).status_code == 403
    assert env.get(f"{APP}/hr", headers=H(ACC_TG)).status_code == 403
    assert env.post(f"{APP}/finance/fines/1/execute", headers=H(HR_TG)).status_code == 403
    assert env.post(f"{APP}/hr/staff-regs/1/approve", headers=H(DIR_TG)).status_code == 403
    assert env.post(f"{APP}/admin/profile-update", headers=H(HR_TG),
                    json={"scope": "all"}).status_code == 403
    assert env.post(f"{APP}/it/employees/7707/rename", headers=H(TECH_TG),
                    json={"name": "Yangi Ism"}).status_code == 403
    assert env.post(f"{APP}/tech/tasks/1/accept", headers=H(IT_TG)).status_code == 403
    # /me bo'limlari bilan mos
    me = env.get(f"{APP}/me", headers=H(ACC_TG)).json()["data"]
    assert "finance" in me["sections"] and "hr" not in me["sections"]


# ======================= HR =======================
def test_hr_staff_reg_approve_once_and_bot_card_closed(env, bot):
    _seed(env)
    sql(env, "INSERT INTO staff_regs (id,user_id,full_name,role,position,branch_id,branch_name,"
             "salary,status) VALUES (501,7710,'Nomzod Vali','pharmacist','Farmatsevt',991,"
             "'Markaz filiali','4 000 000','new')")
    # Botda HR ga yuborilgan kartochka (Mini App'da hal qilingach o'chishi kerak)
    sql(env, "INSERT INTO request_notices (kind,ref_id,chat_id,message_id) "
             "VALUES ('staff_reg',501,?,42)", (HR_TG,))
    regs = env.get(f"{APP}/hr/staff-regs", headers=H(HR_TG)).json()["data"]
    assert [r["id"] for r in regs] == [501]
    detail = env.get(f"{APP}/hr/staff-regs/501", headers=H(HR_TG)).json()["data"]
    assert detail["full_name"] == "Nomzod Vali" and "passport_front" not in detail

    r = env.post(f"{APP}/hr/staff-regs/501/approve", headers=H(HR_TG))
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["created"] is True
    assert sql(env, "SELECT role FROM users WHERE id=7710")[0]["role"] == "pharmacist"
    assert sql(env, "SELECT 1 FROM employee_profiles WHERE user_id=7710")
    assert sql(env, "SELECT 1 FROM request_notices WHERE kind='staff_reg'") == []
    assert any("tasdiqlandingiz" in (m["text"] or "") for m in _to(bot, CAND_TG))
    # Ikkinchi qaror (Mini App yoki bot) — 409, hech narsa o'zgarmaydi
    assert env.post(f"{APP}/hr/staff-regs/501/approve", headers=H(HR_TG)).status_code == 409
    assert env.post(f"{APP}/hr/staff-regs/501/reject", headers=H(ADM_TG),
                    json={"reason": "kech"}).status_code == 409


def test_hr_work_hours_reject_reason_escaped_and_atomic(env, bot):
    _seed(env)
    sql(env, "INSERT INTO work_hour_requests (id,user_id,branch_id,current_hours,"
             "requested_hours,status) VALUES (601,7707,991,'09:00 - 18:00','10:00 - 19:00',"
             "'pending')")
    reqs = env.get(f"{APP}/hr/requests", headers=H(HR_TG)).json()["data"]
    assert [x["id"] for x in reqs["work_hours"]] == [601]
    assert env.post(f"{APP}/hr/work-hours/601", headers=H(HR_TG),
                    json={"approve": False}).status_code == 422          # sababsiz
    r = env.post(f"{APP}/hr/work-hours/601", headers=H(HR_TG),
                 json={"approve": False, "reason": "Smena <to'la> & band"})
    assert r.status_code == 200
    msg = _to(bot, EMP_TG)[-1]["text"]
    assert "Smena &lt;to'la&gt; &amp; band" in msg
    assert env.post(f"{APP}/hr/work-hours/601", headers=H(HR_TG),
                    json={"approve": True}).status_code == 409
    row = sql(env, "SELECT status, reject_reason FROM work_hour_requests WHERE id=601")[0]
    assert row["status"] == "rejected" and row["reject_reason"].startswith("Smena")


def test_hr_transfer_approve_then_bot_button_is_stale(env, bot):
    from handlers import branchtransfer
    _seed(env)
    sql(env, "INSERT INTO branch_transfer_requests (id,user_id,from_branch_id,to_branch_id,"
             "position,status) VALUES (701,7707,991,992,'Farmatsevt','pending')")
    r = env.post(f"{APP}/hr/transfers/701", headers=H(HR_TG), json={"approve": True})
    assert r.status_code == 200, r.json()
    assert sql(env, "SELECT branch_id FROM employee_profiles WHERE user_id=7707")[0][
        "branch_id"] == 992
    ev = sql(env, "SELECT old_value, new_value FROM hr_events WHERE event_type='transferred'")
    assert ev == [{"old_value": "Markaz filiali", "new_value": "Chilonzor"}]
    assert _to(bot, MGR_TG) and _to(bot, MGR2_TG)                   # ikkala rahbarga
    assert "&lt;b&gt;Ali" in _to(bot, MGR2_TG)[-1]["text"]          # ism tozalangan
    # Botdagi eski «✅ Tasdiqlash» tugmasi endi hech narsa qilmaydi
    call = FakeCall(ADM_TG, "hrbtr_ok:701")
    env.portal.call(lambda: branchtransfer.hr_transfer_approve(call, bot))
    assert call.alerts and "allaqachon" in call.alerts[-1]
    assert len(sql(env, "SELECT 1 FROM hr_events WHERE event_type='transferred'")) == 1


def _salary(env, uid=7707):
    return sql(env, "SELECT monthly_salary FROM employee_profiles WHERE user_id=?",
               (uid,))[0]["monthly_salary"]


def test_hr_raise_offer_waits_for_employee_then_accept_once(env, bot):
    from handlers import salaryraise
    _seed(env)
    sql(env, "INSERT INTO salary_raise_requests (id,user_id,branch_id,current_salary,"
             "requested_amount,status) VALUES (801,7707,991,'5 000 000','7 000 000','pending')")
    assert env.post(f"{APP}/hr/raises/801", headers=H(HR_TG),
                    json={"action": "offer", "value": "abc"}).status_code == 422
    r = env.post(f"{APP}/hr/raises/801", headers=H(HR_TG),
                 json={"action": "offer", "value": "6 000 000"})
    assert r.status_code == 200
    offer = _to(bot, EMP_TG)[-1]
    assert "6 000 000" in offer["text"] and "empraise_ok:801" in buttons(offer["markup"])
    # Navbat xodimda: so'ralgan summani tasdiqlash / yana taklif — 409 (kelishuv buzilmaydi)
    listed = env.get(f"{APP}/hr/requests", headers=H(HR_TG)).json()["data"]["raises"]
    assert listed[0]["last_offer_by"] == "hr"
    assert env.post(f"{APP}/hr/raises/801", headers=H(HR_TG),
                    json={"action": "approve"}).status_code == 409
    assert env.post(f"{APP}/hr/raises/801", headers=H(HR_TG),
                    json={"action": "offer", "value": "6 500 000"}).status_code == 409
    assert _salary(env) == "5 000 000"
    # Botdagi HR tugmalari ham bloklangan (faqat rad etish qoladi)
    view = FakeCall(HR_TG, "raiseview:801")
    env.portal.call(lambda: salaryraise.hr_raise_view(view))
    kb_data = buttons(view.message.answers[-1]["markup"])
    assert "hrraise_rej:801" in kb_data and "hrraise_ok:801" not in kb_data
    ok = FakeCall(HR_TG, "hrraise_ok:801")
    env.portal.call(lambda: salaryraise.hr_raise_approve(ok, bot))
    assert ok.alerts and "kutilmoqda" in ok.alerts[-1]
    # Xodim HR taklifini qabul qiladi — atomik, bir marta
    acc = FakeCall(EMP_TG, "empraise_ok:801")
    env.portal.call(lambda: salaryraise.emp_raise_accept(acc, bot))
    row = sql(env, "SELECT status, final_amount FROM salary_raise_requests WHERE id=801")[0]
    assert row == {"status": "agreed", "final_amount": "6 000 000"}
    assert _salary(env) == "6 000 000"
    again = FakeCall(EMP_TG, "empraise_ok:801")
    env.portal.call(lambda: salaryraise.emp_raise_accept(again, bot))
    assert again.alerts
    assert env.post(f"{APP}/hr/raises/801", headers=H(HR_TG),
                    json={"action": "reject", "value": "x"}).status_code == 409


def test_hr_raise_reject_while_waiting_beats_stale_accept(env, bot):
    from handlers import salaryraise
    _seed(env)
    sql(env, "INSERT INTO salary_raise_requests (id,user_id,branch_id,current_salary,"
             "requested_amount,status) VALUES (802,7707,991,'5 000 000','7 000 000','pending')")
    assert env.post(f"{APP}/hr/raises/802", headers=H(HR_TG),
                    json={"action": "offer", "value": "6 000 000"}).status_code == 200
    # Xodim javob bermadi — HR eskirgan so'rovni yopa oladi
    assert env.post(f"{APP}/hr/raises/802", headers=H(HR_TG),
                    json={"action": "reject", "value": "Muddati o'tdi"}).status_code == 200
    acc = FakeCall(EMP_TG, "empraise_ok:802")
    env.portal.call(lambda: salaryraise.emp_raise_accept(acc, bot))
    assert acc.alerts
    assert sql(env, "SELECT status FROM salary_raise_requests WHERE id=802")[0][
        "status"] == "rejected"
    assert _salary(env) == "5 000 000"


def test_hr_raise_employee_counter_reopens_hr_decision(env, bot):
    _seed(env)
    sql(env, "INSERT INTO salary_raise_requests (id,user_id,branch_id,current_salary,"
             "requested_amount,offered_amount,last_offer_by,status) VALUES "
             "(803,7707,991,'5 000 000','6 800 000','6 000 000','employee','pending')")
    r = env.post(f"{APP}/hr/raises/803", headers=H(HR_TG), json={"action": "approve"})
    assert r.status_code == 200, r.json()
    assert _salary(env) == "6 800 000"


def test_hr_application_reject_template_once(env, bot):
    _seed(env)
    sql(env, "INSERT INTO applications (id,user_id,full_name,position,phone,status) "
             "VALUES (901,7710,'Nomzod Vali','Farmatsevt','+998901112233','new')")
    lst = env.get(f"{APP}/hr/applications", headers=H(HR_TG)).json()["data"]
    assert [a["id"] for a in lst] == [901]
    det = env.get(f"{APP}/hr/applications/901", headers=H(HR_TG)).json()["data"]
    assert det["can_reject"] and any(t["key"] == "no_vacancy" for t in det["reject_templates"])
    assert env.post(f"{APP}/hr/applications/901/reject", headers=H(HR_TG),
                    json={}).status_code == 422
    r = env.post(f"{APP}/hr/applications/901/reject", headers=H(HR_TG),
                 json={"template": "no_vacancy"})
    assert r.status_code == 200 and r.json()["data"]["delivered"] is True
    from utils import REJECT_REASON_TEMPLATES
    label, text = REJECT_REASON_TEMPLATES["no_vacancy"]
    # Nomzodga FAQAT tayyor matnning o'zi boradi — sarlavha/chiziq yo'q
    assert _to(bot, CAND_TG)[-1]["text"] == text
    row = sql(env, "SELECT status, handled_by, hr_comment, reject_reason FROM applications "
                   "WHERE id=901")[0]
    assert row["status"] == "rejected" and row["handled_by"] == 7701
    assert row["hr_comment"] == text and row["reject_reason"] == label
    # Nomzod o'z arizasini ochsa — javob matnining o'zi, HR sarlavhasisiz
    from utils import application_caption
    from database import queries as q
    a = run(env, q.get_application, 901)
    cap = application_caption(a, for_candidate=True)
    assert "Assalomu alaykum" in cap and "Tayyor rad javobi" not in cap and "— — —" not in cap
    assert label not in cap
    sent = len(_to(bot, CAND_TG))
    assert env.post(f"{APP}/hr/applications/901/reject", headers=H(ADM_TG),
                    json={"reason": "yana"}).status_code == 409
    assert len(_to(bot, CAND_TG)) == sent                          # ikkinchi javob yo'q


def test_hr_probation_panel_and_permanent(env, bot):
    from utils import add_days_iso, today_tk
    _seed(env)
    today = today_tk().isoformat()
    sql(env, "INSERT INTO probations (id,user_id,branch_id,full_name,position,start_date,"
             "end_date,status) VALUES (11,7707,991,'Xodim Ali','Farmatsevt',?,?,'active'), "
             "(12,7710,992,'Nomzod Vali','Kassir',?,?,'awaiting')",
        (add_days_iso(today, -10), add_days_iso(today, 2), today, add_days_iso(today, 14)))
    data = env.get(f"{APP}/hr/probations", headers=H(HR_TG)).json()["data"]
    assert [p["id"] for p in data["soon"]] == [11] and [p["id"] for p in data["awaiting"]] == [12]
    only = env.get(f"{APP}/hr/probations?branch_id=992", headers=H(HR_TG)).json()["data"]
    assert only["counts"] == {"soon": 0, "active": 0, "awaiting": 1, "ended": 0}
    r = env.post(f"{APP}/hr/probations/11/permanent", headers=H(HR_TG))
    assert r.status_code == 200
    assert sql(env, "SELECT status FROM probations WHERE id=11")[0]["status"] == "passed"
    assert _to(bot, EMP_TG) and _to(bot, MGR_TG)
    assert env.post(f"{APP}/hr/probations/11/permanent", headers=H(HR_TG)).status_code == 409
    # Rahbari yo'q filial — «qayta yuborish» o'rniga o'zi tasdiqlashi kerak
    sql(env, "UPDATE users SET branch_id=NULL WHERE id=7709")
    assert env.post(f"{APP}/hr/probations/12/nudge", headers=H(HR_TG)).status_code == 422


def test_hr_employee_manage_branch_role_guards(env, bot):
    _seed(env)
    found = env.get(f"{APP}/hr/employees?q=ali", headers=H(HR_TG)).json()["data"]
    assert [e["user_id"] for e in found] == [7707]
    r = env.post(f"{APP}/hr/employees/7707/branch", headers=H(HR_TG), json={"branch_id": 992})
    assert r.status_code == 200
    assert sql(env, "SELECT new_value FROM hr_events WHERE event_type='transferred' "
                    "AND user_id=7707")[0]["new_value"] == "Chilonzor"
    assert env.post(f"{APP}/hr/employees/7707/branch", headers=H(HR_TG),
                    json={"branch_id": 992}).status_code == 422       # allaqachon shu filialda
    assert env.post(f"{APP}/hr/employees/7707/role", headers=H(HR_TG),
                    json={"role": "admin"}).status_code == 422        # ro'yxatda yo'q rol
    r = env.post(f"{APP}/hr/employees/7707/role", headers=H(HR_TG), json={"role": "manager"})
    assert r.status_code == 200
    assert sql(env, "SELECT role FROM users WHERE id=7707")[0]["role"] == "manager"
    # Admin profilini HR o'zgartira olmaydi; o'zini ham
    sql(env, "INSERT INTO employee_profiles (user_id,role,branch_id) VALUES (7704,'admin',991)")
    assert env.post(f"{APP}/hr/employees/7704/status", headers=H(HR_TG),
                    json={"status": "trial"}).status_code == 403
    sql(env, "INSERT INTO employee_profiles (user_id,role,branch_id) VALUES (7701,'hr',991)")
    assert env.post(f"{APP}/hr/employees/7701/role", headers=H(HR_TG),
                    json={"role": "director"}).status_code == 403


# ======================= MOLIYA =======================
def _fine(env, fid, uid=7707, amount="100 000 so'm", status="pending", by=7708, bid=991):
    sql(env, "INSERT INTO fines (id,employee_user_id,branch_id,period,amount,reason,source,"
             "status,cancelled,created_by,created_at) VALUES (?,?,?,strftime('%Y-%m','now',"
             "'+5 hours'),?,?,?,?,?,?,datetime('now','+5 hours'))",
        (fid, uid, bid, amount, "Kech qoldi", "manager", status,
         1 if status == "cancelled" else 0, by))


def test_finance_overview_execute_cancel(env, bot):
    _seed(env)
    _fine(env, 1)
    _fine(env, 2, amount="50 000")
    _fine(env, 3, uid=7711, amount="20 000", status="executed", bid=992)
    _fine(env, 4, amount="7 000", status="cancelled")
    home = env.get(f"{APP}/finance", headers=H(ACC_TG)).json()["data"]
    assert home["counts"]["pending"] == {"count": 2, "sum": 150000}
    assert home["counts"]["executed"] == {"count": 1, "sum": 20000}
    assert home["counts"]["cancelled"] == {"count": 1, "sum": 7000}
    page = env.get(f"{APP}/finance/fines?status=pending", headers=H(ACC_TG)).json()["data"]
    assert [f["id"] for f in page["items"]] == [2, 1] and page["has_next"] is False

    r = env.post(f"{APP}/finance/fines/1/execute", headers=H(ACC_TG))
    assert r.status_code == 200 and r.json()["data"]["status"] == "executed"
    assert any("ijro etildi" in (m["text"] or "") for m in _to(bot, MGR_TG))   # yozgan rahbar
    assert env.post(f"{APP}/finance/fines/1/execute", headers=H(ADM_TG)).status_code == 409

    assert env.post(f"{APP}/finance/fines/2/cancel", headers=H(ACC_TG),
                    json={"reason": "x"}).status_code == 422
    r = env.post(f"{APP}/finance/fines/2/cancel", headers=H(ACC_TG),
                 json={"reason": "Noto'g'ri <yozilgan>"})
    assert r.status_code == 200
    assert "Noto'g'ri &lt;yozilgan&gt;" in _to(bot, EMP_TG)[-1]["text"]
    assert env.post(f"{APP}/finance/fines/2/cancel", headers=H(ACC_TG),
                    json={"reason": "Yana bir bor"}).status_code == 409
    # Direktor — faqat ko'radi
    d = env.get(f"{APP}/director/fines", headers=H(DIR_TG)).json()["data"]
    assert d["counts"]["executed"]["count"] == 2
    assert env.post(f"{APP}/finance/fines/3/cancel", headers=H(DIR_TG),
                    json={"reason": "uchun"}).status_code == 403


def test_finance_digest_salary_and_advances(env, bot):
    from handlers import accountant
    _seed(env)
    _fine(env, 5, amount="200 000")
    dig = env.get(f"{APP}/finance/digest", headers=H(ACC_TG)).json()["data"]
    assert dig["in_progress"] and dig["people"][0]["user_id"] == 7707
    assert dig["totals"]["pending"] == {"count": 1, "sum": 200000}
    r = env.post(f"{APP}/finance/digest/7707/execute", headers=H(ACC_TG))
    assert r.status_code == 200 and r.json()["data"]["executed"] == 1
    assert env.post(f"{APP}/finance/digest/7707/execute", headers=H(ACC_TG)).status_code == 409

    sal = env.get(f"{APP}/finance/employees/7707/salary", headers=H(ACC_TG)).json()["data"]
    assert sal["base"] == 5000000 and sal["final"] == 4800000
    bot_view = env.portal.call(lambda: accountant._compute_final_salary(7707))
    assert bot_view["final"] == sal["final"]                      # bot bilan bir xil hisob
    assert env.post(f"{APP}/finance/employees/7707/salary/send",
                    headers=H(ACC_TG)).status_code == 200
    assert "Oylik hisobotingiz" in _to(bot, EMP_TG)[-1]["text"]

    sql(env, "INSERT INTO settings (key,value) VALUES ('avans_released_period', "
             "strftime('%Y-%m','now','+5 hours'))")
    sql(env, "INSERT INTO advance_requests (user_id,period,full_name,card_number,amount,status) "
             "VALUES (7707, strftime('%Y-%m','now','+5 hours'),'Xodim Ali','8600123412345678',"
             "1500000,'confirmed')")
    adv = env.get(f"{APP}/finance/advances", headers=H(ACC_TG)).json()["data"]
    assert adv["total"] == 1500000 and adv["items"][0]["card"] == "•••• 5678"
    assert "8600" not in str(adv)                                 # to'liq karta berilmaydi
    assert env.post(f"{APP}/finance/advances/send", headers=H(ACC_TG)).status_code == 200
    assert _to(bot, ACC_TG)[-1]["text"].startswith("💵")


# ======================= DIREKTOR =======================
def test_director_scope_fine_and_reports(env, bot):
    _seed(env)
    # Filialga biriktirilgan direktor ham admin kabi BARCHA filiallarni ko'radi
    emps = env.get(f"{APP}/director/employees", headers=H(DIR_TG)).json()["data"]
    adm_emps = env.get(f"{APP}/director/employees", headers=H(ADM_TG)).json()["data"]
    assert {e["user_id"] for e in emps} == {e["user_id"] for e in adm_emps}
    assert {7707, 7708, 7711} <= {e["user_id"] for e in emps}
    other = env.get(f"{APP}/director/employees?branch_id=992", headers=H(DIR_TG))
    assert other.status_code == 200 and 7707 not in {e["user_id"] for e in other.json()["data"]}
    assert env.get(f"{APP}/director/employees/7711", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/director/employees/7711", headers=H(ADM_TG)).status_code == 200
    stats = env.get(f"{APP}/director", headers=H(DIR_TG)).json()["data"]
    assert stats["employees"] == 3 and stats["scope_branch"] is None
    assert stats == {**env.get(f"{APP}/director", headers=H(ADM_TG)).json()["data"]}

    people = env.get(f"{APP}/director/fine-targets/hr", headers=H(DIR_TG)).json()["data"]
    assert [p["user_id"] for p in people] == [7701]
    r = env.post(f"{APP}/director/fines", headers=H(DIR_TG),
                 json={"user_id": 7701, "amount": "300000", "reason": "Hisobot <kech>"})
    assert r.status_code == 200, r.json()
    fid = r.json()["data"]["id"]
    assert sql(env, "SELECT source FROM fines WHERE id=?", (fid,))[0]["source"] == "director"
    acc = _to(bot, ACC_TG)[-1]
    assert f"fexec:{fid}" in buttons(acc["markup"]) and "Direktor" in acc["text"]
    assert "Hisobot &lt;kech&gt;" in _to(bot, HR_TG)[-1]["text"]
    assert env.post(f"{APP}/director/fines", headers=H(DIR_TG),
                    json={"user_id": 7703, "amount": "1000", "reason": "o'zi"}).status_code == 422
    assert env.post(f"{APP}/director/fines", headers=H(DIR_TG),
                    json={"user_id": 7704, "amount": "1000", "reason": "admin"}).status_code == 403

    kinds = env.get(f"{APP}/director/reports", headers=H(DIR_TG)).json()["data"]
    assert "staff" in [k["kind"] for k in kinds]
    f = env.get(f"{APP}/director/reports/staff/file?months=1", headers=H(DIR_TG))
    assert f.status_code == 200 and f.content[:2] == b"PK"
    assert "attachment" in f.headers["content-disposition"]
    assert env.get(f"{APP}/director/reports/staff/file?from=2099-01-01",
                   headers=H(DIR_TG)).status_code == 422
    # Moliya — faqat jarima hisobotlari
    assert env.get(f"{APP}/finance/reports/staff/file", headers=H(ACC_TG)).status_code == 403
    assert env.get(f"{APP}/finance/reports/finance/file", headers=H(ACC_TG)).status_code == 200
    r = env.post(f"{APP}/director/reports/fines/send", headers=H(DIR_TG), json={"months": 2})
    assert r.status_code == 200 and r.json()["data"]["sent"] == 1
    assert "Jarimalar" in _to(bot, DIR_TG)[-1]["text"]


# ======================= ADMIN =======================
def test_admin_stats_branch_toggle_and_profile_update(env, bot):
    _seed(env)
    st = env.get(f"{APP}/admin", headers=H(ADM_TG)).json()["data"]
    assert st["roles"]["tech"] == 2 and st["employees"] == 3
    assert st["users"] == sum(st["roles"].values()) >= 12
    brs = {b["id"]: b for b in env.get(f"{APP}/admin/branches", headers=H(ADM_TG)).json()["data"]}
    assert brs[991]["employees"] == 2 and brs[991]["in_dayoff_report"] is True
    r = env.post(f"{APP}/admin/branches/991/dayoff-report", headers=H(ADM_TG))
    assert r.json()["data"]["in_dayoff_report"] is False
    assert sql(env, "SELECT dayoff_report_exclude FROM branches WHERE id=991")[0][
        "dayoff_report_exclude"] == 1

    info = env.get(f"{APP}/admin/profile-update", headers=H(ADM_TG)).json()["data"]
    assert info["hr"] == 1 and next(b for b in info["branches"] if b["id"] == 991)["count"] == 2
    r = env.post(f"{APP}/admin/profile-update", headers=H(ADM_TG),
                 json={"scope": "branch", "branch_id": 991})
    assert r.status_code == 200 and r.json()["data"]["total"] == 2
    for tg in (EMP_TG, MGR_TG):          # fon vazifasi (TestClient uni kutadi)
        assert "profupd_start" in buttons(_to(bot, tg)[-1]["markup"])
    assert not _to(bot, EMP2_TG)
    assert sql(env, "SELECT update_required FROM employee_profiles WHERE user_id=7707")[0][
        "update_required"] == 1
    assert env.post(f"{APP}/admin/profile-update", headers=H(ADM_TG),
                    json={"scope": "branch", "branch_id": 5555}).status_code == 404


# ======================= IT =======================
def test_it_rename_move_and_report(env, bot):
    _seed(env)
    r = env.post(f"{APP}/it/employees/7707/rename", headers=H(IT_TG), json={"name": "Ali <Valiyev>"})
    assert r.status_code == 200 and r.json()["data"]["changed"] is True
    assert sql(env, "SELECT full_name FROM users WHERE id=7707")[0]["full_name"] == "Ali <Valiyev>"
    assert "Ali &lt;Valiyev&gt;" in _to(bot, ADM_TG)[-1]["text"]       # IT/admin ga xabar
    assert "Ali &lt;Valiyev&gt;" in _to(bot, EMP_TG)[-1]["text"]
    assert env.post(f"{APP}/it/employees/7707/rename", headers=H(IT_TG),
                    json={"name": "A"}).status_code == 422
    assert env.post(f"{APP}/it/employees/7707/branch", headers=H(IT_TG),
                    json={"branch_id": 992}).status_code == 200
    rep = env.get(f"{APP}/it", headers=H(IT_TG)).json()["data"]
    assert rep["current"]["counts"]["name_changed"] == 1
    assert rep["current"]["counts"]["transferred"] == 1
    names = env.get(f"{APP}/it/name-changes", headers=H(IT_TG)).json()["data"]
    assert names[0]["new"] == "Ali <Valiyev>"
    sql(env, "UPDATE employee_profiles SET branch_id=NULL WHERE user_id=7711")
    nob = env.get(f"{APP}/it/employees?branch_id=0", headers=H(IT_TG)).json()["data"]
    assert [e["user_id"] for e in nob] == [7711]


# ======================= TEXNIK =======================
def test_tech_accept_once_finish_and_rate(env, bot):
    _seed(env)
    sql(env, "INSERT INTO tech_tasks (id,branch_id,manager_user_id,details,status,category) "
             "VALUES (31,991,7708,'Konditsioner ishlamayapti','assigned','⚡ Elektr')")
    new = env.get(f"{APP}/tech/tasks?bucket=new", headers=H(TECH_TG)).json()["data"]
    assert [t["id"] for t in new] == [31]
    r = env.post(f"{APP}/tech/tasks/31/accept", headers=H(TECH_TG))
    assert r.status_code == 200 and r.json()["data"]["status"] == "accepted"
    assert env.post(f"{APP}/tech/tasks/31/accept", headers=H(TECH2_TG)).status_code == 409
    assert env.get(f"{APP}/tech/tasks/31", headers=H(TECH2_TG)).status_code == 404
    assert any("qabul qildi" in (m["text"] or "") for m in _to(bot, MGR_TG))
    assert env.post(f"{APP}/tech/tasks/31/finish", headers=H(TECH_TG),
                    json={}).status_code == 409                      # hali boshlanmagan
    assert env.post(f"{APP}/tech/tasks/31/start", headers=H(TECH_TG)).status_code == 200
    r = env.post(f"{APP}/tech/tasks/31/finish", headers=H(TECH_TG), json={"cost": "150 000"})
    assert r.status_code == 200 and r.json()["data"]["cost"] == 150000
    assert "ttrate:31:5" in buttons(_to(bot, MGR_TG)[-1]["markup"])
    assert "Texnik ish xarajati" in _to(bot, ACC_TG)[-1]["text"]

    # Baho: faqat so'rovchi rahbar (yoki admin); texnik o'zi baholay olmaydi
    assert env.post(f"{APP}/tech/tasks/31/rate", headers=H(TECH_TG),
                    json={"stars": 5}).status_code == 403
    assert env.post(f"{APP}/tech/tasks/31/rate", headers=H(MGR_TG),
                    json={"stars": 9}).status_code == 422
    r = env.post(f"{APP}/tech/tasks/31/rate", headers=H(MGR_TG),
                 json={"stars": 4, "review": "Tez <bo'ldi>"})
    assert r.status_code == 200
    assert env.post(f"{APP}/tech/tasks/31/rate", headers=H(ADM_TG),
                    json={"stars": 1}).status_code == 409
    assert "Tez &lt;bo'ldi&gt;" in _to(bot, HR_TG)[-1]["text"]
    # Texnik bahoni ko'rmaydi, admin ko'radi
    own = env.get(f"{APP}/tech/tasks/31", headers=H(TECH_TG)).json()["data"]
    assert "rating" not in own and own["status_label"] == "✅ Bajarildi"
    adm = env.get(f"{APP}/tech/tasks/31", headers=H(ADM_TG)).json()["data"]
    assert adm["rating"] == 4
    home = env.get(f"{APP}/tech", headers=H(TECH_TG)).json()["data"]
    assert home["counts"]["done"] == 1


def test_bot_tech_accept_uses_shared_service(env, bot):
    """Bot tugmasi ham servis orqali: Mini App'da olingan topshiriqni botda olib bo'lmaydi."""
    from handlers import tech
    _seed(env)
    sql(env, "INSERT INTO tech_tasks (id,branch_id,manager_user_id,status) "
            "VALUES (32,991,7708,'assigned')")
    assert env.post(f"{APP}/tech/tasks/32/start", headers=H(TECH_TG)).status_code == 200
    call = FakeCall(TECH2_TG, "ttaccept:32")
    env.portal.call(lambda: tech.tech_task_accept(call, bot))
    assert call.alerts and "allaqachon" in call.alerts[-1]
    assert sql(env, "SELECT tech_user_id FROM tech_tasks WHERE id=32")[0]["tech_user_id"] == 7706
