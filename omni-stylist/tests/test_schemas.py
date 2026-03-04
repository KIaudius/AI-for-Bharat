"""Unit tests for Pydantic V2 schemas."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from schemas.product import Category, Product, Season
from schemas.search import SearchFilters, SearchIntent, SearchRequest
from schemas.recommendation import ProductRecommendation, ReasoningChain
from schemas.inventory import InventoryCheckRequest
from schemas.chat import ChatRequest


# ── Product ──────────────────────────────────────────────────────────────────

def test_product_valid():
    p = Product(
        id="PROD-00001",
        name="Elegant Blue Summer Dress",
        category=Category.DRESS,
        price=79.99,
        colors=["blue", "white"],
        materials=["cotton"],
        season=Season.SUMMER,
        style_tags=["casual", "floral"],
        description="A beautiful summer dress for all occasions and warm weather adventures.",
        image_url="https://example.com/img.jpg",
        stock_count=50,
        brand="SunBloom",
    )
    assert p.price == 79.99
    assert "blue" in p.colors


def test_product_invalid_id():
    with pytest.raises(ValidationError, match="pattern"):
        Product(
            id="BADID",
            name="Elegant Blue Summer Dress",
            category=Category.DRESS,
            price=79.99,
            colors=["blue"],
            materials=["cotton"],
            season=Season.SUMMER,
            style_tags=["casual", "floral"],
            description="A beautiful summer dress for all occasions and warm weather adventures.",
            image_url="https://example.com/img.jpg",
            stock_count=50,
            brand="SunBloom",
        )


def test_product_invalid_color():
    with pytest.raises(ValidationError, match="Invalid color"):
        Product(
            id="PROD-00002",
            name="Elegant Blue Summer Dress",
            category=Category.DRESS,
            price=79.99,
            colors=["ultraviolet"],
            materials=["cotton"],
            season=Season.SUMMER,
            style_tags=["casual", "floral"],
            description="A beautiful summer dress for all occasions and warm weather adventures.",
            image_url="https://example.com/img.jpg",
            stock_count=50,
            brand="SunBloom",
        )


def test_product_price_rounding():
    p = Product(
        id="PROD-00003",
        name="Elegant Blue Summer Dress",
        category=Category.DRESS,
        price=79.999,
        colors=["blue"],
        materials=["cotton"],
        season=Season.SUMMER,
        style_tags=["casual", "floral"],
        description="A beautiful summer dress for all occasions and warm weather adventures.",
        image_url="https://example.com/img.jpg",
        stock_count=50,
        brand="SunBloom",
    )
    assert p.price == 80.0


# ── SearchIntent ─────────────────────────────────────────────────────────────

def test_search_intent_valid():
    intent = SearchIntent(budget_min=20, budget_max=100)
    assert intent.budget_max == 100


def test_search_intent_budget_conflict():
    with pytest.raises(ValidationError, match="budget_max must be"):
        SearchIntent(budget_min=200, budget_max=100)


def test_search_request_requires_input():
    with pytest.raises(ValidationError, match="Must provide"):
        SearchRequest(text_query=None, image_base64=None)  # type: ignore[arg-type]


def test_search_request_text_only():
    req = SearchRequest(text_query="blue dress")
    assert req.text_query == "blue dress"


def test_search_request_with_filters():
    req = SearchRequest(
        text_query="summer dress",
        filters=SearchFilters(max_price=150.0, min_price=None, colors=["blue"], in_stock_only=True),
    )
    assert req.filters.max_price == 150


# ── ReasoningChain ───────────────────────────────────────────────────────────

def test_reasoning_chain_valid():
    rc = ReasoningChain(
        why_recommended=["Matches your color preference"],
        similarity_score=0.87,
    )
    assert rc.similarity_score == 0.87


def test_reasoning_chain_requires_reason():
    with pytest.raises(ValidationError):
        ReasoningChain(why_recommended=[], similarity_score=0.5)


# ── InventoryCheckRequest ────────────────────────────────────────────────────

def test_inventory_check_requires_ids():
    with pytest.raises(ValidationError):
        InventoryCheckRequest(product_ids=[])


def test_inventory_check_too_many_ids():
    with pytest.raises(ValidationError):
        InventoryCheckRequest(product_ids=[f"PROD-{i:05d}" for i in range(101)])


# ── ChatRequest ──────────────────────────────────────────────────────────────

def test_chat_request_valid():
    req = ChatRequest(session_id="sess-123", message="Show me summer dresses")
    assert req.session_id == "sess-123"
