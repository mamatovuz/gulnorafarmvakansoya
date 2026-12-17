"""📝 Anketa savollari / tugmalari / smenalar muharriri (services/form_config.py).

Tekshiriladi: tugma matnini o'zgartirish (eski javoblar ham tanilishi), qulflangan
guruhlar, taqiqlangan matnlar, xodim smenalari va ish vaqti, savol matni, bot
muharriri (FSM) va Mini App API ruxsatlari / xatolari."""
import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from conftest import run, sql
from test_hr_flows import FakeCall, FakeMessage, buttons
from test_miniapp_api import H

APP = "/api/v1/app"
HR_TG, ADM_TG, EMP_TG = 880001, 880002, 880003
ACTOR = {"tg_id": HR_TG, "name": "HR"}
CTX = {"branches": [{"id": 1, "name": "Markaz"}], "positions": ["Farmatsevt"]}


@pytest.fixture
def seeded(env):
    from api.routers import miniapp
    miniapp._hits.clear()
    for uid, tg, name, role in ((8801, HR_TG, "HR Xodim", "hr"), (8802, ADM_TG, "Admin", "admin"),
                                (8803, EMP_TG, "Xodim", "pharmacist")):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role) VALUES (?,?,?,?)", (uid, tg, name, role))
    return env


def _opts(group):
    import i18n
    return [dict(o) for o in i18n.options(group)]


# ======================= TUGMALAR =======================
def test_renamed_choice_keeps_old_answers_and_vacancy_match(env):
    import i18n
    from services import form_config as fc
    from utils import shift_matches
    old = i18n.choices("shift", "uz")[0]
    opts = _opts("shift")
    opts[0]["uz"] = "🌞 Ertalabki smena (08:00 - 17:00)"
    run(env, fc.set_options, "shift", opts, ACTOR)

    assert i18n.choices("shift", "uz")[0] == "🌞 Ertalabki smena (08:00 - 17:00)"
    # Eski (tahrirdan oldingi) matn ham shu variant — bazaga yangi nomi yoziladi
    assert i18n.canon("shift", old) == "🌞 Ertalabki smena (08:00 - 17:00)"
    assert i18n.option_id("shift", old) == "morning"
    # Eski vakansiya (eski nom) va yangi ariza (yangi nom) — mos
    assert shift_matches({"shift": "🌞 Ertalabki smena (08:00 - 17:00)"}, {"shift": old}) is True
    assert shift_matches({"shift": "🌙 Kechki smena"}, {"shift": old}) is False
    # «Farqi yo'q» qayta nomlansa ham istalgan smenaga mos
    opts = _opts("shift")
    opts[2]["uz"] = "🔄 Istalgan smena"
    run(env, fc.set_options, "shift", opts, ACTOR)
    assert shift_matches({"shift": "🔄 Istalgan smena"}, {"shift": "🌙 Kechki smena"}) is True

    # Saqlangan — kesh tozalangach bazadan qayta o'qiladi (boshqa jarayon kabi)
    fc.reset_cache()
    run(env, fc.refresh, True)
    assert i18n.choices("shift", "uz")[0] == "🌞 Ertalabki smena (08:00 - 17:00)"
    assert fc.is_custom_group("shift")
    # Qo'shish va o'chirish
    opts = _opts("shift")[:2] + [{"uz": "🌗 Aralash smena", "ru": ""}]
    run(env, fc.set_options, "shift", opts, ACTOR)
    assert i18n.choices("shift", "ru")[2] == "🌗 Aralash smena"   # ruschasi yo'q — o'zbekchasi
    assert len(i18n.choices("shift", "uz")) == 3
    # Standartga qaytarish
    run(env, fc.reset_options, "shift", ACTOR)
    assert i18n.choices("shift", "uz")[0] == old and not fc.is_custom_group("shift")


