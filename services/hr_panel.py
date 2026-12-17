"""HR paneli amallari — bot va Telegram Mini App uchun UMUMIY mantiq.

Har bir amal (services/manager.py dagi kabi): ruxsat → atomik yozuv
(`claim_request`, `approve_staff_reg`, `reject_application_if` ...) → boshqa
HR lardagi eskirgan tugmalarni o'chirish (`close_request_notices`) →
xabarnomalar (botdagi matnlar bilan bir xil). Bot tugmasi va Mini App tugmasi
bir vaqtda bosilsa ham so'rov faqat bir marta ko'rib chiqiladi.

Xato bo'lsa `ActionError(code, message)` (not_found / forbidden / handled / invalid).
"""
from database import queries as q
from database.db import (
    ROLE_ADMIN, ROLE_HR, EMP_STATUS_LABELS, ES_REGULAR, application_status_label,
    request_status_label,
)
import keyboards as kb
from services.manager import ActionError
from utils import (
    safe_send, close_request_notices, handled_alert_text, broadcast_request, esc,
    iso_to_display, probation_bucket, probation_state_label, update_application_channel,
    effective_reject_template, REJECT_REASON_TEMPLATES, employee_state,
)

HR_ROLES = (ROLE_HR, ROLE_ADMIN)


def check_hr(user):
    if not user or user.get("role") not in HR_ROLES:
        raise ActionError("forbidden", "⛔ Bu amal faqat HR bo'limi uchun.")


def _name(user):
    return (user or {}).get("full_name") or "?"


async def _handled(table, rid):
    return ActionError("handled", handled_alert_text(await q.request_handler_info(table, rid)))


# ================= BOSH SAHIFA =================
async def dashboard():
    counts = await q.hr_dashboard_counts()
    try:   # 💬 AI chatlar: yangi javobi / bahosi ko'rilmaganlar
        from database import ai_queries as aq
        counts["ai_unread"] = await aq.unread_chats_count()
    except Exception:
        counts["ai_unread"] = 0
    branches = [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()]
    return {"counts": counts, "branches": branches}


# ================= 🧾 XODIM SO'ROVLARI (staff_regs) =================
def staff_reg_brief(r):
    return {
        "id": r["id"], "full_name": r.get("full_name"), "position": r.get("position"),
        "branch": r.get("branch_name") or r.get("branch_db_name"), "phone": r.get("phone"),
        "status": r.get("status"), "status_label": request_status_label(r.get("status")),
        "created_at": r.get("created_at"), "handled_by": r.get("handled_by_name"),
    }


async def staff_regs(kind="new"):
    """kind: new (yangi) / handled (ko'rib chiqilgan, oxirgi 20) / missing
    (tasdiqlangan, lekin ro'yxatda yo'q)."""
    if kind == "handled":
        rows = await q.list_staff_regs(statuses=("approved", "rejected"), limit=20)
    elif kind == "missing":
        rows = await q.list_staff_regs_missing_profile(limit=30)
    else:
        rows = await q.list_staff_regs(status="new", limit=50)
    return [staff_reg_brief(r) for r in rows]


STAFF_REG_FIELDS = ("full_name", "birth_date", "phone", "parent_phone", "position",
                    "address", "work_hours", "salary", "rest_day", "education", "since",
                    "extra_info", "reject_reason")


async def staff_reg_detail(rid):
    reg = await q.get_staff_reg(rid)
    if not reg:
        raise ActionError("not_found", "So'rov topilmadi.")
    data = staff_reg_brief(reg)
    data.update({k: reg.get(k) for k in STAFF_REG_FIELDS})
    # Pasport/diplom — maxfiy: fayllar Mini App'ga berilmaydi, faqat bor-yo'qligi
    data["has_documents"] = bool(reg.get("passport_front") or reg.get("passport_back")
                                 or reg.get("diploma_file"))
    data["has_photo"] = bool(reg.get("photo_file_id"))
    if reg.get("status") != "new":
        key, line = employee_state(await q.employee_presence(reg["user_id"]))
        data["presence"] = key
    return data


async def approve_staff_reg(bot, user, actor_tg, rid, keep_chat_id=None):
    """✅ Tasdiqlash — status, rol, profil va kadrlar harakati bitta tranzaksiyada."""
    from handlers.staffreg import notify_staff_approved
    check_hr(user)
    reg = await q.get_staff_reg(rid)
    if not reg:
        raise ActionError("not_found", "So'rov topilmadi.")
    if reg.get("status") != "new":
        raise await _handled("staff_regs", rid)
    res = await q.approve_staff_reg(rid, user["id"], allowed=("new",))
    if not res:
        raise await _handled("staff_regs", rid)
    await close_request_notices(bot, "staff_reg", rid, keep_chat_id=keep_chat_id)
    await q.add_log(actor_tg, _name(user), "hodim_tasdiqlandi", f"#{rid}")
    posted = await notify_staff_approved(bot, user, rid, res)
    return {"id": rid, "role": res["role"], "created": res["created"],
            "channel_posted": posted}


