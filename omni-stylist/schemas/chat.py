from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel

from schemas.recommendation import ProductRecommendation


class ChatRequest(BaseModel):
    session_id: str
    message: str
    image: Optional[str] = None
    user_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    response_type: Literal["products", "clarification", "message"]
    message: str
    products: Optional[List[ProductRecommendation]] = None
    clarification_question: Optional[str] = None
    context: Dict[str, Any] = {}
