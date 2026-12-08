from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.schemas.startup import StartupCreate
from app.utils.experience_filter import apply_experience_filter
from app.utils.location_filter import apply_country_filter


def create_startup(db: Session, startup_data: StartupCreate) -> Startup:
    startup = Startup(**startup_data.model_dump())

    db.add(startup)
    db.commit()
    db.refresh(startup)

    return startup


def get_startup_by_id(db: Session, startup_id: int) -> Startup | None:
    return db.get(Startup, startup_id)


def get_startup_by_website(db: Session, website: str) -> Startup | None:
    statement = select(Startup).where(Startup.website == website)
    return db.scalar(statement)


def _apply_startup_filters(
    statement,
    *,
    funding_stage: str | None = None,
    is_hiring: bool | None = None,
    search: str | None = None,
    country: str | None = None,
    experience_level: str | None = None,
):
    if funding_stage is not None:
        statement = statement.where(Startup.funding_stage == funding_stage)

    if is_hiring is not None:
        statement = statement.where(Startup.is_hiring == is_hiring)

    if search:
        statement = statement.where(
            or_(
                Startup.name.icontains(search, autoescape=True),
                Startup.focus_area.icontains(search, autoescape=True),
            )
        )

    statement = apply_country_filter(statement, Startup.location, country)

    if experience_level is not None:
        opp_subquery = apply_experience_filter(
            select(Opportunity.startup_id).where(
                Opportunity.closed_at.is_(None),
                Opportunity.startup_id.is_not(None),
            ),
            Opportunity.title,
            experience_level,
        )
        statement = statement.where(Startup.id.in_(opp_subquery))

    return statement


def list_startups(
    db: Session,
    limit: int,
    offset: int,
    funding_stage: str | None = None,
    is_hiring: bool | None = None,
    search: str | None = None,
    country: str | None = None,
    experience_level: str | None = None,
) -> tuple[list[Startup], int]:
    filter_kwargs = dict(
        funding_stage=funding_stage,
        is_hiring=is_hiring,
        search=search,
        country=country,
        experience_level=experience_level,
    )
    total = db.scalar(
        _apply_startup_filters(
            select(func.count()).select_from(Startup),
            **filter_kwargs,
        )
    ) or 0
    statement = (
        _apply_startup_filters(select(Startup), **filter_kwargs)
        .order_by(func.lower(Startup.name), Startup.id)
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all()), total

def list_startups_by_name(db: Session, name: str) -> list[Startup]:
    statement = (
        select(Startup)
        .where(func.lower(Startup.name) == name.strip().lower())
        .order_by(Startup.id)
    )

    return list(db.scalars(statement).all())