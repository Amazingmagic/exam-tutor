"""错题本：拍照识别/手动添加、编辑、删除、图片、讲解、举一反三与复习。"""
from __future__ import annotations

import json
import logging
import shutil

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import auth, diagrams, figures, knowledge, llm, llm_schemas, pdf_utils, prompts, security, store, workers
from ..config import DATA_DIR
from ..models import DiagramPreviewRequest, FigurePreviewRequest, MistakeUpdateRequest, ReviewRequest
from ..store import knowledge as knowledge_store
from ..store import mistakes as mistakes_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/mistakes", tags=["mistakes"])
TMP_DIR = DATA_DIR / "single_tmp"


def _clean_optional(value: str | None, limit: int, label: str) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if len(text) > limit:
        raise HTTPException(422, f"{label}不能超过 {limit} 字")
    return text


def _clean_options(raw: str | dict | None) -> dict[str, str] | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise HTTPException(422, "选项格式不正确") from None
    if not isinstance(raw, dict):
        raise HTTPException(422, "选项格式不正确")
    normalized: dict[str, str] = {}
    for key, value in raw.items():
        label = str(key).strip()
        text = str(value).strip()
        if not label or len(label) > 10:
            raise HTTPException(422, "选项标签不合法")
        if len(text) > 6000:
            raise HTTPException(422, "单个选项内容过长")
        if label and text:
            normalized[label] = text
        if len(normalized) > 40:
            raise HTTPException(422, "选项数量过多")
    return normalized or None


def _clean_diagram(raw: str | dict | None) -> dict | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise HTTPException(422, "图形填空数据格式不正确") from None
    try:
        return llm_schemas.validate_diagram(raw)
    except llm_schemas.LLMSchemaError as exc:
        raise HTTPException(422, f"图形填空数据不合法：{exc}") from exc


def _resolve_student_id(user: dict) -> int | None:
    if user["role"] == "student":
        return user.get("student_id")
    students = store.list_students()
    return int(students[0]["id"]) if students else None


def _public(mistake: dict | None, user: dict) -> dict | None:
    if not mistake:
        return mistake
    filtered = auth.filter_mistake_for_user(mistake, user)
    if not filtered:
        return filtered
    out = dict(filtered)
    out.pop("stem_key", None)
    out.pop("kp_pending", None)
    return out


# ---------------------------------------------------------------------------
# 拍照识别 / 配图预览（静态路径必须在 /{mistake_id} 之前）
# ---------------------------------------------------------------------------

@router.post("/extract")
async def extract_mistake(
    file: UploadFile = File(...),
    user: dict = Depends(auth.get_current_user),
):
    security.hit(f"mistake-extract:{user['id']}", 20, 3600, "识别过于频繁，请稍后再试")
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    import uuid

    token = uuid.uuid4().hex[:12]
    stem_path = TMP_DIR / token
    workdir = TMP_DIR / (token + "_work")
    try:
        saved, _ = await security.save_upload(file, stem_path, allow_pdf=False, allow_image=True)
        page = await run_in_threadpool(pdf_utils.photo_to_page, saved, workdir, 1)
        data_url = pdf_utils.image_to_data_url(page)
        draft = await run_in_threadpool(
            llm.vision_extract_page,
            data_url, 1,
            prompts.SINGLE_MISTAKE_VISION_SYSTEM,
            prompts.single_mistake_vision_user(),
            4000,
        )
        draft.pop("page", None)
        kp, _ok = await run_in_threadpool(
            knowledge.normalize_knowledge_point,
            draft.get("stem") or "",
            correct_answer=draft.get("correct_answer"),
            options=draft.get("options"),
            hint=draft.get("knowledge_point"),
        )
        draft["knowledge_point"] = kp["name"]
        draft["knowledge_point_id"] = kp["id"]
        return {"draft": draft}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("单题错题识别失败")
        raise HTTPException(502, "AI 识别失败，请稍后重试或改用手动填写") from exc
    finally:
        for path in TMP_DIR.glob(token + "*"):
            try:
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)
            except OSError:
                pass


@router.post("/figure-preview")
def preview_figure(
    req: FigurePreviewRequest, user: dict = Depends(auth.get_current_user),
):
    security.hit(f"figure-preview:{user['id']}", 30, 3600, "生成配图过于频繁，请稍后再试")
    description = req.description.strip()
    if not description:
        raise HTTPException(422, "请先填写配图描述")
    try:
        data = llm.deepseek_json(
            prompts.FIGURE_SVG_SYSTEM,
            prompts.figure_svg_user(description, (req.stem or "").strip()),
            max_tokens=8000,
        )
        svg = llm_schemas.validate_svg(data)
    except Exception as exc:  # noqa: BLE001
        logger.exception("配图预览生成失败")
        raise HTTPException(502, "配图生成失败，请稍后重试") from exc
    return {"svg": svg}


