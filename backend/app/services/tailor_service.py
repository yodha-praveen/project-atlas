from datetime import datetime, timedelta, timezone
import json
import logging

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.models.resume_tailoring import ResumeTailoring
from app.repositories.tailor_repository import (
    count_all_tailorings_since,
    count_tailorings_since,
    create_tailoring,
    get_tailoring,
)
from app.schemas.tailor import TailorContent, TailorResponse
from app.services.ai_client import AIClient
from app.services.analysis_prompt import InvalidAnalysisError, prompt_fingerprint
from app.services.analysis_service import DailyLimitReachedError
from app.services.opportunity_service import get_opportunity
from app.services.profile_service import get_user_profile

DAILY_TAILOR_LIMIT = 20
LIMIT_WINDOW = timedelta(hours=24)
MAX_RESUME_TAILOR_CHARS = 8000
MAX_DESCRIPTION_CHARS = 6000

logger = logging.getLogger(__name__)

TAILOR_INSTRUCTIONS = """You are an executive engineering career coach and ATS resume specialist tailoring a candidate's real resume for a specific job posting.
Use ONLY facts, companies, projects, education, links, metrics, and skills grounded in the candidate's resume or verified GitHub profile—never invent fake experience, companies, or numbers.
Return ONLY a single valid JSON object with these exact keys:
- "tailored_bullets": list of 4 to 6 detailed, high-impact resume bullet points following the formula:
  [Strong Action Verb] + [Specific Technical Work / Architecture / Tools from Candidate's Projects or Experience] + [Exact Verified Metrics, Scale, or Concrete Engineering Outcome from Resume].
  Every bullet must highlight real project depth (APIs, protocols, algorithms, hardware, latency, accuracy, throughput, test coverage, or user/data scale actually present in the resume) and mirror the target job's terminology.
- "keywords_to_highlight": list of up to 10 relevant technical keywords or tools from the job description that match or belong on their resume.
- "outreach_note": a detailed, ready-to-send Recruiter / Hiring-Manager / Referral outreach message (130 to 220 words) formatted cleanly with:
  1) A crisp Subject line ("Subject: ..."),
  2) A personalized opening referencing the exact role & company,
  3) Two concrete project/experience proof points with real metrics and tech stack from the candidate's resume/GitHub, and
  4) A polite closing asking for a brief chat or referral.
- "resume_draft": a complete, executive-grade, submission-ready 1-page ATS resume built from the candidate's real resume and tailored to this job, with keys:
  - "phone": string or null (from resume, or null)
  - "links": list of up to 4 profile/portfolio URLs from resume or GitHub/portfolio (e.g. GitHub, LinkedIn, Portfolio)
  - "professional_summary": crisp 3 to 4 sentence executive summary highlighting engineering domain, core stack, and flagship project/internship impact tailored to this role
  - "education_entries": list of {"degree": str, "institution": str, "year": str, "details": str}
  - "experience": list of {"role": str, "company": str, "duration": str, "bullets": list[str]} with 2 to 4 detailed, metric-backed bullets per role (empty list if none in resume)
  - "projects": list of {"name": str, "tech_stack": str, "bullets": list[str]} with 2 to 4 detailed, metric-backed bullets per project explaining what was built, how it works, and measurable results
  - "skills_grouped": list of {"category": str, "items": list[str]} (cleanly grouped e.g. Languages, Frameworks & Tools, Core/Hardware, Databases & Cloud)
  - "achievements": list of up to 5 certifications, hackathon wins, or achievements from resume (empty list if none)."""


class ResumeRequiredError(Exception):
    pass


