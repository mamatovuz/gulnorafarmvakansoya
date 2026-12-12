"""📊 Direktor analitikasi uchun SQL (faqat o'qish). Hammasi bazada GROUP BY bilan sanaladi.

`bid` berilsa — faqat shu filial (filialga biriktirilgan direktor). Vaqtlar Toshkent
vaqtida matn ko'rinishida saqlanadi («YYYY-MM-DD HH:MM:SS»), shuning uchun oy —
`substr(created_at,1,7)`. Ulanish `queries._conn()` orqali (testlarda DB almashtiriladi).
"""
from database import queries as q


async def _all(sql, params=()):
    db = await q._conn()
    try:
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def _one(sql, params=()):
    rows = await _all(sql, params)
    return rows[0] if rows else {}


def _flt(col, bid):
    return (f" AND {col}=?", [bid]) if bid else ("", [])


# ---------------- oyma-oy tendensiya ----------------
async def apps_by_month(since, bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT substr(created_at,1,7) AS m, COUNT(*) AS apps, "
        "SUM(status='accepted') AS accepted, SUM(status='rejected') AS rejected "
        f"FROM applications WHERE created_at>=?{f} GROUP BY m", [since] + p)


async def hired_by_month(since, bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT substr(created_at,1,7) AS m, COUNT(*) AS n FROM hr_events "
        f"WHERE event_type='hired' AND created_at>=?{f} GROUP BY m", [since] + p)


async def left_by_month(since, bid=None):
    """Ishdan ketganlar — `dismissed_employees` arxivi (har qanday bo'shatish yo'li shu yerga yoziladi)."""
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT substr(dismissed_at,1,7) AS m, COUNT(*) AS n FROM dismissed_employees "
        f"WHERE dismissed_at>=?{f} GROUP BY m", [since] + p)


async def fines_since(since, bid=None):
    """Jarimalar (summa matn — Python'da sanaladi)."""
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT substr(created_at,1,7) AS m, amount, status, cancelled, source, branch_id "
        f"FROM fines WHERE created_at>=?{f}", [since] + p)


# ---------------- hozirgi holat ----------------
async def branches(bid=None):
    f, p = _flt("id", bid)
    return await _all(f"SELECT id, name FROM branches WHERE 1=1{f} ORDER BY name", p)


async def employees_by_branch(bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT branch_id, COUNT(*) AS n, SUM(emp_status='trial') AS trial, "
        f"SUM(emp_status='learner') AS learner FROM employee_profiles WHERE 1=1{f} "
        "GROUP BY branch_id", p)


async def left_by_branch(since, bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT branch_id, COUNT(*) AS n FROM dismissed_employees "
        f"WHERE dismissed_at>=?{f} GROUP BY branch_id", [since] + p)


async def hired_by_branch(since, bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT branch_id, COUNT(*) AS n FROM hr_events WHERE event_type='hired' "
        f"AND created_at>=?{f} GROUP BY branch_id", [since] + p)


async def apps_by_branch(since, bid=None):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT branch_id, COUNT(*) AS n FROM applications "
        f"WHERE created_at>=?{f} GROUP BY branch_id", [since] + p)


async def open_vacancies(bid=None):
    f, p = _flt("v.branch_id", bid)
    return await _all(
        "SELECT v.id, v.title, v.branch_id, b.name AS branch, v.created_at, "
        "CAST(julianday(datetime('now','+5 hours')) - julianday(v.created_at) AS INTEGER) AS days, "
        "(SELECT COUNT(*) FROM applications a WHERE a.vacancy_id=v.id) AS apps "
        "FROM vacancies v LEFT JOIN branches b ON b.id=v.branch_id "
        f"WHERE v.is_active=1 AND COALESCE(v.filled,0)=0{f} ORDER BY v.created_at", p)


