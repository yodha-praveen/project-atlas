from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_admin
from app.database.connection import get_db
from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.schemas.opportunity import (
    OpportunityCreate,
    OpportunityResponse,
    OpportunityUpdate,
)
from app.services.opportunity_management_service import (
    DuplicateApplicationUrlError,
    OpportunityInUseError,
    close_opportunity,
    remove_opportunity,
    reopen_opportunity,
    update_opportunity,
)
from app.services.opportunity_service import OpportunityNotFoundError

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(get_current_admin)],
)


@router.post(
    "/opportunities",
    response_model=OpportunityResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_opportunity(
    data: OpportunityCreate,
    db: Session = Depends(get_db),
):
    if get_opportunity_by_application_url(db, data.application_url) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Opportunity with this application_url already exists",
        )
    return create_opportunity(db, data)


@router.patch(
    "/opportunities/{opportunity_id}",
    response_model=OpportunityResponse,
)
def admin_update_opportunity(
    opportunity_id: int,
    data: OpportunityUpdate,
    db: Session = Depends(get_db),
):
    try:
        return update_opportunity(db, opportunity_id, data)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    except DuplicateApplicationUrlError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="application_url already belongs to another opportunity",
        )


@router.post(
    "/opportunities/{opportunity_id}/close",
    response_model=OpportunityResponse,
)
def admin_close_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    try:
        return close_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )


@router.post(
    "/opportunities/{opportunity_id}/reopen",
    response_model=OpportunityResponse,
)
def admin_reopen_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    try:
        return reopen_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )


@router.delete(
    "/opportunities/{opportunity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def admin_delete_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    try:
        remove_opportunity(db, opportunity_id)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    except OpportunityInUseError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete opportunity: referenced by {', '.join(error.references)}",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
