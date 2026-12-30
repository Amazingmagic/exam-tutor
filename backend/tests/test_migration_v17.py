from __future__ import annotations

import json
import sqlite3

from app import db


def test_v17_migrates_single_mistakes_and_drops_old_tables():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, role TEXT, created_at REAL);
        CREATE TABLE students (id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, is_self INTEGER, grade TEXT, created_at REAL);
        CREATE TABLE papers (id TEXT PRIMARY KEY, user_id INTEGER, title TEXT, status TEXT, created_at REAL);
        CREATE TABLE jobs (id TEXT PRIMARY KEY, user_id INTEGER, paper_id TEXT, student_id INTEGER, title TEXT, meta_json TEXT, stats_json TEXT, status TEXT, created_at REAL);
        CREATE TABLE questions (
            id INTEGER PRIMARY KEY, job_id TEXT, qid TEXT, number TEXT, section TEXT, type TEXT,
            stem TEXT, options_json TEXT, passage TEXT, student_answer TEXT, correct_answer TEXT,
            status TEXT, knowledge_point TEXT, explanation_json TEXT, explain_state TEXT,
            review_status TEXT, review_count INTEGER, review_streak INTEGER,
            last_reviewed_at REAL, mastered_at REAL, revision INTEGER, figure_description TEXT, figure_svg TEXT
        );
        CREATE TABLE review_attempts (
            id INTEGER PRIMARY KEY, question_pk INTEGER, job_id TEXT, qid TEXT,
            action TEXT, answer TEXT, result TEXT, interval_days INTEGER, next_review_at REAL, created_at REAL
        );
        CREATE TABLE chat_messages (id INTEGER PRIMARY KEY, job_id TEXT, qid TEXT, role TEXT, content TEXT, created_at REAL);
        CREATE TABLE paper_questions (id INTEGER PRIMARY KEY);
        CREATE TABLE paper_files (id TEXT PRIMARY KEY);
        CREATE TABLE paper_question_tombstones (paper_id TEXT, qid TEXT);
        CREATE TABLE task_runs (id TEXT PRIMARY KEY);
        CREATE TABLE idempotency_keys (key TEXT);
    """)
    conn.execute("INSERT INTO users VALUES (1, 'admin', 'h', 'admin', 1)")
    conn.execute("INSERT INTO students VALUES (1, 1, '小明', 0, NULL, 1)")
    conn.execute("INSERT INTO papers VALUES ('p1', 1, '卷', 'ready', 1)")
    conn.execute("INSERT INTO jobs VALUES ('j1', 1, 'p1', 1, '单题错题', ?, '{}', 'done', 10)", (json.dumps({"single_mistake": True}),))
    conn.execute("INSERT INTO jobs VALUES ('j2', 1, 'p1', 1, '整卷', '{}', '{}', 'done', 11)")
    exp = json.dumps({"knowledge_point": "排队间隔计数", "answer_analysis": "解析", "examples": []}, ensure_ascii=False)
    conn.execute("""INSERT INTO questions (id, job_id, qid, stem, student_answer, correct_answer, status, knowledge_point,
                    explanation_json, explain_state, review_status, review_count, review_streak, revision, figure_description, figure_svg)
                    VALUES (1, 'j1', 'q1', '排队题 1', '7', '8', 'wrong', '排队间隔计数', ?, 'done', 'open', 2, 1, 3, '图描述', '<svg/>')""", (exp,))
    conn.execute("""INSERT INTO questions (id, job_id, qid, stem, student_answer, correct_answer, status, knowledge_point,
                    explanation_json, explain_state, review_status, review_count, review_streak, revision)
                    VALUES (2, 'j1', 'q2', '排队题 2', '4', '5', 'wrong', '排队问题（含自身位置）', NULL, 'none', 'mastered', 0, 0, 1)""")
    conn.execute("INSERT INTO questions (id, job_id, qid, stem, status, knowledge_point) VALUES (3, 'j2', 'q3', '整卷题', 'wrong', '加法')")
    conn.execute("INSERT INTO review_attempts VALUES (1, 1, 'j1', 'q1', 'attempt', '8', 'correct', 3, 1, 20)")
    conn.execute("INSERT INTO chat_messages VALUES (1, 'j1', 'q1', 'user', '为什么', 30)")
    conn.execute("INSERT INTO task_runs VALUES ('t1')")
    conn.execute("INSERT INTO idempotency_keys VALUES ('k1')")

    db._v17(conn)

    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    for old in ("papers", "jobs", "questions", "paper_questions", "review_attempts", "chat_messages"):
        assert old not in tables
    for new in ("knowledge_points", "mistakes", "mistake_review_attempts", "mistake_chat_messages", "training_sessions"):
        assert new in tables
    kps = conn.execute("SELECT id, name, streak, due_at FROM knowledge_points ORDER BY id").fetchall()
    assert [row["name"] for row in kps] == ["排队问题"]
    mistakes = conn.execute("SELECT * FROM mistakes ORDER BY id").fetchall()
    assert len(mistakes) == 2  # 整卷题丢弃
    first = dict(mistakes[0])
    assert first["student_id"] == 1
    assert first["explanation_json"] and "排队问题" in first["explanation_json"]
    assert first["review_count"] == 2 and first["figure_svg"] == "<svg/>"
    assert dict(mistakes[1])["review_status"] == "mastered"
    assert conn.execute("SELECT COUNT(*) FROM mistake_review_attempts").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM mistake_chat_messages").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM task_runs").fetchone()[0] == 0
