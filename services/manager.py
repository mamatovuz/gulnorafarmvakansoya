"""Filial rahbari amallari — bot va Telegram Mini App uchun UMUMIY mantiq.

Har bir amal: ruxsat tekshiruvi → atomik yozuv (`claim_request`,
`confirm_probation_arrival` ...) → boshqalardagi eski tugmalarni tozalash
(`close_request_notices`) → xabarnomalar. Bot handleri ham, Mini App API ham
shu funksiyalarni chaqiradi — natija (baza holati, xabarlar) bir xil bo'ladi.

Xato bo'lsa `ActionError(code, message)` ko'tariladi: `message` foydalanuvchiga
ko'rsatiladi (bot alerti yoki Mini App xabari).
"""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_HR, ROLE_MANAGER
import keyboards as kb
from utils import (
    safe_send, close_request_notices, handled_alert_text, manager_request_text,
    fine_text, parse_money, fmt_money, broadcast_request, probation_state_label, esc,
)

MANAGER_ROLES = (ROLE_MANAGER, ROLE_ADMIN)


class ActionError(Exception):
    """code: not_found | forbidden | handled | invalid | locked."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


async def manager_branch_id(user):
    """Rahbar filiali: users.branch_id, bo'lmasa xodim profilidagi filial."""
    if not user:
        return None
    if user.get("branch_id"):
        return user["branch_id"]
    profile = await q.get_employee_profile(user["id"])
    return profile.get("branch_id") if profile else None


async def _same_branch(user, branch_id):
    """HR/Admin — hamma filial; rahbar — faqat o'z filiali."""
    if not user:
        return False
    if user.get("role") in (ROLE_HR, ROLE_ADMIN):
        return True
    if user.get("role") == ROLE_MANAGER:
        own = await manager_branch_id(user)
        return bool(own) and own == branch_id
    return False


async def _hr_admin_ids():
    return set(await q.all_user_tg_ids(role=ROLE_HR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))


# ================= DAM OLISH KUNINI ALMASHTIRISH SO'ROVI =================
async def decide_dayoff_request(bot, user, actor_tg, rid, approve, keep_chat_id=None):
    """Tasdiqlash/rad etish. So'rov (dict) qaytaradi."""
    req = await q.get_dayoff_request(rid)
    if not req:
        raise ActionError("not_found", "So'rov topilmadi.")
    if not await _same_branch(user, req.get("branch_id")):
        raise ActionError("forbidden", "⛔ Bu boshqa filial so'rovi.")
    if req.get("status") != "new":
        raise ActionError("handled", "Allaqachon ko'rib chiqilgan.")
    status = "approved" if approve else "rejected"
    if not await q.claim_request("dayoff_requests", rid, status, user["id"], "new"):
        raise ActionError(
            "handled", handled_alert_text(await q.request_handler_info("dayoff_requests", rid))
        )
    await close_request_notices(bot, "dayoff", rid, keep_chat_id=keep_chat_id)
    if approve and req.get("to_day"):
        await q.update_rest_day(req["user_id"], req["to_day"])
    await q.add_log(actor_tg, user.get("full_name"),
                    "dam_olish_tasdiq" if approve else "dam_olish_rad", f"#{rid}")
    if req.get("user_tg"):
        text = (
            "✅ Dam olish kunini almashtirish so'rovingiz tasdiqlandi.\n"
            f"Yangi dam olish kuningiz: <b>{req.get('to_day')}</b>"
            if approve else "😔 Dam olish kunini almashtirish so'rovingiz rad etildi."
        )
        await safe_send(bot, req["user_tg"], text)
    return req


