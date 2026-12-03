from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import (
    OpportunityResponse,
    OpportunityType,
    WorkMode,
)
from app.services.opportunity_service import (
    OpportunityNotFoundError,
    get_opportunity,
    get_opportunity_list,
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