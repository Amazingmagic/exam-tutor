"""配图：把题目/新应用题的配图描述交给模型生成独立 SVG。"""
from __future__ import annotations

import logging

from . import llm, llm_schemas, prompts
from .store import mistakes as mistakes_store

logger = logging.getLogger(__name__)


def generate_figure_svg(description: str, stem: str = "") -> str:
    data = llm.deepseek_json(
        prompts.FIGURE_SVG_SYSTEM,
        prompts.figure_svg_user(description, stem),
        max_tokens=8000,
    )
    return llm_schemas.validate_svg(data)


def ensure_mistake_figure(mistake_id: int, mistake: dict | None = None) -> str:
    """确保错题有可展示的 SVG 配图；已有则直接返回，没有则按描述生成并保存。"""
    current = mistakes_store.raw_mistake(mistake_id) or mistake or {}
    existing = str(current.get("figure_svg") or "").strip()
    if existing:
        return existing
    description = str(current.get("figure_description") or "").strip()
    if not description:
        return ""
    svg = generate_figure_svg(description, str(current.get("stem") or ""))
    mistakes_store.update_figure_svg(mistake_id, svg)
    return svg


def attach_figure_svgs(examples: list[dict], source_description: str | None,
                       source_stem: str = "") -> list[dict]:
    """仅当原题有配图描述时，为举一反三新题生成 SVG 配图。"""
    source = (source_description or "").strip()
    for example in examples:
        if not isinstance(example, dict):
            continue
        if not source:
            example["figure_description"] = ""
            example["figure_svg"] = ""
            continue
        description = str(example.get("figure_description") or "").strip()
        if not description:
            example["figure_svg"] = ""
            continue
        try:
            example["figure_svg"] = generate_figure_svg(
                description, str(example.get("stem") or source_stem),
            )
        except Exception:  # noqa: BLE001 - 配图失败不影响文字题目生成
            logger.exception("举一反三配图生成失败")
            example["figure_svg"] = ""
    return examples
