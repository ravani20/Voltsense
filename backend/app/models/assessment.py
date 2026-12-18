from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    battery_id: Mapped[int] = mapped_column(
        ForeignKey("batteries.id"),
        nullable=False,
        index=True
    )

    state_of_health: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    degradation_percentage: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    estimated_remaining_cycles: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    assessment_method: Mapped[str] = mapped_column(
        String(50),
        default="demo",
        nullable=False
    )

    explanation: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )