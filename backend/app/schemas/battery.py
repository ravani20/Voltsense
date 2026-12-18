from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BatteryBase(BaseModel):
    vehicle_id: int = Field(gt=0)

    battery_type: str = Field(min_length=1, max_length=50)
    chemistry: str = Field(min_length=1, max_length=50)

    nominal_capacity_kwh: float = Field(gt=0, le=500)
    current_capacity_kwh: float | None = Field(default=None, gt=0, le=500)

    manufacturing_date: datetime | None = None
    installation_date: datetime | None = None

    cycle_count: int = Field(default=0, ge=0)

    serial_number: str | None = Field(default=None, max_length=100)


class BatteryCreate(BatteryBase):
    pass


class BatteryResponse(BatteryBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
