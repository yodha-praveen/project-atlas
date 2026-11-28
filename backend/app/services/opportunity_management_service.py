from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.repositories.opportunity_repository import (
    delete_opportunity,
    find_opportunity_reference_tables,
    get_opportunity_by_application_url,
    save_opportunity,
)
from app.schemas.opportunity import OpportunityUpdate
from app.services.opportunity_service import get_opportunity


class DuplicateApplicationUrlError(Exception):
    pass


class OpportunityInUseError(Exception):
    def __init__(self, references: list[str]):
        self.references = references
        super().__init__(
            f"Opportunity is referenced by: {', '.join(references)}"
        )


def close_opportunity(db: Session, opportunity_id: int) -> Opportunity:
    opportunity = get_opportunity(db, opportunity_id)
    if opportunity.closed_at is None:
        opportunity.closed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return save_opportunity(db, opportunity)
    return opportunity


def reopen_opportunity(db: Session, opportunity_id: int) -> Opportunity:
    opportunity = get_opportunity(db, opportunity_id)
    if opportunity.closed_at is not None:
        opportunity.closed_at = None
        return save_opportunity(db, opportunity)
    return opportunity


def update_opportunity(
    db: Session,
    opportunity_id: int,
    updates: OpportunityUpdate,
) -> Opportunity:
    opportunity = get_opportunity(db, opportunity_id)
    fields = updates.model_dump(exclude_unset=True)

    new_url = fields.get("application_url")
    if new_url is not None and new_url != opportunity.application_url:
        existing = get_opportunity_by_application_url(db, new_url)
        if existing is not None and existing.id != opportunity.id:
            raise DuplicateApplicationUrlError

    for field_name, value in fields.items():
        setattr(opportunity, field_name, value)

    return save_opportunity(db, opportunity)


def remove_opportunity(db: Session, opportunity_id: int) -> None:
    opportunity = get_opportunity(db, opportunity_id)
    references = find_opportunity_reference_tables(db, opportunity_id)
    if references:
        raise OpportunityInUseError(references)

    delete_opportunity(db, opportunity)
