"""Turns checkpoint and road models into the JSON shapes of the API contract."""

from typing import Any

from app.models import City, Location
from app.schemas.city import CitySummary
from app.schemas.location import (
    CheckpointResponse,
    Condition,
    DirectionStatus,
    RoadDirectionStatus,
    RoadResponse,
)

# No status updates are collected yet, so every direction is unknown.
UNKNOWN_STATUS = DirectionStatus(condition=Condition.UNKNOWN, is_verified=None, observed_at=None)


def present_checkpoint(
    checkpoint: Location, distance_meters: float | None = None
) -> CheckpointResponse:
    return CheckpointResponse(
        **_present_common_fields(checkpoint, distance_meters),
        entering=UNKNOWN_STATUS,
        leaving=UNKNOWN_STATUS,
    )


def present_road(road: Location, distance_meters: float | None = None) -> RoadResponse:
    # The database guarantees that a road has both ends.
    ends = [city for city in (road.start_city, road.end_city) if city is not None]
    return RoadResponse(
        **_present_common_fields(road, distance_meters),
        directions=[
            RoadDirectionStatus(towards=_present_city(city), **UNKNOWN_STATUS.model_dump())
            for city in ends
        ],
    )


def _present_common_fields(location: Location, distance_meters: float | None) -> dict[str, Any]:
    cities = sorted(location.cities, key=lambda city: city.name_en)
    return {
        "slug": location.slug,
        "type": location.type,
        "name_ar": location.name_ar,
        "name_en": location.name_en,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "cities": [_present_city(city) for city in cities],
        "is_active": location.is_active,
        "distance_meters": None if distance_meters is None else round(distance_meters),
    }


def _present_city(city: City) -> CitySummary:
    return CitySummary.model_validate(city)
