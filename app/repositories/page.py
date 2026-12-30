from dataclasses import dataclass


@dataclass(frozen=True)
class Page[Item]:
    """One page of results, with the number of matches across all pages."""

    items: list[Item]
    total: int
