"""🧲 Nomzodlar zaxirasi va 📈 direktor uchun oylik AI tahlil.

Zaxira: ishga olinmagan, lekin AI bali yuqori (yoki HR ⭐ saralagan) nomzodlar. Yangi
vakansiya ochilganda HR ga «bazada N ta mos nomzod bor» xabari, ilovada bir bosishda taklif.

Direktor tahlili: oy bo'yicha xodimlar oqimi (kim, qaysi filialdan, nega ketdi), jarimalar
dinamikasi va arizalar — raqamlar bazadan yig'iladi, AI ularni qisqa xulosaga aylantiradi.
AI ga shaxsiy ma'lumot (ism, telefon) yuborilmaydi — faqat filial kesimidagi raqamlar va sabablar.
"""
import json
import logging
from collections import Counter, defaultdict

from database import ai_queries as aq
from database import queries as q
from database.db import ROLE_ADMIN, ROLE_DIRECTOR, ROLE_HR
from services import ai_client as ai
from services.ai_interview import InterviewError, app_link, VERDICT_LABELS
from utils import esc, fmt_money, match_score, now_tk, parse_money, safe_send

logger = logging.getLogger("hrbot.ai")

POOL_MATCH_MIN = 50


# ================= NOMZODLAR ZAXIRASI =================
def _pool_item(r, match=None, invite=None):
    report = r.get("report") if isinstance(r.get("report"), dict) else {}
    return {
        "id": r["id"], "full_name": r.get("full_name"), "position": r.get("position"),
        "branch": r.get("branch_name"), "status": r.get("status"),
        "created_at": r.get("created_at"), "favorite": bool(r.get("favorite")),
        "score": r.get("score"), "verdict": r.get("verdict"),
        "verdict_label": VERDICT_LABELS.get(r.get("verdict")),
        # Ro'yxatda bitta qisqa gap: AI ning asosiy xulosasi (eski hisobotlarda — summary)
        "summary": (report or {}).get("headline") or (report or {}).get("summary") or None,
        "match": match, "invite": invite, "has_tg": bool(r.get("applicant_tg")),
    }


async def pool(position=None, vacancy_id=None, min_score=None):
    s = await ai.get_settings()
    rows = await aq.talent_pool(min_score or s["ai_pool_threshold"], position=position)
    vac = await q.get_vacancy(vacancy_id) if vacancy_id else None
    if vacancy_id and not vac:
        raise InterviewError("not_found", "Vakansiya topilmadi.")
    invites = await aq.pool_invite_map(vacancy_id) if vac else {}
    out = []
    for r in rows:
        match = None
        if vac:
            match = match_score(r, vac)
            if match < POOL_MATCH_MIN:
                continue
        out.append(_pool_item(r, match, invites.get(r["id"])))
    if vac:
        out.sort(key=lambda x: (-(x["match"] or 0), -(x["score"] or 0)))
    return {"items": out, "threshold": s["ai_pool_threshold"],
            "vacancy": {"id": vac["id"], "title": vac.get("title"),
                        "branch_id": vac.get("branch_id")} if vac else None}


async def vacancy_matches(vacancy_id):
    return (await pool(vacancy_id=vacancy_id))["items"]


async def notify_vacancy_matches(bot, vacancy_id):
    """Yangi vakansiya ochilganda — zaxirada mos nomzodlar bo'lsa HR/adminga xabar."""
    try:
        s = await ai.get_settings()
        if not s["ai_enabled"]:
            return 0
        items = [i for i in await vacancy_matches(vacancy_id) if i["has_tg"]]
        if not items:
            return 0
        vac = await q.get_vacancy(vacancy_id)
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        from aiogram.types import WebAppInfo
        from config import MINIAPP_URL
        top = items[:3]
        lines = [f"🧲 <b>Bazada {len(items)} ta mos nomzod bor!</b>",
                 f"💼 Vakansiya: {esc(vac.get('title') or '—')} (#{vacancy_id})", ""]
        for it in top:
            sc = f"{it['score']}/100" if it["score"] is not None else "⭐"
            lines.append(f"• {esc(it['full_name'] or '—')} — {sc}, moslik {it['match']}%")
        lines.append("\nIlovada bir bosishda taklif yuborishingiz mumkin.")
        markup = None
        if MINIAPP_URL:
            b = InlineKeyboardBuilder()
            b.button(text="📱 Nomzodlarni ko'rish",
                     web_app=WebAppInfo(url=app_link(f"hr/pool/{vacancy_id}")))
            markup = b.as_markup()
        ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | \
            set(await q.all_user_tg_ids(role=ROLE_ADMIN))
        for tid in ids:
            await safe_send(bot, tid, "\n".join(lines), reply_markup=markup)
        return len(items)
    except Exception:
        logger.exception("Zaxira mosligini yuborishda xato (vakansiya %s)", vacancy_id)
        return 0


