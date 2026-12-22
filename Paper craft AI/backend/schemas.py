"""Pydantic request, response, and AI-output validation schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

DifficultyLevel = Literal["Easy", "Medium", "Hard"]
QuestionSource = Literal["database", "ai_generated"]
ReviewStatus = Literal["approved", "pending"]

_DIFFICULTY_MAP = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
}


def _normalize_difficulty(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Difficulty must be Easy, Medium, or Hard.")
    cleaned = value.strip().lower()
    if cleaned not in _DIFFICULTY_MAP:
        raise ValueError("Difficulty must be Easy, Medium, or Hard.")
    return _DIFFICULTY_MAP[cleaned]


def _strip_non_empty(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} cannot be empty.")
    return value.strip()


class QuestionOut(BaseModel):
    """Public representation of a question returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    unit: str
    question: str
    answer: str
    marks: int
    difficulty: DifficultyLevel
    source: QuestionSource
    review_status: ReviewStatus
    created_at: datetime


class GeneratePaperRequest(BaseModel):
    """Input payload for POST /api/papers/generate."""

    subject: str = Field(..., min_length=2, max_length=120, examples=["Data Structures"])
    unit: str = Field(..., min_length=1, max_length=120, examples=["Unit 1"])
    syllabus_text: str = Field(
        default="",
        max_length=25000,
        description="Teacher-supplied syllabus content, lecture notes, or unit material.",
    )
    number_of_questions: int = Field(
        ...,
        ge=1,
        le=30,
        description="Total number of questions requested for this paper.",
    )
    marks: int = Field(
        ...,
        ge=1,
        le=100,
        description="Marks allocated to each question.",
    )
    difficulty: DifficultyLevel = Field(..., examples=["Medium"])

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        return _strip_non_empty(value, "Subject")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        return _strip_non_empty(value, "Unit")

    @field_validator("syllabus_text")
    @classmethod
    def clean_syllabus(cls, value: str) -> str:
        return (value or "").strip()

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, value: str) -> str:
        return _normalize_difficulty(value)


class GeneratePaperResponse(BaseModel):
    """Response payload for POST /api/papers/generate."""

    subject: str
    unit: str
    marks_per_question: int
    difficulty: DifficultyLevel
    requested_count: int
    generated_count: int
    total_marks: int
    database_count: int
    ai_generated_count: int
    pending_review_count: int
    ai_used: bool
    questions: List[QuestionOut]
    warnings: List[str] = Field(default_factory=list)
    message: str


class SwapQuestionRequest(BaseModel):
    """Input payload for POST /api/questions/swap."""

    current_question_id: Optional[int] = Field(
        default=None,
        description="ID of the question being replaced, if available.",
    )
    subject: str = Field(..., min_length=2, max_length=120)
    unit: str = Field(..., min_length=1, max_length=120)
    marks: int = Field(..., ge=1, le=100)
    difficulty: DifficultyLevel
    syllabus_text: str = Field(default="", max_length=25000)
    exclude_ids: List[int] = Field(
        default_factory=list,
        description="IDs of all questions currently present in the paper.",
    )
    exclude_questions: List[str] = Field(
        default_factory=list,
        description="Question texts currently in the paper (extra duplicate guard).",
    )

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        return _strip_non_empty(value, "Subject")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        return _strip_non_empty(value, "Unit")

    @field_validator("syllabus_text")
    @classmethod
    def clean_syllabus(cls, value: str) -> str:
        return (value or "").strip()

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, value: str) -> str:
        return _normalize_difficulty(value)


class SwapQuestionResponse(BaseModel):
    """Response payload for POST /api/questions/swap."""

    success: bool
    question: Optional[QuestionOut] = None
    replacement_source: Optional[QuestionSource] = None
    used_ai: bool = False
    message: str


class QuestionReviewResponse(BaseModel):
    """Response payload for approve and reject endpoints."""

    id: int
    status: Literal["approved", "rejected"]
    deleted: bool = False
    message: str
    question: Optional[QuestionOut] = None


class SubjectUnitsItem(BaseModel):
    """Groups available units under a subject for helpful form suggestions."""

    subject: str
    units: List[str]
    marks_options: List[int]
    question_count: int


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: str
    database_connected: bool
    approved_questions: int
    pending_ai_questions: int
    gemini_configured: bool
    gemini_model: str


# --- Internal Pydantic schemas used to validate raw Gemini JSON responses ---


class GeneratedQuestionItem(BaseModel):
    """Single question item expected from the Gemini API."""

    question: str = Field(..., min_length=10, max_length=2000)
    answer: str = Field(..., min_length=5, max_length=4000)
    marks: Optional[int] = Field(default=None, ge=1, le=100)
    difficulty: Optional[str] = Field(default=None)

    @field_validator("question")
    @classmethod
    def validate_question_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Generated question text is too short.")
        return cleaned

    @field_validator("answer")
    @classmethod
    def validate_answer_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Generated answer text is too short.")
        return cleaned


class GeneratedQuestionBatch(BaseModel):
    """Wrapper schema passed to Gemini structured output."""

    questions: List[GeneratedQuestionItem] = Field(..., min_length=1)
