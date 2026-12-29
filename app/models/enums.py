"""Fixed sets of values stored in the database."""

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"


class StatusSource(StrEnum):
    """Where a status update came from."""

    ADMIN = "admin"
    REPORT = "report"
    TELEGRAM = "telegram"


class ObservedCondition(StrEnum):
    """What someone saw. The API adds `unknown` for directions without a recent update."""

    OPEN = "open"
    TRAFFIC = "traffic"
    HEAVY_TRAFFIC = "heavy_traffic"
    CLOSED = "closed"


class Direction(StrEnum):
    """Entering and leaving are for checkpoints; towards the road's start or end for roads."""

    ENTERING = "entering"
    LEAVING = "leaving"
    TO_START = "to_start"
    TO_END = "to_end"
    BOTH = "both"


class ReviewStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"
