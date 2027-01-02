from __future__ import annotations

import json
import time

import pytest

from app import knowledge, llm, training
from app.store import knowledge as knowledge_store
from app.store import mistakes as mistakes_store
from app.store import training as training_store

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"><rect x="10" y="10" width="30" height="30"/></svg>'


def _add_mistake(kp_id: int, stem: str, *, student_id=None, **kwargs):
    return mistakes_store.create_mistake(
        knowledge_point_id=kp_id, student_id=student_id, stem=stem,
        correct_answer="1", student_answer="2", **kwargs,
    )


def _fake_training_llm(calls: list[dict] | None = None, *, needs_figure_variant: int | None = None):
    def fake(system, user, *args, **kwargs):
        if calls is not None:
            calls.append({"system": system, "user": user})
        if "配图绘制助手" in system:
            if "空位坐标" in user:
                payload = json.loads(user.split("\n")[1])
                blanks = payload["空格列表"]
                return {
                    "svg": SVG,
                    "blanks": [
                        {
                            "id": f"b{index + 1}",
                            "label": blank["label"],
                            "x": 40 + index * 70,
                            "y": 80,
                            "width": 60,
                            "height": 40,
                            "answer": blank["answer"],
                        }
                        for index, blank in enumerate(blanks)
                    ],
                }
            return {"svg": SVG}
        if "出题老师" in system:
            payload = json.loads(user.split("\n")[1])
            kp_name = payload["知识点"]
            variant = payload.get("本题序号", 1)
            requested = payload.get("本题指定题型")
            needs = needs_figure_variant == variant
            if requested == "fill_blank":
                return {
                    "question_type": "fill_blank",
                    "stem": f"{kp_name}填空题{variant}-{time.time_ns()}：12 + ___ = 20，___ = ?",
                    "blanks": [{"label": "①", "answer": "8"}],
                    "analysis": "填空解析：20-12=8",
                    "material_used": False,
                }
            if requested == "diagram_fill":
                return {
                    "question_type": "diagram_fill",
                    "stem": f"{kp_name}图形填空题{variant}-{time.time_ns()}",
                    "diagram_description": "两个空格数阵图",
                    "blanks": [{"label": "①", "answer": "3"}, {"label": "②", "answer": "5"}],
                    "analysis": "图形解析：①=3，②=5",
                    "material_used": False,
                }
            return {
                "question_type": "single_choice",
                "stem": f"{kp_name}训练题{variant}-{time.time_ns()}",
                "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "correct_option": "A",
                "analysis": "选择 A，因为...",
                "needs_figure": needs,
                "figure_description": "3 个苹果和 2 个梨" if needs else "",
                "material_used": False,
            }
        if "知识点词典" in system:
            return {"knowledge_point_id": None, "name": "测试知识点", "aliases": [], "definition": "测试"}
        raise AssertionError(f"unexpected llm call: {system[:30]}")
    return fake

def _sync_generation(monkeypatch):
    monkeypatch.setattr(
        training, "_launch_generation",
        lambda session_id: training._run_generation(session_id),
    )


def test_daily_selection_weighting_due_and_mastered_exclusion():
    now = time.time()
    kps = {}
    for name in ("排队问题", "植树问题", "和差倍问题", "年龄问题", "周期问题", "鸡兔同笼"):
        kps[name] = knowledge_store.create_knowledge_point(name)

    # 排队 3 道到期 = 权重 6（优先于未到期 5 道的植树）
    for i in range(3):
        _add_mistake(kps["排队问题"]["id"], f"排队{i}", created_at=now - i)
    knowledge_store.reset_due_for_new_mistake(kps["排队问题"]["id"], now)

    for i in range(5):
        _add_mistake(kps["植树问题"]["id"], f"植树{i}", created_at=now - i)
    for i in range(2):
        _add_mistake(kps["和差倍问题"]["id"], f"和差{i}", created_at=now - i)
    knowledge_store.reset_due_for_new_mistake(kps["和差倍问题"]["id"], now)
    for i in range(3):
        _add_mistake(kps["年龄问题"]["id"], f"年龄{i}", created_at=now - i)
    # 周期问题：1 道到期权重 2；鸡兔同笼：2 道未到期权重 2，周期最近出错更晚
    _add_mistake(kps["周期问题"]["id"], "周期0", created_at=now - 1)
    knowledge_store.reset_due_for_new_mistake(kps["周期问题"]["id"], now)
    _add_mistake(kps["鸡兔同笼"]["id"], "鸡兔0", created_at=now - 100)
    _add_mistake(kps["鸡兔同笼"]["id"], "鸡兔1", created_at=now - 100)

    # 已掌握错题不计入待复习数量
    mastered = _add_mistake(kps["年龄问题"]["id"], "已掌握题", created_at=now)
    mistakes_store.mark_mastered(mastered["id"], now)

    ranked = knowledge_store.select_daily_knowledge_points(5, now)
    names = [item["name"] for item in ranked]
    assert names[:4] == ["排队问题", "植树问题", "和差倍问题", "年龄问题"]
    assert ranked[0]["weight"] == 6 and ranked[1]["weight"] == 5
    assert ranked[3]["weight"] == 3
    # 第 5 名由权重并列时最近出错时间决定
    assert names[4] == "周期问题"
    assert ranked[3]["pending_count"] == 3  # 排除已掌握 1 道

    all_pending = knowledge_store.select_all_pending_knowledge_points(now)
    assert len(all_pending) == 6
    # 只创建空知识点不参与选题
    knowledge_store.create_knowledge_point("空知识点")
    assert len(knowledge_store.select_all_pending_knowledge_points(now)) == 6