# ---------------- yollash voronkasi ----------------
async def funnel(since, until, bid=None):
    f, p = _flt("a.branch_id", bid)
    return await _one(
        "SELECT COUNT(*) AS apps, SUM(a.status<>'new') AS reviewed, "
        "SUM(EXISTS(SELECT 1 FROM interviews i WHERE i.application_id=a.id)) AS interview, "
        "SUM(EXISTS(SELECT 1 FROM interviews i WHERE i.application_id=a.id AND i.attendance='came')) AS came, "
        "SUM(a.status='accepted') AS accepted, SUM(a.status='rejected') AS rejected, "
        "SUM(a.status='new') AS pending, "
        "AVG(CASE WHEN a.handled_at IS NOT NULL AND a.status IN ('accepted','rejected') "
        "    THEN julianday(a.handled_at) - julianday(a.created_at) END) AS decision_days "
        f"FROM applications a WHERE a.created_at>=? AND a.created_at<?{f}", [since, until] + p)


async def stale_new_apps(days=3, bid=None):
    f, p = _flt("branch_id", bid)
    row = await _one(
        "SELECT COUNT(*) AS n FROM applications WHERE status='new' "
        f"AND julianday(datetime('now','+5 hours')) - julianday(created_at) > ?{f}", [days] + p)
    return int(row.get("n") or 0)


async def top_positions(since, bid=None, limit=6):
    f, p = _flt("branch_id", bid)
    return await _all(
        "SELECT COALESCE(NULLIF(TRIM(position),''),'—') AS position, COUNT(*) AS apps, "
        "SUM(status='accepted') AS accepted FROM applications "
        f"WHERE created_at>=?{f} GROUP BY 1 ORDER BY apps DESC LIMIT ?",
        [since] + p + [limit])


# ---------------- odamlar / so'rovlar / AI ----------------
async def probation_counts(bid=None):
    f, p = _flt("branch_id", bid)
    rows = await _all(
        "SELECT status, COUNT(*) AS n FROM probations "
        f"WHERE status IN ('awaiting','active','finished'){f} GROUP BY status", p)
    return {r["status"]: r["n"] for r in rows}


async def probation_results(since, bid=None):
    """Sinov natijalari (shu davrda boshlanganlar): passed / dismissed / no_show."""
    f, p = _flt("branch_id", bid)
    rows = await _all(
        "SELECT status, COUNT(*) AS n FROM probations WHERE created_at>=? "
        f"AND status IN ('passed','dismissed','no_show'){f} GROUP BY status", [since] + p)
    return {r["status"]: r["n"] for r in rows}


async def requests_in_month(month, bid=None):
    fb, pb = _flt("branch_id", bid)
    fe, pe = _flt("ep.branch_id", bid)
    ft, pt = _flt("from_branch_id", bid)
    dayoff = await _one(f"SELECT COUNT(*) AS n FROM dayoff_requests WHERE substr(created_at,1,7)=?{fb}",
                        [month] + pb)
    adv = await _one(
        "SELECT COUNT(*) AS n, COALESCE(SUM(ar.amount),0) AS total FROM advance_requests ar "
        "LEFT JOIN employee_profiles ep ON ep.user_id=ar.user_id "
        f"WHERE ar.period=? AND ar.status<>'declined'{fe}", [month] + pe)
    raises = await _one(
        f"SELECT COUNT(*) AS n FROM salary_raise_requests WHERE substr(created_at,1,7)=?{fb}",
        [month] + pb)
    transfers = await _one(
        f"SELECT COUNT(*) AS n FROM branch_transfer_requests WHERE substr(created_at,1,7)=?{ft}",
        [month] + pt)
    mreq = await _one(
        f"SELECT COUNT(*) AS n FROM manager_requests WHERE substr(created_at,1,7)=?{fb}",
        [month] + pb)
    return {"dayoff": dayoff.get("n") or 0, "advance": adv.get("n") or 0,
            "advance_sum": int(adv.get("total") or 0), "raises": raises.get("n") or 0,
            "transfers": transfers.get("n") or 0, "manager": mreq.get("n") or 0}


async def ai_in_month(month, strong_min, bid=None):
    f, p = _flt("a.branch_id", bid)
    return await _one(
        "SELECT COUNT(*) AS evaluated, AVG(i.score) AS avg_score, "
        "SUM(i.score>=?) AS strong FROM ai_interviews i "
        "JOIN applications a ON a.id=i.application_id "
        f"WHERE i.status='evaluated' AND substr(COALESCE(i.evaluated_at,i.created_at),1,7)=?{f}",
        [strong_min, month] + p)
