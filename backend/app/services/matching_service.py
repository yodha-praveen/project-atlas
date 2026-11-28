import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.repositories.opportunity_repository import list_all_opportunities
from app.schemas.opportunity import OpportunityResponse
from app.schemas.recommendation import MatchReasons, RecommendationResponse
from app.services.profile_service import get_user_profile

ROLE_POINTS = 40
SKILL_POINTS_EACH = 8
SKILL_POINTS_MAX = 40
WORK_MODE_POINTS = 20
WORK_MODE_UNKNOWN_POINTS = 10


@dataclass
class MatchResult:
    score: int
    matched_roles: list[str] = field(default_factory=list)
    matched_skills: list[str] = field(default_factory=list)
    work_mode: str = "no_preference"

    @property
    def is_relevant(self) -> bool:
        return bool(self.matched_roles or self.matched_skills)


def _unique(items: list[str]) -> list[str]:
    seen: dict[str, str] = {}

    for item in items:
        cleaned = item.strip()

        if cleaned and cleaned.lower() not in seen:
            seen[cleaned.lower()] = cleaned

    return list(seen.values())


def _contains_term(text: str, term: str) -> bool:
    pattern = rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])"

    return re.search(pattern, text.lower()) is not None


def _role_matches(title: str, role: str) -> bool:
    words = role.lower().split()

    return bool(words) and all(_contains_term(title, word) for word in words)


def score_opportunity(profile, opportunity) -> MatchResult:
    searchable = f"{opportunity.title} {opportunity.description or ''}"

    matched_roles = [
        role
        for role in _unique(profile.target_roles)
        if _role_matches(opportunity.title, role)
    ]
    matched_skills = [
        skill
        for skill in _unique(profile.skills)
        if _contains_term(searchable, skill)
    ]

    score = ROLE_POINTS if matched_roles else 0
    score += min(len(matched_skills) * SKILL_POINTS_EACH, SKILL_POINTS_MAX)

    preference = profile.remote_preference

    if preference is None or preference == "any":
        work_mode = "no_preference"
        score += WORK_MODE_POINTS
    elif opportunity.work_mode is None:
        work_mode = "unknown"
        score += WORK_MODE_UNKNOWN_POINTS
    elif opportunity.work_mode == preference:
        work_mode = "match"
        score += WORK_MODE_POINTS
    else:
        work_mode = "mismatch"

    return MatchResult(
        score=score,
        matched_roles=matched_roles,
        matched_skills=matched_skills,
        work_mode=work_mode,
    )



def get_recommendations(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
) -> dict:
    profile = get_user_profile(db, user_id)

    scored = []

    for opportunity in list_all_opportunities(db):
        result = score_opportunity(profile, opportunity)

        if result.is_relevant:
            scored.append((result, opportunity))

    scored.sort(key=lambda pair: (-pair[0].score, -pair[1].id))

    items = [
        RecommendationResponse(
            score=result.score,
            reasons=MatchReasons(
                matched_roles=result.matched_roles,
                matched_skills=result.matched_skills,
                work_mode=result.work_mode,
            ),
            opportunity=OpportunityResponse.model_validate(opportunity),
        )
        for result, opportunity in scored[offset : offset + limit]
    ]
    return {
        "items": items,
        "total": len(scored),
        "limit": limit,
        "offset": offset,
    }