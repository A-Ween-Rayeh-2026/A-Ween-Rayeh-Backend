from pydantic import BaseModel, ConfigDict


class CitySummary(BaseModel):
    """A city as shown inside another item."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    name_ar: str
    name_en: str


class CityResponse(CitySummary):
    latitude: float
    longitude: float
