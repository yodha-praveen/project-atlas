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
from app.schemas.application import ApplicationCreate, ApplicationUpdate
from app.services.opportunity_service import get_opportunity


class ApplicationNotFoundError(Exception):
    pass


class ApplicationAlreadyExistsError(Exception):
    pass


def create_new_application(
    db: Session,
    user_id: int,
    application_data: ApplicationCreate,
) -> Application:
    get_opportunity(db, application_data.opportunity_id)

    existing = get_application_for_opportunity(
        db,
        user_id,
        application_data.opportunity_id,
    )

    if existing is not None:
        raise ApplicationAlreadyExistsError

    return create_application(db, user_id, application_data)


def get_user_application(
    db: Session,
    user_id: int,
    application_id: int,
) -> Application:
    application = get_application(db, user_id, application_id)

    if application is None:
        raise ApplicationNotFoundError

    return application


def get_user_application_list(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
    status: str | None = None,
) -> dict:
    items, total = list_applications(db, user_id, limit, offset, status)
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def update_user_application(
    db: Session,
    user_id: int,
    application_id: int,
    application_data: ApplicationUpdate,
) -> Application:
    application = get_user_application(db, user_id, application_id)

    return update_application(db, application, application_data)


def remove_user_application(
    db: Session,
    user_id: int,
    application_id: int,
) -> None:
    application = get_user_application(db, user_id, application_id)

    delete_application(db, application)