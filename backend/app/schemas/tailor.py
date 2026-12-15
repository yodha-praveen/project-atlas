from pydantic import BaseModel, field_validator

from app.schemas.common import UTCDatetime

MAX_BULLETS = 6
MAX_BULLET_LENGTH = 500
MAX_KEYWORDS = 10
MAX_KEYWORD_LENGTH = 80
MAX_OUTREACH_LENGTH = 2200


def _clean_list(value, max_items: int, max_len: int):
    if not isinstance(value, list):
        return value
    cleaned = [
        item.strip()[:max_len]
        for item in value
        if isinstance(item, str) and item.strip()
    ]
    return cleaned[:max_items]


def _coerce_str(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _coerce_str_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if item is not None and str(item).strip()]


class ResumeExperienceItem(BaseModel):
    role: str = ""
    company: str = ""
    duration: str = ""
    bullets: list[str] = []

    @field_validator("role", "company", "duration", mode="before")
    @classmethod
    def clean_str_fields(cls, value):
        return _coerce_str(value)

    @field_validator("bullets", mode="before")
    @classmethod
    def clean_bullets(cls, value):
        return _coerce_str_list(value)


class ResumeProjectItem(BaseModel):
    name: str = ""
    tech_stack: str = ""
    bullets: list[str] = []

    @field_validator("name", "tech_stack", mode="before")
    @classmethod
    def clean_str_fields(cls, value):
        return _coerce_str(value)

    @field_validator("bullets", mode="before")
    @classmethod
    def clean_bullets(cls, value):
        return _coerce_str_list(value)


class ResumeEducationItem(BaseModel):
    degree: str = ""
    institution: str = ""
    year: str = ""
    details: str = ""

    @field_validator("degree", "institution", "year", "details", mode="before")
    @classmethod
    def clean_str_fields(cls, value):
        return _coerce_str(value)


class ResumeSkillGroup(BaseModel):
    category: str = ""
    items: list[str] = []

    @field_validator("category", mode="before")
    @classmethod
    def clean_category(cls, value):
        return _coerce_str(value)

    @field_validator("items", mode="before")
    @classmethod
    def clean_items(cls, value):
        return _coerce_str_list(value)


class TailoredResumeDraft(BaseModel):
    phone: str | None = None
    links: list[str] = []
    professional_summary: str = ""
    education_entries: list[ResumeEducationItem] = []
    experience: list[ResumeExperienceItem] = []
    projects: list[ResumeProjectItem] = []
    skills_grouped: list[ResumeSkillGroup] = []
    achievements: list[str] = []

    @field_validator("phone", mode="before")
    @classmethod
    def clean_phone(cls, value):
        cleaned = _coerce_str(value)
        return cleaned or None

    @field_validator("professional_summary", mode="before")
    @classmethod
    def clean_summary(cls, value):
        return _coerce_str(value)

    @field_validator("links", "achievements", mode="before")
    @classmethod
    def clean_str_lists(cls, value):
        return _coerce_str_list(value)

    @field_validator("education_entries", "experience", "projects", "skills_grouped", mode="before")
    @classmethod
    def clean_object_lists(cls, value):
        return value if isinstance(value, list) else []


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
