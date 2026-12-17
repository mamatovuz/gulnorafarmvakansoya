"""⚙️ Xodim eslatma sozlamalari (Verifiks ±5 daqiqa / ish vaqti xabari),
IT «✅ Ishga olindi / bo'shatildi» ro'yxati va direktorning admin funksiyalari.

Har biri bot + Mini App API orqali tekshiriladi."""
from datetime import datetime

from conftest import run, sql
from test_hr_flows import FakeCall, FakeMessage, buttons
from test_miniapp_api import H

APP = "/api/v1/app"
IT_TG, ADM_TG, DIR_TG, HR_TG = 880001, 880002, 880003, 880004
EMP_TG, EMP2_TG, CAND_TG = 880005, 880006, 880007


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.sent.append({"chat_id": chat_id, "text": text, "markup": reply_markup})


class FakeState:
    async def clear(self):
        return None


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (881,'Markaz')")
    for uid, tg, name, role, bid in (
            (8801, IT_TG, "IT Xodim", "it", None), (8802, ADM_TG, "Admin", "admin", None),
            (8803, DIR_TG, "Direktor", "director", 881), (8804, HR_TG, "HR Xodim", "hr", None),
            (8805, EMP_TG, "Ali Valiyev", "pharmacist", 881),
            (8806, EMP2_TG, "Vali Aliyev", "pharmacist", 881),
            (8807, CAND_TG, "Nomzod", "candidate", None)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
            (uid, tg, name, role, bid))
    for uid, pos in ((8805, "Farmatsevt"), (8806, "Kassir"), (8802, "Administrator")):
        sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,work_hours) "
                 "VALUES (?,?,?,?,?)", (uid, "pharmacist", pos, 881, "09:00 - 18:00"))


def _msg_for(bot, tg):
    return [m["text"] for m in bot.sent if m["chat_id"] == tg]


def _texts(markup):
    return [b.text for row in markup.keyboard for b in row]


def _edit_capture(call):
    edits = []

    async def edit_text(text, reply_markup=None, **kw):
        edits.append({"text": text, "markup": reply_markup})
    call.message.edit_text = edit_text
    return edits


# ======================= ⚙️ ESLATMA SOZLAMALARI =======================
def test_reminder_settings_api_and_loop(env, monkeypatch):
    from api.routers import miniapp
    from services import reminders
    miniapp._hits.clear()
    _seed(env)
    # Standart — ikkalasi yoqilgan
    assert env.get(f"{APP}/employee/reminders", headers=H(EMP_TG)).json()["data"] == \
        {"verifix": True, "work": True}
    r = env.put(f"{APP}/employee/reminders", headers=H(EMP2_TG), json={"verifix": False})
    assert r.status_code == 200 and r.json()["data"] == {"verifix": False, "work": True}
    assert env.get(f"{APP}/employee/reminders", headers=H(CAND_TG)).status_code == 403

    def tick(hh, mm):
        monkeypatch.setattr(reminders, "now_tk", lambda: datetime(2026, 12, 17, hh, mm))
        bot = FakeBot()
        env.portal.call(reminders._run_attendance_reminders, bot)
        return bot

    # 08:56 — Verifiks «5 daqiqa qoldi»: faqat yoqib qo'ygan xodimga
    bot = tick(8, 56)
    assert any("Verifiks" in t for t in _msg_for(bot, EMP_TG))
    assert _msg_for(bot, EMP2_TG) == []
    # 09:00 — «Ish vaqtingiz boshlandi» ikkalasiga (ish vaqti xabari yoqilgan)
    bot = tick(9, 0)
    assert any("boshlandi" in t for t in _msg_for(bot, EMP_TG))
    assert any("boshlandi" in t for t in _msg_for(bot, EMP2_TG))
    # Ikkinchi xodim ish vaqti xabarini ham o'chiradi → 18:00 da hech narsa kelmaydi
    assert env.put(f"{APP}/employee/reminders", headers=H(EMP2_TG),
                   json={"work": False}).json()["data"] == {"verifix": False, "work": False}
    bot = tick(18, 0)
    assert any("tugadi" in t for t in _msg_for(bot, EMP_TG))
    assert _msg_for(bot, EMP2_TG) == []
    # Qayta yoqsa — yana keladi (18:06 · Verifiks «chiqish qildingizmi?»)
    env.put(f"{APP}/employee/reminders", headers=H(EMP2_TG), json={"verifix": True})
    bot = tick(18, 6)
    assert any("Verifiks" in t for t in _msg_for(bot, EMP2_TG))


