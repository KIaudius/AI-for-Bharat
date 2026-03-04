from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field


class Interaction(BaseModel):
    timestamp: datetime
    product_id: str
    action: Literal["view", "click", "purchase", "add_to_cart"]
    query_context: str
    session_id: str


class UserProfile(BaseModel):
    user_id: str
    created_at: datetime
    last_active: datetime

    interaction_history: List[Interaction] = []

    preferred_categories: Dict[str, float] = {}
    preferred_colors: Dict[str, float] = {}
    preferred_brands: Dict[str, float] = {}
    preferred_price_range: Optional[Tuple[float, float]] = None

    style_embedding: Optional[List[float]] = None

    total_searches: int = 0
    total_purchases: int = 0
    conversion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
