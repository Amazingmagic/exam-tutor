from __future__ import annotations

import io
import json

import pytest
from PIL import Image

from app import knowledge, llm, workers
from app.store import knowledge as knowledge_store
from app.store import mistakes as mistakes_store

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"><circle cx="50" cy="50" r="20"/></svg>'


def _create_child(client) -> dict:
    response = client.post("/api/students", json={"name": "小明"})
    assert response.status_code == 200, response.text
    return response.json()


def _login(client, username: str, password: str) -> None:
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text


def _make_parent(client, admin_username="test-admin", admin_password="test-password-123") -> tuple[str, str]:
    invite = client.post("/api/admin/invites", json={"max_uses": 1}).json()["code"]
    response = client.post("/api/auth/register", json={
        "username": "parent1", "password": "parent-password-123", "invite_code": invite,
    })
    assert response.status_code == 200, response.text
    _login(client, admin_username, admin_password)
    return "parent1", "parent-password-123"


def _make_student_account(client, student_id: int, admin_username="test-admin", admin_password="test-password-123") -> tuple[str, str]:
    response = client.post(f"/api/students/{student_id}/account", json={
        "username": "student1", "password": "student-password-123",
    })
    assert response.status_code == 201, response.text
    _login(client, admin_username, admin_password)
    return "student1", "student-password-123"


def _fake_normalize(name="排队问题", kp_id=None, definition="排队间隔与位置问题统一按排队模型处理"):
    def fake(system, user, *args, **kwargs):
        if "知识点词典" in system:
            return {
                "knowledge_point_id": kp_id,
                "name": name,
                "aliases": ["排队"],
                "definition": definition,
            }
        if "数学家教" in system:
            return {"explanations": {}}
        return {}
    return fake


def test_create_mistake_auto_normalizes_knowledge_point_and_resets_due(admin_client, monkeypatch):
    child = _create_child(admin_client)
    queued: list[list[int]] = []
    monkeypatch.setattr(workers, "enqueue_explanations", lambda ids, priority=1: queued.append(list(ids)) or ids)
    monkeypatch.setattr(llm, "deepseek_json", _fake_normalize("排队问题"))

    response = admin_client.post("/api/mistakes", data={
        "stem": "同学们排队，小明前面有 5 人，后面有 4 人，一共有多少人？",
        "correct_answer": "10",
        "student_answer": "9",
        "figure_description": "一排小朋友，小明在中间",
        "knowledge_point": "排队间隔",
    })
    assert response.status_code == 201, response.text
    mistake = response.json()["mistake"]
    assert mistake["knowledge_point"] == "排队问题"
    assert mistake["student_id"] == child["id"]
    assert queued and queued[0] == [mistake["id"]]

    kp = knowledge_store.find_matching("排队问题")
    assert kp is not None
    assert kp["due"] is True
    assert kp["pending_count"] == 1
    assert kp["definition"].startswith("排队间隔")

    # 再次录入同一本质知识点，AI 复用词典不新增
    second = admin_client.post("/api/mistakes", data={
        "stem": "从前往后数小红排第 3，从后往前数排第 4，队伍共几人？",
        "correct_answer": "6",
    })
    assert second.status_code == 201, second.text
    assert second.json()["mistake"]["knowledge_point"] == "排队问题"
    assert len(knowledge_store.list_knowledge_points()) == 1


def test_knowledge_normalize_reuses_existing_id_and_falls_back(monkeypatch):
    kp = knowledge_store.create_knowledge_point("排队问题", aliases=["排队"], definition="排队模型")
    seen = {}

    def fake(system, user, *args, **kwargs):
        seen["user"] = user
        return {"knowledge_point_id": kp["id"], "name": "排队间隔", "aliases": [], "definition": ""}

    monkeypatch.setattr(llm, "deepseek_json", fake)
    matched, ok = knowledge.normalize_knowledge_point("排队题", correct_answer="5")
    assert ok is True
    assert matched["id"] == kp["id"]
    assert "排队问题" in seen["user"]

    def fail(*args, **kwargs):
        raise RuntimeError("网络错误")

    monkeypatch.setattr(llm, "deepseek_json", fail)
    fallback, ok = knowledge.normalize_knowledge_point("新题", hint="排队问题")
    assert ok is False
    assert fallback["id"] == kp["id"]
    fallback2, ok = knowledge.normalize_knowledge_point("完全新题")
    assert ok is False
    assert fallback2["name"] == "未分类"


