import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import build_city

NABLUS = {
    "slug": "nablus",
    "name_ar": "نابلس",
    "name_en": "Nablus",
    "latitude": 32.22,
    "longitude": 35.26,
}


@pytest.fixture(autouse=True)
async def cities(session: AsyncSession) -> None:
    session.add_all([build_city("nablus"), build_city("jenin", name_ar="جنين", name_en="Jenin")])
    await session.commit()


async def test_list_has_the_agreed_page_shape(client: AsyncClient) -> None:
    response = await client.get("/cities", params={"limit": 1, "offset": 1})

    assert response.status_code == 200
    assert response.json() == {"items": [NABLUS], "total": 2, "limit": 1, "offset": 1}


async def test_list_can_be_searched_in_arabic(client: AsyncClient) -> None:
    response = await client.get("/cities", params={"search": " جني "})

    assert [city["slug"] for city in response.json()["items"]] == ["jenin"]


async def test_one_city_is_found_by_slug(client: AsyncClient) -> None:
    response = await client.get("/cities/nablus")

    assert response.status_code == 200
    assert response.json() == NABLUS


async def test_missing_city_is_404(client: AsyncClient) -> None:
    response = await client.get("/cities/atlantis")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("url", ["/cities/%00", "/cities?search=%00"])
async def test_nul_character_is_invalid_input(client: AsyncClient, url: str) -> None:
    response = await client.get(url)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("parameter", "value"), [("limit", 0), ("limit", 501), ("offset", -1), ("offset", 10**20)]
)
async def test_page_outside_the_limits_is_invalid(
    client: AsyncClient, parameter: str, value: int
) -> None:
    response = await client.get("/cities", params={parameter: value})

    assert response.status_code == 422
    [field_error] = response.json()["error"]["fields"]
    assert field_error["field"] == parameter
