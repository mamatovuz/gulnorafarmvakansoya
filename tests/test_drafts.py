"""Anketa qoralamasi: «❌ Bekor qilish»dan keyin qolgan joyidan davom etish.

services/forms.py (qadamlar), services/drafts.py, handlers/candidate.py va
handlers/staffreg.py dagi integratsiya."""
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from conftest import run, sql
from test_hr_flows import FakeMessage, buttons

from services import forms

TG = 860001

FULL_APPLY = {
    "full_name": "Valiyeva Malika", "birth_date": "01.02.1999", "gender": "female",
    "city": "Andijon", "district": "Asaka", "address": "Navoiy ko'chasi 5",
    "branch": "Test filiali", "_branch_id": 914, "position": "💊 Farmatsevt",
    "position_extra": "📘 O'rta maxsus farmatsevt", "shift": "🌞 Ertalabgi smena",
    "education": "📘 O'rta maxsus farmatsevt", "exp_years": "🟢 3-5 yil",
    "prev_years": "🟡 1 yildan kam", "criminal": "❌ Yo'q", "marital": "💍 Turmush qurgan",
    "children": "❌ Yo'q", "prev_salary": "3 000 000", "computer_level": "✅ Ha",
    "languages": "o'zbek", "work_intent": "🟢 Uzoq muddat", "reason": "Yaqin",
    "phone": "+998901112233", "photo_file_id": "PHOTO",
}


def _ctx(tg=TG):
    return FSMContext(storage=MemoryStorage(),
                      key=StorageKey(bot_id=1, chat_id=tg, user_id=tg))


def _user(env, tg=TG, uid=8601, role="candidate"):
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (uid, tg, "Test", role))


# ======================= forms.next_step =======================
def test_next_step_apply_order_and_vacancy_skip():
    assert forms.next_step(forms.APPLY, {}) == "full_name"
    d = {"full_name": "A B C", "birth_date": "01.01.2000"}
    assert forms.next_step(forms.APPLY, d) == "gender"
    # Vakansiyadan kelganda filial + lavozim tayyor — position_extra ga o'tadi
    d = {k: FULL_APPLY[k] for k in ("full_name", "birth_date", "gender", "city",
                                     "district", "address", "branch", "_branch_id",
                                     "position")}
    assert forms.next_step(forms.APPLY, d) == "position_extra"
    # Rezyume ixtiyoriy: o'tkazib yuborilsa — tayyor
    assert forms.next_step(forms.APPLY, FULL_APPLY) == "resume"
    assert forms.next_step(forms.APPLY, {**FULL_APPLY, "_resume_done": True}) is None
    assert forms.progress(forms.APPLY, FULL_APPLY) == (23, 24)


def test_next_step_staff_extra_and_documents():
    base = {"full_name": "A", "birth_date": "01.01.1990", "phone": "+998901112233",
            "parent_phone": "+998901112234", "role": "pharmacist", "position": "Farmatsevt",
            "address": "x", "branch_name": "B", "shift": "s", "work_hours": "s · 08:00",
            "salary": "1", "rest_day": "Juma", "uniform_status": "yes",
            "education": "e", "since": "1-3 yil", "photo_file_id": "P"}
    assert forms.next_step(forms.STAFF, base) == "passport"
    # Rahbarga qo'shimcha savol bor
    assert forms.next_step(forms.STAFF, {**base, "role": "manager"}) == "extra"
    one = {**base, "passport_files": ["F1"]}
    assert forms.next_step(forms.STAFF, one) == "passport"  # 1 ta — «Tayyor» kutiladi
    assert forms.next_step(forms.STAFF, {**one, "_passport_done": True}) == "diploma"
    two = {**base, "passport_files": ["F1", "F2"]}
    assert forms.next_step(forms.STAFF, two) == "diploma"
    assert forms.next_step(forms.STAFF, {**two, "_diploma_done": True}) is None


def test_draft_payload_drops_transient_keys():
    out = forms.draft_payload({"a": 1, "_edit_key": "x", "files": ["a", 2], "obj": object()})
    assert out == {"a": 1, "files": ["a", 2]}


