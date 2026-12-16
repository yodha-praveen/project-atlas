from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FundingStage = Literal["pre_seed", "seed", "series_a", "series_b", "later"]


class StartupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    website: str = Field(min_length=1, max_length=2048)
    description: str | None = None
    focus_area: str | None = Field(default=None, max_length=255)
    funding_stage: FundingStage | None = None
    location: str | None = Field(default=None, max_length=255)
    is_hiring: bool = False
    careers_url: str | None = Field(default=None, max_length=2048)
    founded_year: int | None = Field(default=None, ge=1900, le=2100)


class StartupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    website: str
    description: str | None
    focus_area: str | None
    funding_stage: FundingStage | None
    location: str | None
    is_hiring: bool
    careers_url: str | None
    founded_year: int | None


OrbitRing = Literal["inner", "middle", "outer"]


class OrbitStartupNode(BaseModel):
    id: int
    name: str
    focus_area: str | None
    sector: str
    funding_stage: FundingStage | None
    location: str | None
    website: str
    careers_url: str | None
    is_hiring: bool
    open_roles_count: int
    best_match_score: int
    matched_role_title: str | None = None
    matched_skills: list[str] = []
    ring: OrbitRing


class StartupOrbitResponse(BaseModel):
    total_startups: int
    inner_count: int
    middle_count: int
    outer_count: int
    target_roles_count: int
    skills_count: int
    nodes: list[OrbitStartupNode]


class UnlockedStartupPreview(BaseModel):
    id: int
    name: str
    sector: str
    focus_area: str | None = None
    open_roles_count: int = 0


class SkillUnlockOption(BaseModel):
    skill: str
    newly_unlocked_count: int
    matching_roles_count: int
    newly_unlocked_startup_ids: list[int] = []
    sample_startups: list[UnlockedStartupPreview] = []


class StartupReadinessResponse(BaseModel):
    total_startups: int
    unlocked_now: int
    readiness_percent: int
    suggestions: list[SkillUnlockOption]


class FrontierRoleSample(BaseModel):
    opportunity_id: int
    title: str
    startup_id: int
    startup_name: str
    opportunity_type: str
    experience_level: str | None = None


class FrontierStartupItem(BaseModel):
    id: int
    name: str
    focus_area: str | None = None
    funding_stage: FundingStage | None = None
    location: str | None = None
    website: str
    careers_url: str | None = None
    is_hiring: bool
    open_roles_count: int = 0
    best_match_score: int = 0


class EngineeringFrontierTrack(BaseModel):
    sector: str
    tagline: str
    startup_count: int
    hiring_startups_count: int
    open_roles_count: int
    fresher_roles_count: int
    your_fit_percent: int
    top_skills: list[str] = []
    sample_roles: list[FrontierRoleSample] = []
    featured_startups: list[FrontierStartupItem] = []


class EngineeringFrontierResponse(BaseModel):
    total_startups: int
    total_open_roles: int
    tracks: list[EngineeringFrontierTrack]