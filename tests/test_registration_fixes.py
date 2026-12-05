"""2026-11-30 tuzatishlari:

1. «🧮 Moliya bo'limi» lavozimi tanlanganda anketa tozalanib ketardi
   (MenuEscapeMiddleware) — ism/sana/telefon «-» bo'lib, oxirida «Sessiya tugagan».
2. HR xodimlaridan ham ma'lumot yangilash so'rash mumkin; HR sifatida ro'yxatdan
   o'tish mumkin.
3. Bosh ofis / sklad kunlik dam olish tasdiqlari hisobotiga kirmaydi, lekin 17:00
   so'rovi ularga baribir boradi.
"""
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from conftest import run, sql
from test_hr_flows import FakeBot, FakeCall, FakeMessage, buttons

import keyboards as kb

DATE = "2031-03-04"


def _ctx(tg_id):
    return FSMContext(storage=MemoryStorage(),
                      key=StorageKey(bot_id=1, chat_id=tg_id, user_id=tg_id))


class _Event:
    def __init__(self, text):
        self.text = text


# ======================= 1. MenuEscapeMiddleware =======================
def _run_escape(env, ctx, text):
    from bot import MenuEscapeMiddleware

    seen = {}

    async def handler(event, data):
        seen["raw_state"] = data.get("raw_state")
        seen["data"] = await data["state"].get_data()
        return "ok"

    async def go():
        raw = await ctx.get_state()
        data = {"state": ctx, "raw_state": raw}
        await MenuEscapeMiddleware()(handler, _Event(text), data)
        return seen

    return env.portal.call(go)


def test_moliya_role_answer_keeps_staff_form(env):
    ctx = _ctx(830001)
    filled = {"full_name": "Karimova Dilnoza", "birth_date": "01.02.1995",
              "phone": "+998901112233", "parent_phone": "+998901112234",
              "_update_mode": True}

    async def prep():
        await ctx.set_state("StaffReg:role")
        await ctx.set_data(filled)

    env.portal.call(prep)
    seen = _run_escape(env, ctx, "🧮 Moliya bo'limi")
    # Lavozim tanlovi — anketa TOZALANMAYDI
    assert seen["raw_state"] == "StaffReg:role"
    assert seen["data"]["full_name"] == "Karimova Dilnoza"
    assert seen["data"]["_update_mode"] is True


def test_menu_button_elsewhere_clears_form_and_raw_state(env):
    ctx = _ctx(830002)

    async def prep():
        await ctx.set_state("StaffReg:address")
        await ctx.set_data({"full_name": "X"})

    env.portal.call(prep)
    seen = _run_escape(env, ctx, "🧮 Moliya bo'limi")
    # Boshqa savolda menyu tugmasi — anketa bekor, eski holat handleri ishlamaydi
    assert seen["raw_state"] is None
    assert seen["data"] == {}


def test_sr_role_moliya_keeps_previous_answers(env):
    from handlers import staffreg
    ctx = _ctx(830003)

    async def prep():
        await ctx.set_state("StaffReg:role")
        await ctx.set_data({"full_name": "Karimova Dilnoza", "birth_date": "01.02.1995",
                            "phone": "+998901112233", "parent_phone": "+998901112234"})

    env.portal.call(prep)
    msg = FakeMessage(830003, "🧮 Moliya bo'limi")
    env.portal.call(lambda: staffreg.sr_role(msg, ctx))
    data = env.portal.call(ctx.get_data)
    assert data["role"] == "accountant" and data["position"] == "Moliya bo'limi"
    assert data["full_name"] == "Karimova Dilnoza" and data["phone"] == "+998901112233"
    assert env.portal.call(ctx.get_state) == "StaffReg:address"


def test_confirm_with_lost_session_offers_update_restart(env):
    from handlers import staffreg
    sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)",
        (8304, 830004, "Moliya Xodim", "accountant"))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position) VALUES (?,?,?)",
        (8304, "accountant", "Moliya bo'limi"))
    ctx = _ctx(830004)
    call = FakeCall(830004, "sreg_confirm")
    env.portal.call(lambda: staffreg.sr_confirm(call, ctx, FakeBot()))
    assert call.message.answers, "qayta boshlash xabari yuborilishi kerak"
    assert "profupd_start" in buttons(call.message.answers[-1]["markup"])


