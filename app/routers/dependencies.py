"""Builds the services that endpoints receive through `Depends`."""

from typing import Annotated

from fastapi import Depends, Path

from app.core.database import SessionDep
from app.repositories.city_repository import CityRepository
from app.repositories.location_repository import LocationRepository
from app.routers.location_presenter import LocationPresenter
from app.schemas.page import PlainText
from app.services.city_service import CityService
from app.services.location_service import LocationService


def get_city_service(session: SessionDep) -> CityService:
    return CityService(CityRepository(session))


def get_location_service(session: SessionDep) -> LocationService:
    return LocationService(LocationRepository(session), CityRepository(session))


CityServiceDep = Annotated[CityService, Depends(get_city_service)]
LocationServiceDep = Annotated[LocationService, Depends(get_location_service)]
LocationPresenterDep = Annotated[LocationPresenter, Depends(LocationPresenter)]
SlugPath = Annotated[PlainText, Path()]
