"""💼 Vakansiyalarni boshqarish (HR / admin) — Mini App uchun.

Botdagi «💼 Vakansiyalar (HR)» bilan bir xil ma'lumotlar (vacancies jadvali):
yaratish, tahrirlash, yopish / qayta ochish, o'chirish. Ochish-yopish atomik
(holat haqiqatan o'zgarsagina yoziladi), arizasi bor vakansiya o'chirilmaydi —
nomzodlarning arizalari «yetim» qolmasin, yopish kifoya.
"""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_HR
import keyboards as kb
from services.manager import ActionError

HR_ROLES = (ROLE_HR, ROLE_ADMIN)

# maydon -> (sarlavha, maks. uzunlik)
FIELDS = {
    "title": ("Lavozim nomi", 120),
    "job_type": ("Ish turi", 120),
    "shift": ("Smena", 120),
    "salary": ("Oylik", 120),
    "work_time": ("Ish vaqti", 120),
    "staff_count": ("Nechta xodim kerak", 20),
    "experience": ("Tajriba", 300),
    "requirements": ("Talablar", 1500),
    "responsibilities": ("Mas'uliyatlar", 1500),
    "conditions": ("Ish sharoiti", 1500),
}


def check_hr(user):
    if (user or {}).get("role") not in HR_ROLES:
        raise ActionError("forbidden", "Bu amal faqat HR uchun.")


def _card(v, counts):
    c = counts.get(v["id"]) or {"total": 0, "new": 0}
    return {
        "id": v["id"], "title": v.get("title"), "branch_id": v.get("branch_id"),
        "branch": v.get("branch_name"),
        **{k: v.get(k) for k in FIELDS if k != "title"},
        "is_active": bool(v.get("is_active")), "filled": bool(v.get("filled")),
        "from_manager": bool(v.get("manager_request_id")),
        "in_channel": bool(v.get("channel_message_id")),
        "created_at": v.get("created_at"),
        "apps": c["total"], "apps_new": c["new"],
    }


async def options(user):
    """Forma uchun tayyor variantlar (botdagi tugmalar bilan bir xil)."""
    check_hr(user)
    return {
        "positions": await q.list_position_names(),
        "branches": [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()],
        "job_types": kb.VACANCY_JOB_TYPES, "shifts": kb.VACANCY_SHIFTS,
        "work_times": kb.VACANCY_WORK_TIMES,
        "fields": {k: {"label": lbl, "max": mx} for k, (lbl, mx) in FIELDS.items()},
    }


async def list_all(user, status="active"):
    check_hr(user)
    counts = await q.vacancy_application_counts()
    rows = await q.list_vacancies(active_only=False)
    items = [_card(v, counts) for v in rows]
    totals = {"active": sum(1 for i in items if i["is_active"]),
              "closed": sum(1 for i in items if not i["is_active"])}
    if status == "active":
        items = [i for i in items if i["is_active"]]
    elif status == "closed":
        items = [i for i in items if not i["is_active"]]
    return {"items": items, "totals": totals}


async def _get(vid):
    v = await q.get_vacancy(vid)
    if not v:
        raise ActionError("not_found", "Vakansiya topilmadi.")
    return v


async def detail(user, vid):
    check_hr(user)
    return _card(await _get(vid), await q.vacancy_application_counts())


async def _clean(data, partial):
    """Kiritilgan maydonlarni tozalaydi va tekshiradi."""
    out = {}
    for key, (label, mx) in FIELDS.items():
        if key not in data:
            continue
        val = data.get(key)
        val = str(val).strip() if val is not None else ""
        if len(val) > mx:
            raise ActionError("invalid", f"«{label}» juda uzun (maks. {mx} belgi).")
        out[key] = val or None
    if "branch_id" in data:
        bid = data.get("branch_id")
        if bid in (None, "", 0, "0"):
            out["branch_id"] = None
        else:
            try:
                bid = int(bid)
            except (TypeError, ValueError):
                raise ActionError("invalid", "Filial noto'g'ri.")
            if not any(b["id"] == bid for b in await q.list_branches()):
                raise ActionError("invalid", "Filial topilmadi.")
            out["branch_id"] = bid
    if not partial or "title" in out:
        if not out.get("title"):
            raise ActionError("invalid", "Lavozim nomini kiriting.")
    return out


async def create(bot, user, actor_tg, data, active=True):
    """Yangi vakansiya. Faol bo'lsa — mos zaxira nomzodlarga xabar (AI yoqilgan bo'lsa)."""
    check_hr(user)
    clean = await _clean(data or {}, partial=False)
    clean["is_active"] = bool(active)
    vid = await q.add_vacancy(clean, created_by=user["id"])
    await q.add_log(actor_tg, user.get("full_name"), "vakansiya_yaratildi",
                    f"#{vid} {clean.get('title')}")
    if active:
        from services import ai_insights
        try:
            await ai_insights.notify_vacancy_matches(bot, vid)
        except Exception:   # zaxiraga xabar — qo'shimcha; vakansiya baribir yaratildi
            pass
    return await detail(user, vid)


async def update(user, actor_tg, vid, data):
    check_hr(user)
    await _get(vid)
    clean = await _clean(data or {}, partial=True)
    if not clean:
        raise ActionError("invalid", "O'zgartirish yo'q.")
    for key, val in clean.items():
        await q.update_vacancy_field(vid, key, val)
    await q.add_log(actor_tg, user.get("full_name"), "vakansiya_tahrir",
                    f"#{vid}: " + ", ".join(FIELDS[k][0] if k in FIELDS else "Filial"
                                            for k in clean))
    return await detail(user, vid)


async def set_active(user, actor_tg, vid, active):
    check_hr(user)
    await _get(vid)
    if not await q.set_vacancy_active_if(vid, active):
        raise ActionError("handled", "Vakansiya allaqachon " + ("ochiq." if active else "yopilgan."))
    await q.add_log(actor_tg, user.get("full_name"),
                    "vakansiya_ochildi" if active else "vakansiya_yopildi", f"#{vid}")
    return await detail(user, vid)


async def delete(user, actor_tg, vid):
    check_hr(user)
    v = await _get(vid)
    apps = (await q.vacancy_application_counts()).get(vid, {}).get("total", 0)
    if apps:
        raise ActionError("invalid", f"Bu vakansiyaga {apps} ta ariza kelgan — o'chirib "
                                     "bo'lmaydi, uning o'rniga yoping.")
    await q.delete_vacancy(vid)
    await q.add_log(actor_tg, user.get("full_name"), "vakansiya_ochirildi",
                    f"#{vid} {v.get('title')}")
    return {"deleted": vid}
