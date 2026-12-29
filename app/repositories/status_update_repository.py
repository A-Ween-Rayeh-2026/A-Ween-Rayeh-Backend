from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Direction, ReviewStatus, StatusUpdate


class StatusUpdateRepository:
    """Stores status updates. Reads skip rejected ones, which never count."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_recent(self, location_ids: Sequence[int], since: datetime) -> list[StatusUpdate]:
        rows = await self._session.scalars(
            select(StatusUpdate).where(
                StatusUpdate.location_id.in_(location_ids),
                StatusUpdate.observed_at >= since,
                StatusUpdate.review_status != ReviewStatus.REJECTED,
            )
        )
        return list(rows)

    async def find_last_observed(
        self, location_ids: Sequence[int]
    ) -> dict[tuple[int, Direction], datetime]:
        """The newest observation for each location and direction, however old."""
        rows = await self._session.execute(
            select(
                StatusUpdate.location_id,
                StatusUpdate.direction,
                func.max(StatusUpdate.observed_at),
            )
            .where(
                StatusUpdate.location_id.in_(location_ids),
                StatusUpdate.review_status != ReviewStatus.REJECTED,
            )
            .group_by(StatusUpdate.location_id, StatusUpdate.direction)
        )
        return {
            (location_id, direction): observed_at for location_id, direction, observed_at in rows
        }

    async def add(self, update: StatusUpdate) -> None:
        self._session.add(update)
        await self._session.commit()
