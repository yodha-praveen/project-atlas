from pydantic import BaseModel, field_validator

from app.schemas.common import UTCDatetime

MAX_FOCUS_AREAS = 6
MAX_QUESTIONS = 6
MAX_ROADMAP_STEPS = 4


class InterviewQuestion(BaseModel):
    question: str
    category: str
    what_interviewer_looks_for: str

    @field_validator("question", "category", "what_interviewer_looks_for", mode="before")
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str):
            return value.strip()[:500]
        return value

    @field_validator("question", "what_interviewer_looks_for")
    @classmethod
    def must_not_be_empty(cls, value):
        if not value:
            raise ValueError("field must not be empty")
        return value


class PrepRoadmapStep(BaseModel):
    topic: str
    action: str

    @field_validator("topic", "action", mode="before")
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str):
            return value.strip()[:400]
        return value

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
