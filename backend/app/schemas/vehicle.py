from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VehicleBase(BaseModel):
    manufacturer: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=100)
    variant: str | None = Field(default=None, max_length=100)
    model_year: int = Field(ge=1990, le=2035)
    battery_capacity_kwh: float = Field(gt=0, le=500)
    claimed_range_km: float | None = Field(default=None, gt=0)


class VehicleCreate(VehicleBase):
    pass


class VehicleResponse(VehicleBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)