from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    manufacturer: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    model: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    variant: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    model_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    battery_capacity_kwh: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    claimed_range_km: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )