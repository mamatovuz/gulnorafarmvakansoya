"""📊 Direktor analitikasi: shu oy ⇄ o'tgan oy, tendensiya, voronka, filiallar holati,
jarimalar, xulosalar; filialga biriktirilgan direktor faqat o'z filialini ko'radi; AI ishlatilmaydi."""
from conftest import sql
from test_miniapp_api import H

APP = "/api/v1/app"
DIR_TG, DIR2_TG, EMP_TG = 840001, 840002, 840003
NOW = "datetime('now','+5 hours')"
PREV = "datetime('now','+5 hours','start of month','-10 days')"


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (941,'Chilonzor'),(942,'Yunusobod'),(943,'Bo''sh filial')")
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8401,?,'Direktor','director')", (DIR_TG,))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (8402,?,'Filial direktori','director',942)",
        (DIR2_TG,))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8403,?,'Xodim','employee')", (EMP_TG,))
    uid = 8500
    for bid, n in ((941, 5), (942, 3)):
        for _ in range(n):
            uid += 1
            sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,'employee')", (uid, uid * 10, f"X{uid}"))
            sql(env, "INSERT INTO employee_profiles (user_id,branch_id,role,emp_status) VALUES (?,?,?,?)",
                (uid, bid, "employee", "trial" if uid == 8501 else "regular"))
    # Ishga olinganlar: shu oy 941:2, 942:1; o'tgan oy 941:1
    for bid, when in ((941, NOW), (941, NOW), (942, NOW), (941, PREV)):
        sql(env, f"INSERT INTO hr_events (event_type,user_id,branch_id,created_at) VALUES ('hired',1,?,{when})", (bid,))
    # Ketganlar: shu oy 942 dan 3 kishi
    for i in range(3):
        sql(env, f"INSERT INTO dismissed_employees (user_id,full_name,branch_id,dismissed_at) VALUES (?,?,942,{NOW})",
            (9000 + i, f"K{i}"))
    # Arizalar
    sql(env, f"INSERT INTO applications (id,user_id,full_name,position,branch_id,status,created_at,handled_at) VALUES "
             f"(801,8403,'A','Farmatsevt',941,'accepted',{NOW},datetime('now','+5 hours','+2 days')),"
             f"(802,8403,'B','Farmatsevt',941,'rejected',{NOW},datetime('now','+5 hours','+1 days')),"
             f"(803,8403,'C','Kassir',942,'new',{NOW},NULL),"
             f"(804,8403,'D','Kassir',941,'new',{PREV},NULL),"
             f"(805,8403,'E','Farmatsevt',941,'new',{PREV},NULL)")
    sql(env, "INSERT INTO interviews (application_id,attendance) VALUES (801,'came'),(802,'absent')")
    # Jarimalar: shu oy 942 — 2 faol + 1 bekor; o'tgan oy 941 — 1
    sql(env, f"INSERT INTO fines (employee_user_id,branch_id,amount,status,cancelled,source,created_at) VALUES "
             f"(8506,942,'100 000 so''m','pending',0,'director',{NOW}),"
             f"(8507,942,'150 000 so''m','executed',0,'finance',{NOW}),"
             f"(8507,942,'999 000 so''m','cancelled',1,'finance',{NOW}),"
             f"(8502,941,'50 000 so''m','executed',0,'hr',{PREV})")
    sql(env, "INSERT INTO vacancies (id,title,branch_id,is_active,filled,created_at) VALUES "
             "(71,'Farmatsevt',942,1,0,datetime('now','+5 hours','-20 days')),(72,'Kassir',941,0,0,datetime('now'))")
    sql(env, "INSERT INTO probations (user_id,branch_id,status) VALUES (8501,941,'finished'),(8502,941,'active')")
    sql(env, f"INSERT INTO ai_interviews (application_id,status,score,evaluated_at) VALUES "
             f"(801,'evaluated',90,{NOW}),(802,'evaluated',60,{NOW}),(805,'evaluated',95,{PREV})")