# ======================= Bot: nomzod anketasi =======================
def test_apply_cancel_keeps_answers_and_resume_asks_next(env):
    from handlers import candidate
    from database import queries as q
    _user(env)
    ctx = _ctx()

    async def prep():
        await ctx.set_state("Apply.city")
        await ctx.set_data({"full_name": "Valiyeva Malika", "birth_date": "01.02.1999",
                            "gender": "female", "_vacancy_id": None, "_from_vacancy": False})

    env.portal.call(prep)
    cancel = FakeMessage(TG, "❌ Bekor qilish")
    env.portal.call(lambda: candidate.apply_cancel(cancel, ctx))
    assert "saqlandi" in cancel.answers[-1]["text"]
    assert env.portal.call(ctx.get_state) is None
    draft = run(env, q.get_form_draft, 8601, forms.APPLY)
    assert draft["full_name"] == "Valiyeva Malika" and draft["gender"] == "female"

    # Qayta «📝 Ishga ariza topshirish» — 4-savoldan (shahar) davom etadi
    again = FakeMessage(TG, "📝 Ishga ariza topshirish")
    env.portal.call(lambda: candidate._start_apply(again, ctx))
    assert "saqlangan" in again.answers[0]["text"]
    assert f"draft_restart:{forms.APPLY}" in buttons(again.answers[0]["markup"])
    assert env.portal.call(ctx.get_state) == "Apply:city"
    assert env.portal.call(ctx.get_data)["full_name"] == "Valiyeva Malika"

    # Javob berilsa — keyingi savol va qoralama yangilanadi
    city = FakeMessage(TG, "Andijon")
    env.portal.call(lambda: candidate.a_city(city, ctx))
    assert env.portal.call(ctx.get_state) == "Apply:district"
    assert run(env, q.get_form_draft, 8601, forms.APPLY)["city"] == "Andijon"


def test_apply_restart_clears_draft(env):
    from handlers import candidate
    from database import queries as q
    from test_hr_flows import FakeCall
    _user(env)
    run(env, q.save_form_draft, 8601, forms.APPLY, {"full_name": "Eski Ism"})
    ctx = _ctx()
    call = FakeCall(TG, f"draft_restart:{forms.APPLY}")
    env.portal.call(lambda: candidate.apply_restart(call, ctx))
    assert run(env, q.get_form_draft, 8601, forms.APPLY) is None
    assert env.portal.call(ctx.get_state) == "Apply:full_name"
    assert env.portal.call(ctx.get_data).get("full_name") is None


def test_apply_submit_deletes_draft(env):
    from services import submit
    from database import queries as q
    _user(env)
    sql(env, "INSERT INTO branches (id,name) VALUES (914,'Test filiali')")
    run(env, q.save_form_draft, 8601, forms.APPLY, FULL_APPLY)
    aid, _user_row = env.portal.call(lambda: submit.create_application(TG, "Test", FULL_APPLY))
    assert aid and run(env, q.get_form_draft, 8601, forms.APPLY) is None
    app = sql(env, "SELECT full_name, branch_id, photo_file_id FROM applications WHERE id=?",
              (aid,))[0]
    assert app == {"full_name": "Valiyeva Malika", "branch_id": 914, "photo_file_id": "PHOTO"}


# ======================= Bot: xodim anketasi =======================
def test_staff_update_and_registration_drafts_are_separate(env):
    from handlers import staffreg
    from database import queries as q
    _user(env, role="pharmacist")
    ctx = _ctx()

    async def prep():
        await ctx.set_state("StaffReg:phone")
        await ctx.set_data({"_update_mode": True, "full_name": "Yangi Ism",
                            "birth_date": "03.04.1992"})

    env.portal.call(prep)
    msg = FakeMessage(TG, "❌ Bekor qilish")
    env.portal.call(lambda: staffreg.staff_reg_cancel(msg, ctx))
    assert "profupd_start" in buttons(msg.answers[-1]["markup"])
    assert run(env, q.get_form_draft, 8601, forms.STAFF_UPDATE)["full_name"] == "Yangi Ism"
    assert run(env, q.get_form_draft, 8601, forms.STAFF) is None

    # «🔄 Yangilash» qayta bosildi — telefon savolidan davom etadi
    again = FakeMessage(TG)
    env.portal.call(lambda: staffreg._begin_staff_form(again, ctx, update_mode=True))
    assert env.portal.call(ctx.get_state) == "StaffReg:phone"
    assert env.portal.call(ctx.get_data)["_update_mode"] is True


def test_staff_passport_resume_keeps_uploaded_files(env):
    from handlers import staffreg
    from database import queries as q
    _user(env)
    data = {"full_name": "A B", "birth_date": "01.01.1990", "phone": "+998901112233",
            "parent_phone": "+998901112234", "role": "pharmacist", "position": "Farmatsevt",
            "address": "x", "branch_name": "B", "shift": "s", "work_hours": "s · 08:00",
            "salary": "1", "rest_day": "Juma", "uniform_status": "yes",
            "education": "e", "since": "1-3 yil", "photo_file_id": "P",
            "passport_files": ["FRONT"], "_update_mode": False}
    run(env, q.save_form_draft, 8601, forms.STAFF, data)
    ctx = _ctx()
    msg = FakeMessage(TG)
    env.portal.call(lambda: staffreg._begin_staff_form(msg, ctx))
    assert env.portal.call(ctx.get_state) == "StaffReg:passport"
    assert env.portal.call(ctx.get_data)["passport_files"] == ["FRONT"]
    assert "1 ta rasm" in msg.answers[-1]["text"]


