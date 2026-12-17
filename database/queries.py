"""Ma'lumotlar bazasi bilan ishlash uchun yordamchi funksiyalar."""
import json
import aiosqlite
from config import DB_PATH, SUPER_ADMINS
from database.db import (
    ROLE_CANDIDATE, ROLE_ADMIN, ROLE_MANAGER, ROLE_HR, ROLE_IT, ROLE_EMPLOYEE,
    default_dayoff_report_excluded,
)


_CLAIMABLE_TABLES = {
    "manager_requests", "dayoff_requests", "termination_requests",
    "salary_raise_requests", "advance_requests", "staff_regs",
    "work_hour_requests", "branch_transfer_requests",
}

# handled_at ustuni bor jadvallar (kim + qachon ko'rib chiqqani ko'rsatiladi)
_HANDLED_AT_TABLES = {"staff_regs"}


async def request_handler_info(table, rid):
    """So'rov holati va uni kim ko'rib chiqqani: {status, handled_by,
    handler_name, handled_at} yoki None. «Allaqachon ko'rib chiqilgan» xabarida
    kim tasdiqlagani/rad etgani ko'rsatilishi uchun."""
    if table not in _CLAIMABLE_TABLES:
        return None
    stamp = "r.handled_at" if table in _HANDLED_AT_TABLES else "NULL"
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT r.status, r.handled_by, u.full_name AS handler_name,
                       {stamp} AS handled_at
                FROM {table} r LEFT JOIN users u ON u.id=r.handled_by
                WHERE r.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def claim_request(table, rid, new_status, handled_by=None, expected="new"):
    """So'rovni ATOMIK ravishda «egallaydi»: faqat status hali `expected` bo'lsa
    o'zgartiradi. True qaytarsa — shu chaqiruv egalladi; False — kimdir allaqachon
    ko'rib chiqqan. Bir so'rov ikki marta tasdiqlanishining oldini oladi."""
    if table not in _CLAIMABLE_TABLES:
        raise ValueError("Ruxsat etilmagan jadval")
    # Qachon ko'rib chiqilgani saqlanadigan jadvallar
    stamp = ", handled_at=datetime('now','+5 hours')" if table in _HANDLED_AT_TABLES else ""
    db = await _conn()
    try:
        cur = await db.execute(
            f"UPDATE {table} SET status=?, handled_by=?{stamp} WHERE id=? AND status=?",
            (new_status, handled_by, rid, expected),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


# ---------------- SO'ROV XABARLARI (bir nechta HR ga yuborilgan) ----------------
async def add_request_notice(kind, ref_id, chat_id, message_id):
    """So'rov kartochkasi kimga, qaysi xabar sifatida yuborilganini yozib qo'yadi."""
    db = await _conn()
    try:
        await db.execute(
            "INSERT INTO request_notices (kind, ref_id, chat_id, message_id) "
            "VALUES (?,?,?,?)",
            (kind, int(ref_id), int(chat_id), int(message_id)),
        )
        await db.commit()
    finally:
        await db.close()


async def delete_request_notice(kind, ref_id, chat_id):
    """Bitta xodimdagi so'rov yozuvini o'chiradi (masalan «men bandman» / «e'tiborsiz»).
    Xabarni Telegramdan o'chirish uchun (chat_id, message_id) ro'yxatini qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT chat_id, message_id FROM request_notices "
            "WHERE kind=? AND ref_id=? AND chat_id=?",
            (kind, int(ref_id), int(chat_id)),
        )
        rows = [dict(r) for r in await cur.fetchall()]
        await db.execute(
            "DELETE FROM request_notices WHERE kind=? AND ref_id=? AND chat_id=?",
            (kind, int(ref_id), int(chat_id)),
        )
        await db.commit()
        return rows
    finally:
        await db.close()


async def pop_request_notices(kind, ref_id):
    """So'rovga tegishli barcha yuborilgan xabarlarni qaytaradi va yozuvni o'chiradi.

    Qaytgan ro'yxat bo'yicha qolgan HR lardagi xabar Telegramdan o'chiriladi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT chat_id, message_id FROM request_notices WHERE kind=? AND ref_id=?",
            (kind, int(ref_id)),
        )
        rows = [dict(r) for r in await cur.fetchall()]
        await db.execute(
            "DELETE FROM request_notices WHERE kind=? AND ref_id=?", (kind, int(ref_id))
        )
        await db.commit()
        return rows
    finally:
        await db.close()


# ---------------- ISHONCH XABARLARI (ko'rib chiqdim bilan) ----------------
async def create_trust_notice(title, target_label, sender_id, sender_name):
    """Yangi «ishonch xabari» yozuvini yaratadi va uning id sini qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO trust_notices (title, target_label, sender_id, sender_name) "
            "VALUES (?,?,?,?)",
            (title, target_label, sender_id, sender_name),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def add_trust_notice_read(notice_id, chat_id, message_id, full_name=None):
    """Xabar qabul qiluvchiga yuborilganini qayd etadi (hali ko'rilmagan)."""
    db = await _conn()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO trust_notice_reads "
            "(notice_id, chat_id, message_id, full_name) VALUES (?,?,?,?)",
            (int(notice_id), int(chat_id), int(message_id) if message_id else None, full_name),
        )
        await db.commit()
    finally:
        await db.close()


async def set_trust_notice_total(notice_id, total):
    """Yuborilgan (yetkazilgan) umumiy sonni yozadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE trust_notices SET total=? WHERE id=?", (int(total), int(notice_id))
        )
        await db.commit()
    finally:
        await db.close()


async def mark_trust_notice_seen(notice_id, chat_id):
    """Qabul qiluvchi «Ko'rib chiqdim» ni bosdi — belgilaydi.

    True qaytarsa — birinchi marta belgilandi; False — allaqachon ko'rilgan yoki
    qabul qiluvchi ro'yxatda yo'q."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE trust_notice_reads SET seen=1, seen_at=datetime('now','+5 hours') "
            "WHERE notice_id=? AND chat_id=? AND seen=0",
            (int(notice_id), int(chat_id)),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def get_trust_notice(notice_id):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM trust_notices WHERE id=?", (int(notice_id),)
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_trust_notices(limit=30):
    """Oxirgi ishonch xabarlari — har biriga yetkazilgan/ko'rgan soni bilan."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT tn.*,
                      (SELECT COUNT(*) FROM trust_notice_reads r
                        WHERE r.notice_id=tn.id) AS delivered,
                      (SELECT COUNT(*) FROM trust_notice_reads r
                        WHERE r.notice_id=tn.id AND r.seen=1) AS seen_count
                 FROM trust_notices tn
                ORDER BY tn.id DESC LIMIT ?""",
            (int(limit),),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_trust_notice_readers(notice_id):
    """Xabar qabul qiluvchilar ro'yxati (ko'rgan/ko'rmagan ajratish uchun).

    full_name — bot foydalanuvchisining hozirgi ismi (bo'lmasa yuborilgandagi ism),
    branch_name — uning filiali (users yoki xodim profilidan)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.chat_id, r.seen, r.seen_at,
                      COALESCE(NULLIF(TRIM(u.full_name), ''), NULLIF(TRIM(r.full_name), ''))
                          AS full_name,
                      b.name AS branch_name
                 FROM trust_notice_reads r
                 LEFT JOIN users u ON u.tg_id = r.chat_id
                 LEFT JOIN employee_profiles ep ON ep.user_id = u.id
                 LEFT JOIN branches b ON b.id = COALESCE(u.branch_id, ep.branch_id)
                WHERE r.notice_id=?
                ORDER BY r.seen DESC, r.id ASC""",
            (int(notice_id),),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- RAD ETISH: TAHRIRLANADIGAN TAYYOR JAVOBLAR ----------------
async def get_reject_template(lang, default=None):
    """Rad etishdagi tayyor javob matni (settings dan). Yo'q bo'lsa `default`."""
    return await get_setting(f"reject_template_{lang}", default)


async def set_reject_template(lang, text):
    await set_setting(f"reject_template_{lang}", text)


async def accept_application_once(aid, handled_by=None, kind=None):
    """Arizani ATOMIK qabul qiladi — faqat hali qabul qilinmagan bo'lsa. Bir ariza
    ikki HR tomonidan ikki marta qabul qilinishining oldini oladi.

    kind — qabul maqomi: hire (ishga) / trial (sinov muddati) / learner
    (o'rganuvchi). Kanaldagi post statusi shu maqom bo'yicha ko'rsatiladi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE applications SET status='accepted', accept_kind=?, handled_by=?, "
            "handled_at=datetime('now','+5 hours') "
            "WHERE id=? AND status!='accepted'",
            (kind, handled_by, aid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


def _py_lower(s):
    """Unicode-ni to'g'ri kichik harfga o'tkazadi (SQLite ning LOWER() faqat
    ASCII ni qamraydi; o'zbek/kirill ismlarni qidirishda kerak)."""
    return s.lower() if isinstance(s, str) else s


async def _conn():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    # Bir vaqtda ko'p ulanish (8 ta fon loop + handlerlar) yozganda «database is
    # locked» bo'lmasligi uchun: WAL rejimi + qulf kutish vaqti (5 soniya).
    try:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA busy_timeout=5000")
    except Exception:
        pass
    # Qidiruvni registrga bog'liq bo'lmagan holga keltirish uchun (o'zbekcha,
    # kirillcha harflar ham) Python ning str.lower() ini SQL da ishlatamiz.
    try:
        await db.create_function("pylower", 1, _py_lower, deterministic=True)
    except TypeError:
        # Eski Python — deterministic parametri yo'q
        await db.create_function("pylower", 1, _py_lower)
    return db


# ---------------- FOYDALANUVCHILAR ----------------
async def get_or_create_user(tg_id, full_name=None, username=None):
    """Foydalanuvchini topadi yoki yaratadi.

    MUHIM: `full_name` bu yerda Telegram profilidagi nom. Agar foydalanuvchi
    ro'yxatdan o'tib haqiqiy ismini kiritgan bo'lsa (name_locked=1), Telegram
    nomi uning ustiga yozilmaydi — panellarda ro'yxatdagi ism ko'rinadi."""
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        if row:
            await db.execute(
                """UPDATE users
                   SET tg_name=COALESCE(?, tg_name),
                       full_name=CASE WHEN name_locked=1
                                      THEN full_name
                                      ELSE COALESCE(?, full_name) END,
                       username=?
                   WHERE tg_id=?""",
                (full_name, full_name, username, tg_id),
            )
            await db.commit()
            cur = await db.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,))
            return dict(await cur.fetchone())
        role = ROLE_ADMIN if tg_id in SUPER_ADMINS else ROLE_CANDIDATE
        await db.execute(
            "INSERT INTO users (tg_id, full_name, tg_name, username, role) VALUES (?,?,?,?,?)",
            (tg_id, full_name, full_name, username, role),
        )
        await db.commit()
        cur = await db.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,))
        return dict(await cur.fetchone())
    finally:
        await db.close()


async def get_user_lang(tg_id):
    """Foydalanuvchi tanlagan til (uz/ru) yoki None — hali tanlamagan."""
    db = await _conn()
    try:
        cur = await db.execute("SELECT lang FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        return row["lang"] if row else None
    finally:
        await db.close()


async def set_user_lang(tg_id, lang):
    """Interfeys tilini saqlaydi."""
    db = await _conn()
    try:
        await db.execute("UPDATE users SET lang=? WHERE tg_id=?", (lang, tg_id))
        await db.commit()
    finally:
        await db.close()


async def set_real_name(tg_id=None, user_id=None, full_name=None):
    """Ro'yxatdan o'tishda kiritilgan haqiqiy ismni yozadi va qulflaydi.

    Shundan keyin /start bosilganda Telegram nomi uni almashtira olmaydi —
    HR, direktor, admin panellarida va hisobotlarda shu ism ko'rinadi."""
    name = (full_name or "").strip()
    if not name or (tg_id is None and user_id is None):
        return False
    db = await _conn()
    try:
        if user_id is not None:
            await db.execute(
                "UPDATE users SET full_name=?, name_locked=1 WHERE id=?",
                (name, user_id),
            )
        else:
            await db.execute(
                "UPDATE users SET full_name=?, name_locked=1 WHERE tg_id=?",
                (name, tg_id),
            )
        await db.commit()
        return True
    finally:
        await db.close()


async def get_user(tg_id):
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def get_user_by_id(uid):
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_role(tg_id, role, branch_id=None):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE users SET role=?, branch_id=? WHERE tg_id=?",
            (role, branch_id, tg_id),
        )
        await db.commit()
    finally:
        await db.close()


async def update_phone(tg_id, phone):
    db = await _conn()
    try:
        await db.execute("UPDATE users SET phone=? WHERE tg_id=?", (phone, tg_id))
        await db.commit()
    finally:
        await db.close()


async def list_users_by_role(role):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM users WHERE role=? ORDER BY id DESC", (role,)
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def find_user_by_tg(tg_id):
    return await get_user(tg_id)


async def all_user_tg_ids(role=None, branch_id=None):
    db = await _conn()
    try:
        q = "SELECT tg_id FROM users WHERE 1=1"
        params = []
        if role:
            q += " AND role=?"
            params.append(role)
        if branch_id:
            q += " AND branch_id=?"
            params.append(branch_id)
        cur = await db.execute(q, params)
        return [r["tg_id"] for r in await cur.fetchall()]
    finally:
        await db.close()


async def count_users(role=None):
    db = await _conn()
    try:
        if role:
            cur = await db.execute("SELECT COUNT(*) c FROM users WHERE role=?", (role,))
        else:
            cur = await db.execute("SELECT COUNT(*) c FROM users")
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


# ---------------- KANALLAR (majburiy obuna) ----------------
async def add_channel(chat_id, title, url):
    db = await _conn()
    try:
        await db.execute(
            "INSERT INTO channels (chat_id, title, url) VALUES (?,?,?)",
            (chat_id, title, url),
        )
        await db.commit()
    finally:
        await db.close()


async def list_channels(active_only=False):
    db = await _conn()
    try:
        q = "SELECT * FROM channels"
        if active_only:
            q += " WHERE active=1"
        q += " ORDER BY id"
        cur = await db.execute(q)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def delete_channel(cid):
    db = await _conn()
    try:
        await db.execute("DELETE FROM channels WHERE id=?", (cid,))
        await db.commit()
    finally:
        await db.close()


async def toggle_channel(cid):
    db = await _conn()
    try:
        await db.execute("UPDATE channels SET active = 1 - active WHERE id=?", (cid,))
        await db.commit()
    finally:
        await db.close()


