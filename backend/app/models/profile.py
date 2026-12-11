from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )
    headline: Mapped[str | None] = mapped_column(String(255))
    target_roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    location: Mapped[str | None] = mapped_column(String(255))
    remote_preference: Mapped[str | None] = mapped_column(String(20))
    education: Mapped[str | None] = mapped_column(String(255))
    graduation_year: Mapped[int | None]
    resume_text: Mapped[str | None] = mapped_column(Text)
    resume_filename: Mapped[str | None] = mapped_column(String(255))
    resume_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    github_username: Mapped[str | None] = mapped_column(String(100))
    portfolio_url: Mapped[str | None] = mapped_column(String(2048))
    verified_skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    proof_of_work_summary: Mapped[dict | None] = mapped_column(JSON)
    public_slug: Mapped[str | None] = mapped_column(
        String(60),
        unique=True,
        index=True,
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="0",
        nullable=False,
    )