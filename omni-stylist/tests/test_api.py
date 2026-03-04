"""Integration tests for FastAPI endpoints using async ASGI transport."""
from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from api.main import app

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


# ── Health ────────────────────────────────────────────────────────────────────

async def test_health(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# ── /api/v1/search ────────────────────────────────────────────────────────────

async def test_search_happy_path(client: AsyncClient):
    payload = {
        "text_query": "blue dress for summer",
        "filters": {"max_price": 200, "in_stock_only": True},
        "limit": 5,
    }
    resp = await client.post("/api/v1/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "query_id" in data
    assert "results" in data
    assert isinstance(data["results"], list)
    assert data["response_time_ms"] >= 0


async def test_search_returns_recommendation_structure(client: AsyncClient):
    payload = {"text_query": "leather jacket winter", "limit": 3}
    resp = await client.post("/api/v1/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    for rec in data["results"]:
        assert "product_id" in rec
        assert "name" in rec
        assert "price" in rec
        assert "reasoning" in rec
        assert "why_recommended" in rec["reasoning"]


async def test_search_missing_input(client: AsyncClient):
    resp = await client.post("/api/v1/search", json={"limit": 5})
    assert resp.status_code == 422


async def test_search_limit_enforced(client: AsyncClient):
    payload = {"text_query": "shoes", "limit": 2}
    resp = await client.post("/api/v1/search", json=payload)
    assert resp.status_code == 200
    assert len(resp.json()["results"]) <= 2


async def test_search_budget_filter_respected(client: AsyncClient):
    """All returned products should have price <= budget_max."""
    payload = {
        "text_query": "dress",
        "filters": {"max_price": 80.0, "in_stock_only": False},
        "limit": 10,
    }
    resp = await client.post("/api/v1/search", json=payload)
    assert resp.status_code == 200
    for rec in resp.json()["results"]:
        assert rec["price"] <= 80.0


async def test_search_category_filter(client: AsyncClient):
    payload = {
        "text_query": "something warm",
        "filters": {"category": "jacket", "in_stock_only": False},
        "limit": 10,
    }
    resp = await client.post("/api/v1/search", json=payload)
    assert resp.status_code == 200
    # Agent may or may not return results depending on mock LLM, but no error expected


# ── /api/v1/chat ──────────────────────────────────────────────────────────────

async def test_chat_basic(client: AsyncClient):
    payload = {
        "session_id": "test-session-001",
        "message": "I need a party dress under $120",
    }
    resp = await client.post("/api/v1/chat", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "test-session-001"
    assert data["response_type"] in ("products", "clarification", "message")
    assert "message" in data


async def test_chat_session_continuity(client: AsyncClient):
    """Two messages with same session_id should maintain context."""
    sid = "test-session-002"
    payload1 = {"session_id": sid, "message": "Show me blue dresses"}
    resp1 = await client.post("/api/v1/chat", json=payload1)
    assert resp1.status_code == 200

    payload2 = {"session_id": sid, "message": "Show me cheaper ones"}
    resp2 = await client.post("/api/v1/chat", json=payload2)
    assert resp2.status_code == 200
    assert resp2.json()["session_id"] == sid


# ── /api/v1/inventory/check ──────────────────────────────────────────────────

async def test_inventory_check(client: AsyncClient):
    payload = {"product_ids": ["PROD-00001", "PROD-00002", "PROD-00003"]}
    resp = await client.post("/api/v1/inventory/check", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "inventory" in data
    assert "timestamp" in data
    inv = data["inventory"]
    assert set(inv.keys()) == {"PROD-00001", "PROD-00002", "PROD-00003"}
    for count in inv.values():
        assert isinstance(count, int)
        assert count >= 0


async def test_inventory_check_empty_list(client: AsyncClient):
    payload = {"product_ids": []}
    resp = await client.post("/api/v1/inventory/check", json=payload)
    assert resp.status_code == 422


async def test_inventory_check_too_many(client: AsyncClient):
    payload = {"product_ids": [f"PROD-{i:05d}" for i in range(101)]}
    resp = await client.post("/api/v1/inventory/check", json=payload)
    assert resp.status_code == 422
