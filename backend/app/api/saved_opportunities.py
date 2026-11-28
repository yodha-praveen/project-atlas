from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.saved_opportunity import SavedOpportunityResponse
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.saved_opportunity_service import (
    SavedOpportunityNotFoundError,
    get_saved_opportunity_list,
    remove_saved_opportunity,
    save_opportunity,
)


router = APIRouter(
    prefix="/saved-opportunities",
    tags=["Saved Opportunities"],
)


@router.get("", response_model=PaginatedResponse[SavedOpportunityResponse])
def read_saved_opportunities(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_saved_opportunity_list(db, current_user.id, limit, offset)


@router.put("/{opportunity_id}", response_model=SavedOpportunityResponse)
def save_my_opportunity(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return save_opportunity(db, current_user.id, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )


@router.delete("/{opportunity_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsave_my_opportunity(
    opportunity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        remove_saved_opportunity(db, current_user.id, opportunity_id)
    except SavedOpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved opportunity not found",
        )