def test_mistake_permissions_edit_delete_mastered_and_student_visible(admin_client, monkeypatch):
    child = _create_child(admin_client)
    parent_user, parent_password = _make_parent(admin_client)
    student_user, student_password = _make_student_account(admin_client, child["id"])
    monkeypatch.setattr(workers, "enqueue_explanations", lambda ids, priority=1: ids)
    monkeypatch.setattr(llm, "deepseek_json", _fake_normalize("排队问题"))

    created = admin_client.post("/api/mistakes", data={
        "stem": "队伍里小明前面有 4 人，后面有 3 人，一共几人？",
        "correct_answer": "8", "student_answer": "7",
    })
    assert created.status_code == 201, created.text
    mistake_id = created.json()["mistake"]["id"]

    # 学生可以新增错题
    _login(admin_client, student_user, student_password)
    added = admin_client.post("/api/mistakes", data={
        "stem": "小明排第 2，后面还有 4 人，队伍共几人？",
        "correct_answer": "6",
    })
    assert added.status_code == 201, added.text
    student_mistake_id = added.json()["mistake"]["id"]
    assert admin_client.patch(f"/api/mistakes/{mistake_id}", json={"stem": "改题干"}).status_code == 403
    assert admin_client.delete(f"/api/mistakes/{mistake_id}").status_code == 403
    assert admin_client.patch(f"/api/mistakes/{mistake_id}", json={"knowledge_point_id": 1}).status_code == 403
    # 学生绑定同一个孩子档案，能看到该档案下全家录入的错题
    listed = admin_client.get("/api/mistakes?limit=20").json()
    ids = [q["id"] for g in listed["groups"] for q in g["questions"]]
    assert set(ids) == {mistake_id, student_mistake_id}

    # 家长可以编辑已有错题，但不能删除/标记掌握
    _login(admin_client, parent_user, parent_password)
    assert admin_client.patch(f"/api/mistakes/{mistake_id}", json={"stem": "队伍里小明前面有 5 人，后面有 3 人，一共几人？"}).status_code == 200
    assert admin_client.post(f"/api/mistakes/{mistake_id}/review", json={"action": "mastered"}).status_code == 403
    assert admin_client.delete(f"/api/mistakes/{mistake_id}").status_code == 403
    listed = admin_client.get("/api/mistakes?limit=20").json()
    assert listed["total"] == 2

    # 管理员可以标记掌握，非管理员不能重新作答绕过
    _login(admin_client, "test-admin", "test-password-123")
    mastered = admin_client.post(f"/api/mistakes/{mistake_id}/review", json={"action": "mastered"})
    assert mastered.status_code == 200, mastered.text
    assert mastered.json()["mistake"]["review"]["mastered"] is True
    assert admin_client.get("/api/mistakes?review=pending").json()["total"] == 1
    assert admin_client.get("/api/mistakes?review=mastered").json()["total"] == 1

    _login(admin_client, parent_user, parent_password)
    denied = admin_client.post(f"/api/mistakes/{mistake_id}/review", json={
        "action": "attempt", "answer": "9", "result": "wrong",
    })
    assert denied.status_code == 403

    _login(admin_client, "test-admin", "test-password-123")
    reopened = admin_client.post(f"/api/mistakes/{mistake_id}/review", json={"action": "reopen"})
    assert reopened.status_code == 200
    deleted = admin_client.delete(f"/api/mistakes/{student_mistake_id}")
    assert deleted.status_code == 200
    assert admin_client.get(f"/api/mistakes/{student_mistake_id}").status_code == 404


def test_student_only_sees_stem_of_examples_but_sees_answers_after_training(admin_client, monkeypatch):
    child = _create_child(admin_client)
    student_user, student_password = _make_student_account(admin_client, child["id"])
    monkeypatch.setattr(workers, "enqueue_explanations", lambda ids, priority=1: ids)
    monkeypatch.setattr(llm, "deepseek_json", _fake_normalize("排队问题"))
    created = admin_client.post("/api/mistakes", data={
        "stem": "队伍题", "correct_answer": "5",
    })
    mistake_id = created.json()["mistake"]["id"]
    exp = {
        "knowledge_point": "排队问题", "answer_analysis": "解析", "why_wrong": "易错", "tips": "技巧",
        "examples": [{"stem": "新题", "answer": "答案", "reasoning": "思路"}],
    }
    mistakes_store.write_explanation(mistake_id, 1, exp)
    _login(admin_client, student_user, student_password)
    got = admin_client.get(f"/api/mistakes/{mistake_id}").json()["mistake"]
    assert got["explanation"]["examples"] == [{"stem": "新题"}]
    assert "answer_analysis" in got["explanation"]