# ======================= 2. HR: yangilash + ro'yxatdan o'tish =======================
def test_staff_role_options_include_hr():
    roles = {label: role for label, role, _p in kb.staff_role_options([])}
    assert roles["🧑‍💼 HR bo'limi"] == "hr"
    assert roles["🧮 Moliya bo'limi"] == "accountant"


def _seed_people(env):
    rows = (
        (8401, 840001, "HR Profilsiz", "hr"),
        (8402, 840002, "HR Profilli", "hr"),
        (8403, 840003, "IT Xodim", "it"),
        (8404, 840004, "Farmatsevt", "pharmacist"),
    )
    for r in rows:
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)", r)
    for uid, role in ((8402, "hr"), (8403, "it"), (8404, "pharmacist")):
        sql(env, "INSERT INTO employee_profiles (user_id,role) VALUES (?,?)", (uid, role))


def test_profile_update_all_includes_hr_even_without_profile(env):
    from database import queries as q
    _seed_people(env)
    total, tg_ids = run(env, q.request_profile_update_all)
    assert {840001, 840002, 840004} <= set(tg_ids)
    assert 840003 not in tg_ids  # IT hali ham chetda
    assert 999000111 not in tg_ids  # admin
    assert run(env, q.needs_profile_update, 840001) is True
    stub = sql(env, "SELECT role, update_required FROM employee_profiles WHERE user_id=8401")
    assert stub == [{"role": "hr", "update_required": 1}]


def test_profile_update_hr_scope_only_hr(env):
    from database import queries as q
    _seed_people(env)
    assert run(env, q.count_update_targets, "hr") == 2
    total, tg_ids = env.portal.call(lambda: q.request_profile_update_all(role="hr"))
    assert sorted(tg_ids) == [840001, 840002]
    assert run(env, q.needs_profile_update, 840004) is False


def test_hr_finishes_update_without_role_change(env):
    from database import queries as q
    from handlers import staffreg
    _seed_people(env)
    env.portal.call(lambda: q.request_profile_update_all(role="hr"))
    ctx = _ctx(840001)

    async def prep():
        await ctx.set_state("StaffReg:confirm")
        await ctx.set_data({
            "_update_mode": True, "full_name": "Aliyeva Nodira",
            "birth_date": "03.04.1992", "phone": "+998901234567",
            "role": "hr", "position": "HR bo'limi", "branch_name": "Bosh offis",
            "salary": "5 000 000", "photo_file_id": "PHOTO",
        })

    env.portal.call(prep)
    call = FakeCall(840001, "sreg_confirm")
    env.portal.call(lambda: staffreg.sr_confirm(call, ctx, FakeBot()))
    assert run(env, q.needs_profile_update, 840001) is False
    user = sql(env, "SELECT role, full_name FROM users WHERE id=8401")[0]
    assert user == {"role": "hr", "full_name": "Aliyeva Nodira"}
    prof = sql(env, "SELECT position, monthly_salary FROM employee_profiles WHERE user_id=8401")
    assert prof == [{"position": "HR bo'limi", "monthly_salary": "5 000 000"}]


# ======================= 3. Bosh ofis / sklad hisobotdan tashqari =======================
def test_default_exclusion_by_name():
    from database.db import default_dayoff_report_excluded as f
    assert f("Bosh offis") and f("Bosh ofis") and f("BOSH  OFIS") and f("Бош офис")
    assert f("Sklad") and f("Markaziy ombor") and f("Склад №1")
    assert not f("Asaka filiali") and not f("Boston filiali")


def _seed_branches(env):
    from database import db as botdb
    for bid, name in ((951, "Bosh offis"), (952, "Sklad"), (953, "Asaka test filiali")):
        sql(env, "INSERT INTO branches (id,name) VALUES (?,?)", (bid, name))
    # Bir martalik avtomatik belgilash — mavjud bazada deploydan keyin ishlaydi
    sql(env, "DELETE FROM settings WHERE key='dayoff_report_excl_seeded'")
    env.portal.call(botdb.init_db)


