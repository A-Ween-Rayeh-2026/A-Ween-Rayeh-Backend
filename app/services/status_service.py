from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from functools import partial

from app.models import Direction, Location, LocationType, StatusUpdate
from app.repositories.status_update_repository import StatusUpdateRepository
from app.services.current_status import CurrentStatus, CurrentStatusRules

LocationStatuses = Mapping[Direction, CurrentStatus]


class StatusService:
    """Gives the current status of each direction of checkpoints and roads."""

    DIRECTIONS: Mapping[LocationType, tuple[Direction, Direction]] = {
        LocationType.CHECKPOINT: (Direction.ENTERING, Direction.LEAVING),
        LocationType.ROAD: (Direction.TO_START, Direction.TO_END),
    }

    def __init__(
        self,
        updates: StatusUpdateRepository,
        rules: CurrentStatusRules,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._updates = updates
        self._rules = rules
        self._clock = clock or partial(datetime.now, UTC)

    async def current_of(self, location: Location) -> LocationStatuses:
        return (await self.current_for([location]))[location.id]

    async def current_for(self, locations: Sequence[Location]) -> dict[int, LocationStatuses]:
        """Statuses for many locations at once, in two queries whatever their number."""
        now = self._clock()
        ids = [location.id for location in locations]
        recent: dict[int, list[StatusUpdate]] = defaultdict(list)
        for update in await self._updates.find_recent(ids, since=now - self._rules.max_age):
            recent[update.location_id].append(update)
        last_observed = await self._updates.find_last_observed(ids)

        return {
            location.id: {
                direction: self._rules.decide(
                    recent[location.id],
                    direction,
                    now,
                    self._last_observed(last_observed, location.id, direction),
                )
                for direction in self.DIRECTIONS[location.type]
            }
            for location in locations
        }

    @staticmethod
    def _last_observed(
        last_observed: Mapping[tuple[int, Direction], datetime],
        location_id: int,
        direction: Direction,
    ) -> datetime | None:
        """An update for both directions also counts as the last one seen in this direction."""
        times = [
            last_observed[key]
            for key in ((location_id, direction), (location_id, Direction.BOTH))
            if key in last_observed
        ]
        return max(times, default=None)
