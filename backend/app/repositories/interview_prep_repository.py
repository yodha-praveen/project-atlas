from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.interview_prep import InterviewPrep


def get_interview_prep(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
) -> InterviewPrep | None:
    statement = select(InterviewPrep).where(
        InterviewPrep.user_id == user_id,
        InterviewPrep.opportunity_id == opportunity_id,
        InterviewPrep.input_hash == input_hash,
    )
    return db.scalar(statement)


def count_interview_preps_since(
    db: Session,
    user_id: int,
    since: datetime,
) -> int:
    statement = select(func.count(InterviewPrep.id)).where(
        InterviewPrep.user_id == user_id,
        InterviewPrep.created_at >= since,
    )
    return db.scalar(statement) or 0


def count_all_interview_preps_since(
    db: Session,
    since: datetime,
) -> int:
    statement = select(func.count(InterviewPrep.id)).where(
        InterviewPrep.created_at >= since,
    )
    return db.scalar(statement) or 0


def create_interview_prep(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
    content: dict,
) -> InterviewPrep:
    row = InterviewPrep(
        user_id=user_id,
        opportunity_id=opportunity_id,
        input_hash=input_hash,
        content=content,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
