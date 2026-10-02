from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.schemas.opportunity import OpportunityResponse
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


@router.get("", response_model=list[OpportunityResponse])
def read_opportunities(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return get_opportunity_list(db, limit, offset)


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