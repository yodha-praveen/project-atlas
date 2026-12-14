from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.ai_scout import AIScoutRequest, AIScoutResponse
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import ExperienceLevel, OpportunityType, WorkMode
from app.schemas.recommendation import RecommendationResponse
from app.services.ai_client import (
    AIClient,
    AIProviderError,
    AIUnavailableError,
    get_ai_client,
)
from app.services.ai_scout_service import run_ai_scout
from app.services.analysis_prompt import InvalidAnalysisError
from app.services.matching_service import get_recommendations
from app.services.profile_service import ProfileNotFoundError


router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"],
)


@router.get("", response_model=PaginatedResponse[RecommendationResponse])
def read_my_recommendations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    country: str | None = Query(default=None, min_length=1, max_length=100),
    opportunity_type: OpportunityType | None = None,
    work_mode: WorkMode | None = None,
    posted_within_days: int | None = Query(default=None, ge=1, le=90),
    experience_level: ExperienceLevel | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return get_recommendations(
            db,
            current_user.id,
            limit,
            offset,
            country=country,
            opportunity_type=opportunity_type,
            work_mode=work_mode,
            posted_within_days=posted_within_days,
            experience_level=experience_level,
        )
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )


@router.post("/ai-scout", response_model=AIScoutResponse)
def ai_scout_recommendations(
    body: AIScoutRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return run_ai_scout(db, current_user.id, body or AIScoutRequest(), client)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI Scout is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not score opportunities right now. Try again later.",
        )