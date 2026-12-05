from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import utc_now
from app.repositories.refresh_token_repository import (
    create_refresh_token,
    get_refresh_token_by_hash,
    revoke_all_user_refresh_tokens,
    revoke_refresh_token,
)
from app.repositories.user_repository import get_user_by_email
from app.schemas.user import UserLogin


class InvalidCredentialsError(Exception):
    pass


class InvalidRefreshTokenError(Exception):
    pass


class UnverifiedEmailError(Exception):
    pass


def authenticate_user(
    db: Session,
    login_data: UserLogin,
):
    user = get_user_by_email(db, login_data.email)

    if not user:
        raise InvalidCredentialsError

    if not verify_password(login_data.password, user.password_hash):
        raise InvalidCredentialsError

    if settings.require_email_verification and not user.is_verified:
        raise UnverifiedEmailError

    return user


def issue_token_pair(db: Session, user_id: int) -> dict[str, str]:
    access_token = create_access_token(user_id)
    raw_refresh_token = generate_refresh_token()
    expires_at = utc_now() + timedelta(days=settings.refresh_token_expire_days)

    create_refresh_token(
        db,
        user_id=user_id,
        token_hash=hash_refresh_token(raw_refresh_token),
        expires_at=expires_at,
    )

    return {
        "access_token": access_token,
        "refresh_token": raw_refresh_token,
        "token_type": "bearer",
    }


def rotate_refresh_token(db: Session, raw_token: str) -> dict[str, str]:
    record = get_refresh_token_by_hash(db, hash_refresh_token(raw_token))
    if record is None:
        raise InvalidRefreshTokenError

    now = utc_now()
    if record.revoked_at is not None:
        revoke_all_user_refresh_tokens(db, record.user_id, now)
        raise InvalidRefreshTokenError

    if record.expires_at <= now:
        raise InvalidRefreshTokenError

    revoke_refresh_token(db, record, now)
    return issue_token_pair(db, record.user_id)


def logout_refresh_token(db: Session, raw_token: str) -> None:
    record = get_refresh_token_by_hash(db, hash_refresh_token(raw_token))
    if record is not None and record.revoked_at is None:
        revoke_refresh_token(db, record, utc_now())