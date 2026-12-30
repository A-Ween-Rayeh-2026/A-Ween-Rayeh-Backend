from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import build_checkpoint, build_city, build_road

NABLUS = {"slug": "nablus", "name_ar": "نابلس", "name_en": "Nablus"}
RAMALLAH = {"slug": "ramallah", "name_ar": "رام الله", "name_en": "Ramallah"}
UNKNOWN = {"condition": "unknown", "is_verified": None, "observed_at": None}


@pytest.fixture(autouse=True)
async def locations(session: AsyncSession) -> None:
    nablus = build_city("nablus")
    ramallah = build_city("ramallah", name_ar="رام الله", name_en="Ramallah")
    session.add_all(
        [
            build_checkpoint([ramallah, nablus], "zaatara"),
            build_checkpoint([nablus], "huwara", name_en="Huwara", latitude=32.17),
            build_road(nablus, ramallah, "nablus-ramallah"),
        ]
    )
    await session.commit()
    session.expunge_all()


async def find_slugs(client: AsyncClient, url: str) -> list[str]:
    response = await client.get(url)
    assert response.status_code == 200
    return [item["slug"] for item in response.json()["items"]]


async def test_checkpoint_has_the_agreed_shape(client: AsyncClient) -> None:
    response = await client.get("/checkpoints/zaatara")

    assert response.status_code == 200
    assert response.json() == {
        "slug": "zaatara",
        "type": "checkpoint",
        "name_ar": "زعترة",
        "name_en": "Za'atara",
        "latitude": 32.12,
        "longitude": 35.25,
        "cities": [NABLUS, RAMALLAH],
        "is_active": True,
        "distance_meters": None,
        "entering": UNKNOWN,
        "leaving": UNKNOWN,
    }


async def test_road_has_the_agreed_shape(client: AsyncClient) -> None:
    response = await client.get("/roads/nablus-ramallah")

    assert response.status_code == 200
    road: dict[str, Any] = response.json()
    assert road["type"] == "road"
    assert road["directions"] == [
        {"towards": NABLUS, **UNKNOWN},
        {"towards": RAMALLAH, **UNKNOWN},
    ]
    assert "entering" not in road


async def test_checkpoints_and_roads_are_listed_separately(client: AsyncClient) -> None:
    assert await find_slugs(client, "/checkpoints") == ["huwara", "zaatara"]
    assert await find_slugs(client, "/roads") == ["nablus-ramallah"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("city=ramallah", ["zaatara"]),
        ("city=nablus&city=ramallah", ["huwara", "zaatara"]),
        ("slug=zaatara&slug=missing", ["zaatara"]),
        ("search=huw", ["huwara"]),
        ("search=", ["huwara", "zaatara"]),
        ("city=atlantis", []),
        ("limit=1&offset=1", ["zaatara"]),
    ],
)
async def test_checkpoints_can_be_filtered(
    client: AsyncClient, query: str, expected: list[str]
) -> None:
    assert await find_slugs(client, f"/checkpoints?{query}") == expected


async def test_nearby_checkpoints_use_the_default_radius(client: AsyncClient) -> None:
    response = await client.get("/checkpoints", params={"lat": 32.13, "lng": 35.25})

    [checkpoint] = response.json()["items"]
    assert checkpoint["slug"] == "zaatara"
    assert checkpoint["distance_meters"] == pytest.approx(1_112, abs=2)


async def test_nearby_checkpoints_accept_a_larger_radius(client: AsyncClient) -> None:
    found = await find_slugs(client, "/checkpoints?lat=32.13&lng=35.25&radius_m=5000")

    assert found == ["zaatara", "huwara"]


async def test_position_needs_both_coordinates(client: AsyncClient) -> None:
    response = await client.get("/checkpoints", params={"lat": 32.13})

    assert response.status_code == 422
    [field_error] = response.json()["error"]["fields"]
    assert field_error["code"] == "incomplete_position"


@pytest.mark.parametrize("query", ["lat=91&lng=35", "lat=nan&lng=35", "lat=32&lng=35&radius_m=0"])
async def test_impossible_search_area_is_invalid(client: AsyncClient, query: str) -> None:
    response = await client.get(f"/checkpoints?{query}")

    assert response.status_code == 422


@pytest.mark.parametrize("url", ["/checkpoints/missing", "/checkpoints/nablus-ramallah"])
async def test_missing_checkpoint_is_404(client: AsyncClient, url: str) -> None:
    response = await client.get(url)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_checkpoint_is_not_a_road(client: AsyncClient) -> None:
    response = await client.get("/roads/zaatara")

    assert response.status_code == 404
