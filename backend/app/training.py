"""今日强化与综合突击：选题、AI 出题、草稿保存与判卷。"""
from __future__ import annotations

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import diagrams, figures, llm, llm_schemas, prompts, store
from .db import transaction
from .store import knowledge as knowledge_store
from .store import mistakes as mistakes_store
from .store import training as training_store

logger = logging.getLogger(__name__)

DAILY_COUNT = 10
DAILY_KP_LIMIT = 5
GENERATION_WORKERS = 4
# 今日强化固定题型配比：5 道选择题、3 道填空题、2 道图形填空题
DAILY_QUESTION_TYPES = [
    "single_choice", "fill_blank", "single_choice", "diagram_fill", "single_choice",
    "fill_blank", "single_choice", "diagram_fill", "fill_blank", "single_choice",
]

_daily_lock = threading.Lock()
_comprehensive_lock = threading.Lock()
_submit_lock = threading.Lock()


class TrainingError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


_CHOICE_CONCLUSION_PATTERNS = (
    re.compile(r"正确答案(?:是|为|应选|选|[:：])?\s*[（(]?\s*([A-D])(?![A-Za-z])"),
    re.compile(r"(?:答案|应选|故选|选择|选)\s*[:：]?\s*[（(]?\s*([A-D])(?![A-Za-z])"),
    re.compile(r"([A-D])\s*(?:项)?\s*(?:是|为)?\s*正确"),
)


def _ensure_training_consistency(data: dict) -> dict:
    """校验并补全解析，保证判分答案与解析结论一致，避免前后矛盾。"""
    analysis = str(data.get("analysis") or "").strip()
    if data["question_type"] == "single_choice":
        correct = str(data["correct_option"])
        mentioned: set[str] = set()
        for pattern in _CHOICE_CONCLUSION_PATTERNS:
            for match in pattern.finditer(analysis):
                mentioned.add(match.group(1).upper())
        conflicts = sorted(letter for letter in mentioned if letter != correct)
        if conflicts:
            raise ValueError(
                f"解析结论与正确答案不一致：correct_option={correct}，解析提到 {conflicts}"
            )
        if correct not in mentioned:
            option_text = (data.get("options") or {}).get(correct, "")
            prefix = f"正确答案是 {correct}（{option_text}）。"
            analysis = f"{prefix}{analysis}".strip()
        data["analysis"] = analysis
        return data

    if data["question_type"] in ("fill_blank", "diagram_fill"):
        blanks = data.get("blanks") or []
        matched_labels: set[str] = set()
        for blank in blanks:
            label = str(blank.get("label") or "")
            answer = str(blank.get("answer") or "")
            if not label:
                continue
            pattern = re.compile(
                re.escape(label)
                + r"[号]?\s*(?:处|空|格|内|里|中)?\s*(?:=|＝|为|是|填|应填|[:：])\s*"
                + r"([^\s，。；,;、（）()]+)"
            )
            for match in pattern.finditer(analysis):
                matched_labels.add(label)
                if not diagrams.answer_matches(match.group(1), answer):
                    raise ValueError(
                        f"解析中 {label}={match.group(1)} 与标准答案 {answer} 不一致"
                    )
        if len(matched_labels) < len(blanks):
            canonical = "，".join(
                f"{blank.get('label') or ''}={blank.get('answer') or ''}"
                for blank in blanks
            )
            prefix = f"答案：{canonical}。"
            analysis = f"{prefix}{analysis}".strip()
        data["analysis"] = analysis
        return data

    data["analysis"] = analysis
    return data


def _daily_question_types(count: int) -> list[str]:
    return [DAILY_QUESTION_TYPES[index % len(DAILY_QUESTION_TYPES)] for index in range(count)]


def _question_type(question: dict) -> str:
    explicit = question.get("question_type")
    if explicit in ("single_choice", "fill_blank", "diagram_fill"):
        return str(explicit)
    if question.get("diagram"):
        return "diagram_fill"
    if question.get("blanks") and not question.get("options"):
        return "fill_blank"
    return "single_choice"


def _is_diagram_question(question: dict) -> bool:
    return _question_type(question) == "diagram_fill"


def _is_blanks_question(question: dict) -> bool:
    return _question_type(question) in ("diagram_fill", "fill_blank")


