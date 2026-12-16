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