def test_locked_group_only_renames_and_stores_original_value(env):
    import i18n
    from services import form_config as fc
    from services import forms
    default = i18n.choices("gender", "uz")
    opts = _opts("gender")
    with pytest.raises(fc.Invalid):
        run(env, fc.set_options, "gender", opts + [{"uz": "Boshqa"}], ACTOR)
    with pytest.raises(fc.Invalid):
        run(env, fc.set_options, "gender", opts[:1], ACTOR)
    opts[0]["uz"] = "👨 Yigit"
    run(env, fc.set_options, "gender", opts, ACTOR)
    assert i18n.choices("gender", "uz")[0] == "👨 Yigit"
    # Bazaga eski (tizim tushunadigan) qiymat yoziladi
    assert i18n.canon("gender", "👨 Yigit") == default[0]
    assert forms.gender_from_text("👨 Yigit") == "male"


def test_labels_cannot_hijack_menu_or_cancel_buttons(env):
    from services import form_config as fc
    for bad in ("❌ Bekor qilish", "🏠 Asosiy menyu", "", "x" * 61):
        opts = _opts("education")
        opts[0]["uz"] = bad
        with pytest.raises(fc.Invalid):
            run(env, fc.set_options, "education", opts, ACTOR)
    opts = _opts("education")
    opts[1]["uz"] = opts[0]["uz"]           # takroriy
    with pytest.raises(fc.Invalid):
        run(env, fc.set_options, "education", opts, ACTOR)


# ======================= SMENALAR VA ISH VAQTI =======================
def test_norm_hours():
    from services.form_config import norm_hours
    assert norm_hours("8-17") == "08:00 - 17:00"
    assert norm_hours("09:00–18:00") == "09:00 - 18:00"
    assert norm_hours("14:00 - 24:00") == "14:00 - 00:00"
    assert norm_hours("9-9") is None
    assert norm_hours("salom") is None


def test_staff_shifts_and_hours_flow_into_form(env):
    import keyboards as kb
    from services import form_config as fc
    from services import forms
    shifts = fc.staff_shifts()
    shifts[0]["hours"] = "9-18, 10:00 - 19:00"
    shifts.append({"uz": "🌗 Aralash smena", "ru": "🌗 Смешанная смена", "hours": ["12-21"]})
    run(env, fc.set_shifts, shifts, ACTOR)

    assert fc.staff_shift_labels("ru")[-1] == "🌗 Смешанная смена"
    assert fc.shift_hours("☀️ Kunduzgi smena") == ["09:00 - 18:00", "10:00 - 19:00"]
    # Bot klaviaturasi ham yangi smena va vaqtlarni ko'rsatadi
    texts = [b.text for row in kb.staff_shift_kb("ru").keyboard for b in row]
    assert "🌗 Смешанная смена" in texts
    texts = [b.text for row in kb.staff_work_hours_kb("🌗 Aralash smena").keyboard for b in row]
    assert "🕒 12:00 - 21:00" in texts

    data = {"role": "pharmacist", "position": "Farmatsevt"}
    # Ruscha tugma → bazaga o'zbekcha nom
    upd = forms.validate(forms.STAFF, "shift", "🌗 Смешанная смена", data, CTX, "ru")
    assert upd["shift"] == "🌗 Aralash smena"
    data.update(upd)
    upd = forms.validate(forms.STAFF, "work_hours", "12-21", data, CTX)
    assert upd == {"work_hours": "🌗 Aralash smena · 12:00 - 21:00"}
    with pytest.raises(forms.Invalid):
        forms.validate(forms.STAFF, "shift", "Yo'q smena", data, CTX)
    # Mini App sxemasi: smena → tayyor vaqtlar
    sch = forms.schema(forms.STAFF, "uz", CTX, data)
    steps = sch["steps"] if isinstance(sch, dict) else sch
    st = next(s for s in steps if s["key"] == "work_hours")
    assert st["options_by"]["shift"]["🌗 Aralash smena"] == ["12:00 - 21:00"]

    for bad in ([], [{"uz": "A · B", "hours": ["8-17"]}], [{"uz": "Smena", "hours": []}],
                [{"uz": "Smena", "hours": ["salom"]}]):
        with pytest.raises(fc.Invalid):
            run(env, fc.set_shifts, bad, ACTOR)
    run(env, fc.reset_shifts, ACTOR)
    assert fc.shift_hours("☀️ Kunduzgi smena") == ["08:00 - 17:00"]


