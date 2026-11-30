"""2026-11-30 umumiy audit tuzatishlari:

1. FSM holati diskda (SQLiteStorage) — deploy/restartdan keyin anketa yo'qolmaydi.
2. Rus tilidagi menyu tugmalari ham anketadan chiqaradi.
3. HR / Moliya / Direktor jarimasida summa tekshiriladi.
4. Foydalanuvchi matnidagi «<», «&» HTML xabarni buzmaydi; tasdiqlash oynasi
   rasm izohiga sig'masa ham tugmalar chiqadi.
"""
import asyncio

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from test_hr_flows import FakeMessage, buttons

import keyboards as kb
from database.fsm_storage import SQLiteStorage, default_fsm_path

KEY = StorageKey(bot_id=1, chat_id=77, user_id=77)


# ======================= 1. SQLiteStorage =======================
def test_fsm_storage_survives_restart(tmp_path):
    path = str(tmp_path / "fsm.db")

    async def scenario():
        s1 = SQLiteStorage(path)
        await s1.set_state(KEY, "StaffReg:phone")
        await s1.set_data(KEY, {"full_name": "Karimova Dilnoza",
                                "passport_files": ["a", "b"], "_update_mode": True})
        await s1.close()
        # «Bot qayta ishga tushdi» — yangi obyekt, o'sha fayl
        s2 = SQLiteStorage(path)
        state, data = await s2.get_state(KEY), await s2.get_data(KEY)
        # FSMContext orqali ham (aiogram aynan shunday ishlatadi)
        ctx = FSMContext(storage=s2, key=KEY)
        await ctx.update_data(phone="+998901112233")
        merged = await ctx.get_data()
        await s2.close()
        return state, data, merged

    state, data, merged = asyncio.run(scenario())
    assert state == "StaffReg:phone"
    assert data == {"full_name": "Karimova Dilnoza", "passport_files": ["a", "b"],
                    "_update_mode": True}
    assert merged["phone"] == "+998901112233" and merged["full_name"] == "Karimova Dilnoza"


def test_fsm_storage_clear_and_isolation(tmp_path):
    path = str(tmp_path / "fsm.db")
    other = StorageKey(bot_id=1, chat_id=88, user_id=88)

    async def scenario():
        s = SQLiteStorage(path)
        ctx = FSMContext(storage=s, key=KEY)
        await ctx.set_state("Apply:position")
        await ctx.update_data(x=1)
        await s.set_state(other, "StaffReg:role")
        await ctx.clear()
        res = (await ctx.get_state(), await ctx.get_data(), await s.get_state(other))
        cur = await (await s._conn()).execute("SELECT COUNT(*) FROM fsm_storage")
        rows = (await cur.fetchone())[0]
        await s.close()
        return res, rows

    (state, data, other_state), rows = asyncio.run(scenario())
    assert state is None and data == {}
    assert other_state == "StaffReg:role"  # boshqa foydalanuvchiga tegilmadi
    assert rows == 1  # tozalangan qator o'chirildi


def test_fsm_storage_unpicklable_data_falls_back_to_memory(tmp_path):
    async def scenario():
        s = SQLiteStorage(str(tmp_path / "fsm.db"))
        await s.set_data(KEY, {"fn": lambda: 1, "a": 1})
        data = await s.get_data(KEY)
        await s.close()
        return data

    data = asyncio.run(scenario())
    assert data["a"] == 1 and callable(data["fn"])


def test_fsm_storage_drops_abandoned_forms(tmp_path):
    import sqlite3
    path = str(tmp_path / "fsm.db")

    async def first():
        s = SQLiteStorage(path)
        await s.set_state(KEY, "StaffReg:role")
        await s.close()

    asyncio.run(first())
    con = sqlite3.connect(path)
    con.execute("UPDATE fsm_storage SET updated_at=datetime('now','-30 days')")
    con.commit()
    con.close()

    async def second():
        s = SQLiteStorage(path, ttl_days=14)
        state = await s.get_state(KEY)
        await s.close()
        return state

    assert asyncio.run(second()) is None


