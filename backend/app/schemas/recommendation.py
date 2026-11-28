from typing import Literal

from pydantic import BaseModel

from app.schemas.opportunity import OpportunityResponse

WorkModeMatch = Literal["match", "partial", "unknown", "mismatch", "no_preference"]


class MatchReasons(BaseModel):
    matched_roles: list[str]
    matched_skills: list[str]
    work_mode: WorkModeMatch
    location_match: bool = False
    experience_mismatch: bool = False


class RecommendationResponse(BaseModel):
    score: int
    reasons: MatchReasons
    opportunity: OpportunityResponse