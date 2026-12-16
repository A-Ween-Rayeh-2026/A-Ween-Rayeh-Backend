from collections.abc import AsyncIterator
from typing import Annotated, Any

import pytest
from fastapi import FastAPI, Query
from httpx import ASGITransport, AsyncClient, Response
from pydantic import BaseModel

from app.core.error_handlers import register_error_handlers
from app.core.errors import NotFoundError


class Trip(BaseModel):
    cities: list[int]


def build_failing_app() -> FastAPI:
    """Build an app whose endpoints fail in each way the handlers cover."""
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/missing-city")
    async def raise_not_found() -> None:
        raise NotFoundError("City not found")

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("secret detail")

    @app.get("/list")
    async def list_items(limit: Annotated[int, Query(le=500)]) -> int:
        return limit

    @app.post("/trips")
    async def create_trip(trip: Trip) -> Trip:
        return trip

    return app


@pytest.fixture
async def failing_client() -> AsyncIterator[AsyncClient]:
    # The server re-raises unexpected errors for logging, which would fail the test itself.
    transport = ASGITransport(app=build_failing_app(), raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


def read_error(response: Response) -> dict[str, Any]:
    body = response.json()
    assert body.keys() == {"error"}
    assert body["error"].keys() == {"code", "message", "fields"}
    return body["error"]


async def test_app_error_keeps_its_status_code_and_message(failing_client: AsyncClient) -> None:
    response = await failing_client.get("/missing-city")

    assert response.status_code == 404
    assert read_error(response) == {"code": "not_found", "message": "City not found", "fields": []}


async def test_unknown_url_is_not_found(failing_client: AsyncClient) -> None:
    response = await failing_client.get("/nowhere")

    assert response.status_code == 404
    assert read_error(response)["code"] == "not_found"


async def test_wrong_method_lists_the_allowed_ones(failing_client: AsyncClient) -> None:
    response = await failing_client.delete("/list")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET"
    assert read_error(response)["code"] == "method_not_allowed"


async def test_invalid_parameter_is_named(failing_client: AsyncClient) -> None:
    response = await failing_client.get("/list", params={"limit": 501})

    assert response.status_code == 422
    error = read_error(response)
    assert error["code"] == "validation_error"
    assert error["fields"] == [
        {
            "field": "limit",
            "code": "less_than_equal",
            "message": "Input should be less than or equal to 500",
        }
    ]


@pytest.mark.parametrize(
    ("body", "field", "code"),
    [
        ('{"cities": ["x"]}', "cities.0", "int_parsing"),
        ("{}", "cities", "missing"),
        ('{"cities": ', "body", "json_invalid"),
    ],
)
async def test_invalid_body_names_the_field(
    failing_client: AsyncClient, body: str, field: str, code: str
) -> None:
    response = await failing_client.post(
        "/trips", content=body, headers={"content-type": "application/json"}
    )

    assert response.status_code == 422
    [field_error] = read_error(response)["fields"]
    assert (field_error["field"], field_error["code"]) == (field, code)


async def test_unexpected_error_hides_its_cause(failing_client: AsyncClient) -> None:
    response = await failing_client.get("/crash")

    assert response.status_code == 500
    assert read_error(response)["code"] == "internal_error"
    assert "secret detail" not in response.text
