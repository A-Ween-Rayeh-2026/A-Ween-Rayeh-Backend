from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# PostgreSQL cannot store or compare a NUL character, so it is rejected as invalid input.
PlainText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00]*$")
]


class PageQuery(BaseModel):
    """Query parameters shared by every list."""

    search: PlainText | None = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0, le=100_000)


class PageResponse[Item](BaseModel):
    items: list[Item]
    total: int
    limit: int
    offset: int
