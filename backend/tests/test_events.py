import pytest
from httpx import AsyncClient


async def _auth_headers(client: AsyncClient) -> dict:
    import uuid

    email = f"events-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "securepass123",
            "full_name": "Events User",
            "organization_name": "Events Org",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_ingest_single_event(client: AsyncClient):
    headers = await _auth_headers(client)
    response = await client.post(
        "/api/v1/events",
        headers=headers,
        json={
            "event_name": "page_view",
            "properties": {"page": "/home"},
            "distinct_id": "user_1",
        },
    )
    assert response.status_code == 200
    assert response.json()["accepted"] == 1


@pytest.mark.asyncio
async def test_ingest_batch(client: AsyncClient):
    headers = await _auth_headers(client)
    response = await client.post(
        "/api/v1/events/batch",
        headers=headers,
        json={
            "events": [
                {"event_name": "click", "properties": {"button": "cta"}},
                {"event_name": "click", "properties": {"button": "nav"}},
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["accepted"] == 2
