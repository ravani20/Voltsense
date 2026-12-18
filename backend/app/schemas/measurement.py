from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MeasurementBase(BaseModel):
    battery_id: int = Field(gt=0)

    voltage_v: float | None = Field(default=None, ge=0, le=1000)
    current_a: float | None = Field(default=None, ge=-1000, le=1000)
    temperature_c: float | None = Field(default=None, ge=-50, le=150)

    state_of_charge: float | None = Field(default=None, ge=0, le=100)

    energy_kwh: float | None = Field(default=None, ge=0, le=500)
    mileage_km: float | None = Field(default=None, ge=0)

    cycle_count: int | None = Field(default=None, ge=0)

    recorded_at: datetime | None = None


class MeasurementCreate(MeasurementBase):
    pass


class MeasurementResponse(MeasurementBase):
    id: int
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)