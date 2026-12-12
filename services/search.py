"""🔍 Umumiy qidiruv (Mini App bosh sahifasi) — bitta maydondan xodim, ariza va
vakansiya. Ruxsat rolga qarab: HR/admin — hammasi; direktor — xodimlar (o'z
filial cheklovi bilan, `director.search`). Natijada faqat qisqa ma'lumot va
ilovadagi sahifaga havola — to'liq kartochka o'sha sahifaning o'z ruxsati bilan ochiladi.
"""
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_DIRECTOR, ROLE_HR, application_status_label
from services.manager import ActionError
from database.queries import _py_lower as pylower

LIMIT = 15


def _digits(text):
    return "".join(c for c in text if c.isdigit())


def can_search(user):
    return (user or {}).get("role") in (ROLE_HR, ROLE_ADMIN, ROLE_DIRECTOR)


async def search(user, text):
    if not can_search(user):
        raise ActionError("forbidden", "Qidiruv faqat HR, admin va direktor uchun.")
    text = (text or "").strip()[:100]
    if len(text) < 2:
        raise ActionError("invalid", "Kamida 2 ta belgi yozing.")
    role = user.get("role")
    from services.hr_panel import employee_brief
    if role == ROLE_DIRECTOR:
        from services import director
        emps = (await director.search(user, text))[:LIMIT]
        prefix = "#/director/emp/"
    else:
        rows = await q.search_employees(text=text, limit=LIMIT)
        emps = [employee_brief(p) for p in rows]
        prefix = "#/hr/emp/"
    out = {
        "employees": [{**e, "href": f"{prefix}{e['user_id']}"} for e in emps],
        "applications": [], "vacancies": [],
    }
    if role not in (ROLE_HR, ROLE_ADMIN):
        return out

    # Arizalar: ism yoki telefon (telefon — faqat raqamlar bilan ham topilsin)
    seen, apps = set(), []
    found = list(await q.search_applications("full_name", text))
    digits = _digits(text)
    if len(digits) >= 4:
        found += await q.search_applications_by_phone(digits)
    for a in found:
        if a["id"] not in seen:
            seen.add(a["id"])
            apps.append(a)
    apps.sort(key=lambda a: a["id"], reverse=True)
    out["applications"] = [{
        "id": a["id"], "full_name": a.get("full_name"), "position": a.get("vacancy_title"),
        "branch": a.get("branch_name"), "phone": a.get("phone"),
        "status": a.get("status"), "status_label": application_status_label(a),
        "href": f"#/hr/app/{a['id']}",
    } for a in apps[:LIMIT]]

    needle = pylower(text)
    out["vacancies"] = [{
        "id": v["id"], "title": v.get("title"), "branch": v.get("branch_name"),
        "is_active": bool(v.get("is_active")), "href": f"#/hr/vacancies/{v['id']}",
    } for v in await q.list_vacancies(active_only=False)
        if needle in pylower(v.get("title") or "")][:LIMIT]
    return out