# ================= SINOV: «✅ ISHGA KELDI» / «❌ KELMADI» =================
async def decide_probation_arrival(bot, user, actor_tg, pid, arrived, keep_chat_id=None):
    """Sinov/o'rganuvchi xodim ishga keldimi. {"prob", "role"} qaytaradi."""
    from handlers.hr import role_from_position, ROLE_LABELS
    prob = await q.get_probation(pid)
    if not prob:
        raise ActionError("not_found", "Yozuv topilmadi.")
    if not await _same_branch(user, prob.get("branch_id")):
        raise ActionError("forbidden", "⛔")

    async def _already():
        await close_request_notices(bot, "prob_arrival", pid, keep_chat_id=keep_chat_id)
        fresh = await q.get_probation(pid) or prob
        who = fresh.get("arrived_by_name") or fresh.get("decided_by_name")
        msg = f"Bu xodim allaqachon ko'rib chiqilgan: {probation_state_label(fresh)}"
        if who:
            msg += f" — {who}"
        return ActionError("handled", msg[:200])

    if prob.get("status") != "awaiting":
        raise await _already()
    role = role_from_position(prob.get("position"))
    if arrived:
        # ATOMIK — status, rol, profil va kadrlar harakati bitta tranzaksiyada
        if not await q.confirm_probation_arrival(pid, user["id"], role):
            raise await _already()
        await q.add_log(actor_tg, user.get("full_name"), "sinov_ishga_keldi", f"muddat #{pid}")
    else:
        if not await q.mark_probation_no_show(pid, user["id"]):
            raise await _already()
        await q.add_log(actor_tg, user.get("full_name"), "sinov_kelmadi", f"muddat #{pid}")
    await close_request_notices(bot, "prob_arrival", pid, keep_chat_id=keep_chat_id)

    # Ism va filial — foydalanuvchi yozgan matn, HTML xabarda tozalanadi
    branch = esc(prob.get("branch_name") or "-")
    who = esc(prob.get("full_name") or "-")
    actor = esc(user.get("full_name") or "-")
    hr_ids = await _hr_admin_ids()
    hr_ids.discard(actor_tg)
    if arrived:
        if prob.get("employee_tg"):
            await safe_send(
                bot, prob["employee_tg"],
                "🎉 <b>Ishga chiqqaningiz tasdiqlandi!</b>\n\n"
                f"🏢 Filial: <b>{branch}</b>\n"
                f"Sizga <b>{ROLE_LABELS.get(role, role)}</b> paneli ochildi.\n"
                "Menyuni ko'rish uchun /start bosing.",
                reply_markup=kb.main_menu(role),
            )
        notice = (
            f"✅ <b>Ishga keldi</b> — {who} ({branch}) xodimlar "
            f"ro'yxatiga qo'shildi.\nTasdiqladi: {actor}"
        )
        for tid in hr_ids:
            await safe_send(bot, tid, notice)
        # HR tasdiqlagan bo'lsa — rahbarning so'rov xabari o'chdi, unga ham aytamiz
        if user["role"] in (ROLE_HR, ROLE_ADMIN):
            for tid in await q.branch_manager_tg_ids(prob.get("branch_id")):
                if tid != actor_tg and tid not in hr_ids:
                    await safe_send(bot, tid, notice)
    else:
        for tid in hr_ids:
            await safe_send(
                bot, tid,
                f"❌ <b>Ishga kelmadi</b> — {who} ({branch}) ishga "
                f"chiqmadi.\nBelgiladi: {actor}\n"
                "Xodim ro'yxatga qo'shilmadi.",
            )
    return {"prob": prob, "role": role}


# ================= «➕ XODIM KERAK» (VAKANSIYA SO'ROVI) =================
VACANCY_GENDERS = ("male", "female", "any")


