from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import json
import re
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.repositories.opportunity_repository import list_all_opportunities
from app.schemas.opportunity import OpportunityResponse
from app.schemas.recommendation import MatchReasons, RecommendationResponse
from app.services.profile_service import get_user_profile

RECOMMENDATIONS_CACHE_TTL_SECONDS = 300.0
_RECOMMENDATIONS_CACHE: dict[tuple[int, str], tuple[float, list[RecommendationResponse]]] = {}

ROLE_POINTS = 40
SKILL_POINTS_EACH = 8
SKILL_POINTS_MAX = 40
WORK_MODE_POINTS = 20
WORK_MODE_PARTIAL_POINTS = 10
WORK_MODE_UNKNOWN_POINTS = 10
LOCATION_BONUS_POINTS = 5
EXPERIENCE_PENALTY_POINTS = 10

SYNONYM_GROUPS = (
    ("ml", "machine learning"),
    ("ai", "artificial intelligence"),
    ("nlp", "natural language processing"),
    ("dl", "deep learning"),
    ("cv", "computer vision"),
    ("llm", "large language model", "llms", "large language models"),
    (
        "sde",
        "swe",
        "software engineer",
        "software development engineer",
        "software developer",
    ),
    ("qa", "quality assurance"),
    ("sre", "site reliability engineer"),
    ("vlsi", "very large scale integration"),
    ("pcb", "printed circuit board"),
    ("iot", "internet of things"),
    ("rtos", "real time operating system"),
    ("fpga", "field programmable gate array"),
    ("plc", "programmable logic controller"),
    ("cad", "computer aided design"),
    ("fea", "finite element analysis"),
    ("cfd", "computational fluid dynamics"),
    ("bim", "building information modeling"),
    ("hvac", "heating ventilation and air conditioning"),
)
SYNONYMS: dict[str, tuple[str, ...]] = {
    term: group
    for group in SYNONYM_GROUPS
    for term in group
}
MULTI_WORD_SYNONYMS = tuple(
    sorted(
        (term for term in SYNONYMS if " " in term),
        key=len,
        reverse=True,
    )
)
SENIOR_LEVEL_TERMS = ("senior", "sr", "staff", "principal", "lead", "director")


@dataclass
class MatchResult:
    score: int
    matched_roles: list[str] = field(default_factory=list)
    matched_skills: list[str] = field(default_factory=list)
    work_mode: str = "no_preference"
    location_match: bool = False
    experience_mismatch: bool = False

    @property
    def is_relevant(self) -> bool:
        return bool(self.matched_roles)


def _unique(items: list[str]) -> list[str]:
    seen: dict[str, str] = {}

    for item in items:
        cleaned = item.strip()

        if cleaned and cleaned.lower() not in seen:
            seen[cleaned.lower()] = cleaned

    return list(seen.values())


@lru_cache(maxsize=2048)
def _compiled_term_pattern(term_lower: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![a-z0-9]){re.escape(term_lower)}(?![a-z0-9])")


def _contains_term_lower(text_lower: str, term: str) -> bool:
    term_lower = term.lower()
    if term_lower not in text_lower:
        return False
    return _compiled_term_pattern(term_lower).search(text_lower) is not None


def _contains_term(text: str, term: str) -> bool:
    return _contains_term_lower(text.lower(), term)


def _term_or_synonym_in_text(text_lower: str, term: str) -> bool:
    candidates = SYNONYMS.get(term.lower(), (term.lower(),))
    return any(_contains_term_lower(text_lower, candidate) for candidate in candidates)


def _role_units(role: str) -> list[str]:
    remaining = role.lower().strip()
    units: list[str] = []

    while remaining:
        matched_phrase = next(
            (
                phrase
                for phrase in MULTI_WORD_SYNONYMS
                if remaining == phrase or remaining.startswith(f"{phrase} ")
            ),
            None,
        )
        if matched_phrase:
            units.append(matched_phrase)
            remaining = remaining[len(matched_phrase) :].strip()
        else:
            word, _, rest = remaining.partition(" ")
            units.append(word)
            remaining = rest.strip()

    return units


def _role_matches(title_lower: str, role: str) -> bool:
    units = _role_units(role)
    return bool(units) and all(_term_or_synonym_in_text(title_lower, unit) for unit in units)


def opportunity_matches_target_roles(target_roles: list[str] | None, title: str) -> bool:
    roles = _unique(target_roles or [])
    if not roles:
        return False
    title_lower = title.lower()
    return any(_role_matches(title_lower, role) for role in roles)


