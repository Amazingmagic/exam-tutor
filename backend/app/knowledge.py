"""知识点自动归纳：AI 优先复用词典，确无合适才自动新增。"""
from __future__ import annotations

import logging

from . import llm, llm_schemas, prompts, store

logger = logging.getLogger(__name__)


def normalize_knowledge_point(
    stem: str, *, correct_answer: str | None = None,
    options: dict[str, str] | None = None, hint: str | None = None,
) -> tuple[dict, bool]:
    """返回 (标准知识点, 是否由 AI 成功完成归纳)。"""
    existing = store.list_knowledge_points()
    try:
        res = llm.deepseek_json(
            prompts.KNOWLEDGE_NORMALIZE_SYSTEM,
            prompts.knowledge_normalize_user(stem, correct_answer, options, existing, hint),
            max_tokens=2000,
        )
        data = llm_schemas.validate_knowledge_normalize(res)
        existing_ids = {int(item["id"]) for item in existing}
        matched = None
        kp_id = data.get("knowledge_point_id")
        if kp_id is not None and int(kp_id) in existing_ids:
            matched = store.get_knowledge_point(int(kp_id))
        if matched is None and data.get("name"):
            matched = store.find_matching(data["name"])
        if matched:
            store.update_definition_if_empty(
                int(matched["id"]), data.get("definition") or "", data.get("aliases") or [],
            )
            return store.get_knowledge_point(int(matched["id"])) or matched, True
        name = str(data.get("name") or "").strip()
        if not name:
            raise llm_schemas.LLMSchemaError("知识点归纳缺少名称")
        race = store.find_matching(name)
        if race:
            return race, True
        created = store.create_knowledge_point(
            name, aliases=data.get("aliases") or [], definition=data.get("definition") or "",
        )
        return created, True
    except Exception:  # noqa: BLE001 - 归纳失败不阻塞错题保存
        logger.exception("知识点自动归纳失败，使用兜底分类")
        if hint:
            matched = store.find_matching(hint)
            if matched:
                return matched, False
        fallback = store.find_matching("未分类")
        if not fallback:
            fallback = store.create_knowledge_point(
                "未分类", definition="AI 暂时无法归纳的知识点，等待后台重试",
            )
        return fallback, False