def test_plan_distribution():
    kps = [{"id": i + 1, "name": f"K{i}"} for i in range(5)]
    plan = training._distribute_plan(kps, 10)
    assert [item["count"] for item in plan] == [2, 2, 2, 2, 2]
    three = training._distribute_plan(kps[:3], 10)
    assert [item["count"] for item in three] == [4, 3, 3]
    one = training._distribute_plan(kps[:1], 10)
    assert [item["count"] for item in one] == [10]


def test_daily_start_answer_submit_schedule_and_archive(admin_client, monkeypatch):
    child = admin_client.post("/api/students", json={"name": "小明"}).json()
    kp_a = knowledge_store.create_knowledge_point("排队问题", definition="排队模型")
    kp_b = knowledge_store.create_knowledge_point("植树问题", definition="植树模型")
    _add_mistake(kp_a["id"], "排队旧题", student_id=child["id"])
    _add_mistake(kp_b["id"], "植树旧题", student_id=child["id"])
    # kp_a 已连续掌握 2 次，kp_a due；kp_b due
    conn = __import__("app.db", fromlist=["get_conn"]).get_conn()
    now = time.time()
    conn.execute("UPDATE knowledge_points SET streak = 2, due_at = ? WHERE id = ?", (now - 10, kp_a["id"]))
    conn.execute("UPDATE knowledge_points SET streak = 0, due_at = ? WHERE id = ?", (now - 10, kp_b["id"]))
    conn.commit()
    calls: list[dict] = []
    monkeypatch.setattr(llm, "deepseek_json", _fake_training_llm(calls, needs_figure_variant=1))
    _sync_generation(monkeypatch)

    before = admin_client.get("/api/training/daily").json()
    assert before["session"] is None and before["can_start"] is True

    started = admin_client.post("/api/training/daily/start")
    assert started.status_code == 200, started.text
    session = started.json()["session"]
    assert session["status"] == "ready"
    assert len(session["questions"]) == 10
    counts = {}
    type_counts: dict[str, int] = {}
    for q in session["questions"]:
        counts[q["knowledge_point"]] = counts.get(q["knowledge_point"], 0) + 1
        type_counts[q["question_type"]] = type_counts.get(q["question_type"], 0) + 1
        assert "correct_option" not in q
        assert "analysis" not in q
        if q["question_type"] in ("fill_blank", "diagram_fill"):
            assert q["selected_answers"] == {}
    assert counts == {"排队问题": 5, "植树问题": 5}
    assert type_counts == {"single_choice": 5, "fill_blank": 3, "diagram_fill": 2}
    # 至少一题按需配图生成 SVG（图形填空题）
    assert any(q["figure_svg"] == SVG for q in session["questions"])
    # 出题提示包含知识点判别标准、素材规则与指定题型
    assert any("知识点判别标准" in c["user"] for c in calls)
    assert {json.loads(c["user"].split("\n")[1]).get("本题指定题型") for c in calls if "出题老师" in c["system"]} == {
        "single_choice", "fill_blank", "diagram_fill",
    }

    # 同一天再次开始返回同一套
    again = admin_client.post("/api/training/daily/start").json()["session"]
    assert again["id"] == session["id"]

    # 保存草稿（第一题是单选题）
    first_id = session["questions"][0]["id"]
    assert session["questions"][0]["question_type"] == "single_choice"
    saved = admin_client.put("/api/training/daily/answers", json={"answers": {first_id: "A"}})
    assert saved.status_code == 200
    assert saved.json()["session"]["answers"] == {first_id: "A"}

    # 缺少答案不能提交
    partial = admin_client.post("/api/training/daily/submit", json={"answers": {first_id: "A"}})
    assert partial.status_code == 422

    # 按题型构造正确答案；排队全对，植树的一道选择题选错
    raw_questions = training_store.get_session(session["id"])["questions"]
    answers: dict = {}
    for q in raw_questions:
        if q["question_type"] == "single_choice":
            answers[q["id"]] = q["correct_option"]
        elif q["question_type"] == "fill_blank":
            answers[q["id"]] = {b["id"]: b["answer"] for b in q["blanks"]}
        else:
            answers[q["id"]] = {b["id"]: b["answer"] for b in q["diagram"]["blanks"]}
    wrong_raw = next(
        q for q in raw_questions
        if q["knowledge_point"] == "植树问题" and q["question_type"] == "single_choice"
    )
    answers[wrong_raw["id"]] = "B"
    submitted = admin_client.post("/api/training/daily/submit", json={"answers": answers})
    assert submitted.status_code == 200, submitted.text
    result_session = submitted.json()["session"]
    assert result_session["status"] == "submitted"
    assert result_session["result"]["correct_count"] == 9
    assert result_session["result"]["wrong_count"] == 1
    wrong_result = next(q for q in result_session["questions"] if q["id"] == wrong_raw["id"])
    assert wrong_result["is_correct"] is False
    assert wrong_result["correct_option"] == "A"
    assert wrong_result["analysis"]
    assert wrong_result["archived_mistake_id"]

    kp_a_after = knowledge_store.get_knowledge_point(kp_a["id"])
    kp_b_after = knowledge_store.get_knowledge_point(kp_b["id"])
    assert kp_a_after["streak"] == 3
    assert kp_a_after["due_at"] == pytest.approx(time.time() + 7 * 86400, abs=30)
    assert kp_b_after["streak"] == 0
    assert kp_b_after["due_at"] == pytest.approx(time.time() + 86400, abs=30)
    assert kp_b_after["due_at"] > time.time() + 3600  # 不被“新增错题立即到期”抵消

    archived_id = wrong_result["archived_mistake_id"]
    archived = mistakes_store.get_mistake(archived_id)
    assert archived["source"] == "daily_training"
    assert archived["student_answer"] == "B"
    assert archived["correct_answer"] == "A"
    assert archived["explanation"]["answer_analysis"].startswith("选择 A")
    assert archived["figure_svg"] == wrong_result["figure_svg"]

    # 不能重复提交
    assert admin_client.post("/api/training/daily/submit", json={"answers": answers}).status_code == 409
    # 当天刷新仍可看到结果
    after = admin_client.get("/api/training/daily").json()["session"]
    assert after["status"] == "submitted" and after["result"]["wrong_count"] == 1