def _question_blanks(question: dict) -> dict:
    if _question_type(question) == "diagram_fill":
        return question.get("diagram") or {}
    return {"blanks": question.get("blanks") or []}


def _resolve_student_id(user: dict) -> int | None:
    if user.get("role") == "student":
        return user.get("student_id")
    students = store.list_students()
    return int(students[0]["id"]) if students else None


def _distribute_plan(kps: list[dict], total: int) -> list[dict]:
    if not kps:
        return []
    base, rem = divmod(total, len(kps))
    plan = []
    for index, kp in enumerate(kps):
        count = base + (1 if index < rem else 0)
        if count <= 0:
            continue
        plan.append({
            "knowledge_point_id": int(kp["id"]),
            "knowledge_point": kp["name"],
            "definition": kp.get("definition") or "",
            "count": count,
        })
    return plan


def start_daily(user: dict, *, regenerate: bool = False) -> dict:
    day = training_store.today_key()
    now = time.time()
    with _daily_lock:
        existing = training_store.get_daily_session(day)
        if existing and not regenerate:
            if existing["status"] in ("generating", "ready", "submitted"):
                return existing
            training_store.delete_session(existing["id"])
        elif existing and regenerate:
            training_store.delete_session(existing["id"])
        training_store.delete_other_daily(day)
        kps = knowledge_store.select_daily_knowledge_points(DAILY_KP_LIMIT, now)
        if not kps:
            raise TrainingError("暂无待复习错题，无法开始今日强化", 409)
        plan = _distribute_plan(kps, DAILY_COUNT)
        session = training_store.create_session(
            kind="daily", day=day, plan=plan, created_by=user["id"], now=now,
        )
    _launch_generation(session["id"])
    return training_store.get_session(session["id"]) or session


def start_comprehensive(user: dict) -> dict:
    now = time.time()
    with _comprehensive_lock:
        existing = training_store.get_comprehensive_session()
        if existing:
            if existing["status"] in ("generating", "ready"):
                raise TrainingError("请先完成当前综合突击训练", 409)
            training_store.delete_session(existing["id"])
        kps = knowledge_store.select_all_pending_knowledge_points(now)
        if not kps:
            raise TrainingError("暂无待复习错题，无法开始综合突击训练", 409)
        plan = _distribute_plan(kps, len(kps))
        session = training_store.create_session(
            kind="comprehensive", day="", plan=plan, created_by=user["id"], now=now,
        )
    _launch_generation(session["id"])
    return training_store.get_session(session["id"]) or session


def _launch_generation(session_id: str) -> None:
    thread = threading.Thread(
        target=_run_generation, args=(session_id,),
        name=f"training-gen-{session_id[:6]}", daemon=True,
    )
    thread.start()


def _pick_materials(total: int) -> list[dict | None]:
    materials = store.list_materials()
    if not materials:
        return [None] * total
    out: list[dict | None] = []
    used: set[int] = set()
    for _ in range(total):
        material = store.pick_material(materials, exclude_ids=used)
        if material:
            out.append(material)
            used.add(int(material["id"]))
            if len(used) >= len(materials):
                used.clear()
        else:
            out.append(None)
    return out


