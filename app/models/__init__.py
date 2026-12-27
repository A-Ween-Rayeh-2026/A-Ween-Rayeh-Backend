"""Every model must be imported here, or Alembic autogenerate will not see its table."""

from app.models.base import Base
from app.models.city import City
from app.models.location import Location, LocationType
from app.models.user import User, UserRole, UserSession

__all__ = ["Base", "City", "Location", "LocationType", "User", "UserRole", "UserSession"]
