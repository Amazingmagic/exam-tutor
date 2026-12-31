"""可交互图形填空：答案比较、格式化与 SVG/空位生成。"""
from __future__ import annotations

import logging
import re
import unicodedata

from . import llm, llm_schemas, prompts

logger = logging.getLogger(__name__)

BLANK_LABELS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def blank_label(index: int) -> str:
    return BLANK_LABELS[index] if index < len(BLANK_LABELS) else f"({index + 1})"


def normalize_answer(value: object) -> str:
    """答案比较前归一化：全角转半角、去掉空白、忽略大小写。"""
    text = unicodedata.normalize("NFKC", "" if value is None else str(value))
    text = re.sub(r"\s+", "", text).casefold()
    return text


def answer_matches(user_value: object, correct_answer: object) -> bool:
    """正确答应用 | 或 ｜ 分隔多个可接受写法。"""
    normalized = normalize_answer(user_value)
    if not normalized:
        return False
    raw = unicodedata.normalize("NFKC", "" if correct_answer is None else str(correct_answer))
    parts = re.split(r"[|｜]", raw)
    return any(normalize_answer(part) == normalized for part in parts if normalize_answer(part))


def format_diagram_answers(diagram: dict, answers: dict | None) -> str:
    values = answers if isinstance(answers, dict) else {}
    parts = []
    for blank in diagram.get("blanks") or []:
        label = str(blank.get("label") or blank.get("id") or "")
        value = str(values.get(blank.get("id")) or "").strip()
        parts.append(f"{label}={value}")
    return "，".join(parts)


def format_correct_answers(diagram: dict) -> str:
    parts = []
    for blank in diagram.get("blanks") or []:
        label = str(blank.get("label") or blank.get("id") or "")
        answer = str(blank.get("answer") or "").strip()
        parts.append(f"{label}={answer}")
    return "，".join(parts)


def strip_diagram_answers(diagram: dict) -> dict:
    """发给未提交作答的客户端：保留 SVG、标签和坐标，移除答案。"""
    return {
        "svg": diagram.get("svg") or "",
        "blanks": [
            {
                "id": str(blank.get("id") or ""),
                "label": str(blank.get("label") or ""),
                "x": blank.get("x"),
                "y": blank.get("y"),
                "width": blank.get("width"),
                "height": blank.get("height"),
            }
            for blank in diagram.get("blanks") or []
        ],
    }


def grade_diagram(diagram: dict, answers: dict | None) -> dict:
    values = answers if isinstance(answers, dict) else {}
    blank_results = []
    clean: dict[str, str] = {}
    for blank in diagram.get("blanks") or []:
        blank_id = str(blank.get("id") or "")
        label = str(blank.get("label") or blank_id)
        user_answer = str(values.get(blank_id) or "").strip()
        correct_answer = str(blank.get("answer") or "").strip()
        clean[blank_id] = user_answer
        blank_results.append({
            "id": blank_id,
            "label": label,
            "user_answer": user_answer,
            "correct_answer": correct_answer,
            "is_correct": answer_matches(user_answer, correct_answer),
        })
    return {
        "selected_answers": clean,
        "blank_results": blank_results,
        "is_correct": bool(blank_results) and all(item["is_correct"] for item in blank_results),
    }


def missing_blank_labels(diagram: dict, answers: dict | None) -> list[str]:
    values = answers if isinstance(answers, dict) else {}
    missing = []
    for blank in diagram.get("blanks") or []:
        blank_id = str(blank.get("id") or "")
        if not str(values.get(blank_id) or "").strip():
            missing.append(str(blank.get("label") or blank_id))
    return missing


def generate_diagram_fill(
    description: str,
    stem: str,
    blanks: list[dict],
    *,
    attempts: int = 2,
) -> dict:
    """让模型生成带空位的 SVG 和坐标；答案以调用方给定的空格列表为准。"""
    specs = []
    seen_labels: set[str] = set()
    for index, item in enumerate(blanks):
        answer = str(item.get("answer") or "").strip()
        if not answer:
            raise llm_schemas.LLMSchemaError("每个空都必须提供答案")
        label = str(item.get("label") or "").strip()
        if not label:
            label = blank_label(index)
        while label in seen_labels:
            label = f"{label}{index + 1}"
        seen_labels.add(label)
        specs.append({"label": label, "answer": answer})
    if not specs:
        raise llm_schemas.LLMSchemaError("至少需要 1 个空")
    if not str(description or "").strip():
        raise llm_schemas.LLMSchemaError("图形描述不能为空")

    last_error: Exception | None = None
    for _ in range(max(1, attempts)):
        try:
            data = llm.deepseek_json(
                prompts.DIAGRAM_FILL_SYSTEM,
                prompts.diagram_fill_user(description, stem, specs),
                max_tokens=8000,
            )
            diagram = llm_schemas.validate_diagram(data)
            if len(diagram["blanks"]) != len(specs):
                raise llm_schemas.LLMSchemaError(
                    f"模型返回了 {len(diagram['blanks'])} 个空，但要求 {len(specs)} 个空"
                )
            for blank, spec in zip(diagram["blanks"], specs):
                blank["answer"] = spec["answer"]
            return diagram
        except Exception as exc:  # noqa: BLE001 - 校验失败时重试一次
            last_error = exc
            logger.warning("图形填空生成失败，将重试: %s", exc)
    if isinstance(last_error, llm_schemas.LLMSchemaError):
        raise last_error
    raise llm_schemas.LLMSchemaError(f"图形填空生成失败: {last_error}")
