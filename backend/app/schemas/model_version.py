from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ModelVersionBase(BaseModel):
    model_name: str = Field(min_length=1, max_length=150)
    version: str = Field(min_length=1, max_length=50)
    model_type: str = Field(min_length=1, max_length=100)

    dataset_name: str | None = Field(default=None, max_length=150)

    accuracy: float | None = Field(default=None, ge=0, le=1)
    mae: float | None = Field(default=None, ge=0)
    rmse: float | None = Field(default=None, ge=0)

    is_active: bool = False

    artifact_path: str | None = Field(default=None, max_length=500)
    description: str | None = None


class ModelVersionCreate(ModelVersionBase):
    pass


class ModelVersionResponse(ModelVersionBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)