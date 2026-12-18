from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AssessmentBase(BaseModel):
    battery_id: int = Field(gt=0)

    state_of_health: float = Field(ge=0, le=100)
    degradation_percentage: float = Field(ge=0, le=100)

    estimated_remaining_cycles: int | None = Field(default=None, ge=0)

    confidence_score: float | None = Field(default=None, ge=0, le=1)

    assessment_method: str = Field(
        default="demo",
        max_length=50
    )

    explanation: str | None = None


class AssessmentCreate(AssessmentBase):
    pass


class AssessmentResponse(AssessmentBase):
    id: int
    assessed_at: datetime

    model_config = ConfigDict(from_attributes=True)