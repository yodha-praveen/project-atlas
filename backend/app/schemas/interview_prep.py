from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UTCDatetime

MAX_FOCUS_AREAS = 8
MAX_QUESTIONS = 9
MAX_ROADMAP_STEPS = 6

QuestionDifficulty = Literal["easy", "medium", "advanced"]


class InterviewQuestion(BaseModel):
    question: str
    category: str
    difficulty: QuestionDifficulty = "medium"
    what_interviewer_looks_for: str

    @field_validator("question", "category", "what_interviewer_looks_for", mode="before")
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str):
            return value.strip()[:800]
        return value

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, value):
        if not isinstance(value, str):
            return "medium"
        norm = value.strip().lower()
        if norm in ("easy", "beginner", "basic"):
            return "easy"
        if norm in ("advanced", "hard", "senior", "expert"):
            return "advanced"
        return "medium"

    @field_validator("question", "what_interviewer_looks_for")
    @classmethod
    def must_not_be_empty(cls, value):
        if not value:
            raise ValueError("field must not be empty")
        return value


class PrepRoadmapStep(BaseModel):
    topic: str
    timeframe: str = ""
    action: str
    deliverable: str = ""

    @field_validator("topic", "timeframe", mode="before")
    @classmethod
    def clean_short(cls, value):
        if isinstance(value, str):
            return value.strip()[:160]
        return "" if value is None else str(value).strip()[:160]

    @field_validator("action", "deliverable", mode="before")
    @classmethod
    def clean_long(cls, value):
        if isinstance(value, str):
            return value.strip()[:900]
        return "" if value is None else str(value).strip()[:900]

    @field_validator("topic", "action")
    @classmethod
    def must_not_be_empty(cls, value):
        if not value:
            raise ValueError("field must not be empty")
        return value


class InterviewPrepContent(BaseModel):
    focus_areas: list[str]
    questions: list[InterviewQuestion]
    gap_closing_plan: list[PrepRoadmapStep]

    @field_validator("focus_areas", mode="before")
    @classmethod
    def clean_focus_areas(cls, value):
        if not isinstance(value, list):
            return value
        return [
            item.strip()[:120]
            for item in value
            if isinstance(item, str) and item.strip()
        ][:MAX_FOCUS_AREAS]

    @field_validator("questions", mode="before")
    @classmethod
    def limit_questions(cls, value):
        if isinstance(value, list):
            return value[:MAX_QUESTIONS]
        return value

    @field_validator("gap_closing_plan", mode="before")
    @classmethod
    def limit_plan(cls, value):
        if isinstance(value, list):
            return value[:MAX_ROADMAP_STEPS]
        return value

    @field_validator("questions")
    @classmethod
    def questions_must_not_be_empty(cls, value):
        if not value:
            raise ValueError("questions must not be empty")
        return value


class InterviewPrepResponse(BaseModel):
    opportunity_id: int
    cached: bool
    created_at: UTCDatetime
    prep: InterviewPrepContent


class InterviewAnswerRequest(BaseModel):
    question: str = Field(min_length=5, max_length=600)
    what_interviewer_looks_for: str = Field(default="", max_length=600)
    answer: str = Field(min_length=10, max_length=3000)


class InterviewAnswerGrade(BaseModel):
    score: int = Field(ge=1, le=10)
    verdict: str
    strengths: list[str]
    missed_points: list[str]
    improved_sample_answer: str

    @field_validator("score", mode="before")
    @classmethod
    def clamp_score(cls, value):
        try:
            num = int(round(float(value)))
        except (TypeError, ValueError):
            return 5
        return max(1, min(10, num))

    @field_validator("verdict", "improved_sample_answer", mode="before")
    @classmethod
    def clean_str(cls, value):
        return str(value or "").strip()[:1500]

    @field_validator("strengths", "missed_points", mode="before")
    @classmethod
    def clean_list(cls, value):
        if not isinstance(value, list):
            return []
        return [str(v).strip()[:300] for v in value if v is not None and str(v).strip()][:5]
