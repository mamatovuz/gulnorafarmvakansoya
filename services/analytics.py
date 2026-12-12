"""📊 Direktor analitikasi — asosiy ko'rsatkichlar (shu oy ⇄ o'tgan oy), oyma-oy tendensiya,
yollash voronkasi, filiallar holati, jarimalar, so'rovlar va ODDIY TILDAGI XULOSALAR.

AI ishlatilmaydi — token sarflanmaydi: xulosalar aniq qoidalar bilan tuziladi va har safar
bir xil natija beradi. Matnlar ilovada (uz/ru) shablon kodlari orqali chiqariladi.
Filialga biriktirilgan direktor faqat o'z filialini ko'radi (`director.branch_scope`).
"""
from database import analytics_queries as aq
from services import director
from utils import now_tk, parse_money

TREND_MONTHS = (3, 6, 12)
STALE_DAYS = 3          # shuncha kundan ortiq ko'rilmagan ariza — e'tibor
OLD_VACANCY_DAYS = 14   # shuncha kundan beri ochiq vakansiya — e'tibor


def month_add(ym, k):
    y, m = map(int, ym.split("-"))
    m += k
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}"


def pct_change(cur, prev):
    cur, prev = cur or 0, prev or 0
    if not prev:
        return None
    return round((cur - prev) * 100 / prev)


def _active_fine(r):
    return r.get("status") != "cancelled" and not r.get("cancelled")


def _num(v):
    return int(v or 0)


def branch_health(b):
    """Filial holati oxirgi 3 oy bo'yicha: ok / warn / bad + sabablar (kodlar)."""
    reasons = []
    level = "ok"
    if b["left"] >= 3 or b["turnover"] >= 25:
        level = "bad"
        reasons.append("left")
    elif b["left"] >= 1 and b["turnover"] >= 10:
        level = "warn"
        reasons.append("left")
    if b["fines_cnt"] >= max(3, b["employees"]):
        reasons.append("fines")
        level = "bad" if level == "bad" or b["fines_cnt"] >= max(6, 2 * b["employees"]) else "warn"
    if b["vacancies"] >= 2:
        reasons.append("vacancies")
        if level == "ok":
            level = "warn"
    return level, reasons