def _generate_one(
    index: int, kp: dict, material: dict | None, samples: list[dict],
    question_type: str | None = None,
) -> dict:
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            res = llm.deepseek_json(
                prompts.TRAINING_QUESTION_SYSTEM,
                prompts.training_question_user(
                    kp, material=material, sample_mistakes=samples,
                    variant=index + attempt + 1, question_type=question_type,
                ),
                max_tokens=3000,
            )
            data = llm_schemas.validate_training_question(res)
            data = _ensure_training_consistency(data)
            if question_type and data["question_type"] != question_type:
                raise ValueError(
                    f"指定题型 {question_type}，但模型返回 {data['question_type']}"
                )
            if data["question_type"] == "diagram_fill":
                diagram = data.get("diagram")
                if not diagram:
                    diagram = diagrams.generate_diagram_fill(
                        data["diagram_description"], data["stem"], data["blanks"],
                    )
                return {
                    "id": f"q{index + 1}",
                    "index": index,
                    "knowledge_point_id": int(kp["knowledge_point_id"]),
                    "knowledge_point": kp["knowledge_point"],
                    "question_type": "diagram_fill",
                    "stem": data["stem"],
                    "options": {},
                    "correct_option": "",
                    "analysis": data["analysis"],
                    "needs_figure": True,
                    "figure_description": data["diagram_description"],
                    "figure_svg": diagram["svg"],
                    "diagram": diagram,
                    "blanks": [],
                    "material_used": data["material_used"],
                }
            if data["question_type"] == "fill_blank":
                blanks = [
                    {"id": f"b{blank_index + 1}", "label": blank["label"], "answer": blank["answer"]}
                    for blank_index, blank in enumerate(data["blanks"])
                ]
                return {
                    "id": f"q{index + 1}",
                    "index": index,
                    "knowledge_point_id": int(kp["knowledge_point_id"]),
                    "knowledge_point": kp["knowledge_point"],
                    "question_type": "fill_blank",
                    "stem": data["stem"],
                    "options": {},
                    "correct_option": "",
                    "analysis": data["analysis"],
                    "needs_figure": False,
                    "figure_description": "",
                    "figure_svg": "",
                    "diagram": None,
                    "blanks": blanks,
                    "material_used": data["material_used"],
                }
            figure_svg = ""
            if data["needs_figure"] and data["figure_description"]:
                try:
                    figure_svg = figures.generate_figure_svg(
                        data["figure_description"], data["stem"],
                    )
                except Exception:  # noqa: BLE001 - 配图失败不影响选择题
                    logger.exception("训练题配图生成失败 index=%s", index)
            return {
                "id": f"q{index + 1}",
                "index": index,
                "knowledge_point_id": int(kp["knowledge_point_id"]),
                "knowledge_point": kp["knowledge_point"],
                "question_type": "single_choice",
                "stem": data["stem"],
                "options": data["options"],
                "correct_option": data["correct_option"],
                "analysis": data["analysis"],
                "needs_figure": data["needs_figure"],
                "figure_description": data["figure_description"],
                "figure_svg": figure_svg,
                "diagram": None,
                "blanks": [],
                "material_used": data["material_used"],
            }
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logger.warning("训练题生成校验失败 index=%s attempt=%s: %s", index, attempt + 1, exc)
    raise RuntimeError(f"题目生成失败：{last_error}")


def _run_generation(session_id: str) -> None:
    try:
        session = training_store.get_session(session_id)
        if not session or session["status"] != "generating":
            return
        plan = session.get("plan") or []
        slots: list[dict] = []
        for item in plan:
            for _ in range(int(item.get("count") or 0)):
                slots.append(item)
        if not slots:
            raise RuntimeError("没有可出题的知识点")
        materials = _pick_materials(len(slots))
        samples_by_kp = {
            int(item["knowledge_point_id"]): mistakes_store.list_all_mistakes_for_ai(
                int(item["knowledge_point_id"]),
            )
            for item in plan
        }
        questions: list[dict | None] = [None] * len(slots)
        forced_types: list[str | None] = (
            list(_daily_question_types(len(slots))) if session.get("kind") == "daily"
            else [None] * len(slots)
        )
        with ThreadPoolExecutor(max_workers=GENERATION_WORKERS) as pool:
            futures = {}
            for index, (slot, material) in enumerate(zip(slots, materials)):
                kp = {
                    "knowledge_point_id": int(slot["knowledge_point_id"]),
                    "knowledge_point": slot["knowledge_point"],
                    "name": slot["knowledge_point"],
                    "definition": slot.get("definition") or "",
                }
                future = pool.submit(
                    _generate_one, index, kp, material,
                    samples_by_kp.get(int(slot["knowledge_point_id"]), []),
                    forced_types[index],
                )
                futures[future] = index
            for future, index in futures.items():
                questions[index] = future.result()
        clean_questions = [item for item in questions if item is not None]
        if len(clean_questions) != len(slots):
            raise RuntimeError("生成题目数量不完整")
        training_store.mark_ready(session_id, clean_questions)
    except Exception as exc:  # noqa: BLE001
        logger.exception("训练题生成失败 session=%s", session_id)
        training_store.mark_failed(session_id, str(exc) or "训练题生成失败")


