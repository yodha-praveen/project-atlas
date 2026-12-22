from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_notification_preferences_user_id"),
        unique=True,
        nullable=False,
        index=True,
    )
    email_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    discord_webhook_url: Mapped[str | None] = mapped_column(String(2048))
    digest_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    deadline_days: Mapped[int] = mapped_column(
        Integer,
        default=3,
        nullable=False,
    )
    followup_days: Mapped[int] = mapped_column(
        Integer,
        default=7,
        nullable=False,
    )
    frequency: Mapped[str] = mapped_column(
        String(20),
        default="daily",
        server_default="daily",
        nullable=False,
    )
    min_match_score: Mapped[int] = mapped_column(
        Integer,
        default=60,
        server_default="60",
        nullable=False,
    )
    include_deadlines: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )
    include_followups: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )
    include_matches: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    preferred_country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sent_opportunity_ids: Mapped[list[int]] = mapped_column(
        JSON,
        default=list,
        server_default="[]",
        nullable=False,
    )
    unsubscribe_token: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