async def reject_staff_reg(bot, user, actor_tg, rid, reason, keep_chat_id=None):
    """❌ Rad etish (sabab bilan) — bir marta, atomik."""
    check_hr(user)
    reason = (reason or "").strip()[:1000]
    if not reason:
        raise ActionError("invalid", "Rad etish sababini yozing.")
    reg = await q.get_staff_reg(rid)
    if not reg:
        raise ActionError("not_found", "So'rov topilmadi.")
    if not await q.claim_request("staff_regs", rid, "rejected", user["id"], "new"):
        raise await _handled("staff_regs", rid)
    await close_request_notices(bot, "staff_reg", rid, keep_chat_id=keep_chat_id)
    await q.set_staff_reg_status(rid, "rejected", handled_by=user["id"], reject_reason=reason)
    await q.add_log(actor_tg, _name(user), "hodim_rad", f"#{rid}: {reason}")
    await safe_send(
        bot, reg["user_tg"],
        f"😔 <b>Sizning #{rid} raqamli arizangiz rad etildi.</b>\n\n"
        f"✍️ Sabab: {esc(reason)}\n\n"
        "Savollar bo'lsa HR bo'limi bilan bog'laning.",
    )
    return {"id": rid, "status": "rejected"}


# ================= 📨 XODIM SO'ROVLARI (ish vaqti / filial / maosh / dam) =================
async def pending_requests():
    """HR «So'rovlar» bo'limi — barcha ochiq so'rovlar bitta javobda."""
    hours = await q.list_pending_work_hour_requests(limit=50)
    transfers = await q.list_pending_branch_transfer_requests(limit=50)
    raises = await q.list_pending_raise_requests(limit=50)
    dayoff = await q.list_dayoff_requests(status="new", limit=100)
    return {
        "work_hours": [{
            "id": r["id"], "full_name": r.get("full_name"), "branch": r.get("branch_name"),
            "position": r.get("position"), "current": r.get("current_hours"),
            "requested": r.get("requested_hours"), "created_at": r.get("created_at"),
        } for r in hours],
        "transfers": [{
            "id": r["id"], "full_name": r.get("full_name"), "position": r.get("position"),
            "from_branch": r.get("from_branch_name"), "to_branch": r.get("to_branch_name"),
            "created_at": r.get("created_at"),
        } for r in transfers],
        "raises": [{
            "id": r["id"], "full_name": r.get("full_name"), "branch": r.get("branch_name"),
            "position": r.get("position"), "current": r.get("current_salary"),
            "requested": r.get("requested_amount"), "offered": r.get("offered_amount"),
            "last_offer_by": r.get("last_offer_by"), "created_at": r.get("created_at"),
        } for r in raises],
        "dayoff": [{
            "id": r["id"], "full_name": r.get("full_name"), "branch": r.get("branch_name"),
            "from_day": r.get("from_day"), "to_day": r.get("to_day"),
            "reason": r.get("reason"), "created_at": r.get("created_at"),
        } for r in dayoff],
    }


async def decide_work_hours(bot, user, actor_tg, rid, approve, reason=None,
                            keep_chat_id=None):
    """🕒 Ish vaqti so'rovi: tasdiqlash (profilga yoziladi) yoki sabab bilan rad."""
    from handlers.hrrequest import merge_shift_prefix
    check_hr(user)
    req = await q.get_work_hour_request(rid)
    if not req:
        raise ActionError("not_found", "So'rov topilmadi.")
    if req.get("status") != "pending":
        raise await _handled("work_hour_requests", rid)
    reason = (reason or "").strip()[:1000]
    if not approve and not reason:
        raise ActionError("invalid", "Rad etish sababini yozing.")
    status = "approved" if approve else "rejected"
    if not await q.claim_request("work_hour_requests", rid, status, user["id"], "pending"):
        raise await _handled("work_hour_requests", rid)
    await close_request_notices(bot, "work_hours", rid, keep_chat_id=keep_chat_id)
    if approve:
        new_hours = merge_shift_prefix(req.get("current_hours"), req.get("requested_hours"))
        await q.update_work_hours(req["user_id"], new_hours)
        await q.close_work_hour_request(rid, "approved", handled_by=user["id"])
        await q.add_log(actor_tg, _name(user), "ish_vaqti_tasdiq", f"#{rid}: {new_hours}")
        if req.get("user_tg"):
            await safe_send(
                bot, req["user_tg"],
                "✅ <b>Ish vaqtingiz o'zgartirildi!</b>\n\n"
                f"🕒 Yangi ish vaqtingiz: <b>{esc(new_hours)}</b>\n\n"
                "Ish vaqti eslatmalari shu vaqtga moslashtiriladi.",
            )
        return {"id": rid, "status": status, "hours": new_hours, "req": req}
    await q.close_work_hour_request(rid, "rejected", reason=reason, handled_by=user["id"])
    await q.add_log(actor_tg, _name(user), "ish_vaqti_rad", f"#{rid}")
    if req.get("user_tg"):
        await safe_send(
            bot, req["user_tg"],
            "😔 <b>Ish vaqtini o'zgartirish so'rovi rad etildi.</b>\n\n"
            f"🕒 So'ragan vaqtingiz: {esc(req.get('requested_hours') or '-')}\n"
            f"✍️ Sabab: {esc(reason)}",
        )
    return {"id": rid, "status": status, "hours": None, "req": req}


