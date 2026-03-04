from __future__ import annotations

import base64
import time
import uuid
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request

from agent.graph import agent
from agent.state import default_state
from schemas.recommendation import ProductRecommendation, ReasoningChain
from schemas.search import SearchRequest, SearchResponse

router = APIRouter()


def _decode_base64_image(b64: str) -> bytes:
    try:
        return base64.b64decode(b64)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid base64 image: {exc}") from exc


def _to_recommendation(raw: Dict[str, Any]) -> ProductRecommendation:
    """Convert raw agent output dict to a typed ProductRecommendation."""
    reasoning_raw = raw.get("reasoning", {})
    reasoning = ReasoningChain(
        why_recommended=reasoning_raw.get("why_recommended", ["Matches your query"]),
        tradeoffs=reasoning_raw.get("tradeoffs", []),
        similarity_score=float(reasoning_raw.get("similarity_score", raw.get("relevance_score", 0.5))),
        constraint_satisfaction=reasoning_raw.get("constraint_satisfaction", {}),
    )
    return ProductRecommendation(
        product_id=raw["product_id"],
        name=raw["name"],
        price=raw["price"],
        currency=raw.get("currency", "USD"),
        image_url=raw.get("image_url", ""),
        stock_count=int(raw.get("stock_count", 0)),
        relevance_score=float(raw.get("relevance_score", 0.5)),
        reasoning=reasoning,
    )


@router.post("/search", response_model=SearchResponse)
async def search_products(request: SearchRequest) -> SearchResponse:
    """Search for products using text and/or image input."""
    start = time.time()

    image_data = _decode_base64_image(request.image_base64) if request.image_base64 else None

    filters = request.filters
    state = default_state(
        user_query=request.text_query or "",
        image_data=image_data,
        session_id=str(uuid.uuid4()),
        budget_max=filters.max_price if filters else None,
        budget_min=filters.min_price if filters else None,
        category=filters.category if filters else None,
        colors=filters.colors if filters else None,
    )

    try:
        result = await agent.ainvoke(state)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}") from exc

    raw_recs = (result.get("final_recommendations") or [])
    limit = request.limit
    recommendations = [_to_recommendation(r) for r in raw_recs[:limit]]

    return SearchResponse(
        query_id=str(uuid.uuid4()),
        results=recommendations,
        total_found=len(result.get("filtered_products") or []),
        response_time_ms=int((time.time() - start) * 1000),
    )
