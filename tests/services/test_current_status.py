from datetime import timedelta

from app.models import Direction, ObservedCondition, ReviewStatus, StatusSource
from app.services.current_status import CurrentStatus, CurrentStatusRules
from tests.factories import NOW, build_status_update

OPEN = ObservedCondition.OPEN
CLOSED = ObservedCondition.CLOSED
TRAFFIC = ObservedCondition.TRAFFIC
ENTERING = Direction.ENTERING
VERIFIED = ReviewStatus.VERIFIED

rules = CurrentStatusRules(max_age=timedelta(hours=2), verified_weight=2.0)


def minutes_ago(minutes: int):
    return NOW - timedelta(minutes=minutes)


def test_no_updates_is_unknown_with_the_last_time_seen() -> None:
    last_seen = minutes_ago(300)

    status = rules.decide([], ENTERING, NOW, last_observed_at=last_seen)

    assert status == CurrentStatus(condition=None, is_verified=None, observed_at=last_seen)


def test_an_update_older_than_the_limit_does_not_count() -> None:
    old = build_status_update(CLOSED, observed_at=minutes_ago(121))

    assert rules.decide([old], ENTERING, NOW).condition is None


def test_an_update_at_the_limit_still_counts() -> None:
    update = build_status_update(CLOSED, observed_at=minutes_ago(120))

    assert rules.decide([update], ENTERING, NOW).condition == CLOSED


def test_a_rejected_update_does_not_count() -> None:
    rejected = build_status_update(CLOSED, review_status=ReviewStatus.REJECTED)

    assert rules.decide([rejected], ENTERING, NOW).condition is None


def test_an_update_for_the_other_direction_does_not_count() -> None:
    leaving = build_status_update(CLOSED, direction=Direction.LEAVING)

    assert rules.decide([leaving], ENTERING, NOW).condition is None


def test_an_update_for_both_directions_counts_in_each() -> None:
    both = build_status_update(CLOSED, direction=Direction.BOTH)

    assert rules.decide([both], ENTERING, NOW).condition == CLOSED
    assert rules.decide([both], Direction.LEAVING, NOW).condition == CLOSED


def test_agreeing_updates_add_up() -> None:
    updates = [
        build_status_update(OPEN, observed_at=minutes_ago(30)),
        build_status_update(OPEN, observed_at=minutes_ago(40)),
        build_status_update(CLOSED, observed_at=minutes_ago(5)),
    ]

    assert rules.decide(updates, ENTERING, NOW).condition == OPEN


def test_a_newer_update_beats_an_older_one() -> None:
    updates = [
        build_status_update(OPEN, observed_at=minutes_ago(90)),
        build_status_update(CLOSED, observed_at=minutes_ago(10)),
    ]

    status = rules.decide(updates, ENTERING, NOW)

    assert status.condition == CLOSED
    assert status.observed_at == minutes_ago(10)


def test_a_verified_update_beats_an_unverified_one() -> None:
    updates = [
        build_status_update(CLOSED, review_status=VERIFIED, observed_at=minutes_ago(20)),
        build_status_update(OPEN, observed_at=minutes_ago(5)),
    ]

    status = rules.decide(updates, ENTERING, NOW)

    assert status.condition == CLOSED
    assert status.is_verified is True


def test_a_status_from_unverified_reports_only_is_not_verified() -> None:
    status = rules.decide([build_status_update(TRAFFIC)], ENTERING, NOW)

    assert status.condition == TRAFFIC
    assert status.is_verified is False


def test_an_admin_update_overrides_everything_seen_before_it() -> None:
    updates = [
        build_status_update(CLOSED, observed_at=minutes_ago(30)),
        build_status_update(CLOSED, observed_at=minutes_ago(25)),
        build_status_update(CLOSED, review_status=VERIFIED, observed_at=minutes_ago(20)),
        build_status_update(
            OPEN, source=StatusSource.ADMIN, review_status=VERIFIED, observed_at=minutes_ago(15)
        ),
    ]

    assert rules.decide(updates, ENTERING, NOW).condition == OPEN


def test_updates_after_an_admin_update_still_count() -> None:
    updates = [
        build_status_update(
            OPEN, source=StatusSource.ADMIN, review_status=VERIFIED, observed_at=minutes_ago(60)
        ),
        build_status_update(CLOSED, review_status=VERIFIED, observed_at=minutes_ago(5)),
        build_status_update(CLOSED, review_status=VERIFIED, observed_at=minutes_ago(4)),
    ]

    assert rules.decide(updates, ENTERING, NOW).condition == CLOSED
