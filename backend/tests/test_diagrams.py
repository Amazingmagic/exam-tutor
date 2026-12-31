from __future__ import annotations

import json
import sqlite3
import time

from app import db, diagrams, llm, llm_schemas, training
from app.llm_schemas import LLMSchemaError
from app.store import knowledge as knowledge_store
from app.store import mistakes as mistakes_store
from app.store import training as training_store

DIAGRAM_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320">'
    '<rect x="10" y="10" width="460" height="300" fill="none" stroke="#334155"/>'
    '</svg>'
)


def _fake_diagram_llm(calls: list[dict] | None = None):
    def fake(system, user, *args, **kwargs):
        if calls is not None:
            calls.append({"system": system, "user": user})
        if "空位坐标" in user:
            payload = json.loads(user.split("\n")[1])
            blanks = payload["空格列表"]
            return {
                "svg": DIAGRAM_SVG,
                "blanks": [
                    {
                        "id": f"b{index + 1}",
                        "label": blank["label"],
                        "x": 20 + (index % 5) * 88,
                        "y": 30 + (index // 5) * 58,
                        "width": 60,
                        "height": 40,
                        "answer": blank["answer"],
                    }
                    for index, blank in enumerate(blanks)
                ],
            }
        if "知识点词典" in system:
            return {
                "knowledge_point_id": None,
                "name": "图形填数",
                "aliases": ["数阵图"],
                "definition": "在图形空格中填数使关系成立",
            }
        if "出题老师" in system:
            payload = json.loads(user.split("\n")[1])
            kp_name = payload["知识点"]
            variant = payload.get("本题序号", 1)
            requested = payload.get("本题指定题型")
            if requested == "diagram_fill" or (not requested and ("图形" in kp_name or "数阵" in kp_name)):
                return {
                    "question_type": "diagram_fill",
                    "stem": f"{kp_name}训练题{variant}-{time.time_ns()}",
                    "diagram_description": "三角形数阵，两个空位",
                    "blanks": [
                        {"label": "①", "answer": "3"},
                        {"label": "②", "answer": "5"},
                    ],
                    "analysis": "解析：①=3，②=5",
                    "material_used": False,
                }
            if requested == "fill_blank":
                return {
                    "question_type": "fill_blank",
                    "stem": f"{kp_name}填空题{variant}-{time.time_ns()}：12 + ___ = 20",
                    "blanks": [{"label": "①", "answer": "8"}],
                    "analysis": "解析：20-12=8",
                    "material_used": False,
                }
            return {
                "question_type": "single_choice",
                "stem": f"{kp_name}训练题{variant}-{time.time_ns()}",
                "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "correct_option": "A",
                "analysis": "选择 A",
                "needs_figure": False,
                "figure_description": "",
                "material_used": False,
            }
        if "数学家教" in system:
            return {"explanations": {}}
        raise AssertionError(f"unexpected llm call: {system[:40]}")
    return fake

def test_diagram_answer_matching_format_and_grade():
    assert diagrams.answer_matches(" ３ ", "3")
    assert diagrams.answer_matches("0.5", "1/2|0.5")
    assert diagrams.answer_matches("ABC", "abc")
    assert not diagrams.answer_matches("", "3")
    assert not diagrams.answer_matches("4", "3|5")

    diagram = {
        "svg": DIAGRAM_SVG,
        "blanks": [
            {"id": "b1", "label": "①", "x": 40, "y": 80, "width": 60, "height": 40, "answer": "3"},
            {"id": "b2", "label": "②", "x": 130, "y": 80, "width": 60, "height": 40, "answer": "5"},
        ],
    }
    stripped = diagrams.strip_diagram_answers(diagram)
    assert all("answer" not in blank for blank in stripped["blanks"])
    assert diagrams.format_diagram_answers(diagram, {"b1": "3", "b2": "4"}) == "①=3，②=4"
    assert diagrams.format_correct_answers(diagram) == "①=3，②=5"
    assert diagrams.missing_blank_labels(diagram, {"b1": "3"}) == ["②"]

    graded = diagrams.grade_diagram(diagram, {"b1": "3", "b2": "4"})
    assert graded["is_correct"] is False
    assert [item["is_correct"] for item in graded["blank_results"]] == [True, False]
    assert graded["blank_results"][1]["correct_answer"] == "5"
    assert diagrams.grade_diagram(diagram, {"b1": "3", "b2": "5"})["is_correct"] is True


def test_validate_diagram_rejects_overlap_and_missing_viewbox():
    ok = llm_schemas.validate_diagram({
        "svg": DIAGRAM_SVG,
        "blanks": [{"label": "①", "x": 40, "y": 80, "width": 60, "height": 40, "answer": "3"}],
    })
    assert ok["blanks"][0]["label"] == "①" and ok["blanks"][0]["answer"] == "3"

    for bad in (
        {"svg": DIAGRAM_SVG, "blanks": [
            {"id": "a", "x": 40, "y": 80, "width": 60, "height": 40, "answer": "1"},
            {"id": "b", "x": 50, "y": 85, "width": 60, "height": 40, "answer": "2"},
        ]},
        {"svg": '<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>', "blanks": [
            {"id": "a", "x": 1, "y": 1, "width": 4, "height": 4, "answer": "1"},
        ]},
        {"svg": DIAGRAM_SVG, "blanks": [
            {"id": "a", "x": 450, "y": 300, "width": 60, "height": 40, "answer": "1"},
        ]},
    ):
        try:
            llm_schemas.validate_diagram(bad)
        except LLMSchemaError:
            pass
        else:
            raise AssertionError("expected invalid diagram")


def test_v18_adds_diagram_column():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE mistakes (id INTEGER PRIMARY KEY)")
    db._v18(conn)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(mistakes)")}
    assert "diagram_json" in columns


def test_diagram_preview_and_mistake_crud(admin_client, monkeypatch):
    admin_client.post("/api/students", json={"name": "小明"})
    monkeypatch.setattr(llm, "deepseek_json", _fake_diagram_llm())
    started = admin_client.post("/api/mistakes/diagram-preview", json={
        "description": "三角形数阵，两个空位分别填数",
        "stem": "在图中填上合适的数",
        "answers": ["3", "5"],
    })
    assert started.status_code == 200, started.text
    diagram = started.json()["diagram"]
    assert diagram["svg"].startswith("<svg")
    assert [b["answer"] for b in diagram["blanks"]] == ["3", "5"]
    assert [b["label"] for b in diagram["blanks"]] == ["①", "②"]

    created = admin_client.post("/api/mistakes", data={
        "stem": "在图中填数，使每条线上的和相等",
        "figure_description": "三角形数阵，两个空位分别填数",
        "diagram": json.dumps(diagram),
    })
    assert created.status_code == 201, created.text
    mistake = created.json()["mistake"]
    assert mistake["type"] == "图形填空"
    assert mistake["correct_answer"] == "①=3，②=5"
    assert mistake["diagram"]["blanks"][0]["answer"] == "3"
    assert mistake["figure_svg"] == diagram["svg"]

    new_diagram = {
        "svg": DIAGRAM_SVG,
        "blanks": [
            {"id": "b1", "label": "①", "x": 40, "y": 80, "width": 60, "height": 40, "answer": "4"},
            {"id": "b2", "label": "②", "x": 130, "y": 80, "width": 60, "height": 40, "answer": "6"},
        ],
    }
    updated = admin_client.patch(f"/api/mistakes/{mistake['id']}", json={
        "diagram": new_diagram,
        "correct_answer": "①=4，②=6",
    })
    assert updated.status_code == 200, updated.text
    changed = updated.json()["mistake"]
    assert [b["answer"] for b in changed["diagram"]["blanks"]] == ["4", "6"]
    assert changed["correct_answer"] == "①=4，②=6"
    assert changed["figure_svg"] == DIAGRAM_SVG

    invalid = admin_client.patch(f"/api/mistakes/{mistake['id']}", json={
        "diagram": {"svg": DIAGRAM_SVG, "blanks": [
            {"id": "a", "x": 40, "y": 80, "width": 60, "height": 40, "answer": "1"},
            {"id": "b", "x": 50, "y": 85, "width": 60, "height": 40, "answer": "2"},
        ]},
    })
    assert invalid.status_code == 422


def test_training_diagram_generation_grade_and_archive(admin_client, monkeypatch):
    child = admin_client.post("/api/students", json={"name": "小明"}).json()
    kp = knowledge_store.create_knowledge_point("图形填数", definition="在图形中填数")
    mistakes_store.create_mistake(
        knowledge_point_id=kp["id"], student_id=child["id"], stem="旧图形填数题",
        correct_answer="①=1", student_answer="①=2",
    )
    knowledge_store.reset_due_for_new_mistake(kp["id"])
    monkeypatch.setattr(llm, "deepseek_json", _fake_diagram_llm())
    monkeypatch.setattr(training, "_launch_generation", lambda session_id: training._run_generation(session_id))

    started = admin_client.post("/api/training/daily/start")
    assert started.status_code == 200, started.text
    session = started.json()["session"]
    assert session["status"] == "ready"
    assert len(session["questions"]) == 10
    type_counts: dict[str, int] = {}
    for question in session["questions"]:
        type_counts[question["question_type"]] = type_counts.get(question["question_type"], 0) + 1
        assert "analysis" not in question
        if question["question_type"] == "diagram_fill":
            assert question["diagram"]["blanks"]
            assert all("answer" not in blank for blank in question["diagram"]["blanks"])
        if question["question_type"] == "fill_blank":
            assert question["blanks"]
            assert all("answer" not in blank for blank in question["blanks"])
    assert type_counts == {"single_choice": 5, "fill_blank": 3, "diagram_fill": 2}

    diagram_question = next(q for q in session["questions"] if q["question_type"] == "diagram_fill")
    first_blank_id = diagram_question["diagram"]["blanks"][0]["id"]
    saved = admin_client.put("/api/training/daily/answers", json={
        "answers": {diagram_question["id"]: {first_blank_id: "3"}},
    })
    assert saved.status_code == 200, saved.text
    assert saved.json()["session"]["answers"][diagram_question["id"]] == {first_blank_id: "3"}

    partial = admin_client.post("/api/training/daily/submit", json={
        "answers": {diagram_question["id"]: {first_blank_id: "3"}},
    })
    assert partial.status_code == 422

    raw_session = training_store.get_session(session["id"])
    raw_questions = raw_session["questions"]
    answers: dict = {}
    for question in raw_questions:
        if question["question_type"] == "single_choice":
            answers[question["id"]] = question["correct_option"]
        elif question["question_type"] == "fill_blank":
            answers[question["id"]] = {blank["id"]: blank["answer"] for blank in question["blanks"]}
        else:
            answers[question["id"]] = {
                blank["id"]: blank["answer"] for blank in question["diagram"]["blanks"]
            }
    wrong_diagram = next(q for q in raw_questions if q["question_type"] == "diagram_fill")
    wrong_diagram_blank = wrong_diagram["diagram"]["blanks"][1]
    answers[wrong_diagram["id"]][wrong_diagram_blank["id"]] = "99"
    wrong_fill = next(q for q in raw_questions if q["question_type"] == "fill_blank")
    wrong_fill_blank = wrong_fill["blanks"][0]
    answers[wrong_fill["id"]][wrong_fill_blank["id"]] = "99"

    submitted = admin_client.post("/api/training/daily/submit", json={"answers": answers})
    assert submitted.status_code == 200, submitted.text
    result_session = submitted.json()["session"]
    assert result_session["status"] == "submitted"
    assert result_session["result"]["correct_count"] == 8
    assert result_session["result"]["wrong_count"] == 2

    public_wrong = next(q for q in result_session["questions"] if q["id"] == wrong_diagram["id"])
    assert public_wrong["question_type"] == "diagram_fill"
    assert public_wrong["is_correct"] is False
    assert public_wrong["blank_results"][1]["is_correct"] is False
    assert public_wrong["blank_results"][1]["user_answer"] == "99"
    assert public_wrong["blank_results"][1]["correct_answer"] == wrong_diagram_blank["answer"]
    assert public_wrong["archived_mistake_id"]
    assert all("answer" not in blank for blank in public_wrong["diagram"]["blanks"])

    archived = mistakes_store.get_mistake(public_wrong["archived_mistake_id"])
    assert archived["source"] == "daily_training"
    assert archived["type"] == "图形填空"
    assert archived["diagram"]["svg"] == DIAGRAM_SVG
    assert [b["answer"] for b in archived["diagram"]["blanks"]] == ["3", "5"]
    assert archived["student_answer"].endswith("=99")
    assert archived["correct_answer"] == "①=3，②=5"
    assert archived["explanation"]["answer_analysis"].startswith("解析：")

    public_wrong_fill = next(q for q in result_session["questions"] if q["id"] == wrong_fill["id"])
    assert public_wrong_fill["question_type"] == "fill_blank"
    assert public_wrong_fill["is_correct"] is False
    assert public_wrong_fill["blank_results"][0]["correct_answer"] == "8"
    assert all("answer" not in blank for blank in public_wrong_fill["blanks"])
    archived_fill = mistakes_store.get_mistake(public_wrong_fill["archived_mistake_id"])
    assert archived_fill["type"] == "填空题"
    assert archived_fill["diagram"] is None
    assert archived_fill["student_answer"] == "①=99"
    assert archived_fill["correct_answer"] == "①=8"
    assert knowledge_store.get_knowledge_point(kp["id"])["streak"] == 0


def test_diagram_allows_more_than_eight_blanks(admin_client, monkeypatch):
    monkeypatch.setattr(llm, "deepseek_json", _fake_diagram_llm())
    answers = [str(index + 1) for index in range(10)]
    response = admin_client.post("/api/mistakes/diagram-preview", json={
        "description": "一个十空数阵图",
        "stem": "在图中填上合适的数",
        "answers": answers,
    })
    assert response.status_code == 200, response.text
    diagram = response.json()["diagram"]
    assert len(diagram["blanks"]) == 10
    assert [blank["answer"] for blank in diagram["blanks"]] == answers
    assert diagram["blanks"][0]["label"] == "①"
    assert diagram["blanks"][9]["label"] == "⑩"


def test_validate_diagram_supports_wide_canvas():
    wide_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 320"><rect x="10" y="10" width="700" height="300" fill="none" stroke="#334155"/></svg>'
    diagram = llm_schemas.validate_diagram({
        "svg": wide_svg,
        "blanks": [
            {"label": "①", "x": 600, "y": 100, "width": 56, "height": 36, "answer": "3"},
        ],
    })
    assert diagram["blanks"][0]["label"] == "①"
    assert diagram["blanks"][0]["x"] == 600