def test_no_pending_mistakes_cannot_start_daily_or_comprehensive(admin_client, monkeypatch):
    admin_client.post("/api/students", json={"name": "小明"})
    _sync_generation(monkeypatch)
    monkeypatch.setattr(llm, "deepseek_json", _fake_training_llm())
    assert admin_client.post("/api/training/daily/start").status_code == 409
    assert admin_client.post("/api/training/comprehensive/start").status_code == 409


def test_admin_regenerate_daily_is_hidden_and_replaces_session(admin_client, monkeypatch):
    kp = knowledge_store.create_knowledge_point("排队问题")
    _add_mistake(kp["id"], "旧错题")
    monkeypatch.setattr(llm, "deepseek_json", _fake_training_llm())
    _sync_generation(monkeypatch)
    first = admin_client.post("/api/training/daily/start").json()["session"]
    regenerated = admin_client.post("/api/training/daily/regenerate")
    assert regenerated.status_code == 200, regenerated.text
    second = regenerated.json()["session"]
    assert second["id"] != first["id"]
    assert training_store.get_session(first["id"]) is None
    assert len(training_store.get_conn().execute(
        "SELECT * FROM training_sessions WHERE kind = 'daily'",
    ).fetchall()) == 1



def test_daily_wrong_question_dedupe_merges_existing_mistake():
    kp = knowledge_store.create_knowledge_point("排队问题")
    mid1, merged1 = mistakes_store.add_or_merge_training_mistake(
        knowledge_point_id=kp["id"], knowledge_point="排队问题", student_id=None,
        stem="小明前面有 3 人，后面有 2 人，一共几人？",
        options={"A": "5", "B": "6", "C": "4", "D": "7"},
        correct_option="B", selected_option="A", analysis="3+2+1=6", figure_description="", figure_svg="",
    )
    mid2, merged2 = mistakes_store.add_or_merge_training_mistake(
        knowledge_point_id=kp["id"], knowledge_point="排队问题", student_id=None,
        stem=" 小明前面有3人，后面有2人，一共几人? ",
        options={"A": "5", "B": "6", "C": "4", "D": "7"},
        correct_option="B", selected_option="C", analysis="3+2+1=6", figure_description="", figure_svg="",
    )
    assert mid1 == mid2 and merged1 is False and merged2 is True
    mistake = mistakes_store.get_mistake(mid1)
    assert mistake["wrong_count"] == 2
    assert mistake["student_answer"] == "C"
    assert len(mistake["review_attempts"]) == 2
    assert len(mistakes_store.list_mistakes(review="pending")[0]) == 1


