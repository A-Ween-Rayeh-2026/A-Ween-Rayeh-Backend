from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from tests.factories import build_checkpoint, build_city

JENIN = {
    "slug": "jenin",
    "name_ar": "جنين",
    "name_en": "Jenin",
    "latitude": 32.46,
    "longitude": 35.3,
}


@pytest.fixture(autouse=True)
async def nablus(session: AsyncSession) -> None:
    session.add(build_city("nablus"))
    await session.commit()


def field_codes(response: Any) -> dict[str, str]:
    return {item["field"]: item["code"] for item in response.json()["error"]["fields"]}


async def test_admin_creates_a_city(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/cities", json=JENIN)

    assert response.status_code == 201
    assert response.json() == JENIN
    assert (await admin_client.get("/cities/jenin")).json() == JENIN


@pytest.mark.parametrize(
    ("method", "url"),
    [("POST", "/cities"), ("PATCH", "/cities/nablus"), ("DELETE", "/cities/nablus")],
)
async def test_changes_need_a_signed_in_admin(client: AsyncClient, method: str, url: str) -> None:
    response = await client.request(method, url, json=JENIN if method == "POST" else {})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_a_disabled_admin_cannot_change_data(
    admin_client: AsyncClient, session: AsyncSession
) -> None:
    await session.execute(update(User).values(is_active=False))
    await session.commit()

    response = await admin_client.post("/cities", json=JENIN)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_disabled"


async def test_changes_from_another_website_are_forbidden(admin_client: AsyncClient) -> None:
    response = await admin_client.post(
        "/cities", json=JENIN, headers={"Origin": "https://evil.example"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_a_used_slug_is_a_conflict(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/cities", json=JENIN | {"slug": "nablus"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"slug": "Jenin City"}, "slug", "string_pattern_mismatch"),
        ({"name_en": "   "}, "name_en", "string_too_short"),
        ({"latitude": 91}, "latitude", "less_than_equal"),
        ({"population": 1}, "population", "extra_forbidden"),
        ({"latitude": "32.2"}, "latitude", "float_type"),
        ({"latitude": True}, "latitude", "float_type"),
        ({"name_en": 123}, "name_en", "string_type"),
    ],
)
async def test_invalid_city_is_rejected(
    admin_client: AsyncClient, changes: dict[str, Any], field: str, code: str
) -> None:
    response = await admin_client.post("/cities", json=JENIN | changes)

    assert response.status_code == 422
    assert field_codes(response) == {field: code}


async def test_a_whole_number_is_accepted_as_a_position(admin_client: AsyncClient) -> None:
    response = await admin_client.post("/cities", json=JENIN | {"latitude": 32, "longitude": 35})

    assert response.status_code == 201
    assert (response.json()["latitude"], response.json()["longitude"]) == (32.0, 35.0)


async def test_change_keeps_the_fields_not_sent(admin_client: AsyncClient) -> None:
    response = await admin_client.patch("/cities/nablus", json={"name_en": "Nablus City"})

    assert response.status_code == 200
    assert response.json()["name_en"] == "Nablus City"
    assert response.json()["name_ar"] == "نابلس"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"name_ar": None}, "null_not_allowed"),
        ({"slug": "nablus-city"}, "extra_forbidden"),
        ({"latitude": "32.2"}, "float_type"),
    ],
)
async def test_change_rejects_null_and_the_slug(
    admin_client: AsyncClient, change: dict[str, Any], code: str
) -> None:
    response = await admin_client.patch("/cities/nablus", json=change)

    assert response.status_code == 422
    assert list(field_codes(response).values()) == [code]


async def test_change_of_a_missing_city_is_404(admin_client: AsyncClient) -> None:
    response = await admin_client.patch("/cities/gaza", json={"name_en": "Gaza"})

    assert response.status_code == 404


async def test_admin_deletes_an_unused_city(admin_client: AsyncClient) -> None:
    response = await admin_client.delete("/cities/nablus")

    assert response.status_code == 204
    assert (await admin_client.get("/cities/nablus")).status_code == 404


async def test_a_city_with_checkpoints_is_not_deleted(
    admin_client: AsyncClient, session: AsyncSession
) -> None:
    jenin = build_city("jenin")
    session.add(build_checkpoint([jenin], "jalama"))
    await session.commit()

    response = await admin_client.delete("/cities/jenin")

    assert response.status_code == 409
    assert (await admin_client.get("/cities/jenin")).status_code == 200
