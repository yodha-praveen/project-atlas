from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.analysis import AnalysisResponse
from app.schemas.cover_letter import CoverLetterRequest, CoverLetterResponse
from app.schemas.interview_prep import (
    InterviewAnswerGrade,
    InterviewAnswerRequest,
    InterviewPrepResponse,
)
from app.schemas.tailor import TailorResponse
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
from app.services.cover_letter_service import generate_cover_letter
from app.services.interview_prep_service import (
    generate_interview_prep,
    grade_interview_answer,
)
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.profile_service import ProfileNotFoundError
from app.services.tailor_service import (
    ResumeRequiredError,
    tailor_resume_for_opportunity,
)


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


@router.post("/{opportunity_id}/tailor", response_model=TailorResponse)
def tailor_my_resume(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return tailor_resume_for_opportunity(db, current_user.id, opportunity_id, client)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )
    except ResumeRequiredError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload your PDF resume on the Profile page first to generate tailored bullets.",
        )
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    except DailyLimitReachedError:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily tailoring limit reached. Try again later.",
        )
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI tailoring is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not tailor your resume. Try again later.",
        )


@router.post("/{opportunity_id}/interview-prep", response_model=InterviewPrepResponse)
def prepare_for_interview(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return generate_interview_prep(db, current_user.id, opportunity_id, client)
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
            detail="Daily interview prep limit reached. Try again later.",
        )
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI interview prep is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not generate interview prep. Try again later.",
        )


@router.post("/{opportunity_id}/interview-prep/grade", response_model=InterviewAnswerGrade)
def grade_my_interview_answer(
    opportunity_id: int,
    body: InterviewAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return grade_interview_answer(db, current_user.id, opportunity_id, body, client)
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
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI grading is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not grade your answer. Try again later.",
        )


@router.post("/{opportunity_id}/cover-letter", response_model=CoverLetterResponse)
def create_cover_letter(
    opportunity_id: int,
    body: CoverLetterRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
):
    try:
        return generate_cover_letter(
            db,
            current_user.id,
            opportunity_id,
            body or CoverLetterRequest(),
            client,
        )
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
    except AIUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI cover letter generator is not configured.",
        )
    except (AIProviderError, InvalidAnalysisError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not generate a cover letter. Try again later.",
        )