from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import ExperienceLevel
from app.schemas.startup import (
    EngineeringFrontierResponse,
    FundingStage,
    StartupOrbitResponse,
    StartupReadinessResponse,
    StartupResponse,
)
from app.services.startup_service import (
    StartupNotFoundError,
    get_engineering_frontiers,
    get_startup,
    get_startup_list,
    get_startup_orbit,
    get_startup_readiness,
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
    target_roles_only: bool = False,
    current_user: User = Depends(get_current_user),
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
        target_roles_only=target_roles_only,
        user_id=current_user.id,
    )


@router.get("/orbit", response_model=StartupOrbitResponse)
def read_startup_orbit(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_startup_orbit(db, current_user.id)


@router.get("/readiness", response_model=StartupReadinessResponse)
def read_startup_readiness(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_startup_readiness(db, current_user.id)


@router.get("/frontier", response_model=EngineeringFrontierResponse)
def read_engineering_frontiers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_engineering_frontiers(db, current_user.id)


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