def _normalize_answers(questions: list[dict], answers: dict | None) -> dict:
    if not isinstance(answers, dict):
        raise TrainingError("答案格式不正确", 422)
    by_id = {str(q["id"]): q for q in questions}
    clean: dict = {}
    for qid, raw in answers.items():
        key = str(qid)
        question = by_id.get(key)
        if question is None:
            continue
        if _is_blanks_question(question):
            if raw is None or raw == "":
                continue
            if not isinstance(raw, dict):
                raise TrainingError("填空答案格式不正确", 422)
            blanks_source = _question_blanks(question)
            valid_ids = {str(b.get("id")) for b in blanks_source.get("blanks") or []}
            values: dict[str, str] = {}
            for blank_id, text in raw.items():
                bid = str(blank_id)
                if bid not in valid_ids:
                    continue
                if isinstance(text, (dict, list, bool)):
                    raise TrainingError("单个空的答案格式不正确", 422)
                value = str(text or "").strip()
                if len(value) > 60:
                    raise TrainingError("单个空答案不能超过 60 字", 422)
                if value:
                    values[bid] = value
            if values:
                clean[key] = values
        else:
            value = str(raw or "").strip().upper()
            if value not in ("A", "B", "C", "D"):
                raise TrainingError("选项不合法", 422)
            clean[key] = value
    return clean


def save_answers(session_id: str, answers: dict[str, str]) -> dict:
    session = training_store.get_session(session_id)
    if not session:
        raise TrainingError("训练不存在", 404)
    if session["status"] != "ready":
        raise TrainingError("当前训练已提交或尚未准备好", 409)
    clean = _normalize_answers(session.get("questions") or [], answers)
    updated = training_store.save_answers(session_id, clean)
    return updated or session


def _public_questions_and_result(session: dict) -> tuple[list[dict], dict | None]:
    questions = session.get("questions") or []
    answers = session.get("answers") or {}
    submitted = session.get("status") == "submitted"
    result = session.get("result") if submitted else None
    per_question = {}
    if result:
        for item in result.get("questions") or []:
            per_question[str(item.get("id"))] = item
    out = []
    for q in questions:
        item = dict(q)
        qid = str(q["id"])
        qtype = _question_type(q)
        item["question_type"] = qtype
        blanks_question = _is_blanks_question(q)
        if qtype == "diagram_fill":
            item["diagram"] = diagrams.strip_diagram_answers(q.get("diagram") or {})
        elif qtype == "fill_blank":
            item["blanks"] = [
                {key: value for key, value in blank.items() if key != "answer"}
                for blank in q.get("blanks") or []
            ]
        if blanks_question:
            selected_answers = answers.get(qid)
            item["selected_answers"] = selected_answers if isinstance(selected_answers, dict) else {}
        else:
            item["selected_option"] = answers.get(qid)
        if submitted:
            detail = per_question.get(qid, {})
            item["is_correct"] = bool(detail.get("is_correct"))
            if blanks_question and detail.get("blank_results"):
                item["blank_results"] = detail["blank_results"]
            if detail.get("archived_mistake_id"):
                item["archived_mistake_id"] = detail["archived_mistake_id"]
            if detail.get("merged"):
                item["archived_merged"] = True
        else:
            item.pop("correct_option", None)
            item.pop("analysis", None)
            item.pop("needs_figure", None)
        out.append(item)
    return out, result


def public_session(session: dict) -> dict:
    questions, result = _public_questions_and_result(session)
    return {
        "id": session["id"],
        "kind": session["kind"],
        "day": session["day"],
        "status": session["status"],
        "error": session.get("error"),
        "created_at": session["created_at"],
        "updated_at": session["updated_at"],
        "submitted_at": session.get("submitted_at"),
        "questions": questions,
        "answers": session.get("answers") or {},
        "result": result,
    }


