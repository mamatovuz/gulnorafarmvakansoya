"""🤖 AI bo'limi uchun baza so'rovlari (ai_interviews / ai_usage / ai_rubrics / ai_reports).

Ulanish `queries._conn()` orqali — testlardagi DB_PATH almashtirish shu yerga ham ta'sir qiladi.
Vaqtlar Toshkent vaqtida (datetime('now','+5 hours')), boshqa jadvallar bilan bir xil.
"""
import json

from database import queries as q

NOW = "datetime('now','+5 hours')"
OPEN_STATUSES = ("invited", "active")


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for key, default in (("messages", []), ("report", None), ("analysis", None)):
        raw = d.get(key)
        if isinstance(raw, str):
            try:
                d[key] = json.loads(raw)
            except ValueError:
                d[key] = default
    return d


async def _fetchone(sql, params=()):
    db = await q._conn()
    try:
        cur = await db.execute(sql, params)
        return await cur.fetchone()
    finally:
        await db.close()


async def _fetchall(sql, params=()):
    db = await q._conn()
    try:
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def _execute(sql, params=()):
    db = await q._conn()
    try:
        cur = await db.execute(sql, params)
        await db.commit()
        return cur.rowcount, cur.lastrowid
    finally:
        await db.close()


# ================= FOYDALANISH (TOKENLAR) =================
async def log_usage(purpose, provider, model, input_tokens=0, output_tokens=0, ok=True,
                    error=None, ref=None):
    await _execute(
        "INSERT INTO ai_usage (purpose, provider, model, input_tokens, output_tokens, ok, error, ref) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (purpose, provider, model, int(input_tokens or 0), int(output_tokens or 0),
         1 if ok else 0, (error or "")[:500] or None, None if ref is None else str(ref)),
    )


async def usage_period(period):
    """YYYY-MM oyidagi chaqiruvlar: model bo'yicha + oxirgi xato."""
    rows = await _fetchall(
        "SELECT provider, model, COUNT(*) AS calls, SUM(ok=0) AS errors, "
        "COALESCE(SUM(input_tokens),0) AS input_tokens, "
        "COALESCE(SUM(output_tokens),0) AS output_tokens "
        "FROM ai_usage WHERE substr(created_at,1,7)=? GROUP BY provider, model "
        "ORDER BY calls DESC", (period,))
    last_error = await _fetchone(
        "SELECT error, created_at, provider FROM ai_usage WHERE ok=0 ORDER BY id DESC LIMIT 1")
    return rows, (dict(last_error) if last_error else None)


async def month_tokens(period=None):
    """Shu (yoki berilgan YYYY-MM) oydagi jami tokenlar — oylik limit uchun."""
    row = await _fetchone(
        "SELECT COALESCE(SUM(input_tokens + output_tokens),0) AS t FROM ai_usage "
        "WHERE substr(created_at,1,7)=" + ("?" if period else "substr(datetime('now','+5 hours'),1,7)"),
        (period,) if period else ())
    return int(row["t"] if row else 0)


async def usage_by_purpose(period):
    """Token qayerga ketyapti: suhbat / baholash / hisobot / ovoz / sinov."""
    return await _fetchall(
        "SELECT purpose, COUNT(*) AS calls, SUM(ok=0) AS errors, "
        "COALESCE(SUM(input_tokens),0) AS input_tokens, COALESCE(SUM(output_tokens),0) AS output_tokens "
        "FROM ai_usage WHERE substr(created_at,1,7)=? GROUP BY purpose ORDER BY "
        "SUM(input_tokens + output_tokens) DESC", (period,))


# ================= SUHBATLAR =================
async def create_interview(application_id, user_id, tg_id, lang, invited_by=None):
    """Ariza uchun ochiq/baholangan suhbat bo'lmasa — yangisini yaratadi (atomik).
    Yangi id yoki None (allaqachon bor) qaytaradi."""
    rowcount, lastrowid = await _execute(
        "INSERT INTO ai_interviews (application_id, user_id, tg_id, lang, invited_by) "
        "SELECT ?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM ai_interviews "
        "WHERE application_id=? AND status IN ('invited','active','finished','evaluated'))",
        (application_id, user_id, tg_id, lang, invited_by, application_id),
    )
    return lastrowid if rowcount else None


async def get_interview(iid):
    return _row(await _fetchone("SELECT * FROM ai_interviews WHERE id=?", (iid,)))