# ======================= SAVOL MATNI =======================
def test_question_override_bot_and_app(env):
    from services import form_config as fc
    from services import forms
    run(env, fc.set_question, forms.APPLY, "full_name", "Ismingiz <to'liq>?", "", ACTOR)
    assert forms.bot_prompt(forms.APPLY, "full_name", "uz") == "Ismingiz &lt;to'liq&gt;?"
    assert forms.is_custom_prompt(forms.APPLY, "full_name", "uz")
    assert not forms.is_custom_prompt(forms.APPLY, "full_name", "ru")   # ruschasi standart
    sch = forms.schema(forms.APPLY, "uz", CTX, {})
    steps = sch["steps"] if isinstance(sch, dict) else sch
    assert next(s for s in steps if s["key"] == "full_name")["label"] == "Ismingiz <to'liq>?"
    with pytest.raises(fc.Invalid):
        run(env, fc.set_question, forms.APPLY, "no_such_step", "Savol", "", ACTOR)
    run(env, fc.set_question, forms.APPLY, "full_name", "", "", ACTOR)
    assert not forms.is_custom_prompt(forms.APPLY, "full_name", "uz")


# ======================= BOT MUHARRIRI =======================
def _ctx(tg):
    return FSMContext(storage=MemoryStorage(), key=StorageKey(bot_id=1, chat_id=tg, user_id=tg))


def test_bot_editor_denies_non_hr_and_edits_shift_hours(seeded):
    import keyboards as kb
    from handlers import formcfg
    from services import form_config as fc
    env = seeded
    # Oddiy xodim — javob yo'q, callback — rad etiladi
    msg = FakeMessage(EMP_TG, kb.FORMCFG_BTN)
    run(env, formcfg.fc_entry, msg, _ctx(EMP_TG))
    assert msg.answers == []
    call = FakeCall(EMP_TG, "fc:sh")
    run(env, formcfg.fc_shifts, call, _ctx(EMP_TG))
    assert call.alerts and "⛔" in call.alerts[0]

    # HR: bosh sahifa → smenalar → «ish vaqtlari» → matn
    msg = FakeMessage(HR_TG, kb.FORMCFG_BTN)
    state = _ctx(HR_TG)
    run(env, formcfg.fc_entry, msg, state)
    assert "fc:sh" in buttons(msg.answers[0]["markup"])
    call = FakeCall(HR_TG, "fc:sh_h:day")
    run(env, formcfg.fc_shift_hours_edit, call, state)
    assert run(env, state.get_state) == "FormCfgEdit:text"
    msg = FakeMessage(HR_TG, "9-18, 10-19")
    run(env, formcfg.fc_text, msg, state)
    assert run(env, state.get_state) is None
    assert fc.shift_hours("☀️ Kunduzgi smena") == ["09:00 - 18:00", "10:00 - 19:00"]
    assert any("✅" in a["text"] for a in msg.answers)

    # Noto'g'ri vaqt — holat saqlanadi, xato aytiladi
    run(env, formcfg.fc_shift_hours_edit, FakeCall(HR_TG, "fc:sh_h:day"), state)
    msg = FakeMessage(HR_TG, "ertalab")
    run(env, formcfg.fc_text, msg, state)
    assert run(env, state.get_state) == "FormCfgEdit:text" and "❗️" in msg.answers[0]["text"]


