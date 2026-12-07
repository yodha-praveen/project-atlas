from pydantic import BaseModel, field_validator

from app.schemas.common import UTCDatetime

MAX_BULLETS = 5
MAX_BULLET_LENGTH = 350
MAX_KEYWORDS = 8
MAX_KEYWORD_LENGTH = 80
MAX_OUTREACH_LENGTH = 1000


def _clean_list(value, max_items: int, max_len: int):
    if not isinstance(value, list):
        return value
    cleaned = [
        item.strip()[:max_len]
        for item in value
        if isinstance(item, str) and item.strip()
    ]
    return cleaned[:max_items]


class ResumeExperienceItem(BaseModel):
    role: str
    company: str
    duration: str = ""
    bullets: list[str] = []


class ResumeProjectItem(BaseModel):
    name: str
    tech_stack: str = ""
    bullets: list[str] = []


class ResumeEducationItem(BaseModel):
    degree: str
    institution: str
    year: str = ""
    details: str = ""


class ResumeSkillGroup(BaseModel):
    category: str
    items: list[str] = []


class TailoredResumeDraft(BaseModel):
    phone: str | None = None
    links: list[str] = []
    professional_summary: str = ""
    education_entries: list[ResumeEducationItem] = []
    experience: list[ResumeExperienceItem] = []
    projects: list[ResumeProjectItem] = []
    skills_grouped: list[ResumeSkillGroup] = []
    achievements: list[str] = []


class TailorContent(BaseModel):
    tailored_bullets: list[str]
    keywords_to_highlight: list[str]
    gap_keywords_not_on_resume: list[str] = []
    outreach_note: str
    resume_draft: TailoredResumeDraft | None = None

    @field_validator("tailored_bullets", mode="before")
    @classmethod
    def clean_bullets(cls, value):
        return _clean_list(value, MAX_BULLETS, MAX_BULLET_LENGTH)

    @field_validator("keywords_to_highlight", "gap_keywords_not_on_resume", mode="before")
    @classmethod
    def clean_keywords(cls, value):
        return _clean_list(value, MAX_KEYWORDS, MAX_KEYWORD_LENGTH)

    @field_validator("outreach_note", mode="before")
    @classmethod
    def clean_outreach(cls, value):
        if isinstance(value, str):
            return value.strip()[:MAX_OUTREACH_LENGTH]
        return value

    @field_validator("tailored_bullets")
    @classmethod
    def bullets_must_not_be_empty(cls, value):
        if not value:
            raise ValueError("tailored_bullets must not be empty")
        return value

    @field_validator("outreach_note")
    @classmethod
    def outreach_must_not_be_empty(cls, value):
        if not value:
            raise ValueError("outreach_note must not be empty")
        return value


class TailorResponse(BaseModel):
    opportunity_id: int
    cached: bool
    created_at: UTCDatetime
    tailoring: TailorContent
