"""
LangGraph workflow for the Omni-Stylist shopping agent.

Graph structure:
  intent ──(clarification needed?)──► clarify ──► END
     │
     └──► search ──► filter ──(< 3 results?)──► alternatives ──► END
                        │
                        └──► rank ──► END
"""
from __future__ import annotations

from typing import Any

from langgraph.graph import END, StateGraph

from agent.nodes import (
    alternatives_node,
    clarification_node,
    filter_node,
    intent_extraction_node,
    ranking_node,
    search_node,
)
from agent.state import ShoppingState


# ── Routing functions ────────────────────────────────────────────────────────

def route_after_intent(state: ShoppingState) -> str:
    if state.get("clarification_needed"):
        return "clarify"
    return "search"


def route_after_filter(state: ShoppingState) -> str:
    filtered = state.get("filtered_products") or []
    if len(filtered) >= 3:
        return "rank"
    return "alternatives"


# ── Graph construction ───────────────────────────────────────────────────────

def build_graph() -> Any:
    """Build and compile the LangGraph shopping agent workflow."""
    workflow = StateGraph(ShoppingState)

    workflow.add_node("intent", intent_extraction_node)
    workflow.add_node("clarify", clarification_node)
    workflow.add_node("search", search_node)
    workflow.add_node("filter", filter_node)
    workflow.add_node("rank", ranking_node)
    workflow.add_node("alternatives", alternatives_node)

    workflow.set_entry_point("intent")

    workflow.add_conditional_edges(
        "intent",
        route_after_intent,
        {"clarify": "clarify", "search": "search"},
    )

    workflow.add_edge("search", "filter")

    workflow.add_conditional_edges(
        "filter",
        route_after_filter,
        {"rank": "rank", "alternatives": "alternatives"},
    )

    workflow.add_edge("rank", END)
    workflow.add_edge("alternatives", END)
    workflow.add_edge("clarify", END)

    return workflow.compile()


# Compiled agent singleton — imported by API and tests
agent = build_graph()
