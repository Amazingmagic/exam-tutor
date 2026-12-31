"""独立错题本：错题增删改查、复习记录、讲解状态与训练错题归档。"""
from __future__ import annotations

import json
import sqlite3
import time
import unicodedata

from ..db import get_conn, transaction

_SEMANTIC_FIELDS = {
    "stem", "type", "options_json", "student_answer", "correct_answer",
    "figure_description", "knowledge_point_id",
}

_SELECT = """
    SELECT m.*, kp.name AS knowledge_point_name
    FROM mistakes m JOIN knowledge_points kp ON kp.id = m.knowledge_point_id
"""


def normalize_stem_key(stem: str | None) -> str:
    text = unicodedata.normalize("NFKC", stem or "").strip().casefold()
    return "".join(
        ch for ch in text if not ch.isspace() and ch not in "，。？！、；：,.?!;:"
    )


def _row_to_dict(row) -> dict:
    data = dict(row)
    options = None
    if data.get("options_json"):
        try:
            options = json.loads(data["options_json"])
        except ValueError:
            options = None
    explanation = None
    if data.get("explanation_json"):
        try:
            explanation = json.loads(data["explanation_json"])
        except ValueError:
            explanation = None
    diagram = None
    if data.get("diagram_json"):
        try:
            diagram = json.loads(data["diagram_json"])
        except ValueError:
            diagram = None
    data.pop("options_json", None)
    data.pop("explanation_json", None)
    data.pop("diagram_json", None)
    data["options"] = options
    data["explanation"] = explanation
    data["diagram"] = diagram
    data["knowledge_point_id"] = data.get("knowledge_point_id")
    data["knowledge_point"] = data.pop("knowledge_point_name", None)
    data["review"] = {
        "mastered": data.get("review_status") == "mastered",
        "review_count": int(data.get("review_count") or 0),
        "streak": int(data.get("review_streak") or 0),
        "last_reviewed_at": data.get("last_reviewed_at"),
    }
    return data


def get_mistake(mistake_id: int) -> dict | None:
    row = get_conn().execute(_SELECT + " WHERE m.id = ?", (mistake_id,)).fetchone()
    if not row:
        return None
    item = _row_to_dict(row)
    item["review_attempts"] = list_attempts(mistake_id)
    return item


def raw_mistake(mistake_id: int) -> dict | None:
    row = get_conn().execute(_SELECT + " WHERE m.id = ?", (mistake_id,)).fetchone()
    return _row_to_dict(row) if row else None


