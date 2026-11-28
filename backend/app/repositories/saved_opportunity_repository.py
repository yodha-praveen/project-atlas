from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity


def get_saved_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> SavedOpportunity | None:
    return db.get(SavedOpportunity, (user_id, opportunity_id))


def create_saved_opportunity(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> SavedOpportunity:
    saved = SavedOpportunity(
        user_id=user_id,
        opportunity_id=opportunity_id,
    )

    db.add(saved)
    db.commit()
    db.refresh(saved)

    return saved


def delete_saved_opportunity(db: Session, saved: SavedOpportunity) -> None:
    db.delete(saved)
    db.commit()


def list_saved_opportunities(
    db: Session,
    user_id: int,
    limit: int,
    offset: int,
) -> tuple[list[tuple[SavedOpportunity, Opportunity]], int]:
    total = db.scalar(
        select(func.count())
        .select_from(SavedOpportunity)
        .where(SavedOpportunity.user_id == user_id)
    ) or 0
    statement = (
        select(SavedOpportunity, Opportunity)
        .join(Opportunity, SavedOpportunity.opportunity_id == Opportunity.id)
        .where(SavedOpportunity.user_id == user_id)
        .order_by(SavedOpportunity.saved_at.desc(), Opportunity.id.desc())
        .limit(limit)
        .offset(offset)
    )

    items = [
        (saved, opportunity)
        for saved, opportunity in db.execute(statement).all()
    ]
    return items, total