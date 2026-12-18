from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BatteryInspection(Base):
    """An explicitly recorded inspection event for a battery."""

    __tablename__ = "battery_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    battery_id: Mapped[int] = mapped_column(
        ForeignKey("batteries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    inspector_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    inspection_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="info")
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)

    component_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    component_location: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # These are values entered/imported from an inspection source, not generated readings.
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    voltage_v: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_a: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    source_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)

    inspected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_battery_inspections_battery_inspected", "battery_id", "inspected_at"),
    )
