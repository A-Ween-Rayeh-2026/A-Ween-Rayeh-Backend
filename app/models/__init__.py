"""Every model must be imported here, or Alembic autogenerate will not see its table."""

from app.models.admin import Admin, AdminSession
from app.models.base import Base
from app.models.city import City
from app.models.location import Location, LocationType

__all__ = ["Admin", "AdminSession", "Base", "City", "Location", "LocationType"]
