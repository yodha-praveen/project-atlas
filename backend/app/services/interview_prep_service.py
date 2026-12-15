from datetime import datetime, timedelta, timezone
import json

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.interview_prep import InterviewPrep
from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.repositories.interview_prep_repository import (
    count_all_interview_preps_since,
    count_interview_preps_since,
    create_interview_prep,
    get_interview_prep,
)
from app.schemas.interview_prep import (
    InterviewAnswerGrade,
    InterviewAnswerRequest,
    InterviewPrepContent,
    InterviewPrepResponse,
)
from app.services.ai_client import AIClient
from app.services.analysis_prompt import InvalidAnalysisError, prompt_fingerprint
from app.services.analysis_service import DailyLimitReachedError
from app.services.matching_service import score_opportunity
from app.services.opportunity_service import get_opportunity
from app.services.profile_service import get_user_profile

DAILY_PREP_LIMIT = 20
LIMIT_WINDOW = timedelta(hours=24)
MAX_DESCRIPTION_CHARS = 6000
MAX_RESUME_SNIPPET_CHARS = 4500

INTERVIEW_PREP_INSTRUCTIONS = """You are a senior engineering hiring manager and interview coach preparing a candidate for a specific role.
Tailor the technical depth and terminology to the candidate's engineering stream/education (e.g., CS/IT DSA & system design, ECE/VLSI RTL/STA/embedded, Mechanical CAD/FEA/GD&T/thermo, Civil structural/codes, etc.), their real projects/GitHub repos, and the job description.
Return ONLY a single valid JSON object with these exact keys:
- "focus_areas": list of 4 to 8 core technical and domain topics the candidate should review for this role.
- "questions": list of 9 realistic, high-signal interview questions (3 "easy", 3 "medium", and 3 "advanced"), ordered from easy to advanced, each an object with:
  - "question": crisp, specific interview question (referencing real tools, architecture, or candidate projects where helpful)
  - "difficulty": exactly one of "easy", "medium", or "advanced" (3 easy foundational questions, 3 medium applied/debugging/project-deep-dive questions, 3 advanced system-design/scaling/optimization questions)
  - "category": one of "technical", "system_or_domain", or "behavioral"
  - "what_interviewer_looks_for": detailed rubric listing the exact concepts, trade-offs, and metrics a top candidate covers
- "gap_closing_plan": list of 4 to 6 detailed, practical study and hands-on prep steps to close skill gaps before the interview, each an object with:
  - "topic": specific skill or gap topic
  - "timeframe": concrete schedule window (e.g., "Days 1-2", "Days 3-4", "Weekend Sprint")
  - "action": detailed step-by-step study/implementation instructions referencing exact concepts, patterns, or tools from the job description
  - "deliverable": concrete proof or mini-artifact the candidate should produce to verify readiness."""


def _build_prep_data(profile: Profile, opportunity: Opportunity) -> str:
    match = score_opportunity(profile, opportunity)
    pow_summary = getattr(profile, "proof_of_work_summary", None) or {}
    top_repos = pow_summary.get("top_repos") if isinstance(pow_summary, dict) else []
    candidate = {
        "headline": profile.headline,
        "education_stream": profile.education,
        "graduation_year": profile.graduation_year,
        "target_roles": profile.target_roles,
        "skills": profile.skills,
        "verified_github_skills": getattr(profile, "verified_skills", None) or [],
        "top_github_repos": (top_repos or [])[:4],
        "matched_skills": match.matched_skills,
        "resume_excerpt": (profile.resume_text or "")[:MAX_RESUME_SNIPPET_CHARS] or None,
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


def _parse_prep(raw: str) -> InterviewPrepContent:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise InvalidAnalysisError("The answer contains no JSON object.")
    try:
        data = json.loads(raw[start : end + 1])
        return InterviewPrepContent.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise InvalidAnalysisError("The answer is not valid interview prep JSON.") from exc


def _to_response(row: InterviewPrep, cached: bool) -> InterviewPrepResponse:
    return InterviewPrepResponse(
        opportunity_id=row.opportunity_id,
        cached=cached,
        created_at=row.created_at,
        prep=InterviewPrepContent.model_validate(row.content),
    )


def generate_interview_prep(
    db: Session,
    user_id: int,
    opportunity_id: int,
    client: AIClient,
    now: datetime | None = None,
) -> InterviewPrepResponse:
    now = now or datetime.now(timezone.utc)

    profile = get_user_profile(db, user_id)
    opportunity = get_opportunity(db, opportunity_id)

    data = _build_prep_data(profile, opportunity)
    fingerprint = prompt_fingerprint(INTERVIEW_PREP_INSTRUCTIONS, data)

    stored = get_interview_prep(db, user_id, opportunity_id, fingerprint)
    if stored is not None:
        return _to_response(stored, cached=True)

    if count_interview_preps_since(db, user_id, now - LIMIT_WINDOW) >= DAILY_PREP_LIMIT:
        raise DailyLimitReachedError

    if count_all_interview_preps_since(db, now - LIMIT_WINDOW) >= settings.daily_global_analysis_limit:
        raise DailyLimitReachedError

    raw = client.generate(INTERVIEW_PREP_INSTRUCTIONS, data)
    content = _parse_prep(raw)

    try:
        row = create_interview_prep(
            db,
            user_id,
            opportunity_id,
            fingerprint,
            content.model_dump(),
        )
    except IntegrityError:
        db.rollback()
        stored = get_interview_prep(db, user_id, opportunity_id, fingerprint)
        if stored is None:
            raise
        return _to_response(stored, cached=True)

    return _to_response(row, cached=False)


ANSWER_GRADE_INSTRUCTIONS = """You are an engineering interviewer grading a candidate's practice answer against the question rubric.
Return ONLY a single valid JSON object with these exact keys:
- "score": integer from 1 to 10
- "verdict": short label ("Strong", "Solid", or "Needs Work")
- "strengths": list of 1 to 3 specific things the candidate got right
- "missed_points": list of 1 to 3 key technical or STAR points missing from their answer
- "improved_sample_answer": a concise, crisp model answer (3 to 5 sentences) tailored to this role."""


def grade_interview_answer(
    db: Session,
    user_id: int,
    opportunity_id: int,
    req: InterviewAnswerRequest,
    client: AIClient,
) -> InterviewAnswerGrade:
    profile = get_user_profile(db, user_id)
    opportunity = get_opportunity(db, opportunity_id)

    payload = json.dumps(
        {
            "role": opportunity.title,
            "company": opportunity.company_name,
            "candidate_stream": profile.education,
            "question": req.question,
            "rubric": req.what_interviewer_looks_for,
            "candidate_answer": req.answer,
        },
        ensure_ascii=True,
        indent=2,
    )
    raw = client.generate(ANSWER_GRADE_INSTRUCTIONS, payload)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise InvalidAnalysisError("The answer contains no JSON object.")
    try:
        data = json.loads(raw[start : end + 1])
        return InterviewAnswerGrade.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise InvalidAnalysisError("The answer is not valid grading JSON.") from exc
