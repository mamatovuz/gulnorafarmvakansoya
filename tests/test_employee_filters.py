"""🔎 Mini App xodim qidiruvi filtrlari — botdagi «🔍 Xodim qidirish» kabi:
matn, filial (yoki filialsizlar), lavozim + maqom, forma, diplom. HR, direktor
va moliya ro'yxatlarida bir xil ishlaydi."""
import pytest

from conftest import sql
from test_miniapp_api import H

APP = "/api/v1/app"
HR_TG, DIR_TG, ACC_TG, EMP_TG = 870001, 870002, 870003, 870004


@pytest.fixture
def seeded(env):
    from api.routers import miniapp
    miniapp._hits.clear()
    sql(env, "INSERT INTO branches (id,name) VALUES (51,'Chilonzor filiali'),(52,'Asaka filiali')")
    for uid, tg, name, role in ((8701, HR_TG, "HR Xodim", "hr"), (8702, DIR_TG, "Direktor", "director"),
                                (8703, ACC_TG, "Moliya", "accountant"), (8704, EMP_TG, "Oddiy", "pharmacist")):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)", (uid, tg, name, role))
    people = [
        # id, ism, rol, filial, maqom, forma, ma'lumoti
        (8711, "Aliyev Anvar", "pharmacist", 51, "regular", "yes", "🎓 Oliy ma'lumotli farmatsevt"),
        (8712, "Botirova Malika", "pharmacist", 51, "trial", "no", "❌ Diplom yo'q"),
        (8713, "Karimov Jasur", "manager", 51, "regular", "unknown", None),
        (8714, "Sobirova Dilnoza", "pharmacist", 52, "learner", "no", "📗 Umumiy o'rta ta'lim"),
        (8715, "Toshev Bek", "tech", None, "regular", "yes", "📘 O'rta maxsus farmatsevt"),
    ]
    for uid, name, role, br, status, uniform, edu in people:
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,phone) VALUES (?,?,?,?,?)",
            (uid, 600000 + uid, name, role, f"+99890{uid}"))
        sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,emp_status,"
                 "uniform_status,education) VALUES (?,?,?,?,?,?,?)",
            (uid, role, "Farmatsevt" if role == "pharmacist" else role, br, status, uniform, edu))
    return env


def _ids(r):
    assert r.status_code == 200, r.json()
    return {e["user_id"] for e in r.json()["data"]}


def test_hr_filters_match_bot_search_and_more(seeded):
    env = seeded
    get = lambda **p: env.get(f"{APP}/hr/employees", headers=H(HR_TG), params=p)  # noqa: E731
    assert _ids(get()) >= {8711, 8712, 8713, 8714, 8715}
    # Botdagi kabi: filial, lavozim, matn (ism / telefon)
    assert _ids(get(branch_id=51)) == {8711, 8712, 8713}
    assert _ids(get(role="manager")) == {8713}
    assert _ids(get(q="malika")) == {8712}
    assert _ids(get(q="+99890871")) >= {8711, 8715}
    # Filiali yo'qlar
    assert _ids(get(branch_id=0)) == {8715}
    # Maqom, forma, diplom
    assert _ids(get(status="trial")) == {8712}
    assert _ids(get(status="learner")) == {8714}
    assert _ids(get(uniform="no")) == {8712, 8714}
    assert _ids(get(uniform="unknown")) == {8713}
    assert _ids(get(diploma="no")) == {8712, 8714}           # «Umumiy o'rta» ham diplomsiz
    assert _ids(get(diploma="yes")) == {8711, 8715}
    assert _ids(get(diploma="unknown")) == {8713}
    # Filtrlar birga ishlaydi
    assert _ids(get(branch_id=51, role="pharmacist", uniform="no")) == {8712}
    assert _ids(get(branch_id=52, status="regular")) == set()
    # Noma'lum qiymat — 422
    r = get(role="boss")
    assert r.status_code == 422 and "lavozim" in r.json()["error"]["message"]
    assert get(uniform="maybe").status_code == 422


def test_director_and_finance_lists_use_same_filters(seeded):
    env = seeded
    r = env.get(f"{APP}/director/employees", headers=H(DIR_TG),
                params={"branch_id": 51, "diploma": "no"})
    assert _ids(r) == {8712}
    r = env.get(f"{APP}/finance/employees", headers=H(ACC_TG),
                params={"role": "pharmacist", "status": "learner"})
    assert _ids(r) == {8714}
    r = env.get(f"{APP}/finance/employees", headers=H(ACC_TG), params={"branch_id": 0})
    assert _ids(r) == {8715}


def test_filter_options_and_access(seeded):
    env = seeded
    for tg in (HR_TG, DIR_TG, ACC_TG):
        r = env.get(f"{APP}/employee-filters", headers=H(tg))
        assert r.status_code == 200, (tg, r.json())
        d = r.json()["data"]
        assert {"roles", "statuses", "uniforms", "diplomas", "branches"} <= set(d)
        assert any(x["value"] == "manager" for x in d["roles"])
        assert any(x["value"] == "tech" for x in d["roles"])
        assert [x["value"] for x in d["uniforms"]] == ["yes", "no", "unknown"]
        assert {b["name"] for b in d["branches"]} >= {"Chilonzor filiali", "Asaka filiali"}
    assert env.get(f"{APP}/employee-filters", headers=H(EMP_TG)).status_code == 403
    assert env.get(f"{APP}/hr/employees", headers=H(EMP_TG)).status_code == 403
