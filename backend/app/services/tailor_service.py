from datetime import datetime, timedelta, timezone
import json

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

TAILOR_INSTRUCTIONS = """You are a career coach helping an engineering candidate tailor their existing resume for a specific job posting.
Use ONLY facts, projects, and skills grounded in the candidate's resume—never invent fake experience or metrics.
Return ONLY a single valid JSON object with these exact keys:
- "tailored_bullets": list of 3 to 5 strong, action-verb resume bullet points rewritten to highlight the candidate's relevant experience using the job's terminology.
- "keywords_to_highlight": list of up to 8 relevant technical keywords or tools from the job description that match or belong on their resume.
- "outreach_note": a concise 2 to 4 sentence cold-email or LinkedIn referral note to a recruiter or hiring manager for this specific role."""


class ResumeRequiredError(Exception):
    pass


def _build_tailor_data(profile: Profile, opportunity: Opportunity) -> str:
    resume_snippet = (profile.resume_text or "")[:MAX_RESUME_TAILOR_CHARS]
    description = (opportunity.description or "")[:MAX_DESCRIPTION_CHARS]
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