def test_admin_knowledge_point_crud_merge_and_delete_guard(admin_client, monkeypatch):
    monkeypatch.setattr(workers, "enqueue_explanations", lambda ids, priority=1: ids)
    monkeypatch.setattr(llm, "deepseek_json", _fake_normalize("排队问题"))
    kp1 = knowledge_store.create_knowledge_point("植树问题", definition="植树模型")
    kp2 = knowledge_store.create_knowledge_point("间隔问题", definition="间隔模型")
    m1 = mistakes_store.create_mistake(
        knowledge_point_id=kp1["id"], student_id=None, stem="植树题", correct_answer="3",
    )
    m2 = mistakes_store.create_mistake(
        knowledge_point_id=kp2["id"], student_id=None, stem="间隔题", correct_answer="4",
    )
    knowledge_store.reset_due_for_new_mistake(kp1["id"])
    # 构造 kp2 未到期
    import time

    from app.db import get_conn

    conn = get_conn()
    conn.execute("UPDATE knowledge_points SET due_at = ? WHERE id = ?", (time.time() + 999999, kp2["id"]))
    conn.commit()

    listed = admin_client.get("/api/admin/knowledge-points")
    assert listed.status_code == 200
    names = {item["name"] for item in listed.json()["knowledge_points"]}
    assert {"植树问题", "间隔问题"} <= names

    created = admin_client.post("/api/admin/knowledge-points", json={"name": "年龄问题", "definition": "年龄差不变"})
    assert created.status_code == 201, created.text
    new_id = created.json()["knowledge_point"]["id"]
    patched = admin_client.patch(f"/api/admin/knowledge-points/{new_id}", json={"name": "年龄差问题", "aliases": ["年龄问题"]})
    assert patched.status_code == 200
    assert patched.json()["knowledge_point"]["name"] == "年龄差问题"

    # 被错题引用的知识点不能删除
    assert admin_client.delete(f"/api/admin/knowledge-points/{kp1['id']}").status_code == 409

    merged = admin_client.post("/api/admin/knowledge-points/merge", json={
        "source_id": kp2["id"], "target_id": kp1["id"],
    })
    assert merged.status_code == 200, merged.text
    target = merged.json()["knowledge_point"]
    assert target["due"] is True
    assert target["streak"] == 0
    assert target["pending_count"] == 2
    assert mistakes_store.raw_mistake(m2["id"])["knowledge_point_id"] == kp1["id"]
    assert admin_client.delete(f"/api/admin/knowledge-points/{new_id}").status_code == 200


def test_admin_kp_change_resets_explanation_and_manual_regenerate(admin_client, monkeypatch):
    child = _create_child(admin_client)
    kp1 = knowledge_store.create_knowledge_point("知识点甲")
    kp2 = knowledge_store.create_knowledge_point("知识点乙")
    mistake = mistakes_store.create_mistake(
        knowledge_point_id=kp1["id"], student_id=child["id"], stem="测试讲解重生成",
        correct_answer="1", student_answer="0",
    )
    raw = mistakes_store.raw_mistake(mistake["id"])
    assert mistakes_store.write_explanation(
        mistake["id"], int(raw["revision"]),
        {"knowledge_point": "知识点甲", "answer_analysis": "旧讲解", "examples": []},
    )
    before = mistakes_store.get_mistake(mistake["id"])
    assert before["explain_state"] == "done"
    assert before["explanation"]["answer_analysis"] == "旧讲解"

    changed = admin_client.patch(
        f"/api/mistakes/{mistake['id']}", json={"knowledge_point_id": kp2["id"]},
    )
    assert changed.status_code == 200, changed.text
    updated = changed.json()["mistake"]
    assert updated["knowledge_point_id"] == kp2["id"]
    assert updated["knowledge_point"] == "知识点乙"
    assert updated["explanation"] is None
    assert updated["explain_state"] == "queued"
    assert updated["revision"] == before["revision"] + 1

    # 模拟 AI 新讲解生成完成，再测试手动重新生成按钮背后接口
    raw = mistakes_store.raw_mistake(mistake["id"])
    assert mistakes_store.write_explanation(
        mistake["id"], int(raw["revision"]),
        {"knowledge_point": "知识点乙", "answer_analysis": "新讲解", "examples": []},
    )
    regenerated = admin_client.post(f"/api/mistakes/{mistake['id']}/explain/regenerate")
    assert regenerated.status_code == 200, regenerated.text
    assert regenerated.json()["explain_state"] == "queued"
    after = mistakes_store.get_mistake(mistake["id"])
    assert after["explanation"] is None
    assert after["explain_state"] == "queued"
    assert after["revision"] == updated["revision"] + 1


def test_parent_cannot_manage_knowledge_points(admin_client, monkeypatch):
    _create_child(admin_client)
    parent_user, parent_password = _make_parent(admin_client)
    _login(admin_client, parent_user, parent_password)
    assert admin_client.get("/api/admin/knowledge-points").status_code == 403
    assert admin_client.post("/api/admin/knowledge-points", json={"name": "X"}).status_code == 403


