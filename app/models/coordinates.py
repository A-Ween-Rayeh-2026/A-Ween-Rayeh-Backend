from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped


class CoordinatesMixin:
    """Adds a map position, in degrees, to a model. Put `coordinate_checks()` in its table args."""

    latitude: Mapped[float]
    longitude: Mapped[float]

    @classmethod
    def coordinate_checks(cls) -> tuple[CheckConstraint, CheckConstraint]:
        """Build the range checks for a model's `__table_args__`."""
        return (
            CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
            CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        )
