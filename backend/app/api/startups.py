from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import ExperienceLevel
from app.schemas.startup import FundingStage, StartupResponse
from app.services.startup_service import (
    StartupNotFoundError,
    get_startup,
    get_startup_list,
)


router = APIRouter(
    prefix="/startups",
    tags=["Startups"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=PaginatedResponse[StartupResponse])
def read_startups(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    funding_stage: FundingStage | None = None,
    is_hiring: bool | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    country: str | None = Query(default=None, min_length=1, max_length=100),
    experience_level: ExperienceLevel | None = None,
    db: Session = Depends(get_db),
):
    return get_startup_list(
        db,
        limit,
        offset,
        funding_stage,
        is_hiring,
        search,
        country,
        experience_level,
    )


@router.get("/{startup_id}", response_model=StartupResponse)
def read_startup(
    startup_id: int,
    db: Session = Depends(get_db),
):
    try:
        return get_startup(db, startup_id)
    except StartupNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Startup not found",
        )