from pydantic import BaseModel, Field, field_validator

from app.schemas.opportunity import (
    ExperienceLevel,
    OpportunityResponse,
    OpportunityType,
    WorkMode,
)


class AIScoutRequest(BaseModel):
    min_score: int = Field(default=80, ge=0, le=100)
    target_roles: list[str] | None = None
    resume_text: str | None = Field(default=None, max_length=8000)
    country: str | None = Field(default=None, max_length=100)
    opportunity_type: OpportunityType | None = None
    work_mode: WorkMode | None = None
    posted_within_days: int | None = Field(default=None, ge=1, le=90)
    experience_level: ExperienceLevel | None = None


class AIScoutDimensionBreakdown(BaseModel):
    role_alignment: int = Field(default=0, ge=0, le=20)
    skill_overlap: int = Field(default=0, ge=0, le=20)
    seniority_fit: int = Field(default=0, ge=0, le=20)
    proof_of_work: int = Field(default=0, ge=0, le=20)
    role_clarity: int = Field(default=0, ge=0, le=20)

    @field_validator(
        "role_alignment",
        "skill_overlap",
        "seniority_fit",
        "proof_of_work",
        "role_clarity",
        mode="before",
    )
    @classmethod
    def clamp_dim(cls, value) -> int:
        try:
            num = int(round(float(value)))
        except (TypeError, ValueError):
            return 0
        return max(0, min(20, num))


class AIScoutItem(BaseModel):
    opportunity: OpportunityResponse
    ai_score: int = Field(ge=0, le=100)
    verdict: str
    breakdown: AIScoutDimensionBreakdown
    matched_highlights: list[str] = []
    missing_or_risks: list[str] = []


class AIScoutResponse(BaseModel):
    min_score: int
    evaluated_count: int
    qualified_count: int
    highest_score_found: int | None = None
    items: list[AIScoutItem]
