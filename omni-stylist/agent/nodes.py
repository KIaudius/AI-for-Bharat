"""
LangGraph node implementations for the Omni-Stylist shopping agent.

Nodes:
  1. intent_extraction_node  – parse user query into structured intent
  2. clarification_node      – ask a follow-up question when intent is unclear
  3. search_node             – run multimodal hybrid vector search
  4. filter_node             – apply hard constraints + inventory check
  5. ranking_node            – LLM reranking + reasoning generation
  6. alternatives_node       – suggest alternatives when results are sparse
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, cast

from langchain_core.messages import HumanMessage

from agent.llm import get_llm
from agent.prompts import (
    ALTERNATIVES_SYSTEM,
    ALTERNATIVES_USER,
    CLARIFICATION_SYSTEM,
    CLARIFICATION_USER,
    INTENT_EXTRACTION_SYSTEM,
    INTENT_EXTRACTION_USER,
    RANKING_SYSTEM,
    RANKING_USER,
)
from agent.state import ShoppingState
from services.embedding import encode_multimodal, encode_text
from services.inventory import get_inventory_service
from services.search_engine import hybrid_search

_llm: Any = None


def _get_llm() -> Any:
    global _llm
    if _llm is None:
        _llm = get_llm()
    return _llm


def _invoke_llm(system: str, user: str) -> str:
    """Invoke the LLM with system + user messages and return the text response."""
    from langchain_core.messages import SystemMessage

    llm = _get_llm()
    messages = [SystemMessage(content=system), HumanMessage(content=user)]
    response = llm.invoke(messages)
    return str(response.content) if hasattr(response, "content") else str(response)


def _safe_json(text: str) -> Any:
    """Extract and parse JSON from LLM response, tolerating markdown code fences."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"[\[{].*[\]}]", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    return {}


def _clamp_score(v: float) -> float:
    """Clamp a similarity/relevance score to [0, 1]."""
    return max(0.0, min(1.0, v))


def _merge(state: ShoppingState, updates: Dict[str, Any]) -> ShoppingState:
    """Merge updates into state and return a typed ShoppingState."""
    merged: Dict[str, Any] = {**state, **updates}
    return cast(ShoppingState, merged)


# ── Node 1: Intent Extraction ────────────────────────────────────────────────

def intent_extraction_node(state: ShoppingState) -> ShoppingState:
    """Extract structured intent from the user query via LLM."""
    user_query: str = state.get("user_query", "")

    user_msg = INTENT_EXTRACTION_USER.format(user_query=user_query)
    raw = _invoke_llm(INTENT_EXTRACTION_SYSTEM, user_msg)
    intent = _safe_json(raw)

    updates: Dict[str, Any] = {
        "occasion": intent.get("occasion") or state.get("occasion"),
        "season": intent.get("season") or state.get("season"),
        "category": intent.get("category") or state.get("category"),
        "budget_min": intent.get("budget_min") or state.get("budget_min"),
        "budget_max": intent.get("budget_max") or state.get("budget_max"),
        "colors": intent.get("colors") or state.get("colors") or [],
        "materials": intent.get("materials") or state.get("materials") or [],
        "style_preferences": intent.get("style_preferences") or state.get("style_preferences") or [],
        "weather_context": intent.get("weather_context") or state.get("weather_context"),
        "activity": intent.get("activity") or state.get("activity"),
    }

    if updates["budget_max"] is None and user_query:
        updates["clarification_needed"] = True
        updates["step"] = "clarify"
    else:
        updates["clarification_needed"] = False
        updates["step"] = "search"

    return _merge(state, updates)


# ── Node 2: Clarification ────────────────────────────────────────────────────

def clarification_node(state: ShoppingState) -> ShoppingState:
    """Generate a single focused clarifying question."""
    missing: List[str] = []
    if not state.get("budget_max"):
        missing.append("budget")
    if not state.get("category"):
        missing.append("product category")

    user_msg = CLARIFICATION_USER.format(
        user_query=state.get("user_query", ""),
        missing_fields=", ".join(missing) if missing else "more details",
    )
    question = _invoke_llm(CLARIFICATION_SYSTEM, user_msg).strip()

    return _merge(state, {
        "clarification_question": question,
        "step": "done",
    })


# ── Node 3: Search ───────────────────────────────────────────────────────────

async def search_node(state: ShoppingState) -> ShoppingState:
    """Execute multimodal hybrid search."""
    query_text = _build_query_text(state)
    image_data = state.get("image_data")

    if image_data:
        embedding = await encode_multimodal(query_text, image_data)
    else:
        embedding = await encode_text(query_text)

    results = await hybrid_search(embedding, query_text, limit=50)

    return _merge(state, {
        "search_candidates": results,
        "step": "filter",
    })


def _build_query_text(state: ShoppingState) -> str:
    """Construct a rich search query string from intent fields."""
    parts: List[str] = []
    user_query = state.get("user_query", "")
    if user_query:
        parts.append(str(user_query))
    occasion = state.get("occasion")
    if occasion:
        parts.append(f"for {occasion}")
    season = state.get("season")
    if season:
        parts.append(f"{season} season")
    colors = state.get("colors") or []
    if colors:
        parts.append(" ".join(colors))
    category = state.get("category")
    if category:
        parts.append(str(category))
    style_prefs = state.get("style_preferences") or []
    if style_prefs:
        parts.extend(style_prefs)
    return " ".join(parts) if parts else str(user_query)


# ── Node 4: Filter ───────────────────────────────────────────────────────────

async def filter_node(state: ShoppingState) -> ShoppingState:
    """Apply hard constraints and verify inventory."""
    candidates = list(state.get("search_candidates") or [])

    budget_max = state.get("budget_max")
    if budget_max is not None:
        candidates = [p for p in candidates if p.get("price", 0) <= budget_max]

    budget_min = state.get("budget_min")
    if budget_min is not None:
        candidates = [p for p in candidates if p.get("price", 0) >= budget_min]

    category = state.get("category")
    if category:
        cat_lower = str(category).lower()
        candidates = [p for p in candidates if p.get("category", "").lower() == cat_lower]

    colors = state.get("colors") or []
    if colors:
        lower_colors = [c.lower() for c in colors]
        candidates = [
            p for p in candidates
            if any(c in lower_colors for c in p.get("colors", []))
        ]

    if candidates:
        svc = get_inventory_service()
        product_ids = [p["id"] for p in candidates]
        inventory = await svc.check_inventory(product_ids)

        candidates = [p for p in candidates if inventory.get(p["id"], 0) > 0]
        for p in candidates:
            p["stock_count"] = inventory.get(p["id"], 0)

    next_step = "rank" if len(candidates) >= 3 else "alternatives"

    return _merge(state, {
        "filtered_products": candidates,
        "step": next_step,
    })


# ── Node 5: Ranking ──────────────────────────────────────────────────────────

def ranking_node(state: ShoppingState) -> ShoppingState:
    """LLM-powered reranking and reasoning generation."""
    products = (state.get("filtered_products") or [])[:20]

    products_summary = [
        {
            "id": p["id"],
            "name": p["name"],
            "price": p["price"],
            "colors": p.get("colors", []),
            "category": p.get("category", ""),
            "occasions": p.get("occasions", []),
            "season": p.get("season", ""),
            "style_tags": p.get("style_tags", []),
            "stock_count": p.get("stock_count", 0),
            "description": p.get("description", "")[:200],
        }
        for p in products
    ]

    user_msg = RANKING_USER.format(
        user_query=state.get("user_query", ""),
        occasion=state.get("occasion") or "any",
        season=state.get("season") or "any",
        budget_max=state.get("budget_max") or "no limit",
        colors=", ".join(state.get("colors") or []) or "any",
        style_preferences=", ".join(state.get("style_preferences") or []) or "none",
        products_json=json.dumps(products_summary, indent=2),
    )

    raw = _invoke_llm(RANKING_SYSTEM, user_msg)
    ranked = _safe_json(raw)

    if not isinstance(ranked, list):
        ranked = []

    id_to_product = {p["id"]: p for p in products}
    recommendations: List[Dict[str, Any]] = []
    for item in ranked[:5]:
        pid = item.get("product_id", "")
        if pid not in id_to_product:
            continue
        product = id_to_product[pid]
        recommendations.append({
            "product_id": pid,
            "name": product["name"],
            "price": product["price"],
            "currency": product.get("currency", "USD"),
            "image_url": product.get("image_url", ""),
            "stock_count": product.get("stock_count", 0),
            "relevance_score": _clamp_score(float(item.get("similarity_score", 0.8))),
            "reasoning": {
                "why_recommended": item.get("why_recommended", [f"Matches your search for {state.get('user_query', '')}."]),
                "tradeoffs": item.get("tradeoffs", []),
                "similarity_score": _clamp_score(float(item.get("similarity_score", 0.8))),
                "constraint_satisfaction": item.get("constraint_satisfaction", {}),
            },
        })

    if not recommendations:
        recommendations = _fallback_recommendations(products[:5], state)

    return _merge(state, {
        "final_recommendations": recommendations,
        "step": "done",
    })


