"""错题答疑聊天的分页读取与一问一答原子写入。"""
from __future__ import annotations

import threading
import time
import weakref

from .db import get_conn, transaction

_locks = weakref.WeakValueDictionary()
_locks_guard = threading.Lock()


def chat_lock(mistake_id: int) -> threading.RLock:
    key = f"mistake:{mistake_id}"
    with _locks_guard:
        return _locks.setdefault(key, threading.RLock())


def get_chat_page(
    mistake_id: int, limit: int = 100, before_id: int | None = None,
) -> tuple[list[dict], bool]:
    sql = "SELECT id, role, content FROM mistake_chat_messages WHERE mistake_id = ?"
    params: list = [mistake_id]
    if before_id is not None:
        sql += " AND id < ?"
        params.append(before_id)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit + 1)
    rows = get_conn().execute(sql, params).fetchall()
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return [dict(row) for row in rows], has_more


def recent_chat(mistake_id: int, limit: int = 12) -> list[dict]:
    return get_chat_page(mistake_id, limit)[0]


def add_chat_exchange(mistake_id: int, question: str, answer: str) -> None:
    now = time.time()
    with transaction():
        conn = get_conn()
        conn.execute(
            "INSERT INTO mistake_chat_messages (mistake_id, role, content, created_at) "
            "VALUES (?, 'user', ?, ?)",
            (mistake_id, question, now),
        )
        conn.execute(
            "INSERT INTO mistake_chat_messages (mistake_id, role, content, created_at) "
            "VALUES (?, 'assistant', ?, ?)",
            (mistake_id, answer, now),
        )
