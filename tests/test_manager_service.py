"""services/manager.py — rahbar amallari (bot va Mini App uchun umumiy)."""
import pytest

from conftest import run, sql
from test_hr_flows import FakeBot

from services import manager as svc

MGR_TG, OTHER_MGR_TG, EMP_TG, HR_TG = 870001, 870002, 870003, 870004


def _seed(env):
    for bid, name in ((971, "Rahbar filiali"), (972, "Boshqa filial")):
        sql(env, "INSERT INTO branches (id,name) VALUES (?,?)", (bid, name))
    # Rahbar: users.branch_id BO'SH, filial faqat profilda (fallback tekshiriladi)
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (8701, MGR_TG, "Rahbar Ali", "manager"))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id) VALUES (?,?,?,?)",
        (8701, "manager", "Filial rahbari", 971))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
        (8702, OTHER_MGR_TG, "Boshqa Rahbar", "manager", 972))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (8703, EMP_TG, "Xodim Vali", "pharmacist"))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,rest_day) "
             "VALUES (?,?,?,?,?)", (8703, "pharmacist", "Farmatsevt", 971, "Yakshanba"))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (8704, HR_TG, "HR Nodira", "hr"))
    from database import queries as q
    return {tg: run(env, q.get_user, tg) for tg in (MGR_TG, OTHER_MGR_TG, HR_TG)}


def _raises(env, coro_fn, code):
    with pytest.raises(svc.ActionError) as exc:
        env.portal.call(coro_fn)
    assert exc.value.code == code
    return exc.value


def test_dayoff_request_branch_rule_and_single_decision(env):
    users = _seed(env)
    sql(env, "INSERT INTO dayoff_requests (id,user_id,branch_id,from_day,to_day) "
             "VALUES (?,?,?,?,?)", (5101, 8703, 971, "Yakshanba", "Juma"))
    bot = FakeBot()
    _raises(env, lambda: svc.decide_dayoff_request(
        bot, users[OTHER_MGR_TG], OTHER_MGR_TG, 5101, True), "forbidden")
    env.portal.call(lambda: svc.decide_dayoff_request(bot, users[MGR_TG], MGR_TG, 5101, True))
    assert sql(env, "SELECT status FROM dayoff_requests WHERE id=5101")[0]["status"] == "approved"
    assert sql(env, "SELECT rest_day FROM employee_profiles WHERE user_id=8703")[0][
        "rest_day"] == "Juma"
    assert any(m["chat_id"] == EMP_TG and "tasdiqlandi" in m["text"] for m in bot.sent)
    # Ikkinchi marta (masalan HR botda bosdi) — atomik, qayta o'tmaydi
    _raises(env, lambda: svc.decide_dayoff_request(bot, users[HR_TG], HR_TG, 5101, False),
            "handled")


def test_probation_arrival_once(env):
    users = _seed(env)
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (8705, 870005, "Yangi Nomzod", "candidate"))
    sql(env, "INSERT INTO probations (id,user_id,branch_id,full_name,position,start_date,"
             "end_date,status) VALUES (?,?,?,?,?,?,?,?)",
        (5201, 8705, 971, "Yangi Nomzod", "Farmatsevt", "2031-01-01", "2031-01-15",
         "awaiting"))
    bot = FakeBot()
    _raises(env, lambda: svc.decide_probation_arrival(
        bot, users[OTHER_MGR_TG], OTHER_MGR_TG, 5201, True), "forbidden")
    res = env.portal.call(lambda: svc.decide_probation_arrival(
        bot, users[MGR_TG], MGR_TG, 5201, True))
    assert res["role"] == "pharmacist"
    assert sql(env, "SELECT status FROM probations WHERE id=5201")[0]["status"] == "active"
    assert sql(env, "SELECT 1 FROM employee_profiles WHERE user_id=8705")
    assert any(m["chat_id"] == 870005 for m in bot.sent)       # xodimga xabar
    assert any(m["chat_id"] == HR_TG for m in bot.sent)        # HR ga xabar
    err = _raises(env, lambda: svc.decide_probation_arrival(
        bot, users[HR_TG], HR_TG, 5201, False), "handled")
    assert "allaqachon" in err.message


def test_vacancy_request_uses_profile_branch(env):
    users = _seed(env)
    bot = FakeBot()
    _raises(env, lambda: svc.create_vacancy_request(
        bot, users[MGR_TG], MGR_TG, "Rahbar Ali", {"position": "Farmatsevt",
                                                   "staff_count": "2", "gender": "x"}),
            "invalid")
    rid = env.portal.call(lambda: svc.create_vacancy_request(
        bot, users[MGR_TG], MGR_TG, "Rahbar Ali",
        {"position": "💊 Farmatsevt", "staff_count": "2", "gender": "female",
         "shift": "Ertalab", "experience": "1 yil"}))
    req = sql(env, "SELECT branch_id, kind, gender FROM manager_requests WHERE id=?", (rid,))[0]
    assert req == {"branch_id": 971, "kind": "vacancy", "gender": "female"}
    assert any(m["chat_id"] == HR_TG for m in bot.sent)
    notices = sql(env, "SELECT chat_id FROM request_notices WHERE kind='manager_request' "
                       "AND ref_id=?", (rid,))
    assert {n["chat_id"] for n in notices} >= {HR_TG}


def test_manager_fine_checks_branch_on_save(env):
    users = _seed(env)
    bot = FakeBot()
    _raises(env, lambda: svc.create_manager_fine(
        bot, users[OTHER_MGR_TG], OTHER_MGR_TG, 8703, "100000", "Kech qoldi"), "forbidden")
    _raises(env, lambda: svc.create_manager_fine(
        bot, users[MGR_TG], MGR_TG, 8703, "yuz ming", "Kech qoldi"), "invalid")
    fid = env.portal.call(lambda: svc.create_manager_fine(
        bot, users[MGR_TG], MGR_TG, 8703, "150 000", "Kech qoldi"))
    fine = sql(env, "SELECT amount, source, branch_id FROM fines WHERE id=?", (fid,))[0]
    assert fine == {"amount": "150 000 so'm", "source": "manager", "branch_id": 971}
    assert any(m["chat_id"] == EMP_TG for m in bot.sent)


def test_plan_toggle_and_confirm_with_mismatch(env):
    from database import queries as q
    users = _seed(env)
    plan_id = run(env, q.create_dayoff_plan, 971, "2031-03-02", "Yakshanba")
    run(env, q.add_dayoff_plan_item, plan_id, 8703, "Xodim Vali", "Farmatsevt", "off")
    item = run(env, q.list_dayoff_plan_items, plan_id)[0]
    bot = FakeBot()
    _raises(env, lambda: svc.toggle_plan_item(users[OTHER_MGR_TG], OTHER_MGR_TG, item["id"]),
            "forbidden")
    new_status, _plan = env.portal.call(
        lambda: svc.toggle_plan_item(users[MGR_TG], MGR_TG, item["id"]))
    assert new_status == "work"  # yakshanba dam kuni, lekin «keladi» — jadvaldan farq
    res = env.portal.call(lambda: svc.confirm_plan(bot, users[MGR_TG], MGR_TG, plan_id))
    assert res["confirmed"] is False and len(res["mismatches"]) == 1
    res = env.portal.call(lambda: svc.confirm_plan(bot, users[MGR_TG], MGR_TG, plan_id,
                                                   force=True))
    assert res["confirmed"] is True
    assert run(env, q.get_dayoff_plan, plan_id)["status"] == "confirmed"