def test_parent_can_manage_materials_but_student_cannot(admin_client, monkeypatch):
    child = _create_child(admin_client)
    parent_user, parent_password = _make_parent(admin_client)
    student_user, student_password = _make_student_account(admin_client, child["id"])

    def fake_material_llm(system, user, *args, **kwargs):
        if "背景素材卡" in system:
            return {
                "theme": "动画", "category": "熊出没",
                "characters": ["熊大"], "locations": ["森林"],
                "activities": ["寻宝"], "props": ["地图"],
                "mixed_backgrounds": False, "warning": "",
            }
        raise AssertionError("unexpected LLM call")

    monkeypatch.setattr(llm, "deepseek_json", fake_material_llm)
    payload = {
        "theme": "动画", "category": "熊出没",
        "characters": ["熊大"], "locations": ["森林"],
        "activities": ["寻宝"], "props": ["地图"],
        "raw_examples": "熊大在森林里找地图。",
    }

    _login(admin_client, parent_user, parent_password)
    assert admin_client.get("/api/admin/materials").json() == {"materials": []}
    extracted = admin_client.post("/api/admin/materials/extract", json={"examples_text": payload["raw_examples"]})
    assert extracted.status_code == 200, extracted.text
    assert extracted.json()["draft"]["theme"] == "动画"
    created = admin_client.post("/api/admin/materials", json=payload)
    assert created.status_code == 201, created.text
    material_id = created.json()["material"]["id"]
    patched = admin_client.patch(f"/api/admin/materials/{material_id}", json={"category": "熊出没探险"})
    assert patched.status_code == 200, patched.text
    assert patched.json()["material"]["category"] == "熊出没探险"
    assert admin_client.delete(f"/api/admin/materials/{material_id}").status_code == 200
    assert admin_client.get("/api/admin/materials").json()["materials"] == []

    _login(admin_client, student_user, student_password)
    assert admin_client.get("/api/admin/materials").status_code == 403
    assert admin_client.post("/api/admin/materials/extract", json={"examples_text": "x"}).status_code == 403
    assert admin_client.post("/api/admin/materials", json=payload).status_code == 403


def test_photo_extract_normalizes_knowledge_point_and_cleans_temp(admin_client, monkeypatch):
    _create_child(admin_client)
    monkeypatch.setattr(llm, "deepseek_json", _fake_normalize("排队问题"))

    def fake_vision(data_url, page_index, *args, **kwargs):
        return {
            "stem": "排队题", "type": "解答题", "options": None,
            "student_answer": "7", "correct_answer": "8",
            "knowledge_point": "排队位置", "figure_description": "5 个小朋友排队",
            "confidence": "high", "notes": "",
        }

    monkeypatch.setattr(llm, "vision_extract_page", fake_vision)
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), "white").save(buf, format="PNG")
    response = admin_client.post(
        "/api/mistakes/extract",
        files={"file": ("q.png", buf.getvalue(), "image/png")},
    )
    assert response.status_code == 200, response.text
    draft = response.json()["draft"]
    assert draft["knowledge_point"] == "排队问题"
    assert "knowledge_point_id" in draft
    from app.config import DATA_DIR
    assert list((DATA_DIR / "single_tmp").glob("*")) == []


def test_figure_preview_and_mistake_figure_endpoint(admin_client, monkeypatch):
    _create_child(admin_client)
    monkeypatch.setattr(workers, "enqueue_explanations", lambda ids, priority=1: ids)

    def fake_llm(system, user, *args, **kwargs):
        if "知识点词典" in system:
            return {"knowledge_point_id": None, "name": "图形题", "aliases": [], "definition": "图形"}
        if "配图绘制助手" in system:
            return {"svg": SVG}
        return {}

    monkeypatch.setattr(llm, "deepseek_json", fake_llm)
    preview = admin_client.post("/api/mistakes/figure-preview", json={"description": "3 个圆"})
    assert preview.status_code == 200
    assert preview.json()["svg"] == SVG

    created = admin_client.post("/api/mistakes", data={
        "stem": "看图数一数", "correct_answer": "3", "figure_description": "3 个圆",
    })
    mistake_id = created.json()["mistake"]["id"]
    calls = []

    def fake_svg(system, user, *args, **kwargs):
        calls.append(1)
        return {"svg": SVG}

    monkeypatch.setattr(llm, "deepseek_json", fake_svg)
    first = admin_client.post(f"/api/mistakes/{mistake_id}/figure", json={})
    assert first.status_code == 200 and first.json()["svg"] == SVG
    second = admin_client.post(f"/api/mistakes/{mistake_id}/figure", json={})
    assert second.status_code == 200 and len(calls) == 1
    forced = admin_client.post(f"/api/mistakes/{mistake_id}/figure?force=true", json={})
    assert forced.status_code == 200 and len(calls) == 2