def _invite_text(vac, branch_name):
    parts = ["👋 <b>Assalomu alaykum!</b>\n",
             f"Gulnora Farm sizni <b>{esc(vac.get('title') or '')}</b> lavozimiga taklif qiladi."]
    for label, key in (("🏢 Filial", None), ("🕒 Smena", "shift"), ("💰 Maosh", "salary"),
                       ("⏰ Ish vaqti", "work_time")):
        val = branch_name if key is None else vac.get(key)
        if val:
            parts.append(f"{label}: {esc(val)}")
    parts.append("\nSiz avval ariza qoldirgansiz va HR bo'limi sizni ushbu vakansiyaga mos deb "
                 "topdi. Qiziqsangiz, «✅ Qiziqaman» tugmasini bosing — HR siz bilan bog'lanadi.")
    return "\n".join(parts)


def invite_kb(pid):
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    b = InlineKeyboardBuilder()
    b.button(text="✅ Qiziqaman", callback_data=f"pool:yes:{pid}")
    b.button(text="❌ Yo'q, rahmat", callback_data=f"pool:no:{pid}")
    b.adjust(2)
    return b.as_markup()


async def invite_from_pool(bot, hr_user, vacancy_id, application_ids):
    """Tanlangan nomzodlarga vakansiya taklifi. {"sent", "skipped", "failed"}."""
    vac = await q.get_vacancy(vacancy_id)
    if not vac or not vac.get("is_active") or vac.get("filled"):
        raise InterviewError("invalid", "Vakansiya faol emas.")
    branch = None
    if vac.get("branch_id"):
        b = await q.get_branch(vac["branch_id"])
        branch = (b or {}).get("name")
    sent = skipped = failed = 0
    for aid in list(dict.fromkeys(int(a) for a in application_ids))[:50]:
        app = await q.get_application(aid)
        if not app or not app.get("applicant_tg") or \
                await aq.recent_pool_invite(aid, vacancy_id):
            skipped += 1
            continue
        pid = await aq.add_pool_invite(aid, vacancy_id, app["applicant_tg"], hr_user["id"])
        ok = await safe_send(bot, app["applicant_tg"], _invite_text(vac, branch),
                             reply_markup=invite_kb(pid))
        if ok:
            sent += 1
        else:
            failed += 1
            await aq.answer_pool_invite(pid, "failed")
    return {"sent": sent, "skipped": skipped, "failed": failed}


async def answer_invite(bot, pid, tg_id, interested):
    """Nomzod «✅ Qiziqaman / ❌ Yo'q» bosdi. True — birinchi javob."""
    inv = await aq.get_pool_invite(pid)
    if not inv or int(inv.get("tg_id") or 0) != int(tg_id):
        return None
    if not await aq.answer_pool_invite(pid, "interested" if interested else "declined"):
        return False
    if interested:
        app = await q.get_application(inv["application_id"])
        vac = await q.get_vacancy(inv["vacancy_id"]) if inv.get("vacancy_id") else None
        text = (f"✅ <b>Nomzod taklifga qiziqish bildirdi!</b>\n"
                f"👤 {esc((app or {}).get('full_name') or '—')}"
                f"{' · ' + esc(app['phone']) if app and app.get('phone') else ''}\n"
                f"💼 {esc((vac or {}).get('title') or '—')} (ariza #{inv['application_id']})")
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        from aiogram.types import WebAppInfo
        from config import MINIAPP_URL
        markup = None
        if MINIAPP_URL:
            b = InlineKeyboardBuilder()
            b.button(text="📱 Arizani ochish",
                     web_app=WebAppInfo(url=app_link(f"hr/app/{inv['application_id']}")))
            markup = b.as_markup()
        ids = set(await q.all_user_tg_ids(role=ROLE_HR)) | \
            set(await q.all_user_tg_ids(role=ROLE_ADMIN))
        for tid in ids:
            await safe_send(bot, tid, text, reply_markup=markup)
    return True


# ================= DIREKTOR UCHUN OYLIK AI TAHLIL =================
def prev_period(period):
    y, m = (int(x) for x in period.split("-"))
    y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y:04d}-{m:02d}"


