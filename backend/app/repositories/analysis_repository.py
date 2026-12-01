from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.analysis import Analysis


def get_analysis(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
) -> Analysis | None:
    statement = select(Analysis).where(
        Analysis.user_id == user_id,
        Analysis.opportunity_id == opportunity_id,
        Analysis.input_hash == input_hash,
    )
    return db.scalar(statement)


def count_analyses_since(
    db: Session,
    user_id: int,
    since: datetime,
) -> int:
    statement = (
        select(func.count())
        .select_from(Analysis)
        .where(
            Analysis.user_id == user_id,
            Analysis.created_at >= since,
        )
    )
    return db.scalar(statement) or 0


def count_all_analyses_since(
    db: Session,
    since: datetime,
) -> int:
    statement = (
        select(func.count())
        .select_from(Analysis)
        .where(Analysis.created_at >= since)
    )
    return db.scalar(statement) or 0


def create_analysis(
    db: Session,
    user_id: int,
    opportunity_id: int,
    input_hash: str,
    content: dict,
) -> Analysis:
    analysis = Analysis(
        user_id=user_id,
        opportunity_id=opportunity_id,
        input_hash=input_hash,
        content=content,
    )

    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    return analysis