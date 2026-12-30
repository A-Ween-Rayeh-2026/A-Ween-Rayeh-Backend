from pydantic import BaseModel, ConfigDict

from app.schemas.inputs import ChangeModel, InputModel, Latitude, Longitude, Name, Slug


class CitySummary(BaseModel):
    """A city as shown inside another item."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    name_ar: str
    name_en: str


class CityResponse(CitySummary):
    latitude: float
    longitude: float


class CityCreate(InputModel):
    slug: Slug
    name_ar: Name
    name_en: Name
    latitude: Latitude
    longitude: Longitude


class CityChange(ChangeModel):
    """The slug cannot change: it is in page URLs and pinned lists."""

    name_ar: Name | None = None
    name_en: Name | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
