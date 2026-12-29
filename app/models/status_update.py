from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import Direction, ObservedCondition, ReviewStatus, StatusSource


class StatusUpdate(Base):
    """One observation of a checkpoint or road, from any source.

    Rows are only added, never overwritten: the current status is calculated from them, and the
    history is kept for conflicts between sources and for peak hours.
    """

    __tablename__ = "status_updates"
    # The current status reads one location's recent updates, newest first.
    __table_args__ = (Index(None, "location_id", "observed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))
    source: Mapped[StatusSource] = mapped_column(Base.text_enum(StatusSource, "source"))
    condition: Mapped[ObservedCondition] = mapped_column(
        Base.text_enum(ObservedCondition, "condition")
    )
    # An update that names no direction is stored as both.
    direction: Mapped[Direction] = mapped_column(Base.text_enum(Direction, "direction"))
    review_status: Mapped[ReviewStatus] = mapped_column(
        Base.text_enum(ReviewStatus, "review_status")
    )
    # SET NULL: deleting an admin account keeps the history it wrote or reviewed.
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the condition was seen, which can be earlier than when it reached us.
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