async def create_vacancy_request(bot, user, actor_tg, actor_name, data):
    """Rahbardan HR ga vakansiya so'rovi. So'rov id sini qaytaradi."""
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    position = (data.get("position") or "").strip()
    staff_count = str(data.get("staff_count") or "").strip()
    if not position or not staff_count:
        raise ActionError("invalid", "Lavozim va kerakli xodimlar sonini kiriting.")
    gender = data.get("gender")
    if gender not in VACANCY_GENDERS:
        raise ActionError("invalid", "Kim kerakligini tanlang (erkak / ayol / ikkalasi).")
    branch_id = await manager_branch_id(user)
    rid = await q.add_manager_request({
        "manager_user_id": user["id"],
        "branch_id": branch_id,
        "kind": "vacancy",
        "title": position[:200],
        "staff_count": staff_count[:50],
        "gender": gender,
        "shift": (data.get("shift") or "").strip()[:200] or None,
        "experience": (data.get("experience") or "").strip()[:200] or None,
        "details": (data.get("details") or "").strip()[:1500] or None,
    })
    req = await q.get_manager_request(rid)
    await q.add_log(actor_tg, actor_name, "rahbar_vakansiya_soradi", f"#{rid}")
    await broadcast_request(
        bot, "manager_request", rid, await _hr_admin_ids(),
        "📨 <b>Filial rahbaridan yangi vakansiya so'rovi!</b>\n\n" + manager_request_text(req),
        reply_markup=kb.manager_request_actions_kb(rid, "vacancy"),
    )
    return rid


# ================= 💸 RAHBAR JARIMASI =================
async def create_manager_fine(bot, user, actor_tg, uid, amount_text, reason):
    """O'z filiali xodimiga jarima. Jarima id sini qaytaradi."""
    from handlers.fines import notify_finance_new_fine
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    amount = parse_money(amount_text)
    if not amount:
        raise ActionError("invalid", "Summani raqam bilan yozing. Masalan: 100 000")
    reason = (reason or "").strip()
    if not reason:
        raise ActionError("invalid", "Jarima sababini yozing.")
    profile = await q.get_employee_profile(uid)
    if not profile:
        raise ActionError("not_found", "Xodim topilmadi.")
    # Saqlashda ham filial tekshiriladi (avval faqat tanlashda tekshirilardi).
    # Filiali aniqlanmagan rahbar hech kimga jarima yoza olmaydi (None == None emas).
    if user["role"] == ROLE_MANAGER:
        own = await manager_branch_id(user)
        if not own or profile.get("branch_id") != own:
            raise ActionError("forbidden", "Bu xodim sizning filialingizda emas.")
    money = fmt_money(amount)
    fid = await q.add_fine(uid, money, reason[:500], user["id"],
                           branch_id=profile.get("branch_id"), source="manager")
    await q.add_log(actor_tg, user.get("full_name"), "jarima_yozildi",
                    f"manager {uid}: {money}")
    if profile.get("tg_id"):
        await safe_send(
            bot, profile["tg_id"],
            f"💸 Sizga jarima yozildi.\n\n💰 Summa: <b>{money}</b>\n✍️ Sabab: {esc(reason)}"
            "\n\nBu summa oyligingizdan ayiriladi."
        )
    await notify_finance_new_fine(bot, fid, "Filial rahbari")
    fine = await q.get_fine(fid)
    for tid in set(await q.all_user_tg_ids(role=ROLE_HR)):
        await safe_send(bot, tid, "ℹ️ <b>Filial rahbari jarima yozdi</b>\n\n" + fine_text(fine))
    return fid


# ================= 🛌 KUNLIK DAM OLISH REJASI (🟢/🔴) =================
async def _plan_for_user(user, plan_id):
    from handlers.dayoff_plan import _can_manage, _editing_locked, _locked_alert
    plan = await q.get_dayoff_plan(plan_id)
    if not plan:
        raise ActionError("not_found", "Reja topilmadi.")
    if not await _can_manage(user, plan):
        raise ActionError("forbidden", "⛔ Bu boshqa filial rejasi.")
    if await _editing_locked(user, plan):
        raise ActionError("locked", _locked_alert(plan))
    return plan


