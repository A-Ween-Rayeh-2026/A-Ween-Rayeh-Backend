"""Turns checkpoint and road models into the JSON shapes of the API contract."""

from typing import Any

from app.models import City, Direction, Location
from app.schemas.city import CitySummary
from app.schemas.location import (
    CheckpointResponse,
    Condition,
    DirectionStatus,
    RoadDirectionStatus,
    RoadResponse,
)
from app.services.current_status import CurrentStatus
from app.services.status_service import LocationStatuses


class LocationPresenter:
    def checkpoint(
        self,
        checkpoint: Location,
        statuses: LocationStatuses,
        distance_meters: float | None = None,
    ) -> CheckpointResponse:
        return CheckpointResponse(
            **self._common_fields(checkpoint, distance_meters),
            entering=self._status(statuses[Direction.ENTERING]),
            leaving=self._status(statuses[Direction.LEAVING]),
        )

    def road(
        self, road: Location, statuses: LocationStatuses, distance_meters: float | None = None
    ) -> RoadResponse:
        # The database guarantees that a road has both ends.
        ends = [
            (city, direction)
            for city, direction in (
                (road.start_city, Direction.TO_START),
                (road.end_city, Direction.TO_END),
            )
            if city is not None
        ]
        return RoadResponse(
            **self._common_fields(road, distance_meters),
            directions=[
                RoadDirectionStatus(
                    towards=self._city(city), **self._status(statuses[direction]).model_dump()
                )
                for city, direction in ends
            ],
        )

    def _common_fields(self, location: Location, distance_meters: float | None) -> dict[str, Any]:
        cities = sorted(location.cities, key=lambda city: city.name_en)
        return {
            "slug": location.slug,
            "type": location.type,
            "name_ar": location.name_ar,
            "name_en": location.name_en,
            "latitude": location.latitude,
            "longitude": location.longitude,
            "cities": [self._city(city) for city in cities],
            "is_active": location.is_active,
            "distance_meters": None if distance_meters is None else round(distance_meters),
        }

    def _status(self, status: CurrentStatus) -> DirectionStatus:
        condition = Condition.UNKNOWN if status.condition is None else Condition(status.condition)
        return DirectionStatus(
            condition=condition, is_verified=status.is_verified, observed_at=status.observed_at
        )

    def _city(self, city: City) -> CitySummary:
        return CitySummary.model_validate(city)
