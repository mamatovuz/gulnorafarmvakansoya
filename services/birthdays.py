"""🎂 Tug'ilgan kunlar — HR, admin, direktor va filial rahbari uchun (Mini App).

Kim ko'radi: HR/admin/direktor — hamma filiallar; filial rahbari — faqat o'z
filiali (`manager_branch_id`). «🎉 Tabriklash» xodimga bot orqali xabar yuboradi;
bir yuboruvchi bir xodimni yiliga bir marta tabriklaydi (atomik qayd), xabar
yetib bormasa qayd bekor qilinadi — qayta urinish mumkin.
"""
from datetime import date

from database import queries as q
from database.db import ROLE_ADMIN, ROLE_DIRECTOR, ROLE_HR
from services import manager as mgr
from services.manager import ActionError
from utils import esc, now_tk, safe_send

ALL_BRANCH_ROLES = (ROLE_HR, ROLE_ADMIN, ROLE_DIRECTOR)
GREET_DAYS_AFTER = 3          # tug'ilgan kundan keyin shuncha kun ichida ham tabriklash mumkin
MAX_TEXT = 1000

DEFAULT_TEXT = (
    "Siz bilan bir jamoada ishlayotganimizdan xursandmiz! Sog'lik, baxt va "
    "ishlaringizda omad tilaymiz. Yangi yoshingiz muborak bo'lsin! 🎉"
)
ROLE_SIGN = {"hr": "HR bo'limi", "admin": "Administrator", "director": "Direktor",
             "manager": "Filial rahbari"}


def parse_birth(text):
    """'DD.MM.YYYY' → date yoki None."""
    try:
        d, m, y = (int(x) for x in str(text or "").strip().split("."))
        return date(y, m, d)
    except (TypeError, ValueError):
        return None


def _in_year(born, year):
    """Shu yildagi tug'ilgan kun (29-fevral kabisa bo'lmagan yilda — 28-fevral)."""
    try:
        return born.replace(year=year)
    except ValueError:
        return date(year, 2, 28)


def next_birthday(born, today):
    """(eng yaqin tug'ilgan kun sanasi, necha kun qoldi, nechaga to'ladi).
    Yaqinda o'tgan (≤ GREET_DAYS_AFTER kun oldin) bo'lsa — o'sha (manfiy kun)."""
    best = None
    for year in (today.year - 1, today.year, today.year + 1):
        when = _in_year(born, year)
        left = (when - today).days
        if left >= -GREET_DAYS_AFTER and (best is None or left < best[1]):
            best = (when, left)
    when, left = best
    return when, left, when.year - born.year


async def _scope(user):
    """None — barcha filiallar; aks holda rahbar filiali id si."""
    role = (user or {}).get("role")
    if role in ALL_BRANCH_ROLES:
        return None
    if role in mgr.MANAGER_ROLES:
        bid = await mgr.manager_branch_id(user)
        if bid:
            return bid
    raise ActionError("forbidden", "Bu bo'limga ruxsat yo'q.")


async def can_view(user):
    try:
        await _scope(user)
        return True
    except ActionError:
        return False


async def upcoming(user, days=30):
    """Yaqin `days` kundagi tug'ilgan kunlar: bugun, yaqinda o'tgan, shu hafta, keyinroq."""
    bid = await _scope(user)
    days = max(1, min(int(days or 30), 120))
    today = now_tk().date()
    items = []
    for r in await q.employees_with_birthdays(branch_id=bid):
        born = parse_birth(r.get("birth_date"))
        if not born or born >= today:
            continue
        when, left, age = next_birthday(born, today)
        if left > days:
            continue
        items.append({
            "user_id": r["user_id"], "full_name": r.get("full_name"),
            "branch": r.get("branch_name"), "position": r.get("position"),
            "date": when.strftime("%d.%m"), "days_left": left, "age": age,
            "year": when.year, "has_tg": bool(r.get("tg_id")),
            "can_greet": bool(r.get("tg_id")) and left <= 0,
        })
    items.sort(key=lambda i: (i["days_left"], i["full_name"] or ""))
    by_year = {}
    for year in {i["year"] for i in items}:
        by_year[year] = await q.birthday_greetings_for(
            year, [i["user_id"] for i in items if i["year"] == year])
    for i in items:
        senders = by_year.get(i["year"], {}).get(i["user_id"], [])
        i["greeted_by_me"] = user["id"] in senders
        i["greetings"] = len(senders)
    return {
        "today": [i for i in items if i["days_left"] == 0],
        "recent": [i for i in items if i["days_left"] < 0],
        "week": [i for i in items if 0 < i["days_left"] <= 7],
        "later": [i for i in items if i["days_left"] > 7],
        "default_text": DEFAULT_TEXT, "days": days,
    }


async def today_to_greet(user):
    """Bosh sahifa eslatmasi: bugun tug'ilgan, men hali tabriklamagan xodimlar soni."""
    if not await can_view(user):
        return 0
    data = await upcoming(user, days=1)
    return sum(1 for i in data["today"] if i["can_greet"] and not i["greeted_by_me"])


async def greet(bot, user, actor_tg, uid, text=None):
    """«🎉 Tabriklash» — xodimga bot orqali tabrik. Qaytaradi: {"sent": True, "age"}."""
    bid = await _scope(user)
    p = await q.get_employee_profile(uid)
    if not p:
        raise ActionError("not_found", "Xodim topilmadi.")
    if bid is not None and p.get("branch_id") != bid:
        raise ActionError("forbidden", "Bu xodim sizning filialingizga tegishli emas.")
    born = parse_birth(p.get("birth_date"))
    if not born:
        raise ActionError("invalid", "Xodimning tug'ilgan sanasi kiritilmagan.")
    when, left, age = next_birthday(born, now_tk().date())
    if left > 0:
        raise ActionError("invalid", "Tabriklash faqat tug'ilgan kunida (yoki keyingi "
                                     f"{GREET_DAYS_AFTER} kun ichida) mumkin.")
    target = await q.get_user_by_id(uid)
    if not target or not target.get("tg_id"):
        raise ActionError("invalid", "Xodim botga ulanmagan — tabrik yuborib bo'lmaydi.")
    body = (text or "").strip()[:MAX_TEXT] or DEFAULT_TEXT
    if not await q.add_birthday_greeting_if(uid, when.year, user["id"]):
        raise ActionError("handled", "Siz bu xodimni allaqachon tabriklagansiz.")
    sign = ROLE_SIGN.get(user.get("role") or "")
    sender = esc(user.get("full_name") or "") + (f", {sign}" if sign else "")
    msg = (f"🎂 <b>Tug'ilgan kuningiz bilan, {esc(target.get('full_name') or '')}!</b>\n\n"
           f"{esc(body)}\n\n"
           f"— <i>{sender}</i>\n"
           "🌿 Gulnora Farm jamoasi")
    if not await safe_send(bot, target["tg_id"], msg):
        await q.delete_birthday_greeting(uid, when.year, user["id"])
        raise ActionError("invalid", "Xabar yetib bormadi (xodim botni to'xtatgan "
                                     "bo'lishi mumkin).")
    await q.add_log(actor_tg, user.get("full_name"), "tugilgan_kun_tabrik",
                    f"{target.get('full_name')} ({age} yosh)")
    return {"sent": True, "age": age}