async def toggle_plan_item(user, actor_tg, item_id):
    """Xodimni 🟢 keladi ⇄ 🔴 kelmaydi. (yangi holat, reja) qaytaradi."""
    item = await q.get_dayoff_plan_item(item_id)
    if not item:
        raise ActionError("not_found", "Topilmadi.")
    plan = await _plan_for_user(user, item["plan_id"])
    new_status = await q.toggle_dayoff_plan_item(item_id)
    await q.add_log(
        actor_tg, user.get("full_name"), "dam_olish_reja_tahrir",
        f"plan#{item['plan_id']}, item#{item_id}, xodim#{item.get('user_id')}: "
        f"{item.get('day_status')} -> {new_status}",
    )
    return new_status, plan


async def confirm_plan(bot, user, actor_tg, plan_id, force=False):
    """Rejani tasdiqlash. Doimiy jadvaldan farq bo'lsa va force=False —
    tasdiqlanmaydi, {"confirmed": False, "mismatches": [...]} qaytadi."""
    from handlers.dayoff_plan import dayoff_plan_mismatches, _clear_plan_notices
    plan = await _plan_for_user(user, plan_id)
    items = await q.list_dayoff_plan_items(plan_id)
    mismatches = dayoff_plan_mismatches(plan, items)
    if mismatches and not force:
        return {"confirmed": False, "mismatches": mismatches}
    await q.set_dayoff_plan_status(plan_id, "confirmed", confirmed_by=user["id"])
    # Botdagi so'rov/eslatma xabarlaridagi tugmalar olib tashlanadi
    await _clear_plan_notices(bot, plan_id)
    await q.add_log(actor_tg, user.get("full_name"), "dam_olish_reja_tasdiq", f"plan#{plan_id}")
    return {"confirmed": True, "mismatches": mismatches}


# ================= 🔧 TEXNIK NOSOZLIK (rahbar -> HR -> texnik) =================
TECH_PRIORITIES = ("urgent", "normal")
TECH_KIND_TEXT = "📝 Matn"
TECH_KIND_PHOTO = "🖼 Rasm"


def tech_issue_options():
    """Mini App formasi uchun: kategoriyalar, muddat tugmalari."""
    from database.db import TECH_CATEGORIES
    return {
        "categories": list(TECH_CATEGORIES),
        "deadlines": [kb.TECH_DEADLINE_TODAY, kb.TECH_DEADLINE_TOMORROW, kb.TECH_DEADLINE_2,
                      kb.TECH_DEADLINE_3, kb.TECH_DEADLINE_WEEK],
        "priorities": [{"value": "urgent", "label": kb.TECH_PRIO_URGENT},
                       {"value": "normal", "label": kb.TECH_PRIO_NORMAL}],
    }


def tech_issue_header(user, branch_name, kind, category, deadline, priority):
    """HR/admin ga boradigan sarlavha (asl xabar undan keyin ko'chiriladi)."""
    prio_line = "🚨 <b>SHOSHILINCH</b>\n" if priority == "urgent" else ""
    return (
        "🔧 <b>Filial rahbaridan texnik nosozlik!</b>\n"
        "━━━━━━━━━━━━\n"
        f"{prio_line}"
        f"👤 Rahbar: <b>{esc(user.get('full_name') or '-')}</b>\n"
        f"🏢 Filial: {esc(branch_name or '-')}\n"
        f"🗂 Turi: {esc(kind)}\n"
        f"🏷 Kategoriya: {esc(category or '-')}\n"
        f"⏰ Muddat: {esc(deadline)}"
    )


async def validate_tech_issue(details, category, priority, deadline, has_photo=False):
    """Forma tekshiruvi — Telegram'ga hech narsa yuborilmasidan oldin ham chaqiriladi."""
    from database.db import TECH_CATEGORIES
    if category not in TECH_CATEGORIES:
        raise ActionError("invalid", "Muammo turini ro'yxatdan tanlang.")
    if priority not in TECH_PRIORITIES:
        raise ActionError("invalid", "Shoshilinchlik darajasini tanlang.")
    if not (deadline or "").strip():
        raise ActionError("invalid", "Muddatni tanlang yoki yozing.")
    if not has_photo and len((details or "").strip()) < 3:
        raise ActionError("invalid", "Nosozlikni qisqacha yozing (nima buzilgan, qayerda).")


