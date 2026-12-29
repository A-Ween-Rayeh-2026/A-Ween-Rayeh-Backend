"""Current statuses in checkpoint and road responses. The rules are tested in tests/services."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Direction, Location, ObservedCondition, ReviewStatus
from tests.factories import build_checkpoint, build_city, build_road, build_status_update

CLOSED = ObservedCondition.CLOSED
TRAFFIC = ObservedCondition.TRAFFIC


def minutes_ago(minutes: int) -> datetime:
    return datetime.now(UTC) - timedelta(minutes=minutes)


def iso(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


@pytest.fixture
async def zaatara(session: AsyncSession) -> Location:
    checkpoint = build_checkpoint([build_city("nablus")], "zaatara")
    session.add(checkpoint)
    await session.commit()
    return checkpoint


@pytest.fixture
async def road(session: AsyncSession) -> Location:
    nablus = build_city("nablus")
    ramallah = build_city("ramallah", name_ar="رام الله", name_en="Ramallah")
    road = build_road(nablus, ramallah, "nablus-ramallah")
    session.add(road)
    await session.commit()
    return road


async def add_updates(session: AsyncSession, location: Location, *updates) -> None:
    for update in updates:
        update.location_id = location.id
    session.add_all(updates)
    await session.commit()


async def test_a_checkpoint_shows_its_status_per_direction(
    client: AsyncClient, session: AsyncSession, zaatara: Location
) -> None:
    seen = minutes_ago(10)
    await add_updates(
        session,
        zaatara,
        build_status_update(
            CLOSED,
            direction=Direction.ENTERING,
            review_status=ReviewStatus.VERIFIED,
            observed_at=seen,
        ),
    )

    checkpoint = (await client.get("/checkpoints/zaatara")).json()

    assert checkpoint["entering"] == {
        "condition": "closed",
        "is_verified": True,
        "observed_at": iso(seen),
    }
    assert checkpoint["leaving"] == {
        "condition": "unknown",
        "is_verified": None,
        "observed_at": None,
    }


async def test_an_old_status_is_unknown_with_the_time_it_was_seen(
    client: AsyncClient, session: AsyncSession, zaatara: Location
) -> None:
    seen = minutes_ago(300)
    await add_updates(session, zaatara, build_status_update(CLOSED, observed_at=seen))

    checkpoint = (await client.get("/checkpoints/zaatara")).json()

    for direction in ("entering", "leaving"):
        assert checkpoint[direction] == {
            "condition": "unknown",
            "is_verified": None,
            "observed_at": iso(seen),
        }


async def test_a_road_shows_each_direction_towards_its_city(
    client: AsyncClient, session: AsyncSession, road: Location
) -> None:
    await add_updates(
        session,
        road,
        build_status_update(TRAFFIC, direction=Direction.TO_START, observed_at=minutes_ago(5)),
        build_status_update(CLOSED, direction=Direction.TO_END, observed_at=minutes_ago(5)),
    )

    directions = (await client.get("/roads/nablus-ramallah")).json()["directions"]

    assert [(d["towards"]["slug"], d["condition"]) for d in directions] == [
        ("nablus", "traffic"),
        ("ramallah", "closed"),
    ]


async def test_lists_show_the_status_of_each_item(
    client: AsyncClient, session: AsyncSession, zaatara: Location
) -> None:
    huwara = build_checkpoint(zaatara.cities, "huwara", name_en="Huwara")
    session.add(huwara)
    await session.commit()
    await add_updates(session, huwara, build_status_update(CLOSED, observed_at=minutes_ago(5)))

    items = (await client.get("/checkpoints")).json()["items"]

    assert {item["slug"]: item["entering"]["condition"] for item in items} == {
        "huwara": "closed",
        "zaatara": "unknown",
    }
