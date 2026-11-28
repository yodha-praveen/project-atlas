from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken


def create_refresh_token(
    db: Session,
    user_id: int,
    token_hash: str,
    expires_at: datetime,
) -> RefreshToken:
    record = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_refresh_token_by_hash(
    db: Session,
    token_hash: str,
) -> RefreshToken | None:
    statement = select(RefreshToken).where(
        RefreshToken.token_hash == token_hash
    )
    return db.scalar(statement)


def revoke_refresh_token(
    db: Session,
    record: RefreshToken,
    revoked_at: datetime,
) -> RefreshToken:
    record.revoked_at = revoked_at
    db.commit()
    db.refresh(record)
    return record


def revoke_all_user_refresh_tokens(
    db: Session,
    user_id: int,
    revoked_at: datetime,
) -> None:
    statement = (
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )
    db.execute(statement)
    db.commit()