async def decide_transfer(bot, user, actor_tg, rid, approve, keep_chat_id=None):
    """🏢 Filial o'zgartirish so'rovi: tasdiq — filial almashadi, kadrlar harakati
    yoziladi, ikkala filial rahbari xabardor qilinadi."""
    from handlers.branchtransfer import NOTICE_KIND, _notify_branch_managers
    check_hr(user)
    req = await q.get_branch_transfer_request(rid)
    if not req:
        raise ActionError("not_found", "So'rov topilmadi.")
    if req.get("status") != "pending":
        raise await _handled("branch_transfer_requests", rid)
    status = "approved" if approve else "rejected"
    if not await q.claim_request("branch_transfer_requests", rid, status, user["id"],
                                 "pending"):
        raise await _handled("branch_transfer_requests", rid)
    await close_request_notices(bot, NOTICE_KIND, rid, keep_chat_id=keep_chat_id)
    to_name = esc(req.get("to_branch_name") or "-")
    if approve:
        await q.set_employee_branch(req["user_id"], req["to_branch_id"])
        await q.close_branch_transfer_request(rid, "approved", handled_by=user["id"])
        # Kadrlar harakati (IT hisoboti): filial o'zgardi
        await q.add_hr_event(
            "transferred", user_id=req["user_id"], full_name=req.get("full_name"),
            old_value=req.get("from_branch_name"), new_value=req.get("to_branch_name"),
            branch_id=req.get("to_branch_id"), details=f"filial so'rovi #{rid}",
            created_by=user["id"],
        )
        await q.add_log(actor_tg, _name(user), "filial_tasdiq",
                        f"#{rid}: {req.get('to_branch_name')}")
        if req.get("user_tg"):
            await safe_send(bot, req["user_tg"],
                            "✅ <b>Filialingiz o'zgartirildi!</b>\n\n"
                            f"🏢 Yangi filialingiz: <b>{to_name}</b>")
        await _notify_branch_managers(bot, req)
    else:
        await q.close_branch_transfer_request(rid, "rejected", handled_by=user["id"])
        await q.add_log(actor_tg, _name(user), "filial_bekor", f"#{rid}")
        if req.get("user_tg"):
            await safe_send(bot, req["user_tg"],
                            "😔 <b>Filialni o'zgartirish so'rovingiz bekor qilindi.</b>\n\n"
                            f"🏢 So'ragan filialingiz: {to_name}\n"
                            "Savollaringiz bo'lsa HR bo'limiga murojaat qiling.")
    return {"id": rid, "status": status, "req": req}


RAISE_ACTIONS = ("approve", "reject", "offer")
RAISE_WAITING_TEXT = "HR taklif bergan — xodimning javobi kutilmoqda. Faqat rad etish mumkin."


def raise_waiting_employee(req):
    """Oxirgi taklif HR niki va so'rov ochiq — xodim javobi kutilmoqda."""
    return bool(req) and req.get("status") == "pending" and req.get("last_offer_by") == "hr"


async def decide_raise(bot, user, actor_tg, rid, action, value=None, keep_chat_id=None):
    """💸 Maosh so'rovi: approve — so'ralgan summa tasdiqlanadi; reject — sabab
    bilan rad; offer — HR o'z summasini taklif qiladi (xodim botda javob beradi)."""
    check_hr(user)
    if action not in RAISE_ACTIONS:
        raise ActionError("invalid", "Noma'lum amal.")
    req = await q.get_raise_request(rid)
    if not req:
        raise ActionError("not_found", "So'rov topilmadi.")
    if req.get("status") != "pending":
        raise await _handled("salary_raise_requests", rid)
    # HR taklif bergan — navbat xodimda. Bu paytda so'ralgan summani tasdiqlash yoki
    # yana taklif berish kelishuvni buzadi. Rad etish (eskirgan so'rovni yopish) mumkin.
    if action != "reject" and raise_waiting_employee(req):
        raise ActionError("handled", RAISE_WAITING_TEXT)
    value = (value or "").strip()[:1000]
    if action == "offer":
        if not any(c.isdigit() for c in value) or len(value) > 40:
            raise ActionError("invalid", "Taklif summasini raqam bilan yozing. Masalan: 4 500 000")
        if not await q.set_raise_offer(rid, value, "hr"):   # atomik
            raise await _handled("salary_raise_requests", rid)
        # So'rovni HR o'z qo'liga oldi — qolganlaridagi xabar keraksiz
        await close_request_notices(bot, "raise", rid, keep_chat_id=keep_chat_id)
        await q.add_log(actor_tg, _name(user), "maosh_taklif", f"#{rid}: {value}")
        if req.get("user_tg"):
            await safe_send(
                bot, req["user_tg"],
                "💬 <b>Maosh bo'yicha taklif</b>\n\n"
                "Maosh oshirish so'rovingizdagi summa biroz to'g'ri kelmadi. "
                "Biz sizga quyidagi maoshni taklif qila olamiz:\n\n"
                f"💰 <b>{esc(value)}</b>\n\n"
                "Rozimisiz yoki o'z summangizni taklif qilasizmi?",
                reply_markup=kb.emp_raise_counter_kb(rid),
            )
        return {"id": rid, "status": "pending", "offered": value, "req": req}
    if action == "reject" and not value:
        raise ActionError("invalid", "Rad etish sababini yozing.")
    status = "agreed" if action == "approve" else "rejected"
    if not await q.claim_request("salary_raise_requests", rid, status, user["id"], "pending"):
        raise await _handled("salary_raise_requests", rid)
    await close_request_notices(bot, "raise", rid, keep_chat_id=keep_chat_id)
    if action == "approve":
        final = req.get("requested_amount")
        await q.agree_raise(rid, final, handled_by=user["id"])
        await q.update_monthly_salary(req["user_id"], final)
        await q.add_log(actor_tg, _name(user), "maosh_tasdiq", f"#{rid}: {final}")
        if req.get("user_tg"):
            await safe_send(
                bot, req["user_tg"],
                "🎉 <b>Tabriklaymiz!</b>\n\n"
                "Maosh oshirish so'rovingiz HR bo'limi tomonidan tasdiqlandi.\n"
                f"💰 Yangi maoshingiz: <b>{esc(final or '-')}</b>",
            )
        return {"id": rid, "status": status, "final": final, "req": req}
    await q.reject_raise(rid, value, handled_by=user["id"])
    await q.add_log(actor_tg, _name(user), "maosh_rad", f"#{rid}")
    if req.get("user_tg"):
        await safe_send(bot, req["user_tg"],
                        "😔 <b>Maosh o'zgartirish so'rovi rad etildi</b>\n\n"
                        f"Sababi: {esc(value)}")
    return {"id": rid, "status": status, "req": req}