@router.post("/diagram-preview")
def preview_diagram(
    req: DiagramPreviewRequest, user: dict = Depends(auth.get_current_user),
):
    security.hit(f"diagram-preview:{user['id']}", 20, 3600, "生成图形过于频繁，请稍后再试")
    description = req.description.strip()
    answers = [str(item).strip() for item in req.answers if str(item).strip()]
    if not description:
        raise HTTPException(422, "请先填写图形描述")
    if not answers:
        raise HTTPException(422, "请至少填写 1 个空的答案")
    specs = [
        {"label": diagrams.blank_label(index), "answer": answer}
        for index, answer in enumerate(answers)
    ]
    try:
        diagram = diagrams.generate_diagram_fill(
            description, (req.stem or "").strip(), specs,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("图形填空预览生成失败")
        raise HTTPException(502, "图形生成失败，请稍后重试或调整描述和答案") from exc
    return {"diagram": diagram}


@router.get("")
def list_mistakes(
    review: str = "all",
    q: str | None = None,
    limit: int = Query(default=20, ge=0, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(auth.get_current_user),
):
    if review not in ("all", "pending", "open", "mastered"):
        raise HTTPException(422, "无效的复习筛选")
    student_id = user.get("student_id") if user["role"] == "student" else None
    items, total = mistakes_store.list_mistakes(
        student_id=student_id, review=review, keyword=q, limit=limit, offset=offset,
    )
    groups: dict[str, list[dict]] = {}
    for item in items:
        public = _public(item, user) or item
        groups.setdefault(public.get("knowledge_point") or "未分类", []).append(public)
    out = [
        {"knowledge_point": name, "questions": questions}
        for name, questions in groups.items()
    ]
    out.sort(key=lambda group: len(group["questions"]), reverse=True)
    return {
        "groups": out, "total": total, "limit": limit,
        "offset": offset if limit > 0 else 0,
    }


@router.post("", status_code=201)
def create_mistake(
    stem: str = Form(...),
    type: str | None = Form(default=None),
    options: str | None = Form(default=None),
    student_answer: str | None = Form(default=None),
    correct_answer: str | None = Form(default=None),
    knowledge_point: str | None = Form(default=None),
    figure_description: str | None = Form(default=None),
    diagram: str | None = Form(default=None),
    user: dict = Depends(auth.get_current_user),
):
    security.hit(f"mistake-create:{user['id']}", 30, 3600, "录入过于频繁，请稍后再试")
    stem = stem.strip()
    if not stem:
        raise HTTPException(422, "题干不能为空")
    if len(stem) > 10000:
        raise HTTPException(422, "题干不能超过 10000 字")
    clean_type = _clean_optional(type, 30, "题型")
    clean_student = _clean_optional(student_answer, 2000, "孩子作答")
    clean_correct = _clean_optional(correct_answer, 500, "正确答案")
    clean_hint = _clean_optional(knowledge_point, 200, "知识点")
    clean_figure = _clean_optional(figure_description, 2000, "配图描述")
    clean_options = _clean_options(options)
    clean_diagram = _clean_diagram(diagram)
    if clean_diagram:
        if not clean_type:
            clean_type = "图形填空"
        if not clean_correct:
            clean_correct = diagrams.format_correct_answers(clean_diagram)
    student_id = _resolve_student_id(user)

    kp, ok = knowledge.normalize_knowledge_point(
        stem, correct_answer=clean_correct, options=clean_options, hint=clean_hint,
    )
    mistake = mistakes_store.create_mistake(
        knowledge_point_id=int(kp["id"]), student_id=student_id, stem=stem,
        type=clean_type, options=clean_options, student_answer=clean_student,
        correct_answer=clean_correct, figure_description=clean_figure,
        diagram=clean_diagram, source="manual",
    )
    if not ok:
        mistakes_store.mark_kp_pending(int(mistake["id"]))
    knowledge_store.reset_due_for_new_mistake(int(kp["id"]))
    workers.enqueue_explanations([int(mistake["id"])], priority=1)
    refreshed = mistakes_store.get_mistake(int(mistake["id"]))
    return {"mistake": _public(refreshed, user)}


@router.get("/{mistake_id}")
def get_mistake(mistake_id: int, user: dict = Depends(auth.get_current_user)):
    mistake = auth.get_owned_mistake(mistake_id, user)
    return {"mistake": _public(mistake, user)}


@router.patch("/{mistake_id}")
def update_mistake(
    mistake_id: int,
    req: MistakeUpdateRequest,
    user: dict = Depends(auth.get_current_user),
):
    if user["role"] == "student":
        raise HTTPException(403, "学生账号不能编辑错题")
    existing = auth.get_owned_mistake(mistake_id, user)
    fields = req.model_dump(exclude_unset=True)
    clean: dict = {}
    for key, limit, label in (
        ("stem", 10000, "题干"), ("type", 30, "题型"),
        ("student_answer", 2000, "孩子作答"), ("correct_answer", 500, "正确答案"),
        ("figure_description", 2000, "配图描述"),
    ):
        if key in fields:
            value = _clean_optional(fields[key], limit, label)
            if key == "stem" and not value:
                raise HTTPException(422, "题干不能为空")
            clean[key] = value
    if "options" in fields:
        clean["options"] = _clean_options(fields["options"]) if fields["options"] else None
    if "diagram" in fields:
        clean["diagram"] = _clean_diagram(fields["diagram"])
        if clean["diagram"] and not (fields.get("correct_answer") or existing.get("correct_answer") or "").strip():
            clean["correct_answer"] = diagrams.format_correct_answers(clean["diagram"])
        if clean["diagram"] and not clean.get("type") and not (existing.get("type") or "").strip():
            clean["type"] = "图形填空"

    explicit_kp_id: int | None = None
    if "knowledge_point_id" in fields and fields["knowledge_point_id"] is not None:
        if user["role"] != "admin":
            raise HTTPException(403, "仅管理员可修改知识点")
        target = knowledge_store.get_knowledge_point(int(fields["knowledge_point_id"]))
        if not target:
            raise HTTPException(404, "知识点不存在")
        explicit_kp_id = int(target["id"])

    if not clean and explicit_kp_id is None:
        return {"mistake": _public(existing, user)}

    semantic_changed = False
    for key in ("stem", "type", "student_answer", "correct_answer", "figure_description"):
        if key in clean and clean[key] != existing.get(key):
            semantic_changed = True
            break
    if "options" in clean and clean["options"] != existing.get("options"):
        semantic_changed = True
    if "diagram" in clean and clean["diagram"] != existing.get("diagram"):
        semantic_changed = True

    new_kp_id = int(existing["knowledge_point_id"])
    kp_pending = False
    ai_ran = False
    if explicit_kp_id is not None:
        new_kp_id = explicit_kp_id
    elif semantic_changed and any(k in clean for k in ("stem", "correct_answer", "options")):
        ai_ran = True
        kp, ok = knowledge.normalize_knowledge_point(
            clean.get("stem", existing.get("stem")) or "",
            correct_answer=clean.get("correct_answer", existing.get("correct_answer")),
            options=clean.get("options", existing.get("options")),
            hint=existing.get("knowledge_point"),
        )
        new_kp_id = int(kp["id"])
        kp_pending = not ok

    kp_changed = new_kp_id != int(existing["knowledge_point_id"])
    if kp_changed:
        clean["knowledge_point_id"] = new_kp_id
    reset_explanation = semantic_changed or kp_changed
    figure_changed = "figure_description" in clean and clean["figure_description"] != existing.get("figure_description")
    updated = mistakes_store.update_mistake(
        mistake_id, fields=clean, reset_explanation=reset_explanation,
        clear_figure_svg=figure_changed and not clean.get("diagram"),
    )
    if updated is None:
        raise HTTPException(404, "错题不存在")
    if kp_changed:
        knowledge_store.reset_due_for_new_mistake(new_kp_id)
    if kp_pending:
        mistakes_store.mark_kp_pending(mistake_id)
    elif kp_changed or explicit_kp_id is not None or ai_ran:
        mistakes_store.set_knowledge_point_and_clear_pending(mistake_id, new_kp_id)
    if reset_explanation:
        workers.enqueue_explanations([mistake_id], priority=0)
    refreshed = mistakes_store.get_mistake(mistake_id)
    return {"mistake": _public(refreshed, user)}


@router.delete("/{mistake_id}")
def delete_mistake(mistake_id: int, user: dict = Depends(auth.require_admin)):
    if not mistakes_store.delete_mistake(mistake_id):
        raise HTTPException(404, "错题不存在")
    return {"ok": True}


@router.post("/{mistake_id}/explain")
def request_explain(mistake_id: int, user: dict = Depends(auth.get_current_user)):
    mistake = auth.get_owned_mistake(mistake_id, user)
    if mistake.get("explanation") and mistake.get("explain_state") == "done":
        return {"explain_state": "done"}
    if mistake.get("explain_state") in ("queued", "generating"):
        return {"explain_state": mistake["explain_state"]}
    mistakes_store.set_explain_state(mistake_id, "queued")
    workers.enqueue_explanations([mistake_id], priority=0)
    return {"explain_state": "queued"}


@router.post("/{mistake_id}/explain/regenerate")
def regenerate_explanation(
    mistake_id: int, user: dict = Depends(auth.require_teacher),
):
    """家长/管理员手动触发：丢弃现有讲解并让 AI 按当前题目与知识点重新生成。"""
    security.hit(
        f"explain-regenerate:{user['id']}", 20, 3600, "重新生成讲解过于频繁，请稍后再试",
    )
    mistake = auth.get_owned_mistake(mistake_id, user)
    if mistake.get("explain_state") in ("queued", "generating"):
        return {"explain_state": mistake["explain_state"]}
    updated = mistakes_store.update_mistake(
        mistake_id, fields={}, reset_explanation=True,
    )
    if updated is None:
        raise HTTPException(404, "错题不存在")
    workers.enqueue_explanations([mistake_id], priority=0)
    return {"explain_state": "queued"}


@router.post("/{mistake_id}/examples/regenerate")
def regenerate_examples(mistake_id: int, user: dict = Depends(auth.get_current_user)):
    security.hit(f"examples:{user['id']}", 30, 3600, "换题过于频繁，请稍后再试")
    raw = mistakes_store.raw_mistake(mistake_id)
    if not raw:
        raise HTTPException(404, "错题不存在")
    if not raw.get("explanation") or raw.get("explain_state") != "done":
        raise HTTPException(409, "请先生成讲解，再换一批")
    materials = store.list_materials()
    material = store.pick_material(materials) if materials else None
    kp = knowledge_store.get_knowledge_point(int(raw["knowledge_point_id"]))
    payload = {**raw, "knowledge_point_definition": (kp or {}).get("definition") or ""}
    try:
        res = llm.deepseek_json(
            prompts.examples_system(), prompts.examples_user(payload, material),
        )
        examples = llm_schemas.validate_examples(res)
        figures.attach_figure_svgs(
            examples, raw.get("figure_description"), raw.get("stem") or "",
        )
        if (raw.get("figure_description") or "").strip() and not (raw.get("figure_svg") or "").strip():
            try:
                figures.ensure_mistake_figure(mistake_id, raw)
            except Exception:  # noqa: BLE001
                logger.exception("原题配图生成失败 mistake=%s", mistake_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("换一批生成失败 mistake=%s", mistake_id)
        raise HTTPException(502, "生成失败，请稍后重试") from exc
    updated = mistakes_store.update_explanation_examples(
        mistake_id, int(raw["revision"]), examples,
    )
    if updated is None:
        raise HTTPException(409, "讲解已更新，请刷新后再试")
    return {"mistake": _public(updated, user)}


@router.post("/{mistake_id}/figure")
def generate_figure(
    mistake_id: int, force: bool = False, user: dict = Depends(auth.get_current_user),
):
    mistake = auth.get_owned_mistake(mistake_id, user)
    existing = str(mistake.get("figure_svg") or "").strip()
    if existing and not force:
        return {"svg": existing}
    description = str(mistake.get("figure_description") or "").strip()
    if not description:
        raise HTTPException(422, "这道错题没有配图描述，无法生成配图")
    security.hit(f"mistake-figure:{user['id']}", 40, 3600, "生成配图过于频繁，请稍后再试")
    try:
        svg = figures.generate_figure_svg(description, mistake.get("stem") or "")
    except Exception as exc:  # noqa: BLE001
        logger.exception("错题配图生成失败 mistake=%s", mistake_id)
        raise HTTPException(502, "配图生成失败，请稍后重试") from exc
    mistakes_store.update_figure_svg(mistake_id, svg)
    return {"svg": svg}


@router.post("/{mistake_id}/review")
def review(
    mistake_id: int, req: ReviewRequest,
    user: dict = Depends(auth.get_current_user),
):
    mistake = auth.get_owned_mistake(mistake_id, user)
    if req.action == "mastered":
        if user["role"] != "admin":
            raise HTTPException(403, "仅管理员可标记已掌握")
        updated = mistakes_store.mark_mastered(mistake_id)
    elif req.action == "reopen":
        if user["role"] != "admin":
            raise HTTPException(403, "仅管理员可恢复待复习")
        updated = mistakes_store.reopen_mistake(mistake_id)
    else:
        if mistake.get("review_status") == "mastered" and user["role"] != "admin":
            raise HTTPException(403, "已掌握错题仅管理员可重新作答")
        answer = (req.answer or "").strip()
        if not answer:
            raise HTTPException(400, "请先填写这次重新作答的答案")
        if req.result not in ("correct", "wrong"):
            raise HTTPException(400, "请选择本次答对或答错")
        updated = mistakes_store.review_attempt(mistake_id, answer, req.result)
    if not updated:
        raise HTTPException(404, "错题不存在")
    return {"mistake": _public(updated, user)}
