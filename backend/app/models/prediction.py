from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Prediction(Base):
    __tablename__ = "predictions"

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

    predicted_range_km: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    energy_consumption_kwh_per_100km: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    starting_soc: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    ending_soc: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    prediction_method: Mapped[str] = mapped_column(
        String(50),
        default="demo",
        nullable=False
    )

    conditions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