async def latest_for_application(aid):
    return _row(await _fetchone(
        "SELECT * FROM ai_interviews WHERE application_id=? ORDER BY id DESC LIMIT 1", (aid,)))


async def open_for_tg(tg_id):
    """Nomzodning ochiq (taklif qilingan / davom etayotgan) oxirgi suhbati."""
    return _row(await _fetchone(
        "SELECT * FROM ai_interviews WHERE tg_id=? AND status IN ('invited','active') "
        "ORDER BY id DESC LIMIT 1", (tg_id,)))


async def latest_for_tg(tg_id):
    return _row(await _fetchone(
        "SELECT * FROM ai_interviews WHERE tg_id=? ORDER BY id DESC LIMIT 1", (tg_id,)))


async def set_status_if(iid, status, allowed, **fields):
    """Holatni faqat `allowed` dan o'zgartiradi (atomik). Qo'shimcha ustunlar ham yoziladi;
    qiymat "__now__" bo'lsa — joriy Toshkent vaqti."""
    allowed = tuple(allowed)
    sets = ["status=?"]
    params = [status]
    for key, value in fields.items():
        if value == "__now__":
            sets.append(f"{key}={NOW}")
        else:
            sets.append(f"{key}=?")
            params.append(value)
    rowcount, _ = await _execute(
        f"UPDATE ai_interviews SET {', '.join(sets)} "
        f"WHERE id=? AND status IN ({','.join('?' * len(allowed))})",
        (*params, iid, *allowed))
    return rowcount > 0


async def claim_busy(iid, stale_seconds=180):
    """AI javob yozayotganda ikkinchi javob qabul qilinmasin (bot + ilova parallel)."""
    rowcount, _ = await _execute(
        f"UPDATE ai_interviews SET busy_at={NOW} WHERE id=? AND (busy_at IS NULL OR "
        f"busy_at <= datetime('now','+5 hours','-{int(stale_seconds)} seconds'))", (iid,))
    return rowcount > 0


async def release_busy(iid):
    await _execute("UPDATE ai_interviews SET busy_at=NULL WHERE id=?", (iid,))


async def save_messages(iid, messages, turns, channel=None):
    await _execute(
        "UPDATE ai_interviews SET messages=?, turns=?, channel=COALESCE(?, channel), "
        f"error=NULL, last_at={NOW} WHERE id=?",
        (json.dumps(messages, ensure_ascii=False), int(turns), channel, iid))


async def save_analysis(iid, analysis):
    """AI ning arizani dastlabki tahlili (moslik, aniqlanadigan jihatlar, savollar rejasi)."""
    await _execute("UPDATE ai_interviews SET analysis=? WHERE id=?",
                   (json.dumps(analysis, ensure_ascii=False), iid))


def events_count(iv):
    """HR uchun «voqealar» soni: xabarlar + baho (o'qilmaganlarni hisoblash uchun)."""
    return len(iv.get("messages") or []) + (1 if iv.get("status") == "evaluated" else 0)


async def mark_seen(iid, events):
    """HR chatni ochdi — shu paytgacha bo'lgan voqealar o'qilgan."""
    await _execute("UPDATE ai_interviews SET hr_seen=MAX(COALESCE(hr_seen,0), ?) WHERE id=?",
                   (int(events), iid))


async def chat_rows(days=180, limit=400):
    """💬 HR chat ro'yxati: so'nggi arizalar + har birining oxirgi AI suhbati
    (oxirgi faollik bo'yicha, yangilari yuqorida)."""
    rows = await _fetchall(
        f"""SELECT a.id AS aid, a.full_name, a.status AS app_status, a.created_at AS app_at,
                   a.favorite, a.phone, a.user_id, a.accept_kind,
                   COALESCE(v.title, a.position) AS position,
                   b.name AS branch_name, u.tg_id AS applicant_tg,
                   i.id AS iid, i.status, i.messages, i.turns, i.score, i.verdict,
                   i.analysis, i.hr_seen, i.error, i.created_at AS iv_at,
                   COALESCE(i.last_at, i.created_at) AS iv_last
            FROM applications a
            LEFT JOIN vacancies v ON v.id=a.vacancy_id
            LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
            LEFT JOIN users u ON u.id=a.user_id
            LEFT JOIN ai_interviews i ON i.id=(SELECT MAX(id) FROM ai_interviews
                                               WHERE application_id=a.id)
            WHERE a.created_at >= datetime('now','+5 hours','-{int(days)} days')
            ORDER BY MAX(COALESCE(i.last_at, i.created_at, a.created_at), a.created_at) DESC,
                     a.id DESC
            LIMIT {int(limit)}""")
    return [_row(r) for r in rows]


async def unread_chats_count():
    """HR bosh sahifasi: yangi xabari yoki yangi bahosi bor (ko'rilmagan) AI suhbatlar."""
    rows = await _fetchall(
        "SELECT i.messages, i.status, i.hr_seen FROM ai_interviews i "
        "JOIN applications a ON a.id=i.application_id "
        "WHERE i.id=(SELECT MAX(id) FROM ai_interviews WHERE application_id=i.application_id) "
        "AND a.status NOT IN ('accepted','rejected') "
        "AND COALESCE(i.last_at, i.created_at) >= datetime('now','+5 hours','-60 days')")
    return sum(1 for r in rows if events_count(_row(r)) > int(r.get("hr_seen") or 0))


async def set_error(iid, error):
    await _execute("UPDATE ai_interviews SET error=? WHERE id=?", ((error or "")[:500], iid))


async def save_evaluation(iid, score, verdict, report, provider, model):
    await _execute(
        f"UPDATE ai_interviews SET status='evaluated', score=?, verdict=?, report=?, "
        f"provider=?, model=?, error=NULL, evaluated_at={NOW}, last_at={NOW}, "
        f"hr_feedback=NULL WHERE id=?",
        (int(score), verdict, json.dumps(report, ensure_ascii=False), provider, model, iid))


async def mark_alerted_if(iid):
    rowcount, _ = await _execute(
        "UPDATE ai_interviews SET alerted=1 WHERE id=? AND alerted=0", (iid,))
    return rowcount > 0


async def set_feedback(iid, value, user_id):
    rowcount, _ = await _execute(
        f"UPDATE ai_interviews SET hr_feedback=?, feedback_by=?, feedback_at={NOW} "
        "WHERE id=? AND status='evaluated'", (value, user_id, iid))
    return rowcount > 0


async def feedback_stats():
    row = await _fetchone(
        "SELECT SUM(hr_feedback='correct') AS correct, SUM(hr_feedback='wrong') AS wrong, "
        "SUM(status='evaluated') AS evaluated FROM ai_interviews")
    d = dict(row) if row else {}
    return {k: int(d.get(k) or 0) for k in ("correct", "wrong", "evaluated")}


async def interviews_in_period(period):
    row = await _fetchone(
        "SELECT COUNT(*) AS total, SUM(status='evaluated') AS evaluated, "
        "SUM(verdict='strong') AS strong, AVG(score) AS avg_score "
        "FROM ai_interviews WHERE substr(created_at,1,7)=?", (period,))
    d = dict(row) if row else {}
    return {"total": int(d.get("total") or 0), "evaluated": int(d.get("evaluated") or 0),
            "strong": int(d.get("strong") or 0),
            "avg_score": round(d["avg_score"]) if d.get("avg_score") is not None else None}


async def ai_map_for_apps(aids):
    """{application_id: {score, verdict, status}} — ro'yxatlarda ball ko'rsatish uchun."""
    aids = [int(a) for a in aids if a]
    if not aids:
        return {}
    rows = await _fetchall(
        f"SELECT i.application_id, i.score, i.verdict, i.status FROM ai_interviews i "
        f"JOIN (SELECT application_id, MAX(id) AS mid FROM ai_interviews "
        f"WHERE application_id IN ({','.join('?' * len(aids))}) GROUP BY application_id) m "
        f"ON m.mid=i.id", aids)
    return {r["application_id"]: r for r in rows}


async def due_for_reminder(hours=20):
    """Taklif qilingan, lekin boshlanmagan va hali eslatilmagan suhbatlar."""
    return [_row(r) for r in await _fetchall(
        "SELECT * FROM ai_interviews WHERE status='invited' AND reminded=0 AND "
        f"created_at <= datetime('now','+5 hours','-{int(hours)} hours')")]


async def mark_reminded(iid):
    await _execute("UPDATE ai_interviews SET reminded=1 WHERE id=?", (iid,))


async def due_for_expiry(hours=72):
    """Uzoq vaqt javobsiz qolgan ochiq suhbatlar."""
    return [_row(r) for r in await _fetchall(
        "SELECT * FROM ai_interviews WHERE status IN ('invited','active') AND "
        f"COALESCE(started_at, created_at) <= datetime('now','+5 hours','-{int(hours)} hours')")]


async def stuck_finished(minutes=10):
    """Tugagan, lekin baholanmay qolgan (masalan, qayta ishga tushish) suhbatlar."""
    return [_row(r) for r in await _fetchall(
        "SELECT * FROM ai_interviews WHERE status='finished' AND error IS NULL AND "
        f"finished_at <= datetime('now','+5 hours','-{int(minutes)} minutes')")]


# ================= NOMZODLAR ZAXIRASI =================
async def talent_pool(min_score=65, position=None, limit=100):
    """Ishga olinmagan, lekin yaxshi nomzodlar: AI bali yuqori yoki ⭐ saralangan.
    Har nomzoddan (user) faqat eng so'nggi arizasi."""
    sql = """
        SELECT a.id, a.user_id, a.full_name, a.phone, a.status, a.created_at,
               COALESCE(v.title, a.position) AS position, a.branch_id, a.vacancy_id,
               b.name AS branch_name, a.shift, a.gender, a.city, a.district,
               COALESCE(a.favorite, 0) AS favorite, u.tg_id AS applicant_tg, u.role AS user_role,
               i.score, i.verdict, i.report
        FROM applications a
        JOIN (SELECT user_id, MAX(id) AS mid FROM applications GROUP BY user_id) last
             ON last.mid=a.id
        LEFT JOIN vacancies v ON v.id=a.vacancy_id
        LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
        LEFT JOIN users u ON u.id=a.user_id
        LEFT JOIN ai_interviews i ON i.id=(SELECT MAX(id) FROM ai_interviews
                                           WHERE application_id=a.id AND status='evaluated')
        WHERE a.status IN ('rejected','waiting')
          AND COALESCE(u.role,'candidate')='candidate'
          AND COALESCE(u.blocked,0)=0
          AND (i.score >= ? OR COALESCE(a.favorite,0)=1)
          AND a.created_at >= datetime('now','+5 hours','-365 days')
        ORDER BY COALESCE(i.score,0) DESC, a.id DESC
    """
    rows = [_row(r) for r in await _fetchall(sql, (int(min_score),))]
    if position:
        needle = q._py_lower(position)
        rows = [r for r in rows if needle in q._py_lower(r.get("position") or "")]
    return rows[:limit]


# ================= MEZONLAR =================
async def list_rubrics():
    return await _fetchall("SELECT * FROM ai_rubrics ORDER BY position")


async def get_rubric(key):
    row = await _fetchone("SELECT * FROM ai_rubrics WHERE position=?", (key,))
    return dict(row) if row else None


async def upsert_rubric(key, title, requirements, user_id):
    await _execute(
        f"INSERT INTO ai_rubrics (position, title, requirements, updated_by, updated_at) "
        f"VALUES (?,?,?,?,{NOW}) ON CONFLICT(position) DO UPDATE SET title=excluded.title, "
        f"requirements=excluded.requirements, updated_by=excluded.updated_by, "
        f"updated_at=excluded.updated_at",
        (key, title, requirements, user_id))


async def delete_rubric(key):
    rowcount, _ = await _execute("DELETE FROM ai_rubrics WHERE position=?", (key,))
    return rowcount > 0


# ================= DIREKTOR TAHLILI =================
async def get_report(period):
    row = await _fetchone("SELECT * FROM ai_reports WHERE period=?", (period,))
    if not row:
        return None
    d = dict(row)
    try:
        d["data"] = json.loads(d.get("data") or "{}")
    except ValueError:
        d["data"] = {}
    return d


async def save_report(period, text, data, provider, model, user_id=None):
    await _execute(
        f"INSERT INTO ai_reports (period, text, data, provider, model, created_by, created_at) "
        f"VALUES (?,?,?,?,?,?,{NOW}) ON CONFLICT(period) DO UPDATE SET text=excluded.text, "
        f"data=excluded.data, provider=excluded.provider, model=excluded.model, "
        f"created_by=excluded.created_by, created_at=excluded.created_at",
        (period, text, json.dumps(data, ensure_ascii=False), provider, model, user_id))


async def list_reports(limit=12):
    return await _fetchall(
        "SELECT period, provider, model, created_at FROM ai_reports ORDER BY period DESC "
        f"LIMIT {int(limit)}")