async def submit_tech_issue(bot, user, actor_tg, *, details, category, priority, deadline,
                            src_chat_id, src_message_id, kind=TECH_KIND_TEXT):
    """Texnik nosozlik: rahbar so'rovi + HR tasdig'ini kutayotgan topshiriq.

    `src_chat_id/src_message_id` — asl xabar (matn/rasm/video) rahbar chatida;
    HR ga va tasdiqdan keyin texniklarga aynan shu xabar ko'chiriladi.
    {"id", "delivered"} qaytaradi."""
    from handlers.staff import _deadline_to_iso
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔ Faqat filial rahbari uchun.")
    details = (details or "").strip()[:2000]
    deadline = (deadline or "").strip()[:100]
    await validate_tech_issue(details, category, priority, deadline,
                              has_photo=kind != TECH_KIND_TEXT)
    branch_id = await manager_branch_id(user)
    rid = await q.add_manager_request({
        "manager_user_id": user["id"], "branch_id": branch_id, "kind": "technical",
        "title": f"{kind} — texnik nosozlik", "staff_count": None,
        "details": details or f"({kind})",
    })
    await q.add_tech_task({
        "manager_request_id": rid, "branch_id": branch_id, "manager_user_id": user["id"],
        "title": f"{kind} — texnik nosozlik", "details": details, "kind": kind,
        "deadline": deadline, "deadline_at": _deadline_to_iso(deadline),
        "category": category, "priority": priority,
        "src_chat_id": src_chat_id, "src_message_id": src_message_id,
        "status": "pending_hr",
    })
    await q.add_log(actor_tg, user.get("full_name") or "?", "texnik_nosozlik", f"#{rid}")
    branch = await q.get_branch(branch_id) if branch_id else None
    header = tech_issue_header(user, branch["name"] if branch else None, kind, category,
                               deadline, priority)
    ids = await _hr_admin_ids()
    # Kartochka (tugmalar bilan) request_notices ga yoziladi — bitta HR hal qilsa,
    # qolganlaridagi tugmalar o'chadi
    await broadcast_request(bot, "manager_request", rid, ids, header,
                            reply_markup=kb.manager_request_actions_kb(rid, "technical"))
    delivered = 0
    for tid in ids:
        try:
            await bot.copy_message(chat_id=tid, from_chat_id=src_chat_id,
                                   message_id=src_message_id)
            delivered += 1
        except Exception:
            pass
    return {"id": rid, "delivered": delivered}


# ================= 📋 MENING SO'ROVLARIM (rahbar) =================
def _tech_brief(row):
    """Rahbarga ko'rinadigan texnik ish holati (baho ham — o'zi qo'ygan)."""
    from utils import tech_status_label
    st = row.get("task_status")
    return {
        "task_id": row.get("task_id"), "task_status": st,
        "task_status_label": tech_status_label(st) if st else None,
        "tech": row.get("tech_name"), "category": row.get("task_category"),
        "deadline": row.get("task_deadline"), "rating": row.get("task_rating"),
        "can_rate": st == "done",
    }


async def my_requests(user, limit=40):
    """Rahbar yuborgan so'rovlar (vakansiya + texnik) — holati va texnik ish bosqichi."""
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    from database.db import request_status_label
    rows = await q.list_manager_requests_detailed(user["id"], limit=limit)
    out = []
    for r in rows:
        item = {
            "id": r["id"], "kind": r.get("kind"), "title": r.get("title"),
            "details": r.get("details"), "staff_count": r.get("staff_count"),
            "status": r.get("status"), "status_label": request_status_label(r.get("status")),
            "branch": r.get("branch_name"), "created_at": r.get("created_at"),
            "hr_comment": r.get("hr_comment"),
        }
        if r.get("kind") == "technical":
            item.update(_tech_brief(r))
        out.append(item)
    return out


