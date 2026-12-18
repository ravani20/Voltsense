from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Battery(Base):
    __tablename__ = "batteries"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id"),
        nullable=False,
        index=True
    )

    battery_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    chemistry: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    nominal_capacity_kwh: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    current_capacity_kwh: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    manufacturing_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    installation_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    cycle_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    serial_number: Mapped[str | None] = mapped_column(
        String(100),
        unique=True,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )