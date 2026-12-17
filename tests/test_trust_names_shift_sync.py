"""📊 Ishonch xabari statistikasi (ID o'rniga «Familiya I. — Filial f.») va
🕒 smena vaqti o'zgarganda shu smenadagi xodimlar ish vaqtining yangilanishi."""
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from conftest import run, sql
from test_hr_flows import FakeCall, FakeMessage
from test_miniapp_api import H

APP = "/api/v1/app"
HR_TG = 890001
ACTOR = {"tg_id": HR_TG, "name": "HR"}
DAY = "☀️ Kunduzgi smena"
NIGHT = "🌙 Kechki smena"
DOUBLE = "🔄 Qo'sh smenali"


def _ctx(tg):
    return FSMContext(storage=MemoryStorage(), key=StorageKey(bot_id=1, chat_id=tg, user_id=tg))


# ======================= 📊 ISHONCH STATISTIKASI =======================
def test_short_name_and_branch_helpers():
    from utils import branch_short, person_label, short_fio
    assert short_fio("Мусаев Собиржон") == "Мусаев С."
    assert short_fio("Valiyeva Malika Akmalovna") == "Valiyeva M."
    assert short_fio("Anvar") == "Anvar" and short_fio(None) == ""
    assert branch_short("Chilonzor filiali") == "Chilonzor f."
    assert branch_short("Eski shahar №1 filiali") == "Eski shahar №1 f."
    assert branch_short("Филиал Чиланзар") == "Чиланзар ф."
    assert branch_short("Bosh ofis") == "Bosh ofis"
    assert person_label("Мусаев Собиржон", "Chilonzor filiali") == "Мусаев С. — Chilonzor f."
    assert person_label(None, None, fallback="ID 5") == "ID 5"
    assert "<" not in person_label("<b>Ali</b> Valiyev", "Yangi <i> filiali")


def test_trust_stats_show_names_and_branches_not_ids(env):
    from database import queries as q
    from handlers import hr
    sql(env, "INSERT INTO branches (id,name) VALUES (61,'Chilonzor filiali'),(62,'Bosh ofis')")
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8901,?,'HR Xodim','hr')", (HR_TG,))
    # Rahbar — filial users.branch_id da; xodim — filial faqat profilida
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES "
             "(8902,5482345219,'Мусаев Собиржон','manager',61),"
             "(8903,7121512838,'Valiyeva Malika Akmalovna','pharmacist',NULL),"
             "(8904,1355321865,'Karimov Jasur','manager',62)")
    sql(env, "INSERT INTO employee_profiles (user_id,branch_id) VALUES (8903,61)")
    nid = run(env, q.create_trust_notice, "📎 Media xabar", "rol: manager", 8901, "HR Xodim")
    # Yuborishda ism yozilmagan (None) — statistikada baribir ism chiqishi kerak
    for tg in (5482345219, 7121512838, 1355321865, 999000777):
        run(env, q.add_trust_notice_read, nid, tg, 1, None)
    run(env, q.mark_trust_notice_seen, nid, 5482345219)

    call = FakeCall(HR_TG, f"trustst:{nid}")
    run(env, hr.trust_stats_detail, call)
    text = "\n".join(a["text"] for a in call.message.answers)
    assert "Мусаев С. — Chilonzor f." in text
    assert "Valiyeva M. — Chilonzor f." in text      # filial xodim profilidan
    assert "Karimov J. — Bosh ofis" in text
    # Botda umuman yo'q odam — faqat shundagina ID
    assert "ID 999000777" in text
    for tg in (5482345219, 7121512838, 1355321865):
        assert f"ID {tg}" not in text
    seen_part, unseen_part = text.split("Hali ko'rmaganlar")
    assert "Мусаев С." in seen_part and "Мусаев С." not in unseen_part


def test_trust_stats_long_list_is_split_under_telegram_limit(env):
    from database import queries as q
    from handlers import hr
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8901,?,'HR Xodim','hr')", (HR_TG,))
    nid = run(env, q.create_trust_notice, "Xabar", "hammaga", 8901, "HR Xodim")
    for i in range(200):
        tg = 70000000 + i
        sql(env, "INSERT INTO users (tg_id,full_name,role) VALUES (?,?,'pharmacist')",
            (tg, f"Familiyaso'zuzun{i} Ismuzunroq{i}"))
        run(env, q.add_trust_notice_read, nid, tg, 1, None)
    call = FakeCall(HR_TG, f"trustst:{nid}")
    run(env, hr.trust_stats_detail, call)
    msgs = [a["text"] for a in call.message.answers]
    assert len(msgs) > 1 and all(len(m) < 4096 for m in msgs)
    joined = "\n".join(msgs)
    assert "200. Familiyaso'zuzun199 I." in joined     # hech kim tushib qolmaydi


# ======================= 🕒 SMENA VAQTI → XODIMLAR =======================
def _seed_profiles(env):
    rows = [
        (8911, f"{DAY} · 08:00 - 17:00", None),       # kunduzgi
        (8912, "☀️ Дневная смена · 8-17", None),       # ruscha nom, qisqa yozuv
        (8913, f"{NIGHT} · 14:00 - 00:00", None),     # kechki
        (8914, f"{DOUBLE} · 08:00 - 17:00", None),    # qo'sh smena — o'zgarmaydi
        (8915, "08:00 - 17:00", None),                 # smenasiz — noaniq (qo'shda ham bor)
        (8916, "14:00 - 00:00", None),                 # smenasiz — noaniq
        (8917, "08:00 - 17:00", DAY),                  # smena alohida ustunda
        (8918, "Smenali", None),                       # erkin matn — tegilmaydi
    ]
    for uid, wh, shift in rows:
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,'pharmacist')",
            (uid, 600000 + uid, f"Xodim {uid}"))
        sql(env, "INSERT INTO employee_profiles (user_id,work_hours,shift) VALUES (?,?,?)",
            (uid, wh, shift))
    sql(env, "INSERT INTO staff_regs (user_id,full_name,work_hours,status) VALUES "
             "(8911,'Yangi',?,'new'),(8912,'Eski',?,'approved')",
        (f"{DAY} · 08:00 - 17:00", f"{DAY} · 08:00 - 17:00"))


def _hours(env):
    return {r["user_id"]: r["work_hours"]
            for r in sql(env, "SELECT user_id, work_hours FROM employee_profiles")}


def test_shift_hours_change_updates_employees_of_that_shift(env):
    from services import form_config as fc
    _seed_profiles(env)
    shifts = fc.staff_shifts()
    shifts[0]["hours"] = ["12:00 - 21:00"]             # kunduzgi: 08-17 → 12-21
    res = run(env, fc.set_shifts, shifts, ACTOR)
    assert res["updated"] == 3 and res["shifts"][0]["hours"] == ["12:00 - 21:00"]
    hrs = _hours(env)
    assert hrs[8911] == f"{DAY} · 12:00 - 21:00"
    assert hrs[8912] == f"{DAY} · 12:00 - 21:00"        # eski ruscha nom ham topildi
    assert hrs[8917] == "12:00 - 21:00"                 # smena ustuni bo'yicha
    assert hrs[8913] == f"{NIGHT} · 14:00 - 00:00"
    assert hrs[8914] == f"{DOUBLE} · 08:00 - 17:00"
    assert hrs[8915] == "08:00 - 17:00" and hrs[8918] == "Smenali"
    regs = {r["full_name"]: r["work_hours"] for r in sql(env, "SELECT full_name, work_hours FROM staff_regs")}
    assert regs == {"Yangi": f"{DAY} · 12:00 - 21:00", "Eski": f"{DAY} · 08:00 - 17:00"}

    # Nom o'zgarsa — yangi nom; o'zgarishsiz saqlash — hech kim yangilanmaydi
    shifts = fc.staff_shifts()
    shifts[1]["uz"] = "🌙 Tungi smena"
    assert run(env, fc.set_shifts, shifts, ACTOR)["updated"] == 1
    assert _hours(env)[8913] == "🌙 Tungi smena · 14:00 - 00:00"
    assert run(env, fc.set_shifts, fc.staff_shifts(), ACTOR)["updated"] == 0

    # Standartga qaytarish — xodimlar ham standart vaqtga qaytadi
    assert run(env, fc.reset_shifts, ACTOR) == 4
    hrs = _hours(env)
    assert hrs[8911] == f"{DAY} · 08:00 - 17:00" and hrs[8913] == f"{NIGHT} · 14:00 - 00:00"


def test_plain_hours_follow_when_unambiguous(env):
    from services import form_config as fc
    _seed_profiles(env)
    shifts = fc.staff_shifts()
    shifts[1]["hours"] = ["15:00 - 00:00"]             # kechki vaqt faqat kechki smenada bor
    shifts[2]["hours"] = ["08:00 - 17:00", "15:00 - 00:00"]
    assert run(env, fc.set_shifts, shifts, ACTOR)["updated"] == 2
    hrs = _hours(env)
    assert hrs[8913] == f"{NIGHT} · 15:00 - 00:00"
    assert hrs[8916] == "15:00 - 00:00"                 # smenasiz, lekin bir ma'noli
    assert hrs[8915] == "08:00 - 17:00"


def test_shift_sync_via_api_and_bot(env):
    from api.routers import miniapp
    from handlers import formcfg
    from services import form_config as fc
    miniapp._hits.clear()
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (8901,?,'HR Xodim','hr')", (HR_TG,))
    _seed_profiles(env)
    m = env.get(f"{APP}/form-config", headers=H(HR_TG)).json()["data"]
    shifts = m["shifts"]
    shifts[0]["hours"] = ["12:00 - 21:00"]
    r = env.put(f"{APP}/form-config/shifts", headers=H(HR_TG), json={"shifts": shifts})
    assert r.status_code == 200, r.json()
    assert r.json()["data"]["employees_updated"] == 3
    assert _hours(env)[8911] == f"{DAY} · 12:00 - 21:00"

    # Bot: «ish vaqtlari» → «9-18» → javobda nechta xodim yangilangani
    state = _ctx(HR_TG)
    run(env, formcfg.fc_shift_hours_edit, FakeCall(HR_TG, "fc:sh_h:day"), state)
    msg = FakeMessage(HR_TG, "9-18")
    run(env, formcfg.fc_text, msg, state)
    assert any("3 ta xodimning ish vaqti" in a["text"] for a in msg.answers)
    assert _hours(env)[8911] == f"{DAY} · 09:00 - 18:00"

    r = env.delete(f"{APP}/form-config/shifts", headers=H(HR_TG))
    assert r.status_code == 200 and r.json()["data"]["employees_updated"] == 3
    assert fc.shift_hours(DAY) == ["08:00 - 17:00"]
