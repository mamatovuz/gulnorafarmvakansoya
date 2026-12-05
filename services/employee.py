"""Xodim o'z-o'ziga xizmat (2-bosqich): profil, jarimalarim, HR ga murojaatlar,
dam olish kunini almashtirish — Mini App uchun.

HR ga boradigan kartochkalar botdagi bilan AYNAN bir xil (matn quruvchilar
handlerlardan olinadi, tugmalar va `broadcast_request` turi ham o'sha) — HR
so'rovni qayerdan kelganidan qat'i nazar botda tasdiqlaydi/rad etadi.
Xato bo'lsa `ActionError(code, message)`.
"""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_HR, ROLE_MANAGER
import keyboards as kb
from services.manager import ActionError
from utils import broadcast_request, esc, now_tk, safe_send

FINE_SOURCE_LABELS = {"hr": "HR bo'limi", "finance": "Moliya bo'limi",
                      "manager": "Filial rahbari", "director": "Direktor"}
STATUS_LABELS = {"new": "⏳ Ko'rib chiqilmoqda", "pending": "⏳ Ko'rib chiqilmoqda",
                 "approved": "✅ Tasdiqlandi", "agreed": "✅ Kelishildi",
                 "rejected": "❌ Rad etildi", "closed": "✅ Yopildi",
                 "executed": "✅ Ijro etildi", "cancelled": "🚫 Bekor qilindi"}


async def _profile(user):
    profile = await q.get_employee_profile(user["id"])
    if not profile:
        raise ActionError("forbidden", "Bu bo'lim faqat tasdiqlangan xodimlar uchun.")
    return profile


async def _hr_admin_ids(exclude=None):
    ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    ids.discard(exclude)
    return ids


# ================= PROFIL =================
PROFILE_FIELDS = ("full_name", "position", "branch_name", "phone", "parent_phone",
                  "birth_date", "address", "work_hours", "rest_day", "education",
                  "monthly_salary", "since", "emp_status")


async def profile(user):
    p = await _profile(user)
    data = {k: p.get(k) for k in PROFILE_FIELDS}
    data["has_documents"] = bool(p.get("passport_front") or p.get("diploma_file"))
    data["has_photo"] = bool(p.get("photo_file_id"))
    return data


# ================= JARIMALARIM =================
def _prev_period(period):
    y, m = (int(x) for x in period.split("-"))
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


async def my_fines(user):
    """Joriy va o'tgan oy jarimalari (bekor qilinganlar ko'rinmaydi)."""
    await _profile(user)
    this = now_tk().strftime("%Y-%m")
    prev = _prev_period(this)
    out = {"this_period": this, "prev_period": prev, "this": [], "prev": []}
    for f in await q.list_fines(user["id"], limit=200):
        period = f.get("period") or (f.get("created_at") or "")[:7]
        bucket = "this" if period == this else "prev" if period == prev else None
        if not bucket:
            continue
        out[bucket].append({
            "id": f["id"], "amount": f.get("amount"), "reason": f.get("reason"),
            "source": FINE_SOURCE_LABELS.get(f.get("source"), "—"),
            "status": STATUS_LABELS.get(f.get("status") or "pending", f.get("status")),
            "date": (f.get("created_at") or "")[:10],
        })
    out["total_this"] = sum(q._digits_to_int(x["amount"]) for x in out["this"])
    return out


# ================= MENING SO'ROVLARIM =================
async def my_requests(user):
    await _profile(user)
    rows = await q.list_user_requests(user["id"])
    for items in rows.values():
        for r in items:
            r["status_label"] = STATUS_LABELS.get(r.get("status"), r.get("status"))
            r["date"] = (r.get("created_at") or "")[:10]
    return rows


# ================= HR GA MUROJAAT =================
async def submit_work_hours(bot, user, text):
    from handlers.hrrequest import parse_hours, _hr_request_text
    p = await _profile(user)
    parsed = parse_hours((text or "").strip())
    if not parsed:
        raise ActionError("invalid", "Vaqtni «09:00 - 18:00» yoki «9-18» ko'rinishida yozing.")
    hours = f"{parsed[0]} - {parsed[1]}"
    if await q.get_pending_work_hour_for_user(user["id"]):
        raise ActionError("handled", "Sizda ochiq so'rov bor — HR javobini kuting.")
    rid = await q.add_work_hour_request(
        user_id=user["id"], branch_id=p.get("branch_id"), position=p.get("position"),
        current_hours=p.get("work_hours"), requested_hours=hours,
    )
    await q.add_log(user["tg_id"], user.get("full_name"), "ish_vaqti_sorovi", f"#{rid}: {hours}")
    await broadcast_request(bot, "work_hours", rid, await _hr_admin_ids(),
                            _hr_request_text(await q.get_work_hour_request(rid)),
                            reply_markup=kb.hr_work_hours_actions_kb(rid))
    return rid


