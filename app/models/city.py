from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.coordinates import CoordinatesMixin, coordinate_checks


class City(CoordinatesMixin, Base):
    __tablename__ = "cities"
    __table_args__ = coordinate_checks()

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name_ar: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
