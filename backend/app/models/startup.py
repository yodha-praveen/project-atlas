from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Startup(Base):
    __tablename__ = "startups"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[str] = mapped_column(
        String(2048),
        unique=True,
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text)
    focus_area: Mapped[str | None] = mapped_column(String(255))
    funding_stage: Mapped[str | None] = mapped_column(String(20))
    location: Mapped[str | None] = mapped_column(String(255))
    is_hiring: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    careers_url: Mapped[str | None] = mapped_column(String(2048))
    founded_year: Mapped[int | None]