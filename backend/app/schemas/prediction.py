from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PredictionBase(BaseModel):
    battery_id: int = Field(gt=0)

    predicted_range_km: float = Field(ge=0, le=2000)

    energy_consumption_kwh_per_100km: float | None = Field(
        default=None,
        gt=0,
        le=200
    )

    starting_soc: float | None = Field(default=None, ge=0, le=100)
    ending_soc: float | None = Field(default=None, ge=0, le=100)

    confidence_score: float | None = Field(default=None, ge=0, le=1)

    prediction_method: str = Field(default="demo", max_length=50)

    conditions: str | None = None


class PredictionCreate(PredictionBase):
    pass


class PredictionResponse(PredictionBase):
    id: int
    predicted_at: datetime

    model_config = ConfigDict(from_attributes=True)
