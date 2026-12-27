from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Self

from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from app.models import LocationType
from app.schemas.city import CitySummary
from app.schemas.inputs import ChangeModel, InputModel, Latitude, Longitude, Name, Slug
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
    is_active: bool
    distance_meters: int | None


class CheckpointResponse(LocationResponse):
    entering: DirectionStatus
    leaving: DirectionStatus


class RoadResponse(LocationResponse):
    directions: list[RoadDirectionStatus]


CitySlugs = Annotated[list[Slug], Field(min_length=1, max_length=10)]


class DifferentRoadEnds:
    """Mixin for road bodies: a road must end in a different city than the one it starts in."""

    # Declared for type checkers only, so the fields keep the order of the class using the mixin.
    if TYPE_CHECKING:
        start_city: str | None
        end_city: str | None

    @model_validator(mode="after")
    def require_different_ends(self) -> Self:
        if self.start_city is not None and self.start_city == self.end_city:
            raise PydanticCustomError("same_road_ends", "A road must end in a different city")
        return self


class CheckpointCreate(InputModel):
    slug: Slug
    name_ar: Name
    name_en: Name
    latitude: Latitude
    longitude: Longitude
    cities: CitySlugs
    is_active: bool = True


class CheckpointChange(ChangeModel):
    """The slug cannot change: it is in page URLs and pinned lists."""

    name_ar: Name | None = None
    name_en: Name | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    cities: CitySlugs | None = None
    is_active: bool | None = None


class RoadCreate(InputModel, DifferentRoadEnds):
    """A road's cities are its two ends, which name its directions."""

    slug: Slug
    name_ar: Name
    name_en: Name
    latitude: Latitude
    longitude: Longitude
    start_city: Slug
    end_city: Slug
    is_active: bool = True


class RoadChange(ChangeModel, DifferentRoadEnds):
    name_ar: Name | None = None
    name_en: Name | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    start_city: Slug | None = None
    end_city: Slug | None = None
    is_active: bool | None = None