def _fallback_recommendations(
    products: List[Dict[str, Any]],
    state: ShoppingState,
) -> List[Dict[str, Any]]:
    """Create minimal recommendations when LLM ranking fails."""
    return [
        {
            "product_id": p["id"],
            "name": p["name"],
            "price": p["price"],
            "currency": p.get("currency", "USD"),
            "image_url": p.get("image_url", ""),
            "stock_count": p.get("stock_count", 0),
            "relevance_score": _clamp_score(float(p.get("_rrf_score", 0.5))),
            "reasoning": {
                "why_recommended": [
                    f"Matches your search: {state.get('user_query', '')}",
                    f"Available in {', '.join(p.get('colors', []))}",
                    f"Price ${p['price']} fits your needs",
                ],
                "tradeoffs": [],
                "similarity_score": _clamp_score(float(p.get("_similarity_score", 0.5))),
                "constraint_satisfaction": {
                    "budget": state.get("budget_max") is None or p["price"] <= (state.get("budget_max") or float("inf")),
                    "in_stock": p.get("stock_count", 0) > 0,
                },
            },
        }
        for p in products
    ]


# ── Node 6: Alternatives ─────────────────────────────────────────────────────

def alternatives_node(state: ShoppingState) -> ShoppingState:
    """Suggest alternatives when there are fewer than 3 filtered results."""
    all_candidates = list(state.get("search_candidates") or [])

    relaxed = all_candidates[:10]
    if not relaxed:
        return _merge(state, {
            "final_recommendations": [],
            "clarification_question": (
                "I couldn't find exact matches. Could you broaden your search? "
                "Try adjusting your budget or removing color preferences."
            ),
            "step": "done",
        })

    products_summary = [
        {
            "id": p["id"],
            "name": p["name"],
            "price": p["price"],
            "colors": p.get("colors", []),
            "stock_count": p.get("stock_count", 0),
            "description": p.get("description", "")[:150],
        }
        for p in relaxed
    ]

    user_msg = ALTERNATIVES_USER.format(
        user_query=state.get("user_query", ""),
        budget_max=state.get("budget_max") or "no limit",
        category=state.get("category") or "any",
        colors=", ".join(state.get("colors") or []) or "any",
        products_json=json.dumps(products_summary, indent=2),
    )

    raw = _invoke_llm(ALTERNATIVES_SYSTEM, user_msg)
    alt_list = _safe_json(raw)

    if not isinstance(alt_list, list):
        alt_list = []

    id_to_product = {p["id"]: p for p in relaxed}
    recommendations: List[Dict[str, Any]] = []
    for item in alt_list[:5]:
        pid = item.get("product_id", "")
        if pid not in id_to_product:
            continue
        product = id_to_product[pid]
        recommendations.append({
            "product_id": pid,
            "name": product["name"],
            "price": product["price"],
            "currency": product.get("currency", "USD"),
            "image_url": product.get("image_url", ""),
            "stock_count": product.get("stock_count", 0),
            "relevance_score": _clamp_score(float(item.get("similarity_score", 0.6))),
            "reasoning": {
                "why_recommended": item.get("why_recommended", ["Closest available alternative"]),
                "tradeoffs": item.get("tradeoffs", ["May not match all your original criteria"]),
                "similarity_score": _clamp_score(float(item.get("similarity_score", 0.6))),
                "constraint_satisfaction": item.get("constraint_satisfaction", {}),
            },
        })

    if not recommendations:
        recommendations = _fallback_recommendations(relaxed[:5], state)

    return _merge(state, {
        "final_recommendations": recommendations,
        "step": "done",
    })