# ---------------- FILIALLAR ----------------
async def add_branch(name, address, latitude=None, longitude=None, radius=150,
                     phone=None, work_hours=None):
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO branches (name, address, latitude, longitude, radius, phone, "
            "work_hours, dayoff_report_exclude) VALUES (?,?,?,?,?,?,?,?)",
            (name, address, latitude, longitude, radius, phone, work_hours,
             1 if default_dayoff_report_excluded(name) else 0),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def toggle_branch_dayoff_report(bid):
    """Filialni kunlik dam olish tasdiqlari hisobotiga kiritish/chiqarish.
    Yangi qiymatni qaytaradi (1 = hisobotga kirmaydi) yoki None."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE branches SET dayoff_report_exclude="
            "CASE WHEN COALESCE(dayoff_report_exclude,0)=1 THEN 0 ELSE 1 END WHERE id=?",
            (bid,),
        )
        await db.commit()
        cur = await db.execute(
            "SELECT dayoff_report_exclude FROM branches WHERE id=?", (bid,)
        )
        row = await cur.fetchone()
        return row["dayoff_report_exclude"] if row else None
    finally:
        await db.close()


async def list_branches():
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM branches ORDER BY name")
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_branch(bid):
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM branches WHERE id=?", (bid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def update_branch(bid, name, address):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE branches SET name=?, address=? WHERE id=?", (name, address, bid)
        )
        await db.commit()
    finally:
        await db.close()


async def set_branch_location(bid, latitude, longitude, radius=None):
    db = await _conn()
    try:
        if radius is None:
            await db.execute(
                "UPDATE branches SET latitude=?, longitude=? WHERE id=?",
                (latitude, longitude, bid),
            )
        else:
            await db.execute(
                "UPDATE branches SET latitude=?, longitude=?, radius=? WHERE id=?",
                (latitude, longitude, radius, bid),
            )
        await db.commit()
    finally:
        await db.close()


async def delete_branch(bid):
    db = await _conn()
    try:
        await db.execute("DELETE FROM branches WHERE id=?", (bid,))
        await db.commit()
    finally:
        await db.close()


# ---------------- YO'NALISHLAR (POSITIONS) ----------------
async def list_positions():
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM positions ORDER BY id")
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_position_names():
    rows = await list_positions()
    return [r["name"] for r in rows]


async def add_position(name):
    db = await _conn()
    try:
        cur = await db.execute("INSERT INTO positions (name) VALUES (?)", (name,))
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def delete_position(pid):
    db = await _conn()
    try:
        await db.execute("DELETE FROM positions WHERE id=?", (pid,))
        await db.commit()
    finally:
        await db.close()


# ---------------- VAKANSIYALAR ----------------
async def add_vacancy(data, created_by):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO vacancies
            (title, branch_id, job_type, shift, salary, work_time,
             requirements, responsibilities, conditions, staff_count, experience,
             gender, manager_request_id, is_active, created_by)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                data.get("title"),
                data.get("branch_id"),
                data.get("job_type"),
                data.get("shift"),
                data.get("salary"),
                data.get("work_time"),
                data.get("requirements"),
                data.get("responsibilities"),
                data.get("conditions"),
                data.get("staff_count"),
                data.get("experience"),
                data.get("gender"),
                data.get("manager_request_id"),
                1 if data.get("is_active", True) else 0,
                created_by,
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_vacancy(vid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT v.*, b.name AS branch_name
               FROM vacancies v LEFT JOIN branches b ON b.id=v.branch_id
               WHERE v.id=?""",
            (vid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_vacancies(active_only=False):
    db = await _conn()
    try:
        q = """SELECT v.*, b.name AS branch_name
               FROM vacancies v LEFT JOIN branches b ON b.id=v.branch_id"""
        if active_only:
            q += " WHERE v.is_active=1"
        q += " ORDER BY v.id DESC"
        cur = await db.execute(q)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def update_vacancy_field(vid, field, value):
    allowed = {
        "title", "branch_id", "job_type", "shift", "salary", "work_time",
        "requirements", "responsibilities", "conditions", "is_active",
        "staff_count", "experience", "channel_chat_id", "channel_message_id",
        "filled",
    }
    if field not in allowed:
        raise ValueError("Ruxsat etilmagan maydon")
    db = await _conn()
    try:
        await db.execute(f"UPDATE vacancies SET {field}=? WHERE id=?", (value, vid))
        await db.commit()
    finally:
        await db.close()


async def set_vacancy_active_if(vid, active):
    """Vakansiyani ochadi/yopadi — faqat holat haqiqatan o'zgarsa (atomik). True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE vacancies SET is_active=? WHERE id=? AND is_active<>?",
            (1 if active else 0, vid, 1 if active else 0),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def vacancy_application_counts():
    """{vacancy_id: {"total": n, "new": n}} — har vakansiyaga kelgan arizalar."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT vacancy_id, COUNT(*) total,
                      SUM(CASE WHEN COALESCE(status,'new')='new' THEN 1 ELSE 0 END) new_cnt
               FROM applications WHERE vacancy_id IS NOT NULL GROUP BY vacancy_id"""
        )
        return {r["vacancy_id"]: {"total": r["total"], "new": r["new_cnt"] or 0}
                for r in await cur.fetchall()}
    finally:
        await db.close()


async def delete_vacancy(vid):
    db = await _conn()
    try:
        await db.execute("DELETE FROM vacancies WHERE id=?", (vid,))
        await db.commit()
    finally:
        await db.close()


# ---------------- ARIZALAR ----------------
APP_FIELDS = [
    "user_id", "vacancy_id", "branch_id", "full_name", "birth_date", "gender",
    "city", "district", "address", "position", "position_extra", "uniform_status",
    "shift", "education", "exp_years", "prev_years", "criminal", "marital",
    "children", "prev_salary", "expected_salary", "computer_level",
    "languages", "work_intent", "reason", "phone", "resume_file_id",
    "resume_type", "photo_file_id",
]


async def add_application(data):
    db = await _conn()
    try:
        cols = ", ".join(APP_FIELDS)
        placeholders = ", ".join("?" for _ in APP_FIELDS)
        values = [data.get(f) for f in APP_FIELDS]
        cur = await db.execute(
            f"INSERT INTO applications ({cols}) VALUES ({placeholders})", values
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_application(aid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name, u.tg_id AS applicant_tg,
                      h.full_name AS handled_by_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               LEFT JOIN users u ON u.id=a.user_id
               LEFT JOIN users h ON h.id=a.handled_by
               WHERE a.id=?""",
            (aid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_applications(status=None, limit=None):
    db = await _conn()
    try:
        q = """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)"""
        params = []
        if status:
            q += " WHERE a.status=?"
            params.append(status)
        q += " ORDER BY a.id DESC"
        if limit:
            q += f" LIMIT {int(limit)}"
        cur = await db.execute(q, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def filter_applications(filters=None, limit=30):
    filters = filters or {}
    db = await _conn()
    try:
        q = """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               WHERE 1=1"""
        params = []
        if filters.get("status"):
            q += " AND a.status=?"
            params.append(filters["status"])
        if filters.get("branch_id"):
            q += " AND COALESCE(a.branch_id, v.branch_id)=?"
            params.append(filters["branch_id"])
        if filters.get("accept_kind"):
            q += " AND a.accept_kind=?"
            params.append(filters["accept_kind"])
        if filters.get("education"):
            q += " AND a.education=?"
            params.append(filters["education"])
        if filters.get("uniform_status"):
            q += " AND a.uniform_status=?"
            params.append(filters["uniform_status"])
        if filters.get("city"):
            q += " AND a.city LIKE ?"
            params.append(f"%{filters['city']}%")
        if filters.get("district"):
            q += " AND a.district LIKE ?"
            params.append(f"%{filters['district']}%")
        if filters.get("position"):
            q += " AND COALESCE(v.title, a.position) LIKE ?"
            params.append(f"%{filters['position']}%")
        q += " ORDER BY a.id DESC"
        if limit:
            q += f" LIMIT {int(limit)}"
        cur = await db.execute(q, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def application_status_counts():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT status, COUNT(*) AS cnt
               FROM applications
               GROUP BY status"""
        )
        return {r["status"]: r["cnt"] for r in await cur.fetchall()}
    finally:
        await db.close()


async def user_applications(user_id):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=a.branch_id
               WHERE a.user_id=? ORDER BY a.id DESC""",
            (user_id,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def count_applications(user_id):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT COUNT(*) c FROM applications WHERE user_id=?", (user_id,)
        )
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


async def set_application_status(aid, status, handled_by=None):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE applications SET status=?, handled_by=?, "
            "handled_at=datetime('now','+5 hours') WHERE id=?",
            (status, handled_by, aid),
        )
        await db.commit()
    finally:
        await db.close()


async def set_application_channel(aid, chat_id, message_id):
    """Arizaning kandidatlar kanalidagi post joyini saqlaydi (status yangilash uchun)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE applications SET channel_chat_id=?, channel_message_id=? WHERE id=?",
            (str(chat_id), message_id, aid),
        )
        await db.commit()
    finally:
        await db.close()


async def set_application_comment(aid, comment):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE applications SET hr_comment=? WHERE id=?", (comment, aid)
        )
        await db.commit()
    finally:
        await db.close()


async def set_application_status_if(aid, status, handled_by, allowed):
    """Holatni faqat `allowed` holatlardan o'zgartiradi (atomik). Masalan qabul
    qilingan ariza «kutish»ga yoki «suhbat»ga tushib ketmasin. True/False."""
    allowed = tuple(allowed)
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE applications SET status=?, handled_by=?, "
            "handled_at=datetime('now','+5 hours') "
            f"WHERE id=? AND status IN ({','.join('?' * len(allowed))})",
            (status, handled_by, aid, *allowed),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


# ---------------- XODIM PROFILLARI / FORMA / JARIMALAR ----------------
async def upsert_employee_profile(
    user_id, application_id, role, position, branch_id=None, uniform_status=None,
    monthly_salary=None, birth_date=None, address=None, work_hours=None,
    rest_day=None, photo_file_id=None, extra_info=None, since=None,
    education=None, shift=None, parent_phone=None, passport_front=None,
    passport_back=None, diploma_file=None, emp_status=None,
):
    """Xodim profilini yaratadi yoki yangilaydi.
    None berilgan qo'shimcha maydonlar mavjud qiymatni o'zgartirmaydi (COALESCE).
    Yangi profil yaratilgan bo'lsa True qaytaradi."""
    db = await _conn()
    try:
        created = await _upsert_profile_tx(
            db, user_id, application_id, role, position, branch_id=branch_id,
            uniform_status=uniform_status, monthly_salary=monthly_salary,
            birth_date=birth_date, address=address, work_hours=work_hours,
            rest_day=rest_day, photo_file_id=photo_file_id, extra_info=extra_info,
            since=since, education=education, shift=shift,
            parent_phone=parent_phone, passport_front=passport_front,
            passport_back=passport_back, diploma_file=diploma_file,
            emp_status=emp_status,
        )
        await db.commit()
        return created
    finally:
        await db.close()


async def _upsert_profile_tx(
    db, user_id, application_id, role, position, branch_id=None, uniform_status=None,
    monthly_salary=None, birth_date=None, address=None, work_hours=None,
    rest_day=None, photo_file_id=None, extra_info=None, since=None,
    education=None, shift=None, parent_phone=None, passport_front=None,
    passport_back=None, diploma_file=None, emp_status=None,
):
    """upsert_employee_profile ning ichki qismi — ochiq `db` ulanishida ishlaydi
    (commit chaqiruvchida). Yangi profil yaratilsa True, mavjudi yangilansa False."""
    cur = await db.execute(
        "SELECT id, uniform_status FROM employee_profiles WHERE user_id=?",
        (user_id,),
    )
    row = await cur.fetchone()
    status = uniform_status or (row["uniform_status"] if row else "unknown")
    if row:
        await db.execute(
            """UPDATE employee_profiles
               SET application_id=COALESCE(?, application_id), role=?, position=?,
                   branch_id=?, uniform_status=?,
                   monthly_salary=COALESCE(?, monthly_salary),
                   birth_date=COALESCE(?, birth_date),
                   address=COALESCE(?, address),
                   work_hours=COALESCE(?, work_hours),
                   rest_day=COALESCE(?, rest_day),
                   photo_file_id=COALESCE(?, photo_file_id),
                   extra_info=COALESCE(?, extra_info),
                   since=COALESCE(?, since),
                   education=COALESCE(?, education),
                   shift=COALESCE(?, shift),
                   parent_phone=COALESCE(?, parent_phone),
                   passport_front=COALESCE(?, passport_front),
                   passport_back=COALESCE(?, passport_back),
                   diploma_file=COALESCE(?, diploma_file),
                   emp_status=COALESCE(?, emp_status),
                   updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (application_id, role, position, branch_id, status,
             monthly_salary, birth_date, address, work_hours, rest_day,
             photo_file_id, extra_info, since, education, shift,
             parent_phone, passport_front, passport_back, diploma_file,
             emp_status, user_id),
        )
        return False
    await db.execute(
        """INSERT INTO employee_profiles
           (user_id, application_id, role, position, branch_id, uniform_status,
            monthly_salary, birth_date, address, work_hours, rest_day,
            photo_file_id, extra_info, since, education, shift,
            parent_phone, passport_front, passport_back, diploma_file, emp_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,COALESCE(?,'regular'))""",
        (user_id, application_id, role, position, branch_id, status,
         monthly_salary, birth_date, address, work_hours, rest_day,
         photo_file_id, extra_info, since, education, shift,
         parent_phone, passport_front, passport_back, diploma_file, emp_status),
    )
    return True


async def get_employee_profile(user_id):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT ep.*, u.tg_id, u.full_name, u.username, u.phone,
                      b.name AS branch_name
               FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE ep.user_id=?""",
            (user_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def get_employee_profile_by_tg(tg_id):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT ep.*, u.tg_id, u.full_name, u.phone, b.name AS branch_name
               FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE u.tg_id=?""",
            (tg_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def search_employees(text=None, role=None, branch_id=None, limit=50,
                           no_branch=False, emp_status=None, uniform=None, diploma=None):
    """Xodimlarni qidiradi: ism / Telegram username / telefon bo'yicha,
    hamda rol va filial bo'yicha filtrlaydi.

    `text` bo'sh bo'lsa faqat filtrlar ishlaydi (masalan «Asaka filiali
    farmatsevtlari»). Qidiruv registrga bog'liq emas.
    `no_branch=True` — faqat filiali biriktirilmagan (branch_id IS NULL) xodimlar.
    `emp_status` — regular / trial / learner; `uniform` — yes / no / unknown;
    `diploma` — yes / no / unknown (🎓 Diplom statistikasi bilan bir xil ma'noda)."""
    db = await _conn()
    try:
        sql = """SELECT ep.*, u.tg_id, u.full_name, u.username, u.phone,
                        b.name AS branch_name
                 FROM employee_profiles ep
                 JOIN users u ON u.id=ep.user_id
                 LEFT JOIN branches b ON b.id=ep.branch_id
                 WHERE 1=1"""
        params = []
        if text:
            t = text.strip().lstrip("@")
            like = f"%{t.lower()}%"
            sql += """ AND (pylower(COALESCE(u.full_name,'')) LIKE ?
                        OR pylower(COALESCE(u.username,'')) LIKE ?
                        OR pylower(COALESCE(u.phone,'')) LIKE ?
                        OR pylower(COALESCE(ep.position,'')) LIKE ?"""
            params += [like, like, like, like]
            if t.isdigit():
                # ID bo'yicha ham qidiramiz (ichki ID yoki Telegram ID)
                sql += " OR u.id=? OR u.tg_id=?"
                params += [int(t), int(t)]
            sql += ")"
        if role:
            sql += " AND ep.role=?"
            params.append(role)
        if branch_id:
            sql += " AND ep.branch_id=?"
            params.append(branch_id)
        if no_branch:
            sql += " AND ep.branch_id IS NULL"
        if emp_status:
            sql += " AND COALESCE(NULLIF(ep.emp_status,''),'regular')=?"
            params.append(emp_status)
        if uniform in ("yes", "no"):
            sql += " AND ep.uniform_status=?"
            params.append(uniform)
        elif uniform == "unknown":
            sql += " AND (ep.uniform_status IS NULL OR ep.uniform_status NOT IN ('yes','no'))"
        if diploma == "yes":
            sql += f" AND COALESCE(ep.education,'')<>'' AND ep.education NOT IN ({_ND_PH})"
            params += [*NO_DIPLOMA_VALUES]
        elif diploma == "no":
            sql += f" AND ep.education IN ({_ND_PH})"
            params += [*NO_DIPLOMA_VALUES]
        elif diploma == "unknown":
            sql += " AND COALESCE(ep.education,'')=''"
        # Filial rahbari (manager) va direktor doim ro'yxat boshida chiqadi,
        # so'ng qolganlari ism bo'yicha.
        sql += (
            " ORDER BY CASE ep.role WHEN 'manager' THEN 0 "
            "WHEN 'director' THEN 1 ELSE 2 END, u.full_name "
        )
        if limit is not None:
            sql += f"LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# Direktor «💸 Jarima qo'llash» — bo'lim/yo'nalish kalitidan filtr sharti.
# role bo'yicha yoki lavozim (position) LIKE bo'yicha tanlanadi.
FINE_TARGET_FILTERS = {
    "pharmacist": ("role", ["pharmacist"]),
    "hr": ("role", ["hr"]),
    "manager": ("role", ["manager"]),
    "accountant": ("role", ["accountant"]),
    "it": ("role", ["it"]),
    "tech": ("role", ["tech"]),
    "ombor": ("position", ["%ombor%", "%склад%"]),
    "logistika": ("position", ["%logist%", "%haydov%", "%достав%", "%курьер%", "%kur'er%"]),
}


async def list_staff_for_fine(category, branch_id=None, limit=None,
                              no_branch=False):
    """Direktor jarima qo'llashi uchun bo'lim/yo'nalish xodimlari ro'yxati.

    category: pharmacist / hr / manager / accountant / it / tech / ombor /
    logistika. `branch_id` berilsa faqat shu filial, `no_branch=True` bo'lsa
    filiali biriktirilmagan xodimlar olinadi."""
    spec = FINE_TARGET_FILTERS.get(category)
    if not spec:
        return []
    field, values = spec
    db = await _conn()
    try:
        if field == "role":
            # Rol bo'yicha — foydalanuvchilar jadvalidan olamiz, chunki HR/
            # rahbar kabi xodimlarda alohida employee_profiles yozuvi
            # bo'lmasligi mumkin (ular baribir ro'yxatda chiqishi kerak).
            sql = """SELECT u.id AS user_id, u.tg_id, u.full_name, u.username,
                            u.phone,
                            COALESCE(ep.position, '') AS position,
                            COALESCE(ep.branch_id, u.branch_id) AS branch_id,
                            COALESCE(b.name, b2.name) AS branch_name
                     FROM users u
                     LEFT JOIN employee_profiles ep ON ep.user_id=u.id
                     LEFT JOIN branches b  ON b.id=ep.branch_id
                     LEFT JOIN branches b2 ON b2.id=u.branch_id
                     WHERE u.role=? AND COALESCE(u.blocked,0)=0"""
            params = [values[0]]
            if branch_id is not None:
                sql += " AND COALESCE(ep.branch_id, u.branch_id)=?"
                params.append(branch_id)
            elif no_branch:
                sql += " AND COALESCE(ep.branch_id, u.branch_id) IS NULL"
            sql += " ORDER BY u.full_name"
        else:
            likes = " OR ".join(["pylower(COALESCE(ep.position,'')) LIKE ?"] * len(values))
            sql = f"""SELECT ep.*, u.tg_id, u.full_name, u.username, u.phone,
                             b.name AS branch_name
                      FROM employee_profiles ep
                      JOIN users u ON u.id=ep.user_id
                      LEFT JOIN branches b ON b.id=ep.branch_id
                      WHERE ({likes})"""
            params = list(values)
            if branch_id is not None:
                sql += " AND ep.branch_id=?"
                params.append(branch_id)
            elif no_branch:
                sql += " AND ep.branch_id IS NULL"
            sql += " ORDER BY u.full_name"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_staff_branches_for_fine(category):
    """Jarima yo'nalishida xodimi bor filiallar va xodimlar soni.

    Filialsiz xodimlar `id=None` bo'lgan alohida qatorda qaytadi. Natija
    direktor oqimida yo'nalish -> filial -> xodim tartibini qurish uchun kerak.
    """
    people = await list_staff_for_fine(category)
    grouped = {}
    for person in people:
        branch_id = person.get("branch_id")
        item = grouped.setdefault(
            branch_id,
            {
                "id": branch_id,
                "name": person.get("branch_name") or "Filialsiz",
                "staff_count": 0,
            },
        )
        item["staff_count"] += 1
    return sorted(
        grouped.values(),
        key=lambda row: (row["id"] is None, (row.get("name") or "").lower()),
    )


EMP_EDITABLE_FIELDS = {
    "position", "monthly_salary", "birth_date", "address", "work_hours",
    "rest_day", "photo_file_id", "education", "since", "extra_info", "shift",
    "parent_phone", "passport_front", "passport_back",
}


async def update_employee_field(user_id, field, value):
    """employee_profiles jadvalidagi bitta maydonni yangilaydi (oq ro'yxat)."""
    if field not in EMP_EDITABLE_FIELDS:
        raise ValueError(f"Ruxsat etilmagan maydon: {field}")
    db = await _conn()
    try:
        await db.execute(
            f"UPDATE employee_profiles SET {field}=?, "
            "updated_at=datetime('now','+5 hours') WHERE user_id=?",
            (value, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def set_employee_status(user_id, status):
    """Xodimning bandlik maqomini o'zgartiradi (regular / trial / learner)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE employee_profiles SET emp_status=?, "
            "updated_at=datetime('now','+5 hours') WHERE user_id=?",
            (status, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def set_employee_role(user_id, role, position=None):
    """Xodim rolini users + employee_profiles jadvallarida yangilaydi.
    Eski rolni qaytaradi (hr_event / log uchun)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT role FROM employee_profiles WHERE user_id=?", (user_id,)
        )
        row = await cur.fetchone()
        old_role = row["role"] if row else None
        await db.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
        if position is not None:
            await db.execute(
                "UPDATE employee_profiles SET role=?, position=?, "
                "updated_at=datetime('now','+5 hours') WHERE user_id=?",
                (role, position, user_id),
            )
        else:
            await db.execute(
                "UPDATE employee_profiles SET role=?, "
                "updated_at=datetime('now','+5 hours') WHERE user_id=?",
                (role, user_id),
            )
        await db.commit()
        return old_role
    finally:
        await db.close()


async def list_rejected_applications(limit=30):
    """Rad etilgan arizalar (eng yangilari birinchi)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               WHERE a.status='rejected'
               ORDER BY a.id DESC LIMIT ?""",
            (int(limit),),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_rejected_staff_regs(limit=30):
    """Rad etilgan xodim so'rovlari (eng yangilari birinchi)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT sr.*, u.tg_id AS user_tg, b.name AS branch_name
               FROM staff_regs sr
               LEFT JOIN users u ON u.id=sr.user_id
               LEFT JOIN branches b ON b.id=sr.branch_id
               WHERE sr.status='rejected'
               ORDER BY sr.id DESC LIMIT ?""",
            (int(limit),),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_employee_profiles(role=None, uniform_status=None, branch_id=None):
    db = await _conn()
    try:
        q = """SELECT ep.*, u.tg_id, u.full_name, u.phone, b.name AS branch_name
               FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE 1=1"""
        params = []
        if role:
            q += " AND ep.role=?"
            params.append(role)
        if uniform_status:
            q += " AND ep.uniform_status=?"
            params.append(uniform_status)
        if branch_id:
            q += " AND ep.branch_id=?"
            params.append(branch_id)
        q += " ORDER BY ep.id DESC"
        cur = await db.execute(q, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def uniform_stats(role=None):
    db = await _conn()
    try:
        sql = """SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN uniform_status='yes' THEN 1 ELSE 0 END) AS has_uniform,
                    SUM(CASE WHEN uniform_status='no' THEN 1 ELSE 0 END) AS no_uniform,
                    SUM(CASE WHEN uniform_status NOT IN ('yes','no') OR uniform_status IS NULL THEN 1 ELSE 0 END) AS unknown
                 FROM employee_profiles"""
        params = []
        if role:
            sql += " WHERE role=?"
            params.append(role)
        cur = await db.execute(sql, params)
        row = await cur.fetchone()
        return dict(row)
    finally:
        await db.close()


# ---------------- MA'LUMOTLARNI YANGILASH KAMPANIYASI (admin) ----------------
# Admin va IT bloklanmaydi — kampaniyani boshqaradi/kuzatadi. HR ham oddiy xodim
# (ishga keladi-ketadi), shuning uchun HR dan ham yangilash so'rash mumkin:
# HR yangilashni o'zi (tasdiqsiz) yakunlaydi, kampaniya to'xtab qolmaydi.
UPDATE_EXEMPT_ROLES = (ROLE_ADMIN, ROLE_IT)

# Profili umuman bo'lmasligi mumkin bo'lgan rollar (admin rol bergan, anketa
# to'ldirmagan). Yangilash so'ralganda ularga bo'sh profil ochiladi — aks holda
# bayroqni saqlashga joy yo'q va so'rov ularga umuman bormasdi.
PROFILE_STUB_ROLES = (ROLE_HR,)


async def _ensure_stub_profiles_tx(db, roles):
    ph = ",".join("?" for _ in roles)
    await db.execute(
        f"""INSERT INTO employee_profiles (user_id, role, branch_id)
            SELECT u.id, u.role, u.branch_id FROM users u
            WHERE u.role IN ({ph})
              AND NOT EXISTS (SELECT 1 FROM employee_profiles ep
                              WHERE ep.user_id=u.id)""",
        list(roles),
    )


async def count_update_targets(role):
    """Shu roldagi (profilsizlar ham) yangilash so'raladigan foydalanuvchilar soni."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT COUNT(*) AS n FROM users WHERE role=?", (role,)
        )
        row = await cur.fetchone()
        return row["n"] if row else 0
    finally:
        await db.close()


async def request_profile_update_all(branch_id=None, user_id=None, role=None):
    """Xodimlardan ma'lumotlarini yangilashni so'raydi.

    Qamrov:
      • hech narsa berilmasa — barcha xodimlar (HR ham)
      • branch_id — faqat o'sha filial xodimlari
      • user_id   — faqat bitta xodim
      • role      — faqat shu roldagilar (masalan, barcha HR lar)

    (so'rov yuborilgan xodimlar soni, ularning tg_id ro'yxati) qaytaradi."""
    db = await _conn()
    try:
        if role in PROFILE_STUB_ROLES:
            await _ensure_stub_profiles_tx(db, (role,))
        elif not (user_id or branch_id or role):
            await _ensure_stub_profiles_tx(db, PROFILE_STUB_ROLES)
        placeholders = ",".join("?" for _ in UPDATE_EXEMPT_ROLES)
        where = f"u.role NOT IN ({placeholders})"
        params = list(UPDATE_EXEMPT_ROLES)
        if user_id:
            where += " AND ep.user_id=?"
            params.append(user_id)
        elif branch_id:
            where += " AND ep.branch_id=?"
            params.append(branch_id)
        if role:
            where += " AND u.role=?"
            params.append(role)

        cur = await db.execute(
            f"""SELECT u.tg_id, ep.user_id FROM employee_profiles ep
                JOIN users u ON u.id=ep.user_id
                WHERE {where}""",
            params,
        )
        rows = [dict(r) for r in await cur.fetchall()]
        tg_ids = [r["tg_id"] for r in rows]
        uids = [r["user_id"] for r in rows]
        if uids:
            uid_ph = ",".join("?" for _ in uids)
            await db.execute(
                f"""UPDATE employee_profiles
                    SET update_required=1,
                        update_requested_at=datetime('now','+5 hours'),
                        update_reminded_at=NULL, update_remind_count=0
                    WHERE user_id IN ({uid_ph})""",
                uids,
            )
        await db.commit()
        return len(tg_ids), tg_ids
    finally:
        await db.close()


async def needs_profile_update(tg_id):
    """Shu foydalanuvchidan ma'lumotlarini yangilash talab qilinyaptimi?"""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT ep.update_required FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               WHERE u.tg_id=?""",
            (tg_id,),
        )
        row = await cur.fetchone()
        return bool(row and row["update_required"])
    finally:
        await db.close()


async def clear_profile_update(user_id):
    """Xodim ma'lumotlarini yangilab bo'ldi — talab olib tashlanadi."""
    db = await _conn()
    try:
        await db.execute(
            """UPDATE employee_profiles
               SET update_required=0,
                   updated_by_self_at=datetime('now','+5 hours'),
                   updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (user_id,),
        )
        await db.commit()
    finally:
        await db.close()


async def profile_update_progress():
    """(yangilagan, kutilayotgan) — kampaniya holati."""
    db = await _conn()
    try:
        cur = await db.execute(
            # Kuzatuv (profile_update_tracker) bilan bir xil ta'rif — raqamlar mos tushadi
            f"""SELECT SUM(CASE WHEN ({_UPD_STATE_SQL})='waiting' THEN 1 ELSE 0 END) AS waiting,
                       SUM(CASE WHEN ({_UPD_STATE_SQL})='done' THEN 1 ELSE 0 END) AS done
                FROM employee_profiles ep
                WHERE ep.update_requested_at IS NOT NULL OR ep.update_required=1"""
        )
        row = dict(await cur.fetchone())
        return row.get("done") or 0, row.get("waiting") or 0
    finally:
        await db.close()


# Kampaniya holati: so'rov yuborilganlar ichida — kutilmoqda / yangiladi.
# «Yangiladi» = talab olib tashlangan VA o'zi so'rovdan keyin yangilagan.
_UPD_STATE_SQL = """CASE WHEN ep.update_required=1 THEN 'waiting'
                         WHEN ep.updated_by_self_at IS NOT NULL
                              AND ep.updated_by_self_at >= ep.update_requested_at THEN 'done'
                         ELSE 'other' END"""


async def profile_update_tracker(state=None, branch_id=None, search=None, limit=500):
    """«🔄 Ma'lumot yangilash» kuzatuvi: kimdan so'ralgan, kim yangiladi, kim yo'q.
    state: waiting / done / None (ikkalasi). Ism, telefon, lavozim bo'yicha qidiradi."""
    where = ["ep.update_requested_at IS NOT NULL", f"({_UPD_STATE_SQL}) IN ('waiting','done')"]
    params = []
    if state in ("waiting", "done"):
        where.append(f"({_UPD_STATE_SQL})=?")
        params.append(state)
    if branch_id:
        where.append("ep.branch_id=?")
        params.append(branch_id)
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT ep.user_id, u.full_name, ep.position, u.phone, ep.branch_id,
                       b.name AS branch_name,
                       u.role, u.tg_id, ep.update_requested_at, ep.updated_by_self_at,
                       ep.update_reminded_at, COALESCE(ep.update_remind_count,0) AS remind_count,
                       {_UPD_STATE_SQL} AS state
                FROM employee_profiles ep
                JOIN users u ON u.id=ep.user_id
                LEFT JOIN branches b ON b.id=ep.branch_id
                WHERE {' AND '.join(where)}
                ORDER BY CASE WHEN ep.update_required=1 THEN 0 ELSE 1 END,
                         b.name, u.full_name""",
            params,
        )
        rows = [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()
    text = _py_lower((search or "").strip())
    if text:
        rows = [r for r in rows
                if text in _py_lower(" ".join(str(r.get(k) or "") for k in
                                            ("full_name", "phone", "position", "branch_name")))]
    return rows[:limit]


async def profile_update_branch_stats():
    """Filiallar kesimida: {branch_id: (yangiladi, kutilmoqda)} (filialsiz — 0)."""
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT COALESCE(ep.branch_id,0) AS bid,
                       SUM(CASE WHEN ({_UPD_STATE_SQL})='done' THEN 1 ELSE 0 END) AS done,
                       SUM(CASE WHEN ({_UPD_STATE_SQL})='waiting' THEN 1 ELSE 0 END) AS waiting
                FROM employee_profiles ep
                WHERE ep.update_requested_at IS NOT NULL
                GROUP BY COALESCE(ep.branch_id,0)"""
        )
        return {r["bid"]: (r["done"] or 0, r["waiting"] or 0) for r in await cur.fetchall()}
    finally:
        await db.close()


REMIND_COOLDOWN_MIN = 30   # bitta xodimga eslatmalar orasidagi eng kam vaqt (spam bo'lmasin)


async def mark_profile_update_reminded(user_ids, cooldown_min=REMIND_COOLDOWN_MIN):
    """Eslatma yuborilganlarni belgilaydi — faqat hali yangilamagan va oxirgi
    `cooldown_min` daqiqada eslatilmaganlar. [(user_id, tg_id, full_name)]
    qaytaradi — shu ro'yxatga xabar yuboriladi."""
    ids = [int(x) for x in user_ids or [] if x]
    if not ids:
        return []
    ph = ",".join("?" for _ in ids)
    fresh = (f"(ep.update_reminded_at IS NULL OR ep.update_reminded_at <= "
             f"datetime('now','+5 hours','-{int(cooldown_min)} minutes'))")
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT ep.user_id, u.tg_id, u.full_name
                FROM employee_profiles ep JOIN users u ON u.id=ep.user_id
                WHERE ep.update_required=1 AND {fresh} AND ep.user_id IN ({ph})""",
            ids,
        )
        rows = [(r["user_id"], r["tg_id"], r["full_name"]) for r in await cur.fetchall()]
        if rows:
            ph2 = ",".join("?" for _ in rows)
            await db.execute(
                f"""UPDATE employee_profiles
                    SET update_reminded_at=datetime('now','+5 hours'),
                        update_remind_count=COALESCE(update_remind_count,0)+1
                    WHERE update_required=1 AND user_id IN ({ph2})""",
                [r[0] for r in rows],
            )
            await db.commit()
        return rows
    finally:
        await db.close()


async def cancel_profile_update_if(user_id):
    """So'rovni bekor qiladi (masalan, xodim ta'tilda) — faqat hali kutilayotgan
    bo'lsa. Atomik: True — bekor qilindi, False — allaqachon yangilagan/yo'q."""
    db = await _conn()
    try:
        cur = await db.execute(
            """UPDATE employee_profiles
               SET update_required=0, update_requested_at=NULL,
                   update_reminded_at=NULL, update_remind_count=0
               WHERE user_id=? AND update_required=1""",
            (user_id,),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


# ---------------- ANKETA QORALAMALARI (bot + Mini App) ----------------
async def save_form_draft(user_id, form, data):
    """Qoralamani yozadi (bor bo'lsa almashtiradi). user_id — users.id."""
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO form_drafts (user_id, form, data, updated_at)
               VALUES (?, ?, ?, datetime('now','+5 hours'))
               ON CONFLICT(user_id, form) DO UPDATE SET
                   data=excluded.data, updated_at=excluded.updated_at""",
            (user_id, form, json.dumps(data or {}, ensure_ascii=False)),
        )
        await db.commit()
    finally:
        await db.close()


async def get_form_draft(user_id, form):
    """Qoralama (dict) yoki None."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT data FROM form_drafts WHERE user_id=? AND form=?", (user_id, form)
        )
        row = await cur.fetchone()
        if not row:
            return None
        try:
            data = json.loads(row["data"] or "{}")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    finally:
        await db.close()


async def delete_form_draft(user_id, form):
    db = await _conn()
    try:
        await db.execute(
            "DELETE FROM form_drafts WHERE user_id=? AND form=?", (user_id, form)
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- MA'LUMOTI / DIPLOM STATISTIKASI ----------------
NO_DIPLOMA = "❌ Diplom yo'q"

# Diplomi bor hisoblanmaydigan javoblar. «Umumiy o'rta ta'lim» ham diplom emas,
# shuning uchun statistikada diplomsizlar qatoriga kiradi.
NO_DIPLOMA_VALUES = (NO_DIPLOMA, "📗 Umumiy o'rta ta'lim")
_ND_PH = ",".join("?" for _ in NO_DIPLOMA_VALUES)


async def education_stats(branch_id=None):
    """Xodimlar ma'lumoti bo'yicha umumiy hisob: jami / diplomi bor / yo'q / noma'lum."""
    db = await _conn()
    try:
        sql = f"""SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN education IS NOT NULL AND education!=''
                              AND education NOT IN ({_ND_PH}) THEN 1 ELSE 0 END) AS has_diploma,
                    SUM(CASE WHEN education IN ({_ND_PH}) THEN 1 ELSE 0 END) AS no_diploma,
                    SUM(CASE WHEN education IS NULL OR education=''
                             THEN 1 ELSE 0 END) AS unknown
                  FROM employee_profiles"""
        params = [*NO_DIPLOMA_VALUES, *NO_DIPLOMA_VALUES]
        if branch_id:
            sql += " WHERE branch_id=?"
            params.append(branch_id)
        cur = await db.execute(sql, params)
        return dict(await cur.fetchone())
    finally:
        await db.close()


async def education_breakdown(branch_id=None):
    """Ma'lumot turlari kesimida: [{'education': ..., 'cnt': n}, ...]."""
    db = await _conn()
    try:
        sql = """SELECT COALESCE(NULLIF(education,''), '➖ Ko''rsatilmagan') AS education,
                        COUNT(*) AS cnt
                 FROM employee_profiles"""
        params = []
        if branch_id:
            sql += " WHERE branch_id=?"
            params.append(branch_id)
        sql += " GROUP BY 1 ORDER BY cnt DESC"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def education_by_branch():
    """Filiallar kesimida diplomi bor / yo'q xodimlar soni."""
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT COALESCE(b.name, 'Filialsiz') AS name,
                      COUNT(*) AS total,
                      SUM(CASE WHEN ep.education IS NOT NULL AND ep.education!=''
                                AND ep.education NOT IN ({_ND_PH}) THEN 1 ELSE 0 END) AS has_diploma,
                      SUM(CASE WHEN ep.education IN ({_ND_PH}) THEN 1 ELSE 0 END) AS no_diploma
               FROM employee_profiles ep
               LEFT JOIN branches b ON b.id=ep.branch_id
               GROUP BY 1 ORDER BY total DESC""",
            (*NO_DIPLOMA_VALUES, *NO_DIPLOMA_VALUES),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_employees_without_diploma(branch_id=None, limit=50):
    """Diplomi yo'q xodimlar ro'yxati."""
    db = await _conn()
    try:
        sql = f"""SELECT ep.*, u.full_name, u.tg_id, b.name AS branch_name
                 FROM employee_profiles ep
                 JOIN users u ON u.id=ep.user_id
                 LEFT JOIN branches b ON b.id=ep.branch_id
                 WHERE ep.education IN ({_ND_PH})"""
        params = [*NO_DIPLOMA_VALUES]
        if branch_id:
            sql += " AND ep.branch_id=?"
            params.append(branch_id)
        sql += f" ORDER BY u.full_name LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def update_uniform_status(user_id, status):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE employee_profiles
               SET uniform_status=?, updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (status, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def update_rest_day(user_id, rest_day):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE employee_profiles
               SET rest_day=?, updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (rest_day, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def update_dayoff_request_day(rid, to_day):
    """Tasdiqlangan dam olish so'rovining dam kunini (to_day) yangilaydi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE dayoff_requests SET to_day=? WHERE id=?", (to_day, rid)
        )
        await db.commit()
    finally:
        await db.close()


async def update_monthly_salary(user_id, salary):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE employee_profiles
               SET monthly_salary=?, updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (salary, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def add_fine(employee_user_id, amount, reason, created_by,
                   branch_id=None, source="finance", period=None):
    """Jarima yozadi. source: finance (moliya) / hr (kadrlar).

    HR yozgan jarima ham aynan moliyadagidek ishlaydi va yakuniy oylikdan
    ayiriladi; farqi faqat `source` (kim yozgani)."""
    period = period or _period_now_str()
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO fines
                   (employee_user_id, branch_id, period, amount, reason,
                    source, created_by)
               VALUES (?,?,?,?,?,?,?)""",
            (employee_user_id, branch_id, period, amount, reason, source, created_by),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


def _period_now_str():
    """Joriy oy (YYYY-MM), Toshkent vaqti bilan."""
    from datetime import datetime, timedelta, timezone
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    return (now_utc + timedelta(hours=5)).strftime("%Y-%m")


async def cancel_fine(fid, cancelled_by, reason=None):
    """Jarimani bekor qiladi (status='cancelled', cancelled=1) va sababini
    saqlaydi. Bekor qilingan jarima yakuniy oylikdan ayirilmaydi — ya'ni
    oylikdan kesilgani avtomatik qaytariladi.

    True qaytadi — agar shu chaqiruvda haqiqatan bekor qilingan bo'lsa
    (allaqachon bekor qilingan bo'lsa False — takroriy qaytarishning oldini oladi).
    Kutilayotgan ham, ijro etilgan jarima ham bekor qilinishi mumkin."""
    db = await _conn()
    try:
        cur = await db.execute(
            """UPDATE fines
               SET cancelled=1, status='cancelled', cancelled_by=?,
                   cancel_reason=?, cancelled_at=datetime('now','+5 hours')
               WHERE id=? AND cancelled=0""",
            (cancelled_by, reason, fid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def execute_fine(fid, executed_by):
    """Moliya jarimani «✅ Ijro etildi» deb belgilaydi.

    Faqat kutilayotgan (pending) jarima uchun ishlaydi — atomik: ikki moliya
    xodimi bir vaqtda bossa ham faqat bittasi True oladi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """UPDATE fines
               SET status='executed', executed_by=?,
                   executed_at=datetime('now','+5 hours')
               WHERE id=? AND cancelled=0 AND status='pending'""",
            (executed_by, fid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


_FINE_LIST_SELECT = """SELECT f.*, owner.full_name AS employee_name,
                      owner.tg_id AS employee_tg, ep.position,
                      COALESCE(b.name, b2.name) AS branch_name,
                      cb.full_name AS created_by_name,
                      xb.full_name AS executed_by_name,
                      kb.full_name AS cancelled_by_name
               FROM fines f
               LEFT JOIN users owner ON owner.id=f.employee_user_id
               LEFT JOIN employee_profiles ep ON ep.user_id=f.employee_user_id
               LEFT JOIN branches b ON b.id=f.branch_id
               LEFT JOIN branches b2 ON b2.id=ep.branch_id
               LEFT JOIN users cb ON cb.id=f.created_by
               LEFT JOIN users xb ON xb.id=f.executed_by
               LEFT JOIN users kb ON kb.id=f.cancelled_by"""


async def list_fines_by_status(status, period=None, branch_id=None, limit=30,
                               offset=0):
    """Jarimalar holat bo'yicha: pending / executed / cancelled.

    period — 'YYYY-MM' (jarima oyi); None bo'lsa barcha oylar."""
    db = await _conn()
    try:
        sql = _FINE_LIST_SELECT + " WHERE f.status=?"
        params = [status]
        if period:
            sql += " AND f.period=?"
            params.append(period)
        if branch_id:
            sql += " AND COALESCE(f.branch_id, ep.branch_id)=?"
            params.append(branch_id)
        sql += (f" GROUP BY f.id ORDER BY f.id DESC"
                f" LIMIT {int(limit)} OFFSET {int(offset)}")
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def fines_between(since, until, employee_user_id=None):
    """[since, until) sanalari ('YYYY-MM-DD') oralig'ida yozilgan jarimalar —
    barcha holatlarda (kutilmoqda / ijro etilgan / bekor qilingan).

    10 kunlik moliya ro'yxati va moliya oylik Excel hisoboti uchun."""
    db = await _conn()
    try:
        sql = (_FINE_LIST_SELECT.replace(
                   "owner.tg_id AS employee_tg,",
                   "owner.tg_id AS employee_tg, owner.phone AS employee_phone,"
                   " COALESCE(ep.role, owner.role) AS emp_role,")
               + " WHERE f.created_at>=? AND f.created_at<?")
        params = [since, until]
        if employee_user_id:
            sql += " AND f.employee_user_id=?"
            params.append(employee_user_id)
        sql += " GROUP BY f.id ORDER BY f.created_at, f.id"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def fines_status_counts(period=None, branch_id=None):
    """{'pending': (soni, summa), 'executed': ..., 'cancelled': ...}.

    SQL da GROUP BY bilan sanaladi (avval barcha qatorlar Python'ga yuklanardi).
    `branch_id` — jarima (bo'lmasa xodim profili) filiali bo'yicha."""
    db = await _conn_money()
    try:
        sql = ("SELECT CASE WHEN f.status IN ('executed','cancelled') THEN f.status "
               "ELSE 'pending' END AS st, COUNT(*) AS cnt, "
               "COALESCE(SUM(pydigits(f.amount)), 0) AS total FROM fines f")
        where, params = [], []
        if branch_id:
            sql += " LEFT JOIN employee_profiles ep ON ep.user_id=f.employee_user_id"
            where.append("COALESCE(f.branch_id, ep.branch_id)=?")
            params.append(branch_id)
        if period:
            where.append("f.period=?")
            params.append(period)
        if where:
            sql += " WHERE " + " AND ".join(where)
        cur = await db.execute(sql + " GROUP BY st", params)
        out = {k: (0, 0) for k in ("pending", "executed", "cancelled")}
        for r in await cur.fetchall():
            out[r["st"]] = (r["cnt"], r["total"] or 0)
        return out
    finally:
        await db.close()


async def fines_report(since, until="9999-12-31"):
    """Moliya/direktor jarimalar hisoboti: [since, until) sanalari oralig'ida
    ('YYYY-MM-DD') yozilgan barcha jarimalar (bekor qilinganlari ham — holati bilan).

    Ism, lavozim, rol, filial va kim yozgani bilan birga qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT f.id, f.employee_user_id, f.period, f.amount, f.reason,
                      f.source, f.cancelled, f.cancelled_at, f.created_at,
                      f.status, f.cancel_reason, f.executed_at,
                      owner.full_name AS employee_name, owner.phone,
                      ep.position, COALESCE(ep.role, owner.role) AS emp_role,
                      COALESCE(b.name, b2.name) AS branch_name,
                      cb.full_name AS created_by_name
               FROM fines f
               LEFT JOIN users owner ON owner.id=f.employee_user_id
               LEFT JOIN employee_profiles ep ON ep.user_id=f.employee_user_id
               LEFT JOIN branches b ON b.id=f.branch_id
               LEFT JOIN branches b2 ON b2.id=ep.branch_id
               LEFT JOIN users cb ON cb.id=f.created_by
               WHERE f.created_at>=? AND f.created_at<?
               ORDER BY f.created_at DESC, f.id DESC""",
            (since, until),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def employees_with_fines(branch_id=None, text=None, period=None, limit=60):
    """Bekor qilinmagan jarimasi bor xodimlar ro'yxati (jarima soni/summasi bilan).

    branch_id / text (ism·username·telefon·ID) bo'yicha filtrlanadi."""
    db = await _conn()
    try:
        sql = """SELECT f.employee_user_id AS user_id,
                        u.tg_id, u.full_name, u.username, u.phone,
                        ep.position, ep.branch_id, ep.photo_file_id,
                        b.name AS branch_name,
                        COUNT(*) AS fine_cnt
                 FROM fines f
                 JOIN users u ON u.id=f.employee_user_id
                 LEFT JOIN employee_profiles ep ON ep.user_id=f.employee_user_id
                 LEFT JOIN branches b ON b.id=COALESCE(f.branch_id, ep.branch_id)
                 WHERE f.cancelled=0"""
        params = []
        if period:
            sql += " AND f.period=?"
            params.append(period)
        if branch_id:
            sql += " AND COALESCE(f.branch_id, ep.branch_id)=?"
            params.append(branch_id)
        if text:
            t = text.strip().lstrip("@")
            like = f"%{t.lower()}%"
            sql += """ AND (pylower(COALESCE(u.full_name,'')) LIKE ?
                        OR pylower(COALESCE(u.username,'')) LIKE ?
                        OR pylower(COALESCE(u.phone,'')) LIKE ?"""
            params += [like, like, like]
            if t.isdigit():
                sql += " OR u.id=? OR u.tg_id=?"
                params += [int(t), int(t)]
            sql += ")"
        sql += f" GROUP BY f.employee_user_id ORDER BY u.full_name LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- OYLIKDAN FOIZ KESISH (moliya bo'limi) ----------------
async def add_salary_deduction(employee_user_id, period, kind, percent,
                               base_salary=None, base_amount=None, amount=None,
                               remaining=None, branch_id=None, created_by=None):
    """Oylikdan kesim yozuvini qo'shadi (faqat berilgan oyga tegishli)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO salary_deductions
               (employee_user_id, branch_id, period, kind, percent, base_salary,
                base_amount, amount, remaining, created_by)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (employee_user_id, branch_id, period, kind, percent, base_salary,
             base_amount, amount, remaining, created_by),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def deductions_total(employee_user_id, period):
    """Shu oyda ushbu xodimdan kesilgan umumiy summa va kesimlar soni."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS cnt
               FROM salary_deductions
               WHERE employee_user_id=? AND period=?""",
            (employee_user_id, period),
        )
        row = dict(await cur.fetchone())
        return row.get("total") or 0, row.get("cnt") or 0
    finally:
        await db.close()


async def list_salary_deductions(employee_user_id=None, period=None, limit=50):
    """Kesimlar ro'yxati (xodim va/yoki oy bo'yicha)."""
    db = await _conn()
    try:
        sql = """SELECT d.*, u.full_name, u.tg_id, b.name AS branch_name,
                        a.full_name AS created_by_name
                 FROM salary_deductions d
                 LEFT JOIN users u ON u.id=d.employee_user_id
                 LEFT JOIN branches b ON b.id=d.branch_id
                 LEFT JOIN users a ON a.id=d.created_by
                 WHERE 1=1"""
        params = []
        if employee_user_id:
            sql += " AND d.employee_user_id=?"
            params.append(employee_user_id)
        if period:
            sql += " AND d.period=?"
            params.append(period)
        sql += f" ORDER BY d.id DESC LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def branch_managers(branch_id):
    """Filial rahbarlarining profillari (ism, rasm, oylik bilan)."""
    if not branch_id:
        return []
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT ep.*, u.tg_id, u.full_name, u.username, u.phone,
                      b.name AS branch_name
               FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE u.role=? AND (u.branch_id=? OR ep.branch_id=?)
               GROUP BY ep.user_id
               ORDER BY u.full_name""",
            (ROLE_MANAGER, branch_id, branch_id),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_fines(employee_user_id, limit=30, include_cancelled=False):
    db = await _conn()
    try:
        sql = """SELECT f.*, u.full_name AS created_by_name
                 FROM fines f
                 LEFT JOIN users u ON u.id=f.created_by
                 WHERE f.employee_user_id=?"""
        if not include_cancelled:
            sql += " AND f.cancelled=0"
        sql += " ORDER BY f.id DESC LIMIT ?"
        cur = await db.execute(sql, (employee_user_id, limit))
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


def _digits_to_int(text):
    """«200 000 so'm» -> 200000; raqam bo'lmasa 0."""
    d = "".join(c for c in str(text or "") if c.isdigit())
    return int(d) if d else 0


async def fines_total(employee_user_id, period):
    """Shu oydagi (YYYY-MM) HR/buxgalter jarimalari yig'indisi (so'm).

    `fines.amount` matn bo'lgani uchun Python tomonida yig'iladi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT amount FROM fines
               WHERE employee_user_id=? AND substr(created_at,1,7)=?
                 AND cancelled=0""",
            (employee_user_id, period),
        )
        return sum(_digits_to_int(r["amount"]) for r in await cur.fetchall())
    finally:
        await db.close()


async def advance_total(employee_user_id, period):
    """Shu oyda tasdiqlangan avans miqdori (so'm)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(SUM(amount),0) AS total
               FROM advance_requests
               WHERE user_id=? AND period=? AND status='confirmed'""",
            (employee_user_id, period),
        )
        return (await cur.fetchone())["total"] or 0
    finally:
        await db.close()


async def add_medicine(employee_user_id, branch_id, period, amount, reason, created_by):
    """Dorixonadan olingan dori qiymatini yozadi."""
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO staff_medicines
                   (employee_user_id, branch_id, period, amount, reason, created_by)
               VALUES (?,?,?,?,?,?)""",
            (employee_user_id, branch_id, period, int(amount), reason, created_by),
        )
        await db.commit()
    finally:
        await db.close()


async def medicines_total(employee_user_id, period):
    """Shu oydagi dorilar umumiy qiymati va yozuvlar soni."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(SUM(amount),0) AS total, COUNT(*) AS cnt
               FROM staff_medicines WHERE employee_user_id=? AND period=?""",
            (employee_user_id, period),
        )
        row = dict(await cur.fetchone())
        return row.get("total") or 0, row.get("cnt") or 0
    finally:
        await db.close()


async def list_medicines(employee_user_id, limit=30):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT m.*, u.full_name AS created_by_name
               FROM staff_medicines m
               LEFT JOIN users u ON u.id=m.created_by
               WHERE m.employee_user_id=?
               ORDER BY m.id DESC LIMIT ?""",
            (employee_user_id, limit),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_fine(fid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT f.*, u.full_name AS created_by_name,
                      u.tg_id AS created_by_tg,
                      ep.user_id AS profile_user_id, ep.position,
                      owner.tg_id AS employee_tg,
                      owner.full_name AS employee_name,
                      COALESCE(b.name, b2.name) AS branch_name,
                      xb.full_name AS executed_by_name,
                      kb.full_name AS cancelled_by_name
               FROM fines f
               LEFT JOIN users u ON u.id=f.created_by
               LEFT JOIN employee_profiles ep ON ep.user_id=f.employee_user_id
               LEFT JOIN users owner ON owner.id=f.employee_user_id
               LEFT JOIN branches b ON b.id=f.branch_id
               LEFT JOIN branches b2 ON b2.id=ep.branch_id
               LEFT JOIN users xb ON xb.id=f.executed_by
               LEFT JOIN users kb ON kb.id=f.cancelled_by
               WHERE f.id=?
               LIMIT 1""",
            (fid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


# ---------------- FILIAL RAHBARI SO'ROVLARI ----------------
async def add_manager_request(data):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO manager_requests
               (manager_user_id, branch_id, kind, title, staff_count, shift,
                experience, gender, details)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                data.get("manager_user_id"),
                data.get("branch_id"),
                data.get("kind"),
                data.get("title"),
                data.get("staff_count"),
                data.get("shift"),
                data.get("experience"),
                data.get("gender"),
                data.get("details"),
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_manager_request(rid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT mr.*, u.tg_id AS manager_tg, u.full_name AS manager_name,
                      b.name AS branch_name
               FROM manager_requests mr
               JOIN users u ON u.id=mr.manager_user_id
               LEFT JOIN branches b ON b.id=mr.branch_id
               WHERE mr.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_manager_requests(status=None, manager_user_id=None, limit=30):
    db = await _conn()
    try:
        sql = """SELECT mr.*, u.tg_id AS manager_tg, u.full_name AS manager_name,
                        b.name AS branch_name
                 FROM manager_requests mr
                 JOIN users u ON u.id=mr.manager_user_id
                 LEFT JOIN branches b ON b.id=mr.branch_id
                 WHERE 1=1"""
        params = []
        if status:
            sql += " AND mr.status=?"
            params.append(status)
        if manager_user_id:
            sql += " AND mr.manager_user_id=?"
            params.append(manager_user_id)
        sql += " ORDER BY mr.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_manager_requests_detailed(manager_user_id, limit=40):
    """Rahbar so'rovlari + bog'liq texnik topshiriq holati (bitta so'rovda)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT mr.*, b.name AS branch_name,
                      tt.id AS task_id, tt.status AS task_status, tt.rating AS task_rating,
                      tt.category AS task_category, tt.deadline AS task_deadline,
                      tech.full_name AS tech_name
               FROM manager_requests mr
               LEFT JOIN branches b ON b.id=mr.branch_id
               LEFT JOIN tech_tasks tt ON tt.id=(
                   SELECT MAX(t2.id) FROM tech_tasks t2 WHERE t2.manager_request_id=mr.id)
               LEFT JOIN users tech ON tech.id=tt.tech_user_id
               WHERE mr.manager_user_id=?
               ORDER BY mr.id DESC LIMIT ?""",
            (manager_user_id, int(limit)),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def set_manager_request_status(rid, status, handled_by=None, comment=None):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE manager_requests
               SET status=?, handled_by=?, hr_comment=COALESCE(?, hr_comment)
               WHERE id=?""",
            (status, handled_by, comment, rid),
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- TEXNIK TOPSHIRIQLAR (rahbar -> HR -> texnik xodim) ----------------
async def add_tech_task(data):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO tech_tasks
               (manager_request_id, branch_id, manager_user_id, title, details,
                kind, deadline, src_chat_id, src_message_id, status,
                priority, category, deadline_at, assigned_by, recurring_id,
                tech_user_id)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                data.get("manager_request_id"),
                data.get("branch_id"),
                data.get("manager_user_id"),
                data.get("title"),
                data.get("details"),
                data.get("kind"),
                data.get("deadline"),
                data.get("src_chat_id"),
                data.get("src_message_id"),
                data.get("status") or "pending_hr",
                data.get("priority") or "normal",
                data.get("category"),
                data.get("deadline_at"),
                data.get("assigned_by"),
                data.get("recurring_id"),
                data.get("tech_user_id"),
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


_TECH_TASK_SELECT = """
    SELECT tt.*,
           mgr.tg_id AS manager_tg, mgr.full_name AS manager_name,
           tech.tg_id AS tech_tg, tech.full_name AS tech_name,
           b.name AS branch_name
    FROM tech_tasks tt
    LEFT JOIN users mgr ON mgr.id = tt.manager_user_id
    LEFT JOIN users tech ON tech.id = tt.tech_user_id
    LEFT JOIN branches b ON b.id = tt.branch_id
"""


async def get_tech_task(tid):
    db = await _conn()
    try:
        cur = await db.execute(_TECH_TASK_SELECT + " WHERE tt.id=?", (tid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def get_tech_task_by_request(request_id):
    db = await _conn()
    try:
        cur = await db.execute(
            _TECH_TASK_SELECT + " WHERE tt.manager_request_id=? ORDER BY tt.id DESC LIMIT 1",
            (request_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_tech_tasks(tech_user_id=None, statuses=None, limit=30):
    db = await _conn()
    try:
        sql = _TECH_TASK_SELECT + " WHERE 1=1"
        params = []
        if tech_user_id is not None:
            sql += " AND tt.tech_user_id=?"
            params.append(tech_user_id)
        if statuses:
            marks = ",".join("?" for _ in statuses)
            sql += f" AND tt.status IN ({marks})"
            params.extend(statuses)
        # Shoshilinch (urgent) ishlar tepada, so'ng eng yangi
        sql += " ORDER BY (tt.priority='urgent') DESC, tt.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def approve_tech_task(tid, assigned_by):
    """HR tasdiqi: pending_hr -> assigned (ATOMIK). True qaytarsa — shu chaqiruv
    tasdiqladi; False — allaqachon ko'rib chiqilgan."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET status='assigned', assigned_by=? "
            "WHERE id=? AND status='pending_hr'",
            (assigned_by, tid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def claim_tech_task(tid, tech_user_id, new_status):
    """Texnik xodim topshiriqni ATOMIK egallaydi: faqat hali egasiz (assigned)
    bo'lsa. True — shu texnik egalladi; False — boshqa texnik allaqachon oldi."""
    stamp = ", started_at=datetime('now','+5 hours')" if new_status == "in_progress" else ""
    db = await _conn()
    try:
        cur = await db.execute(
            f"UPDATE tech_tasks SET tech_user_id=?, status=?{stamp} "
            "WHERE id=? AND status='assigned' AND tech_user_id IS NULL",
            (tech_user_id, new_status, tid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def set_tech_task_status(tid, new_status, expected=None, tech_user_id=None):
    """Topshiriq holatini yangilaydi. `expected` berilsa — faqat shu holatdan
    o'tkazadi (ATOMIK); `tech_user_id` berilsa — faqat shu texnik xodimniki.
    True/False qaytaradi."""
    stamp = ""
    if new_status == "in_progress":
        stamp = ", started_at=datetime('now','+5 hours')"
    elif new_status == "done":
        stamp = ", done_at=datetime('now','+5 hours')"
    db = await _conn()
    try:
        sql = f"UPDATE tech_tasks SET status=?{stamp} WHERE id=?"
        params = [new_status, tid]
        if expected is not None:
            sql += " AND status=?"
            params.append(expected)
        if tech_user_id is not None:
            sql += " AND tech_user_id=?"
            params.append(tech_user_id)
        cur = await db.execute(sql, params)
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def accept_tech_task(tid, tech_user_id):
    """Texnik xodim topshiriqni ATOMIK qabul qiladi: faqat hali egasiz (assigned).
    True — shu texnik qabul qildi; False — boshqa texnik allaqachon oldi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET tech_user_id=?, status='accepted', "
            "accepted_at=datetime('now','+5 hours') "
            "WHERE id=? AND status='assigned' AND tech_user_id IS NULL",
            (tech_user_id, tid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def cancel_tech_task(tid, cancelled_by, reason, tech_user_id=None):
    """Texnik xodim topshiriqni bekor qiladi (sabab bilan). ATOMIK — faqat hali
    yakunlanmagan/bekor qilinmagan holatdan. `tech_user_id` berilsa, faqat shu
    texnik xodimniki. True/False."""
    db = await _conn()
    try:
        sql = (
            "UPDATE tech_tasks SET status='cancelled', cancel_reason=?, "
            "cancelled_by=?, cancelled_at=datetime('now','+5 hours') "
            "WHERE id=? AND status IN "
            "('assigned','accepted','tomorrow','in_progress')"
        )
        params = [reason, cancelled_by, tid]
        if tech_user_id is not None:
            sql += " AND tech_user_id=?"
            params.append(tech_user_id)
        cur = await db.execute(sql, params)
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def rate_tech_task(tid, rating, review=None):
    """Rahbar bahosi (otziv): done -> rated (ATOMIK, faqat bir marta). True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET status='rated', rating=?, manager_review=?, "
            "rated_at=datetime('now','+5 hours') WHERE id=? AND status='done'",
            (int(rating), review, tid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def set_tech_review(tid, review):
    """Baho qo'yilgach — rahbar otzivini (izohini) yozadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_tasks SET manager_review=? WHERE id=?", (review, tid)
        )
        await db.commit()
    finally:
        await db.close()


async def add_tech_reply(task_id, from_role, from_user_id, from_name, text):
    """Texnik topshiriq bo'yicha yozishma qo'shadi (texnik xodim / rahbar javobi)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO tech_task_replies "
            "(task_id, from_role, from_user_id, from_name, text) VALUES (?,?,?,?,?)",
            (task_id, from_role, from_user_id, from_name, text),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def list_tech_replies(task_id, limit=20):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM tech_task_replies WHERE task_id=? "
            "ORDER BY id ASC LIMIT ?",
            (task_id, int(limit)),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def tech_task_admin_counts():
    """HR/Direktor «🔧 Texnik ishlar» paneli uchun 4 xil holat sanoq'i:
    yangi (qabul qilinmagan) / bajarilmoqda / tugatilgan / bekor qilingan."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT status, COUNT(*) c FROM tech_tasks GROUP BY status"
        )
        rows = {r["status"]: r["c"] for r in await cur.fetchall()}
        return {
            "new": rows.get("assigned", 0) + rows.get("pending_hr", 0),
            "active": rows.get("accepted", 0) + rows.get("tomorrow", 0)
            + rows.get("in_progress", 0),
            "done": rows.get("done", 0) + rows.get("rated", 0),
            "cancelled": rows.get("cancelled", 0),
        }
    finally:
        await db.close()


async def tech_task_counts(tech_user_id=None):
    """Panel uchun holat bo'yicha sanoq (yangi/jarayonda/bajarilgan)."""
    db = await _conn()
    try:
        where = ""
        params = []
        if tech_user_id is not None:
            where = " AND (tech_user_id=? OR tech_user_id IS NULL)"
            params.append(tech_user_id)
        cur = await db.execute(
            "SELECT status, COUNT(*) c FROM tech_tasks WHERE 1=1" + where +
            " GROUP BY status", params,
        )
        rows = {r["status"]: r["c"] for r in await cur.fetchall()}
        new = rows.get("assigned", 0)
        active = (rows.get("accepted", 0) + rows.get("in_progress", 0)
                  + rows.get("tomorrow", 0))
        done = rows.get("done", 0) + rows.get("rated", 0)
        return {"new": new, "active": active, "done": done}
    finally:
        await db.close()


async def set_tech_task_channel(tid, chat_id, message_id):
    """Kanaldagi ochiq kartochka xabar id sini saqlaydi (keyin edit/reply uchun)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_tasks SET channel_chat_id=?, channel_message_id=? WHERE id=?",
            (int(chat_id), int(message_id), tid),
        )
        await db.commit()
    finally:
        await db.close()


async def set_tech_transfer(tid, from_tech_id, to_tech_id):
    """Ishni boshqa texnikka o'tkazish taklifi: pending_transfer_to belgilanadi
    (faqat hozirgi egasi va faol holatda). True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET pending_transfer_to=? "
            "WHERE id=? AND tech_user_id=? AND status IN "
            "('accepted','tomorrow','in_progress')",
            (int(to_tech_id), tid, int(from_tech_id)),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def clear_tech_transfer(tid):
    """O'tkazish taklifini bekor qiladi (rad etilganda)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_tasks SET pending_transfer_to=NULL WHERE id=?", (tid,)
        )
        await db.commit()
    finally:
        await db.close()


async def apply_tech_transfer(tid, to_tech_id, prev_name):
    """O'tkazishni tasdiqlash (ATOMIK): faqat taklif qilingan texnik
    (pending_transfer_to) qabul qila oladi. Egalik yangi texnikka o'tadi,
    oldingi egasi prev_tech_name ga yoziladi. True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET tech_user_id=?, prev_tech_name=?, "
            "pending_transfer_to=NULL "
            "WHERE id=? AND pending_transfer_to=? AND status IN "
            "('accepted','tomorrow','in_progress')",
            (int(to_tech_id), prev_name, tid, int(to_tech_id)),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def finish_tech_task(tid, tech_user_id, result_file_id=None,
                           result_file_type=None, cost=None):
    """Texnik xodim ishni yakunlaydi: in_progress -> done (ATOMIK, faqat o'z ishi).
    Ayni paytda natija rasmi/videosi va sarflangan xarajatni ham saqlaydi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE tech_tasks SET status='done', "
            "done_at=datetime('now','+5 hours'), "
            "result_file_id=?, result_file_type=?, cost=? "
            "WHERE id=? AND status='in_progress' AND tech_user_id=?",
            (result_file_id, result_file_type, cost, tid, tech_user_id),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


# ---------------- TEXNIK MUDDAT ESLATMALARI ----------------
async def list_tech_tasks_due(today_iso):
    """Muddati bugun (due) yoki o'tib ketgan (overdue), hali yakunlanmagan faol
    topshiriqlar — eslatma yuborilmagan holatdagilar."""
    db = await _conn()
    try:
        cur = await db.execute(
            _TECH_TASK_SELECT +
            " WHERE tt.deadline_at IS NOT NULL AND tt.deadline_at<>'' "
            " AND tt.status IN ('assigned','accepted','tomorrow','in_progress') "
            " AND (tt.deadline_reminded IS NULL "
            "      OR (tt.deadline_reminded='due' AND tt.deadline_at < ?)) "
            " AND tt.deadline_at <= ? "
            " ORDER BY tt.deadline_at ASC",
            (today_iso, today_iso),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def mark_tech_deadline_reminded(tid, marker):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_tasks SET deadline_reminded=? WHERE id=?", (marker, tid)
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- TEXNIK ISHLAR STATISTIKASI (HR) ----------------
def _period_where(period):
    """period 'YYYY-MM' bo'lsa — shu oy; None bo'lsa — hammasi."""
    if period:
        return " AND substr(tt.created_at,1,7)=?", [period]
    return "", []


async def tech_stats_overall(period=None):
    """Umumiy ko'rsatkichlar: jami/yakunlangan/bekor/faol, o'rtacha baho,
    o'rtacha bajarish vaqti (soat), umumiy xarajat."""
    pw, pp = _period_where(period)
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT "
            " COUNT(*) total, "
            " SUM(CASE WHEN status IN ('done','rated') THEN 1 ELSE 0 END) done, "
            " SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) cancelled, "
            " SUM(CASE WHEN status IN ('assigned','accepted','tomorrow','in_progress') "
            "     THEN 1 ELSE 0 END) active, "
            " SUM(CASE WHEN priority='urgent' THEN 1 ELSE 0 END) urgent, "
            " AVG(CASE WHEN rating>0 THEN rating END) avg_rating, "
            " SUM(COALESCE(cost,0)) total_cost, "
            " AVG(CASE WHEN done_at IS NOT NULL "
            "          AND COALESCE(accepted_at,started_at) IS NOT NULL "
            "     THEN (julianday(done_at)"
            "           -julianday(COALESCE(accepted_at,started_at)))*24 END) avg_hours "
            "FROM tech_tasks tt WHERE 1=1" + pw,
            pp,
        )
        r = await cur.fetchone()
        return dict(r) if r else {}
    finally:
        await db.close()


async def tech_stats_by_tech(period=None):
    """Har bir texnik xodim kesimida: yakunlangan soni, o'rtacha baho,
    o'rtacha vaqt (soat)."""
    pw, pp = _period_where(period)
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT tech.full_name name, "
            " COUNT(*) total, "
            " SUM(CASE WHEN tt.status IN ('done','rated') THEN 1 ELSE 0 END) done, "
            " AVG(CASE WHEN tt.rating>0 THEN tt.rating END) avg_rating, "
            " AVG(CASE WHEN tt.done_at IS NOT NULL "
            "          AND COALESCE(tt.accepted_at,tt.started_at) IS NOT NULL "
            "     THEN (julianday(tt.done_at)"
            "           -julianday(COALESCE(tt.accepted_at,tt.started_at)))*24 END) avg_hours "
            "FROM tech_tasks tt JOIN users tech ON tech.id=tt.tech_user_id "
            "WHERE tt.tech_user_id IS NOT NULL" + pw +
            " GROUP BY tt.tech_user_id ORDER BY done DESC, avg_rating DESC",
            pp,
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def tech_stats_by_category(period=None):
    pw, pp = _period_where(period)
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT COALESCE(NULLIF(category,''),'📦 Boshqa') cat, COUNT(*) total, "
            " SUM(COALESCE(cost,0)) total_cost "
            "FROM tech_tasks tt WHERE 1=1" + pw +
            " GROUP BY cat ORDER BY total DESC",
            pp,
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def tech_stats_by_branch(period=None):
    pw, pp = _period_where(period)
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT COALESCE(b.name,'-') branch, COUNT(*) total, "
            " SUM(CASE WHEN tt.status IN ('done','rated') THEN 1 ELSE 0 END) done "
            "FROM tech_tasks tt LEFT JOIN branches b ON b.id=tt.branch_id "
            "WHERE 1=1" + pw + " GROUP BY tt.branch_id ORDER BY total DESC",
            pp,
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- REJALI (TAKRORLANUVCHI) TEXNIK XIZMAT ----------------
async def add_tech_recurring(data):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO tech_recurring
               (branch_id, title, category, details, every_days, next_date,
                created_by)
               VALUES (?,?,?,?,?,?,?)""",
            (
                data.get("branch_id"),
                data.get("title"),
                data.get("category"),
                data.get("details"),
                int(data.get("every_days") or 30),
                data.get("next_date"),
                data.get("created_by"),
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def list_tech_recurring(active_only=False):
    db = await _conn()
    try:
        sql = ("SELECT r.*, b.name branch_name FROM tech_recurring r "
               "LEFT JOIN branches b ON b.id=r.branch_id")
        if active_only:
            sql += " WHERE r.active=1"
        sql += " ORDER BY r.active DESC, r.next_date ASC"
        cur = await db.execute(sql)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_tech_recurring(rec_id):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT r.*, b.name branch_name FROM tech_recurring r "
            "LEFT JOIN branches b ON b.id=r.branch_id WHERE r.id=?",
            (rec_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_tech_recurring_active(rec_id, active):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_recurring SET active=? WHERE id=?",
            (1 if active else 0, rec_id),
        )
        await db.commit()
    finally:
        await db.close()


async def delete_tech_recurring(rec_id):
    db = await _conn()
    try:
        await db.execute("DELETE FROM tech_recurring WHERE id=?", (rec_id,))
        await db.commit()
    finally:
        await db.close()


async def list_due_tech_recurring(today_iso):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT r.*, b.name branch_name FROM tech_recurring r "
            "LEFT JOIN branches b ON b.id=r.branch_id "
            "WHERE r.active=1 AND r.next_date IS NOT NULL AND r.next_date<=?",
            (today_iso,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def bump_tech_recurring(rec_id, next_date, last_run):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE tech_recurring SET next_date=?, last_run=? WHERE id=?",
            (next_date, last_run, rec_id),
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- ISHDAN BO'SHATISH SO'ROVLARI ----------------
async def add_termination_request(data):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO termination_requests
               (employee_user_id, requested_by, branch_id, reason)
               VALUES (?,?,?,?)""",
            (
                data.get("employee_user_id"),
                data.get("requested_by"),
                data.get("branch_id"),
                data.get("reason"),
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_termination_request(rid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT tr.*,
                      emp.tg_id AS employee_tg, emp.full_name AS employee_name,
                      req.tg_id AS requester_tg, req.full_name AS requester_name,
                      req.role AS requester_role,
                      b.name AS branch_name,
                      ep.since AS employee_since, ep.position AS employee_position
               FROM termination_requests tr
               JOIN users emp ON emp.id = tr.employee_user_id
               JOIN users req ON req.id = tr.requested_by
               LEFT JOIN branches b ON b.id = tr.branch_id
               LEFT JOIN employee_profiles ep ON ep.user_id = tr.employee_user_id
               WHERE tr.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_termination_request_status(rid, status, handled_by=None, comment=None):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE termination_requests
               SET status=?, handled_by=?, hr_comment=COALESCE(?, hr_comment)
               WHERE id=?""",
            (status, handled_by, comment, rid),
        )
        await db.commit()
    finally:
        await db.close()


async def _archive_dismissed(db, user_id, reason=None, dismissed_by=None):
    """Ishdan bo'shatishdan OLDIN xodim profilini «dismissed_employees» arxiviga
    ko'chiradi (oldingi filial, maosh, rol va boshqa ma'lumotlar saqlanadi).

    Shu ochiq `db` ulanishida ishlaydi — profil o'chirilishidan oldin chaqirilishi
    shart. Arxiv yozuvining id sini qaytaradi (profil bo'lmasa None)."""
    cur = await db.execute(
        """SELECT ep.*, u.tg_id, u.full_name, u.phone, u.role AS user_role,
                  b.name AS branch_name
           FROM employee_profiles ep
           JOIN users u ON u.id=ep.user_id
           LEFT JOIN branches b ON b.id=ep.branch_id
           WHERE ep.user_id=?""",
        (user_id,),
    )
    row = await cur.fetchone()
    if not row:
        return None
    p = dict(row)
    cur = await db.execute(
        """INSERT INTO dismissed_employees
           (user_id, tg_id, full_name, phone, branch_id, branch_name, position,
            monthly_salary, role, profile_json, reason, dismissed_by)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (user_id, p.get("tg_id"), p.get("full_name"), p.get("phone"),
         p.get("branch_id"), p.get("branch_name"), p.get("position"),
         p.get("monthly_salary"), p.get("role") or p.get("user_role"),
         json.dumps(p, ensure_ascii=False), reason, dismissed_by),
    )
    return cur.lastrowid


async def _cancel_user_probations(db, user_id):
    """Ishdan bo'shatilgan xodimning ochiq (awaiting/active) sinov/o'rganish
    yozuvlarini «dismissed» holatiga o'tkazadi. Aks holda sinov muddati eslatma
    davri o'tib ketganda HR ga xato «muddat tugadi» xabari yuborilaveradi.

    Shu ochiq `db` ulanishida ishlaydi (commit chaqiruvchida qilinadi)."""
    await db.execute(
        "UPDATE probations SET status='dismissed' "
        "WHERE user_id=? AND status IN ('awaiting','active','finished')",
        (user_id,),
    )


async def fire_employee(user_id, reason=None, dismissed_by=None):
    """Xodimni ishdan bo'shatadi: profil ma'lumotlari arxivga ko'chiriladi,
    profil o'chadi va rol nomzodga qaytadi (xodim paneli yo'qoladi)."""
    db = await _conn()
    try:
        await _archive_dismissed(db, user_id, reason, dismissed_by)
        await _cancel_user_probations(db, user_id)
        await db.execute("DELETE FROM employee_profiles WHERE user_id=?", (user_id,))
        await db.execute(
            "UPDATE users SET role='candidate', branch_id=NULL WHERE id=?",
            (user_id,),
        )
        await db.commit()
    finally:
        await db.close()


async def _branch_members(db, branch_id):
    """Filialdagi xodimlar (user_id, tg_id, full_name) — ichki yordamchi."""
    cur = await db.execute(
        """SELECT ep.user_id, u.tg_id, u.full_name
           FROM employee_profiles ep JOIN users u ON u.id=ep.user_id
           WHERE ep.branch_id=?""",
        (branch_id,),
    )
    return [dict(r) for r in await cur.fetchall()]


async def fire_all_in_branch(branch_id):
    """Filialdagi BARCHA xodimni ishdan bo'shatadi (profil o'chadi, rol nomzodga
    qaytadi). Bo'shatilganlar (user_id, tg_id, full_name) ro'yxatini qaytaradi."""
    db = await _conn()
    try:
        victims = await _branch_members(db, branch_id)
        for v in victims:
            await _archive_dismissed(db, v["user_id"], reason="Butun filial bo'shatildi")
            await _cancel_user_probations(db, v["user_id"])
            await db.execute(
                "DELETE FROM employee_profiles WHERE user_id=?", (v["user_id"],)
            )
            await db.execute(
                "UPDATE users SET role='candidate', branch_id=NULL WHERE id=?",
                (v["user_id"],),
            )
        await db.commit()
        return victims
    finally:
        await db.close()


async def list_dismissed_employees(branch_id=None, search=None, limit=100):
    """Ishdan bo'shatilgan (hali ishga qayta olinmagan) xodimlar arxivi.

    branch_id — oldingi filial bo'yicha filtr; search — ism bo'yicha qidiruv."""
    db = await _conn()
    try:
        sql = ("SELECT * FROM dismissed_employees WHERE rehired=0")
        params = []
        if branch_id:
            sql += " AND branch_id=?"
            params.append(branch_id)
        if search:
            sql += " AND pylower(COALESCE(full_name,'')) LIKE ?"
            params.append(f"%{search.strip().lower()}%")
        sql += " ORDER BY dismissed_at DESC LIMIT ?"
        params.append(int(limit))
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def dismissed_branches():
    """Arxivda bo'shatilgan xodimlari bor filiallar ro'yxati (filtr menyusi uchun)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT branch_id, COALESCE(branch_name,'—') AS branch_name,
                      COUNT(*) AS cnt
               FROM dismissed_employees
               WHERE rehired=0
               GROUP BY branch_id, branch_name
               ORDER BY branch_name"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_dismissed_record(did):
    """Bitta bo'shatilgan xodim arxiv yozuvi. profile_json «profile» kaliti sifatida
    dict ko'rinishida qaytariladi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM dismissed_employees WHERE id=?", (did,)
        )
        row = await cur.fetchone()
        if not row:
            return None
        rec = dict(row)
        try:
            rec["profile"] = json.loads(rec.get("profile_json") or "{}")
        except (ValueError, TypeError):
            rec["profile"] = {}
        return rec
    finally:
        await db.close()


async def claim_dismissed_rehire(did):
    """«♻️ Ishga qayta olish» ni band qiladi (atomik): yozuv hali qaytarilmagan
    bo'lsa rehired=1 qo'yib True, aks holda False. Bot va ilova bir vaqtda
    bosilsa ham xodim bir marta qayta olinadi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE dismissed_employees SET rehired=1, "
            "rehired_at=datetime('now','+5 hours') "
            "WHERE id=? AND COALESCE(rehired,0)=0",
            (did,),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def release_dismissed_rehire(did):
    """Qayta olish oxiriga yetmasa (xato) — band qilishni bekor qiladi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE dismissed_employees SET rehired=0, rehired_at=NULL WHERE id=?", (did,)
        )
        await db.commit()
    finally:
        await db.close()


async def mark_dismissed_rehired(did):
    """Arxiv yozuvini «ishga qayta olingan» deb belgilaydi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE dismissed_employees SET rehired=1, "
            "rehired_at=datetime('now','+5 hours') WHERE id=?",
            (did,),
        )
        await db.commit()
    finally:
        await db.close()


async def set_status_all_in_branch(branch_id, status):
    """Filialdagi BARCHA xodimga bir xil bandlik maqomini qo'yadi.
    Ta'sirlangan (user_id, tg_id, full_name) ro'yxatini qaytaradi."""
    db = await _conn()
    try:
        rows = await _branch_members(db, branch_id)
        await db.execute(
            "UPDATE employee_profiles SET emp_status=?, "
            "updated_at=datetime('now','+5 hours') WHERE branch_id=?",
            (status, branch_id),
        )
        await db.commit()
        return rows
    finally:
        await db.close()


async def move_all_in_branch(from_branch_id, to_branch_id):
    """Bir filialning BARCHA xodimini boshqa filialga ko'chiradi.
    Ko'chirilganlar (user_id, tg_id, full_name) ro'yxatini qaytaradi."""
    db = await _conn()
    try:
        rows = await _branch_members(db, from_branch_id)
        # users ni AVVAL yangilaymiz (profil hali eski filialda turganda)
        await db.execute(
            "UPDATE users SET branch_id=? WHERE id IN "
            "(SELECT user_id FROM employee_profiles WHERE branch_id=?)",
            (to_branch_id, from_branch_id),
        )
        await db.execute(
            "UPDATE employee_profiles SET branch_id=?, "
            "updated_at=datetime('now','+5 hours') WHERE branch_id=?",
            (to_branch_id, from_branch_id),
        )
        await db.commit()
        return rows
    finally:
        await db.close()


# ---------------- DUBLIKAT XODIMLAR (2 marta ro'yxatdan o'tganlar) ----------------
async def find_duplicate_employees():
    """Bir xil ism (yoki telefon) bilan bir nechta marta ro'yxatdan o'tgan
    xodimlarni topadi. Har bir dublikat guruhidagi barcha yozuvlar qaytariladi.

    Solishtirish uchun ism bo'sh joy/registrsiz normallashtiriladi (pylower),
    telefon esa faqat raqamlari bo'yicha olinadi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """WITH emp AS (
                   SELECT u.id AS user_id, u.tg_id, u.username, u.full_name,
                          u.phone, ep.position, ep.branch_id, ep.created_at,
                          b.name AS branch_name,
                          TRIM(pylower(COALESCE(u.full_name,''))) AS name_key
                   FROM users u
                   JOIN employee_profiles ep ON ep.user_id=u.id
                   LEFT JOIN branches b ON b.id=ep.branch_id
               )
               SELECT e.* FROM emp e
               WHERE e.name_key != '' AND e.name_key IN (
                       SELECT name_key FROM emp
                       WHERE name_key != ''
                       GROUP BY name_key HAVING COUNT(*) > 1
                   )
               ORDER BY e.name_key, e.user_id"""
        )
        rows = [dict(r) for r in await cur.fetchall()]
        # Guruhlarga ajratamiz: {name_key: [rows...]}
        groups = {}
        for r in rows:
            groups.setdefault(r["name_key"], []).append(r)
        return groups
    finally:
        await db.close()


async def list_same_name_employees(user_id):
    """Berilgan xodim bilan bir xil (normallashtirilgan) ismga ega barcha xodimlar."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT u.id AS user_id, u.tg_id, u.username, u.full_name, u.phone,
                      ep.position, ep.branch_id, ep.created_at, b.name AS branch_name
               FROM users u
               JOIN employee_profiles ep ON ep.user_id=u.id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE TRIM(pylower(COALESCE(u.full_name,''))) = (
                       SELECT TRIM(pylower(COALESCE(full_name,'')))
                       FROM users WHERE id=?
                   )
                 AND TRIM(pylower(COALESCE(u.full_name,''))) != ''
               ORDER BY u.id""",
            (user_id,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def delete_employee_completely(user_id):
    """Dublikat yozuvni butunlay o'chiradi: profil, xodim so'rovlari va
    foydalanuvchi yozuvi. Ishdan bo'shatishdan farqli — bu yozuvni tamoman yo'q qiladi.
    Boshqa hujjatlar (davomat, jarima) foydalanuvchiga bog'liq bo'lsa ular ham
    egasiz qoladi, lekin biz asosiy yozuvlarni tozalaymiz."""
    db = await _conn()
    try:
        await db.execute("DELETE FROM employee_profiles WHERE user_id=?", (user_id,))
        await db.execute("DELETE FROM staff_regs WHERE user_id=?", (user_id,))
        await db.execute("DELETE FROM probations WHERE user_id=?", (user_id,))
        await db.execute("DELETE FROM form_drafts WHERE user_id=?", (user_id,))
        await db.execute("DELETE FROM users WHERE id=?", (user_id,))
        await db.commit()
    finally:
        await db.close()


async def search_applications(field, value):
    """field: full_name | phone | branch | vacancy"""
    db = await _conn()
    try:
        base = """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                         b.name AS branch_name
                  FROM applications a
                  LEFT JOIN vacancies v ON v.id=a.vacancy_id
                  LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
                  WHERE """
        like = f"%{(value or '').strip().lower()}%"
        if field == "full_name":
            q = base + "pylower(COALESCE(a.full_name,'')) LIKE ?"
        elif field == "phone":
            q = base + "pylower(COALESCE(a.phone,'')) LIKE ?"
        elif field == "branch":
            q = base + "pylower(COALESCE(b.name,'')) LIKE ?"
        elif field == "vacancy":
            q = base + "pylower(COALESCE(v.title, a.position, '')) LIKE ?"
        else:
            return []
        q += " ORDER BY a.id DESC LIMIT 30"
        cur = await db.execute(q, (like,))
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def search_applications_by_phone(digits, limit=30):
    """Telefon bo'yicha (faqat raqamlar solishtiriladi: «+998 93-777» ≡ «99893777»)."""
    digits = "".join(c for c in str(digits or "") if c.isdigit())
    if not digits:
        return []
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               WHERE REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(COALESCE(a.phone,''),
                     ' ',''),'-',''),'+',''),'(',''),')','') LIKE ?
               ORDER BY a.id DESC LIMIT ?""",
            (f"%{digits}%", int(limit)),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- SUHBATLAR ----------------
async def add_interview(application_id, date, time, location, comment, created_by):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO interviews
               (application_id, date, time, location, comment, created_by)
               VALUES (?,?,?,?,?,?)""",
            (application_id, date, time, location, comment, created_by),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_interview(iid):
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM interviews WHERE id=?", (iid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def latest_interview_for_app(aid):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM interviews WHERE application_id=? ORDER BY id DESC LIMIT 1",
            (aid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_interview_status(iid, status):
    db = await _conn()
    try:
        await db.execute("UPDATE interviews SET status=? WHERE id=?", (status, iid))
        await db.commit()
    finally:
        await db.close()


async def set_interview_attendance(iid, attendance):
    """Suhbatga kelish holati: 'came' (keldi) yoki 'absent' (kelmadi)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE interviews SET attendance=? WHERE id=?", (attendance, iid)
        )
        await db.commit()
    finally:
        await db.close()


async def set_interview_channel(iid, chat_id, message_id):
    """Suhbat kartochkasi kanalga joylangach post id sini yozib qo'yadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE interviews SET channel_chat_id=?, channel_message_id=? WHERE id=?",
            (str(chat_id), message_id, iid),
        )
        await db.commit()
    finally:
        await db.close()


async def interviews_for_reminders(limit=100):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT i.*, a.full_name, COALESCE(v.title, a.position) AS vacancy_title,
                      u.tg_id AS applicant_tg
               FROM interviews i
               JOIN applications a ON a.id=i.application_id
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN users u ON u.id=a.user_id
               WHERE i.status IN ('pending','confirmed')
                 AND (i.reminder_day_sent=0 OR i.reminder_2h_sent=0)
               ORDER BY i.id DESC
               LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def mark_interview_reminder_sent(iid, kind):
    if kind not in {"day", "2h"}:
        raise ValueError("Noto'g'ri reminder turi")
    field = "reminder_day_sent" if kind == "day" else "reminder_2h_sent"
    db = await _conn()
    try:
        await db.execute(f"UPDATE interviews SET {field}=1 WHERE id=?", (iid,))
        await db.commit()
    finally:
        await db.close()


# ---------------- AUDIT LOG ----------------
async def add_log(tg_id, actor_name, action, details=""):
    db = await _conn()
    try:
        await db.execute(
            "INSERT INTO audit_logs (tg_id, actor_name, action, details) VALUES (?,?,?,?)",
            (tg_id, actor_name, action, details),
        )
        await db.commit()
    finally:
        await db.close()


async def list_logs(limit=30):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- STATISTIKA ----------------
async def stats_counts():
    db = await _conn()
    try:
        out = {}
        for key, sql in {
            "today": "SELECT COUNT(*) c FROM applications WHERE date(created_at)=date('now','+5 hours')",
            "week": "SELECT COUNT(*) c FROM applications WHERE date(created_at)>=date('now','+5 hours','-6 days')",
            "month": "SELECT COUNT(*) c FROM applications WHERE date(created_at)>=date('now','+5 hours','-29 days')",
            "accepted": "SELECT COUNT(*) c FROM applications WHERE status='accepted'",
            "rejected": "SELECT COUNT(*) c FROM applications WHERE status='rejected'",
            "interview": "SELECT COUNT(*) c FROM applications WHERE status='interview'",
            "new": "SELECT COUNT(*) c FROM applications WHERE status='new'",
            "total": "SELECT COUNT(*) c FROM applications",
        }.items():
            cur = await db.execute(sql)
            out[key] = (await cur.fetchone())["c"]
        return out
    finally:
        await db.close()


async def stats_by_branch():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT b.name AS name, COUNT(a.id) AS cnt
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               GROUP BY b.name ORDER BY cnt DESC"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def stats_by_vacancy():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(v.title, a.position) AS name, COUNT(a.id) AS cnt
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               GROUP BY COALESCE(v.title, a.position) ORDER BY cnt DESC"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def employee_stats_by_branch():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(b.name, 'Filialsiz') AS name,
                      COUNT(ep.id) AS total,
                      SUM(CASE WHEN ep.role='pharmacist' THEN 1 ELSE 0 END) AS pharmacists,
                      SUM(CASE WHEN ep.role='manager' THEN 1 ELSE 0 END) AS managers,
                      SUM(CASE WHEN ep.role='employee' THEN 1 ELSE 0 END) AS employees,
                      SUM(CASE WHEN ep.uniform_status='yes' THEN 1 ELSE 0 END) AS has_uniform,
                      SUM(CASE WHEN ep.uniform_status='no' THEN 1 ELSE 0 END) AS no_uniform
               FROM employee_profiles ep
               LEFT JOIN branches b ON b.id=ep.branch_id
               GROUP BY ep.branch_id
               ORDER BY total DESC"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def employee_stats_by_role():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT role, COUNT(*) AS cnt
               FROM employee_profiles
               GROUP BY role
               ORDER BY cnt DESC"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def manager_request_counts():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT status, COUNT(*) AS cnt
               FROM manager_requests
               GROUP BY status"""
        )
        return {r["status"]: r["cnt"] for r in await cur.fetchall()}
    finally:
        await db.close()


async def top_hr():
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT u.full_name AS name, COUNT(a.id) AS cnt
               FROM applications a
               JOIN users u ON u.id=a.handled_by
               GROUP BY u.id ORDER BY cnt DESC LIMIT 10"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- SOZLAMALAR ----------------
async def get_setting(key, default=None):
    db = await _conn()
    try:
        cur = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = await cur.fetchone()
        return row["value"] if row else default
    finally:
        await db.close()


async def set_setting(key, value):
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO settings (key, value) VALUES (?,?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (key, value),
        )
        await db.commit()
    finally:
        await db.close()


# Har kuni / har oy uchun yoziladigan «yuborildi» flaglari settings jadvalida
# to'planib boradi (masalan att_in_rem:2026-09-08:12345). Bularni davriy tozalash
# uchun — sana bilan tugaydigan eski flaglarni o'chiradi (bugungisini qoldiradi).
_DATED_FLAG_PREFIXES = (
    "att_in_rem:", "att_out_rem:",
    "vf_in_before:", "vf_in_after:", "vf_out_before:", "vf_out_after:",
    "dayoff_prompt_sent:", "dayoff_report_sent:",
)
_MONTHLY_FLAG_PREFIXES = (
    "avans_prompt_sent:", "it_report_sent:", "salary_report_sent:",
)


async def cleanup_old_flags(today_iso, month_iso):
    """Eski kunlik/oylik «yuborildi» flaglarini o'chiradi (settings o'sib ketmasin).

    today_iso — 'YYYY-MM-DD' (bugun), month_iso — 'YYYY-MM' (shu oy).
    O'chirilgan qatorlar sonini qaytaradi."""
    db = await _conn()
    removed = 0
    try:
        for pref in _DATED_FLAG_PREFIXES:
            cur = await db.execute(
                "DELETE FROM settings WHERE key LIKE ? AND key NOT LIKE ?",
                (pref + "%", pref + today_iso + "%"),
            )
            removed += cur.rowcount or 0
        for pref in _MONTHLY_FLAG_PREFIXES:
            cur = await db.execute(
                "DELETE FROM settings WHERE key LIKE ? AND key NOT LIKE ?",
                (pref + "%", pref + month_iso + "%"),
            )
            removed += cur.rowcount or 0
        await db.commit()
        return removed
    finally:
        await db.close()


# ---------------- FOYDALANUVCHILAR BOSHQARUVI ----------------
async def list_users(search=None, blocked=None, limit=50):
    db = await _conn()
    try:
        sql = """SELECT u.*, b.name AS branch_name
                 FROM users u LEFT JOIN branches b ON b.id=u.branch_id
                 WHERE 1=1"""
        params = []
        if search:
            sql += (" AND (pylower(COALESCE(u.full_name,'')) LIKE ? "
                    "OR pylower(COALESCE(u.username,'')) LIKE ? "
                    "OR CAST(u.tg_id AS TEXT) LIKE ? "
                    "OR pylower(COALESCE(u.phone,'')) LIKE ?)")
            like = f"%{search.strip().lstrip('@').lower()}%"
            params += [like, like, like, like]
        if blocked is not None:
            sql += " AND COALESCE(u.blocked,0)=?"
            params.append(1 if blocked else 0)
        sql += " ORDER BY u.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def set_user_blocked(tg_id, blocked):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE users SET blocked=? WHERE tg_id=?", (1 if blocked else 0, tg_id)
        )
        await db.commit()
    finally:
        await db.close()


async def is_user_blocked(tg_id):
    db = await _conn()
    try:
        cur = await db.execute("SELECT COALESCE(blocked,0) b FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        return bool(row and row["b"])
    finally:
        await db.close()


async def count_blocked():
    db = await _conn()
    try:
        cur = await db.execute("SELECT COUNT(*) c FROM users WHERE COALESCE(blocked,0)=1")
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


# ---------------- SARALANGAN (SHORTLIST) ARIZALAR ----------------
async def toggle_favorite(aid):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE applications SET favorite = 1 - COALESCE(favorite,0) WHERE id=?", (aid,)
        )
        await db.commit()
        cur = await db.execute("SELECT COALESCE(favorite,0) f FROM applications WHERE id=?", (aid,))
        row = await cur.fetchone()
        return bool(row and row["f"])
    finally:
        await db.close()


async def list_favorite_applications(limit=30):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               WHERE COALESCE(a.favorite,0)=1
               ORDER BY a.id DESC LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- SUHBATLAR KALENDARI ----------------
async def list_upcoming_interviews(limit=30):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT i.*, a.full_name, a.phone,
                      COALESCE(v.title, a.position) AS vacancy_title,
                      b.name AS branch_name
               FROM interviews i
               JOIN applications a ON a.id=i.application_id
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               WHERE i.status IN ('pending','confirmed','reschedule')
               ORDER BY i.id DESC LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- DAVRIY TAQQOSLASH / REYTING ----------------
async def stats_periods():
    """Bu hafta/o'tgan hafta, bu oy/o'tgan oy ariza va qabul sonlari."""
    db = await _conn()
    try:
        out = {}
        queries = {
            "week_now": "date(created_at) >= date('now','+5 hours','-6 days')",
            "week_prev": "date(created_at) >= date('now','+5 hours','-13 days') AND date(created_at) < date('now','+5 hours','-6 days')",
            "month_now": "date(created_at) >= date('now','+5 hours','-29 days')",
            "month_prev": "date(created_at) >= date('now','+5 hours','-59 days') AND date(created_at) < date('now','+5 hours','-29 days')",
        }
        for key, cond in queries.items():
            cur = await db.execute(f"SELECT COUNT(*) c FROM applications WHERE {cond}")
            out[key] = (await cur.fetchone())["c"]
            cur = await db.execute(
                f"SELECT COUNT(*) c FROM applications WHERE status='accepted' AND {cond}"
            )
            out[key + "_acc"] = (await cur.fetchone())["c"]
        return out
    finally:
        await db.close()


async def branch_ranking():
    """Filiallar bo'yicha ariza, qabul va xodim soni reytingi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COALESCE(b.name,'Filialsiz') AS name,
                      COUNT(a.id) AS total,
                      SUM(CASE WHEN a.status='accepted' THEN 1 ELSE 0 END) AS accepted,
                      SUM(CASE WHEN a.status='new' THEN 1 ELSE 0 END) AS new_cnt
               FROM applications a
               LEFT JOIN vacancies v ON v.id=a.vacancy_id
               LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
               GROUP BY COALESCE(b.name,'Filialsiz')
               ORDER BY total DESC"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- GULNORA FARM HODIMI (SELF-REGISTRATSIYA) ----------------
STAFF_REG_FIELDS = [
    "user_id", "full_name", "birth_date", "phone", "role", "position", "address",
    "branch_id", "branch_name", "work_hours", "salary", "rest_day",
    "uniform_status", "photo_file_id", "since", "extra_info", "education",
    "parent_phone", "passport_front", "passport_back", "diploma_file",
]


async def add_staff_reg(data):
    db = await _conn()
    try:
        cols = ", ".join(STAFF_REG_FIELDS)
        placeholders = ", ".join("?" for _ in STAFF_REG_FIELDS)
        values = [data.get(f) for f in STAFF_REG_FIELDS]
        cur = await db.execute(
            f"INSERT INTO staff_regs ({cols}) VALUES ({placeholders})", values
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_staff_reg(rid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT sr.*, u.tg_id AS user_tg, b.name AS branch_db_name,
                      h.full_name AS handled_by_name
               FROM staff_regs sr
               JOIN users u ON u.id=sr.user_id
               LEFT JOIN branches b ON b.id=sr.branch_id
               LEFT JOIN users h ON h.id=sr.handled_by
               WHERE sr.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_staff_regs(status=None, limit=30, statuses=None):
    db = await _conn()
    try:
        sql = """SELECT sr.*, u.tg_id AS user_tg, b.name AS branch_db_name,
                        h.full_name AS handled_by_name
                 FROM staff_regs sr
                 JOIN users u ON u.id=sr.user_id
                 LEFT JOIN branches b ON b.id=sr.branch_id
                 LEFT JOIN users h ON h.id=sr.handled_by
                 WHERE 1=1"""
        params = []
        if status:
            sql += " AND sr.status=?"
            params.append(status)
        if statuses:
            sql += f" AND sr.status IN ({','.join('?' for _ in statuses)})"
            params += list(statuses)
        sql += " ORDER BY sr.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def set_staff_reg_status(rid, status, handled_by=None, reject_reason=None):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE staff_regs SET status=?, handled_by=?, "
            "handled_at=datetime('now','+5 hours'), "
            "reject_reason=COALESCE(?, reject_reason) WHERE id=?",
            (status, handled_by, reject_reason, rid),
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- XODIM QO'SHISH: BITTA TRANZAKSIYADA ----------------
# Avval so'rov «tasdiqlangan» deb belgilanib, xodim profili KEYIN alohida
# ulanishda yaratilardi. O'rtada xato (masalan «database is locked») bo'lsa so'rov
# «✅ Tasdiqlangan» bo'lib qolar, xodim esa ro'yxatga qo'shilmasdi. Endi status,
# rol, profil va kadrlar harakati bitta tranzaksiyada yoziladi: yo hammasi, yo
# hech narsa.
async def _begin_write(db):
    """Yozish qulfini darhol oladi — tekshirish va yozish orasiga boshqa ulanish
    aralasha olmaydi (ikki HR bir vaqtda bosganda ham)."""
    await db.execute("BEGIN IMMEDIATE")


async def _mark_user_rehired_tx(db, user_id):
    """Xodim yana ro'yxatga qo'shildi — ochiq «ishdan bo'shagan» arxiv yozuvlarini
    «qayta olingan» deb belgilaydi (aks holda u «Ishdan bo'shaganlar»da qolaverardi)."""
    await db.execute(
        "UPDATE dismissed_employees SET rehired=1, "
        "rehired_at=datetime('now','+5 hours') WHERE user_id=? AND rehired=0",
        (user_id,),
    )


async def _hr_event_tx(db, event_type, user_id=None, full_name=None, branch_id=None,
                       details=None, created_by=None):
    await db.execute(
        """INSERT INTO hr_events
           (event_type, user_id, full_name, branch_id, details, created_by)
           VALUES (?,?,?,?,?,?)""",
        (event_type, user_id, full_name, branch_id, details, created_by),
    )


async def _set_user_role_tx(db, user_id, role, branch_id, full_name=None):
    await db.execute(
        "UPDATE users SET role=?, branch_id=? WHERE id=?", (role, branch_id, user_id)
    )
    name = (full_name or "").strip()
    if name:
        await db.execute(
            "UPDATE users SET full_name=?, name_locked=1 WHERE id=?", (name, user_id)
        )


async def approve_staff_reg(rid, handled_by, allowed=("new",)):
    """Xodim so'rovini tasdiqlaydi va xodimni ro'yxatga qo'shadi — ATOMIK.

    `allowed` — qaysi holatdagi so'rovni tasdiqlash mumkin. Birinchi tasdiq:
    ("new",). «🔄 Boshidan tasdiqlash»: ("approved", "rejected").
    Natija: {"reg", "role", "created", "prev_status"} yoki None (holat mos emas —
    boshqa HR allaqachon ko'rib chiqqan)."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute(
                "SELECT sr.*, u.tg_id AS user_tg FROM staff_regs sr "
                "JOIN users u ON u.id=sr.user_id WHERE sr.id=?",
                (rid,),
            )
            row = await cur.fetchone()
            if not row or row["status"] not in allowed:
                await db.rollback()
                return None
            reg = dict(row)
            uid = reg["user_id"]
            role = reg.get("role") or ROLE_EMPLOYEE
            prev_status = reg["status"]
            await db.execute(
                "UPDATE staff_regs SET status='approved', handled_by=?, "
                "handled_at=datetime('now','+5 hours'), reject_reason=NULL "
                "WHERE id=?",
                (handled_by, rid),
            )
            await _set_user_role_tx(db, uid, role, reg.get("branch_id"),
                                    reg.get("full_name"))
            created = await _upsert_profile_tx(
                db, uid, None, role, reg.get("position"),
                branch_id=reg.get("branch_id"),
                uniform_status=reg.get("uniform_status") or "unknown",
                monthly_salary=reg.get("salary"), birth_date=reg.get("birth_date"),
                address=reg.get("address"), work_hours=reg.get("work_hours"),
                rest_day=reg.get("rest_day"), photo_file_id=reg.get("photo_file_id"),
                extra_info=reg.get("extra_info"), since=reg.get("since"),
                education=reg.get("education"), parent_phone=reg.get("parent_phone"),
                passport_front=reg.get("passport_front"),
                passport_back=reg.get("passport_back"),
                diploma_file=reg.get("diploma_file"),
            )
            await _mark_user_rehired_tx(db, uid)
            if created:
                details = f"hodim ro'yxati #{rid}"
                if prev_status != "new":
                    details += " · boshidan tasdiqlandi"
                await _hr_event_tx(db, "hired", uid, reg.get("full_name"),
                                   reg.get("branch_id"), details, handled_by)
            await db.commit()
            return {"reg": reg, "role": role, "created": created,
                    "prev_status": prev_status}
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


async def employee_presence(user_id):
    """Xodim hozir ro'yxatdami — tasdiqlangan so'rov/ariza kartochkasi uchun.

    {"user", "profile", "dismissed" (oxirgi, qayta olinmagan arxiv yozuvi),
     "probation" (oxirgi sinov/o'rganish yozuvi)}"""
    db = await _conn()
    try:
        cur = await db.execute("SELECT * FROM users WHERE id=?", (user_id,))
        user = await cur.fetchone()
        cur = await db.execute(
            """SELECT ep.*, b.name AS branch_name FROM employee_profiles ep
               LEFT JOIN branches b ON b.id=ep.branch_id WHERE ep.user_id=?""",
            (user_id,),
        )
        profile = await cur.fetchone()
        cur = await db.execute(
            "SELECT * FROM dismissed_employees WHERE user_id=? AND rehired=0 "
            "ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        dismissed = await cur.fetchone()
        cur = await db.execute(
            """SELECT p.*, b.name AS branch_name FROM probations p
               LEFT JOIN branches b ON b.id=p.branch_id
               WHERE p.user_id=? ORDER BY p.id DESC LIMIT 1""",
            (user_id,),
        )
        prob = await cur.fetchone()
        return {
            "user": dict(user) if user else None,
            "profile": dict(profile) if profile else None,
            "dismissed": dict(dismissed) if dismissed else None,
            "probation": dict(prob) if prob else None,
        }
    finally:
        await db.close()


async def list_staff_regs_missing_profile(limit=30):
    """«✅ Tasdiqlangan», lekin xodim ro'yxatida YO'Q xodim so'rovlari.

    Ishdan bo'shatilganlar bu yerga kirmaydi (ular «Ishdan bo'shaganlar»da).
    Har bir foydalanuvchining faqat oxirgi tasdiqlangan so'rovi olinadi."""
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT sr.*, u.tg_id AS user_tg, b.name AS branch_db_name,
                       h.full_name AS handled_by_name
                FROM staff_regs sr
                JOIN users u ON u.id=sr.user_id
                LEFT JOIN branches b ON b.id=sr.branch_id
                LEFT JOIN users h ON h.id=sr.handled_by
                WHERE sr.status='approved'
                  AND sr.id=(SELECT MAX(s2.id) FROM staff_regs s2
                             WHERE s2.user_id=sr.user_id AND s2.status='approved')
                  AND NOT EXISTS (SELECT 1 FROM employee_profiles ep
                                  WHERE ep.user_id=sr.user_id)
                  AND NOT EXISTS (SELECT 1 FROM dismissed_employees d
                                  WHERE d.user_id=sr.user_id AND d.rehired=0)
                ORDER BY sr.id DESC LIMIT {int(limit)}"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_accepted_apps_missing_profile(limit=30):
    """Qabul qilingan, lekin xodim ro'yxatida YO'Q arizalar — xatolik tufayli
    qolib ketganlar. Rahbar tasdig'ini kutayotgan / «kelmadi» deb belgilangan
    sinov xodimlari va ishdan bo'shatilganlar bu yerga kirmaydi."""
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT a.*, COALESCE(v.title, a.position) AS vacancy_title,
                       b.name AS branch_name
                FROM applications a
                LEFT JOIN vacancies v ON v.id=a.vacancy_id
                LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
                WHERE a.status='accepted'
                  AND a.id=(SELECT MAX(a2.id) FROM applications a2
                            WHERE a2.user_id=a.user_id AND a2.status='accepted')
                  AND NOT EXISTS (SELECT 1 FROM employee_profiles ep
                                  WHERE ep.user_id=a.user_id)
                  AND NOT EXISTS (SELECT 1 FROM dismissed_employees d
                                  WHERE d.user_id=a.user_id AND d.rehired=0)
                  AND NOT EXISTS (SELECT 1 FROM probations p
                                  WHERE p.user_id=a.user_id
                                    AND p.status IN ('awaiting','no_show'))
                ORDER BY a.id DESC LIMIT {int(limit)}"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def accept_application_tx(aid, handled_by, kind, role, branch_id, *,
                                start_iso=None, end_iso=None, days=None, shift=None,
                                want_defer=False, reaccept=False):
    """Arizani qabul qiladi — status, rol, profil, sinov yozuvi va kadrlar
    harakati BITTA tranzaksiyada.

    kind: hire / trial / learner. `want_defer` — sinov/o'rganuvchi va filialda
    rahbar bor: xodim rahbar «✅ Ishga keldi» ni bosgachgina ro'yxatga qo'shiladi.
    Lekin xodim allaqachon ro'yxatda bo'lsa (boshidan qabul) — kechiktirilmaydi.
    `reaccept=True` — «🔄 Boshidan qabul qilish»: ariza hozir qabul qilingan
    bo'lishi shart; eski ochiq sinov yozuvlari «replaced» bo'ladi.

    Natija: {"pid", "defer", "created", "in_list", "old_pids", "app",
    "agreed_salary", "shift"} yoki None (ariza allaqachon qabul qilingan /
    holati mos emas)."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute("SELECT * FROM applications WHERE id=?", (aid,))
            row = await cur.fetchone()
            if not row:
                await db.rollback()
                return None
            app = dict(row)
            if (app["status"] == "accepted") != bool(reaccept):
                await db.rollback()
                return None
            uid = app["user_id"]
            await db.execute(
                "UPDATE applications SET status='accepted', accept_kind=?, "
                "handled_by=?, handled_at=datetime('now','+5 hours') WHERE id=?",
                (kind, handled_by, aid),
            )
            name = (app.get("full_name") or "").strip()
            if name:
                await db.execute(
                    "UPDATE users SET full_name=?, name_locked=1 WHERE id=?", (name, uid)
                )
            # Bir xodimda bir vaqtda faqat bitta ochiq sinov/o'rganish bo'ladi
            cur = await db.execute(
                "SELECT id FROM probations WHERE user_id=? "
                "AND status IN ('awaiting','active','finished')",
                (uid,),
            )
            old_pids = [r["id"] for r in await cur.fetchall()]
            if old_pids:
                marks = ",".join("?" for _ in old_pids)
                await db.execute(
                    "UPDATE probations SET status='replaced', decided_by=?, "
                    f"decided_at=datetime('now','+5 hours') WHERE id IN ({marks})",
                    (handled_by, *old_pids),
                )
            cur = await db.execute(
                "SELECT 1 FROM employee_profiles WHERE user_id=?", (uid,)
            )
            in_list = await cur.fetchone() is not None
            defer = bool(want_defer) and kind in ("trial", "learner") and not in_list
            agreed_salary = (app.get("offered_salary")
                             if app.get("salary_status") == "agreed" else None)
            eff_shift = shift or app.get("shift")
            uniform = app.get("uniform_status") or "unknown"
            position = app.get("position")
            if not position and app.get("vacancy_id"):
                cur = await db.execute(
                    "SELECT title FROM vacancies WHERE id=?", (app["vacancy_id"],)
                )
                v = await cur.fetchone()
                position = v["title"] if v else None
            created = False
            if not defer:
                await _set_user_role_tx(db, uid, role, branch_id)
                created = await _upsert_profile_tx(
                    db, uid, aid, role, position, branch_id=branch_id,
                    uniform_status=uniform, monthly_salary=agreed_salary,
                    shift=eff_shift,
                    emp_status=kind if kind in ("trial", "learner") else "regular",
                )
                await _mark_user_rehired_tx(db, uid)
                if created:
                    details = f"ariza #{aid} · {kind}"
                    if reaccept:
                        details += " · boshidan qabul"
                    await _hr_event_tx(db, "hired", uid, app.get("full_name"),
                                       branch_id, details, handled_by)
            pid = None
            if kind in ("trial", "learner"):
                cur = await db.execute(
                    """INSERT INTO probations
                       (application_id, user_id, branch_id, full_name, position,
                        start_date, end_date, days, kind, status,
                        shift, agreed_salary, uniform_status, created_by)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (aid, uid, branch_id, app.get("full_name"), position,
                     start_iso, end_iso, days or 15, kind,
                     "awaiting" if defer else "active",
                     eff_shift, agreed_salary, uniform, handled_by),
                )
                pid = cur.lastrowid
            await db.commit()
            return {"pid": pid, "defer": defer, "created": created,
                    "in_list": in_list, "old_pids": old_pids, "app": app,
                    "agreed_salary": agreed_salary, "shift": eff_shift}
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


# ---------------- SINOV MUDDATI: ISHGA KELDI / QAROR (ATOMIK) ----------------
async def confirm_probation_arrival(pid, by_user_id, role):
    """«✅ Ishga keldi» — sinov yozuvi faollashadi va xodim ro'yxatga qo'shiladi
    (rol, profil, kadrlar harakati) BITTA tranzaksiyada.

    Faqat status='awaiting' bo'lsa ishlaydi. Natija: {"prob", "created"} yoki None."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute("SELECT * FROM probations WHERE id=?", (pid,))
            row = await cur.fetchone()
            if not row or row["status"] != "awaiting":
                await db.rollback()
                return None
            p = dict(row)
            uid = p["user_id"]
            await db.execute(
                "UPDATE probations SET status='active', arrived_by=?, "
                "arrived_at=datetime('now','+5 hours') WHERE id=?",
                (by_user_id, pid),
            )
            await _set_user_role_tx(db, uid, role, p.get("branch_id"))
            created = await _upsert_profile_tx(
                db, uid, p.get("application_id"), role, p.get("position"),
                branch_id=p.get("branch_id"),
                uniform_status=p.get("uniform_status") or "unknown",
                monthly_salary=p.get("agreed_salary"), shift=p.get("shift"),
                emp_status=p.get("kind") or "trial",
            )
            await _mark_user_rehired_tx(db, uid)
            if created:
                await _hr_event_tx(
                    db, "hired", uid, p.get("full_name"), p.get("branch_id"),
                    f"ariza #{p.get('application_id')} · {p.get('kind')} · ishga keldi",
                    by_user_id,
                )
            await db.commit()
            return {"prob": p, "created": created}
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


async def mark_probation_no_show(pid, by_user_id):
    """«❌ Kelmadi» — faqat status='awaiting' bo'lsa. Rol nomzodga qaytadi
    (profil hali yaratilmagan). True — shu chaqiruv belgiladi."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute(
                "UPDATE probations SET status='no_show', decided_by=?, "
                "decided_at=datetime('now','+5 hours') WHERE id=? AND status='awaiting'",
                (by_user_id, pid),
            )
            if cur.rowcount <= 0:
                await db.rollback()
                return False
            await db.execute(
                """UPDATE users SET role=?, branch_id=NULL
                   WHERE id=(SELECT user_id FROM probations WHERE id=?)
                     AND NOT EXISTS (SELECT 1 FROM employee_profiles ep
                                     WHERE ep.user_id=users.id)""",
                (ROLE_CANDIDATE, pid),
            )
            await db.commit()
            return True
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


async def probation_make_permanent(pid, by_user_id):
    """Sinov/o'rganish muvaffaqiyatli — xodim DOIMIY bo'ladi: status='passed',
    profil maqomi 'regular'. Faqat active/finished bo'lsa. True/False."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute(
                "UPDATE probations SET status='passed', decided_by=?, "
                "decided_at=datetime('now','+5 hours') "
                "WHERE id=? AND status IN ('active','finished')",
                (by_user_id, pid),
            )
            if cur.rowcount <= 0:
                await db.rollback()
                return False
            await db.execute(
                """UPDATE employee_profiles SET emp_status='regular',
                          updated_at=datetime('now','+5 hours')
                   WHERE user_id=(SELECT user_id FROM probations WHERE id=?)""",
                (pid,),
            )
            await db.commit()
            return True
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


async def probation_extend(pid, new_end_iso, new_days, by_user_id):
    """Muddatni uzaytiradi: yangi tugash sanasi, eslatmalar qaytadan yuboriladi,
    holat yana 'active'. Faqat active/finished bo'lsa. True/False."""
    db = await _conn()
    try:
        await _begin_write(db)
        try:
            cur = await db.execute(
                "UPDATE probations SET status='active', end_date=?, days=?, "
                "hr_3day_sent=0, hr_end_sent=0, decided_by=?, "
                "decided_at=datetime('now','+5 hours') "
                "WHERE id=? AND status IN ('active','finished')",
                (new_end_iso, int(new_days), by_user_id, pid),
            )
            if cur.rowcount <= 0:
                await db.rollback()
                return False
            await db.execute(
                """UPDATE employee_profiles SET emp_status=(
                          SELECT kind FROM probations WHERE id=?),
                          updated_at=datetime('now','+5 hours')
                   WHERE user_id=(SELECT user_id FROM probations WHERE id=?)""",
                (pid, pid),
            )
            await db.commit()
            return True
        except Exception:
            await db.rollback()
            raise
    finally:
        await db.close()


async def count_staff_regs(status=None):
    db = await _conn()
    try:
        if status:
            cur = await db.execute(
                "SELECT COUNT(*) c FROM staff_regs WHERE status=?", (status,)
            )
        else:
            cur = await db.execute("SELECT COUNT(*) c FROM staff_regs")
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


async def count_active_employees(branch_id=None):
    db = await _conn()
    try:
        if branch_id:
            cur = await db.execute(
                "SELECT COUNT(*) c FROM employee_profiles WHERE branch_id=?", (branch_id,)
            )
        else:
            cur = await db.execute("SELECT COUNT(*) c FROM employee_profiles")
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


# ---------------- OYLIK TO'LOVLARI (BUXGALTER) ----------------
async def add_salary_payment(employee_user_id, period, amount, status, note, created_by):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO salary_payments
               (employee_user_id, period, amount, status, note, created_by)
               VALUES (?,?,?,?,?,?)""",
            (employee_user_id, period, amount, status, note, created_by),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def list_salary_payments(employee_user_id, limit=12):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT sp.*, u.full_name AS created_by_name
               FROM salary_payments sp
               LEFT JOIN users u ON u.id=sp.created_by
               WHERE sp.employee_user_id=?
               ORDER BY sp.id DESC LIMIT ?""",
            (employee_user_id, limit),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def latest_salary_payment(employee_user_id, period):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT * FROM salary_payments
               WHERE employee_user_id=? AND period=?
               ORDER BY id DESC LIMIT 1""",
            (employee_user_id, period),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


# ---------------- AVANS (oldindan to'lov) ----------------
async def advance_employee_tg_ids():
    """Avans so'rovi yuboriladigan xodimlar (employee_profiles bor va bloklanmagan)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT DISTINCT u.tg_id
               FROM employee_profiles ep
               JOIN users u ON u.id=ep.user_id
               WHERE u.tg_id IS NOT NULL
                 AND COALESCE(u.blocked, 0) = 0"""
        )
        return [r["tg_id"] for r in await cur.fetchall()]
    finally:
        await db.close()


async def upsert_advance_request(user_id, period, full_name, card_number, status,
                                 amount=None):
    """Xodimning shu oydagi avans so'rovini yaratadi yoki yangilaydi."""
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO advance_requests
                   (user_id, period, full_name, card_number, amount, status)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(user_id, period) DO UPDATE SET
                   full_name=excluded.full_name,
                   card_number=excluded.card_number,
                   amount=excluded.amount,
                   status=excluded.status,
                   updated_at=datetime('now','+5 hours')""",
            (user_id, period, full_name, card_number, amount, status),
        )
        await db.commit()
    finally:
        await db.close()


async def get_advance_request(user_id, period):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM advance_requests WHERE user_id=? AND period=?",
            (user_id, period),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def last_advance_card(user_id):
    """Xodim oxirgi marta avans uchun yuborgan karta raqami (yo'q bo'lsa None)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT card_number FROM advance_requests
               WHERE user_id=? AND card_number IS NOT NULL AND card_number<>''
               ORDER BY updated_at DESC, id DESC LIMIT 1""",
            (user_id,),
        )
        row = await cur.fetchone()
        return row["card_number"] if row else None
    finally:
        await db.close()


async def set_advance_status(user_id, period, status):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE advance_requests
               SET status=?, updated_at=datetime('now','+5 hours')
               WHERE user_id=? AND period=?""",
            (status, user_id, period),
        )
        await db.commit()
    finally:
        await db.close()


async def reset_advance_period(period):
    """Berilgan oy uchun barcha avans javoblarini o'chiradi. O'chirilgan sonni qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "DELETE FROM advance_requests WHERE period=?", (period,)
        )
        await db.commit()
        return cur.rowcount
    finally:
        await db.close()


async def list_advances(period, status="confirmed"):
    """Avans oluvchilar ro'yxati (Excel uchun): ism, karta, filial, lavozim, telefon."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT ar.*, u.tg_id, u.phone,
                      ep.position, ep.role AS emp_role,
                      b.name AS branch_name
               FROM advance_requests ar
               JOIN users u ON u.id=ar.user_id
               LEFT JOIN employee_profiles ep ON ep.user_id=ar.user_id
               LEFT JOIN branches b ON b.id=ep.branch_id
               WHERE ar.period=? AND ar.status=?
               ORDER BY b.name, ar.full_name""",
            (period, status),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def count_advances(period, status="confirmed"):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT COUNT(*) c FROM advance_requests WHERE period=? AND status=?",
            (period, status),
        )
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


# ---------------- DAM OLISH KUNINI ALMASHTIRISH ----------------
async def add_dayoff_request(user_id, branch_id, from_day, to_day, reason):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO dayoff_requests
               (user_id, branch_id, from_day, to_day, reason)
               VALUES (?,?,?,?,?)""",
            (user_id, branch_id, from_day, to_day, reason),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_dayoff_request(rid):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT dr.*, u.tg_id AS user_tg, u.full_name, b.name AS branch_name
               FROM dayoff_requests dr
               JOIN users u ON u.id=dr.user_id
               LEFT JOIN branches b ON b.id=dr.branch_id
               WHERE dr.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_dayoff_requests(status=None, branch_id=None, limit=30):
    db = await _conn()
    try:
        sql = """SELECT dr.*, u.tg_id AS user_tg, u.full_name, b.name AS branch_name
                 FROM dayoff_requests dr
                 JOIN users u ON u.id=dr.user_id
                 LEFT JOIN branches b ON b.id=dr.branch_id
                 WHERE 1=1"""
        params = []
        if status:
            sql += " AND dr.status=?"
            params.append(status)
        if branch_id:
            sql += " AND dr.branch_id=?"
            params.append(branch_id)
        sql += " ORDER BY dr.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def set_dayoff_status(rid, status, handled_by=None):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE dayoff_requests SET status=?, handled_by=? WHERE id=?",
            (status, handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- SINOV MUDDATI (PROBATION) ----------------
async def add_probation(data):
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT INTO probations
               (application_id, user_id, branch_id, full_name, position,
                start_date, end_date, days, kind, status,
                shift, agreed_salary, uniform_status, created_by)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                data.get("application_id"),
                data.get("user_id"),
                data.get("branch_id"),
                data.get("full_name"),
                data.get("position"),
                data.get("start_date"),
                data.get("end_date"),
                data.get("days", 15),
                data.get("kind", "trial"),
                data.get("status", "active"),
                data.get("shift"),
                data.get("agreed_salary"),
                data.get("uniform_status"),
                data.get("created_by"),
            ),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


_PROBATION_SELECT = """SELECT p.*, b.name AS branch_name, u.tg_id AS employee_tg,
                   cu.full_name AS created_by_name,
                   au.full_name AS arrived_by_name,
                   du.full_name AS decided_by_name,
                   EXISTS (SELECT 1 FROM employee_profiles ep
                           WHERE ep.user_id=p.user_id) AS has_profile
            FROM probations p
            LEFT JOIN branches b ON b.id=p.branch_id
            LEFT JOIN users u ON u.id=p.user_id
            LEFT JOIN users cu ON cu.id=p.created_by
            LEFT JOIN users au ON au.id=p.arrived_by
            LEFT JOIN users du ON du.id=p.decided_by"""


async def get_probation(pid):
    db = await _conn()
    try:
        cur = await db.execute(_PROBATION_SELECT + " WHERE p.id=?", (pid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_probations(status=None, limit=30, kind=None, statuses=None,
                          newest_first=False, branch_id=None):
    """Sinov/o'rganish yozuvlari. `newest_first=True` — eng oxirgi tugaganlari
    birinchi (aks holda eng yaqin tugaydiganlari birinchi). `branch_id` — faqat
    shu filial (Python'da filtrlash o'rniga SQL da)."""
    db = await _conn()
    try:
        sql = _PROBATION_SELECT + " WHERE 1=1"
        params = []
        if branch_id:
            sql += " AND p.branch_id=?"
            params.append(branch_id)
        if status:
            sql += " AND p.status=?"
            params.append(status)
        if statuses:
            sql += f" AND p.status IN ({','.join('?' for _ in statuses)})"
            params += list(statuses)
        if kind:
            sql += " AND p.kind=?"
            params.append(kind)
        if newest_first:
            sql += " ORDER BY COALESCE(p.decided_at, p.end_date) DESC, p.id DESC"
        else:
            sql += " ORDER BY p.end_date ASC, p.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_active_probations(kind=None):
    return await list_probations(status="active", limit=500, kind=kind)


async def mark_probation_flag(pid, flag):
    allowed = {"manager_notified", "hr_3day_sent", "hr_end_sent"}
    if flag not in allowed:
        raise ValueError("Ruxsat etilmagan bayroq")
    db = await _conn()
    try:
        await db.execute(f"UPDATE probations SET {flag}=1 WHERE id=?", (pid,))
        await db.commit()
    finally:
        await db.close()


async def set_probation_status_if(pid, new_status, expected_status):
    """Holatni faqat kutilgan holatdan (expected) yangi holatga o'tkazadi.

    True qaytadi — agar shu chaqiruvda haqiqatan o'zgargan bo'lsa (atomik:
    ikki rahbar bir vaqtda bosganda faqat bittasi True oladi)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE probations SET status=? WHERE id=? AND status=?",
            (new_status, pid, expected_status),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def list_user_requests(user_id, limit=5):
    """Xodimning oxirgi so'rovlari holati (Mini App «Mening so'rovlarim»):
    ish vaqti, maosh, filial ko'chirish, dam olish kuni — bitta ulanishda."""
    db = await _conn()
    try:
        out = {}
        queries = {
            "work_hours": "SELECT id, requested_hours AS what, status, reject_reason, "
                          "created_at FROM work_hour_requests WHERE user_id=?",
            "raise": "SELECT id, requested_amount AS what, offered_amount, last_offer_by, "
                     "final_amount, status, reject_reason, created_at "
                     "FROM salary_raise_requests WHERE user_id=?",
            "transfer": "SELECT t.id, b.name AS what, t.status, t.created_at "
                        "FROM branch_transfer_requests t "
                        "LEFT JOIN branches b ON b.id=t.to_branch_id WHERE t.user_id=?",
            "dayoff": "SELECT id, from_day || ' → ' || to_day AS what, status, created_at "
                      "FROM dayoff_requests WHERE user_id=?",
        }
        for key, sql in queries.items():
            # 1-ustun har doim so'rov id si (JOIN da «id» noaniq bo'lmasin)
            cur = await db.execute(sql + f" ORDER BY 1 DESC LIMIT {int(limit)}", (user_id,))
            out[key] = [dict(r) for r in await cur.fetchall()]
        return out
    finally:
        await db.close()


async def branch_dashboard_counts(branch_id):
    """Rahbar paneli raqamlari — bitta ulanishda, ro'yxatlarni yuklamasdan."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT
                 (SELECT COUNT(*) FROM employee_profiles WHERE branch_id=?) AS employees,
                 (SELECT COUNT(*) FROM dayoff_requests
                   WHERE branch_id=? AND status='new') AS dayoff_requests,
                 (SELECT COUNT(*) FROM probations
                   WHERE branch_id=? AND status='awaiting') AS probations""",
            (branch_id, branch_id, branch_id),
        )
        return dict(await cur.fetchone())
    finally:
        await db.close()


async def set_probation_status(pid, status):
    db = await _conn()
    try:
        await db.execute("UPDATE probations SET status=? WHERE id=?", (status, pid))
        await db.commit()
    finally:
        await db.close()


async def branch_manager_tg_ids(branch_id):
    """Filial rahbarlarining tg_id lari (users.branch_id yoki profil bo'yicha).
    Filialga biriktirilgan ADMIN ham shu filial rahbari hisoblanadi (admin +
    «🏢 Filial rahbari panel») — kunlik dam olish so'rovi va boshqa rahbar
    xabarlari unga ham boradi (avval faqat role=manager ga borardi)."""
    if not branch_id:
        return []
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT DISTINCT u.tg_id
               FROM users u
               LEFT JOIN employee_profiles ep ON ep.user_id=u.id
               WHERE u.role IN (?,?) AND u.tg_id IS NOT NULL
                 AND (u.branch_id=? OR ep.branch_id=?)""",
            (ROLE_MANAGER, ROLE_ADMIN, branch_id, branch_id),
        )
        return [r["tg_id"] for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- KADRLAR HARAKATI (IT paneli hisoboti) ----------------
async def add_hr_event(event_type, user_id=None, full_name=None, old_value=None,
                       new_value=None, branch_id=None, details=None, created_by=None):
    """Kadrlar harakati voqeasini yozadi (hired / left / transferred / name_changed)."""
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO hr_events
               (event_type, user_id, full_name, old_value, new_value,
                branch_id, details, created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (event_type, user_id, full_name, old_value, new_value,
             branch_id, details, created_by),
        )
        await db.commit()
    finally:
        await db.close()


async def hr_event_counts(start_iso, end_iso=None):
    """Berilgan davr ichida har bir voqea turi sonini qaytaradi.
    start_iso <= created_at < end_iso (end_iso berilmasa — hozirgacha)."""
    db = await _conn()
    try:
        sql = ("SELECT event_type, COUNT(*) c FROM hr_events "
               "WHERE created_at >= ?")
        params = [start_iso]
        if end_iso:
            sql += " AND created_at < ?"
            params.append(end_iso)
        sql += " GROUP BY event_type"
        cur = await db.execute(sql, params)
        rows = await cur.fetchall()
        result = {"hired": 0, "left": 0, "transferred": 0, "name_changed": 0}
        for r in rows:
            result[r["event_type"]] = r["c"]
        return result
    finally:
        await db.close()


async def list_hr_events(event_type, start_iso, end_iso=None, limit=50):
    """Davr ichidagi ma'lum turdagi voqealar ro'yxati (yangidan eskiga)."""
    db = await _conn()
    try:
        sql = ("SELECT * FROM hr_events WHERE event_type=? AND created_at >= ?")
        params = [event_type, start_iso]
        if end_iso:
            sql += " AND created_at < ?"
            params.append(end_iso)
        sql += f" ORDER BY id DESC LIMIT {int(limit)}"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- 🖥 IT: ISHGA OLINDI / BO'SHATILDI — ✅ BAJARILDI RO'YXATI ----------------
# Yangi xodim ishga olinsa IT uni turli dasturlarga kiritadi, bo'shatilsa —
# kirishlarini yopadi. Bajargach ✅ belgilaydi (moliyadagi «ijro etildi» kabi).
IT_EVENT_TYPES = ("hired", "left")
_IT_TYPES_SQL = "('hired','left')"

_IT_EVENT_SELECT = f"""
    SELECT e.id, e.event_type, e.user_id, e.full_name, e.branch_id, e.details,
           e.created_at, e.it_done, e.it_done_at, e.it_done_by,
           COALESCE(b.name, d.branch_name) AS branch_name,
           COALESCE(ep.position, d.position) AS position,
           COALESCE(u.phone, d.phone) AS phone,
           dn.full_name AS done_by_name, cb.full_name AS created_by_name
    FROM hr_events e
    LEFT JOIN branches b ON b.id=e.branch_id
    LEFT JOIN users u ON u.id=e.user_id
    LEFT JOIN employee_profiles ep ON ep.user_id=e.user_id
    LEFT JOIN dismissed_employees d
           ON d.id=(SELECT MAX(id) FROM dismissed_employees WHERE user_id=e.user_id)
    LEFT JOIN users dn ON dn.id=e.it_done_by
    LEFT JOIN users cb ON cb.id=e.created_by
    WHERE e.event_type IN {_IT_TYPES_SQL}"""


async def list_it_events(status="pending", limit=30, offset=0):
    """status: pending (✅ qo'yilmagan) / done / all — yangidan eskiga."""
    sql = _IT_EVENT_SELECT
    if status == "pending":
        sql += " AND e.it_done=0"
    elif status == "done":
        sql += " AND e.it_done=1"
    sql += " ORDER BY e.id DESC LIMIT ? OFFSET ?"
    db = await _conn()
    try:
        cur = await db.execute(sql, (int(limit), int(offset)))
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def get_it_event(eid):
    db = await _conn()
    try:
        cur = await db.execute(_IT_EVENT_SELECT + " AND e.id=?", (eid,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def it_event_counts():
    """{"pending": .., "done": .., "pending_hired": .., "pending_left": ..}"""
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT SUM(CASE WHEN it_done=0 THEN 1 ELSE 0 END) AS pending,
                       SUM(CASE WHEN it_done=1 THEN 1 ELSE 0 END) AS done,
                       SUM(CASE WHEN it_done=0 AND event_type='hired' THEN 1 ELSE 0 END)
                           AS pending_hired,
                       SUM(CASE WHEN it_done=0 AND event_type='left' THEN 1 ELSE 0 END)
                           AS pending_left
                FROM hr_events WHERE event_type IN {_IT_TYPES_SQL}""")
        row = dict(await cur.fetchone())
        return {k: int(v or 0) for k, v in row.items()}
    finally:
        await db.close()


async def set_it_event_done(eid, done, by_user_id=None):
    """✅ belgisini qo'yadi (done=True) yoki olib tashlaydi. Atomik: holat
    allaqachon shunday bo'lsa (boshqa IT xodim bosib ulgurgan) — False."""
    db = await _conn()
    try:
        if done:
            cur = await db.execute(
                f"""UPDATE hr_events SET it_done=1, it_done_by=?,
                       it_done_at=datetime('now','+5 hours')
                    WHERE id=? AND it_done=0 AND event_type IN {_IT_TYPES_SQL}""",
                (by_user_id, eid))
        else:
            cur = await db.execute(
                f"""UPDATE hr_events SET it_done=0, it_done_by=NULL, it_done_at=NULL
                    WHERE id=? AND it_done=1 AND event_type IN {_IT_TYPES_SQL}""",
                (eid,))
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def claim_unnotified_it_events(limit=20):
    """IT ga hali xabar qilinmagan yangi voqealar — olingan zahoti «xabar qilindi»
    deb belgilanadi (ikki marta yuborilmasin)."""
    db = await _conn()
    try:
        await _begin_write(db)
        cur = await db.execute(
            f"""SELECT id FROM hr_events WHERE it_notified=0 AND it_done=0
                AND event_type IN {_IT_TYPES_SQL} ORDER BY id LIMIT ?""", (int(limit),))
        ids = [r["id"] for r in await cur.fetchall()]
        if ids:
            await db.execute(
                f"UPDATE hr_events SET it_notified=1 WHERE id IN ({','.join('?' * len(ids))})",
                ids)
        # Ro'yxatga kirmaydigan turlar (transferred...) uchun bayroq kerak emas
        await db.execute(
            f"UPDATE hr_events SET it_notified=1 WHERE it_notified=0 "
            f"AND event_type NOT IN {_IT_TYPES_SQL}")
        await db.commit()
    finally:
        await db.close()
    return [e for e in [await get_it_event(i) for i in ids] if e]


# ---------------- ⚙️ XODIM SOZLAMASI: ESLATMALAR ----------------
REMINDER_KINDS = {"verifix": "remind_verifix", "work": "remind_work"}


async def get_reminder_prefs(tg_id):
    """{"verifix": True/False, "work": True/False} — standart: ikkalasi yoqilgan."""
    u = await get_user(tg_id) or {}
    return {k: u.get(col) is None or bool(u.get(col)) for k, col in REMINDER_KINDS.items()}


async def set_reminder_pref(tg_id, kind, on):
    col = REMINDER_KINDS[kind]   # noma'lum tur — KeyError (faqat ichki chaqiruv)
    db = await _conn()
    try:
        await db.execute(f"UPDATE users SET {col}=? WHERE tg_id=?", (1 if on else 0, tg_id))
        await db.commit()
    finally:
        await db.close()
    return await get_reminder_prefs(tg_id)


async def reminder_opt_outs():
    """Eslatmani o'chirgan foydalanuvchilar: {tg_id: {"verifix": bool, "work": bool}}."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT tg_id, remind_verifix, remind_work FROM users "
            "WHERE remind_verifix=0 OR remind_work=0")
        return {r["tg_id"]: {"verifix": bool(r["remind_verifix"]), "work": bool(r["remind_work"])}
                for r in await cur.fetchall()}
    finally:
        await db.close()


async def count_active_probations(kind=None):
    db = await _conn()
    try:
        sql = "SELECT COUNT(*) c FROM probations WHERE status='active'"
        params = []
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        cur = await db.execute(sql, params)
        return (await cur.fetchone())["c"]
    finally:
        await db.close()


# ---------------- OYLIK KELISHUVI (nomzod ⇄ HR) ----------------
async def set_salary_offer(aid, amount, offer_by):
    """Arizaga oylik taklifini yozadi (pending). offer_by: 'hr' yoki 'candidate'."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE applications SET offered_salary=?, salary_offer_by=?, "
            "salary_status='pending' WHERE id=?",
            (amount, offer_by, aid),
        )
        await db.commit()
    finally:
        await db.close()


async def agree_salary(aid):
    """Joriy taklifni kelishilgan deb belgilaydi va kelishilgan summani qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT offered_salary FROM applications WHERE id=?", (aid,)
        )
        row = await cur.fetchone()
        amount = row["offered_salary"] if row else None
        await db.execute(
            "UPDATE applications SET salary_status='agreed' WHERE id=?", (aid,)
        )
        await db.commit()
        return amount
    finally:
        await db.close()


async def agree_salary_if(aid):
    """HR nomzod taklif qilgan summaga rozi bo'ladi — faqat navbat HR da bo'lsa
    (pending + taklif nomzoddan). Atomik: ikki marta bosilsa ham bir marta.
    Kelishilgan summa yoki None."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE applications SET salary_status='agreed' WHERE id=? "
            "AND salary_status='pending' AND salary_offer_by='candidate'",
            (aid,),
        )
        if cur.rowcount <= 0:
            await db.rollback()
            return None
        cur = await db.execute("SELECT offered_salary FROM applications WHERE id=?", (aid,))
        row = await cur.fetchone()
        await db.commit()
        return row["offered_salary"] if row else None
    finally:
        await db.close()


async def agree_salary_by_candidate_if(aid):
    """Nomzod HR taklif qilgan summaga rozi bo'ladi — faqat navbat nomzodda bo'lsa
    (pending + taklif HR dan). Atomik: bot va ilovada bir vaqtda bosilsa ham bir marta.
    Kelishilgan summa yoki None."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE applications SET salary_status='agreed' WHERE id=? "
            "AND salary_status='pending' AND COALESCE(salary_offer_by,'hr')='hr'",
            (aid,),
        )
        if cur.rowcount <= 0:
            await db.rollback()
            return None
        cur = await db.execute("SELECT offered_salary FROM applications WHERE id=?", (aid,))
        row = await cur.fetchone()
        await db.commit()
        return row["offered_salary"] if row else None
    finally:
        await db.close()


async def counter_salary_by_candidate_if(aid, amount):
    """Nomzodning qarshi taklifi — faqat navbat nomzodda bo'lsa. True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE applications SET offered_salary=?, salary_offer_by='candidate', "
            "salary_status='pending' WHERE id=? AND salary_status='pending' "
            "AND COALESCE(salary_offer_by,'hr')='hr'",
            (amount, aid),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def candidate_pending_counts(user_id):
    """Nomzod javobini kutayotganlar: suhbat taklifi (javobsiz) va HR oylik taklifi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT COUNT(*) FROM interviews i JOIN applications a ON a.id=i.application_id
               WHERE a.user_id=? AND i.status='pending' AND i.attendance IS NULL
                 AND a.status NOT IN ('accepted','rejected')
                 AND i.id=(SELECT MAX(id) FROM interviews WHERE application_id=a.id)""",
            (user_id,))
        interviews = (await cur.fetchone())[0]
        cur = await db.execute(
            "SELECT COUNT(*) FROM applications WHERE user_id=? AND salary_status='pending' "
            "AND COALESCE(salary_offer_by,'hr')='hr'", (user_id,))
        salary = (await cur.fetchone())[0]
        return {"interviews": interviews or 0, "salary": salary or 0}
    finally:
        await db.close()


async def respond_interview_if(iid, status):
    """Nomzod javobi (confirmed / reschedule). Fikrini o'zgartirishi mumkin (avval
    «boshqa vaqt», keyin «kelaman»), lekin bir xil javob ikki marta yozilmaydi va suhbat
    o'tgach (keldi/kelmadi belgilangach) o'zgarmaydi. Atomik. True/False."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE interviews SET status=? WHERE id=? AND COALESCE(status,'pending')<>? "
            "AND attendance IS NULL",
            (status, iid, status),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


# ---------------- MAOSH OSHIRISH SO'ROVI (xodim ⇄ HR) ----------------
async def get_pending_raise_for_user(user_id):
    """Xodimning hali yopilmagan (pending) maosh so'rovini qaytaradi (bo'lmasa None)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM salary_raise_requests "
            "WHERE user_id=? AND status='pending' ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def add_raise_request(user_id, branch_id, position, current_salary, requested_amount):
    """Yangi maosh oshirish so'rovini yaratadi (xodim taklifi). id qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO salary_raise_requests "
            "(user_id, branch_id, position, current_salary, requested_amount, "
            " last_offer_by, status) VALUES (?,?,?,?,?, 'employee', 'pending')",
            (user_id, branch_id, position, current_salary, requested_amount),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_raise_request(rid):
    """So'rovni xodim tg_id, ism va filial nomi bilan birga qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.tg_id AS user_tg, u.full_name, b.name AS branch_name
               FROM salary_raise_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches b ON b.id=r.branch_id
               WHERE r.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_raise_offer(rid, amount, offer_by):
    """So'rovga yangi taklif yozadi. offer_by: 'employee' yoki 'hr'.

    ATOMIK: faqat hali ochiq (pending) so'rovga yoziladi — boshqa HR allaqachon
    tasdiqlagan/rad etgan so'rov qayta ochilib qolmasin. Yozilgan bo'lsa True."""
    db = await _conn()
    try:
        if offer_by == "hr":
            cur = await db.execute(
                "UPDATE salary_raise_requests SET offered_amount=?, last_offer_by='hr', "
                "updated_at=datetime('now','+5 hours') WHERE id=? AND status='pending'",
                (amount, rid),
            )
        else:
            cur = await db.execute(
                "UPDATE salary_raise_requests SET requested_amount=?, "
                "last_offer_by='employee', "
                "updated_at=datetime('now','+5 hours') WHERE id=? AND status='pending'",
                (amount, rid),
            )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def agree_raise(rid, final_amount, handled_by=None):
    """So'rovni kelishilgan deb belgilaydi va yakuniy summani yozadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE salary_raise_requests SET status='agreed', final_amount=?, "
            "handled_by=COALESCE(?, handled_by), updated_at=datetime('now','+5 hours') "
            "WHERE id=?",
            (final_amount, handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


async def accept_raise_offer(rid, user_id):
    """Xodim HR taklifini qabul qiladi — ATOMIK: faqat so'rov hali ochiq va oxirgi
    taklif HR niki bo'lsa. Yakuniy summa = offered_amount. Qabul qilinsa summani,
    aks holda None qaytaradi (HR allaqachon yopgan yoki xodim qarshi taklif bergan)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "UPDATE salary_raise_requests SET status='agreed', final_amount=offered_amount, "
            "updated_at=datetime('now','+5 hours') "
            "WHERE id=? AND user_id=? AND status='pending' AND last_offer_by='hr' "
            "AND offered_amount IS NOT NULL",
            (rid, user_id),
        )
        await db.commit()
        if cur.rowcount <= 0:
            return None
        cur = await db.execute(
            "SELECT final_amount FROM salary_raise_requests WHERE id=?", (rid,))
        row = await cur.fetchone()
        return row[0] if row else None
    finally:
        await db.close()


async def reject_raise(rid, reason, handled_by=None):
    """So'rovni rad etadi va sababini yozadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE salary_raise_requests SET status='rejected', reject_reason=?, "
            "handled_by=COALESCE(?, handled_by), updated_at=datetime('now','+5 hours') "
            "WHERE id=?",
            (reason, handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


async def list_pending_raise_requests(limit=30):
    """HR paneli uchun ochiq (pending) maosh so'rovlari ro'yxati."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.full_name, b.name AS branch_name
               FROM salary_raise_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches b ON b.id=r.branch_id
               WHERE r.status='pending'
               ORDER BY r.id DESC LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ---------------- ISH VAQTINI O'ZGARTIRISH SO'ROVI (xodim → HR) ----------------
async def update_work_hours(user_id, work_hours):
    """Xodim profilidagi ish vaqtini yangilaydi (davomat shu vaqtdan hisoblanadi)."""
    db = await _conn()
    try:
        await db.execute(
            """UPDATE employee_profiles
               SET work_hours=?, updated_at=datetime('now','+5 hours')
               WHERE user_id=?""",
            (work_hours, user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def remap_work_hours(remap):
    """Smenalar tahriridan keyin xodimlar ish vaqtini yangilaydi.

    `remap(work_hours, shift)` yangi qiymat yoki None qaytaradi. Xodim profillari
    va hali ko'rib chiqilmagan ro'yxat so'rovlari (staff_regs, status='new')
    yangilanadi. Ish vaqti o'zgargan xodimlar soni qaytadi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT user_id, work_hours, shift FROM employee_profiles "
            "WHERE COALESCE(work_hours, '') <> ''")
        profiles = []
        for r in await cur.fetchall():
            new = remap(r["work_hours"], r["shift"])
            if new:
                profiles.append((new, r["user_id"]))
        cur = await db.execute(
            "SELECT id, work_hours FROM staff_regs "
            "WHERE status='new' AND COALESCE(work_hours, '') <> ''")
        regs = []
        for r in await cur.fetchall():
            new = remap(r["work_hours"], None)
            if new:
                regs.append((new, r["id"]))
        if profiles:
            await db.executemany(
                "UPDATE employee_profiles SET work_hours=?, "
                "updated_at=datetime('now','+5 hours') WHERE user_id=?", profiles)
        if regs:
            await db.executemany("UPDATE staff_regs SET work_hours=? WHERE id=?", regs)
        await db.commit()
        return len(profiles)
    finally:
        await db.close()


async def get_pending_work_hour_for_user(user_id):
    """Xodimning hali javob berilmagan ish vaqti so'rovi (bo'lmasa None)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM work_hour_requests "
            "WHERE user_id=? AND status='pending' ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def add_work_hour_request(user_id, branch_id, position, current_hours,
                                requested_hours):
    """Yangi ish vaqti o'zgartirish so'rovini yaratadi. id qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO work_hour_requests "
            "(user_id, branch_id, position, current_hours, requested_hours, status) "
            "VALUES (?,?,?,?,?, 'pending')",
            (user_id, branch_id, position, current_hours, requested_hours),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_work_hour_request(rid):
    """So'rovni xodim tg_id, ism va filial nomi bilan birga qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.tg_id AS user_tg, u.full_name, b.name AS branch_name
               FROM work_hour_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches b ON b.id=r.branch_id
               WHERE r.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_pending_work_hour_requests(limit=30):
    """HR paneli uchun ochiq ish vaqti so'rovlari ro'yxati."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.full_name, b.name AS branch_name
               FROM work_hour_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches b ON b.id=r.branch_id
               WHERE r.status='pending'
               ORDER BY r.id DESC LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def close_work_hour_request(rid, status, reason=None, handled_by=None):
    """So'rovni yopadi (approved/rejected) va sababini yozadi."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE work_hour_requests SET status=?, reject_reason=COALESCE(?, reject_reason), "
            "handled_by=COALESCE(?, handled_by), updated_at=datetime('now','+5 hours') "
            "WHERE id=?",
            (status, reason, handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


# ---------------- BOSHQA FILIALGA O'TISH SO'ROVI (xodim ⇄ HR) ----------------
async def get_pending_transfer_for_user(user_id):
    """Xodimning hali javob berilmagan filial o'zgartirish so'rovi (bo'lmasa None)."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM branch_transfer_requests "
            "WHERE user_id=? AND status='pending' ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def add_branch_transfer_request(user_id, from_branch_id, to_branch_id, position):
    """Yangi filial o'zgartirish so'rovini yaratadi. id qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "INSERT INTO branch_transfer_requests "
            "(user_id, from_branch_id, to_branch_id, position, status) "
            "VALUES (?,?,?,?, 'pending')",
            (user_id, from_branch_id, to_branch_id, position),
        )
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def get_branch_transfer_request(rid):
    """So'rovni xodim tg_id, ism, telefon va ikkala filial nomi bilan qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.tg_id AS user_tg, u.full_name, u.phone,
                      bf.name AS from_branch_name, bt.name AS to_branch_name,
                      h.tg_id AS handler_tg
               FROM branch_transfer_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches bf ON bf.id=r.from_branch_id
               LEFT JOIN branches bt ON bt.id=r.to_branch_id
               LEFT JOIN users h ON h.id=r.handled_by
               WHERE r.id=?""",
            (rid,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_pending_branch_transfer_requests(limit=30):
    """HR paneli uchun ochiq filial o'zgartirish so'rovlari ro'yxati."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT r.*, u.full_name,
                      bf.name AS from_branch_name, bt.name AS to_branch_name
               FROM branch_transfer_requests r
               JOIN users u ON u.id=r.user_id
               LEFT JOIN branches bf ON bf.id=r.from_branch_id
               LEFT JOIN branches bt ON bt.id=r.to_branch_id
               WHERE r.status='pending'
               ORDER BY r.id DESC LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def set_transfer_handler(rid, handled_by):
    """So'rov bilan yozishayotgan HR ni belgilaydi — xodimning javobi shu HR ga
    boradi. Status o'zgarmaydi (so'rov ochiqligicha qoladi)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE branch_transfer_requests SET handled_by=?, "
            "updated_at=datetime('now','+5 hours') WHERE id=?",
            (handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


async def close_branch_transfer_request(rid, status, handled_by=None):
    """So'rovni yopadi (approved / rejected)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE branch_transfer_requests SET status=?, "
            "handled_by=COALESCE(?, handled_by), "
            "updated_at=datetime('now','+5 hours') WHERE id=?",
            (status, handled_by, rid),
        )
        await db.commit()
    finally:
        await db.close()


async def rename_user(user_id, new_name):
    """Xodim ism-familiyasini o'zgartiradi. Eski ismni qaytaradi.
    users.full_name asosiy manba; aktiv sinov yozuvidagi nusxa ham yangilanadi."""
    db = await _conn()
    try:
        cur = await db.execute("SELECT full_name FROM users WHERE id=?", (user_id,))
        row = await cur.fetchone()
        old_name = row["full_name"] if row else None
        await db.execute(
            "UPDATE users SET full_name=? WHERE id=?", (new_name, user_id)
        )
        await db.execute(
            "UPDATE probations SET full_name=? WHERE user_id=? AND status='active'",
            (new_name, user_id),
        )
        await db.commit()
        return old_name
    finally:
        await db.close()


async def set_employee_branch(user_id, branch_id):
    """Xodimni boshqa filialga ko'chiradi (users va profil). Eski filialni qaytaradi."""
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT branch_id FROM employee_profiles WHERE user_id=?", (user_id,)
        )
        row = await cur.fetchone()
        old_branch = row["branch_id"] if row else None
        await db.execute(
            "UPDATE users SET branch_id=? WHERE id=?", (branch_id, user_id)
        )
        await db.execute(
            "UPDATE employee_profiles SET branch_id=?, updated_at=datetime('now','+5 hours') "
            "WHERE user_id=?",
            (branch_id, user_id),
        )
        await db.commit()
        return old_branch
    finally:
        await db.close()


# ==================== VAKANSIYA (kanal / yakunlash) ====================
async def set_vacancy_channel(vid, chat_id, message_id):
    db = await _conn()
    try:
        await db.execute(
            "UPDATE vacancies SET channel_chat_id=?, channel_message_id=? WHERE id=?",
            (str(chat_id), message_id, vid),
        )
        await db.commit()
    finally:
        await db.close()


async def mark_vacancy_filled(vid):
    """Vakansiyani yakunlaydi: hodimlar soni to'ldi (filled=1, faol emas)."""
    db = await _conn()
    try:
        await db.execute(
            "UPDATE vacancies SET filled=1, is_active=0 WHERE id=?", (vid,)
        )
        await db.commit()
    finally:
        await db.close()


async def list_vacancies_by_creator(created_by, limit=30):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT v.*, b.name AS branch_name
               FROM vacancies v LEFT JOIN branches b ON b.id=v.branch_id
               WHERE v.created_by=?
               ORDER BY v.id DESC LIMIT ?""",
            (created_by, limit),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def list_vacancies_by_manager_request_creator(manager_user_id, limit=30):
    """Rahbar so'rovi asosida ochilgan vakansiyalar (rahbar o'z so'rovlaridan)."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT v.*, b.name AS branch_name
               FROM vacancies v
               JOIN manager_requests mr ON mr.id=v.manager_request_id
               LEFT JOIN branches b ON b.id=v.branch_id
               WHERE mr.manager_user_id=?
               ORDER BY v.id DESC LIMIT ?""",
            (manager_user_id, limit),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


# ==================== KUNLIK DAM OLISH REJASI ====================
async def create_dayoff_plan(branch_id, plan_date, weekday):
    """Filial+sana uchun reja yaratadi. Mavjud bo'lsa None qaytaradi."""
    db = await _conn()
    try:
        try:
            cur = await db.execute(
                """INSERT INTO dayoff_plans (branch_id, plan_date, weekday)
                   VALUES (?,?,?)""",
                (branch_id, plan_date, weekday),
            )
            await db.commit()
            return cur.lastrowid
        except aiosqlite.IntegrityError:
            return None
    finally:
        await db.close()


async def add_dayoff_plan_item(plan_id, user_id, full_name, position, day_status="off"):
    db = await _conn()
    try:
        await db.execute(
            """INSERT INTO dayoff_plan_items
               (plan_id, user_id, full_name, position, day_status)
               VALUES (?,?,?,?,?)""",
            (plan_id, user_id, full_name, position, day_status),
        )
        await db.commit()
    finally:
        await db.close()


async def get_dayoff_plan(plan_id):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT dp.*, b.name AS branch_name,
                      COALESCE(b.dayoff_report_exclude,0) AS report_exclude
               FROM dayoff_plans dp LEFT JOIN branches b ON b.id=dp.branch_id
               WHERE dp.id=?""",
            (plan_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def get_dayoff_plan_by_branch_date(branch_id, plan_date):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM dayoff_plans WHERE branch_id=? AND plan_date=?",
            (branch_id, plan_date),
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def list_dayoff_plan_items(plan_id):
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT dpi.*, ep.rest_day
               FROM dayoff_plan_items dpi
               LEFT JOIN employee_profiles ep ON ep.user_id=dpi.user_id
               WHERE dpi.plan_id=?
               ORDER BY dpi.full_name""",
            (plan_id,),
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def toggle_dayoff_plan_item(item_id):
    """Holatni almashtiradi va rejani atomik ravishda qayta tasdiqqa qo'yadi."""
    db = await _conn()
    try:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT plan_id, day_status FROM dayoff_plan_items WHERE id=?", (item_id,)
        )
        row = await cur.fetchone()
        if not row:
            await db.rollback()
            return None
        new_status = "work" if row["day_status"] == "off" else "off"
        await db.execute(
            "UPDATE dayoff_plan_items SET day_status=? WHERE id=?",
            (new_status, item_id),
        )
        await db.execute(
            """UPDATE dayoff_plans
               SET status='pending', confirmed_by=NULL, confirmed_at=NULL
               WHERE id=?""",
            (row["plan_id"],),
        )
        await db.commit()
        return new_status
    finally:
        await db.close()


async def get_dayoff_plan_item(item_id):
    db = await _conn()
    try:
        cur = await db.execute(
            "SELECT * FROM dayoff_plan_items WHERE id=?", (item_id,)
        )
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def set_dayoff_plan_status(plan_id, status, confirmed_by=None):
    db = await _conn()
    try:
        await db.execute(
            """UPDATE dayoff_plans
               SET status=?, confirmed_by=?,
                   confirmed_at=datetime('now','+5 hours')
               WHERE id=?""",
            (status, confirmed_by, plan_id),
        )
        await db.commit()
    finally:
        await db.close()


async def list_dayoff_plans_for_date(plan_date, status=None, in_report=False):
    """Sana bo'yicha filial rejalari.

    in_report=True — faqat «tasdiqladi / tasdiqlamadi» hisobotiga kiradigan
    filiallar (Bosh ofis, sklad kabi `dayoff_report_exclude=1` lar chiqariladi)."""
    db = await _conn()
    try:
        sql = """SELECT dp.*, b.name AS branch_name,
                        COALESCE(b.dayoff_report_exclude,0) AS report_exclude
                 FROM dayoff_plans dp LEFT JOIN branches b ON b.id=dp.branch_id
                 WHERE dp.plan_date=?"""
        params = [plan_date]
        if status:
            sql += " AND dp.status=?"
            params.append(status)
        if in_report:
            sql += " AND COALESCE(b.dayoff_report_exclude,0)=0"
        sql += " ORDER BY b.name"
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def count_dayoff_off_items(plan_id):
    """Rejada 'off' (dam oladigan) va 'work' (keladigan) itemlar soni."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT
                 SUM(CASE WHEN day_status='off' THEN 1 ELSE 0 END) AS off_cnt,
                 SUM(CASE WHEN day_status='work' THEN 1 ELSE 0 END) AS work_cnt,
                 COUNT(*) AS total
               FROM dayoff_plan_items WHERE plan_id=?""",
            (plan_id,),
        )
        row = await cur.fetchone()
        return dict(row) if row else {"off_cnt": 0, "work_cnt": 0, "total": 0}
    finally:
        await db.close()


# ---------------- DIREKTOR / MOLIYA EXCEL HISOBOTLARI ----------------
# `since` — 'YYYY-MM-DD' (davr boshi). created_at matn ko'rinishida
# ('YYYY-MM-DD HH:MM:SS') saqlangani uchun satr taqqoslash to'g'ri ishlaydi.
async def _report_rows(sql, params):
    db = await _conn()
    try:
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def report_hired(since, until="9999-12-31"):
    """Davr ichida ishga olinganlar (hr_events 'hired'), joriy profil yoki
    — keyin ketgan bo'lsa — ishdan bo'shaganlar arxividagi ma'lumot bilan."""
    return await _report_rows(
        """SELECT e.id, e.user_id, e.created_at,
                  COALESCE(u.full_name, e.full_name) AS full_name, u.phone,
                  COALESCE(ep.position, d.position) AS position,
                  COALESCE(ep.role, d.role, u.role) AS emp_role,
                  COALESCE(ep.monthly_salary, d.monthly_salary) AS monthly_salary,
                  ep.emp_status, ep.shift,
                  COALESCE(b.name, d.branch_name) AS branch_name,
                  cb.full_name AS created_by_name,
                  CASE WHEN ep.id IS NULL THEN 1 ELSE 0 END AS has_left
           FROM hr_events e
           LEFT JOIN users u ON u.id=e.user_id
           LEFT JOIN employee_profiles ep ON ep.user_id=e.user_id
           LEFT JOIN dismissed_employees d ON d.id=(
               SELECT MAX(id) FROM dismissed_employees WHERE user_id=e.user_id)
           LEFT JOIN branches b ON b.id=COALESCE(e.branch_id, ep.branch_id)
           LEFT JOIN users cb ON cb.id=e.created_by
           WHERE e.event_type='hired' AND e.created_at>=? AND e.created_at<?
           ORDER BY e.created_at DESC""",
        (since, until),
    )


async def report_dismissed(since, until="9999-12-31"):
    """Davr ichida ishdan bo'shatilganlar (dismissed_employees arxivi)."""
    return await _report_rows(
        """SELECT d.*, cb.full_name AS dismissed_by_name
           FROM dismissed_employees d
           LEFT JOIN users cb ON cb.id=d.dismissed_by
           WHERE d.dismissed_at>=? AND d.dismissed_at<?
           ORDER BY d.dismissed_at DESC""",
        (since, until),
    )


async def report_applications(since, until="9999-12-31"):
    """Davr ichida tushgan arizalar (vakansiya va filial nomi bilan)."""
    return await _report_rows(
        """SELECT a.id, a.full_name, a.phone, a.position, a.status, a.accept_kind,
                  a.gender, a.city, a.education, a.exp_years, a.expected_salary,
                  a.created_at, v.title AS vacancy_title,
                  b.name AS branch_name
           FROM applications a
           LEFT JOIN vacancies v ON v.id=a.vacancy_id
           LEFT JOIN branches b ON b.id=COALESCE(a.branch_id, v.branch_id)
           WHERE a.created_at>=? AND a.created_at<?
           ORDER BY a.created_at DESC""",
        (since, until),
    )


async def report_advances(since_period, until_period="9999-12"):
    """Davr ichidagi tasdiqlangan avanslar (since_period <= period <= until_period)."""
    return await _report_rows(
        """SELECT ar.period, ar.amount, ar.user_id, ep.branch_id, b.name AS branch_name
           FROM advance_requests ar
           LEFT JOIN employee_profiles ep ON ep.user_id=ar.user_id
           LEFT JOIN branches b ON b.id=ep.branch_id
           WHERE ar.status='confirmed' AND ar.period>=? AND ar.period<=?""",
        (since_period, until_period),
    )


async def report_tech_tasks(since, until="9999-12-31"):
    """Davr ichida yaratilgan texnik topshiriqlar (holati va xarajati)."""
    return await _report_rows(
        """SELECT t.id, t.status, t.cost, t.created_at, b.name AS branch_name
           FROM tech_tasks t
           LEFT JOIN branches b ON b.id=t.branch_id
           WHERE t.created_at>=? AND t.created_at<?""",
        (since, until),
    )


# ================= MINI APP ROL PANELLARI (3-bosqich) =================
# Panel raqamlari ro'yxatlarni yuklab Python'da sanash o'rniga SQL da
# (COUNT / SUM / GROUP BY) hisoblanadi — bitta ulanishda, kam so'rov bilan.
async def _conn_money():
    """_conn + `pydigits(text)`: «150 000 so'm» -> 150000 (pul matnini SQL da
    yig'ish uchun — fines.amount matn ko'rinishida saqlanadi)."""
    db = await _conn()
    try:
        await db.create_function("pydigits", 1, _digits_to_int, deterministic=True)
    except TypeError:
        await db.create_function("pydigits", 1, _digits_to_int)
    return db


async def pending_fines_before(before):
    """`before` ('YYYY-MM-DD') dan oldin yozilgan, hali ijro kutilayotgan
    jarimalar: (soni, summa). 10 kunlik ro'yxatdagi «oldingi davrlardan» qatori."""
    db = await _conn_money()
    try:
        cur = await db.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(pydigits(amount)), 0) AS total "
            "FROM fines WHERE status='pending' AND created_at<?",
            (before,),
        )
        row = await cur.fetchone()
        return row["cnt"] or 0, row["total"] or 0
    finally:
        await db.close()


async def hr_dashboard_counts():
    """HR paneli: kutayotgan ishlar soni — bitta so'rovda."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT
                 (SELECT COUNT(*) FROM applications WHERE status='new') AS apps_new,
                 (SELECT COUNT(*) FROM applications
                   WHERE date(created_at)=date('now','+5 hours')) AS apps_today,
                 (SELECT COUNT(*) FROM staff_regs WHERE status='new') AS staff_regs,
                 (SELECT COUNT(*) FROM work_hour_requests WHERE status='pending') AS work_hours,
                 (SELECT COUNT(*) FROM branch_transfer_requests
                   WHERE status='pending') AS transfers,
                 (SELECT COUNT(*) FROM salary_raise_requests WHERE status='pending') AS raises,
                 (SELECT COUNT(*) FROM dayoff_requests WHERE status='new') AS dayoff,
                 (SELECT COUNT(*) FROM probations WHERE status='awaiting') AS prob_awaiting,
                 (SELECT COUNT(*) FROM probations
                   WHERE status IN ('active','finished')) AS prob_active,
                 (SELECT COUNT(*) FROM manager_requests WHERE status='new') AS manager_requests,
                 (SELECT COUNT(*) FROM employee_profiles) AS employees"""
        )
        return dict(await cur.fetchone())
    finally:
        await db.close()


async def panel_overview():
    """Direktor / admin statistikasi: arizalar (bitta jadval skanida), rollar
    bo'yicha foydalanuvchilar (GROUP BY) va boshqa sanoqlar — bitta ulanishda."""
    today = "date('now','+5 hours')"
    week = "date('now','+5 hours','-6 days')"
    week_prev = "date('now','+5 hours','-13 days')"
    month = "date('now','+5 hours','-29 days')"
    month_prev = "date('now','+5 hours','-59 days')"
    d = "date(created_at)"
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT COUNT(*) AS total,
                  SUM(status='new') AS new, SUM(status='interview') AS interview,
                  SUM(status='accepted') AS accepted, SUM(status='rejected') AS rejected,
                  SUM(status='waiting') AS waiting,
                  SUM({d}={today}) AS today,
                  SUM({d}>={week}) AS week,
                  SUM({d}>={month}) AS month,
                  SUM({d}>={week_prev} AND {d}<{week}) AS week_prev,
                  SUM({d}>={month_prev} AND {d}<{month}) AS month_prev,
                  SUM(status='accepted' AND {d}>={week}) AS week_acc,
                  SUM(status='accepted' AND {d}>={week_prev} AND {d}<{week}) AS week_prev_acc,
                  SUM(status='accepted' AND {d}>={month}) AS month_acc,
                  SUM(status='accepted' AND {d}>={month_prev} AND {d}<{month})
                      AS month_prev_acc
                FROM applications"""
        )
        apps = {k: (v or 0) for k, v in dict(await cur.fetchone()).items()}
        cur = await db.execute("SELECT role, COUNT(*) AS cnt FROM users GROUP BY role")
        roles = {r["role"]: r["cnt"] for r in await cur.fetchall()}
        cur = await db.execute(
            """SELECT
                 (SELECT COUNT(*) FROM vacancies) AS vacancies,
                 (SELECT COUNT(*) FROM vacancies WHERE is_active=1) AS vacancies_active,
                 (SELECT COUNT(*) FROM branches) AS branches,
                 (SELECT COUNT(*) FROM employee_profiles) AS employees,
                 (SELECT COUNT(*) FROM employee_profiles WHERE uniform_status='yes') AS uniform_yes,
                 (SELECT COUNT(*) FROM employee_profiles WHERE uniform_status='no') AS uniform_no,
                 (SELECT COUNT(*) FROM manager_requests WHERE status='new') AS mreq_new,
                 (SELECT COUNT(*) FROM manager_requests WHERE status='accepted') AS mreq_accepted,
                 (SELECT COUNT(*) FROM manager_requests WHERE status='closed') AS mreq_closed"""
        )
        other = {k: (v or 0) for k, v in dict(await cur.fetchone()).items()}
        other["uniform_unknown"] = max(
            0, other["employees"] - other["uniform_yes"] - other["uniform_no"])
        return {"apps": apps, "roles": roles, "users": sum(roles.values()), **other}
    finally:
        await db.close()


async def reject_application_if(aid, handled_by, comment, allowed=("new", "interview",
                                                                  "waiting"), reason=None):
    """Arizani ATOMIK rad etadi: faqat holati `allowed` ichida bo'lsa (bot va
    Mini App bir vaqtda bossa ham nomzodga ikki marta rad javobi bormaydi).
    comment — nomzodga yuborilgan matnning O'ZI; reason — qaysi tayyor javob /
    HR yozgan sabab (faqat HR ko'radi). True — shu chaqiruv rad etdi."""
    marks = ",".join("?" for _ in allowed)
    db = await _conn()
    try:
        cur = await db.execute(
            f"UPDATE applications SET status='rejected', handled_by=?, "
            f"handled_at=datetime('now','+5 hours'), hr_comment=?, reject_reason=? "
            f"WHERE id=? AND status IN ({marks})",
            (handled_by, comment, (reason or "")[:300] or None, aid, *allowed),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def branches_overview():
    """Filiallar + xodimlar soni (GROUP BY) + dam olish hisobotiga kirishi."""
    db = await _conn()
    try:
        cur = await db.execute(
            """SELECT b.id, b.name, b.address, b.dayoff_report_exclude,
                      (b.latitude IS NOT NULL) AS has_location,
                      COUNT(ep.id) AS employees
               FROM branches b
               LEFT JOIN employee_profiles ep ON ep.branch_id=b.id
               GROUP BY b.id ORDER BY b.name"""
        )
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def profile_update_targets():
    """«🔄 Ma'lumotlarni yangilash» qamrovlari bo'yicha nechta xodimga boradi
    (request_profile_update_all qoidasi bilan bir xil: admin/IT kirmaydi)."""
    exempt = ",".join("?" for _ in UPDATE_EXEMPT_ROLES)
    stub = ",".join("?" for _ in PROFILE_STUB_ROLES)
    db = await _conn()
    try:
        cur = await db.execute(
            f"""SELECT
                  (SELECT COUNT(*) FROM employee_profiles ep JOIN users u ON u.id=ep.user_id
                    WHERE u.role NOT IN ({exempt})) +
                  (SELECT COUNT(*) FROM users u WHERE u.role IN ({stub})
                    AND NOT EXISTS (SELECT 1 FROM employee_profiles ep
                                    WHERE ep.user_id=u.id)) AS all_cnt,
                  (SELECT COUNT(*) FROM users WHERE role=?) AS hr_cnt""",
            (*UPDATE_EXEMPT_ROLES, *PROFILE_STUB_ROLES, ROLE_HR),
        )
        row = dict(await cur.fetchone())
        cur = await db.execute(
            f"""SELECT ep.branch_id, COUNT(*) AS cnt FROM employee_profiles ep
                JOIN users u ON u.id=ep.user_id
                WHERE u.role NOT IN ({exempt}) AND ep.branch_id IS NOT NULL
                GROUP BY ep.branch_id""",
            UPDATE_EXEMPT_ROLES,
        )
        by_branch = {r["branch_id"]: r["cnt"] for r in await cur.fetchall()}
        return {"all": row["all_cnt"] or 0, "hr": row["hr_cnt"] or 0,
                "branches": by_branch}
    finally:
        await db.close()


# ---------------- 🎂 TUG'ILGAN KUNLAR ----------------
async def employees_with_birthdays(branch_id=None):
    """Tug'ilgan sanasi kiritilgan faol xodimlar (bloklanmagan)."""
    db = await _conn()
    try:
        sql = """SELECT ep.user_id, u.tg_id, u.full_name, ep.birth_date, ep.position,
                        ep.branch_id, b.name AS branch_name
                 FROM employee_profiles ep
                 JOIN users u ON u.id=ep.user_id
                 LEFT JOIN branches b ON b.id=ep.branch_id
                 WHERE COALESCE(ep.birth_date,'')<>'' AND COALESCE(u.blocked,0)=0"""
        params = []
        if branch_id:
            sql += " AND ep.branch_id=?"
            params.append(branch_id)
        cur = await db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def add_birthday_greeting_if(user_id, year, sender_user_id):
    """Tabrikni qayd etadi — shu yuboruvchi shu yili allaqachon tabriklagan bo'lsa False."""
    db = await _conn()
    try:
        cur = await db.execute(
            """INSERT OR IGNORE INTO birthday_greetings (user_id, year, sender_user_id)
               VALUES (?,?,?)""",
            (user_id, year, sender_user_id),
        )
        await db.commit()
        return cur.rowcount > 0
    finally:
        await db.close()


async def delete_birthday_greeting(user_id, year, sender_user_id):
    """Xabar yetib bormasa — qaydni bekor qilamiz (qayta urinish mumkin bo'lsin)."""
    db = await _conn()
    try:
        await db.execute(
            "DELETE FROM birthday_greetings WHERE user_id=? AND year=? AND sender_user_id=?",
            (user_id, year, sender_user_id),
        )
        await db.commit()
    finally:
        await db.close()


async def birthday_greetings_for(year, user_ids):
    """{user_id: [yuboruvchi users.id, ...]} — shu yil kim kimni tabriklagan."""
    if not user_ids:
        return {}
    db = await _conn()
    try:
        marks = ",".join("?" * len(user_ids))
        cur = await db.execute(
            f"""SELECT user_id, sender_user_id FROM birthday_greetings
                WHERE year=? AND user_id IN ({marks})""",
            (year, *user_ids),
        )
        out = {}
        for r in await cur.fetchall():
            out.setdefault(r["user_id"], []).append(r["sender_user_id"])
        return out
    finally:
        await db.close()
