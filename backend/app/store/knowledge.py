"""知识点词典与知识点级到期调度。"""
from __future__ import annotations

import json
import sqlite3
import time

from ..db import get_conn, transaction

REVIEW_INTERVALS = (1, 3, 7, 16, 30)


def _row_to_dict(row) -> dict:
    data = dict(row)
    try:
        data["aliases"] = json.loads(data.pop("aliases_json", "[]") or "[]")
    except ValueError:
        data["aliases"] = []
    return data


def _decorate(data: dict, now: float) -> dict:
    pending = int(data.get("pending_count") or 0)
    due = float(data.get("due_at") or 0) <= now
    data["due"] = due
    data["weight"] = pending * (2 if due else 1)
    return data


def list_knowledge_points(now: float | None = None) -> list[dict]:
    now = time.time() if now is None else now
    rows = get_conn().execute(
        """SELECT kp.*,
                  COALESCE(SUM(CASE WHEN m.review_status != 'mastered' THEN 1 ELSE 0 END), 0) AS pending_count,
                  COUNT(m.id) AS total_count,
                  MAX(m.created_at) AS last_mistake_at
           FROM knowledge_points kp
           LEFT JOIN mistakes m ON m.knowledge_point_id = kp.id
           GROUP BY kp.id
           ORDER BY kp.created_at, kp.id"""
    ).fetchall()
    return [_decorate(_row_to_dict(row), now) for row in rows]


def get_knowledge_point(kp_id: int, now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    row = get_conn().execute(
        """SELECT kp.*,
                  COALESCE(SUM(CASE WHEN m.review_status != 'mastered' THEN 1 ELSE 0 END), 0) AS pending_count,
                  COUNT(m.id) AS total_count,
                  MAX(m.created_at) AS last_mistake_at
           FROM knowledge_points kp
           LEFT JOIN mistakes m ON m.knowledge_point_id = kp.id
           WHERE kp.id = ? GROUP BY kp.id""",
        (kp_id,),
    ).fetchone()
    return _decorate(_row_to_dict(row), now) if row else None


def get_by_name(name: str) -> dict | None:
    row = get_conn().execute(
        "SELECT * FROM knowledge_points WHERE name = ? COLLATE NOCASE", (name,),
    ).fetchone()
    return _row_to_dict(row) if row else None


def find_matching(name: str | None) -> dict | None:
    """按标准名或别名查找知识点（返回含统计与到期状态的标准视图）。"""
    text = (name or "").strip()
    if not text:
        return None
    exact = get_by_name(text)
    if exact:
        return get_knowledge_point(int(exact["id"]))
    folded = text.casefold()
    for row in get_conn().execute("SELECT * FROM knowledge_points ORDER BY id").fetchall():
        kp = _row_to_dict(row)
        if kp["name"].casefold() == folded:
            return get_knowledge_point(int(kp["id"]))
        if any(str(alias).strip().casefold() == folded for alias in kp.get("aliases") or []):
            return get_knowledge_point(int(kp["id"]))
    return None


def create_knowledge_point(
    name: str, aliases: list[str] | None = None, definition: str = "",
    now: float | None = None,
) -> dict:
    now = time.time() if now is None else now
    clean_name = str(name or "").strip()[:60]
    if not clean_name:
        raise ValueError("知识点名称不能为空")
    clean_aliases = _clean_aliases(aliases)
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """INSERT INTO knowledge_points
               (name, aliases_json, definition, due_at, streak, created_at, updated_at)
               VALUES (?, ?, ?, ?, 0, ?, ?)""",
            (
                clean_name,
                json.dumps(clean_aliases, ensure_ascii=False),
                str(definition or "").strip()[:1000], now, now, now,
            ),
        )
    return get_knowledge_point(int(cur.lastrowid), now)  # type: ignore[return-value]


def _clean_aliases(aliases: list[str] | None) -> list[str]:
    out: list[str] = []
    for item in aliases or []:
        text = str(item).strip()[:60]
        if text and text not in out:
            out.append(text)
        if len(out) >= 50:
            break
    return out


def update_knowledge_point(
    kp_id: int, *, name: str | None = None, aliases: list[str] | None = None,
    definition: str | None = None,
) -> dict | None:
    updates: dict[str, object] = {}
    if name is not None:
        clean = str(name).strip()[:60]
        if not clean:
            raise ValueError("知识点名称不能为空")
        updates["name"] = clean
    if aliases is not None:
        updates["aliases_json"] = json.dumps(_clean_aliases(aliases), ensure_ascii=False)
    if definition is not None:
        updates["definition"] = str(definition).strip()[:1000]
    if not updates:
        return get_knowledge_point(kp_id)
    updates["updated_at"] = time.time()
    keys = list(updates)
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            f"UPDATE knowledge_points SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
            [updates[k] for k in keys] + [kp_id],
        )
    return get_knowledge_point(kp_id) if cur.rowcount else None


