from typing import Literal

from pydantic import BaseModel

from app.schemas.opportunity import OpportunityResponse

WorkModeMatch = Literal["match", "unknown", "mismatch", "no_preference"]


class MatchReasons(BaseModel):
    matched_roles: list[str]
    matched_skills: list[str]
    work_mode: WorkModeMatch


class RecommendationResponse(BaseModel):
    score: int
    reasons: MatchReasons
    opportunity: OpportunityResponse