def test_reminder_settings_bot_toggle(env):
    import keyboards as kb
    from database import queries as q
    from handlers import common
    _seed(env)
    # Tugma xodim menyusida bor, nomzodda yo'q; admin «⚙️ Sozlamalar» bilan to'qnashmaydi
    assert "⚙️ Mening sozlamalarim" in _texts(kb.main_menu("pharmacist"))
    assert "⚙️ Мои настройки" in _texts(kb.main_menu("pharmacist", lang="ru"))
    assert "⚙️ Mening sozlamalarim" not in _texts(kb.main_menu("candidate", True))
    assert "⚙️ Mening sozlamalarim" in kb.MENU_ESCAPE_BUTTONS
    assert "⚙️ Mening sozlamalarim" not in _texts(kb.admin_menu())

    msg = FakeMessage(EMP_TG, "⚙️ Mening sozlamalarim")
    run(env, common.reminder_settings, msg, FakeState())
    assert "Verifiks" in msg.answers[-1]["text"]
    assert buttons(msg.answers[-1]["markup"]) == ["remset:verifix", "remset:work"]

    call = FakeCall(EMP_TG, "remset:verifix")
    edits = _edit_capture(call)
    run(env, common.reminder_toggle, call)
    assert run(env, q.get_reminder_prefs, EMP_TG) == {"verifix": False, "work": True}
    assert call.alerts[-1] == "🔕 O'chirildi" and "o'chirilgan" in edits[-1]["text"]
    run(env, common.reminder_toggle, call)
    assert run(env, q.get_reminder_prefs, EMP_TG)["verifix"] is True
    # Nomzod — ruxsat yo'q
    cand = FakeCall(CAND_TG, "remset:work")
    run(env, common.reminder_toggle, cand)
    assert cand.alerts[-1] == "⛔"


# ======================= 🖥 IT: ✅ ISHGA OLINDI / BO'SHATILDI =======================
def _events(env):
    from database import queries as q
    run(env, q.add_hr_event, "hired", 8805, "Ali Valiyev", None, None, 881, "HR qabul qildi")
    run(env, q.add_hr_event, "left", 8806, "Vali Aliyev", None, None, 881, "O'z xohishi")
    run(env, q.add_hr_event, "transferred", 8805, "Ali Valiyev", "Markaz", "Chilonzor", 881)
    ids = [r["id"] for r in sql(env, "SELECT id FROM hr_events ORDER BY id")]
    return ids[0], ids[1]


def test_it_events_checklist_api(env):
    from api.routers import miniapp
    miniapp._hits.clear()
    _seed(env)
    hired_id, left_id = _events(env)
    assert env.get(f"{APP}/it/events", headers=H(EMP_TG)).status_code == 403
    d = env.get(f"{APP}/it/events", headers=H(IT_TG)).json()["data"]
    assert d["counts"] == {"pending": 2, "done": 0, "pending_hired": 1, "pending_left": 1}
    assert {e["type"] for e in d["items"]} == {"hired", "left"}          # transferred kirmaydi
    card = next(e for e in d["items"] if e["id"] == hired_id)
    assert card["full_name"] == "Ali Valiyev" and card["branch"] == "Markaz" and not card["done"]
    assert card["position"] == "Farmatsevt"

    r = env.post(f"{APP}/it/events/{hired_id}/done", headers=H(IT_TG))
    assert r.status_code == 200 and r.json()["data"]["done"] is True
    assert r.json()["data"]["done_by"] == "IT Xodim"
    assert env.post(f"{APP}/it/events/{hired_id}/done", headers=H(IT_TG)).status_code == 409
    assert env.post(f"{APP}/it/events/{hired_id}/done", headers=H(EMP_TG)).status_code == 403
    assert env.post(f"{APP}/it/events/999999/done", headers=H(IT_TG)).status_code == 404
    d = env.get(f"{APP}/it/events?status=done", headers=H(ADM_TG)).json()["data"]
    assert [e["id"] for e in d["items"]] == [hired_id] and d["counts"]["pending"] == 1
    # ↩️ qaytarish
    assert env.post(f"{APP}/it/events/{hired_id}/undo", headers=H(IT_TG)).status_code == 200
    assert env.post(f"{APP}/it/events/{hired_id}/undo", headers=H(IT_TG)).status_code == 409
    # Bosh sahifa «bugun nima qilish kerak» — IT uchun kutayotganlar soni
    badges = env.get(f"{APP}/badges", headers=H(IT_TG)).json()["data"]
    assert badges["it"]["items"] == [{"key": "it_events", "count": 2, "href": "#/it/events"}]


