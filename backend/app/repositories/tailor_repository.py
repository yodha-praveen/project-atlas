from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resume_tailoring import ResumeTailoring


def get_tailoring(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
) -> ResumeTailoring | None:
    statement = select(ResumeTailoring).where(
        ResumeTailoring.user_id == user_id,
        ResumeTailoring.opportunity_id == opportunity_id,
        ResumeTailoring.input_hash == input_hash,
    )
    return db.scalar(statement)


def count_tailorings_since(
    db: Session,
    user_id: int,
    since: datetime,
) -> int:
    statement = select(func.count(ResumeTailoring.id)).where(
        ResumeTailoring.user_id == user_id,
        ResumeTailoring.created_at >= since,
    )
    return db.scalar(statement) or 0


def count_all_tailorings_since(
    db: Session,
    since: datetime,
) -> int:
    statement = select(func.count(ResumeTailoring.id)).where(
        ResumeTailoring.created_at >= since,
    )
    return db.scalar(statement) or 0


def create_tailoring(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
    content: dict,
) -> ResumeTailoring:
    row = ResumeTailoring(
        user_id=user_id,
        opportunity_id=opportunity_id,
        input_hash=input_hash,
        content=content,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
