from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import build_checkpoint, build_city, build_road

HUWARA = {
    "slug": "huwara",
    "name_ar": "حوارة",
    "name_en": "Huwara",
    "latitude": 32.15,
    "longitude": 35.26,
    "cities": ["nablus"],
}
ROAD = {
    "slug": "nablus-jenin",
    "name_ar": "طريق نابلس جنين",
    "name_en": "Nablus - Jenin road",
    "latitude": 32.3,
    "longitude": 35.2,
    "start_city": "nablus",
    "end_city": "jenin",
}


@pytest.fixture(autouse=True)
async def locations(session: AsyncSession) -> None:
    nablus = build_city("nablus")
    ramallah = build_city("ramallah", name_ar="رام الله", name_en="Ramallah")
    jenin = build_city("jenin", name_ar="جنين", name_en="Jenin")
    session.add_all(
        [
            jenin,
            build_checkpoint([nablus, ramallah], "zaatara"),
            build_road(nablus, ramallah, "nablus-ramallah"),
        ]
    )
    await session.commit()
    session.expunge_all()


def error_code(response: Any) -> str:
    return response.json()["error"]["code"]


def city_slugs(item: dict[str, Any]) -> list[str]:
    return [city["slug"] for city in item["cities"]]


async def test_admin_creates_a_checkpoint(admin_client: AsyncClient) -> None:
    response = await admin_client.post(
        "/checkpoints", json=HUWARA | {"cities": ["nablus", "jenin"]}
    )

    assert response.status_code == 201
    checkpoint = response.json()
    assert checkpoint["slug"] == "huwara"
    assert checkpoint["is_active"] is True
    assert city_slugs(checkpoint) == ["jenin", "nablus"]
    assert checkpoint["entering"]["condition"] == "unknown"
    assert (await admin_client.get("/checkpoints/huwara")).status_code == 200


async def test_creating_a_checkpoint_needs_a_signed_in_admin(client: AsyncClient) -> None:
    response = await client.post("/checkpoints", json=HUWARA)

    assert response.status_code == 401


async def test_checkpoints_and_roads_share_slugs(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/checkpoints", json=HUWARA | {"slug": "nablus-ramallah"})

    assert response.status_code == 409


async def test_an_unknown_city_is_invalid_input(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/checkpoints", json=HUWARA | {"cities": ["nablus", "gaza"]})

    assert response.status_code == 422
    assert error_code(response) == "invalid_input"
    assert "'gaza'" in response.json()["error"]["message"]


async def test_a_checkpoint_needs_a_city(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/checkpoints", json=HUWARA | {"cities": []})

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["field"] == "cities"


async def test_admin_creates_a_road_named_by_its_ends(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/roads", json=ROAD)

    assert response.status_code == 201
    road = response.json()
    assert city_slugs(road) == ["jenin", "nablus"]
    assert [direction["towards"]["slug"] for direction in road["directions"]] == [
        "nablus",
        "jenin",
    ]


async def test_a_road_cannot_end_where_it_starts(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/roads", json=ROAD | {"end_city": "nablus"})

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["code"] == "same_road_ends"


async def test_changing_a_road_end_changes_its_cities(admin_client: AsyncClient) -> None:
    response = await admin_client.patch("/roads/nablus-ramallah", json={"end_city": "jenin"})

    assert response.status_code == 200
    road = response.json()
    assert city_slugs(road) == ["jenin", "nablus"]
    assert road["directions"][1]["towards"]["slug"] == "jenin"


async def test_a_changed_end_cannot_meet_the_other_end(admin_client: AsyncClient) -> None:
    response = await admin_client.patch("/roads/nablus-ramallah", json={"end_city": "nablus"})

    assert response.status_code == 422
    assert error_code(response) == "invalid_input"


async def test_change_replaces_the_checkpoint_cities(admin_client: AsyncClient) -> None:
    response = await admin_client.patch(
        "/checkpoints/zaatara", json={"cities": ["jenin"], "name_en": "Zaatara"}
    )

    assert response.status_code == 200
    assert city_slugs(response.json()) == ["jenin"]
    assert response.json()["name_en"] == "Zaatara"
    assert response.json()["latitude"] == 32.12


async def test_a_road_is_not_changed_as_a_checkpoint(admin_client: AsyncClient) -> None:
    response = await admin_client.patch("/checkpoints/nablus-ramallah", json={"name_en": "X"})

    assert response.status_code == 404


async def test_an_inactive_checkpoint_is_hidden_from_the_public(
    admin_client: AsyncClient,
) -> None:
    await admin_client.patch("/checkpoints/zaatara", json={"is_active": False})
    admin_view = await admin_client.get("/checkpoints?include_inactive=true")
    admin_client.cookies.clear()

    assert (await admin_client.get("/checkpoints/zaatara")).status_code == 404
    assert (await admin_client.get("/checkpoints")).json()["total"] == 0
    assert admin_view.json()["items"][0]["is_active"] is False


async def test_inactive_items_need_a_signed_in_admin(client: AsyncClient) -> None:
    response = await client.get("/roads?include_inactive=true")

    assert response.status_code == 401


async def test_admin_can_bring_back_an_inactive_road(admin_client: AsyncClient) -> None:
    await admin_client.patch("/roads/nablus-ramallah", json={"is_active": False})

    hidden = await admin_client.get("/roads/nablus-ramallah?include_inactive=true")
    response = await admin_client.patch("/roads/nablus-ramallah", json={"is_active": True})

    assert hidden.json()["is_active"] is False
    assert response.json()["is_active"] is True
    assert (await admin_client.get("/roads/nablus-ramallah")).status_code == 200


@pytest.mark.parametrize("url", ["/checkpoints/zaatara", "/roads/nablus-ramallah"])
async def test_admin_deletes_a_location(admin_client: AsyncClient, url: str) -> None:
    response = await admin_client.delete(url)

    assert response.status_code == 204
    assert (await admin_client.get(url)).status_code == 404
    # Its cities stay.
    assert (await admin_client.get("/cities/nablus")).status_code == 200
