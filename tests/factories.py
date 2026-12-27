"""Builders for valid, unsaved models. Tests override only the fields they care about."""

from typing import Any

from app.models import Admin, City, Location, LocationType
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


ADMIN_PASSWORD = "correct horse battery"


def build_admin(email: str = "admin@example.com", **overrides: Any) -> Admin:
    fields = {"password_hash": password_hasher.hash(ADMIN_PASSWORD)}
    return Admin(email=email, **(fields | overrides))
