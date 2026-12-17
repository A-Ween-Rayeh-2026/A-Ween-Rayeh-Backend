from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from app.models import LocationType
from app.schemas.city import CitySummary
from app.schemas.page import PageQuery, PlainText


class Condition(StrEnum):
    OPEN = "open"
    TRAFFIC = "traffic"
    HEAVY_TRAFFIC = "heavy_traffic"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class LocationQuery(PageQuery):
    """Query parameters for lists of checkpoints or roads."""

    city: list[PlainText] = []
    slug: list[PlainText] = []
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    radius_m: int = Field(default=1_500, ge=1, le=50_000)

    @model_validator(mode="after")
    def require_complete_position(self) -> Self:
        if (self.lat is None) != (self.lng is None):
            raise PydanticCustomError("incomplete_position", "lat and lng must be sent together")
        return self


class DirectionStatus(BaseModel):
    condition: Condition
    is_verified: bool | None
    observed_at: datetime | None


class RoadDirectionStatus(DirectionStatus):
    towards: CitySummary


class LocationResponse(BaseModel):
    """The fields checkpoints and roads have in common."""

    slug: str
    type: LocationType
    name_ar: str
    name_en: str
    latitude: float
    longitude: float
    cities: list[CitySummary]
    distance_meters: int | None


class CheckpointResponse(LocationResponse):
    entering: DirectionStatus
    leaving: DirectionStatus


class RoadResponse(LocationResponse):
    directions: list[RoadDirectionStatus]
