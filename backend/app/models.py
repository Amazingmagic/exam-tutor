"""API 请求体模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=2, max_length=32, pattern=r"^[^\s]+$")
    password: str = Field(min_length=8, max_length=128)
    invite_code: str | None = None


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class InviteCreateRequest(BaseModel):
    max_uses: int = Field(default=1, ge=1, le=100)
    ttl_days: float | None = Field(default=30, gt=0, le=365)


class StudentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    grade: str | None = Field(default=None, max_length=30)


class ReviewRequest(BaseModel):
    action: str = Field(pattern=r"^(attempt|mastered|reopen)$")
    answer: str | None = Field(default=None, max_length=2000)
    result: str | None = Field(default=None, pattern=r"^(correct|wrong)$")


class FeedbackRequest(BaseModel):
    message: str = Field(default="", max_length=2000)
    page: str = Field(default="", max_length=200)
    diag: dict = Field(default_factory=dict)


class StudentAccountRequest(BaseModel):
    username: str = Field(min_length=2, max_length=32, pattern=r"^[^\s]+$")
    password: str = Field(min_length=8, max_length=128)


class StudentAccountPasswordRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class AdminPasswordRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class MaterialExtractRequest(BaseModel):
    examples_text: str = Field(min_length=1, max_length=30000)


class MaterialRequest(BaseModel):
    theme: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=80)
    characters: list[str] = Field(default_factory=list, max_length=50)
    locations: list[str] = Field(default_factory=list, max_length=50)
    activities: list[str] = Field(default_factory=list, max_length=50)
    props: list[str] = Field(default_factory=list, max_length=50)
    raw_examples: str = Field(min_length=1, max_length=30000)


class MaterialUpdateRequest(BaseModel):
    theme: str | None = Field(default=None, max_length=60)
    category: str | None = Field(default=None, max_length=80)
    characters: list[str] | None = Field(default=None, max_length=50)
    locations: list[str] | None = Field(default=None, max_length=50)
    activities: list[str] | None = Field(default=None, max_length=50)
    props: list[str] | None = Field(default=None, max_length=50)
    raw_examples: str | None = Field(default=None, max_length=30000)


class FigurePreviewRequest(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    stem: str | None = Field(default=None, max_length=10000)


class DiagramPreviewRequest(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    stem: str | None = Field(default=None, max_length=10000)
    answers: list[str] = Field(min_length=1, max_length=8)


class MistakeUpdateRequest(BaseModel):
    stem: str | None = Field(default=None, max_length=10000)
    type: str | None = Field(default=None, max_length=30)
    options: dict[str, str] | None = None
    student_answer: str | None = Field(default=None, max_length=2000)
    correct_answer: str | None = Field(default=None, max_length=500)
    knowledge_point_id: int | None = None
    figure_description: str | None = Field(default=None, max_length=2000)
    diagram: dict | None = None


class KnowledgePointCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    aliases: list[str] = Field(default_factory=list, max_length=50)
    definition: str = Field(default="", max_length=1000)


class KnowledgePointUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    aliases: list[str] | None = Field(default=None, max_length=50)
    definition: str | None = Field(default=None, max_length=1000)


class KnowledgePointMergeRequest(BaseModel):
    source_id: int
    target_id: int


class TrainingAnswersRequest(BaseModel):
    answers: dict[str, str | dict[str, str]] = Field(default_factory=dict)
