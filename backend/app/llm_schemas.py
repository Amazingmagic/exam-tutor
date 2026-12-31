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


class TrainingBlankSpecSchema(_Model):
    label: str = Field(default="", max_length=20)
    answer: str = Field(min_length=1, max_length=60)

    @field_validator("label", "answer", mode="before")
    @classmethod
    def clean_text(cls, value):
        return "" if value is None else str(value).strip()

    @model_validator(mode="after")
    def require_answer(self):
        if not self.answer:
            raise ValueError("每个空都必须有答案")
        return self


class TrainingQuestionSchema(_Model):
    question_type: str = Field(default="")
    stem: str = Field(min_length=1, max_length=3000)
    options: dict[str, str] | None = None
    correct_option: str | None = None
    analysis: str = Field(default="", max_length=3000)
    needs_figure: bool = False
    figure_description: str = Field(default="", max_length=1000)
    diagram_description: str = Field(default="", max_length=1000)
    blanks: list[TrainingBlankSpecSchema] = Field(default_factory=list)
    diagram: dict | None = None
    material_used: bool = False

    @model_validator(mode="before")
    @classmethod
    def infer_question_type(cls, value):
        if not isinstance(value, dict):
            return value
        normalized = dict(value)
        if not normalized.get("question_type"):
            if normalized.get("diagram") or normalized.get("diagram_description"):
                normalized["question_type"] = "diagram_fill"
            elif normalized.get("blanks"):
                normalized["question_type"] = "fill_blank"
            else:
                normalized["question_type"] = "single_choice"
        return normalized

    @field_validator("question_type", mode="before")
    @classmethod
    def clean_question_type(cls, value):
        text = ("" if value is None else str(value)).strip().lower()
        if text in ("diagram_fill", "diagram", "图形填空", "图形填空题"):
            return "diagram_fill"
        if text in ("fill_blank", "blank", "fill", "填空题"):
            return "fill_blank"
        if text in ("single_choice", "choice", "选择题", "单项选择题", "单选题"):
            return "single_choice"
        raise ValueError("question_type 必须是 single_choice、fill_blank 或 diagram_fill")

    @field_validator("stem", mode="before")
    @classmethod
    def clean_stem(cls, value):
        if value is None:
            raise ValueError("题干不能为空")
        return str(value).strip()

    @field_validator("options", mode="before")
    @classmethod
    def validate_options(cls, value):
        if value is None or value == "":
            return None
        if not isinstance(value, dict):
            raise ValueError("选项必须是对象")
        if not value:
            return None
        normalized = {}
        for key, text in value.items():
            label = str(key).strip().upper()
            if label not in ("A", "B", "C", "D"):
                raise ValueError("选项标签必须是 A/B/C/D")
            if not isinstance(text, str) or not text.strip() or len(text) > 600:
                raise ValueError("选项内容不合法")
            normalized[label] = text.strip()
        return normalized

    @field_validator("correct_option", mode="before")
    @classmethod
    def clean_correct(cls, value):
        if value is None:
            return None
        text = str(value).strip().upper()
        return text or None

    @field_validator("analysis", mode="before")
    @classmethod
    def clean_analysis(cls, value):
        return "" if value is None else str(value).strip()

    @field_validator("figure_description", "diagram_description", mode="before")
    @classmethod
    def clean_figure_description(cls, value):
        return _optional_text(value) or ""

    @field_validator("blanks", mode="before")
    @classmethod
    def clean_blanks(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("blanks 必须是数组")
        return value

    @field_validator("needs_figure", "material_used", mode="before")
    @classmethod
    def clean_flag(cls, value):
        return _clean_bool(value)

    def _normalize_blank_labels(self, minimum: int, maximum: int | None, label: str) -> None:
        if len(self.blanks) < minimum or (maximum is not None and len(self.blanks) > maximum):
            if maximum is None:
                raise ValueError(f"{label}至少需要 {minimum} 个空")
            raise ValueError(f"{label}必须包含 {minimum}～{maximum} 个空")
        seen_labels: set[str] = set()
        for index, blank in enumerate(self.blanks):
            blank_label = blank.label or _default_blank_label(index)
            while blank_label in seen_labels:
                blank_label = f"{blank_label}{index + 1}"
            blank.label = blank_label
            seen_labels.add(blank_label)

    @model_validator(mode="after")
    def validate_by_type(self):
        if self.question_type == "diagram_fill":
            self._normalize_blank_labels(1, None, "图形填空题")
            if not self.diagram_description:
                raise ValueError("图形填空题必须填写 diagram_description")
            self.options = None
            self.correct_option = None
            self.needs_figure = False
            self.figure_description = ""
            return self
        if self.question_type == "fill_blank":
            self._normalize_blank_labels(1, 4, "填空题")
            self.options = None
            self.correct_option = None
            self.needs_figure = False
            self.figure_description = ""
            self.diagram_description = ""
            self.diagram = None
            return self
        # 默认单选题：兼容旧输出
        self.question_type = "single_choice"
        if not self.options or set(self.options) != {"A", "B", "C", "D"}:
            raise ValueError("选择题必须有且只有 4 个选项 A/B/C/D")
        if self.correct_option not in ("A", "B", "C", "D"):
            raise ValueError("correct_option 必须是 A/B/C/D")
        if self.needs_figure and not self.figure_description.strip():
            raise ValueError("needs_figure 为 true 时必须填写 figure_description")
        if not self.needs_figure:
            self.figure_description = ""
        self.blanks = []
        self.diagram_description = ""
        self.diagram = None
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


def validate_svg_text(svg: str) -> str:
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


def validate_svg(data: dict) -> str:
    if not isinstance(data, dict):
        raise LLMSchemaError("配图输出必须是 JSON 对象")
    return validate_svg_text(data.get("svg"))


_BLANK_LABELS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _default_blank_label(index: int) -> str:
    return _BLANK_LABELS[index] if index < len(_BLANK_LABELS) else f"({index + 1})"


class DiagramBlankSchema(_Model):
    id: str = Field(default="", max_length=20)
    label: str = Field(default="", max_length=20)
    x: float = Field(default=0)
    y: float = Field(default=0)
    width: float = Field(default=56)
    height: float = Field(default=40)
    answer: str = Field(min_length=1, max_length=60)

    @field_validator("id", "label", "answer", mode="before")
    @classmethod
    def clean_text(cls, value):
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("x", "y", "width", "height", mode="before")
    @classmethod
    def clean_number(cls, value):
        if isinstance(value, bool):
            raise ValueError("空格坐标不合法")
        if isinstance(value, str):
            value = value.strip().replace("px", "")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError("空格坐标必须是数字") from None
        return number


class DiagramSchema(_Model):
    svg: str = Field(min_length=1, max_length=20000)
    blanks: list[DiagramBlankSchema] = Field(min_length=1)

    @field_validator("blanks", mode="before")
    @classmethod
    def require_blanks(cls, value):
        if not isinstance(value, list) or not value:
            raise ValueError("图形填空至少需要 1 个空")
        return value

    @model_validator(mode="after")
    def normalize_blanks(self):
        seen_ids: set[str] = set()
        seen_labels: set[str] = set()
        for index, blank in enumerate(self.blanks):
            blank.answer = blank.answer.strip()
            if not blank.answer:
                raise ValueError("每个空都必须有答案")
            raw_id = re.sub(r"[^A-Za-z0-9_-]", "", blank.id)
            blank_id = raw_id or f"b{index + 1}"
            while blank_id in seen_ids:
                blank_id = f"{blank_id}_{index + 1}"
            blank.id = blank_id
            seen_ids.add(blank_id)
            label = blank.label or _default_blank_label(index)
            while label in seen_labels:
                label = f"{label}{index + 1}"
            blank.label = label
            seen_labels.add(label)
            if blank.width < 16 or blank.height < 16:
                raise ValueError("空格输入框尺寸过小")
        return self


def _svg_viewbox(svg: str) -> tuple[float, float, float, float] | None:
    match = re.search(
        r'viewBox\s*=\s*["\']\s*([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)\s*["\']',
        svg,
        re.I,
    )
    if not match:
        return None
    min_x, min_y, width, height = (float(part) for part in match.groups())
    if width <= 0 or height <= 0:
        return None
    return min_x, min_y, width, height


def validate_diagram(data: dict) -> dict:
    if not isinstance(data, dict):
        raise LLMSchemaError("图形填空输出必须是 JSON 对象")
    try:
        model = DiagramSchema.model_validate(data)
    except ValidationError as exc:
        raise _schema_error(exc) from exc
    svg = validate_svg_text(model.svg)
    viewbox = _svg_viewbox(svg)
    if not viewbox:
        raise LLMSchemaError("图形填空 SVG 必须包含 viewBox")
    min_x, min_y, vb_width, vb_height = viewbox
    blanks = [blank.model_dump() for blank in model.blanks]
    for blank in blanks:
        right = blank["x"] + blank["width"]
        bottom = blank["y"] + blank["height"]
        if (
            blank["x"] < min_x - 1 or blank["y"] < min_y - 1
            or right > min_x + vb_width + 1 or bottom > min_y + vb_height + 1
        ):
            raise LLMSchemaError("图形填空的空格超出画布范围")
    for i in range(len(blanks)):
        for j in range(i + 1, len(blanks)):
            a, b = blanks[i], blanks[j]
            overlap_x = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
            overlap_y = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"])
            if overlap_x > 1 and overlap_y > 1:
                raise LLMSchemaError("图形填空的空格位置重叠")
    return {"svg": svg, "blanks": blanks}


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
        normalized = TrainingQuestionSchema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise _schema_error(exc) from exc
    if normalized["question_type"] == "diagram_fill" and isinstance(normalized.get("diagram"), dict):
        normalized["diagram"] = validate_diagram(normalized["diagram"])
    return normalized
