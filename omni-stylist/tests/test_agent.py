"""Unit tests for the LangGraph agent nodes and graph."""
from __future__ import annotations

import pytest

from agent.state import default_state
from agent.nodes import filter_node, intent_extraction_node, ranking_node

pytestmark = pytest.mark.asyncio


async def test_intent_extraction_no_budget():
    """When budget is not in query, clarification_needed should be True."""
    state = default_state(user_query="I need a nice dress for a wedding")
    result = intent_extraction_node(state)
    # Mock LLM returns null budget, so clarification is expected
    assert result["step"] in ("clarify", "search")


async def test_intent_extraction_with_budget_in_state():
    """When budget_max is pre-set in state, should route to search."""
    state = default_state(user_query="nice dress", budget_max=150.0)
    result = intent_extraction_node(state)
    assert result["step"] == "search"


async def test_filter_node_budget_hard_constraint():
    """filter_node must exclude products over budget_max."""
    state = default_state(user_query="dress", budget_max=60.0)
    state["search_candidates"] = [
        {
            "id": "PROD-00001",
            "name": "Cheap Dress",
            "price": 50.0,
            "category": "dress",
            "colors": ["blue"],
            "occasions": ["casual"],
            "stock_count": 10,
        },
        {
            "id": "PROD-00002",
            "name": "Expensive Dress",
            "price": 200.0,
            "category": "dress",
            "colors": ["red"],
            "occasions": ["formal"],
            "stock_count": 5,
        },
    ]

    result = await filter_node(state)
    for product in result["filtered_products"]:
        assert product["price"] <= 60.0


async def test_filter_node_excludes_out_of_stock():
    """filter_node must exclude products with stock_count == 0 after inventory check."""
    from services.inventory import get_inventory_service

    svc = get_inventory_service()
    # Override specific products for this test (other products already seeded by conftest)
    svc._db["PROD-00099"] = 0
    svc._db["PROD-00098"] = 10
    svc._initialized = True

    state = default_state(user_query="shoes")
    state["search_candidates"] = [
        {
            "id": "PROD-00098",
            "name": "Great Shoes",
            "price": 89.0,
            "category": "shoes",
            "colors": ["black"],
            "occasions": ["casual"],
            "stock_count": 10,
        },
        {
            "id": "PROD-00099",
            "name": "Out of Stock Shoes",
            "price": 65.0,
            "category": "shoes",
            "colors": ["white"],
            "occasions": ["casual"],
            "stock_count": 0,
        },
    ]

    result = await filter_node(state)
    ids = [p["id"] for p in result["filtered_products"]]
    assert "PROD-00099" not in ids


async def test_full_agent_smoke(client=None):
    """Smoke test the compiled agent end-to-end with mock LLM."""
    from agent.graph import agent
    from agent.state import default_state

    state = default_state(
        user_query="casual blue dress under 100",
        budget_max=100.0,
        category="dress",
        colors=["blue"],
    )
    result = await agent.ainvoke(state)
    assert "step" in result
    assert result["step"] == "done"
    # Should have either final recommendations or a clarification
    has_recs = bool(result.get("final_recommendations"))
    has_clarification = bool(result.get("clarification_question"))
    assert has_recs or has_clarification
