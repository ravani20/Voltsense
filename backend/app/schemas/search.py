from typing import Literal

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    entity_type: Literal["battery", "vehicle"]
    id: int
    title: str
    subtitle: str | None = None
    battery_id: int | None = None
    vehicle_id: int | None = None
    chemistry: str | None = None


class SearchResponse(BaseModel):
    query: str
    total: int
    results: list[SearchResult] = Field(default_factory=list)
