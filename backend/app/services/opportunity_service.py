from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.repositories.opportunity_repository import (
    get_opportunity_by_id,
    list_opportunities,
)


class OpportunityNotFoundError(Exception):
    pass


def get_opportunity(db: Session, opportunity_id: int) -> Opportunity:
    opportunity = get_opportunity_by_id(db, opportunity_id)

    if opportunity is None:
        raise OpportunityNotFoundError

    return opportunity


def get_opportunity_list(
    db: Session,
    limit: int,
    offset: int,
    opportunity_type: str | None = None,
    work_mode: str | None = None,
    search: str | None = None,
    startup_id: int | None = None,
    include_closed: bool = False,
    country: str | None = None,
    posted_within_days: int | None = None,
    hide_stale: bool = False,
    experience_level: str | None = None,
) -> dict:
    items, total = list_opportunities(
        db,
        limit,
        offset,
        opportunity_type=opportunity_type,
        work_mode=work_mode,
        search=search,
        startup_id=startup_id,
        include_closed=include_closed,
        country=country,
        posted_within_days=posted_within_days,
        hide_stale=hide_stale,
        experience_level=experience_level,
    )
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }