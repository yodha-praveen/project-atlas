import json
import logging

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.schemas.ai_scout import (
    AIScoutDimensionBreakdown,
    AIScoutItem,
    AIScoutRequest,
    AIScoutResponse,
)
from app.services.ai_client import AIClient
from app.services.analysis_prompt import InvalidAnalysisError
from app.services.matching_service import get_recommendations
from app.services.profile_service import get_user_profile

SHORTLIST_LIMIT = 20
MAX_RESUME_CHARS = 5000
MAX_JOB_DESC_CHARS = 900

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


def _build_scout_payload(profile, shortlist_items, request: AIScoutRequest) -> str:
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
            "opportunity_id": item.opportunity.id,
            "title": item.opportunity.title,
            "company_name": item.opportunity.company_name,
            "opportunity_type": item.opportunity.opportunity_type,
            "location": item.opportunity.location,
            "work_mode": item.opportunity.work_mode,
            "heuristic_score": item.score,
            "description": (item.opportunity.description or "")[:MAX_JOB_DESC_CHARS],
        }
        for item in shortlist_items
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


def run_ai_scout(
    db: Session,
    user_id: int,
    request: AIScoutRequest,
    client: AIClient,
) -> AIScoutResponse:
    profile = get_user_profile(db, user_id)

    shortlist = get_recommendations(
        db,
        user_id,
        limit=SHORTLIST_LIMIT,
        offset=0,
        country=request.country,
        opportunity_type=request.opportunity_type,
        work_mode=request.work_mode,
        posted_within_days=request.posted_within_days,
        experience_level=request.experience_level,
    )
    shortlist_items = shortlist["items"]
    if not shortlist_items:
        return AIScoutResponse(
            min_score=request.min_score,
            evaluated_count=0,
            qualified_count=0,
            highest_score_found=None,
            items=[],
        )

    opp_by_id = {item.opportunity.id: item.opportunity for item in shortlist_items}
    payload = _build_scout_payload(profile, shortlist_items, request)
    raw = client.generate(AI_SCOUT_INSTRUCTIONS, payload)
    evaluations = _parse_scout_evaluations(raw)

    scored_items: list[AIScoutItem] = []
    highest_score: int | None = None

    for entry in evaluations:
        if not isinstance(entry, dict):
            continue
        opp_id = entry.get("opportunity_id")
        if opp_id not in opp_by_id:
            continue
        try:
            breakdown = AIScoutDimensionBreakdown.model_validate(
                entry.get("breakdown") or {}
            )
        except ValidationError:
            continue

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
                opportunity=opp_by_id[opp_id],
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
        evaluated_count=len(shortlist_items),
        qualified_count=len(scored_items),
        highest_score_found=highest_score,
        items=scored_items,
    )