# ================= 🧪 SINOV MUDDATI PANELI =================
PROBATION_BUCKETS = ("soon", "active", "awaiting", "ended")


async def probation_buckets(branch_id=None, limit=1000):
    """Toifalar: yaqinda tugaydi / sinovda / ishga kelishi kutilmoqda / tugagan.
    Filial va chegara SQL da qo'llanadi."""
    rows = await q.list_probations(statuses=("awaiting", "active", "finished"),
                                   limit=limit, branch_id=branch_id)
    buckets = {key: [] for key in PROBATION_BUCKETS}
    for p in rows:
        bucket = probation_bucket(p)
        if bucket not in buckets:
            continue
        # Faol/tugagan, lekin xodim ro'yxatda yo'q — bo'shatilgan (eski yozuv)
        if bucket != "awaiting" and not p.get("has_profile"):
            continue
        buckets[bucket].append(p)
    buckets["awaiting"].sort(key=lambda p: (p.get("start_date") or "", p["id"]))
    # Eng oxirgi tugaganlari birinchi — yangi «tugadi» xabari kelgan xodim tepada
    buckets["ended"].sort(key=lambda p: (p.get("end_date") or "", p["id"]), reverse=True)
    return buckets


def probation_brief(p):
    return {
        "id": p["id"], "full_name": p.get("full_name"), "position": p.get("position"),
        "branch": p.get("branch_name"), "kind": p.get("kind"), "status": p.get("status"),
        "state": probation_state_label(p), "start_date": iso_to_display(p.get("start_date")),
        "end_date": iso_to_display(p.get("end_date")), "days": p.get("days"),
        "shift": p.get("shift"),
    }


async def make_permanent(bot, user, actor_tg, pid):
    """✅ Doimiy xodim qilish (sinov/o'rganish muvaffaqiyatli) — atomik."""
    check_hr(user)
    if not await q.probation_make_permanent(pid, user["id"]):
        p = await q.get_probation(pid)
        if not p:
            raise ActionError("not_found", "Yozuv topilmadi.")
        who = p.get("decided_by_name")
        raise ActionError("handled", (f"Allaqachon ko'rib chiqilgan: {probation_state_label(p)}"
                                      + (f" — {who}" if who else ""))[:200])
    p = await q.get_probation(pid)
    await q.add_log(actor_tg, _name(user), "sinov_doimiy",
                    f"muddat #{pid} · {p.get('full_name')}")
    if p.get("employee_tg"):
        await safe_send(
            bot, p["employee_tg"],
            "🎉 <b>Tabriklaymiz!</b>\n\n"
            f"Siz {'o`rganish' if p.get('kind') == 'learner' else 'sinov'} muddatini "
            "muvaffaqiyatli o'tdingiz va <b>doimiy xodim</b> sifatida qabul "
            "qilindingiz. Omad! 🌿",
        )
    for tid in await q.branch_manager_tg_ids(p.get("branch_id")):
        await safe_send(
            bot, tid,
            f"✅ <b>{esc(p.get('full_name') or '-')}</b> sinov muddatini o'tdi va doimiy "
            f"xodim qilindi (HR: {esc(_name(user))}).",
        )
    return p


async def nudge_manager(bot, user, pid):
    """🔔 «Ishga keldi?» so'rovini filial rahbariga qayta yuborish."""
    check_hr(user)
    p = await q.get_probation(pid)
    if not p or p.get("status") != "awaiting":
        raise ActionError("handled", "Bu xodim endi kutilayotganlar ro'yxatida emas.")
    manager_ids = await q.branch_manager_tg_ids(p.get("branch_id"))
    if not manager_ids:
        raise ActionError("invalid", "Bu filialga rahbar biriktirilmagan — «✅ Ishga keldi» "
                                     "tugmasi bilan o'zingiz tasdiqlang.")
    # Eski so'rov xabarlari yopilib, yangisi yuboriladi
    await close_request_notices(bot, "prob_arrival", pid)
    noun = "o'rganuvchi" if p.get("kind") == "learner" else "sinov muddati"
    sent = await broadcast_request(
        bot, "prob_arrival", pid, manager_ids,
        f"🔔 <b>Eslatma: {noun} xodimi ishga keldimi?</b>\n\n"
        f"👤 <b>{esc(p.get('full_name') or '-')}</b>\n"
        f"💼 Lavozim: {esc(p.get('position') or '-')}\n"
        f"🏢 Filial: {esc(p.get('branch_name') or '-')}\n"
        f"📅 Ishga chiqishi kerak edi: <b>{iso_to_display(p.get('start_date'))}</b>\n\n"
        "Kelgan bo'lsa «✅ Ishga keldi» ni bosing — shundagina u xodimlar "
        "ro'yxatiga qo'shiladi. Kelmagan bo'lsa «❌ Kelmadi» ni bosing.",
        reply_markup=kb.probation_arrival_kb(pid),
    )
    if not sent:
        raise ActionError("invalid", "Rahbarga yetib bormadi (botni bloklagan bo'lishi "
                                     "mumkin) — o'zingiz tasdiqlang.")
    return sent


