"""管理员和家长维护应用题素材库：粘贴例题 -> AI 提取分级词条背景卡 -> 确认入库。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from .. import auth, llm, llm_schemas, prompts, store
from ..models import MaterialExtractRequest, MaterialRequest, MaterialUpdateRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/materials", tags=["materials"])


def _clean_terms(items) -> list[str]:
    out: list[str] = []
    for item in items or []:
        text = str(item).strip()[:60]
        if text and text not in out:
            out.append(text)
        if len(out) >= 50:
            break
    return out


def _clean_payload(fields: dict) -> dict:
    cleaned: dict = {}
    for key, label in (("theme", "题材"), ("category", "品类")):
        if key in fields and fields[key] is not None:
            value = str(fields[key]).strip()
            if not value:
                raise HTTPException(422, f"{label}不能为空")
            cleaned[key] = value
    for key in ("characters", "locations", "activities", "props"):
        if key in fields and fields[key] is not None:
            cleaned[key] = _clean_terms(fields[key])
    if "raw_examples" in fields and fields["raw_examples"] is not None:
        text = str(fields["raw_examples"]).strip()
        if not text:
            raise HTTPException(422, "原始例题不能为空")
        cleaned["raw_examples"] = text
    return cleaned


@router.get("")
def list_materials(user: dict = Depends(auth.require_teacher)):
    return {"materials": store.list_materials()}


@router.post("/extract")
def extract_material(req: MaterialExtractRequest, user: dict = Depends(auth.require_teacher)):
    text = req.examples_text.strip()
    if not text:
        raise HTTPException(422, "请粘贴例题")
    try:
        res = llm.deepseek_json(
            prompts.MATERIAL_EXTRACT_SYSTEM, prompts.material_extract_user(text),
        )
        draft = llm_schemas.validate_material_extract(res)
    except Exception as exc:  # noqa: BLE001
        logger.exception("素材提取失败")
        raise HTTPException(502, "AI 提取失败，请稍后重试或检查模型配置") from exc
    return {"draft": draft}


@router.post("", status_code=201)
def create_material(req: MaterialRequest, user: dict = Depends(auth.require_teacher)):
    data = _clean_payload(req.model_dump())
    for key, label in (("theme", "题材"), ("category", "品类"), ("raw_examples", "原始例题")):
        if key not in data:
            raise HTTPException(422, f"{label}不能为空")
    material = store.create_material(
        data["theme"], data["category"], data["raw_examples"],
        characters=data.get("characters"), locations=data.get("locations"),
        activities=data.get("activities"), props=data.get("props"),
    )
    return {"material": material}


@router.patch("/{material_id}")
def update_material(
    material_id: int, req: MaterialUpdateRequest,
    user: dict = Depends(auth.require_teacher),
):
    if not store.get_material(material_id):
        raise HTTPException(404, "素材不存在")
    fields = _clean_payload(req.model_dump(exclude_unset=True))
    if not fields:
        return {"material": store.get_material(material_id)}
    material = store.update_material(material_id, **fields)
    if not material:
        raise HTTPException(404, "素材不存在")
    return {"material": material}


@router.delete("/{material_id}")
def delete_material(material_id: int, user: dict = Depends(auth.require_teacher)):
    if not store.delete_material(material_id):
        raise HTTPException(404, "素材不存在")
    return {"ok": True}
