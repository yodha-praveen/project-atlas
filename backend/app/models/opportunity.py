from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.startup import Startup  # noqa: F401


class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    opportunity_type: Mapped[str] = mapped_column(String(20), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255))
    work_mode: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    application_url: Mapped[str] = mapped_column(
        String(2048),
        unique=True,
        nullable=False,
    )
    posted_date: Mapped[date | None] = mapped_column(Date)

    startup_id: Mapped[int | None] = mapped_column(
        ForeignKey("startups.id", name="fk_opportunities_startup_id"),
        index=True,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)