async def dashboard(user, months=6):
    months = months if months in TREND_MONTHS else 6
    scope = await director.branch_scope(user)
    now = now_tk()
    cur = now.strftime("%Y-%m")
    prev = month_add(cur, -1)
    month_list = [month_add(cur, -i) for i in range(months - 1, -1, -1)]
    since = month_list[0] + "-01"
    until = month_add(cur, 1) + "-01"
    since3 = month_add(cur, -2) + "-01"

    # ---------- oyma-oy ----------
    apps = {r["m"]: r for r in await aq.apps_by_month(since, scope)}
    hired = {r["m"]: r["n"] for r in await aq.hired_by_month(since, scope)}
    left = {r["m"]: r["n"] for r in await aq.left_by_month(since, scope)}
    fines = await aq.fines_since(since, scope)
    fsum, fcnt = {}, {}
    for r in fines:
        if _active_fine(r):
            fsum[r["m"]] = fsum.get(r["m"], 0) + (parse_money(r["amount"]) or 0)
            fcnt[r["m"]] = fcnt.get(r["m"], 0) + 1
    trend = [{"month": m, "apps": _num((apps.get(m) or {}).get("apps")),
              "accepted": _num((apps.get(m) or {}).get("accepted")),
              "hired": hired.get(m, 0), "left": left.get(m, 0),
              "fines_cnt": fcnt.get(m, 0), "fines_sum": fsum.get(m, 0)} for m in month_list]
    t_cur, t_prev = trend[-1], trend[-2]

    # ---------- odamlar ----------
    emp_rows = await aq.employees_by_branch(scope)
    employees = sum(r["n"] for r in emp_rows)
    trial = sum(_num(r["trial"]) for r in emp_rows)
    learner = sum(_num(r["learner"]) for r in emp_rows)
    turnover = round(t_cur["left"] * 100 / employees, 1) if employees else 0.0
    start_prev = employees - t_cur["hired"] + t_cur["left"]   # o'tgan oy oxiridagi taxminiy soni
    turnover_prev = round(t_prev["left"] * 100 / start_prev, 1) if start_prev > 0 else 0.0

    # ---------- voronka (tanlangan davr) ----------
    fn = await aq.funnel(since, until, scope)
    funnel = {k: _num(fn.get(k)) for k in ("apps", "reviewed", "interview", "came", "accepted",
                                           "rejected", "pending")}
    dd = fn.get("decision_days")
    funnel["decision_days"] = round(dd, 1) if dd is not None else None
    funnel["conversion"] = round(funnel["accepted"] * 100 / funnel["apps"], 1) if funnel["apps"] else None

    # ---------- filiallar holati (oxirgi 3 oy) ----------
    names = {b["id"]: b["name"] for b in await aq.branches(scope)}
    emp_by = {r["branch_id"]: r["n"] for r in emp_rows}
    left3 = {r["branch_id"]: r["n"] for r in await aq.left_by_branch(since3, scope)}
    hired3 = {r["branch_id"]: r["n"] for r in await aq.hired_by_branch(since3, scope)}
    apps3 = {r["branch_id"]: r["n"] for r in await aq.apps_by_branch(since3, scope)}
    vacs = await aq.open_vacancies(scope)
    vac_by = {}
    for v in vacs:
        vac_by[v["branch_id"]] = vac_by.get(v["branch_id"], 0) + 1
    f3_cnt, f3_sum = {}, {}
    for r in fines:
        if r["m"] >= since3[:7] and _active_fine(r):
            f3_cnt[r["branch_id"]] = f3_cnt.get(r["branch_id"], 0) + 1
            f3_sum[r["branch_id"]] = f3_sum.get(r["branch_id"], 0) + (parse_money(r["amount"]) or 0)
    ids = set(names) | {k for k in emp_by if k}
    if not scope and emp_by.get(None):
        ids.add(None)
    branch_rows = []
    for bid in ids:
        n = emp_by.get(bid, 0)
        lft = left3.get(bid, 0)
        b = {"id": bid, "name": names.get(bid) or ("—" if bid else None), "employees": n,
             "hired": hired3.get(bid, 0), "left": lft, "apps": apps3.get(bid, 0),
             "fines_cnt": f3_cnt.get(bid, 0), "fines_sum": f3_sum.get(bid, 0),
             "vacancies": vac_by.get(bid, 0),
             "turnover": round(lft * 100 / (n + lft), 1) if (n + lft) else 0.0}
        if not scope and not any(b[x] for x in ("employees", "hired", "left", "apps", "fines_cnt", "vacancies")):
            continue   # bo'sh filial (xodim ham, harakat ham yo'q) — ro'yxatni cho'zmaydi
        b["status"], b["reasons"] = branch_health(b)
        branch_rows.append(b)
    order = {"bad": 0, "warn": 1, "ok": 2}
    branch_rows.sort(key=lambda b: (order[b["status"]], -b["employees"], b["name"] or ""))

    # ---------- jarimalar (shu oy) ----------
    fm = [r for r in fines if r["m"] == cur]
    fines_now = {"count": t_cur["fines_cnt"], "sum": t_cur["fines_sum"],
                 "prev_count": t_prev["fines_cnt"], "prev_sum": t_prev["fines_sum"],
                 "pending": sum(1 for r in fm if r["status"] == "pending" and not r["cancelled"]),
                 "executed": sum(1 for r in fm if r["status"] == "executed"),
                 "cancelled": sum(1 for r in fm if not _active_fine(r)),
                 "by_source": {}}
    for r in fm:
        if _active_fine(r):
            src = r.get("source") or "finance"
            fines_now["by_source"][src] = fines_now["by_source"].get(src, 0) + 1

    # ---------- sinov, so'rovlar, AI ----------
    prob = await aq.probation_counts(scope)
    prob_res = await aq.probation_results(since, scope)
    done = sum(prob_res.values())
    probation = {"awaiting": prob.get("awaiting", 0), "active": prob.get("active", 0),
                 "finished": prob.get("finished", 0), "passed": prob_res.get("passed", 0),
                 "dismissed": prob_res.get("dismissed", 0), "no_show": prob_res.get("no_show", 0),
                 "pass_rate": round(prob_res.get("passed", 0) * 100 / done) if done else None}
    requests = await aq.requests_in_month(cur, scope)
    ai_block = None
    try:
        from services import ai_client
        s = await ai_client.get_settings()
        row = await aq.ai_in_month(cur, s["ai_strong_threshold"], scope)
        if s["ai_enabled"] or _num(row.get("evaluated")):
            ai_block = {"evaluated": _num(row.get("evaluated")), "strong": _num(row.get("strong")),
                        "avg_score": round(row["avg_score"]) if row.get("avg_score") is not None else None}
    except Exception:   # AI jadvallari bo'lmagan eski baza — analitika baribir ishlaydi
        ai_block = None
    stale = await aq.stale_new_apps(STALE_DAYS, scope)
    positions = [{"position": r["position"], "apps": r["apps"], "accepted": _num(r["accepted"])}
                 for r in await aq.top_positions(since, scope)]
    old_vac = sorted(vacs, key=lambda v: -(v["days"] or 0))[:5]

    kpis = {
        "employees": {"value": employees, "net": t_cur["hired"] - t_cur["left"]},
        "hired": {"value": t_cur["hired"], "prev": t_prev["hired"], "pct": pct_change(t_cur["hired"], t_prev["hired"])},
        "left": {"value": t_cur["left"], "prev": t_prev["left"], "pct": pct_change(t_cur["left"], t_prev["left"])},
        "turnover": {"value": turnover, "prev": turnover_prev},
        "apps": {"value": t_cur["apps"], "prev": t_prev["apps"], "pct": pct_change(t_cur["apps"], t_prev["apps"])},
        "fines": {"value": t_cur["fines_sum"], "count": t_cur["fines_cnt"], "prev": t_prev["fines_sum"],
                  "pct": pct_change(t_cur["fines_sum"], t_prev["fines_sum"])},
        "vacancies": {"value": len(vacs), "oldest_days": old_vac[0]["days"] if old_vac else None},
        "decision_days": {"value": funnel["decision_days"]},
    }
    data = {
        "period": {"month": cur, "prev": prev, "months": months, "from": month_list[0],
                   "today": now.strftime("%Y-%m-%d")},
        "scope": names.get(scope) if scope else None,
        "kpis": kpis, "trend": trend, "funnel": funnel, "branches": branch_rows,
        "fines": fines_now, "people": {"employees": employees, "trial": trial, "learner": learner},
        "probation": probation, "requests": requests, "ai": ai_block, "positions": positions,
        "vacancies": [{"id": v["id"], "title": v["title"], "branch": v["branch"], "days": v["days"] or 0,
                       "apps": v["apps"]} for v in old_vac],
        "stale_apps": stale,
    }
    data["insights"] = insights(data)
    return data


