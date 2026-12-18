from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


InspectionType = Literal["general", "visual", "electrical", "thermal", "functional", "service"]
InspectionStatus = Literal["pending", "passed", "attention_required", "failed"]
InspectionSeverity = Literal["info", "low", "medium", "high", "critical"]
InspectionDataSource = Literal["manual", "sensor", "imported"]


class InspectionCreate(BaseModel):
    battery_id: int = Field(gt=0)
    inspection_type: InspectionType = "general"
    status: InspectionStatus = "pending"
    severity: InspectionSeverity = "info"
    title: str = Field(min_length=3, max_length=120)
    findings: str | None = Field(default=None, max_length=5000)
    recommendations: str | None = Field(default=None, max_length=5000)
    component_code: str | None = Field(default=None, max_length=60)
    component_location: str | None = Field(default=None, max_length=160)
    temperature_c: float | None = Field(default=None, ge=-50, le=150)
    voltage_v: float | None = Field(default=None, ge=0, le=1000)
    current_a: float | None = Field(default=None, ge=-1000, le=1000)
    data_source: InspectionDataSource = "manual"
    source_reference: str | None = Field(default=None, max_length=160)
    inspected_at: datetime | None = None


class InspectionResponse(BaseModel):
    id: int
    battery_id: int
    inspector_user_id: int | None
    inspection_type: InspectionType
    status: InspectionStatus
    severity: InspectionSeverity
    title: str
    findings: str | None
    recommendations: str | None
    component_code: str | None
    component_location: str | None
    temperature_c: float | None
    voltage_v: float | None
    current_a: float | None
    data_source: InspectionDataSource
    source_reference: str | None
    inspected_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
