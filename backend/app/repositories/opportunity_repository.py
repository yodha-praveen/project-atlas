from sqlalchemy import select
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
) -> list[Opportunity]:
    statement = (
        select(Opportunity)
        .order_by(Opportunity.id.desc())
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