from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_admin
from app.database.connection import get_db
from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.schemas.admin import (
    AdminOverviewResponse,
    FeedSyncRunResponse,
    TriggerSyncRequest,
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
from app.services.sync_runner_service import (
    create_sync_run,
    get_admin_overview,
    get_running_sync,
    load_preset_sources,
    run_preset_sync_background,
)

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


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(db: Session = Depends(get_db)):
    return get_admin_overview(db)


@router.post(
    "/sync-feeds",
    response_model=FeedSyncRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def admin_trigger_sync_feeds(
    background_tasks: BackgroundTasks,
    body: TriggerSyncRequest | None = None,
    db: Session = Depends(get_db),
):
    if get_running_sync(db) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A feed sync is already in progress.",
        )

    preset = body.preset if body else "india-core"
    try:
        sources = load_preset_sources(preset)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )

    run = create_sync_run(
        db,
        trigger="manual",
        preset=preset,
        sources_total=len(sources),
    )
    background_tasks.add_task(run_preset_sync_background, run.id, preset)
    return run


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
