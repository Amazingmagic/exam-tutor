"""管理员维护知识点词典：新增、编辑、合并、删除。"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from .. import auth
from ..models import (
    KnowledgePointCreateRequest,
    KnowledgePointMergeRequest,
    KnowledgePointUpdateRequest,
)
from ..store import knowledge as knowledge_store

router = APIRouter(prefix="/api/admin/knowledge-points", tags=["knowledge-points"])


@router.get("")
def list_knowledge(user: dict = Depends(auth.require_admin)):
    return {"knowledge_points": knowledge_store.list_knowledge_points()}


@router.post("", status_code=201)
def create_knowledge(
    req: KnowledgePointCreateRequest, user: dict = Depends(auth.require_admin),
):
    try:
        kp = knowledge_store.create_knowledge_point(
            req.name.strip(), aliases=req.aliases, definition=req.definition,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已存在同名知识点") from None
    return {"knowledge_point": kp}


@router.patch("/{kp_id}")
def update_knowledge(
    kp_id: int, req: KnowledgePointUpdateRequest,
    user: dict = Depends(auth.require_admin),
):
    if not knowledge_store.get_knowledge_point(kp_id):
        raise HTTPException(404, "知识点不存在")
    fields = req.model_dump(exclude_unset=True)
    try:
        kp = knowledge_store.update_knowledge_point(
            kp_id, name=fields.get("name"), aliases=fields.get("aliases"),
            definition=fields.get("definition"),
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已存在同名知识点") from None
    if not kp:
        raise HTTPException(404, "知识点不存在")
    return {"knowledge_point": kp}


@router.delete("/{kp_id}")
def delete_knowledge(kp_id: int, user: dict = Depends(auth.require_admin)):
    try:
        deleted = knowledge_store.delete_knowledge_point(kp_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not deleted:
        raise HTTPException(404, "知识点不存在")
    return {"ok": True}


@router.post("/merge")
def merge_knowledge(
    req: KnowledgePointMergeRequest, user: dict = Depends(auth.require_admin),
):
    if req.source_id == req.target_id:
        raise HTTPException(422, "不能合并到自身")
    try:
        target = knowledge_store.merge_knowledge_points(req.source_id, req.target_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except LookupError:
        raise HTTPException(404, "知识点不存在") from None
    if not target:
        raise HTTPException(404, "知识点不存在")
    return {"knowledge_point": target}
