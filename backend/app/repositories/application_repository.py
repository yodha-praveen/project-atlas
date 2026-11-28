from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.application import Application
from app.schemas.application import ApplicationCreate, ApplicationUpdate


def create_application(
    db: Session,
    user_id: int,
    application_data: ApplicationCreate,
) -> Application:
    application = Application(
        user_id=user_id,
        **application_data.model_dump(),
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return application


def get_application(
    db: Session,
    user_id: int,
    application_id: int,
) -> Application | None:
    statement = select(Application).where(
        Application.id == application_id,
        Application.user_id == user_id,
    )
    return db.scalar(statement)


def get_application_for_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> Application | None:
    statement = select(Application).where(
        Application.user_id == user_id,
        Application.opportunity_id == opportunity_id,
    )
    return db.scalar(statement)


def _apply_application_filters(
    statement,
    *,
    user_id: int,
    status: str | None = None,
):
    statement = statement.where(Application.user_id == user_id)

    if status is not None:
        statement = statement.where(Application.status == status)

    return statement


def list_applications(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
    status: str | None = None,
) -> tuple[list[Application], int]:
    total = db.scalar(
        _apply_application_filters(
            select(func.count()).select_from(Application),
            user_id=user_id,
            status=status,
        )
    ) or 0
    statement = (
        _apply_application_filters(
            select(Application),
            user_id=user_id,
            status=status,
        )
        .order_by(Application.updated_at.desc(), Application.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all()), total


def update_application(
    db: Session,
    application: Application,
    application_data: ApplicationUpdate,
) -> Application:
    changes = application_data.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(application, field, value)

    db.commit()
    db.refresh(application)

    return application


def delete_application(db: Session, application: Application) -> None:
    db.delete(application)
    db.commit()