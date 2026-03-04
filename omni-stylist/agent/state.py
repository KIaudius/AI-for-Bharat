from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from langchain_core.messages import BaseMessage
from typing_extensions import TypedDict


class ShoppingState(TypedDict, total=False):
    # ── User inputs ─────────────────────────────────────────────────────────────
    messages: List[BaseMessage]
    user_query: str
    image_data: Optional[bytes]
    session_id: str

    # ── Extracted intent ────────────────────────────────────────────────────────
    occasion: Optional[str]
    season: Optional[str]
    category: Optional[str]
    budget_min: Optional[float]
    budget_max: Optional[float]
    colors: List[str]
    materials: List[str]
    style_preferences: List[str]
    weather_context: Optional[str]
    activity: Optional[str]

    # ── Search results ──────────────────────────────────────────────────────────
    search_candidates: List[Dict[str, Any]]
    filtered_products: List[Dict[str, Any]]
    final_recommendations: List[Dict[str, Any]]

    # ── Agent control ───────────────────────────────────────────────────────────
    clarification_needed: bool
    clarification_question: Optional[str]
    step: Literal["intent", "clarify", "search", "filter", "rank", "alternatives", "done"]
    error: Optional[str]


def default_state(
    user_query: str = "",
    image_data: Optional[bytes] = None,
    session_id: str = "",
    budget_max: Optional[float] = None,
    budget_min: Optional[float] = None,
    category: Optional[str] = None,
    colors: Optional[List[str]] = None,
) -> ShoppingState:
    """Return a ShoppingState with sensible defaults."""
    return ShoppingState(
        messages=[],
        user_query=user_query,
        image_data=image_data,
        session_id=session_id,
        occasion=None,
        season=None,
        category=category,
        budget_min=budget_min,
        budget_max=budget_max,
        colors=colors or [],
        materials=[],
        style_preferences=[],
        weather_context=None,
        activity=None,
        search_candidates=[],
        filtered_products=[],
        final_recommendations=[],
        clarification_needed=False,
        clarification_question=None,
        step="intent",
        error=None,
    )