# ================= ZAXIRADAN TAKLIF =================
async def add_pool_invite(application_id, vacancy_id, tg_id, invited_by, status="sent"):
    _, lastrowid = await _execute(
        "INSERT INTO pool_invites (application_id, vacancy_id, tg_id, invited_by, status) "
        "VALUES (?,?,?,?,?)", (application_id, vacancy_id, tg_id, invited_by, status))
    return lastrowid


async def get_pool_invite(pid):
    row = await _fetchone("SELECT * FROM pool_invites WHERE id=?", (pid,))
    return dict(row) if row else None


async def answer_pool_invite(pid, status):
    rowcount, _ = await _execute(
        f"UPDATE pool_invites SET status=?, answered_at={NOW} WHERE id=? AND status='sent'",
        (status, pid))
    return rowcount > 0


async def pool_invite_map(vacancy_id):
    """{application_id: status} — shu vakansiyaga oldin taklif qilinganlar."""
    if not vacancy_id:
        return {}
    rows = await _fetchall(
        "SELECT application_id, status FROM pool_invites WHERE vacancy_id=? ORDER BY id",
        (vacancy_id,))
    return {r["application_id"]: r["status"] for r in rows}


async def recent_pool_invite(application_id, vacancy_id, days=30):
    row = await _fetchone(
        "SELECT id FROM pool_invites WHERE application_id=? AND COALESCE(vacancy_id,0)=? AND "
        f"created_at >= datetime('now','+5 hours','-{int(days)} days') AND status!='failed'",
        (application_id, int(vacancy_id or 0)))
    return bool(row)


# ================= DIREKTOR TAHLILI UCHUN RAQAMLAR =================
async def month_staff_flow(period):
    """Filiallar bo'yicha: ishdan ketganlar (sabablari bilan), ishga olinganlar, ko'chishlar."""
    left = await _fetchall(
        "SELECT COALESCE(d.branch_name, b.name, 'Filialsiz') AS branch, d.position, d.reason "
        "FROM dismissed_employees d LEFT JOIN branches b ON b.id=d.branch_id "
        "WHERE substr(d.dismissed_at,1,7)=?", (period,))
    events = await _fetchall(
        "SELECT e.event_type, COALESCE(b.name, 'Filialsiz') AS branch, COUNT(*) AS cnt "
        "FROM hr_events e LEFT JOIN branches b ON b.id=e.branch_id "
        "WHERE substr(e.created_at,1,7)=? GROUP BY e.event_type, e.branch_id", (period,))
    terminations = await _fetchall(
        "SELECT COALESCE(b.name, 'Filialsiz') AS branch, t.reason, t.status "
        "FROM termination_requests t LEFT JOIN branches b ON b.id=t.branch_id "
        "WHERE substr(t.created_at,1,7)=?", (period,))
    return left, events, terminations


async def month_fines(period):
    return await _fetchall(
        "SELECT COALESCE(b.name, 'Filialsiz') AS branch, f.amount, f.reason, f.status, "
        "f.cancelled FROM fines f LEFT JOIN branches b ON b.id=f.branch_id "
        "WHERE COALESCE(f.period, substr(f.created_at,1,7))=?", (period,))


async def month_applications(period):
    return await _fetchall(
        "SELECT COALESCE(v.title, a.position) AS position, a.status, "
        "COALESCE(b.name, 'Filialsiz') AS branch FROM applications a "
        "LEFT JOIN vacancies v ON v.id=a.vacancy_id "
        "LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id) "
        "WHERE substr(a.created_at,1,7)=?", (period,))


async def headcount_by_branch():
    return await _fetchall(
        "SELECT COALESCE(b.name, 'Filialsiz') AS branch, COUNT(ep.id) AS cnt "
        "FROM employee_profiles ep JOIN users u ON u.id=ep.user_id "
        "LEFT JOIN branches b ON b.id=ep.branch_id "
        "WHERE COALESCE(u.blocked,0)=0 GROUP BY ep.branch_id")


async def strong_waiting_count(threshold=80):
    """HR bosh sahifasi: AI «kuchli» deb baholagan, hali ko'rilmagan (yangi) arizalar."""
    row = await _fetchone(
        "SELECT COUNT(DISTINCT a.id) AS n FROM applications a JOIN ai_interviews i "
        "ON i.application_id=a.id WHERE a.status='new' AND i.status='evaluated' AND i.score>=?",
        (int(threshold),))
    return int((row or {"n": 0})["n"] or 0)