def delete_knowledge_point(kp_id: int) -> bool:
    conn = get_conn()
    with transaction():
        if conn.execute(
            "SELECT 1 FROM mistakes WHERE knowledge_point_id = ? LIMIT 1", (kp_id,),
        ).fetchone():
            raise ValueError("该知识点下还有错题，请先合并或改挂错题")
        cur = conn.execute("DELETE FROM knowledge_points WHERE id = ?", (kp_id,))
    return cur.rowcount > 0


def merge_knowledge_points(source_id: int, target_id: int) -> dict | None:
    if source_id == target_id:
        raise ValueError("不能合并到自身")
    conn = get_conn()
    now = time.time()
    with transaction():
        source = conn.execute("SELECT * FROM knowledge_points WHERE id = ?", (source_id,)).fetchone()
        target = conn.execute("SELECT * FROM knowledge_points WHERE id = ?", (target_id,)).fetchone()
        if not source or not target:
            raise LookupError("知识点不存在")
        source_due = float(source["due_at"] or 0) <= now
        target_due = float(target["due_at"] or 0) <= now
        if source_due or target_due:
            due_at = now
        else:
            due_at = min(float(source["due_at"]), float(target["due_at"]))
        conn.execute(
            "UPDATE mistakes SET knowledge_point_id = ?, updated_at = ? WHERE knowledge_point_id = ?",
            (target_id, now, source_id),
        )
        conn.execute(
            "UPDATE knowledge_points SET due_at = ?, streak = 0, updated_at = ? WHERE id = ?",
            (due_at, now, target_id),
        )
        conn.execute("DELETE FROM knowledge_points WHERE id = ?", (source_id,))
    return get_knowledge_point(target_id, now)


def reset_due_for_new_mistake(kp_id: int, now: float | None = None) -> None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        conn.execute(
            "UPDATE knowledge_points SET due_at = ?, streak = 0, updated_at = ? WHERE id = ?",
            (now, now, kp_id),
        )


def apply_training_result(kp_id: int, all_correct: bool, now: float | None = None) -> dict | None:
    """今日强化提交后更新知识点掌握次数与下一次到期时间。"""
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        row = conn.execute("SELECT streak FROM knowledge_points WHERE id = ?", (kp_id,)).fetchone()
        if not row:
            return None
        if all_correct:
            streak = int(row["streak"] or 0) + 1
            days = REVIEW_INTERVALS[min(max(streak - 1, 0), len(REVIEW_INTERVALS) - 1)]
        else:
            streak = 0
            days = 1
        due_at = now + days * 86400
        conn.execute(
            "UPDATE knowledge_points SET streak = ?, due_at = ?, updated_at = ? WHERE id = ?",
            (streak, due_at, now, kp_id),
        )
    return get_knowledge_point(kp_id, now)


def update_definition_if_empty(kp_id: int, definition: str, aliases: list[str] | None = None) -> None:
    text = str(definition or "").strip()[:1000]
    if not text:
        return
    conn = get_conn()
    with transaction():
        row = conn.execute(
            "SELECT definition, aliases_json FROM knowledge_points WHERE id = ?", (kp_id,),
        ).fetchone()
        if not row:
            return
        updates = {"updated_at": time.time()}
        if not str(row["definition"] or "").strip():
            updates["definition"] = text
        existing = json.loads(row["aliases_json"] or "[]")
        merged = _clean_aliases([*existing, *(aliases or [])])
        if merged != existing:
            updates["aliases_json"] = json.dumps(merged, ensure_ascii=False)
        keys = list(updates)
        conn.execute(
            f"UPDATE knowledge_points SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
            [updates[k] for k in keys] + [kp_id],
        )


def _ranked_pending(now: float) -> list[dict]:
    rows = get_conn().execute(
        """SELECT kp.*,
                  COUNT(m.id) AS pending_count,
                  MAX(m.created_at) AS last_mistake_at
           FROM knowledge_points kp
           JOIN mistakes m ON m.knowledge_point_id = kp.id
              AND m.review_status != 'mastered'
           GROUP BY kp.id"""
    ).fetchall()
    items = [_decorate(_row_to_dict(row), now) for row in rows]
    items.sort(key=lambda item: (
        -int(item["weight"]),
        -float(item.get("last_mistake_at") or 0),
        float(item.get("created_at") or 0),
        int(item["id"]),
    ))
    return items


def select_daily_knowledge_points(limit: int = 5, now: float | None = None) -> list[dict]:
    now = time.time() if now is None else now
    return _ranked_pending(now)[:limit]


def select_all_pending_knowledge_points(now: float | None = None) -> list[dict]:
    now = time.time() if now is None else now
    return _ranked_pending(now)
