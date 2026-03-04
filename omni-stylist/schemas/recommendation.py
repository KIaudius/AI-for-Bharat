from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class ReasoningChain(BaseModel):
    why_recommended: List[str] = Field(min_length=1)
    tradeoffs: List[str] = []
    similarity_score: float = Field(ge=0.0, le=1.0)
    constraint_satisfaction: Dict[str, bool] = {}


class ProductRecommendation(BaseModel):
    product_id: str
    name: str
    price: float
    currency: str = "USD"
    image_url: str
    stock_count: int
    relevance_score: float = Field(ge=0.0, le=1.0)
    reasoning: ReasoningChain

    personalized_score: Optional[float] = None
    user_affinity: Optional[float] = None