def test_bot_editor_adds_option_in_two_steps(seeded):
    import i18n
    from handlers import formcfg
    env = seeded
    state = _ctx(ADM_TG)
    run(env, formcfg.fc_option_add, FakeCall(ADM_TG, "fc:oa:a:shift"), state)
    run(env, formcfg.fc_text, FakeMessage(ADM_TG, "🌗 Aralash smena"), state)
    assert run(env, state.get_state) == "FormCfgEdit:text"          # ruschasini kutmoqda
    run(env, formcfg.fc_text, FakeMessage(ADM_TG, "-"), state)
    assert i18n.choices("shift", "uz")[-1] == "🌗 Aralash smena"
    # Qulflangan guruhga qo'shib bo'lmaydi
    call = FakeCall(ADM_TG, "fc:oa:a:gender")
    run(env, formcfg.fc_option_add, call, _ctx(ADM_TG))
    assert call.alerts and call.alerts[0]


# ======================= MINI APP API =======================
def test_api_permissions_and_validation(seeded):
    env = seeded
    assert env.get(f"{APP}/form-config", headers=H(EMP_TG)).status_code == 403
    r = env.get(f"{APP}/form-config", headers=H(HR_TG))
    assert r.status_code == 200
    m = r.json()["data"]
    assert {"forms", "groups", "shifts"} <= set(m)
    assert any(q["key"] == "shift" and q["group"] == "staff_shifts" for q in m["forms"]["staff_reg"])

    # Savol
    r = env.put(f"{APP}/form-config/questions/apply/full_name", headers=H(ADM_TG),
                json={"uz": "Ism-familiyangiz?", "ru": ""})
    assert r.status_code == 200
    q = next(x for x in r.json()["data"]["forms"]["apply"] if x["key"] == "full_name")
    assert q["custom"] and q["question"]["uz"] == "Ism-familiyangiz?"
    assert env.put(f"{APP}/form-config/questions/nope/full_name", headers=H(HR_TG),
                   json={"uz": "x"}).status_code == 404

    # Tugmalar: noto'g'ri — 422, to'g'ri — saqlanadi, DELETE — standart
    opts = m["groups"]["education"]["options"]
    bad = [dict(o, uz="❌ Bekor qilish") if i == 0 else o for i, o in enumerate(opts)]
    r = env.put(f"{APP}/form-config/choices/education", headers=H(HR_TG), json={"options": bad})
    assert r.status_code == 422 and r.json()["error"]["message"]
    good = [dict(o, uz="🎓 Oliy (bakalavr)") if i == 0 else o for i, o in enumerate(opts)]
    r = env.put(f"{APP}/form-config/choices/education", headers=H(HR_TG), json={"options": good})
    assert r.status_code == 200 and r.json()["data"]["groups"]["education"]["custom"]
    assert env.put(f"{APP}/form-config/choices/nope", headers=H(HR_TG),
                   json={"options": good}).status_code == 404
    r = env.delete(f"{APP}/form-config/choices/education", headers=H(HR_TG))
    assert not r.json()["data"]["groups"]["education"]["custom"]

    # Smenalar
    shifts = m["shifts"] + [{"uz": "🌗 Aralash smena", "ru": "", "hours": ["12-21"]}]
    r = env.put(f"{APP}/form-config/shifts", headers=H(HR_TG), json={"shifts": shifts})
    assert r.status_code == 200 and r.json()["data"]["shifts"][-1]["hours"] == ["12:00 - 21:00"]
    r = env.put(f"{APP}/form-config/shifts", headers=H(HR_TG),
                json={"shifts": [{"uz": "A", "hours": ["salom"]}]})
    assert r.status_code == 422
    assert env.put(f"{APP}/form-config/shifts", headers=H(EMP_TG),
                   json={"shifts": shifts}).status_code == 403
    r = env.delete(f"{APP}/form-config/shifts", headers=H(ADM_TG))
    assert r.status_code == 200 and not r.json()["data"]["shifts_custom"]