def _location_matches(profile_location: str | None, opp_location: str | None) -> bool:
    if not profile_location or not opp_location:
        return False

    p_loc = profile_location.strip().lower()
    o_loc = opp_location.strip().lower()
    if not p_loc or not o_loc or p_loc == "remote" or o_loc == "remote":
        return False

    return _contains_term(o_loc, p_loc) or _contains_term(p_loc, o_loc)


def score_opportunity(profile, opportunity) -> MatchResult:
    title_lower = opportunity.title.lower()
    searchable_lower = f"{title_lower} {(opportunity.description or '').lower()}"
    roles = _unique(profile.target_roles)

    matched_roles = [
        role
        for role in roles
        if _role_matches(title_lower, role)
    ]
    combined_skills = _unique(
        [*(profile.skills or []), *(getattr(profile, "verified_skills", None) or [])]
    )
    matched_skills = [
        skill
        for skill in combined_skills
        if _term_or_synonym_in_text(searchable_lower, skill)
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
    elif "hybrid" in (preference, opportunity.work_mode):
        work_mode = "partial"
        score += WORK_MODE_PARTIAL_POINTS
    else:
        work_mode = "mismatch"

    location_match = _location_matches(
        getattr(profile, "location", None),
        getattr(opportunity, "location", None),
    )
    if location_match:
        score += LOCATION_BONUS_POINTS

    profile_wants_senior = any(
        _contains_term(role, term)
        for role in roles
        for term in SENIOR_LEVEL_TERMS
    )
    opportunity_is_senior = any(
        _contains_term_lower(title_lower, term)
        for term in SENIOR_LEVEL_TERMS
    )
    experience_mismatch = opportunity_is_senior and not profile_wants_senior
    if experience_mismatch:
        score -= EXPERIENCE_PENALTY_POINTS

    score = max(0, min(100, score))

    return MatchResult(
        score=score,
        matched_roles=matched_roles,
        matched_skills=matched_skills,
        work_mode=work_mode,
        location_match=location_match,
        experience_mismatch=experience_mismatch,
    )



def get_recommendations(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
    country: str | None = None,
    opportunity_type: str | None = None,
    work_mode: str | None = None,
    posted_within_days: int | None = None,
    experience_level: str | None = None,
) -> dict:
    profile = get_user_profile(db, user_id)
    verified_skills = getattr(profile, "verified_skills", None) or []
    if not profile.target_roles:
        return {
            "items": [],
            "total": 0,
            "limit": limit,
            "offset": offset,
        }

    latest_opp_id = db.scalar(select(func.max(Opportunity.id))) or 0
    open_count = (
        db.scalar(
            select(func.count(Opportunity.id)).where(Opportunity.closed_at.is_(None))
        )
        or 0
    )
    profile_sig = hashlib.sha256(
        json.dumps(
            {
                "roles": profile.target_roles,
                "skills": profile.skills,
                "verified": verified_skills,
                "pref": profile.remote_preference,
                "loc": profile.location,
                "country": country,
                "type": opportunity_type,
                "mode": work_mode,
                "days": posted_within_days,
                "exp": experience_level,
                "latest": latest_opp_id,
                "open_count": open_count,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    cache_key = (user_id, profile_sig)
    now_ts = time.monotonic()
    cached = _RECOMMENDATIONS_CACHE.get(cache_key)
    if cached is not None and (now_ts - cached[0]) < RECOMMENDATIONS_CACHE_TTL_SECONDS:
        ranked_items = cached[1]
    else:
        scored = []
        for opportunity in list_all_opportunities(
            db,
            opportunity_type=opportunity_type,
            work_mode=work_mode,
            country=country,
            posted_within_days=posted_within_days,
            experience_level=experience_level,
        ):
            result = score_opportunity(profile, opportunity)
            if result.is_relevant:
                scored.append((result, opportunity))

        scored.sort(key=lambda pair: (-pair[0].score, -pair[1].id))
        ranked_items = [
            RecommendationResponse(
                score=result.score,
                reasons=MatchReasons(
                    matched_roles=result.matched_roles,
                    matched_skills=result.matched_skills,
                    work_mode=result.work_mode,
                    location_match=result.location_match,
                    experience_mismatch=result.experience_mismatch,
                ),
                opportunity=OpportunityResponse.model_validate(opportunity),
            )
            for result, opportunity in scored
        ]
        if len(_RECOMMENDATIONS_CACHE) >= 128:
            _RECOMMENDATIONS_CACHE.clear()
        _RECOMMENDATIONS_CACHE[cache_key] = (now_ts, ranked_items)

    return {
        "items": ranked_items[offset : offset + limit],
        "total": len(ranked_items),
        "limit": limit,
        "offset": offset,
    }