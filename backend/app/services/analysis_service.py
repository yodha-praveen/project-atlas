from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.analysis import Analysis
from app.repositories.analysis_repository import (
    count_all_analyses_since,
    count_analyses_since,
    create_analysis,
    get_analysis,
)
from app.schemas.analysis import AnalysisContent, AnalysisResponse
from app.services.ai_client import AIClient
from app.services.analysis_prompt import (
    INSTRUCTIONS,
    build_data,
    parse_analysis,
    prompt_fingerprint,
)
from app.services.matching_service import score_opportunity
from app.services.opportunity_service import get_opportunity
from app.services.profile_service import get_user_profile

DAILY_ANALYSIS_LIMIT = 20
LIMIT_WINDOW = timedelta(hours=24)


class DailyLimitReachedError(Exception):
    pass


def to_response(row: Analysis, cached: bool) -> AnalysisResponse:
    return AnalysisResponse(
        opportunity_id=row.opportunity_id,
        cached=cached,
        created_at=row.created_at,
        analysis=AnalysisContent.model_validate(row.content),
    )


def analyze_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
    client: AIClient,
    now: datetime | None = None,
) -> AnalysisResponse:
    now = now or datetime.now(timezone.utc)

    profile = get_user_profile(db, user_id)
    opportunity = get_opportunity(db, opportunity_id)
    match = score_opportunity(profile, opportunity)

    data = build_data(profile, opportunity, match)
    fingerprint = prompt_fingerprint(INSTRUCTIONS, data)

    stored = get_analysis(db, user_id, opportunity_id, fingerprint)

    if stored is not None:
        return to_response(stored, cached=True)

    recent = count_analyses_since(db, user_id, now - LIMIT_WINDOW)

    if recent >= DAILY_ANALYSIS_LIMIT:
        raise DailyLimitReachedError

    if count_all_analyses_since(db, now - LIMIT_WINDOW) >= settings.daily_global_analysis_limit:
        raise DailyLimitReachedError

    raw = client.generate(INSTRUCTIONS, data)
    content = parse_analysis(raw)

    try:
        row = create_analysis(
            db,
            user_id,
            opportunity_id,
            fingerprint,
            content.model_dump(),
        )
    except IntegrityError:
        db.rollback()

        stored = get_analysis(db, user_id, opportunity_id, fingerprint)

        if stored is None:
            raise

        return to_response(stored, cached=True)

    return to_response(row, cached=False)