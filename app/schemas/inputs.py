"""Building blocks for the request bodies that create or change data."""

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

# Lowercase words joined by single hyphens, as in "beit-furik". The slug goes into page URLs.
Slug = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    ),
]
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]*$"),
]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class InputModel(BaseModel):
    """A request body. An unknown field is an error, so a misspelled field is never ignored.

    Strict: each value must already have its JSON type, so "32.1" is not taken as a number and
    "yes" or 1 is not taken as true. A whole number is still accepted where a decimal is expected.
    """

    model_config = ConfigDict(extra="forbid", strict=True)


class ChangeModel(InputModel):
    """A partial change: only the fields sent are changed, and none of them may be null."""

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value: Any) -> Any:
        if value is None:
            raise PydanticCustomError("null_not_allowed", "This field cannot be null")
        return value

    def changes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)
