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
) -> list[Opportunity]:
    return list_opportunities(db, limit, offset)