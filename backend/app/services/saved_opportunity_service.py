from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity
from app.repositories.saved_opportunity_repository import (
    create_saved_opportunity,
    delete_saved_opportunity,
    get_saved_opportunity,
    list_saved_opportunities,
)
from app.schemas.opportunity import OpportunityResponse
from app.schemas.saved_opportunity import SavedOpportunityResponse
from app.services.opportunity_service import get_opportunity


class SavedOpportunityNotFoundError(Exception):
    pass


def to_response(
    saved: SavedOpportunity,
    opportunity: Opportunity,
) -> SavedOpportunityResponse:
    return SavedOpportunityResponse(
        saved_at=saved.saved_at,
        opportunity=OpportunityResponse.model_validate(opportunity),
    )


def save_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> SavedOpportunityResponse:
    opportunity = get_opportunity(db, opportunity_id)

    saved = get_saved_opportunity(db, user_id, opportunity_id)

    if saved is None:
        saved = create_saved_opportunity(db, user_id, opportunity_id)

    return to_response(saved, opportunity)


def remove_saved_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> None:
    saved = get_saved_opportunity(db, user_id, opportunity_id)

    if saved is None:
        raise SavedOpportunityNotFoundError

    delete_saved_opportunity(db, saved)


def get_saved_opportunity_list(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
) -> dict:
    pairs, total = list_saved_opportunities(db, user_id, limit, offset)

    return {
        "items": [to_response(saved, opportunity) for saved, opportunity in pairs],
        "total": total,
        "limit": limit,
        "offset": offset,
    }