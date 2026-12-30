from __future__ import annotations

import sqlite3
import time

from ..db import get_conn, transaction


def create_student(user_id: int, name: str, grade: str | None = None) -> dict:
    conn = get_conn()
    with transaction():
        if conn.execute(
            "SELECT 1 FROM students WHERE name = ? COLLATE NOCASE", (name,),
        ).fetchone():
            raise sqlite3.IntegrityError("duplicate student name")
        cur = conn.execute(
            """INSERT INTO students (user_id, name, is_self, grade, created_at)
               VALUES (?, ?, 0, ?, ?)""",
            (user_id, name, grade, time.time()),
        )
    return get_student(cur.lastrowid)  # type: ignore[return-value]


def get_student(student_id: int) -> dict | None:
    row = get_conn().execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    return dict(row) if row else None


def list_students(user_id: int | None = None) -> list[dict]:
    where = "WHERE s.user_id = ?" if user_id is not None else ""
    params: tuple = (user_id,) if user_id is not None else ()
    rows = get_conn().execute(
        """SELECT s.*,
                  (SELECT COUNT(*) FROM mistakes m WHERE m.student_id = s.id) AS mistake_count,
                  (SELECT COUNT(*) FROM mistakes m WHERE m.student_id = s.id
                     AND m.review_status != 'mastered') AS pending_count,
                  u.username AS account_username
           FROM students s LEFT JOIN users u ON u.student_id = s.id
           """ + where + """
           GROUP BY s.id ORDER BY s.created_at""",
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def rename_student(student_id: int, name: str, grade: str | None = None,
                   update_grade: bool = False) -> None:
    conn = get_conn()
    with transaction():
        if conn.execute(
            "SELECT 1 FROM students WHERE name = ? COLLATE NOCASE AND id != ?",
            (name, student_id),
        ).fetchone():
            raise sqlite3.IntegrityError("duplicate student name")
        conn.execute("UPDATE students SET name = ? WHERE id = ?", (name, student_id))
        if update_grade:
            conn.execute("UPDATE students SET grade = ? WHERE id = ?", (grade, student_id))


def delete_student(student_id: int) -> None:
    conn = get_conn()
    with transaction():
        if conn.execute("SELECT 1 FROM mistakes WHERE student_id = ? LIMIT 1", (student_id,)).fetchone():
            raise sqlite3.IntegrityError("student has mistakes")
        conn.execute("DELETE FROM users WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