# ================= 👥 XODIMLAR (qidiruv + profil) =================
def employee_brief(p):
    st = p.get("emp_status") or ES_REGULAR
    return {
        "user_id": p["user_id"], "full_name": p.get("full_name"), "position": p.get("position"),
        "branch_id": p.get("branch_id"), "branch": p.get("branch_name"),
        "role": p.get("role"), "phone": p.get("phone"), "emp_status": st,
        "emp_status_label": EMP_STATUS_LABELS.get(st, st),
    }


PROFILE_FIELDS = ("full_name", "position", "role", "branch_id", "branch_name", "phone",
                  "parent_phone", "username", "birth_date", "address", "work_hours",
                  "rest_day", "shift", "education", "monthly_salary", "since", "extra_info",
                  "uniform_status", "created_at", "updated_at")


def employee_profile(p):
    data = {k: p.get(k) for k in PROFILE_FIELDS}
    st = p.get("emp_status") or ES_REGULAR
    data.update(user_id=p["user_id"], emp_status=st,
                emp_status_label=EMP_STATUS_LABELS.get(st, st),
                has_documents=bool(p.get("passport_front") or p.get("diploma_file")),
                has_photo=bool(p.get("photo_file_id")),
                update_required=bool(p.get("update_required")))
    return data


# ---------- 🔎 Xodim qidiruvi filtrlari ----------
# Botdagi «🔍 Xodim qidirish» (ism / filial / lavozim) + «👕 Forma nazorati»,
# «🎓 Diplom statistikasi», sinov paneli maqomi va «filiali yo'q» ro'yxatlari bitta joyda.
UNIFORM_FILTERS = {"yes": "👕 Forma bor", "no": "🚫 Forma yo'q", "unknown": "➖ Forma noma'lum"}
DIPLOMA_FILTERS = {"yes": "🎓 Diplomi bor", "no": "❌ Diplomi yo'q", "unknown": "➖ Ko'rsatilmagan"}
SEARCH_LIMIT = 200


def _filter_roles():
    roles = list(kb.EMP_MANAGE_ROLES)
    if not any(r == "tech" for r, _ in roles):
        roles.append(("tech", "🔧 Texnik xodim"))
    return roles


async def employee_filter_options():
    """Mini App qidiruv filtrlari uchun variantlar (HR, admin, direktor, moliya)."""
    return {
        "roles": [{"value": r, "label": label} for r, label in _filter_roles()],
        "statuses": [{"value": k, "label": v} for k, v in EMP_STATUS_LABELS.items()],
        "uniforms": [{"value": k, "label": v} for k, v in UNIFORM_FILTERS.items()],
        "diplomas": [{"value": k, "label": v} for k, v in DIPLOMA_FILTERS.items()],
        "branches": [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()],
    }


def emp_filter_kwargs(role=None, status=None, uniform=None, diploma=None):
    """So'rovdagi filtr qiymatlarini tekshiradi → `q.search_employees` argumentlari."""
    def pick(value, allowed, what):
        value = (value or "").strip() or None
        if value and value not in allowed:
            raise ActionError("invalid", f"Noma'lum {what}: {value}")
        return value
    return {
        "role": pick(role, {r for r, _ in _filter_roles()}, "lavozim"),
        "emp_status": pick(status, EMP_STATUS_LABELS, "maqom"),
        "uniform": pick(uniform, UNIFORM_FILTERS, "forma holati"),
        "diploma": pick(diploma, DIPLOMA_FILTERS, "diplom holati"),
    }


async def search_employees(text=None, branch_id=None, role=None, no_branch=False, limit=SEARCH_LIMIT,
                           status=None, uniform=None, diploma=None):
    """`branch_id=0` — filiali biriktirilmagan xodimlar."""
    text = (text or "").strip()[:100] or None
    if branch_id == 0:
        no_branch, branch_id = True, None
    rows = await q.search_employees(text=text, branch_id=branch_id or None, no_branch=no_branch,
                                    limit=limit, **emp_filter_kwargs(role, status, uniform, diploma))
    return [employee_brief(p) for p in rows]


async def employee_detail(uid):
    p = await q.get_employee_profile(uid)
    if not p:
        raise ActionError("not_found", "Xodim topilmadi.")
    return employee_profile(p)


# ================= 🧑‍💼 ISHDAN BO'SHAGANLAR (faqat ko'rish) =================
async def dismissed(search=None, branch_id=None):
    rows = await q.list_dismissed_employees(branch_id=branch_id or None,
                                            search=(search or "").strip()[:100] or None,
                                            limit=100)
    return [{
        "id": r["id"], "user_id": r.get("user_id"), "full_name": r.get("full_name"),
        "branch": r.get("branch_name"), "branch_id": r.get("branch_id"),
        "position": r.get("position"),
        "phone": r.get("phone"), "reason": r.get("reason"),
        "dismissed_at": r.get("dismissed_at"), "monthly_salary": r.get("monthly_salary"),
    } for r in rows]


# ================= 📥 ARIZALAR (ko'rish + rad etish) =================
APP_STATUSES = ("new", "interview", "waiting", "accepted", "rejected")
# Mini App'da faqat shu holatdagi arizani rad etish mumkin (qabul qilinganini
# rad etish xodimni ro'yxatdan chiqarmaydi — u botda ko'rib chiqiladi)
APP_REJECTABLE = ("new", "interview", "waiting")


def application_brief(a):
    return {
        "id": a["id"], "full_name": a.get("full_name"), "position": a.get("vacancy_title"),
        "branch": a.get("branch_name"), "phone": a.get("phone"), "status": a.get("status"),
        "status_label": application_status_label(a), "created_at": a.get("created_at"),
    }


APP_FIELDS = ("birth_date", "gender", "city", "district", "address", "position_extra",
              "shift", "education", "exp_years", "prev_years", "marital", "children",
              "prev_salary", "expected_salary", "languages", "computer_level",
              "work_intent", "reason", "hr_comment", "offered_salary", "accept_kind",
              "reject_reason")


async def applications(status="new", limit=50):
    status = status if status in APP_STATUSES else None
    return [application_brief(a) for a in await q.list_applications(status=status,
                                                                     limit=limit)]


def reject_templates():
    out = [{"key": key, "label": label} for key, (label, _text) in
           REJECT_REASON_TEMPLATES.items()]
    out += [{"key": "lat", "label": "📄 Standart javob (lotincha)"},
            {"key": "cyr", "label": "📄 Стандарт жавоб (кириллча)"}]
    return out


async def application_detail(aid):
    from services import hiring
    a = await q.get_application(aid)
    if not a:
        raise ActionError("not_found", "Ariza topilmadi.")
    data = application_brief(a)
    data.update({k: a.get(k) for k in APP_FIELDS})
    status = a.get("status")
    data["handled_by"] = a.get("handled_by_name")
    data["handled_at"] = a.get("handled_at")
    data["has_resume"] = bool(a.get("resume_file_id"))
    data["has_photo"] = bool(a.get("photo_file_id"))
    data["has_tg"] = bool(a.get("applicant_tg"))
    data["favorite"] = bool(a.get("favorite"))
    data["can_reject"] = status in APP_REJECTABLE
    data["can_wait"] = status in hiring.WAITABLE
    data["can_interview"] = status in hiring.INVITABLE
    data["can_accept"] = status in hiring.ACCEPTABLE
    data["can_reaccept"] = status == "accepted"
    # 💰 Oylik kelishuvi: none / hr_offered / candidate_offered / agreed
    data["salary"] = {"state": hiring.salary_state(a), "amount": a.get("offered_salary")}
    data["interview"] = hiring.interview_brief(await q.latest_interview_for_app(aid))
    data["accept"] = hiring.accept_options(a)
    if status == "accepted":
        pres = await q.employee_presence(a["user_id"])
        key, _line = employee_state(pres)
        prob = pres.get("probation") or {}
        data["presence"] = {
            "key": key, "probation_id": prob.get("id"),
            "probation_state": probation_state_label(prob) if prob else None,
            "start_date": iso_to_display(prob.get("start_date")) if prob else None,
            "end_date": iso_to_display(prob.get("end_date")) if prob else None,
        }
    return data


async def reject_application(bot, user, actor_tg, aid, template=None, reason=None,
                             allowed=APP_REJECTABLE):
    """❌ Arizani rad etish: tayyor javob (template) yoki HR yozgan sabab.
    Nomzodga javob boradi, kanaldagi post holati yangilanadi. Atomik — ikki
    marta bosilsa ham nomzodga bitta javob boradi."""
    check_hr(user)
    a = await q.get_application(aid)
    if not a:
        raise ActionError("not_found", "Ariza topilmadi.")
    # Nomzodga FAQAT javob matnining o'zi boradi va kartasida ham shu ko'rinadi;
    # qaysi tayyor javob tanlangani — alohida (reject_reason, faqat HR uchun)
    if template in REJECT_REASON_TEMPLATES:
        label, notice = REJECT_REASON_TEMPLATES[template]
        saved, html, why = notice, esc(notice), label
    elif template in ("lat", "cyr"):
        label, notice = await effective_reject_template(template)
        saved, html, why = notice, esc(notice), f"📄 Standart javob ({label})"
    else:
        reason = (reason or "").strip()[:1000]
        if not reason:
            raise ActionError("invalid", "Tayyor javobni tanlang yoki sababni yozing.")
        title = a.get("vacancy_title") or "-"
        tail = ("\n\nBoshqa vakansiyalarga ariza topshirishingiz mumkin. "
                "Omad tilaymiz!")
        head = "😔 «{}» vakansiyasi bo'yicha arizangiz bu safar ma'qullanmadi."
        saved = head.format(title) + (f"\n\nSabab: {reason}" if reason != "-" else "") + tail
        html = esc(saved)
        why = reason if reason != "-" else None
    if not await q.reject_application_if(aid, user["id"], saved, allowed=allowed,
                                         reason=why):
        fresh = await q.get_application(aid) or a
        raise ActionError("handled", f"Bu ariza allaqachon ko'rib chiqilgan: "
                                     f"{application_status_label(fresh)}"[:200])
    a = await q.get_application(aid)
    await update_application_channel(bot, a)
    await q.add_log(actor_tg, _name(user), "ariza_rad", f"Ariza #{aid}")
    delivered = False
    if a.get("applicant_tg"):
        delivered = await safe_send(bot, a["applicant_tg"], html)
    return {"id": aid, "status": "rejected", "delivered": bool(delivered)}


# ================= 📨 RAHBAR SO'ROVLARI (➕ xodim kerak / 🔧 texnik nosozlik) =================
MR_STATUSES = ("new", "accepted", "closed", "all")