def test_default_fsm_path(monkeypatch):
    monkeypatch.delenv("FSM_DB_PATH", raising=False)
    assert default_fsm_path("/data/hrbot.db") == "/data/hrbot_fsm.db"
    assert default_fsm_path("hrbot.db") == "hrbot_fsm.db"
    monkeypatch.setenv("FSM_DB_PATH", "/vol/state.db")
    assert default_fsm_path("/data/hrbot.db") == "/vol/state.db"


# ======================= 2. Rus tili menyu tugmalari =======================
def test_russian_menu_buttons_escape_forms(env):
    for text in ("👤 Мой профиль", "🏠 Главное меню", "🌐 Язык", "🌐 Til",
                 "📩 Обращение в HR", "💼 Вакансии"):
        assert text in kb.MENU_ESCAPE_BUTTONS, text

    from bot import MenuEscapeMiddleware
    ctx = FSMContext(storage=MemoryStorage(), key=KEY)
    seen = {}

    async def handler(event, data):
        seen["raw"] = data.get("raw_state")
        seen["data"] = await data["state"].get_data()

    class Ev:
        text = "👤 Мой профиль"

    async def go():
        await ctx.set_state("StaffReg:full_name")
        await ctx.set_data({"x": 1})
        await MenuEscapeMiddleware()(handler, Ev(), {"state": ctx,
                                                     "raw_state": "StaffReg:full_name"})

    env.portal.call(go)
    assert seen == {"raw": None, "data": {}}


# ======================= 3. Jarima summasi =======================
@pytest.mark.parametrize("module_name,func_name,form,key", [
    ("hr", "fine_amount", "FineForm", "fine_amount"),
    ("accountant", "acc_fine_amount", "AccForm", "fine_amount"),
    ("staff", "director_fine_amount", "DirectorFineForm", "dfine_amount"),
])
def test_fine_amount_is_validated(env, module_name, func_name, form, key):
    import importlib
    import states
    mod = importlib.import_module(f"handlers.{module_name}")
    handler = getattr(mod, func_name)
    amount_state = getattr(states, form).amount if form != "AccForm" \
        else states.AccForm.fine_amount
    ctx = FSMContext(storage=MemoryStorage(), key=KEY)
    env.portal.call(lambda: ctx.set_state(amount_state))

    bad = FakeMessage(77, "yuz ming")
    env.portal.call(lambda: handler(bad, ctx))
    assert "raqam" in bad.answers[-1]["text"]
    assert env.portal.call(ctx.get_state) == amount_state.state  # joyida qoldi
    assert key not in env.portal.call(ctx.get_data)

    good = FakeMessage(77, "150 000 so'm")
    env.portal.call(lambda: handler(good, ctx))
    assert env.portal.call(ctx.get_data)[key] == "150 000 so'm"


# ======================= 4. HTML va tasdiqlash oynasi =======================
def test_user_text_is_html_escaped():
    from utils import application_summary, staff_reg_text
    from handlers.staffreg import _reg_summary
    nasty = "Ali <Vali> & Co"
    assert "Ali &lt;Vali&gt; &amp; Co" in _reg_summary({"full_name": nasty})
    reg = {"id": 1, "full_name": nasty, "address": "<b>", "status": "new"}
    text = staff_reg_text(reg)
    assert "&lt;Vali&gt;" in text and "&lt;b&gt;" in text and "<Vali>" not in text
    summary = application_summary({"full_name": nasty, "branch": "A & B", "_branch_id": 3})
    assert "Ali &lt;Vali&gt; &amp; Co" in summary and "A &amp; B" in summary
    # Apostrof o'zgarmaydi
    assert "O'rta" in _reg_summary({"education": "O'rta maxsus"})


def test_confirm_card_falls_back_when_caption_too_long(env):
    from handlers import staffreg
    ctx = FSMContext(storage=MemoryStorage(), key=KEY)
    data = {"full_name": "Test", "address": "Uzun manzil " * 150,
            "photo_file_id": "PHOTO", "_update_mode": True}

    async def prep():
        await ctx.set_state("StaffReg:diploma")
        await ctx.set_data(data)

    env.portal.call(prep)
    msg = FakeMessage(77)
    env.portal.call(lambda: staffreg._show_confirm(msg, ctx))
    last = msg.answers[-1]
    assert "sreg_confirm" in buttons(last["markup"])
    assert "Uzun manzil" in last["text"]
    assert env.portal.call(ctx.get_state) == "StaffReg:confirm"