def _build_tailor_data(profile: Profile, opportunity: Opportunity) -> str:
    resume_snippet = (profile.resume_text or "")[:MAX_RESUME_TAILOR_CHARS]
    description = (opportunity.description or "")[:MAX_DESCRIPTION_CHARS]
    pow_summary = getattr(profile, "proof_of_work_summary", None) or {}
    top_repos = pow_summary.get("top_repos") if isinstance(pow_summary, dict) else []
    candidate_context = {
        "headline": profile.headline,
        "education": profile.education,
        "graduation_year": profile.graduation_year,
        "skills": profile.skills or [],
        "verified_github_skills": getattr(profile, "verified_skills", None) or [],
        "github_username": getattr(profile, "github_username", None),
        "portfolio_url": getattr(profile, "portfolio_url", None),
        "top_github_repos": (top_repos or [])[:4],
    }
    posting = {
        "title": opportunity.title,
        "company": opportunity.company_name,
        "type": opportunity.opportunity_type,
        "location": opportunity.location,
        "work_mode": opportunity.work_mode,
        "description": description,
    }
    return (
        f"<resume>\n{resume_snippet}\n</resume>\n\n"
        f"<candidate_context>\n{json.dumps(candidate_context, ensure_ascii=True, indent=2)}\n</candidate_context>\n\n"
        f"<opportunity>\n{json.dumps(posting, ensure_ascii=True, indent=2)}\n</opportunity>"
    )


def _parse_tailoring(raw: str) -> TailorContent:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise InvalidAnalysisError("The answer contains no JSON object.")
    try:
        data = json.loads(raw[start : end + 1])
        return TailorContent.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning("Tailor JSON validation failed: %s: %s", type(exc).__name__, exc)
        raise InvalidAnalysisError("The answer is not valid tailoring JSON.") from exc


def _verify_keywords_against_resume(
    content: TailorContent,
    profile: Profile,
) -> TailorContent:
    corpus = " ".join(
        [
            profile.resume_text or "",
            profile.headline or "",
            profile.education or "",
            *(profile.skills or []),
            *(getattr(profile, "verified_skills", None) or []),
        ]
    ).lower()

    verified: list[str] = []
    unverified: list[str] = []
    for kw in content.keywords_to_highlight:
        if kw.lower() in corpus:
            verified.append(kw)
        else:
            unverified.append(kw)

    return TailorContent(
        tailored_bullets=content.tailored_bullets,
        keywords_to_highlight=verified or content.keywords_to_highlight,
        gap_keywords_not_on_resume=unverified if verified else [],
        outreach_note=content.outreach_note,
        resume_draft=content.resume_draft,
    )


def _to_response(row: ResumeTailoring, cached: bool) -> TailorResponse:
    return TailorResponse(
        opportunity_id=row.opportunity_id,
        cached=cached,
        created_at=row.created_at,
        tailoring=TailorContent.model_validate(row.content),
    )


def tailor_resume_for_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
    client: AIClient,
    now: datetime | None = None,
) -> TailorResponse:
    now = now or datetime.now(timezone.utc)

    profile = get_user_profile(db, user_id)
    if not profile.resume_text or not profile.resume_text.strip():
        raise ResumeRequiredError

    opportunity = get_opportunity(db, opportunity_id)
    data = _build_tailor_data(profile, opportunity)
    fingerprint = prompt_fingerprint(TAILOR_INSTRUCTIONS, data)

    stored = get_tailoring(db, user_id, opportunity_id, fingerprint)
    if stored is not None:
        return _to_response(stored, cached=True)

    if count_tailorings_since(db, user_id, now - LIMIT_WINDOW) >= DAILY_TAILOR_LIMIT:
        raise DailyLimitReachedError

    if count_all_tailorings_since(db, now - LIMIT_WINDOW) >= settings.daily_global_analysis_limit:
        raise DailyLimitReachedError

    raw = client.generate(TAILOR_INSTRUCTIONS, data)
    content = _verify_keywords_against_resume(_parse_tailoring(raw), profile)

    try:
        row = create_tailoring(
            db,
            user_id,
            opportunity_id,
            fingerprint,
            content.model_dump(),
        )
    except IntegrityError:
        db.rollback()
        stored = get_tailoring(db, user_id, opportunity_id, fingerprint)
        if stored is None:
            raise
        return _to_response(stored, cached=True)

    return _to_response(row, cached=False)