def test_seed_marks_head_office_and_warehouse(env):
    from database import queries as q
    from database import db as botdb
    _seed_branches(env)
    rows = sql(env, "SELECT id, dayoff_report_exclude AS x FROM branches "
                    "WHERE id IN (951,952,953) ORDER BY id")
    assert [r["x"] for r in rows] == [1, 1, 0]
    # Admin qo'lda o'zgartirsa — qayta ishga tushganda qaytarilmaydi
    assert run(env, q.toggle_branch_dayoff_report, 952) == 0
    env.portal.call(botdb.init_db)
    assert sql(env, "SELECT dayoff_report_exclude AS x FROM branches WHERE id=952")[0]["x"] == 0


def test_add_branch_auto_excludes_warehouse(env):
    from database import queries as q
    bid = env.portal.call(lambda: q.add_branch("Yangi sklad", "-"))
    assert sql(env, "SELECT dayoff_report_exclude AS x FROM branches WHERE id=?",
               (bid,))[0]["x"] == 1


def test_status_list_and_report_skip_excluded_branches(env):
    from database import queries as q
    from handlers import dayoff_plan as module
    _seed_branches(env)
    p_head = run(env, q.create_dayoff_plan, 951, DATE, "Seshanba")
    run(env, q.create_dayoff_plan, 952, DATE, "Seshanba")
    p_asaka = run(env, q.create_dayoff_plan, 953, DATE, "Seshanba")
    run(env, q.set_dayoff_plan_status, p_head, "confirmed", None)

    text, markup = run(env, module._status_list_view, DATE)
    labels = [b.text for row in markup.inline_keyboard for b in row]
    assert "✅ Tasdiqlagan: <b>0</b>" in text
    assert "❌ Tasdiqlamagan: <b>1</b>" in text
    assert "❌ Asaka test filiali" in labels
    assert not any("Bosh offis" in lbl or "Sklad" in lbl for lbl in labels)
    assert "Hisobotga kiritilmaydi" in text and "Bosh offis" in text

    pending = env.portal.call(
        lambda: q.list_dayoff_plans_for_date(DATE, status="pending", in_report=True)
    )
    assert [p["id"] for p in pending] == [p_asaka]
    # Hisobotsiz so'rovda (HR tahriri) ular baribir bor
    assert len(run(env, q.list_dayoff_plans_for_date, DATE)) == 3

    class Bot:
        def __init__(self):
            self.texts = []

        async def send_message(self, chat_id, text, **kw):
            self.texts.append(text)

        async def send_document(self, *a, **kw):
            raise AssertionError("tasdiqlangan hisobotga kiruvchi filial yo'q")

    bot = Bot()
    env.portal.call(lambda: module.send_dayoff_report(bot, [1], DATE))
    # Bosh offis tasdiqlagan bo'lsa ham hisobotga kirmadi
    assert bot.texts and "tasdiqlangan dam olish rejasi yo'q" in bot.texts[0]
    assert "1 filial" in bot.texts[0]  # faqat Asaka kutilmoqda


def test_excluded_branch_still_gets_daily_prompt_but_no_nag(env):
    from database import queries as q
    from services import reminders
    _seed_branches(env)
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
        (8501, 850001, "Bosh ofis rahbari", "manager", 951))
    sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
        (8502, 850002, "Ofis xodimi", "employee", 951))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,rest_day) "
             "VALUES (?,?,?,?,?)", (8502, "employee", "Moliya bo'limi", 951, "Yakshanba"))
    run(env, q.set_setting, "dayoff_prompt_time", "00:00")
    bot = FakeBot()
    env.portal.call(lambda: reminders._run_dayoff_prompt(bot))
    assert any(m["chat_id"] == 850001 for m in bot.sent), "17:00 so'rovi borishi kerak"

    # 30 daqiqalik eslatma — hisobotdan tashqari filialga bormaydi
    plan = sql(env, "SELECT id FROM dayoff_plans WHERE branch_id=951")[0]
    run(env, q.set_setting, f"dayoff_remind_at:{plan['id']}", "2000-01-01 00:00:00")
    run(env, q.set_setting, "dayoff_reminder_quiet_start", "00:00")
    run(env, q.set_setting, "dayoff_reminder_quiet_end", "00:00")
    bot2 = FakeBot()
    env.portal.call(lambda: reminders._run_dayoff_reminders(bot2))
    assert not any(m["chat_id"] == 850001 for m in bot2.sent)
