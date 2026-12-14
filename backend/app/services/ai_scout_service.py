import json
import logging
from types import SimpleNamespace

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.repositories.opportunity_repository import list_all_opportunities
from app.schemas.ai_scout import (
    AIScoutDimensionBreakdown,
    AIScoutItem,
    AIScoutRequest,
    AIScoutResponse,
)
from app.schemas.opportunity import OpportunityResponse
from app.services.ai_client import AIClient, AIProviderError
from app.services.analysis_prompt import InvalidAnalysisError
from app.services.matching_service import score_opportunity
from app.services.profile_service import get_user_profile

BATCH_SIZE = 20
MAX_SCOUT_JOBS = 120
MAX_RESUME_CHARS = 4500
MAX_JOB_DESC_CHARS = 550

logger = logging.getLogger(__name__)

AI_SCOUT_INSTRUCTIONS = """You are an expert technical career scout evaluating shortlisted jobs against a candidate's resume, target roles, and verified GitHub skills.
Score EACH shortlisted opportunity on a strict 0-100 scale by rating 5 dimensions from 0 to 20 each (total = sum of the 5 dimensions):
1. "role_alignment" (0-20): how closely the job title & responsibilities match the candidate's target roles.
2. "skill_overlap" (0-20): overlap between required tech stack and candidate's resume/skills.
3. "seniority_fit" (0-20): whether experience/graduation requirements match the candidate (penalize senior/staff roles for freshers).
4. "proof_of_work" (0-20): synergy with candidate's projects, verified GitHub repos, or domain experience.
5. "role_clarity" (0-20): clarity of JD, realistic scope, and strong hiring/growth signal.

Return ONLY a single valid JSON object with this exact shape:
{
  "evaluations": [
    {
      "opportunity_id": <int>,
      "breakdown": {
        "role_alignment": <0-20>,
        "skill_overlap": <0-20>,
        "seniority_fit": <0-20>,
        "proof_of_work": <0-20>,
        "role_clarity": <0-20>
      },
      "verdict": "<concise 1-sentence reason why this role is or isn't a top match>",
      "matched_highlights": ["<up to 3 real matched skills/projects>"],
      "missing_or_risks": ["<up to 2 gaps or seniority/location risks>"]
    }
  ]
}"""


def _build_scout_payload(profile, batch_pairs, request: AIScoutRequest) -> str:
    effective_roles = (
        [r.strip() for r in request.target_roles if r.strip()]
        if request.target_roles
        else (profile.target_roles or [])
    )
    resume_excerpt = (
        request.resume_text.strip()
        if request.resume_text and request.resume_text.strip()
        else (profile.resume_text or "")
    )[:MAX_RESUME_CHARS]

    candidate = {
        "target_roles": effective_roles,
        "skills": profile.skills or [],
        "verified_github_skills": profile.verified_skills or [],
        "education": profile.education,
        "graduation_year": profile.graduation_year,
        "location": profile.location,
        "resume_excerpt": resume_excerpt or None,
    }
    jobs = [
        {
            "opportunity_id": opp.id,
            "title": opp.title,
            "company_name": opp.company_name,
            "opportunity_type": opp.opportunity_type,
            "location": opp.location,
            "work_mode": opp.work_mode,
            "heuristic_score": match.score,
            "description": (opp.description or "")[:MAX_JOB_DESC_CHARS],
        }
        for match, opp in batch_pairs
    ]
    return (
        f"<candidate>\n{json.dumps(candidate, ensure_ascii=True, indent=2)}\n</candidate>\n\n"
        f"<shortlisted_opportunities>\n{json.dumps(jobs, ensure_ascii=True, indent=2)}\n</shortlisted_opportunities>"
    )


def _parse_scout_evaluations(raw: str) -> list[dict]:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise InvalidAnalysisError("The answer contains no JSON object.")
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as exc:
        logger.warning("AI Scout JSON decode failed: %s", exc)
        raise InvalidAnalysisError("The answer is not valid AI Scout JSON.") from exc

    evals = data.get("evaluations")
    if not isinstance(evals, list):
        raise InvalidAnalysisError("AI Scout JSON missing 'evaluations' list.")
    return evals


