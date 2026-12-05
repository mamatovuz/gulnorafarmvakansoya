"""Telegram Mini App API (/api/v1/app/*) — initData autentifikatsiya, anketalar,
bot bilan umumiy qoralama, rahbar paneli ruxsatlari."""
import base64
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from conftest import run, sql
from test_hr_flows import FakeBot

APP = "/api/v1/app"
TOKEN = "123456:TEST-TOKEN"  # conftest BOT_TOKEN
CAND_TG, MGR_TG, EMP_TG, HR_TG, OTHER_MGR_TG = 880001, 880002, 880003, 880004, 880005
PNG = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00"
    b"\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
    b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82").decode()


def init_data(tg, token=TOKEN, auth_date=None, first_name="Test"):
    fields = {"auth_date": str(auth_date or int(time.time())), "query_id": "AAA",
              "user": json.dumps({"id": tg, "first_name": first_name}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def H(tg, **kw):
    return {"Authorization": f"tma {init_data(tg, **kw)}"}


class UploadBot(FakeBot):
    """send_photo/send_document Telegram kabi file_id qaytaradi."""

    def _msg(self, kind):
        fid = f"{kind.upper()}-{len(self.sent)}"
        media = type("F", (), {"file_id": fid})()
        msg = self._next()
        msg.photo = [media] if kind == "photo" else None
        msg.document = media if kind == "document" else None
        return msg

    async def send_photo(self, chat_id, photo, caption=None, reply_markup=None, **kw):
        self.sent.append({"chat_id": chat_id, "text": caption, "markup": reply_markup})
        return self._msg("photo")

    async def send_document(self, chat_id, document, caption=None, reply_markup=None, **kw):
        self.sent.append({"chat_id": chat_id, "text": caption, "markup": reply_markup})
        return self._msg("document")


@pytest.fixture
def bot(env, monkeypatch):
    from api.routers import miniapp
    b = UploadBot()
    monkeypatch.setattr(miniapp, "get_bot", lambda: b)
    miniapp._hits.clear()   # so'rov chegarasi testlar orasida yig'ilib qolmasin
    return b


def _seed(env):
    sql(env, "INSERT INTO branches (id,name) VALUES (981,'Mini filial'), (982,'Boshqa filial')")
    for uid, tg, name, role, bid in ((8801, CAND_TG, "Nomzod", "candidate", None),
                                     (8802, MGR_TG, "Rahbar", "manager", 981),
                                     (8803, EMP_TG, "Xodim", "pharmacist", None),
                                     (8804, HR_TG, "HR", "hr", None),
                                     (8805, OTHER_MGR_TG, "Boshqa rahbar", "manager", 982)):
        sql(env, "INSERT INTO users (id,tg_id,full_name,role,branch_id) VALUES (?,?,?,?,?)",
            (uid, tg, name, role, bid))
    sql(env, "INSERT INTO employee_profiles (user_id,role,position,branch_id,rest_day) "
             "VALUES (?,?,?,?,?)", (8803, "pharmacist", "Farmatsevt", 981, "Yakshanba"))


def _value_for(step, state):
    """Har savolga to'g'ri javob (schema variantlaridan)."""
    key, opts = step["key"], step.get("options")
    fixed = {"full_name": "Valiyeva Malika", "birth_date": "01.02.1999", "city": "Andijon",
             "district": "Asaka", "address": "Navoiy ko'chasi 5", "prev_salary": "3 000 000",
             "languages": "o'zbek, rus", "reason": "Uyimga yaqin", "phone": "+998 90 111 22 33",
             "parent_phone": "+998901112234", "salary": "4 000 000", "extra": "8 xodim"}
    if key in fixed:
        return fixed[key]
    if key == "branch":
        return str(next(o["id"] for o in opts if o["name"] == "Mini filial"))
    if key == "position_extra":
        pos = state["values"]["position"]
        return step["options_by"]["position"][pos][0]
    if key == "work_hours":
        return step["options_by"]["shift"][state["values"]["shift"]][0]
    return opts[0]


def _fill(env, tg, form, state):
    guard = 0
    while not state["complete"]:
        guard += 1
        assert guard < 40, state["next_step"]
        step = next(s for s in state["steps"] if s["key"] == state["next_step"])
        if step["kind"] in ("photo", "files"):
            r = env.post(f"{APP}/forms/{form}/upload", headers=H(tg),
                         json={"step": step["key"], "filename": "p.png", "mime": "image/png",
                               "data": PNG})
            if step["kind"] == "files" and r.status_code == 200 and \
                    not r.json()["data"]["complete"] and \
                    r.json()["data"]["next_step"] == "passport":
                r = env.post(f"{APP}/forms/{form}/answer", headers=H(tg),
                             json={"step": "passport", "value": "done"})
        elif step["kind"] == "file":
            r = env.post(f"{APP}/forms/{form}/answer", headers=H(tg),
                         json={"step": step["key"], "value": None})
        else:
            r = env.post(f"{APP}/forms/{form}/answer", headers=H(tg),
                         json={"step": step["key"], "value": _value_for(step, state)})
        assert r.status_code == 200, (step["key"], r.json())
        state = r.json()["data"]
    return state


# ======================= AUTENTIFIKATSIYA =======================
def test_auth_requires_valid_signed_init_data(env, bot):
    _seed(env)
    assert env.get(f"{APP}/me").status_code == 401
    assert env.get(f"{APP}/me", headers=H(CAND_TG, token="999:OTHER")).status_code == 401
    old = H(CAND_TG, auth_date=int(time.time()) - 10 * 86400)
    assert env.get(f"{APP}/me", headers=old).status_code == 401
    tampered = {"Authorization": H(CAND_TG)["Authorization"].replace(str(CAND_TG), str(HR_TG))}
    assert env.get(f"{APP}/me", headers=tampered).status_code == 401
    r = env.get(f"{APP}/me", headers=H(CAND_TG))
    assert r.status_code == 200
    me = r.json()["data"]
    assert me["role"] == "candidate" and {"apply", "staff_reg"} <= set(me["sections"])
    assert "manager" not in me["sections"]


def test_unknown_telegram_user_is_registered(env, bot):
    r = env.get(f"{APP}/me", headers=H(889999, first_name="Yangi"))
    assert r.status_code == 200 and r.json()["data"]["role"] == "candidate"
    assert sql(env, "SELECT role FROM users WHERE tg_id=889999")[0]["role"] == "candidate"


# ======================= NOMZOD ARIZASI =======================
def test_apply_full_flow_via_miniapp(env, bot):
    from database.fsm_storage import SQLiteStorage, default_fsm_path
    from aiogram.fsm.storage.base import StorageKey
    import config
    _seed(env)
    state = env.get(f"{APP}/forms/apply", headers=H(CAND_TG)).json()["data"]
    assert state["next_step"] == "full_name" and state["progress"]["done"] == 0

    bad = env.post(f"{APP}/forms/apply/answer", headers=H(CAND_TG),
                   json={"step": "birth_date", "value": "31.02.1999"})
    assert bad.status_code == 422 and bad.json()["error"]["details"]["step"] == "birth_date"

    # Botda ochiq qolgan anketa holati — yuborilgach tozalanishi kerak
    key = StorageKey(bot_id=123456, chat_id=CAND_TG, user_id=CAND_TG)

    async def bot_state(set_it=False):
        st = SQLiteStorage(default_fsm_path(config.DB_PATH))
        try:
            if set_it:
                await st.set_state(key, "Apply:confirm")
            return await st.get_state(key)
        finally:
            await st.close()

    env.portal.call(lambda: bot_state(True))
    state = _fill(env, CAND_TG, "apply", state)
    assert state["answers"]["photo"] == "✅" and state["answers"]["resume"] == "—"
    r = env.post(f"{APP}/forms/apply/submit", headers=H(CAND_TG))
    assert r.status_code == 200, r.json()
    aid = r.json()["data"]["id"]
    app = sql(env, "SELECT full_name, phone, branch_id, photo_file_id FROM applications "
                   "WHERE id=?", (aid,))[0]
    assert app["full_name"] == "Valiyeva Malika" and app["phone"] == "+998901112233"
    assert app["branch_id"] == 981 and app["photo_file_id"].startswith("PHOTO-")
    assert sql(env, "SELECT 1 FROM form_drafts WHERE user_id=8801") == []
    assert env.portal.call(bot_state) is None
    assert any(m["chat_id"] == HR_TG for m in bot.sent)          # HR ga kartochka
    assert any(m["chat_id"] == CAND_TG and m["text"] and "qabul qilindi" in m["text"]
               for m in bot.sent)


def test_incomplete_submit_is_rejected(env, bot):
    _seed(env)
    env.post(f"{APP}/forms/apply/answer", headers=H(CAND_TG),
             json={"step": "full_name", "value": "Valiyeva Malika"})
    r = env.post(f"{APP}/forms/apply/submit", headers=H(CAND_TG))
    assert r.status_code == 422 and "birth_date" in r.json()["error"]["details"]["missing"]


def test_draft_is_shared_between_miniapp_and_bot(env, bot):
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from aiogram.fsm.storage.memory import MemoryStorage
    from handlers import candidate
    from test_hr_flows import FakeMessage
    _seed(env)
    for step, value in (("full_name", "Valiyeva Malika"), ("birth_date", "01.02.1999"),
                        ("gender", "👩 Ayol")):
        assert env.post(f"{APP}/forms/apply/answer", headers=H(CAND_TG),
                        json={"step": step, "value": value}).status_code == 200
    ctx = FSMContext(storage=MemoryStorage(),
                     key=StorageKey(bot_id=1, chat_id=CAND_TG, user_id=CAND_TG))
    msg = FakeMessage(CAND_TG)
    env.portal.call(lambda: candidate._start_apply(msg, ctx))
    # Botda Mini App'dagi javoblardan keyin — shahar savolidan davom etadi
    assert env.portal.call(ctx.get_state) == "Apply:city"


def test_vacancy_prefill_and_restart(env, bot):
    _seed(env)
    sql(env, "INSERT INTO vacancies (id,title,branch_id,is_active) VALUES (?,?,?,1)",
        (9811, "💊 Farmatsevt", 981))
    vacs = env.get(f"{APP}/vacancies", headers=H(CAND_TG)).json()["data"]
    assert any(v["id"] == 9811 for v in vacs)
    st = env.post(f"{APP}/forms/apply/vacancy", headers=H(CAND_TG),
                  json={"vacancy_id": 9811}).json()["data"]
    assert st["answers"]["branch"] == "Mini filial" and st["vacancy"] == 9811
    st = env.post(f"{APP}/forms/apply/restart", headers=H(CAND_TG)).json()["data"]
    assert st["progress"]["done"] == 0 and st["vacancy"] is None


# ======================= XODIM ANKETASI =======================
def test_staff_update_requires_profile_and_submits(env, bot):
    _seed(env)
    assert env.get(f"{APP}/forms/staff_update", headers=H(CAND_TG)).status_code == 403
    st = env.get(f"{APP}/forms/staff_update", headers=H(EMP_TG)).json()["data"]
    st = _fill(env, EMP_TG, "staff_update", st)
    r = env.post(f"{APP}/forms/staff_update/submit", headers=H(EMP_TG))
    assert r.status_code == 200, r.json()
    prof = sql(env, "SELECT passport_front, photo_file_id FROM employee_profiles "
                    "WHERE user_id=8803")[0]
    assert prof["passport_front"] and prof["photo_file_id"]
    # Rol o'zgarmaydi (o'ziga yuqori rol bera olmaydi)
    assert sql(env, "SELECT role FROM users WHERE id=8803")[0]["role"] == "pharmacist"


def test_upload_type_is_sniffed_not_trusted(env, bot):
    _seed(env)
    exe = base64.b64encode(b"MZ\x90\x00 not an image").decode()
    # Mijoz «image/png» desa ham — baytlar rasm emas, rad etiladi
    r = env.post(f"{APP}/forms/apply/upload", headers=H(CAND_TG),
                 json={"step": "photo", "filename": "a.png", "mime": "image/png", "data": exe})
    assert r.status_code == 422
    # PDF rasm savoliga mos emas
    pdf = base64.b64encode(b"%PDF-1.4 test").decode()
    r = env.post(f"{APP}/forms/apply/upload", headers=H(CAND_TG),
                 json={"step": "photo", "mime": "image/png", "data": pdf})
    assert r.status_code == 422
    r = env.post(f"{APP}/forms/apply/upload", headers=H(CAND_TG),
                 json={"step": "full_name", "mime": "image/png", "data": PNG})
    assert r.status_code == 422
    # Haqiqiy PNG — mijoz noto'g'ri mime yozsa ham rasm sifatida qabul qilinadi
    r = env.post(f"{APP}/forms/apply/upload", headers=H(CAND_TG),
                 json={"step": "photo", "mime": "application/pdf", "data": PNG})
    assert r.status_code == 200 and r.json()["data"]["answers"]["photo"] == "✅"


def test_oversized_body_rejected_before_parsing(env, bot):
    r = env.post(f"{APP}/forms/apply/upload", headers={**H(CAND_TG),
                 "Content-Length": str(50 * 1024 * 1024)}, content=b"{}")
    assert r.status_code == 413


def test_rate_limit_on_submit(env, bot, monkeypatch):
    from api.routers import miniapp
    _seed(env)
    monkeypatch.setitem(miniapp.RATE_LIMITS, "submit", (2, 3600))
    codes = [env.post(f"{APP}/forms/apply/submit", headers=H(CAND_TG)).status_code
             for _ in range(3)]
    assert codes == [422, 422, 429]   # to'liq emas, to'liq emas, keyin chegara


def test_existing_employee_cannot_submit_staff_reg(env, bot):
    _seed(env)
    r = env.get(f"{APP}/forms/staff_reg", headers=H(EMP_TG))
    assert r.status_code == 403 and r.json()["error"]["code"] == "not_candidate"
    assert env.get(f"{APP}/forms/apply", headers=H(MGR_TG)).status_code == 403


def test_staff_update_keeps_branch_and_salary(env, bot):
    _seed(env)
    sql(env, "UPDATE employee_profiles SET monthly_salary='4 000 000' WHERE user_id=8803")
    st = env.get(f"{APP}/forms/staff_update", headers=H(EMP_TG)).json()["data"]
    for step, value in (("branch", "982"), ("salary", "9 000 000")):
        st = env.post(f"{APP}/forms/staff_update/answer", headers=H(EMP_TG),
                      json={"step": step, "value": value}).json()["data"]
    st = _fill(env, EMP_TG, "staff_update", st)
    assert env.post(f"{APP}/forms/staff_update/submit", headers=H(EMP_TG)).status_code == 200
    prof = sql(env, "SELECT branch_id, monthly_salary FROM employee_profiles WHERE user_id=8803")[0]
    assert prof == {"branch_id": 981, "monthly_salary": "4 000 000"}
    hr_texts = [m["text"] or "" for m in bot.sent if m["chat_id"] == HR_TG]
    assert any("Boshqa filial" in txt and "9 000 000" in txt for txt in hr_texts)


# ======================= RAHBAR PANELI =======================
def test_manager_panel_permissions_and_plan(env, bot):
    from database import queries as q
    from api.core import now_tk
    _seed(env)
    assert env.get(f"{APP}/manager", headers=H(EMP_TG)).status_code == 403
    today = now_tk().strftime("%Y-%m-%d")
    plan_id = run(env, q.create_dayoff_plan, 981, today, "Dushanba")
    run(env, q.add_dayoff_plan_item, plan_id, 8803, "Xodim", "Farmatsevt", "work")
    home = env.get(f"{APP}/manager", headers=H(MGR_TG)).json()["data"]
    assert home["branch"]["id"] == 981 and home["counts"]["employees"] == 1
    plans = env.get(f"{APP}/manager/plans", headers=H(MGR_TG)).json()["data"]
    item_id = plans[0]["items"][0]["id"]
    # Boshqa filial rahbari bu rejaga tega olmaydi
    r = env.post(f"{APP}/manager/plans/{plan_id}/items/{item_id}/toggle",
                 headers=H(OTHER_MGR_TG))
    assert r.status_code == 403
    r = env.post(f"{APP}/manager/plans/{plan_id}/items/{item_id}/toggle", headers=H(MGR_TG))
    assert r.status_code == 200 and r.json()["data"][0]["items"][0]["status"] == "off"
    r = env.post(f"{APP}/manager/plans/{plan_id}/confirm", headers=H(MGR_TG),
                 json={"force": True})
    assert r.status_code == 200 and r.json()["data"]["confirmed"] is True
    emps = env.get(f"{APP}/manager/employees", headers=H(MGR_TG)).json()["data"]
    assert [e["user_id"] for e in emps] == [8803]


def test_manager_fine_and_vacancy_via_api(env, bot):
    _seed(env)
    r = env.post(f"{APP}/manager/fines", headers=H(OTHER_MGR_TG),
                 json={"user_id": 8803, "amount": "100000", "reason": "Kech"})
    assert r.status_code == 403
    r = env.post(f"{APP}/manager/fines", headers=H(MGR_TG),
                 json={"user_id": 8803, "amount": "100 000", "reason": "Kech qoldi"})
    assert r.status_code == 200
    opts = env.get(f"{APP}/manager/vacancy-options", headers=H(MGR_TG)).json()["data"]
    r = env.post(f"{APP}/manager/vacancy-request", headers=H(MGR_TG),
                 json={"position": opts["positions"][0], "staff_count": "1",
                       "gender": "any", "shift": opts["shifts"][0]})
    assert r.status_code == 200
    rid = r.json()["data"]["id"]
    assert sql(env, "SELECT branch_id FROM manager_requests WHERE id=?", (rid,))[0][
        "branch_id"] == 981


def test_miniapp_page_is_served_for_telegram(env):
    r = env.get("/app/")
    assert r.status_code == 200 and "telegram-web-app.js" in r.text
    csp = r.headers.get("content-security-policy", "")
    assert "web.telegram.org" in csp and "script-src 'self' https://telegram.org" in csp
    assert "connect-src 'self'" in csp
    assert "x-frame-options" not in {k.lower() for k in r.headers}
    # /app ga o'xshash boshqa yo'llar Mini App sarlavhasini olmaydi
    other = env.get("/application-x")
    assert "web.telegram.org" not in other.headers.get("content-security-policy", "")


# ======================= XODIM KABINETI (2-bosqich) =======================
def test_employee_section_profile_and_fines(env, bot):
    _seed(env)
    me = env.get(f"{APP}/me", headers=H(EMP_TG)).json()["data"]
    assert "employee" in me["sections"]
    assert env.get(f"{APP}/employee/profile", headers=H(CAND_TG)).status_code == 403
    p = env.get(f"{APP}/employee/profile", headers=H(EMP_TG)).json()["data"]
    assert p["position"] == "Farmatsevt" and p["rest_day"] == "Yakshanba"
    from api.core import now_tk
    sql(env, "INSERT INTO fines (employee_user_id,branch_id,period,amount,reason,source,created_by) "
             "VALUES (8803,981,?,?,?,?,8802)", (now_tk().strftime("%Y-%m"), "100 000 so'm",
                                                 "Kech qoldi", "manager"))
    f = env.get(f"{APP}/employee/fines", headers=H(EMP_TG)).json()["data"]
    assert len(f["this"]) == 1 and f["this"][0]["source"] == "Filial rahbari"
    assert f["total_this"] == 100000


def test_employee_requests_go_to_hr_with_bot_buttons(env, bot):
    _seed(env)
    r = env.post(f"{APP}/employee/work-hours", headers=H(EMP_TG), json={"value": "abc"})
    assert r.status_code == 422
    r = env.post(f"{APP}/employee/work-hours", headers=H(EMP_TG), json={"value": "9-18"})
    assert r.status_code == 200
    rid = r.json()["data"]["id"]
    assert sql(env, "SELECT requested_hours FROM work_hour_requests WHERE id=?", (rid,))[0][
        "requested_hours"] == "09:00 - 18:00"
    hr_cards = [m for m in bot.sent if m["chat_id"] == HR_TG]
    assert hr_cards and any(b.callback_data == f"hrwh_ok:{rid}"
                            for row in hr_cards[-1]["markup"].inline_keyboard for b in row)
    # Ochiq so'rov bor — ikkinchisi rad etiladi
    assert env.post(f"{APP}/employee/work-hours", headers=H(EMP_TG),
                    json={"value": "10-19"}).status_code == 409
    assert env.post(f"{APP}/employee/raise", headers=H(EMP_TG),
                    json={"value": "6 000 000"}).status_code == 200
    branches = env.get(f"{APP}/employee/transfer-branches", headers=H(EMP_TG)).json()["data"]
    assert 981 not in [b["id"] for b in branches]
    assert env.post(f"{APP}/employee/transfer", headers=H(EMP_TG),
                    json={"branch_id": 982}).status_code == 200
    reqs = env.get(f"{APP}/employee/requests", headers=H(EMP_TG)).json()["data"]
    assert reqs["work_hours"][0]["status"] == "pending"
    assert reqs["transfer"][0]["what"] == "Boshqa filial"


def test_employee_dayoff_request_reaches_manager(env, bot):
    _seed(env)
    bad = env.post(f"{APP}/employee/dayoff", headers=H(EMP_TG),
                   json={"to_day": "Yakshanba", "reason": "x"})
    assert bad.status_code == 422            # hozirgi dam kuni bilan bir xil
    r = env.post(f"{APP}/employee/dayoff", headers=H(EMP_TG),
                 json={"to_day": "Juma", "reason": "Oilaviy"})
    assert r.status_code == 200
    rid = r.json()["data"]["id"]
    assert any(m["chat_id"] == MGR_TG for m in bot.sent)       # filial rahbariga
    assert env.post(f"{APP}/employee/dayoff", headers=H(EMP_TG),
                    json={"to_day": "Juma"}).status_code == 409  # takror
    # Rahbar Mini App'da tasdiqlaydi — profilga yoziladi
    assert env.post(f"{APP}/manager/dayoff-requests/{rid}", headers=H(MGR_TG),
                    json={"approve": True}).status_code == 200
    assert sql(env, "SELECT rest_day FROM employee_profiles WHERE user_id=8803")[0][
        "rest_day"] == "Juma"


def test_employee_message_to_hr_is_escaped(env, bot):
    _seed(env)
    r = env.post(f"{APP}/employee/message", headers=H(EMP_TG),
                 json={"value": "Salom <b>HR</b> & yordam"})
    assert r.status_code == 200
    msg = next(m for m in bot.sent if m["chat_id"] == HR_TG)
    assert "&lt;b&gt;HR&lt;/b&gt; &amp; yordam" in msg["text"]
