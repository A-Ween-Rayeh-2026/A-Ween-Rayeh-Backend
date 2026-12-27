"""Every model must be imported here, or Alembic autogenerate will not see its table."""

from app.models.base import Base
from app.models.city import City
from app.models.enums import UserRole
from app.models.location import Location, LocationType
from app.models.user import User, UserSession

__all__ = ["Base", "City", "Location", "LocationType", "User", "UserRole", "UserSession"]