def insights(d):
    """Direktor uchun oddiy tildagi xulosalar: [{k: shablon kodi, tone, p: [qiymatlar]}].
    tone: good (yaxshi) / warn (e'tibor) / bad (muammo) / info."""
    k = d["kpis"]
    out = []
    h, lf = k["hired"]["value"], k["left"]["value"]
    if h or lf:
        net = h - lf
        out.append({"k": "net", "tone": "good" if net > 0 else "bad" if net < 0 else "info",
                    "p": [h, lf, net]})
    if d["people"]["employees"]:
        t = k["turnover"]["value"]
        out.append({"k": "turnover", "tone": "good" if t < 5 else "bad" if t >= 10 else "warn",
                    "p": [t]})
    a = k["apps"]
    if a["pct"] is not None and abs(a["pct"]) >= 10:
        out.append({"k": "apps_up" if a["pct"] > 0 else "apps_down",
                    "tone": "good" if a["pct"] > 0 else ("warn" if a["pct"] <= -30 else "info"),
                    "p": [a["prev"], a["value"], abs(a["pct"])]})
    bad = [b for b in d["branches"] if b["status"] == "bad"]
    if bad:
        b = max(bad, key=lambda x: (x["left"], x["fines_cnt"]))
        out.append({"k": "branch_bad", "tone": "bad",
                    "p": [b["name"] or "—", b["left"], b["fines_cnt"], len(bad)]})
    f = k["fines"]
    if f["pct"] is not None and abs(f["pct"]) >= 15:
        out.append({"k": "fines_up" if f["pct"] > 0 else "fines_down",
                    "tone": "bad" if f["pct"] > 0 else "good", "p": [f["value"], abs(f["pct"])]})
    if d["stale_apps"]:
        out.append({"k": "stale", "tone": "bad", "p": [d["stale_apps"], STALE_DAYS]})
    if d["probation"]["finished"]:
        out.append({"k": "probation", "tone": "warn", "p": [d["probation"]["finished"]]})
    if d["vacancies"] and d["vacancies"][0]["days"] >= OLD_VACANCY_DAYS:
        v = d["vacancies"][0]
        out.append({"k": "old_vacancy", "tone": "warn",
                    "p": [v["title"], v["branch"] or "—", v["days"], v["apps"]]})
    dd = d["funnel"]["decision_days"]
    if dd is not None:
        out.append({"k": "decision", "tone": "good" if dd <= 3 else "bad" if dd > 7 else "info",
                    "p": [dd]})
    if d["ai"] and d["ai"]["evaluated"]:
        out.append({"k": "ai", "tone": "info",
                    "p": [d["ai"]["evaluated"], d["ai"]["avg_score"] or 0, d["ai"]["strong"]]})
    if not any(i["tone"] in ("bad", "warn") for i in out):
        out.append({"k": "all_good", "tone": "good", "p": []})
    rank = {"bad": 0, "warn": 1, "good": 2, "info": 3}
    out.sort(key=lambda i: rank[i["tone"]])
    return out
