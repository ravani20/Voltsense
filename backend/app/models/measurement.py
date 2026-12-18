from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Measurement(Base):
    __tablename__ = "measurements"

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

    voltage_v: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    current_a: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    temperature_c: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    state_of_charge: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    energy_kwh: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    mileage_km: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    cycle_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True
    )