from pydantic import BaseModel, field_validator

from app.schemas.common import UTCDatetime

MAX_ITEMS = 5
MAX_ITEM_LENGTH = 300
MAX_SUMMARY_LENGTH = 1000


def clean_items(value):
    if not isinstance(value, list):
        return value

    cleaned = [
        item.strip()[:MAX_ITEM_LENGTH]
        for item in value
        if isinstance(item, str) and item.strip()
    ]

    return cleaned[:MAX_ITEMS]


class MicroProjectBlueprint(BaseModel):
    title: str = ""
    estimated_hours: str = ""
    skills_covered: list[str] = []
    deliverables: list[str] = []
    resume_bullet_unlocked: str = ""

    @field_validator("title", "estimated_hours", "resume_bullet_unlocked", mode="before")
    @classmethod
    def clean_str_fields(cls, value):
        if value is None:
            return ""
        return str(value).strip()[:350]

    @field_validator("skills_covered", "deliverables", mode="before")
    @classmethod
    def clean_list_fields(cls, value):
        return clean_items(value) if isinstance(value, list) else []


class AnalysisContent(BaseModel):
    summary: str
    strengths: list[str]
    gaps: list[str]
    tailoring_tips: list[str]
    micro_project: MicroProjectBlueprint | None = None

    @field_validator("summary", mode="before")
    @classmethod
    def clean_summary(cls, value):
        if isinstance(value, str):
            return value.strip()[:MAX_SUMMARY_LENGTH]

        return value

    @field_validator("summary")
    @classmethod
    def summary_must_not_be_empty(cls, value):
        if not value:
            raise ValueError("summary must not be empty")

        return value

    @field_validator("strengths", "gaps", "tailoring_tips", mode="before")
    @classmethod
    def clean_lists(cls, value):
        return clean_items(value)


class AnalysisResponse(BaseModel):
    opportunity_id: int
    cached: bool
    created_at: UTCDatetime
    analysis: AnalysisContent