def list_attempts(mistake_id: int) -> list[dict]:
    rows = get_conn().execute(
        """SELECT id, action, answer, result, created_at
           FROM mistake_review_attempts WHERE mistake_id = ?
           ORDER BY created_at DESC, id DESC LIMIT 50""",
        (mistake_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _attempts_for(ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {mid: [] for mid in ids}
    if not ids:
        return out
    marks = ",".join("?" for _ in ids)
    rows = get_conn().execute(
        f"""SELECT id, mistake_id, action, answer, result, created_at
            FROM mistake_review_attempts WHERE mistake_id IN ({marks})
            ORDER BY created_at DESC, id DESC""",
        ids,
    ).fetchall()
    for row in rows:
        items = out.setdefault(int(row["mistake_id"]), [])
        if len(items) < 50:
            item = dict(row)
            item.pop("mistake_id", None)
            items.append(item)
    return out


def list_mistakes(
    *, student_id: int | None = None, review: str = "all", keyword: str | None = None,
    limit: int = 20, offset: int = 0,
) -> tuple[list[dict], int]:
    where = ["1 = 1"]
    params: list = []
    if student_id is not None:
        where.append("m.student_id = ?")
        params.append(student_id)
    if review in ("pending", "open"):
        where.append("m.review_status != 'mastered'")
    elif review == "mastered":
        where.append("m.review_status = 'mastered'")
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append(
            "(m.stem LIKE ? OR m.student_answer LIKE ? OR m.correct_answer LIKE ? OR kp.name LIKE ?)"
        )
        params.extend([like, like, like, like])
    clause = " AND ".join(where)
    conn = get_conn()
    total = conn.execute(
        "SELECT COUNT(*) FROM mistakes m JOIN knowledge_points kp ON kp.id = m.knowledge_point_id "
        f"WHERE {clause}", params,
    ).fetchone()[0]
    sql = _SELECT + f" WHERE {clause} ORDER BY m.created_at DESC, m.id DESC"
    page_params = list(params)
    if limit > 0:
        sql += " LIMIT ? OFFSET ?"
        page_params.extend([limit, offset])
    rows = conn.execute(sql, page_params).fetchall()
    items = [_row_to_dict(row) for row in rows]
    attempts = _attempts_for([int(item["id"]) for item in items])
    for item in items:
        item["review_attempts"] = attempts.get(int(item["id"]), [])
    return items, total


def list_all_mistakes_for_ai(kp_id: int, limit: int = 4) -> list[dict]:
    rows = get_conn().execute(
        """SELECT m.id, m.stem, m.options_json, m.student_answer, m.correct_answer
           FROM mistakes m WHERE m.knowledge_point_id = ? AND m.review_status != 'mastered'
           ORDER BY m.created_at DESC, m.id DESC LIMIT ?""",
        (kp_id, limit),
    ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["options"] = json.loads(item.pop("options_json") or "null")
        except ValueError:
            item["options"] = None
        out.append(item)
    return out


def find_pending_duplicate(kp_id: int, stem_key: str) -> dict | None:
    row = get_conn().execute(
        _SELECT + " WHERE m.knowledge_point_id = ? AND m.stem_key = ? "
        "AND m.review_status != 'mastered' ORDER BY m.id LIMIT 1",
        (kp_id, stem_key),
    ).fetchone()
    return _row_to_dict(row) if row else None


def create_mistake(
    *, knowledge_point_id: int, student_id: int | None, stem: str,
    type: str | None = None, options: dict[str, str] | None = None,
    student_answer: str | None = None, correct_answer: str | None = None,
    figure_description: str | None = None, figure_svg: str | None = None,
    diagram: dict | None = None,
    source: str = "manual", explanation: dict | None = None,
    explain_state: str = "none", created_at: float | None = None,
    now: float | None = None,
) -> dict:
    now = time.time() if now is None else now
    created_at = created_at if created_at is not None else now
    if diagram and not figure_svg:
        figure_svg = str(diagram.get("svg") or "") or None
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """INSERT INTO mistakes
               (student_id, knowledge_point_id, source, stem, stem_key, type, options_json,
                student_answer, correct_answer, figure_description, figure_svg, diagram_json,
                explanation_json, explain_state, review_status, review_count,
                review_streak, last_reviewed_at, mastered_at, wrong_count, kp_pending,
                revision, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', 0, 0, NULL, NULL,
                       1, 0, 1, ?, ?)""",
            (
                student_id, knowledge_point_id, source, stem.strip(), normalize_stem_key(stem),
                type, json.dumps(options, ensure_ascii=False) if options else None,
                student_answer, correct_answer, figure_description, figure_svg,
                json.dumps(diagram, ensure_ascii=False) if diagram else None,
                json.dumps(explanation, ensure_ascii=False) if explanation else None,
                explain_state, created_at, now,
            ),
        )
    return get_mistake(int(cur.lastrowid))  # type: ignore[return-value]


def update_mistake(
    mistake_id: int, *,
    fields: dict,
    reset_explanation: bool = False,
    clear_figure_svg: bool = False,
    updated_at: float | None = None,
) -> dict | None:
    updates: dict[str, object] = {}
    for key, value in fields.items():
        if key == "options":
            updates["options_json"] = json.dumps(value, ensure_ascii=False) if value else None
        elif key == "diagram":
            if value:
                updates["diagram_json"] = json.dumps(value, ensure_ascii=False)
                updates["figure_svg"] = str(value.get("svg") or "") or None
            else:
                updates["diagram_json"] = None
        elif key in {
            "stem", "type", "student_answer", "correct_answer",
            "figure_description", "knowledge_point_id",
        }:
            updates[key] = value
        else:
            raise ValueError(f"未知错题字段: {key}")
    if "stem" in fields:
        updates["stem_key"] = normalize_stem_key(str(fields.get("stem") or ""))
    if clear_figure_svg:
        updates["figure_svg"] = None
    if reset_explanation:
        updates["explanation_json"] = None
        updates["explain_state"] = "none"
    now = time.time() if updated_at is None else updated_at
    updates["updated_at"] = now
    if reset_explanation:
        updates["revision"] = "revision + 1"
    keys = list(updates)
    assignments = []
    values = []
    for key in keys:
        if updates[key] == "revision + 1":
            assignments.append("revision = revision + 1")
        else:
            assignments.append(f"{key} = ?")
            values.append(updates[key])
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            f"UPDATE mistakes SET {', '.join(assignments)} WHERE id = ?",
            [*values, mistake_id],
        )
    return get_mistake(mistake_id) if cur.rowcount else None


def delete_mistake(mistake_id: int) -> bool:
    conn = get_conn()
    with transaction():
        cur = conn.execute("DELETE FROM mistakes WHERE id = ?", (mistake_id,))
    return cur.rowcount > 0


def set_explain_state(mistake_id: int, state: str) -> None:
    conn = get_conn()
    with transaction():
        conn.execute(
            "UPDATE mistakes SET explain_state = ?, updated_at = ? WHERE id = ?",
            (state, time.time(), mistake_id),
        )


def queue_explanations(mistake_ids: list[int]) -> list[int]:
    conn = get_conn()
    queued: list[int] = []
    with transaction():
        for mistake_id in mistake_ids:
            row = conn.execute(
                "SELECT explain_state FROM mistakes WHERE id = ?", (mistake_id,),
            ).fetchone()
            if not row:
                continue
            conn.execute(
                "UPDATE mistakes SET explain_state = 'queued', updated_at = ? WHERE id = ?",
                (time.time(), mistake_id),
            )
            queued.append(mistake_id)
    return queued


def reset_stale_explanations() -> list[int]:
    conn = get_conn()
    with transaction():
        rows = conn.execute(
            "SELECT id FROM mistakes WHERE explain_state IN ('queued', 'generating')",
        ).fetchall()
        ids = [int(row[0]) for row in rows]
        if ids:
            conn.execute(
                f"UPDATE mistakes SET explain_state = 'queued', updated_at = ? "
                f"WHERE id IN ({','.join('?' for _ in ids)})",
                [time.time(), *ids],
            )
    return ids


def write_explanation(mistake_id: int, expected_revision: int, explanation: dict) -> bool:
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """UPDATE mistakes SET explanation_json = ?, explain_state = 'done', updated_at = ?
               WHERE id = ? AND revision = ?""",
            (json.dumps(explanation, ensure_ascii=False), time.time(), mistake_id, expected_revision),
        )
    return cur.rowcount > 0


def fail_explanation(mistake_id: int, expected_revision: int) -> None:
    conn = get_conn()
    with transaction():
        conn.execute(
            """UPDATE mistakes SET explain_state = 'failed', updated_at = ?
               WHERE id = ? AND revision = ?""",
            (time.time(), mistake_id, expected_revision),
        )


def update_explanation_examples(
    mistake_id: int, expected_revision: int, examples: list[dict],
) -> dict | None:
    conn = get_conn()
    with transaction():
        row = conn.execute(
            "SELECT explanation_json FROM mistakes WHERE id = ? AND revision = ?",
            (mistake_id, expected_revision),
        ).fetchone()
        if not row:
            return None
        try:
            explanation = json.loads(row["explanation_json"] or "{}")
            if not isinstance(explanation, dict):
                return None
        except ValueError:
            return None
        explanation["examples"] = examples
        conn.execute(
            "UPDATE mistakes SET explanation_json = ?, explain_state = 'done', updated_at = ? "
            "WHERE id = ? AND revision = ?",
            (
                json.dumps(explanation, ensure_ascii=False), time.time(),
                mistake_id, expected_revision,
            ),
        )
    return get_mistake(mistake_id)


def update_figure_svg(mistake_id: int, svg: str) -> None:
    conn = get_conn()
    with transaction():
        conn.execute(
            "UPDATE mistakes SET figure_svg = ?, updated_at = ? WHERE id = ?",
            (svg, time.time(), mistake_id),
        )


def add_review_attempt(
    mistake_id: int, action: str, answer: str | None, result: str | None,
    now: float | None = None,
) -> None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        conn.execute(
            "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (mistake_id, action, answer, result, now),
        )


def review_attempt(
    mistake_id: int, answer: str, result: str, now: float | None = None,
) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        row = conn.execute(
            "SELECT review_streak FROM mistakes WHERE id = ?", (mistake_id,),
        ).fetchone()
        if not row:
            return None
        streak = int(row["review_streak"] or 0) + 1 if result == "correct" else 0
        conn.execute(
            """UPDATE mistakes SET review_status = 'open', mastered_at = NULL,
               review_count = review_count + 1, review_streak = ?,
               last_reviewed_at = ?, updated_at = ? WHERE id = ?""",
            (streak, now, now, mistake_id),
        )
        conn.execute(
            "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
            "VALUES (?, 'attempt', ?, ?, ?)",
            (mistake_id, answer, result, now),
        )
    return get_mistake(mistake_id)


def mark_mastered(mistake_id: int, now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            "UPDATE mistakes SET review_status = 'mastered', mastered_at = ?, updated_at = ? WHERE id = ?",
            (now, now, mistake_id),
        )
        if not cur.rowcount:
            return None
        conn.execute(
            "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
            "VALUES (?, 'mastered', NULL, 'mastered', ?)",
            (mistake_id, now),
        )
    return get_mistake(mistake_id)


def reopen_mistake(mistake_id: int, now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    conn = get_conn()
    with transaction():
        cur = conn.execute(
            """UPDATE mistakes SET review_status = 'open', mastered_at = NULL,
               review_streak = 0, updated_at = ? WHERE id = ?""",
            (now, mistake_id),
        )
        if not cur.rowcount:
            return None
        conn.execute(
            "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
            "VALUES (?, 'reopen', NULL, 'reopened', ?)",
            (mistake_id, now),
        )
    return get_mistake(mistake_id)


def add_or_merge_training_mistake(
    *,
    knowledge_point_id: int,
    knowledge_point: str,
    student_id: int | None,
    stem: str,
    options: dict[str, str] | None = None,
    correct_option: str | None = None,
    selected_option: str | None = None,
    analysis: str,
    figure_description: str | None,
    figure_svg: str | None,
    diagram: dict | None = None,
    mistake_type: str | None = None,
    student_answer_text: str | None = None,
    correct_answer_text: str | None = None,
    now: float | None = None,
) -> tuple[int, bool]:
    """今日强化做错题入库：标准化题干 + 知识点相同则合并待复习错题。"""
    now = time.time() if now is None else now
    stem_key = normalize_stem_key(stem)
    stored_student_answer = student_answer_text or selected_option or ""
    stored_correct_answer = correct_answer_text or correct_option or ""
    question_type = mistake_type or ("图形填空" if diagram else "选择题")
    stored_figure_svg = (diagram or {}).get("svg") or figure_svg
    conn = get_conn()
    with transaction():
        existing = conn.execute(
            """SELECT id FROM mistakes WHERE knowledge_point_id = ? AND stem_key = ?
               AND review_status != 'mastered' ORDER BY id LIMIT 1""",
            (knowledge_point_id, stem_key),
        ).fetchone()
        if existing:
            mistake_id = int(existing["id"])
            conn.execute(
                """UPDATE mistakes SET student_answer = ?, wrong_count = wrong_count + 1,
                   updated_at = ? WHERE id = ?""",
                (stored_student_answer, now, mistake_id),
            )
            conn.execute(
                "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
                "VALUES (?, 'training_wrong', ?, 'wrong', ?)",
                (mistake_id, stored_student_answer, now),
            )
            return mistake_id, True
        explanation = {
            "knowledge_point": knowledge_point,
            "answer_analysis": analysis,
            "why_wrong": "",
            "tips": "",
            "examples": [],
        }
        cur = conn.execute(
            """INSERT INTO mistakes
               (student_id, knowledge_point_id, source, stem, stem_key, type, options_json,
                student_answer, correct_answer, figure_description, figure_svg, diagram_json,
                explanation_json, explain_state, review_status, review_count,
                review_streak, last_reviewed_at, mastered_at, wrong_count, kp_pending,
                revision, created_at, updated_at)
               VALUES (?, ?, 'daily_training', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'done',
                       'open', 0, 0, NULL, NULL, 1, 0, 1, ?, ?)""",
            (
                student_id, knowledge_point_id, stem.strip(), stem_key, question_type,
                json.dumps(options, ensure_ascii=False) if options else None,
                stored_student_answer, stored_correct_answer,
                figure_description, stored_figure_svg,
                json.dumps(diagram, ensure_ascii=False) if diagram else None,
                json.dumps(explanation, ensure_ascii=False), now, now,
            ),
        )
        mistake_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO mistake_review_attempts (mistake_id, action, answer, result, created_at) "
            "VALUES (?, 'training_wrong', ?, 'wrong', ?)",
            (mistake_id, stored_student_answer, now),
        )
    return mistake_id, False


def count_pending_for_student(student_id: int) -> int:
    return get_conn().execute(
        "SELECT COUNT(*) FROM mistakes WHERE student_id = ? AND review_status != 'mastered'",
        (student_id,),
    ).fetchone()[0]


def count_mistakes_for_student(student_id: int) -> int:
    return get_conn().execute(
        "SELECT COUNT(*) FROM mistakes WHERE student_id = ?", (student_id,),
    ).fetchone()[0]


def set_knowledge_point_and_clear_pending(mistake_id: int, kp_id: int) -> None:
    conn = get_conn()
    now = time.time()
    with transaction():
        row = conn.execute(
            "SELECT m.explanation_json, kp.name AS kp_name FROM mistakes m "
            "JOIN knowledge_points kp ON kp.id = ? WHERE m.id = ?",
            (kp_id, mistake_id),
        ).fetchone()
        if not row:
            return
        explanation_json = row["explanation_json"]
        if explanation_json:
            try:
                exp = json.loads(explanation_json)
                if isinstance(exp, dict):
                    exp["knowledge_point"] = row["kp_name"]
                    explanation_json = json.dumps(exp, ensure_ascii=False)
            except ValueError:
                pass
        conn.execute(
            """UPDATE mistakes SET knowledge_point_id = ?, kp_pending = 0,
               explanation_json = ?, updated_at = ? WHERE id = ?""",
            (kp_id, explanation_json, now, mistake_id),
        )


def mark_kp_pending(mistake_id: int) -> None:
    conn = get_conn()
    with transaction():
        conn.execute("UPDATE mistakes SET kp_pending = 1 WHERE id = ?", (mistake_id,))