def _fine_stats(rows):
    by_branch = defaultdict(lambda: {"count": 0, "sum": 0, "cancelled": 0})
    reasons = Counter()
    for f in rows:
        b = by_branch[f["branch"]]
        if f.get("cancelled") or f.get("status") == "cancelled":
            b["cancelled"] += 1
            continue
        b["count"] += 1
        b["sum"] += parse_money(f.get("amount")) or 0
        if f.get("reason"):
            reasons[str(f["reason"]).strip()[:80].lower()] += 1
    total = {"count": sum(b["count"] for b in by_branch.values()),
             "sum": sum(b["sum"] for b in by_branch.values())}
    return dict(by_branch), reasons, total


async def collect_month(period):
    """Tahlil uchun raqamlar (shaxsiy ma'lumotsiz)."""
    left, events, terms = await aq.month_staff_flow(period)
    fines_now = _fine_stats(await aq.month_fines(period))
    fines_prev = _fine_stats(await aq.month_fines(prev_period(period)))
    apps = await aq.month_applications(period)
    heads = {r["branch"]: r["cnt"] for r in await aq.headcount_by_branch()}

    branches = defaultdict(lambda: {"headcount": 0, "left": 0, "left_reasons": [], "hired": 0,
                                    "transferred": 0, "termination_requests": 0,
                                    "fines": 0, "fines_sum": 0, "fines_prev": 0,
                                    "fines_prev_sum": 0, "applications": 0})
    for name, cnt in heads.items():
        branches[name]["headcount"] = cnt
    for r in left:
        b = branches[r["branch"]]
        b["left"] += 1
        if r.get("reason"):
            b["left_reasons"].append(str(r["reason"]).strip()[:120])
    for e in events:
        if e["event_type"] == "hired":
            branches[e["branch"]]["hired"] += e["cnt"]
        elif e["event_type"] == "transferred":
            branches[e["branch"]]["transferred"] += e["cnt"]
    for t in terms:
        branches[t["branch"]]["termination_requests"] += 1
        if t.get("reason") and t.get("status") != "rejected":
            branches[t["branch"]]["left_reasons"].append(str(t["reason"]).strip()[:120])
    for name, st in fines_now[0].items():
        branches[name]["fines"] = st["count"]
        branches[name]["fines_sum"] = st["sum"]
    for name, st in fines_prev[0].items():
        branches[name]["fines_prev"] = st["count"]
        branches[name]["fines_prev_sum"] = st["sum"]
    pos = Counter()
    statuses = Counter()
    for a in apps:
        branches[a["branch"]]["applications"] += 1
        pos[str(a.get("position") or "—")] += 1
        statuses[a.get("status") or "new"] += 1
    for b in branches.values():
        b["left_reasons"] = b["left_reasons"][:8]
    return {
        "period": period,
        "branches": dict(sorted(branches.items(), key=lambda kv: -kv[1]["left"])),
        "totals": {"left": len(left), "hired": sum(b["hired"] for b in branches.values()),
                   "fines": fines_now[2], "fines_prev": fines_prev[2],
                   "applications": len(apps), "applications_by_status": dict(statuses)},
        "top_fine_reasons": fines_now[1].most_common(6),
        "top_positions": pos.most_common(6),
        "ai_interviews": await aq.interviews_in_period(period),
    }


REPORT_SYSTEM = """You are an HR analytics assistant for the director of "Gulnora Farm", a pharmacy chain in Uzbekistan. You receive one month of aggregated HR data by branch: staff who left (with stated reasons), hires, transfers, termination requests, fines (count and amount, compared with the previous month), job applications and screening-interview statistics.

Write a short, practical monthly analysis for the director:
- Identify the branches that are losing staff and the most likely reasons, based only on the stated reasons and numbers. Do not invent causes; if reasons are missing, say so.
- Explain how fines changed compared with the previous month (overall and the branches with notable changes) and the most common fine reasons.
- Note hiring demand (applications, popular positions) and anything unusual.
- Give 3–5 concrete, actionable recommendations.
- Do not mention individual people. Use numbers from the data. Write in Uzbek (Latin script), concise, plain sentences without markdown."""

REPORT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["headline", "sections", "risk_branches", "recommendations"],
    "properties": {
        "headline": {"type": "string"},
        "sections": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["title", "points"],
            "properties": {"title": {"type": "string"},
                           "points": {"type": "array", "items": {"type": "string"}}}}},
        "risk_branches": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["branch", "why"],
            "properties": {"branch": {"type": "string"}, "why": {"type": "string"}}}},
        "recommendations": {"type": "array", "items": {"type": "string"}},
    },
}