def test_director_analytics_numbers_and_insights(env):
    _seed(env)
    assert env.get(f"{APP}/director/analytics", headers=H(EMP_TG)).status_code == 403
    r = env.get(f"{APP}/director/analytics?months=6", headers=H(DIR_TG))
    assert r.status_code == 200, r.json()
    d = r.json()["data"]
    k = d["kpis"]
    assert d["period"]["months"] == 6 and len(d["trend"]) == 6
    assert k["employees"]["value"] == 8 and k["employees"]["net"] == 0      # +3 −3
    assert (k["hired"]["value"], k["hired"]["prev"]) == (3, 1)
    assert k["left"]["value"] == 3 and k["turnover"]["value"] == 37.5
    cur_apps = sql(env, f"SELECT COUNT(*) AS n FROM applications WHERE substr(created_at,1,7)=substr({NOW},1,7)")[0]["n"]
    assert k["apps"]["value"] == cur_apps == 3
    assert k["fines"]["value"] == 250000 and k["fines"]["count"] == 2 and k["fines"]["prev"] == 50000
    assert k["vacancies"]["value"] == 1 and k["vacancies"]["oldest_days"] >= 19
    assert d["fines"]["cancelled"] == 1 and d["fines"]["by_source"] == {"director": 1, "finance": 1}
    f = d["funnel"]
    assert (f["apps"], f["reviewed"], f["interview"], f["came"], f["accepted"], f["rejected"]) == (5, 2, 2, 1, 1, 1)
    assert f["decision_days"] == 1.5 and f["conversion"] == 20.0
    br = {b["name"]: b for b in d["branches"]}
    assert br["Yunusobod"]["status"] == "bad" and "left" in br["Yunusobod"]["reasons"]
    assert br["Yunusobod"]["turnover"] == 50.0 and br["Chilonzor"]["employees"] == 5
    assert d["branches"][0]["name"] == "Yunusobod"                          # muammolisi tepada
    assert "Bo'sh filial" not in br                                         # harakatsiz filial yashiriladi
    assert d["people"]["trial"] == 1 and d["probation"]["finished"] == 1
    codes = [i["k"] for i in d["insights"]]
    assert "branch_bad" in codes and "turnover" in codes and "probation" in codes
    assert "old_vacancy" in codes and "all_good" not in codes
    assert d["insights"][0]["tone"] == "bad"
    assert {p["position"] for p in d["positions"]} == {"Farmatsevt", "Kassir"}
    assert d["ai"] == {"evaluated": 2, "strong": 1, "avg_score": 75}       # faqat shu oy
    # AI ishlatilmaydi — token sarfi yo'q
    assert sql(env, "SELECT COUNT(*) AS n FROM ai_usage")[0]["n"] == 0


def test_every_director_sees_same_data_as_admin(env):
    """Rol berishda filial tanlangan direktor ham, filialsiz direktor ham, admin ham
    «📈 Analitika» da bir xil raqamlarni ko'radi (avval filial direktori faqat o'z
    filialini ko'rardi — admin va yangi direktorda raqamlar har xil chiqardi)."""
    _seed(env)
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (8409,840009,'Admin','admin',941)")

    def get(tg):
        r = env.get(f"{APP}/director/analytics?months=3", headers=H(tg))
        assert r.status_code == 200, r.json()
        return r.json()["data"]

    plain, branch_dir, admin = get(DIR_TG), get(DIR2_TG), get(840009)
    assert branch_dir["scope"] is None
    assert plain == branch_dir == admin
    assert {b["name"] for b in branch_dir["branches"]} == {"Chilonzor", "Yunusobod"}
    assert branch_dir["kpis"]["employees"]["value"] == 8


def test_empty_database_is_calm(env):
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8401,?,'Direktor','director')", (DIR_TG,))
    d = env.get(f"{APP}/director/analytics?months=12", headers=H(DIR_TG)).json()["data"]
    assert len(d["trend"]) == 12 and d["kpis"]["employees"]["value"] == 0
    assert d["funnel"]["conversion"] is None and d["funnel"]["decision_days"] is None
    assert [i["k"] for i in d["insights"]] == ["all_good"]
