from sqlalchemy.orm import Session

from app.models.application import Application
from app.repositories.application_repository import (
    create_application,
    delete_application,
    get_application,
    get_application_for_opportunity,
    list_applications,
    update_application,
)
from app.repositories.opportunity_repository import get_opportunity_by_id
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
)
from app.schemas.opportunity import OpportunityResponse
from app.services.opportunity_service import get_opportunity


class ApplicationNotFoundError(Exception):
    pass


class ApplicationAlreadyExistsError(Exception):
    pass


def _with_opportunity(db: Session, application: Application) -> ApplicationResponse:
    opportunity = get_opportunity_by_id(db, application.opportunity_id)
    response = ApplicationResponse.model_validate(application)
    response.opportunity = (
        OpportunityResponse.model_validate(opportunity)
        if opportunity is not None
        else None
    )
    return response


def create_new_application(
    db: Session,
    user_id: int,
    application_data: ApplicationCreate,
) -> ApplicationResponse:
    get_opportunity(db, application_data.opportunity_id)

    existing = get_application_for_opportunity(
        db,
        user_id,
        application_data.opportunity_id,
    )

    if existing is not None:
        raise ApplicationAlreadyExistsError

    return _with_opportunity(db, create_application(db, user_id, application_data))


def get_user_application(
    db: Session,
    user_id: int,
    application_id: int,
) -> ApplicationResponse:
    application = get_application(db, user_id, application_id)

    if application is None:
        raise ApplicationNotFoundError

    return _with_opportunity(db, application)


def get_user_application_list(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
    status: str | None = None,
) -> dict:
    items, total = list_applications(db, user_id, limit, offset, status)
    return {
        "items": [_with_opportunity(db, app) for app in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def update_user_application(
    db: Session,
    user_id: int,
    application_id: int,
    application_data: ApplicationUpdate,
) -> ApplicationResponse:
    application = get_application(db, user_id, application_id)
    if application is None:
        raise ApplicationNotFoundError

    return _with_opportunity(db, update_application(db, application, application_data))


def remove_user_application(
    db: Session,
    user_id: int,
    application_id: int,
) -> None:
    application = get_application(db, user_id, application_id)
    if application is None:
        raise ApplicationNotFoundError

    delete_application(db, application)