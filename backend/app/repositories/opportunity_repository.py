from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.schemas.opportunity import OpportunityCreate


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


def list_opportunities(
    db: Session,
    limit: int,
    offset: int,
    opportunity_type: str | None = None,
    work_mode: str | None = None,
    search: str | None = None,
) -> list[Opportunity]:
    statement = select(Opportunity)

    if opportunity_type is not None:
        statement = statement.where(
            Opportunity.opportunity_type == opportunity_type
        )

    if work_mode is not None:
        statement = statement.where(Opportunity.work_mode == work_mode)

    if search:
        statement = statement.where(
            or_(
                Opportunity.title.icontains(search, autoescape=True),
                Opportunity.company_name.icontains(search, autoescape=True),
            )
        )

    statement = (
        statement.order_by(Opportunity.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())

def get_opportunity_by_application_url(
    db: Session,
    application_url: str,
) -> Opportunity | None:
    statement = select(Opportunity).where(
        Opportunity.application_url == application_url
    )
    return db.scalar(statement)