def manager_request_brief(r):
    return {
        "id": r["id"], "kind": r.get("kind"), "title": r.get("title"),
        "details": r.get("details"), "staff_count": r.get("staff_count"),
        "shift": r.get("shift"), "experience": r.get("experience"), "gender": r.get("gender"),
        "branch": r.get("branch_name"), "manager": r.get("manager_name"),
        "status": r.get("status"), "status_label": request_status_label(r.get("status")),
        "created_at": r.get("created_at"),
    }


async def manager_requests(status="new", limit=40):
    """Rahbarlardan kelgan so'rovlar; texnik bo'lsa — topshiriq tafsiloti bilan."""
    if status not in MR_STATUSES:
        raise ActionError("invalid", "Noma'lum holat.")
    rows = await q.list_manager_requests(status=None if status == "all" else status, limit=limit)
    out = []
    for r in rows:
        item = manager_request_brief(r)
        if r.get("kind") == "technical":
            task = await q.get_tech_task_by_request(r["id"])
            if task:
                item.update(task_id=task["id"],
                            category=task.get("category"), deadline=task.get("deadline"),
                            urgent=(task.get("priority") or "") == "urgent",
                            task_status=task.get("status"),
                            has_media=bool(task.get("src_message_id")
                                           and (task.get("kind") or "") != "📝 Matn"))
        out.append(item)
    return out


async def _assign_tech_task(bot, user, actor_tg, req, rid):
    """Texnik nosozlik tasdiqlandi: barcha texniklarga (media bilan) yuboriladi,
    kanalga ochiq kartochka. {"task_id", "delivered"} qaytaradi."""
    from database.db import ROLE_TECH
    from utils import post_open_tech_task_to_channel, tech_task_text
    task = await q.get_tech_task_by_request(rid)
    if not task:
        return {"task_id": None, "delivered": 0}
    tid = task["id"]
    await q.approve_tech_task(tid, user["id"])          # pending_hr -> assigned (atomik)
    task = await q.get_tech_task(tid)
    tech_ids = set(await q.all_user_tg_ids(role=ROLE_TECH))
    if not tech_ids:
        await q.add_log(actor_tg, _name(user), "texnik_tasdiq_texniksiz", f"#{rid}")
        return {"task_id": tid, "delivered": 0}
    header = tech_task_text(task, for_tech=True) + (
        "\n\n📎 Muammo tafsiloti (rasm/fayl) quyida 👇\n"
        "Ishni boshlaganingizda va tugatganingizda tugmalarni bosing."
    )
    markup = kb.tech_task_actions_kb(tid, "assigned")
    delivered = 0
    for chat in tech_ids:
        try:
            msg = await bot.send_message(chat, header, reply_markup=markup)
        except Exception:
            continue
        delivered += 1
        if task.get("src_chat_id") and task.get("src_message_id"):
            try:
                await bot.copy_message(chat_id=chat, from_chat_id=task["src_chat_id"],
                                       message_id=task["src_message_id"])
            except Exception:
                pass
        try:   # kim olsa — qolganlaridagi tugmalar o'chadi
            await q.add_request_notice("tech_task", tid, chat, msg.message_id)
        except Exception:
            pass
    await q.add_log(actor_tg, _name(user), "texnik_topshiriq_yuborildi",
                    f"#{rid} -> {delivered} texnik")
    await post_open_tech_task_to_channel(bot, tid)
    return {"task_id": tid, "delivered": delivered}


async def _open_vacancy(bot, user, req, rid):
    """«➕ Xodim kerak» qabul qilindi: vakansiya ochiladi va kanalga joylanadi.
    (vacancy_id, kanal holati: "posted" | "failed" | "no_channel") qaytaradi."""
    from utils import post_vacancy_to_channel
    shift = req.get("shift") or "Kelishiladi"
    work_time = shift
    if "(" in shift and ")" in shift:
        work_time = shift[shift.find("(") + 1:shift.find(")")].strip()
    req_lines = [f"Kerakli soni: {req.get('staff_count') or '-'} nafar"]
    if req.get("experience"):
        req_lines.append(f"Tajriba: {req['experience']}")
    if req.get("details"):
        req_lines.append(req["details"])
    vid = await q.add_vacancy({
        "title": req.get("title") or "Yangi xodim", "branch_id": req.get("branch_id"),
        "job_type": "Filial rahbari so'rovi", "shift": shift, "salary": "Kelishiladi",
        "work_time": work_time, "staff_count": req.get("staff_count"),
        "experience": req.get("experience"), "gender": req.get("gender"),
        "manager_request_id": rid, "requirements": "\n".join(req_lines),
        "responsibilities": "HR suhbatida aniqlanadi.",
        "conditions": f"Rahbar so'rovi #{rid} asosida ochildi.", "is_active": True,
    }, created_by=user["id"])
    from services import ai_insights
    await ai_insights.notify_vacancy_matches(bot, vid)
    channel = await q.get_setting("vacancy_channel") or await q.get_setting("secret_channel")
    if not channel:
        return vid, "no_channel"
    chat_id, msg_id = await post_vacancy_to_channel(bot, channel, await q.get_vacancy(vid))
    if msg_id:
        await q.set_vacancy_channel(vid, chat_id, msg_id)
        return vid, "posted"
    return vid, "failed"


