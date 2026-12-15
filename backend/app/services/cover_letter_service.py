import json
import logging

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.models.user import User
from app.schemas.cover_letter import CoverLetterRequest, CoverLetterResponse
from app.services.ai_client import AIClient
from app.services.analysis_prompt import InvalidAnalysisError
from app.services.opportunity_service import get_opportunity
from app.services.profile_service import get_user_profile

MAX_RESUME_EXCERPT_CHARS = 7500
MAX_DESCRIPTION_CHARS = 6000

logger = logging.getLogger(__name__)

COVER_LETTER_INSTRUCTIONS = """You are an executive engineering career coach writing a detailed, high-signal, submission-ready cover letter and ATS application answer.
Use ONLY facts, education, skills, GitHub repositories, projects, and verified metrics grounded in the candidate's profile and resume—never invent fake companies, metrics, or degrees.
Return ONLY a single valid JSON object with these exact keys:
- "subject_line": a crisp, professional email subject line for the application (under 100 chars).
- "why_us_answer": a detailed, persuasive 4 to 6 sentence answer for ATS form boxes ("Why do you want to work here?" / "Why are you a strong fit?"), connecting the company's specific product/engineering challenges to 2 real candidate projects or experiences with exact tech stack and verified metrics.
- "cover_letter": a polished, executive 4-paragraph cover letter (260 to 360 words) addressed to the Hiring Team at the company, matching the requested tone:
  1) Opening: tailored hook naming the role, company, and core engineering alignment;
  2) Technical Depth 1: concrete project or internship architecture, tools, and verified metrics from the resume/GitHub;
  3) Technical Depth 2 & Team Impact: second complementary project/skillset and how it drives day-1 execution;
  4) Closing: confident call-to-action with portfolio/GitHub reference and sign-off with the candidate's real name.
- "key_proof_points": list of up to 6 concrete skills, projects, or verified outcomes from the candidate's profile/resume that were cited."""


def _build_cover_letter_payload(
    user: User | None,
    profile: Profile,
    opportunity: Opportunity,
    request: CoverLetterRequest,
) -> str:
    pow_summary = profile.proof_of_work_summary or {}
    top_repos = pow_summary.get("top_repos") if isinstance(pow_summary, dict) else []
    candidate = {
        "full_name": user.full_name if user else "Candidate",
        "headline": profile.headline,
        "education": profile.education,
        "graduation_year": profile.graduation_year,
        "location": profile.location,
        "skills": profile.skills or [],
        "verified_github_skills": profile.verified_skills or [],
        "github_username": profile.github_username,
        "portfolio_url": profile.portfolio_url,
        "top_repos": (top_repos or [])[:4],
        "resume_excerpt": (profile.resume_text or "")[:MAX_RESUME_EXCERPT_CHARS] or None,
        "requested_tone": request.tone,
        "candidate_custom_note": request.custom_note,
    }
    posting = {
        "title": opportunity.title,
        "company": opportunity.company_name,
        "type": opportunity.opportunity_type,
        "location": opportunity.location,
        "work_mode": opportunity.work_mode,
        "description": (opportunity.description or "")[:MAX_DESCRIPTION_CHARS],
    }
    return (
        f"<candidate>\n{json.dumps(candidate, ensure_ascii=True, indent=2)}\n</candidate>\n\n"
        f"<opportunity>\n{json.dumps(posting, ensure_ascii=True, indent=2)}\n</opportunity>"
    )


def _parse_cover_letter(raw: str) -> CoverLetterResponse:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise InvalidAnalysisError("The answer contains no JSON object.")
    try:
        data = json.loads(raw[start : end + 1])
        result = CoverLetterResponse.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning(
            "Cover letter JSON validation failed: %s: %s", type(exc).__name__, exc
        )
        raise InvalidAnalysisError("The answer is not valid cover letter JSON.") from exc
    if not result.cover_letter or not result.why_us_answer:
        raise InvalidAnalysisError("Cover letter response is missing required text.")
    return result


def generate_cover_letter(
    db: Session,
    user_id: int,
    opportunity_id: int,
    request: CoverLetterRequest,
    client: AIClient,
) -> CoverLetterResponse:
    profile = get_user_profile(db, user_id)
    opportunity = get_opportunity(db, opportunity_id)
    user = db.get(User, user_id)

    payload = _build_cover_letter_payload(user, profile, opportunity, request)
    raw = client.generate(COVER_LETTER_INSTRUCTIONS, payload)
    return _parse_cover_letter(raw)
