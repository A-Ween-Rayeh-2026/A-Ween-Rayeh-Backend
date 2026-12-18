from enum import StrEnum

from sqlalchemy import CheckConstraint, Column, Enum, ForeignKey, String, Table, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.city import City
from app.models.coordinates import CoordinatesMixin, coordinate_checks


class LocationType(StrEnum):
    CHECKPOINT = "checkpoint"
    ROAD = "road"


location_cities = Table(
    "location_cities",
    Base.metadata,
    Column("location_id", ForeignKey("locations.id", ondelete="CASCADE"), primary_key=True),
    # RESTRICT: deleting a city must not leave its locations without any city.
    Column("city_id", ForeignKey("cities.id", ondelete="RESTRICT"), primary_key=True, index=True),
)


class Location(CoordinatesMixin, Base):
    """A checkpoint or a road. They share a table because both have status, hours and reports."""

    __tablename__ = "locations"
    __table_args__ = (
        *coordinate_checks(),
        CheckConstraint(
            "num_nonnulls(start_city_id, end_city_id) = CASE type WHEN 'road' THEN 2 ELSE 0 END",
            name="road_ends",
        ),
        CheckConstraint("start_city_id <> end_city_id", name="different_road_ends"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Stored as text with a CHECK, because PostgreSQL enum types are hard to change later.
    type: Mapped[LocationType] = mapped_column(
        Enum(
            LocationType,
            name="type",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda members: [member.value for member in members],
        )
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name_ar: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    # Roads only: the cities at the two ends name the directions, as in "towards Nablus".
    # Checkpoints leave these empty, because their directions are always entering and leaving.
    start_city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    end_city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))

    # Async sessions cannot lazy load, so queries must ask for related cities explicitly.
    cities: Mapped[list[City]] = relationship(secondary=location_cities, lazy="raise")
    start_city: Mapped[City | None] = relationship(foreign_keys=[start_city_id], lazy="raise")
    end_city: Mapped[City | None] = relationship(foreign_keys=[end_city_id], lazy="raise")
