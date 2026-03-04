from __future__ import annotations

from datetime import datetime
from typing import Dict, List

from pydantic import BaseModel, Field


class InventoryCheckRequest(BaseModel):
    product_ids: List[str] = Field(min_length=1, max_length=100)


class InventoryCheckResponse(BaseModel):
    inventory: Dict[str, int]
    timestamp: datetime