def submit_session(session_id: str, answers: dict[str, str], user: dict) -> dict:
    with _submit_lock:
        session = training_store.get_session(session_id)
        if not session:
            raise TrainingError("训练不存在", 404)
        if session["status"] == "submitted":
            raise TrainingError("这套训练已经提交，不能重复提交", 409)
        if session["status"] != "ready":
            raise TrainingError("训练尚未准备好或已失败", 409)
        questions = session.get("questions") or []
        clean = _normalize_answers(questions, answers)
        missing = [str(q["id"]) for q in questions if str(q["id"]) not in clean]
        if missing:
            raise TrainingError("请完成全部题目后再提交", 422)

        per_question: list[dict] = []
        correct_count = 0
        for q in questions:
            qid = str(q["id"])
            if _is_blanks_question(q):
                selected = clean.get(qid)
                if not isinstance(selected, dict):
                    raise TrainingError("请填写所有空格后再提交", 422)
                blanks_source = _question_blanks(q)
                missing_labels = diagrams.missing_blank_labels(blanks_source, selected)
                if missing_labels:
                    raise TrainingError(f"请填写所有空格后再提交（还缺：{'、'.join(missing_labels)}）", 422)
                graded = diagrams.grade_diagram(blanks_source, selected)
                is_correct = bool(graded["is_correct"])
                if is_correct:
                    correct_count += 1
                per_question.append({
                    "id": qid,
                    "question_type": _question_type(q),
                    "selected_answers": graded["selected_answers"],
                    "blank_results": graded["blank_results"],
                    "is_correct": is_correct,
                })
                continue
            selected = clean[qid]
            is_correct = selected == q["correct_option"]
            if is_correct:
                correct_count += 1
            per_question.append({
                "id": qid,
                "question_type": "single_choice",
                "selected_option": selected,
                "correct_option": q["correct_option"],
                "is_correct": is_correct,
            })
        total = len(questions)
        result = {
            "total": total,
            "correct_count": correct_count,
            "wrong_count": total - correct_count,
            "score_percent": round(correct_count / total * 100) if total else 0,
            "questions": per_question,
        }

        if session["kind"] == "daily":
            by_kp: dict[int, list[dict]] = {}
            for q, detail in zip(questions, per_question):
                detail["_question"] = q
                by_kp.setdefault(int(q["knowledge_point_id"]), []).append(detail)
            student_id = _resolve_student_id(user)
            now = time.time()
            try:
                with transaction():
                    for kp_id, details in by_kp.items():
                        all_correct = all(item["is_correct"] for item in details)
                        knowledge_store.apply_training_result(kp_id, all_correct, now)
                        if not all_correct:
                            for item in details:
                                if item["is_correct"]:
                                    continue
                                q = item["_question"]
                                if _is_blanks_question(q):
                                    selected_answers = item.get("selected_answers") or {}
                                    blanks_source = _question_blanks(q)
                                    is_diagram = _question_type(q) == "diagram_fill"
                                    mistake_id, merged = mistakes_store.add_or_merge_training_mistake(
                                        knowledge_point_id=kp_id,
                                        knowledge_point=q["knowledge_point"],
                                        student_id=student_id,
                                        stem=q["stem"],
                                        diagram=q.get("diagram") if is_diagram else None,
                                        mistake_type="图形填空" if is_diagram else "填空题",
                                        student_answer_text=diagrams.format_diagram_answers(
                                            blanks_source, selected_answers,
                                        ),
                                        correct_answer_text=diagrams.format_correct_answers(
                                            blanks_source,
                                        ),
                                        analysis=q.get("analysis") or "",
                                        figure_description=q.get("figure_description") or "",
                                        figure_svg=q.get("figure_svg") or "",
                                        now=now,
                                    )
                                else:
                                    mistake_id, merged = mistakes_store.add_or_merge_training_mistake(
                                        knowledge_point_id=kp_id,
                                        knowledge_point=q["knowledge_point"],
                                        student_id=student_id,
                                        stem=q["stem"],
                                        options=q["options"],
                                        correct_option=q["correct_option"],
                                        selected_option=item["selected_option"],
                                        analysis=q.get("analysis") or "",
                                        figure_description=q.get("figure_description") or "",
                                        figure_svg=q.get("figure_svg") or "",
                                        now=now,
                                    )
                                item["archived_mistake_id"] = mistake_id
                                item["merged"] = merged
                    for item in per_question:
                        item.pop("_question", None)
                    updated = training_store.mark_submitted(session_id, clean, result, now)
            except Exception:
                logger.exception("今日强化提交处理失败 session=%s", session_id)
                raise
        else:
            updated = training_store.mark_submitted(session_id, clean, result, time.time())
        if not updated:
            raise TrainingError("提交状态已变化，请刷新后重试", 409)
        return updated
