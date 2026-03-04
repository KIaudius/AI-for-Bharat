from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SearchIntent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    occasion: Optional[str] = None
    season: Optional[str] = None
    category: Optional[str] = None
    budget_min: Optional[float] = Field(None, ge=0)
    budget_max: Optional[float] = Field(None, ge=0)
    colors: List[str] = []
    materials: List[str] = []
    style_preferences: List[str] = []
    weather_context: Optional[str] = None
    activity: Optional[str] = None

    @model_validator(mode="after")
    def budget_max_must_exceed_min(self) -> "SearchIntent":
        if (
            self.budget_max is not None
            and self.budget_min is not None
            and self.budget_max < self.budget_min
        ):
            raise ValueError("budget_max must be >= budget_min")
        return self


class SearchFilters(BaseModel):
    category: Optional[str] = None
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    colors: Optional[List[str]] = None
    materials: Optional[List[str]] = None
    occasions: Optional[List[str]] = None
    in_stock_only: bool = True


class SearchRequest(BaseModel):
    text_query: Optional[str] = Field(None, min_length=1, max_length=500)
    image_base64: Optional[str] = None
    filters: Optional[SearchFilters] = None
    limit: int = Field(default=5, ge=1, le=20)
    user_id: Optional[str] = None

    @model_validator(mode="after")
    def at_least_one_input(self) -> "SearchRequest":
        if not self.text_query and not self.image_base64:
            raise ValueError("Must provide text_query or image_base64")
        return self


class SearchResponse(BaseModel):
    query_id: str
    results: List[Any]
    total_found: int
    response_time_ms: int
    cached: bool = False


class ErrorResponse(BaseModel):
    error: str
    detail: str
    timestamp: datetime
    request_id: str
