"""Decides the current status of one direction from its status updates. Does no I/O."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.constants import STATUS_MAX_AGE, VERIFIED_WEIGHT
from app.models import Direction, ObservedCondition, ReviewStatus, StatusSource, StatusUpdate


@dataclass(frozen=True)
class CurrentStatus:
    """A direction's status. `condition` is None when no recent update exists."""

    condition: ObservedCondition | None
    is_verified: bool | None
    # The newest update behind the condition, or the last old update when it is unknown.
    observed_at: datetime | None


class CurrentStatusRules:
    """The rules, applied to one direction at a time:

    1. Ignore rejected updates and updates older than `max_age`.
    2. If an admin gave a recent update, ignore everything observed before it.
    3. Score each condition: newer updates count more, verified ones `verified_weight` times more,
       and updates that agree add up.
    4. The highest score wins. With no updates left, the direction is unknown.
    """

    def __init__(
        self, max_age: timedelta = STATUS_MAX_AGE, verified_weight: float = VERIFIED_WEIGHT
    ) -> None:
        self._max_age = max_age
        self._verified_weight = verified_weight

    @property
    def max_age(self) -> timedelta:
        return self._max_age

    def decide(
        self,
        updates: Sequence[StatusUpdate],
        direction: Direction,
        now: datetime,
        last_observed_at: datetime | None = None,
    ) -> CurrentStatus:
        """`last_observed_at` is the newest update ever seen for this direction, recent or not."""
        relevant = self._after_latest_admin_update(self._recent(updates, direction, now))
        if not relevant:
            return CurrentStatus(condition=None, is_verified=None, observed_at=last_observed_at)

        scores: dict[ObservedCondition, float] = defaultdict(float)
        for update in relevant:
            scores[update.condition] += self._weight(update, now)
        # A tie goes to the condition seen most recently.
        winner = max(
            scores,
            key=lambda condition: (scores[condition], self._newest(relevant, condition)),
        )
        supporting = [update for update in relevant if update.condition == winner]
        return CurrentStatus(
            condition=winner,
            is_verified=any(self._is_verified(update) for update in supporting),
            observed_at=self._newest(relevant, winner),
        )

    def _recent(
        self, updates: Sequence[StatusUpdate], direction: Direction, now: datetime
    ) -> list[StatusUpdate]:
        return [
            update
            for update in updates
            if update.direction in (direction, Direction.BOTH)
            and update.review_status != ReviewStatus.REJECTED
            and now - update.observed_at <= self._max_age
        ]

    @staticmethod
    def _after_latest_admin_update(updates: list[StatusUpdate]) -> list[StatusUpdate]:
        admin_times = [u.observed_at for u in updates if u.source == StatusSource.ADMIN]
        if not admin_times:
            return updates
        latest = max(admin_times)
        return [update for update in updates if update.observed_at >= latest]

    def _weight(self, update: StatusUpdate, now: datetime) -> float:
        # From 1 for an update seen now down to 0.5 for one at the age limit.
        age = max(now - update.observed_at, timedelta(0))
        freshness = 1 - age / (2 * self._max_age)
        return freshness * (self._verified_weight if self._is_verified(update) else 1.0)

    @staticmethod
    def _is_verified(update: StatusUpdate) -> bool:
        return update.review_status == ReviewStatus.VERIFIED

    @staticmethod
    def _newest(updates: list[StatusUpdate], condition: ObservedCondition) -> datetime:
        return max(update.observed_at for update in updates if update.condition == condition)
