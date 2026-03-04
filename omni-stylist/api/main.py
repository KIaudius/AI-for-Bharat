"""
Omni-Stylist FastAPI application.

Startup sequence:
  1. Load sample product catalog
  2. Initialize inventory service with product stock counts
  3. Mount API routers
"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routers import chat, inventory, search
from schemas.search import ErrorResponse
from services.inventory import get_inventory_service
from services.search_engine import get_all_products

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load catalog and warm up services on startup."""
    logger.info("Starting Omni-Stylist API...")
    products = get_all_products()
    svc = get_inventory_service()
    svc.initialize(products)
    logger.info("Loaded %d products, inventory initialized.", len(products))
    yield
    logger.info("Omni-Stylist API shutting down.")


app = FastAPI(
    title="Omni-Stylist API",
    description="AI-powered shopping concierge. Multimodal search with agentic reasoning.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow Streamlit and local dev origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:3000",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
    error = ErrorResponse(
        error=type(exc).__name__,
        detail=str(exc),
        timestamp=datetime.now(tz=timezone.utc),
        request_id=str(uuid.uuid4()),
    )
    return JSONResponse(status_code=500, content=error.model_dump(mode="json"))


# Mount routers under /api/v1
prefix = "/api/v1"
app.include_router(search.router, prefix=prefix, tags=["search"])
app.include_router(chat.router, prefix=prefix, tags=["chat"])
app.include_router(inventory.router, prefix=prefix, tags=["inventory"])


@app.get("/health", tags=["health"])
async def health() -> dict:
    """Liveness probe endpoint."""
    return {"status": "ok", "service": "omni-stylist-api"}
