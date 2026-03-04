"""
Personalization engine: records interactions and reranks results by user preference.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from schemas.user import Interaction, UserProfile

_profiles: Dict[str, UserProfile] = {}
_interactions: Dict[str, List[Interaction]] = defaultdict(list)

ACTION_WEIGHTS = {"view": 1.0, "click": 2.0, "add_to_cart": 3.0, "purchase": 5.0}


def _normalize(scores: Dict[str, float]) -> Dict[str, float]:
    total = sum(scores.values())
    if total == 0:
        return {}
    return {k: v / total for k, v in scores.items()}


async def record_interaction(
    user_id: str,
    product: Dict[str, Any],
    action: str,
    query_context: str,
    session_id: str = "",
) -> None:
    interaction = Interaction(
        timestamp=datetime.now(tz=timezone.utc),
        product_id=product["id"],
        action=action,  # type: ignore[arg-type]
        query_context=query_context,
        session_id=session_id,
    )
    _interactions[user_id].append(interaction)
    asyncio.create_task(_update_profile(user_id, product, interaction))


async def _update_profile(
    user_id: str,
    product: Dict[str, Any],
    interaction: Interaction,
) -> None:
    weight = ACTION_WEIGHTS.get(interaction.action, 1.0)
    profile = _profiles.get(user_id) or UserProfile(
        user_id=user_id,
        created_at=datetime.now(tz=timezone.utc),
        last_active=datetime.now(tz=timezone.utc),
    )

    cat_scores: Dict[str, float] = defaultdict(float, profile.preferred_categories)
    color_scores: Dict[str, float] = defaultdict(float, profile.preferred_colors)
    brand_scores: Dict[str, float] = defaultdict(float, profile.preferred_brands)

    cat_scores[product.get("category", "")] += weight
    for color in product.get("colors", []):
        color_scores[color] += weight
    brand_scores[product.get("brand", "")] += weight

    profile = UserProfile(
        user_id=user_id,
        created_at=profile.created_at,
        last_active=datetime.now(tz=timezone.utc),
        interaction_history=_interactions[user_id],
        preferred_categories=_normalize(dict(cat_scores)),
        preferred_colors=_normalize(dict(color_scores)),
        preferred_brands=_normalize(dict(brand_scores)),
        total_searches=profile.total_searches,
        total_purchases=profile.total_purchases
        + (1 if interaction.action == "purchase" else 0),
    )
    _profiles[user_id] = profile


async def personalize_results(
    user_id: Optional[str],
    products: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Rerank products by combining base relevance with user preferences (30/70 split)."""
    if not user_id:
        return products
    profile = _profiles.get(user_id)
    if not profile:
        return products

    for product in products:
        pref_score = 0.0
        pref_score += profile.preferred_categories.get(product.get("category", ""), 0) * 0.3
        for color in product.get("colors", []):
            pref_score += profile.preferred_colors.get(color, 0) * 0.3
        pref_score += profile.preferred_brands.get(product.get("brand", ""), 0) * 0.2

        base = product.get("_rrf_score", product.get("_similarity_score", 0.5))
        product["_personalized_score"] = base * 0.7 + pref_score * 0.3

    return sorted(products, key=lambda p: p.get("_personalized_score", 0), reverse=True)


def get_profile(user_id: str) -> Optional[UserProfile]:
    return _profiles.get(user_id)
