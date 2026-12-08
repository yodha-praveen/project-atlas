from sqlalchemy.orm import Session

from app.models.startup import Startup
from app.repositories.startup_repository import (
    get_startup_by_id,
    list_startups,
)


class StartupNotFoundError(Exception):
    pass


def get_startup(db: Session, startup_id: int) -> Startup:
    startup = get_startup_by_id(db, startup_id)

    if startup is None:
        raise StartupNotFoundError

    return startup


def get_startup_list(
    db: Session,
    limit: int,
    offset: int,
    funding_stage: str | None = None,
    is_hiring: bool | None = None,
    search: str | None = None,
    country: str | None = None,
    experience_level: str | None = None,
) -> dict:
    items, total = list_startups(
        db,
        limit,
        offset,
        funding_stage=funding_stage,
        is_hiring=is_hiring,
        search=search,
        country=country,
        experience_level=experience_level,
    )
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }