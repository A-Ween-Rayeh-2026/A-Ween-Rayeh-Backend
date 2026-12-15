"""Every model must be imported here, or Alembic autogenerate will not see its table."""

from app.models.base import Base

__all__ = ["Base"]
