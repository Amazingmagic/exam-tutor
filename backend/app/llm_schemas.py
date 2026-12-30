"""LLM 结构化输出的边界校验与兼容归一化。"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class LLMSchemaError(ValueError):
    pass


def _schema_error(exc: ValidationError) -> LLMSchemaError:
    return LLMSchemaError(f"LLM 输出 schema 不合法: {exc}")


def _number_text(value) -> str:
    if isinstance(value, bool):
        raise ValueError("题号不能为布尔值")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, str):
        return value
    raise ValueError("题号必须是字符串或整数")


def _optional_text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in ("null", "none", "无", "未作答", "无配图"):
        return None
    return text


def _clean_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "是")
    return bool(value)


class _Model(BaseModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=False)


class ExampleItemSchema(_Model):
    stem: str = Field(default="", max_length=3000)
    answer: str = Field(default="", max_length=3000)
    reasoning: str = Field(default="", max_length=3000)
    figure_description: str = Field(default="", max_length=1000)
    figure_svg: str = Field(default="", max_length=30000)

    @model_validator(mode="before")
    @classmethod
    def accept_string(cls, value):
        if isinstance(value, str):
            return {"stem": value}
        if isinstance(value, dict):
            normalized = dict(value)
            for key in ("stem", "answer", "reasoning", "figure_description", "figure_svg"):
                item = normalized.get(key)
                if item is None:
                    normalized[key] = ""
                elif not isinstance(item, str):
                    normalized[key] = str(item)
            return normalized
        return value


def _validate_examples_list(value) -> list[dict]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or len(value) > 12:
        raise ValueError("examples 必须是不超过 12 项的数组")
    normalized = []
    for item in value:
        try:
            normalized.append(ExampleItemSchema.model_validate(item).model_dump())
        except ValidationError as exc:
            raise ValueError(f"examples 内容不合法: {exc}") from exc
    return normalized


class ExplanationSchema(_Model):
    knowledge_point: str = Field(default="", max_length=200)
    answer_analysis: str = Field(default="", max_length=6000)
    why_wrong: str = Field(default="", max_length=4000)
    tips: str = Field(default="", max_length=4000)
    examples: list[ExampleItemSchema] = Field(default_factory=list, max_length=12)

    @field_validator("examples", mode="before")
    @classmethod
    def validate_examples(cls, value):
        return _validate_examples_list(value)


class ExplanationResultSchema(_Model):
    explanations: dict[str, ExplanationSchema]

    @field_validator("explanations", mode="before")
    @classmethod
    def validate_mapping(cls, value):
        if not isinstance(value, dict) or len(value) > 50:
            raise ValueError("explanations 必须是不超过 50 项的对象")
        for qid in value:
            if not isinstance(qid, str) or not qid or len(qid) > 64:
                raise ValueError("讲解题目 ID 不合法")
        return value


class ExamplesResultSchema(_Model):
    examples: list[ExampleItemSchema] = Field(default_factory=list, max_length=12)

    @field_validator("examples", mode="before")
    @classmethod
    def validate_examples(cls, value):
        return _validate_examples_list(value)


def _clean_terms(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise ValueError("词条必须是字符串数组")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError("词条必须是字符串")
        text = item.strip()
        if not text:
            continue
        if len(text) > 60:
            raise ValueError("单个词条不能超过 60 字")
        if text not in out:
            out.append(text)
        if len(out) >= 50:
            break
    return out


class MaterialExtractSchema(_Model):
    theme: str = Field(default="", max_length=60)
    category: str = Field(default="", max_length=80)
    characters: list[str] = Field(default_factory=list, max_length=50)
    locations: list[str] = Field(default_factory=list, max_length=50)
    activities: list[str] = Field(default_factory=list, max_length=50)
    props: list[str] = Field(default_factory=list, max_length=50)
    mixed_backgrounds: bool = False
    warning: str = Field(default="", max_length=500)

    @field_validator("theme", "category", mode="before")
    @classmethod
    def clean_text(cls, value):
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("characters", "locations", "activities", "props", mode="before")
    @classmethod
    def clean_terms(cls, value):
        return _clean_terms(value)

    @field_validator("warning", mode="before")
    @classmethod
    def clean_warning(cls, value):
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("mixed_backgrounds", mode="before")
    @classmethod
    def clean_flag(cls, value):
        return _clean_bool(value)


class SingleMistakeSchema(_Model):
    stem: str = Field(min_length=1, max_length=10000)
    type: str | None = Field(default=None, max_length=30)
    options: dict[str, str] | None = None
    student_answer: str | None = Field(default=None, max_length=2000)
    correct_answer: str | None = Field(default=None, max_length=500)
    knowledge_point: str | None = Field(default=None, max_length=200)
    figure_description: str | None = Field(default=None, max_length=2000)
    confidence: Literal["high", "medium", "low"] | None = None
    notes: str = Field(default="", max_length=2000)

    @field_validator(
        "type", "student_answer", "correct_answer", "knowledge_point",
        "figure_description", mode="before",
    )
    @classmethod
    def clean_optional(cls, value):
        return _optional_text(value)

    @field_validator("stem", mode="before")
    @classmethod
    def clean_stem(cls, value):
        if value is None:
            raise ValueError("题干不能为空")
        return str(value).strip()

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value):
        return "" if value is None else str(value).strip()

    @field_validator("options", mode="before")
    @classmethod
    def validate_options(cls, value):
        if value is None:
            return None
        if not isinstance(value, dict) or not value:
            return None
        if len(value) > 40:
            raise ValueError("options 必须是不超过 40 项的对象")
        normalized = {}
        for key, text in value.items():
            key_text = _number_text(key)
            if not key_text or len(key_text) > 10 or not isinstance(text, str) or len(text) > 6000:
                raise ValueError("选项标签或内容不合法")
            normalized[key_text] = text
        return normalized


class KnowledgeNormalizeSchema(_Model):
    knowledge_point_id: int | None = None
    name: str = Field(default="", max_length=60)
    aliases: list[str] = Field(default_factory=list, max_length=20)
    definition: str = Field(default="", max_length=1000)

    @field_validator("knowledge_point_id", mode="before")
    @classmethod
    def clean_id(cls, value):
        if value is None or value == "" or value == "null":
            return None
        if isinstance(value, bool):
            raise ValueError("知识点 id 不合法")
        return int(value)

    @field_validator("name", "definition", mode="before")
    @classmethod
    def clean_text(cls, value):
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("aliases", mode="before")
    @classmethod
    def clean_aliases(cls, value):
        return _clean_terms(value)

    @model_validator(mode="after")
    def require_name_or_id(self):
        if self.knowledge_point_id is None and not self.name:
            raise ValueError("知识点归纳必须返回已有 id 或新名称")
        return self


class TrainingQuestionSchema(_Model):
    stem: str = Field(min_length=1, max_length=3000)
    options: dict[str, str]
    correct_option: str = Field(min_length=1, max_length=2)
    analysis: str = Field(default="", max_length=3000)
    needs_figure: bool = False
    figure_description: str = Field(default="", max_length=1000)
    material_used: bool = False

    @field_validator("stem", mode="before")
    @classmethod
    def clean_stem(cls, value):
        if value is None:
            raise ValueError("题干不能为空")
        return str(value).strip()

    @field_validator("options", mode="before")
    @classmethod
    def validate_options(cls, value):
        if not isinstance(value, dict) or len(value) != 4:
            raise ValueError("选择题必须有且只有 4 个选项")
        normalized = {}
        for key, text in value.items():
            label = str(key).strip().upper()
            if label not in ("A", "B", "C", "D"):
                raise ValueError("选项标签必须是 A/B/C/D")
            if not isinstance(text, str) or not text.strip() or len(text) > 600:
                raise ValueError("选项内容不合法")
            normalized[label] = text.strip()
        if set(normalized) != {"A", "B", "C", "D"}:
            raise ValueError("选项必须正好是 A/B/C/D")
        return normalized

    @field_validator("correct_option", mode="before")
    @classmethod
    def clean_correct(cls, value):
        if value is None:
            raise ValueError("缺少正确答案")
        text = str(value).strip().upper()
        if text not in ("A", "B", "C", "D"):
            raise ValueError("correct_option 必须是 A/B/C/D")
        return text

    @field_validator("analysis", mode="before")
    @classmethod
    def clean_analysis(cls, value):
        return "" if value is None else str(value).strip()

    @field_validator("figure_description", mode="before")
    @classmethod
    def clean_figure_description(cls, value):
        return _optional_text(value) or ""

    @field_validator("needs_figure", "material_used", mode="before")
    @classmethod
    def clean_flag(cls, value):
        return _clean_bool(value)

    @model_validator(mode="after")
    def ensure_figure_description(self):
        if self.needs_figure and not self.figure_description.strip():
            raise ValueError("needs_figure 为 true 时必须填写 figure_description")
        if not self.needs_figure:
            self.figure_description = ""
        return self


def validate_single_mistake(data: dict) -> dict:
    if not isinstance(data, dict):
        raise LLMSchemaError("单题识别输出必须是 JSON 对象")
    try:
        return SingleMistakeSchema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise _schema_error(exc) from exc


def validate_vision_page(data: dict, kind: str = "single_mistake") -> dict:
    if kind not in ("single_mistake", "paper", "submission"):
        raise LLMSchemaError(f"未知视觉输出类型: {kind}")
    if not isinstance(data, dict):
        raise LLMSchemaError("视觉输出必须是 JSON 对象")
    return validate_single_mistake(data)


def validate_explanations(data: dict) -> dict[str, dict]:
    if not isinstance(data, dict):
        raise LLMSchemaError("讲解输出必须是 JSON 对象")
    try:
        return ExplanationResultSchema.model_validate(data).model_dump()["explanations"]
    except ValidationError as exc:
        raise _schema_error(exc) from exc


def validate_svg(data: dict) -> str:
    if not isinstance(data, dict):
        raise LLMSchemaError("配图输出必须是 JSON 对象")
    svg = data.get("svg")
    if not isinstance(svg, str) or not svg.strip():
        raise LLMSchemaError("配图输出缺少 svg")
    text = svg.strip()
    start, end = text.find("<svg"), text.rfind("</svg>")
    if start == -1 or end == -1 or end < start:
        raise LLMSchemaError("配图不是有效的 SVG")
    text = text[start:end + len("</svg>")]
    if len(text) > 20000:
        raise LLMSchemaError("SVG 配图过大")
    lowered = text.lower()
    for forbidden in ("<script", "<foreignobject", "javascript:", "<iframe", "<image"):
        if forbidden in lowered:
            raise LLMSchemaError(f"SVG 配图包含不允许的内容: {forbidden}")
    if re.search(r"\son[a-z]+\s*=", lowered):
        raise LLMSchemaError("SVG 配图包含事件属性")
    return text


def validate_examples(data: dict) -> list[dict]:
    if not isinstance(data, dict):
        raise LLMSchemaError("举一反三输出必须是 JSON 对象")
    try:
        return ExamplesResultSchema.model_validate(data).model_dump()["examples"]
    except ValidationError as exc:
        raise _schema_error(exc) from exc


def validate_material_extract(data: dict) -> dict:
    if not isinstance(data, dict):
        raise LLMSchemaError("素材提取输出必须是 JSON 对象")
    try:
        draft = MaterialExtractSchema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise _schema_error(exc) from exc
    if not draft["theme"] or not draft["category"]:
        raise LLMSchemaError("素材背景卡缺少题材或品类")
    return draft


def validate_knowledge_normalize(data: dict) -> dict:
    if not isinstance(data, dict):
        raise LLMSchemaError("知识点归纳输出必须是 JSON 对象")
    try:
        return KnowledgeNormalizeSchema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise _schema_error(exc) from exc


def validate_training_question(data: dict) -> dict:
    if not isinstance(data, dict):
        raise LLMSchemaError("训练题输出必须是 JSON 对象")
    try:
        return TrainingQuestionSchema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise _schema_error(exc) from exc