async def submit_raise(bot, user, amount):
    from handlers.salaryraise import _hr_request_text
    p = await _profile(user)
    amount = (amount or "").strip()
    if not amount or not any(c.isdigit() for c in amount) or len(amount) > 40:
        raise ActionError("invalid", "So'ralayotgan maoshni raqam bilan yozing. Masalan: 5 000 000")
    if await q.get_pending_raise_for_user(user["id"]):
        raise ActionError("handled", "Sizda ochiq maosh so'rovi bor — HR javobini kuting.")
    rid = await q.add_raise_request(user["id"], p.get("branch_id"), p.get("position"),
                                    p.get("monthly_salary"), amount)
    await q.add_log(user["tg_id"], user.get("full_name"), "maosh_sorovi", f"#{rid}: {amount}")
    await broadcast_request(bot, "raise", rid, await _hr_admin_ids(),
                            _hr_request_text(await q.get_raise_request(rid)),
                            reply_markup=kb.hr_raise_actions_kb(rid))
    return rid


async def transfer_branches(user):
    p = await _profile(user)
    return [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()
            if b["id"] != p.get("branch_id")]


async def submit_transfer(bot, user, to_branch_id):
    from handlers.branchtransfer import NOTICE_KIND, _hr_request_text
    p = await _profile(user)
    if to_branch_id == p.get("branch_id") or not await q.get_branch(to_branch_id):
        raise ActionError("invalid", "Filialni ro'yxatdan tanlang.")
    if await q.get_pending_transfer_for_user(user["id"]):
        raise ActionError("handled", "Sizda ochiq ko'chirish so'rovi bor — HR javobini kuting.")
    rid = await q.add_branch_transfer_request(user["id"], p.get("branch_id"), to_branch_id,
                                              p.get("position"))
    await q.add_log(user["tg_id"], user.get("full_name"), "filial_sorovi", f"#{rid}")
    await broadcast_request(bot, NOTICE_KIND, rid, await _hr_admin_ids(),
                            _hr_request_text(await q.get_branch_transfer_request(rid)),
                            reply_markup=kb.hr_transfer_actions_kb(rid))
    return rid


async def submit_hr_message(bot, user, text):
    """«✉️ Boshqa masalada» — HR/Admin ga matnli murojaat (botdagi kabi)."""
    p = await _profile(user)
    text = (text or "").strip()
    if len(text) < 3:
        raise ActionError("invalid", "Murojaatingizni yozing.")
    body = (
        "✉️ <b>Xodimdan murojaat (ilova)</b>\n"
        f"👤 {esc(p.get('full_name') or user.get('full_name'))}\n"
        f"🏢 {esc(p.get('branch_name') or '-')} · 💼 {esc(p.get('position') or '-')}\n"
        f"📱 {esc(p.get('phone') or '-')}\n"
        "━━━━━━━━━━━━\n" + esc(text[:3000])
    )
    sent = 0
    for tid in await _hr_admin_ids():
        if await safe_send(bot, tid, body):
            sent += 1
    if not sent:
        raise ActionError("invalid", "Xabarni yuborib bo'lmadi. Keyinroq urinib ko'ring.")
    await q.add_log(user["tg_id"], user.get("full_name"), "hr_murojaat", text[:200])
    return sent


# ================= DAM OLISH KUNINI ALMASHTIRISH =================
async def submit_dayoff(bot, user, to_day, reason):
    from handlers.dayoff import _req_text
    from handlers.dayoff_plan import canonical_weekday
    p = await _profile(user)
    target = canonical_weekday(to_day)
    current = p.get("rest_day") or "belgilanmagan"
    if not target:
        raise ActionError("invalid", "Hafta kunini tanlang.")
    if target == canonical_weekday(current):
        raise ActionError("invalid", "Bu sizning hozirgi dam olish kuningiz.")
    reason = (reason or "").strip()[:500] or "-"
    # Takror bosilsa ikkinchi so'rov ochilmasin
    if any(r.get("status") == "new" for r in (await q.list_user_requests(user["id"]))["dayoff"]):
        raise ActionError("handled", "Sizda ko'rib chiqilayotgan so'rov bor — javobni kuting.")
    branch_id = user.get("branch_id") or p.get("branch_id")
    rid = await q.add_dayoff_request(user["id"], branch_id, current, target, reason)
    await q.add_log(user["tg_id"], user.get("full_name"), "dam_olish_sorovi", f"#{rid}")
    targets = set(await q.all_user_tg_ids(role=ROLE_MANAGER, branch_id=branch_id)) \
        | await _hr_admin_ids()
    targets.discard(user["tg_id"])
    await broadcast_request(bot, "dayoff", rid, targets,
                            "🔔 <b>Yangi dam olish so'rovi!</b>\n\n" +
                            _req_text(await q.get_dayoff_request(rid)),
                            reply_markup=kb.dayoff_actions_kb(rid))
    return rid