def test_it_events_notify_and_bot_buttons(env):
    from database import queries as q
    from handlers import it as it_h
    from services import it_panel
    _seed(env)
    hired_id, _ = _events(env)
    bot = FakeBot()
    assert run(env, it_panel.notify_new_events, bot) == 2
    to_it = [m for m in bot.sent if m["chat_id"] == IT_TG]
    assert len(to_it) == 2 and len(bot.sent) == 2       # IT bor — admin bezovta qilinmaydi
    assert f"itev:done:{hired_id}" in buttons(to_it[0]["markup"])
    assert "⏳" in to_it[0]["text"]
    assert run(env, it_panel.notify_new_events, bot) == 0                    # bir marta

    call = FakeCall(IT_TG, f"itev:done:{hired_id}")
    edits = _edit_capture(call)
    run(env, it_h.it_event_action, call)
    assert "✅ <b>Bajarildi</b>" in edits[-1]["text"]
    assert f"itev:undo:{hired_id}" in buttons(edits[-1]["markup"])
    # Boshqa IT xodim ham bosib ulgurgan bo'lsa — xato emas, ogohlantirish
    run(env, it_h.it_event_action, call)
    assert "Allaqachon" in call.alerts[-1]
    # Oddiy xodim bosolmaydi
    emp = FakeCall(EMP_TG, f"itev:undo:{hired_id}")
    run(env, it_h.it_event_action, emp)
    assert emp.alerts[-1].startswith("⛔")
    # IT xodim yo'q bo'lsa — xabar adminlarga ketadi
    sql(env, "UPDATE users SET role='employee' WHERE tg_id=?", (IT_TG,))
    run(env, q.add_hr_event, "hired", 8805, "Yangi")
    bot2 = FakeBot()
    run(env, it_panel.notify_new_events, bot2)
    got = {m["chat_id"] for m in bot2.sent}
    assert ADM_TG in got and IT_TG not in got           # adminlar (bosh admin ham)


# ======================= 👔 DIREKTOR = ADMIN FUNKSIYALARI =======================
def test_director_has_admin_functions_in_app(env, monkeypatch):
    from api.routers import miniapp
    from test_miniapp_api import UploadBot
    b = UploadBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()
    _seed(env)
    assert env.get(f"{APP}/admin", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/admin/branches", headers=H(DIR_TG)).status_code == 200
    assert env.post(f"{APP}/admin/branches/881/dayoff-report", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/admin/profile-update", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/admin/profile-update/tracker", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/admin/ai", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/form-config", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/hr/employees", headers=H(DIR_TG)).status_code == 200
    assert env.get(f"{APP}/hr/employee-options", headers=H(DIR_TG)).status_code == 200
    r = env.post(f"{APP}/hr/employees/8805/status", headers=H(DIR_TG), json={"status": "trial"})
    assert r.status_code == 200, r.json()
    assert env.post(f"{APP}/hr/employees/8805/salary", headers=H(DIR_TG),
                    json={"value": "4 000 000"}).status_code == 200
    # Administrator ma'lumotini faqat admin o'zgartiradi
    assert env.post(f"{APP}/hr/employees/8802/status", headers=H(DIR_TG),
                    json={"status": "trial"}).status_code == 403
    # HR paneli — direktorga emas; bosh sahifada alohida admin plitkasi yo'q
    # (admin funksiyalari «📈 Direktor panel» ichida)
    assert env.get(f"{APP}/hr", headers=H(DIR_TG)).status_code == 403
    me = env.get(f"{APP}/me", headers=H(DIR_TG)).json()["data"]
    assert "director" in me["sections"] and "admin" not in me["sections"]
    # Oddiy xodim va HR — admin bo'limiga hamon kira olmaydi
    for path in ("/admin", "/hr/employees", "/admin/branches", "/form-config"):
        assert env.get(f"{APP}{path}", headers=H(EMP_TG)).status_code == 403, path
    assert env.get(f"{APP}/admin", headers=H(HR_TG)).status_code == 403


def test_director_has_admin_panel_in_bot(env):
    import keyboards as kb
    from handlers import admin as adm, empmanage, hr, positions
    _seed(env)
    assert "👑 Admin panel" in _texts(kb.main_menu("director"))
    assert "👑 Admin panel" in _texts(kb.director_menu())
    assert run(env, adm.is_admin, DIR_TG) and run(env, adm.is_admin, ADM_TG)
    assert not run(env, adm.is_admin, HR_TG)
    assert run(env, hr.is_staff, DIR_TG)                 # 📢 Xabarnoma, 🚫 Ishdan bo'shatish
    assert run(env, positions._can_manage, DIR_TG)        # 🏷 Lavozimlar
    assert run(env, empmanage._is_admin, DIR_TG)          # 🛠 Ma'lumotlarni o'zgartirish
    msg = FakeMessage(DIR_TG, "👑 Admin panel")
    run(env, adm.admin_panel, msg)
    assert "Administrator paneli" in msg.answers[-1]["text"]
    assert "📊 Statistika" in _texts(msg.answers[-1]["markup"])
    # Oddiy xodim — ruxsat yo'q
    emp = FakeMessage(EMP_TG, "👑 Admin panel")
    run(env, adm.admin_panel, emp)
    assert "huquqi yo'q" in emp.answers[-1]["text"]
    # Admin o'chirish tugmasi endi tekshiruvsiz ishlamaydi
    call = FakeCall(EMP_TG, f"adm_del:{ADM_TG}")
    run(env, adm.adm_del, call)
    assert call.alerts[-1] == "⛔"
    assert sql(env, "SELECT role FROM users WHERE tg_id=?", (ADM_TG,))[0]["role"] == "admin"