def _select_role_matching_candidates(
    db: Session,
    profile,
    request: AIScoutRequest,
):
    custom_roles = (
        [r.strip() for r in request.target_roles if r.strip()]
        if request.target_roles
        else None
    )
    effective_profile = (
        SimpleNamespace(
            target_roles=custom_roles,
            skills=profile.skills or [],
            verified_skills=getattr(profile, "verified_skills", None) or [],
            remote_preference=profile.remote_preference,
            location=profile.location,
        )
        if custom_roles
        else profile
    )

    role_matched = []
    fallback_relevant = []
    for opp in list_all_opportunities(
        db,
        opportunity_type=request.opportunity_type,
        work_mode=request.work_mode,
        country=request.country,
        posted_within_days=request.posted_within_days,
        experience_level=request.experience_level,
    ):
        match = score_opportunity(effective_profile, opp)
        if match.matched_roles:
            role_matched.append((match, opp))
        elif match.is_relevant:
            fallback_relevant.append((match, opp))

    candidates = role_matched if role_matched else fallback_relevant[:40]
    candidates.sort(key=lambda pair: (-pair[0].score, -pair[1].id))
    return candidates[:MAX_SCOUT_JOBS]


def run_ai_scout(
    db: Session,
    user_id: int,
    request: AIScoutRequest,
    client: AIClient,
) -> AIScoutResponse:
    profile = get_user_profile(db, user_id)
    candidates = _select_role_matching_candidates(db, profile, request)

    if not candidates:
        return AIScoutResponse(
            min_score=request.min_score,
            evaluated_count=0,
            qualified_count=0,
            highest_score_found=None,
            items=[],
        )

    opp_by_id = {opp.id: opp for _, opp in candidates}
    all_evaluations: list[dict] = []
    evaluated_count = 0

    for offset in range(0, len(candidates), BATCH_SIZE):
        batch = candidates[offset : offset + BATCH_SIZE]
        payload = _build_scout_payload(profile, batch, request)
        try:
            raw = client.generate(AI_SCOUT_INSTRUCTIONS, payload)
            all_evaluations.extend(_parse_scout_evaluations(raw))
            evaluated_count += len(batch)
        except (AIProviderError, InvalidAnalysisError):
            if evaluated_count == 0:
                raise
            logger.warning(
                "AI Scout batch at offset %s failed; returning partial results.",
                offset,
            )
            break

    scored_items: list[AIScoutItem] = []
    highest_score: int | None = None
    seen_ids: set[int] = set()

    for entry in all_evaluations:
        if not isinstance(entry, dict):
            continue
        opp_id = entry.get("opportunity_id")
        if opp_id not in opp_by_id or opp_id in seen_ids:
            continue
        try:
            breakdown = AIScoutDimensionBreakdown.model_validate(
                entry.get("breakdown") or {}
            )
        except ValidationError:
            continue

        seen_ids.add(opp_id)
        total_score = (
            breakdown.role_alignment
            + breakdown.skill_overlap
            + breakdown.seniority_fit
            + breakdown.proof_of_work
            + breakdown.role_clarity
        )
        if highest_score is None or total_score > highest_score:
            highest_score = total_score

        if total_score < request.min_score:
            continue

        verdict = str(entry.get("verdict") or "Strong overall match.").strip()[:300]
        highlights = [
            str(h).strip()[:120]
            for h in (entry.get("matched_highlights") or [])
            if isinstance(h, str) and h.strip()
        ][:3]
        risks = [
            str(r).strip()[:120]
            for r in (entry.get("missing_or_risks") or [])
            if isinstance(r, str) and r.strip()
        ][:2]

        scored_items.append(
            AIScoutItem(
                opportunity=OpportunityResponse.model_validate(opp_by_id[opp_id]),
                ai_score=total_score,
                verdict=verdict,
                breakdown=breakdown,
                matched_highlights=highlights,
                missing_or_risks=risks,
            )
        )

    scored_items.sort(key=lambda item: item.ai_score, reverse=True)
    return AIScoutResponse(
        min_score=request.min_score,
        evaluated_count=evaluated_count,
        qualified_count=len(scored_items),
        highest_score_found=highest_score,
        items=scored_items,
    )