# ======================= Menyuga chiqib ketish =======================
def test_menu_escape_saves_draft(env):
    from bot import MenuEscapeMiddleware
    from database import queries as q
    _user(env)
    ctx = _ctx()

    async def go():
        await ctx.set_state("Apply:gender")
        await ctx.set_data({"full_name": "Valiyeva Malika", "birth_date": "01.02.1999"})

        class Ev:
            text = "👤 Mening profilim"

        async def handler(event, data):
            return None

        await MenuEscapeMiddleware()(handler, Ev(), {"state": ctx, "raw_state": "Apply:gender"})

    env.portal.call(go)
    assert env.portal.call(ctx.get_state) is None
    assert run(env, q.get_form_draft, 8601, forms.APPLY)["birth_date"] == "01.02.1999"


# ======================= Bot ⇄ Mini App sinxroni =======================
def test_sync_keeps_miniapp_edits_and_restart(env):
    from services import drafts
    from database import queries as q
    _user(env)
    fsm = {"full_name": "Eski Ism", "birth_date": "01.02.1999"}
    data = env.portal.call(lambda: drafts.sync(TG, forms.APPLY, fsm))   # 1-sinxron
    # Mini App'da ism o'zgartirildi
    run(env, q.save_form_draft, 8601, forms.APPLY,
        {"full_name": "Yangi Ism", "birth_date": "01.02.1999"})
    # Botda keyingi savolga javob — eski «Eski Ism» Mini App'dagini bosmasligi kerak
    data = env.portal.call(lambda: drafts.sync(TG, forms.APPLY, {**data, "gender": "female"}))
    saved = run(env, q.get_form_draft, 8601, forms.APPLY)
    assert saved["full_name"] == "Yangi Ism" and saved["gender"] == "female"
    assert data["full_name"] == "Yangi Ism"
    # Mini App'da «Boshidan boshlash» — bot eski javoblarni qaytarib yozmaydi
    run(env, q.delete_form_draft, 8601, forms.APPLY)
    env.portal.call(lambda: drafts.sync(TG, forms.APPLY, {**data, "city": "Andijon"}))
    assert run(env, q.get_form_draft, 8601, forms.APPLY) == {"city": "Andijon"}


def test_branch_free_text_when_no_branches_does_not_loop():
    d = {"branch": "Markaziy", "_branch_id": None, "_branch_free": True}
    assert forms.get_step(forms.APPLY, "branch").is_done(d)
    assert not forms.get_step(forms.APPLY, "branch").is_done({"branch": "X", "_branch_id": None})


# ======================= forms.validate (Mini App) =======================
def test_validate_rules():
    ctx = {"branches": [{"id": 14, "name": "Asaka filiali"}], "positions": ["💊 Farmatsevt"]}
    v = forms.validate
    assert v(forms.APPLY, "birth_date", "1.2.1999", {}, ctx) == {"birth_date": "01.02.1999"}
    assert v(forms.APPLY, "phone", "+998 90 111 22 33", {}, ctx) == {"phone": "+998901112233"}
    assert v(forms.APPLY, "branch", "14", {}, ctx) == {"branch": "Asaka filiali",
                                                      "_branch_id": 14}
    assert v(forms.STAFF, "branch", "Asaka filiali", {}, ctx) == {
        "branch_name": "Asaka filiali", "branch_id": 14}
    assert v(forms.APPLY, "gender", "👩 Женщина", {}, ctx) == {"gender": "female"}
    assert v(forms.STAFF, "role", "🧮 Moliya bo'limi", {}, ctx) == {
        "role": "accountant", "position": "Moliya bo'limi"}
    assert v(forms.STAFF, "work_hours", "09:00 - 18:00", {"shift": "☀️ Kunduzgi smena"},
             ctx) == {"work_hours": "☀️ Kunduzgi smena · 09:00 - 18:00"}
    assert v(forms.APPLY, "resume", None, {}, ctx) == {"_resume_done": True}
    for form, key, value in ((forms.APPLY, "birth_date", "31.02.1999"),
                             (forms.APPLY, "phone", "12345"),
                             (forms.APPLY, "branch", "Yo'q filial"),
                             (forms.APPLY, "gender", "boshqa"),
                             (forms.APPLY, "full_name", "12"),
                             (forms.STAFF, "extra", "x"),       # pharmacist uchun emas
                             (forms.STAFF, "passport", "done")):  # rasm yo'q
        try:
            v(form, key, value, {"role": "pharmacist"}, ctx)
        except forms.Invalid:
            continue
        raise AssertionError(f"{key}={value!r} qabul qilinmasligi kerak edi")
