from enum import StrEnum

from sqlalchemy import Enum, MetaData
from sqlalchemy.orm import DeclarativeBase

# Explicit names let Alembic migrations drop or alter constraints later.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Parent class of every database model."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    @staticmethod
    def text_enum(enum: type[StrEnum], name: str) -> Enum:
        """Store an enum's values as text with a CHECK.

        PostgreSQL enum types are hard to change later; a CHECK is replaced in one migration.
        """
        return Enum(
            enum,
            name=name,
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda members: [member.value for member in members],
        )
