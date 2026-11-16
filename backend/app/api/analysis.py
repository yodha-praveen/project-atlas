from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.analysis import AnalysisResponse
from app.services.ai_client import (
    AIClient,
    AIProviderError,
    AIUnavailableError,
    get_ai_client,
)
from app.services.analysis_prompt import InvalidAnalysisError
from app.services.analysis_service import (
    DailyLimitReachedError,
    analyze_opportunity,
)
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.profile_service import ProfileNotFoundError


router = APIRouter(
    prefix="/opportunities",
    tags=["Analysis"],
)


@router.post("/{opportunity_id}/analysis", response_model=AnalysisResponse)
def analyze_my_fit(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return analyze_opportunity(db, current_user.id, opportunity_id, client)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    except DailyLimitReachedError:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily analysis limit reached. Try again later.",
        )
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI analysis is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not produce an analysis. Try again later.",
        )