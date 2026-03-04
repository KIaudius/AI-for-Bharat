"""Shared pytest fixtures."""
from __future__ import annotations

from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from api.main import app
from services.inventory import get_inventory_service
from services.search_engine import get_all_products


@pytest_asyncio.fixture(autouse=True)
async def reset_inventory() -> AsyncGenerator[None, None]:
    """Reset and reinitialize the inventory service before each test.

    ASGITransport does not trigger the FastAPI lifespan, so we must ensure
    the inventory is seeded manually in each test.
    """
    svc = get_inventory_service()
    svc._db.clear()
    svc._initialized = False
    products = get_all_products()
    svc.initialize(products)
    yield
    svc._db.clear()
    svc._initialized = False


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Async test client wired directly to the FastAPI ASGI app."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