def _report_input(data):
    return ("<hr_data>\n" + json.dumps(data, ensure_ascii=False, indent=1).replace("<", "‹")
            + "\n</hr_data>\nWrite the monthly analysis now.")


def _normalize_report(d):
    def s(v, n=600):
        return str(v or "").strip()[:n]
    return {
        "headline": s(d.get("headline"), 400),
        "sections": [{"title": s(x.get("title"), 120),
                      "points": [s(p, 500) for p in (x.get("points") or []) if s(p)][:8]}
                     for x in (d.get("sections") or []) if isinstance(x, dict)][:6],
        "risk_branches": [{"branch": s(x.get("branch"), 120), "why": s(x.get("why"), 400)}
                          for x in (d.get("risk_branches") or []) if isinstance(x, dict)][:6],
        "recommendations": [s(x, 400) for x in (d.get("recommendations") or []) if s(x)][:6],
    }


async def build_director_report(period, user_id=None):
    data = await collect_month(period)
    res = await ai.generate(REPORT_SYSTEM, [{"role": "user", "content": _report_input(data)}],
                            schema=REPORT_SCHEMA, max_tokens=8000, effort="medium",
                            purpose="report", ref=period, timeout=180)
    report = _normalize_report(res.data)
    await aq.save_report(period, json.dumps(report, ensure_ascii=False), data,
                         res.provider, res.model, user_id)
    return await get_director_report(period)


async def get_director_report(period):
    row = await aq.get_report(period)
    if not row:
        return None
    try:
        report = json.loads(row.get("text") or "{}")
    except ValueError:
        report = {"headline": row.get("text") or "", "sections": [], "risk_branches": [],
                  "recommendations": []}
    return {"period": period, "report": report, "data": row.get("data") or {},
            "provider": row.get("provider"), "model": row.get("model"),
            "created_at": row.get("created_at")}


def report_html(r):
    rep = r["report"]
    t = r["data"].get("totals", {}) if r.get("data") else {}
    lines = [f"📈 <b>Oylik AI tahlil — {r['period']}</b>", ""]
    if rep.get("headline"):
        lines += [f"<b>{esc(rep['headline'])}</b>", ""]
    if t:
        f, fp = t.get("fines", {}), t.get("fines_prev", {})
        lines.append(f"👥 Ketdi: <b>{t.get('left', 0)}</b> · Olindi: <b>{t.get('hired', 0)}</b> · "
                     f"Arizalar: <b>{t.get('applications', 0)}</b>")
        lines.append(f"💸 Jarimalar: <b>{f.get('count', 0)}</b> ta ({fmt_money(f.get('sum', 0))}) · "
                     f"o'tgan oy: {fp.get('count', 0)} ta")
        lines.append("")
    if rep.get("risk_branches"):
        lines.append("⚠️ <b>E'tibor talab qiladigan filiallar</b>")
        lines += [f"• <b>{esc(x['branch'])}</b> — {esc(x['why'])}" for x in rep["risk_branches"]]
        lines.append("")
    for sec in rep.get("sections") or []:
        lines.append(f"<b>{esc(sec['title'])}</b>")
        lines += [f"• {esc(p)}" for p in sec["points"]]
        lines.append("")
    if rep.get("recommendations"):
        lines.append("✅ <b>Tavsiyalar</b>")
        lines += [f"{i}. {esc(x)}" for i, x in enumerate(rep["recommendations"], 1)]
    lines.append("\n<i>AI tahlili — raqamlar bazadan, xulosalar tavsiya xarakterida.</i>")
    return "\n".join(lines)[:4000]


async def send_director_report(bot, period):
    """Oy boshida direktor va adminlarga (scheduler)."""
    r = await get_director_report(period) or await build_director_report(period)
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import WebAppInfo
    from config import MINIAPP_URL
    markup = None
    if MINIAPP_URL:
        b = InlineKeyboardBuilder()
        b.button(text="📱 Ilovada ochish", web_app=WebAppInfo(url=app_link(f"director/ai/{period}")))
        markup = b.as_markup()
    ids = set(await q.all_user_tg_ids(role=ROLE_DIRECTOR)) | \
        set(await q.all_user_tg_ids(role=ROLE_ADMIN))
    text = report_html(r)
    for tid in ids:
        await safe_send(bot, tid, text, reply_markup=markup)
    return len(ids)


def current_period():
    return now_tk().strftime("%Y-%m")
