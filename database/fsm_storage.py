"""Telegram FSM (anketa holati) ni SQLite faylda saqlash.

Avval `MemoryStorage` ishlatilardi — bot har qayta ishga tushganda (Railway
deploy, `git push`, xato bilan restart) BARCHA yarim to'ldirilgan anketalar
o'chib ketardi: xodim keyingi javobni yozsa bot uni tanimas, «✅ Tasdiqlash»
bosilsa «⏳ Sessiya tugagan» chiqardi. Endi holat diskda turadi va restartdan
keyin anketa o'sha joyidan davom etadi.

Holat asosiy bazadan alohida faylda (`<DB_PATH>_fsm.db`) saqlanadi — asosiy
bazadagi tranzaksiyalar bilan qulf talashmaydi, lekin u bilan bir papkada
(Railway volume) turadi.
"""
import asyncio
import logging
import os
import json
from typing import Any, Dict, Mapping, Optional

import aiosqlite
from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StateType, StorageKey

logger = logging.getLogger("hrbot.fsm")

# Shuncha kundan beri tegilmagan (tashlab ketilgan) anketalar ishga tushishda o'chadi
DEFAULT_TTL_DAYS = 14


def default_fsm_path(db_path):
    """FSM_DB_PATH berilmasa — asosiy baza yonida `<nom>_fsm<kengaytma>`."""
    env = (os.getenv("FSM_DB_PATH") or "").strip()
    if env:
        return env
    root, ext = os.path.splitext(db_path or "hrbot.db")
    return f"{root}_fsm{ext or '.db'}"


class SQLiteStorage(BaseStorage):
    """aiogram `BaseStorage` — holat va ma'lumot SQLite da.

    Ma'lumot JSON bilan saqlanadi (pickle EMAS — faylni o'qish hech qachon kod
    bajarmaydi; uni bot ham, API ham ochadi). Anketa qiymatlari satr/son/ro'yxat.
    JSON ga aylanmaydigan ma'lumot kelsa, xato bermaydi — o'sha kalit
    avvalgidek xotirada saqlanadi. Eski (pickle) yozuvlar o'qilmaydi — bo'sh qaytadi."""

    def __init__(self, path, ttl_days=DEFAULT_TTL_DAYS):
        self.path = path
        self.ttl_days = ttl_days
        self._db: Optional[aiosqlite.Connection] = None
        self._init_lock = asyncio.Lock()
        self._memory: Dict[str, Dict[str, Any]] = {}

    async def _conn(self) -> aiosqlite.Connection:
        if self._db is not None:
            return self._db
        async with self._init_lock:
            if self._db is None:
                folder = os.path.dirname(os.path.abspath(self.path))
                os.makedirs(folder, exist_ok=True)
                db = await aiosqlite.connect(self.path)
                await db.execute("PRAGMA busy_timeout=5000")
                await db.execute(
                    """CREATE TABLE IF NOT EXISTS fsm_storage (
                           key TEXT PRIMARY KEY,
                           state TEXT,
                           data BLOB,
                           updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                       )"""
                )
                if self.ttl_days:
                    await db.execute(
                        "DELETE FROM fsm_storage WHERE updated_at < datetime('now', ?)",
                        (f"-{int(self.ttl_days)} days",),
                    )
                await db.commit()
                self._db = db
        return self._db

    @staticmethod
    def _key(key: StorageKey) -> str:
        return ":".join(str(part) for part in (
            key.bot_id, key.chat_id, key.user_id, key.thread_id or "",
            key.business_connection_id or "", key.destiny,
        ))

    async def _drop_if_empty(self, db, k):
        await db.execute(
            "DELETE FROM fsm_storage WHERE key=? AND state IS NULL AND data IS NULL",
            (k,),
        )

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        value = state.state if isinstance(state, State) else state
        k = self._key(key)
        db = await self._conn()
        await db.execute(
            """INSERT INTO fsm_storage (key, state, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(key) DO UPDATE SET state=excluded.state,
                                              updated_at=excluded.updated_at""",
            (k, value),
        )
        await self._drop_if_empty(db, k)
        await db.commit()

    async def get_state(self, key: StorageKey) -> Optional[str]:
        db = await self._conn()
        cur = await db.execute(
            "SELECT state FROM fsm_storage WHERE key=?", (self._key(key),)
        )
        row = await cur.fetchone()
        return row[0] if row else None

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        k = self._key(key)
        data = dict(data or {})
        blob = None
        self._memory.pop(k, None)
        if data:
            try:
                blob = json.dumps(data, ensure_ascii=False)
            except Exception:
                logger.warning("FSM ma'lumotini saqlab bo'lmadi (%s) — xotirada qoldi", k)
                self._memory[k] = data
        db = await self._conn()
        await db.execute(
            """INSERT INTO fsm_storage (key, data, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(key) DO UPDATE SET data=excluded.data,
                                              updated_at=excluded.updated_at""",
            (k, blob),
        )
        await self._drop_if_empty(db, k)
        await db.commit()

    async def get_data(self, key: StorageKey) -> Dict[str, Any]:
        k = self._key(key)
        if k in self._memory:
            return dict(self._memory[k])
        db = await self._conn()
        cur = await db.execute("SELECT data FROM fsm_storage WHERE key=?", (k,))
        row = await cur.fetchone()
        if not row or row[0] is None:
            return {}
        try:
            raw = row[0].decode("utf-8") if isinstance(row[0], bytes) else row[0]
            # Eski (pickle) yozuvlar JSON emas — xavfsizlik uchun o'qilmaydi, bo'sh qaytadi
            return dict(json.loads(raw))
        except Exception:
            logger.warning("FSM ma'lumotini o'qib bo'lmadi (%s) — bo'sh qaytdi", k)
            return {}

    async def close(self) -> None:
        if self._db is not None:
            try:
                await self._db.close()
            finally:
                self._db = None
