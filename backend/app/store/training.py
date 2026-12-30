"""训练会话（今日强化 / 综合突击）持久化与读取。"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timedelta, timezone

from ..db import get_conn, transaction

BEIJING_TZ = timezone(timedelta(hours=8))


def today_key(now: float | None = None) -> str:
    now = time.time() if now is None else now
    return datetime.fromtimestamp(now, BEIJING_TZ).strftime("%Y-%m-%d")


def _parse(value, default):
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except ValueError:
        return default


def _row_to_dict(row) -> dict:
    data = dict(row)
    data["plan"] = _parse(data.pop("plan_json", None), [])
    data["questions"] = _parse(data.pop("questions_json", None), [])
    data["answers"] = _parse(data.pop("answers_json", None), {})
    data["result"] = _parse(data.pop("result_json", None), None)
    return data


def get_session(session_id: str) -> dict | None:
    row = get_conn().execute(
        "SELECT * FROM training_sessions WHERE id = ?", (session_id,),
    ).fetchone()
    return _row_to_dict(row) if row else None


def get_daily_session(day: str) -> dict | None:
    row = get_conn().execute(
        "SELECT * FROM training_sessions WHERE kind = 'daily' AND day = ?", (day,),
    ).fetchone()
    return _row_to_dict(row) if row else None


def get_comprehensive_session() -> dict | None:
    row = get_conn().execute(
        "SELECT * FROM training_sessions WHERE kind = 'comprehensive' "
        "ORDER BY created_at DESC, id DESC LIMIT 1",
    ).fetchone()
    return _row_to_dict(row) if row else None


def create_session(
    *, kind: str, day: str, plan: list[dict], created_by: int | None,
    now: float | None = None,
) -> dict:
    now = time.time() if now is None else now
    session_id = uuid.uuid4().hex[:16]
    conn = get_conn()
    with transaction():
        conn.execute(
            """INSERT INTO training_sessions
               (id, kind, day, status, plan_json, questions_json, answers_json,
                result_json, error, created_by, created_at, updated_at, submitted_at)
               VALUES (?, ?, ?, 'generating', ?, '[]', '{}', NULL, NULL, ?, ?, ?, NULL)""",
            (session_id, kind, day, json.dumps(plan, ensure_ascii=False), created_by, now, now),
        )
    return get_session(session_id)  # type: ignore[return-value]


def delete_session(session_id: str) -> None:
    conn = get_conn()
    with transaction():
        conn.execute("DELETE FROM training_sessions WHERE id = ?", (session_id,))


def delete_sessions(kind: str, *, day: str | None = None) -> None:
    conn = get_conn()
    with transaction():
        if day is None:
            conn.execute("DELETE FROM training_sessions WHERE kind = ?", (kind,))
        else:
            conn.execute(
                "DELETE FROM training_sessions WHERE kind = ? AND day = ?", (kind, day),
            )


def delete_other_daily(day: str) -> None:
    conn = get_conn()
    with transaction():
        conn.execute(
            "DELETE FROM training_sessions WHERE kind = 'daily' AND day != ?", (day,),
        )


def mark_ready(session_id: str, questions: list[dict], now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """UPDATE training_sessions SET status = 'ready', questions_json = ?,
               error = NULL, updated_at = ? WHERE id = ? AND status = 'generating'""",
            (json.dumps(questions, ensure_ascii=False), now, session_id),
        )
    return get_session(session_id) if cur.rowcount else None


def mark_failed(session_id: str, error: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        conn.execute(
            """UPDATE training_sessions SET status = 'failed', error = ?,
               updated_at = ? WHERE id = ? AND status = 'generating'""",
            (str(error)[:500], now, session_id),
        )


def save_answers(session_id: str, answers: dict[str, str], now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """UPDATE training_sessions SET answers_json = ?, updated_at = ?
               WHERE id = ? AND status = 'ready'""",
            (json.dumps(answers, ensure_ascii=False), now, session_id),
        )
    return get_session(session_id) if cur.rowcount else None


def mark_submitted(
    session_id: str, answers: dict[str, str], result: dict,
    now: float | None = None,
) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """UPDATE training_sessions SET status = 'submitted', answers_json = ?,
               result_json = ?, submitted_at = ?, updated_at = ?
               WHERE id = ? AND status = 'ready'""",
            (
                json.dumps(answers, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False), now, now, session_id,
            ),
        )
    return get_session(session_id) if cur.rowcount else None


def mark_stale_generating_failed() -> int:
    conn = get_conn()
    now = time.time()
    with transaction():
        cur = conn.execute(
            """UPDATE training_sessions SET status = 'failed',
               error = '服务重启导致生成中断，请重新开始', updated_at = ?
               WHERE status = 'generating'""",
            (now,),
        )
    return cur.rowcount
