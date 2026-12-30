import pytest
from httpx import AsyncClient


@pytest.mark.parametrize(
    ("origin", "allowed"), [("http://localhost:3000", True), ("http://other.example", False)]
)
async def test_only_the_frontend_may_read_responses(
    client: AsyncClient, origin: str, allowed: bool
) -> None:
    response = await client.get("/health", headers={"Origin": origin})

    assert (response.headers.get("access-control-allow-origin") == origin) is allowed