def test_comprehensive_start_submit_no_archive_no_schedule_and_no_restart_until_submit(admin_client, monkeypatch):
    child = admin_client.post("/api/students", json={"name": "小明"}).json()
    kps = []
    for name in ("排队问题", "植树问题", "年龄问题"):
        kp = knowledge_store.create_knowledge_point(name)
        _add_mistake(kp["id"], f"{name}错题", student_id=child["id"])
        kps.append(knowledge_store.get_knowledge_point(kp["id"]))
    before_mistakes = mistakes_store.list_mistakes(limit=100)[1]
    monkeypatch.setattr(llm, "deepseek_json", _fake_training_llm())
    _sync_generation(monkeypatch)

    started = admin_client.post("/api/training/comprehensive/start")
    assert started.status_code == 200, started.text
    session = started.json()["session"]
    assert len(session["questions"]) == 3
    assert {q["knowledge_point"] for q in session["questions"]} == {"排队问题", "植树问题", "年龄问题"}
    assert all("correct_option" not in q for q in session["questions"])

    # 未提交前不能开第二套
    assert admin_client.post("/api/training/comprehensive/start").status_code == 409
    # 草稿可保存
    qid = session["questions"][0]["id"]
    saved = admin_client.put("/api/training/comprehensive/answers", json={"answers": {qid: "A"}})
    assert saved.status_code == 200 and saved.json()["session"]["answers"][qid] == "A"
    # 全部答错提交
    answers = {q["id"]: "D" for q in session["questions"]}
    submitted = admin_client.post("/api/training/comprehensive/submit", json={"answers": answers})
    assert submitted.status_code == 200, submitted.text
    result = submitted.json()["session"]
    assert result["status"] == "submitted"
    assert result["result"]["wrong_count"] == 3
    assert result["questions"][0]["correct_option"] == "A"
    assert "archived_mistake_id" not in result["questions"][0]
    # 不写入错题库、不更新到期/连续掌握
    assert mistakes_store.list_mistakes(limit=100)[1] == before_mistakes
    for before in kps:
        after = knowledge_store.get_knowledge_point(before["id"])
        assert after["streak"] == before["streak"]
        assert after["due_at"] == before["due_at"]
    # 提交后可以开新一套，旧套被替换
    second = admin_client.post("/api/training/comprehensive/start")
    assert second.status_code == 200
    assert second.json()["session"]["id"] != session["id"]
    assert training_store.get_session(session["id"]) is None


def test_training_analysis_consistency_validation():
    choice = {
        "question_type": "single_choice",
        "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
        "correct_option": "A",
        "analysis": "正确答案是 B（2），所以选 B。",
    }
    with pytest.raises(ValueError):
        training._ensure_training_consistency(choice)

    consistent = training._ensure_training_consistency({
        **choice,
        "analysis": "选择 A，因为 1 最小。",
    })
    assert consistent["analysis"].startswith("选择 A")

    missing_answer = training._ensure_training_consistency({
        **choice,
        "analysis": "因为 1 最小。",
    })
    assert missing_answer["analysis"].startswith("正确答案是 A（1）。")

    fill = {
        "question_type": "fill_blank",
        "blanks": [{"label": "①", "answer": "8"}],
        "analysis": "①=9，所以答案是 9。",
    }
    with pytest.raises(ValueError):
        training._ensure_training_consistency(fill)

    normalized_fill = training._ensure_training_consistency({
        "question_type": "fill_blank",
        "blanks": [{"label": "①", "answer": "8"}],
        "analysis": "解析：20-12=8",
    })
    assert normalized_fill["analysis"].startswith("答案：①=8。")

    diagram = {
        "question_type": "diagram_fill",
        "blanks": [{"label": "①", "answer": "3"}, {"label": "②", "answer": "5"}],
        "analysis": "解析：①=3，②=5。",
    }
    normalized_diagram = training._ensure_training_consistency(diagram)
    assert normalized_diagram["analysis"].startswith("解析：①=3，②=5")