async def decide_manager_request(bot, user, actor_tg, rid, accept, keep_chat_id=None):
    """✅ Qabul (vakansiya ochish / texnikka yuborish) yoki ❌ yopish — ATOMIK.
    Natija: {"id", "kind", "status", "vacancy_id"?, "channel"?, "delivered"?}."""
    check_hr(user)
    req = await q.get_manager_request(rid)
    if not req:
        raise ActionError("not_found", "So'rov topilmadi.")
    status = "accepted" if accept else "closed"
    if not await q.claim_request("manager_requests", rid, status, user["id"], "new"):
        raise await _handled("manager_requests", rid)
    await close_request_notices(bot, "manager_request", rid, keep_chat_id=keep_chat_id)
    out = {"id": rid, "kind": req.get("kind"), "status": status}
    if not accept:
        if req.get("kind") == "technical":
            task = await q.get_tech_task_by_request(rid)
            if task and task.get("status") in ("pending_hr", "assigned"):
                await q.set_tech_task_status(task["id"], "closed")
                await close_request_notices(bot, "tech_task", task["id"])
        await q.add_log(actor_tg, _name(user), "rahbar_sorovi_yopildi", f"#{rid}")
        await safe_send(bot, req.get("manager_tg"), f"❌ Siz yuborgan so'rov #{rid} yopildi.")
        return out
    if req.get("kind") == "technical":
        res = await _assign_tech_task(bot, user, actor_tg, req, rid)
        out.update(res)
        await safe_send(
            bot, req.get("manager_tg"),
            f"✅ Siz yuborgan texnik nosozlik (#{rid}) HR tomonidan tasdiqlandi va "
            "texnik xodimga yuborildi. Ish tugagach sizdan uni baholash so'raladi.")
        return out
    extra = ""
    if req.get("kind") == "vacancy":
        vid, channel = await _open_vacancy(bot, user, req, rid)
        out.update(vacancy_id=vid, channel=channel)
        extra = f"\n💼 Vakansiya ochildi: #{vid}"
        if channel == "posted":
            extra += " · 📣 kanalga joylandi"
        elif channel == "failed":
            extra += " · ⚠️ kanalga joylab bo'lmadi (botni kanalga admin qiling)"
    await q.add_log(actor_tg, _name(user), "rahbar_sorovi_qabul", f"#{rid}")
    await safe_send(bot, req.get("manager_tg"),
                    f"✅ Siz yuborgan so'rov #{rid} HR tomonidan qabul qilindi.{extra}")
    out["extra"] = extra
    return out


# ================= 📢 XABARNOMA (matn) =================
BROADCAST_TARGETS = ("all", "staff", "candidate", "manager", "branch")


async def broadcast_recipients(target, branch_id=None):
    """(tg_id -> ism, yorliq). Bot «📢 Xabarnoma» bilan bir xil guruhlar."""
    names = {}
    if target == "branch":
        if not branch_id:
            raise ActionError("invalid", "Filialni tanlang.")
        profiles = await q.search_employees(branch_id=branch_id, limit=None)
        names = {p["tg_id"]: p.get("full_name") for p in profiles if p.get("tg_id")}
        br = await q.get_branch(branch_id)
        return names, f"filial: {br['name'] if br else branch_id}"
    if target == "staff":
        profiles = await q.search_employees(limit=None)
        names = {p["tg_id"]: p.get("full_name") for p in profiles if p.get("tg_id")}
        return names, "barcha xodimlar"
    if target == "all":
        return {tid: None for tid in await q.all_user_tg_ids()}, "barchaga"
    if target in ("candidate", "manager"):
        return {tid: None for tid in await q.all_user_tg_ids(role=target)}, f"rol: {target}"
    raise ActionError("invalid", "Kimga yuborilishini tanlang.")


async def prepare_broadcast(user, target, text, branch_id=None, trust=False):
    """Tekshiruv + qabul qiluvchilar. Yuborish `run_broadcast` da (fon vazifa)."""
    check_hr(user)
    text = (text or "").strip()
    if len(text) < 2:
        raise ActionError("invalid", "Xabar matnini yozing.")
    if len(text) > 3500:
        raise ActionError("invalid", "Xabar juda uzun (maks. 3500 belgi).")
    names, label = await broadcast_recipients(target, branch_id)
    if not names:
        raise ActionError("invalid", "Bu guruhda foydalanuvchi topilmadi.")
    notice_id = None
    if trust:
        notice_id = await q.create_trust_notice(text[:120], label, user["id"], _name(user))
    return {"names": names, "label": label, "text": text, "notice_id": notice_id,
            "count": len(names)}


async def run_broadcast(bot, user, actor_tg, job):
    """Xabarni yuboradi (ishonch xabari — «✅ Ko'rib chiqdim» tugmasi bilan) va
    natijani HR ning o'z chatiga yozadi."""
    body = esc(job["text"])
    markup = kb.trust_ack_kb(job["notice_id"]) if job["notice_id"] else None
    ok = 0
    for tid, name in job["names"].items():
        try:
            sent = await bot.send_message(tid, body, reply_markup=markup)
        except Exception:
            continue
        ok += 1
        if job["notice_id"]:
            try:
                await q.add_trust_notice_read(job["notice_id"], tid, sent.message_id, name)
            except Exception:
                pass
    if job["notice_id"]:
        await q.set_trust_notice_total(job["notice_id"], ok)
    await q.add_log(actor_tg, _name(user), "ishonch_xabari" if job["notice_id"] else "xabarnoma",
                    f"{job['label']}: {ok} ta (ilova)")
    await safe_send(
        bot, actor_tg,
        ("🔐 <b>Ishonch xabari yuborildi</b>" if job["notice_id"] else
         "✅ <b>Xabarnoma yakunlandi</b>") +
        f"\n\n🎯 Qabul qiluvchilar: <b>{esc(job['label'])}</b>\n"
        f"✅ Yuborildi: <b>{ok}</b> ta\n❌ Yuborilmadi: <b>{job['count'] - ok}</b> ta")
    return ok
