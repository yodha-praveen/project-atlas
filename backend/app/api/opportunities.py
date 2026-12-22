from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.repositories.profile_repository import get_profile_by_user_id
from app.schemas.backchannel import BackchannelResponse
from app.schemas.common import PaginatedResponse
from app.schemas.eligibility import EligibilityResponse
from app.schemas.hiring_pulse import PostingPulseResponse
from app.schemas.opportunity import (
    ExperienceLevel,
    ExternalJobImportRequest,
    ExternalJobImportResponse,
    OpportunityResponse,
    OpportunityType,
    WorkMode,
)
from app.services.backchannel_service import build_backchannel_playbook
from app.services.eligibility_service import check_opportunity_eligibility
from app.services.external_job_service import (
    ExternalJobImportError,
    import_external_job,
)
from app.services.hiring_pulse_service import compute_posting_pulse
from app.services.opportunity_service import (
    OpportunityNotFoundError,
    get_opportunity,
    get_opportunity_list,
)
from app.services.semantic_search import (
    SemanticSearchResponse,
    semantic_search_opportunities,
)


router = APIRouter(
    prefix="/opportunities",
    tags=["Opportunities"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=PaginatedResponse[OpportunityResponse])
def read_opportunities(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    opportunity_type: OpportunityType | None = None,
    work_mode: WorkMode | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    startup_id: int | None = Query(default=None, ge=1),
    include_closed: bool = False,
    country: str | None = Query(default=None, min_length=1, max_length=100),
    posted_within_days: int | None = Query(default=None, ge=1, le=90),
    hide_stale: bool = False,
    experience_level: ExperienceLevel | None = None,
    target_roles_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_opportunity_list(
        db,
        limit,
        offset,
        opportunity_type,
        work_mode,
        search,
        startup_id,
        include_closed=include_closed,
        country=country,
        posted_within_days=posted_within_days,
        hide_stale=hide_stale,
        experience_level=experience_level,
        target_roles_only=target_roles_only,
        user_id=current_user.id,
    )


@router.post("/import-url", response_model=ExternalJobImportResponse)
def import_opportunity_from_url(
    payload: ExternalJobImportRequest,
    db: Session = Depends(get_db),
):
    try:
        return import_external_job(db, payload)
    except ExternalJobImportError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )


@router.get("/semantic-search", response_model=SemanticSearchResponse)
def semantic_search(
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=20, ge=1, le=50),
    country: str | None = Query(default=None, min_length=1, max_length=100),
    experience_level: ExperienceLevel | None = None,
    db: Session = Depends(get_db),
):
    return semantic_search_opportunities(
        db,
        q,
        limit=limit,
        country=country,
        experience_level=experience_level,
    )


@router.get("/{opportunity_id}", response_model=OpportunityResponse)
def read_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    try:
        return get_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )


@router.get("/{opportunity_id}/eligibility", response_model=EligibilityResponse)
def read_opportunity_eligibility(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        opportunity = get_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    profile = get_profile_by_user_id(db, current_user.id)
    return check_opportunity_eligibility(opportunity, profile)


@router.get("/{opportunity_id}/pulse", response_model=PostingPulseResponse)
def read_opportunity_pulse(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    try:
        opportunity = get_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    return compute_posting_pulse(db, opportunity)


@router.get("/{opportunity_id}/backchannel", response_model=BackchannelResponse)
def read_opportunity_backchannel(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        opportunity = get_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    profile = get_profile_by_user_id(db, current_user.id)
    return build_backchannel_playbook(opportunity, current_user, profile)