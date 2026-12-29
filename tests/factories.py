"""Builders for valid, unsaved models. Tests override only the fields they care about."""

from datetime import UTC, datetime
from typing import Any

from app.models import (
    City,
    Direction,
    Location,
    LocationType,
    ObservedCondition,
    ReviewStatus,
    StatusSource,
    StatusUpdate,
    User,
    UserRole,
)
from app.routers.security import password_hasher


def build_city(slug: str = "nablus", **overrides: Any) -> City:
    fields = {"name_ar": "نابلس", "name_en": "Nablus", "latitude": 32.22, "longitude": 35.26}
    return City(slug=slug, **(fields | overrides))


def build_checkpoint(cities: list[City], slug: str = "zaatara", **overrides: Any) -> Location:
    fields = {
        "type": LocationType.CHECKPOINT,
        "name_ar": "زعترة",
        "name_en": "Za'atara",
        "latitude": 32.12,
        "longitude": 35.25,
    }
    return Location(slug=slug, cities=cities, **(fields | overrides))


def build_road(start: City, end: City, slug: str = "nablus-ramallah", **overrides: Any) -> Location:
    fields = {
        "type": LocationType.ROAD,
        "name_ar": "طريق نابلس رام الله",
        "name_en": "Nablus - Ramallah road",
        "start_city": start,
        "end_city": end,
    }
    return build_checkpoint([start, end], slug, **(fields | overrides))


PASSWORD = "correct horse battery"


def build_user(email: str = "admin@example.com", **overrides: Any) -> User:
    fields = {"password_hash": password_hasher.hash(PASSWORD), "role": UserRole.ADMIN}
    return User(email=email, **(fields | overrides))


NOW = datetime(2026, 12, 16, 8, 0, tzinfo=UTC)


def build_status_update(
    condition: ObservedCondition = ObservedCondition.OPEN, **overrides: Any
) -> StatusUpdate:
    fields = {
        "source": StatusSource.REPORT,
        "direction": Direction.BOTH,
        "review_status": ReviewStatus.UNVERIFIED,
        "observed_at": NOW,
    }
    return StatusUpdate(condition=condition, **(fields | overrides))
