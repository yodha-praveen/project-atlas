from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
)
from app.models.user import User
from app.models.user_action_token import UserActionToken
from app.repositories.refresh_token_repository import revoke_all_user_refresh_tokens
from app.repositories.user_repository import get_user_by_email
from app.services.notification_sender import (
    NotificationDeliveryError,
    NotificationSender,
    StdlibNotificationSender,
)

logger = logging.getLogger(__name__)

PASSWORD_RESET_PURPOSE = "password_reset"
EMAIL_VERIFY_PURPOSE = "email_verification"
PASSWORD_RESET_TTL = timedelta(minutes=30)
EMAIL_VERIFY_TTL = timedelta(hours=24)


class InvalidActionTokenError(Exception):
    pass


def get_notification_sender() -> NotificationSender:
    return StdlibNotificationSender()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _issue_action_token(
    db: Session,
    user_id: int,
    purpose: str,
    ttl: timedelta,
) -> str:
    raw_token = generate_refresh_token()
    row = UserActionToken(
        user_id=user_id,
        purpose=purpose,
        token_hash=hash_refresh_token(raw_token),
        expires_at=_utc_now() + ttl,
    )
    db.add(row)
    db.commit()
    return raw_token


def _consume_action_token(
    db: Session,
    raw_token: str,
    purpose: str,
) -> UserActionToken:
    token_hash = hash_refresh_token(raw_token)
    row = db.scalar(
        select(UserActionToken).where(
            UserActionToken.token_hash == token_hash,
            UserActionToken.purpose == purpose,
        )
    )
    if row is None or row.used_at is not None:
        raise InvalidActionTokenError
    if _as_utc(row.expires_at) <= _utc_now():
        raise InvalidActionTokenError
    return row


def request_password_reset(
    db: Session,
    email: str,
    sender: NotificationSender,
) -> None:
    user = get_user_by_email(db, email)
    if user is None:
        return

    raw_token = _issue_action_token(
        db,
        user.id,
        PASSWORD_RESET_PURPOSE,
        PASSWORD_RESET_TTL,
    )
    base_url = settings.app_base_url.rstrip("/")
    reset_link = f"{base_url}/reset-password?token={raw_token}"
    body = (
        f"Hi {user.full_name},\n\n"
        f"Use this link to reset your password (valid for 30 minutes):\n"
        f"{reset_link}\n\n"
        f"If you did not request this, you can safely ignore this email."
    )
    try:
        sender.send_email(user.email, "Reset your password", body)
    except NotificationDeliveryError:
        logger.warning("Password reset email could not be delivered (SMTP unavailable)")


def reset_password_with_token(
    db: Session,
    raw_token: str,
    new_password: str,
) -> None:
    row = _consume_action_token(db, raw_token, PASSWORD_RESET_PURPOSE)
    user = db.get(User, row.user_id)
    if user is None:
        raise InvalidActionTokenError

    user.password_hash = hash_password(new_password)
    row.used_at = _utc_now()
    db.commit()
    revoke_all_user_refresh_tokens(db, user.id, _utc_now())


def send_verification_email(
    db: Session,
    user: User,
    sender: NotificationSender,
) -> None:
    if user.is_verified:
        return

    raw_token = _issue_action_token(
        db,
        user.id,
        EMAIL_VERIFY_PURPOSE,
        EMAIL_VERIFY_TTL,
    )
    base_url = settings.app_base_url.rstrip("/")
    verify_link = f"{base_url}/verify-email?token={raw_token}"
    body = (
        f"Hi {user.full_name},\n\n"
        f"Verify your email address by opening this link (valid for 24 hours):\n"
        f"{verify_link}\n"
    )
    try:
        sender.send_email(user.email, "Verify your email address", body)
    except NotificationDeliveryError:
        logger.warning("Verification email could not be delivered (SMTP unavailable)")


def verify_email_with_token(db: Session, raw_token: str) -> None:
    row = _consume_action_token(db, raw_token, EMAIL_VERIFY_PURPOSE)
    user = db.get(User, row.user_id)
    if user is None:
        raise InvalidActionTokenError

    user.is_verified = True
    row.used_at = _utc_now()
    db.commit()