# ================= 📢 MENING VAKANSIYALARIM =================
def _vacancy_state(v):
    if v.get("filled"):
        return "filled", "✅ Yakunlangan (xodim topildi)"
    if v.get("is_active"):
        return "active", "🟢 Faol — nomzodlar qabul qilinmoqda"
    return "closed", "🔴 Yopiq"


async def my_vacancies(user):
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    out = []
    for v in await q.list_vacancies_by_manager_request_creator(user["id"], limit=30):
        state, label = _vacancy_state(v)
        out.append({
            "id": v["id"], "title": v.get("title"), "branch": v.get("branch_name"),
            "staff_count": v.get("staff_count"), "shift": v.get("shift"),
            "state": state, "state_label": label, "created_at": v.get("created_at"),
        })
    return out


async def finish_vacancy(bot, user, actor_tg, vid):
    """«Hodimlar soni to'ldi» — vakansiya yakunlanadi, kanaldagi e'lon yangilanadi.
    Faqat shu vakansiyani so'ragan rahbar (yoki admin)."""
    from handlers.staff import notify_hr_admin
    from utils import mark_vacancy_channel_filled
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    v = await q.get_vacancy(vid)
    if not v:
        raise ActionError("not_found", "Vakansiya topilmadi.")
    if user.get("role") != ROLE_ADMIN:
        req = await q.get_manager_request(v.get("manager_request_id")) \
            if v.get("manager_request_id") else None
        if not req or req.get("manager_user_id") != user["id"]:
            raise ActionError("forbidden", "Bu vakansiya sizning so'rovingiz emas.")
    if v.get("filled"):
        raise ActionError("handled", "Bu vakansiya allaqachon yakunlangan.")
    await q.mark_vacancy_filled(vid)
    await q.add_log(actor_tg, user.get("full_name"), "vakansiya_yakunladi", f"#{vid}")
    v = await q.get_vacancy(vid)
    channel_ok = await mark_vacancy_channel_filled(bot, v)
    await notify_hr_admin(
        bot,
        "✅ <b>Vakansiya yakunlandi</b>\n\n"
        f"💼 {esc(v.get('title') or '-')} · 🏢 {esc(v.get('branch_name') or '-')}\n"
        f"Filial rahbari «{esc(user.get('full_name') or '-')}» hodimlar soni "
        "to'lganini bildirdi.",
    )
    return {"id": vid, "channel_updated": bool(channel_ok)}


# ================= 📋 FILIAL ARIZALARI =================
async def branch_applications(user, branch_id, limit=50):
    """Filialga kelgan ishga arizalar (faqat ko'rish) + holatlar bo'yicha soni."""
    from services.hr_panel import application_brief
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    if not branch_id:
        raise ActionError("invalid", "Filial aniqlanmadi.")
    apps = await q.filter_applications({"branch_id": branch_id}, limit=limit)
    counts = {"new": 0, "interview": 0, "accepted": 0, "rejected": 0}
    for a in apps:
        counts[a.get("status")] = counts.get(a.get("status"), 0) + 1
    return {"items": [application_brief(a) for a in apps], "counts": counts}


# ================= 💬 HR GA XABAR =================
async def message_hr(bot, user, actor_tg, text, branch_name=None):
    """Rahbardan HR/admin ga erkin xabar (matn HTML uchun tozalanadi)."""
    from handlers.staff import notify_hr_admin
    if not user or user.get("role") not in MANAGER_ROLES:
        raise ActionError("forbidden", "⛔")
    text = (text or "").strip()
    if len(text) < 2:
        raise ActionError("invalid", "Xabarni yozing.")
    header = (
        "💬 <b>Filial rahbaridan xabar</b>\n"
        f"👤 {esc(user.get('full_name') or '-')}\n"
        f"🏢 Filial: {esc(branch_name or '-')}\n"
        "━━━━━━━━━━━━\n"
    )
    await notify_hr_admin(bot, header + esc(text[:3500]))
    await q.add_log(actor_tg, user.get("full_name") or "?", "rahbar_hr_xabar", "")
    return {"sent": True}
