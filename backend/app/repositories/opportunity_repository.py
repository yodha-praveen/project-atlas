from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.analysis import Analysis
from app.models.application import Application
from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity
from app.schemas.opportunity import OpportunityCreate
from app.utils.experience_filter import apply_experience_filter
from app.utils.location_filter import apply_country_filter


def create_opportunity(
    db: Session,
    opportunity_data: OpportunityCreate,
) -> Opportunity:
    opportunity = Opportunity(**opportunity_data.model_dump())

    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)

    return opportunity


def get_opportunity_by_id(
    db: Session,
    opportunity_id: int,
) -> Opportunity | None:
    return db.get(Opportunity, opportunity_id)


def _apply_opportunity_filters(
    statement,
    *,
    opportunity_type: str | None = None,
    work_mode: str | None = None,
    search: str | None = None,
    startup_id: int | None = None,
    include_closed: bool = False,
    country: str | None = None,
    posted_within_days: int | None = None,
    hide_stale: bool = False,
    experience_level: str | None = None,
):
    if not include_closed:
        statement = statement.where(Opportunity.closed_at.is_(None))

    if hide_stale:
        stale_cutoff = date.today() - timedelta(days=45)
        statement = statement.where(
            or_(
                Opportunity.posted_date.is_(None),
                Opportunity.posted_date >= stale_cutoff,
            )
        )

    if posted_within_days is not None:
        cutoff = date.today() - timedelta(days=posted_within_days)
        statement = statement.where(
            Opportunity.posted_date.is_not(None),
            Opportunity.posted_date >= cutoff,
        )

    if opportunity_type is not None:
        statement = statement.where(
            Opportunity.opportunity_type == opportunity_type
        )

    if work_mode is not None:
        statement = statement.where(Opportunity.work_mode == work_mode)

    if startup_id is not None:
        statement = statement.where(Opportunity.startup_id == startup_id)

    if search:
        statement = statement.where(
            or_(
                Opportunity.title.icontains(search, autoescape=True),
                Opportunity.company_name.icontains(search, autoescape=True),
            )
        )

    statement = apply_country_filter(statement, Opportunity.location, country)
    statement = apply_experience_filter(statement, Opportunity.title, experience_level)

    return statement


def list_opportunities(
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
) -> tuple[list[Opportunity], int]:
    filter_kwargs = dict(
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
    total = db.scalar(
        _apply_opportunity_filters(
            select(func.count()).select_from(Opportunity),
            **filter_kwargs,
        )
    ) or 0
    statement = (
        _apply_opportunity_filters(select(Opportunity), **filter_kwargs)
        .order_by(Opportunity.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all()), total

def get_opportunity_by_application_url(
    db: Session,
    application_url: str,
) -> Opportunity | None:
    statement = select(Opportunity).where(
        Opportunity.application_url == application_url
    )
    return db.scalar(statement)

def list_unlinked_opportunities(db: Session) -> list[Opportunity]:
    statement = (
        select(Opportunity)
        .where(Opportunity.startup_id.is_(None))
        .order_by(Opportunity.id)
    )

    return list(db.scalars(statement).all())


def set_opportunity_startup(
    db: Session,
    opportunity: Opportunity,
    startup_id: int,
) -> Opportunity:
    opportunity.startup_id = startup_id

    db.commit()
    db.refresh(opportunity)

    return opportunity

def list_all_opportunities(
    db: Session,
    include_closed: bool = False,
    opportunity_type: str | None = None,
    work_mode: str | None = None,
    country: str | None = None,
    posted_within_days: int | None = None,
    experience_level: str | None = None,
) -> list[Opportunity]:
    statement = _apply_opportunity_filters(
        select(Opportunity),
        opportunity_type=opportunity_type,
        work_mode=work_mode,
        include_closed=include_closed,
        country=country,
        posted_within_days=posted_within_days,
        experience_level=experience_level,
    ).order_by(Opportunity.id.desc())

    return list(db.scalars(statement).all())


def list_open_opportunities_by_source_prefix(
    db: Session,
    source_prefix: str,
) -> list[Opportunity]:
    statement = select(Opportunity).where(
        Opportunity.closed_at.is_(None),
        Opportunity.source_url.startswith(source_prefix, autoescape=True),
    )
    return list(db.scalars(statement).all())


def save_opportunity(db: Session, opportunity: Opportunity) -> Opportunity:
    db.commit()
    db.refresh(opportunity)
    return opportunity


def delete_opportunity(db: Session, opportunity: Opportunity) -> None:
    db.delete(opportunity)
    db.commit()


def find_opportunity_reference_tables(
    db: Session,
    opportunity_id: int,
) -> list[str]:
    """Return names of tables that still reference this opportunity."""
    checks = (
        ("saved_opportunities", SavedOpportunity),
        ("applications", Application),
        ("analyses", Analysis),
    )
    referenced_by: list[str] = []

    for table_name, model in checks:
        exists = db.scalar(
            select(1).where(model.opportunity_id == opportunity_id).limit(1)
        )
        if exists is not None:
            referenced_by.append(table_name)

    return referenced_by