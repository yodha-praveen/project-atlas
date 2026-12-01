from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.notification_preference import NotificationPreference
from app.models.user import User


def get_preference_by_user_id(
    db: Session,
    user_id: int,
) -> NotificationPreference | None:
    statement = select(NotificationPreference).where(
        NotificationPreference.user_id == user_id
    )
    return db.scalar(statement)


def get_preference_by_unsubscribe_token(
    db: Session,
    token: str,
) -> NotificationPreference | None:
    statement = select(NotificationPreference).where(
        NotificationPreference.unsubscribe_token == token
    )
    return db.scalar(statement)


def create_preference(
    db: Session,
    *,
    user_id: int,
    unsubscribe_token: str,
    email_enabled: bool = False,
    discord_webhook_url: str | None = None,
    digest_enabled: bool = True,
    deadline_days: int = 3,
    followup_days: int = 7,
) -> NotificationPreference:
    pref = NotificationPreference(
        user_id=user_id,
        unsubscribe_token=unsubscribe_token,
        email_enabled=email_enabled,
        discord_webhook_url=discord_webhook_url,
        digest_enabled=digest_enabled,
        deadline_days=deadline_days,
        followup_days=followup_days,
    )
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def save_preference(
    db: Session,
    pref: NotificationPreference,
) -> NotificationPreference:
    db.commit()
    db.refresh(pref)
    return pref


def list_opted_in_preferences(
    db: Session,
) -> list[tuple[NotificationPreference, User]]:
    statement = (
        select(NotificationPreference, User)
        .join(User, NotificationPreference.user_id == User.id)
        .where(
            NotificationPreference.digest_enabled.is_(True),
            or_(
                NotificationPreference.email_enabled.is_(True),
                NotificationPreference.discord_webhook_url.is_not(None),
            ),
        )
        .order_by(User.id)
    )
    return [
        (pref, user)
        for pref, user in db.execute(statement).all()
    ]
