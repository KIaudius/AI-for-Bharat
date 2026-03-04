from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List

from pydantic import BaseModel, ConfigDict, Field, field_validator


VALID_COLORS = {
    "red", "blue", "green", "black", "white", "brown",
    "gray", "yellow", "orange", "purple", "pink", "navy",
    "beige", "cream", "gold", "silver", "teal", "coral",
}


class Category(str, Enum):
    DRESS = "dress"
    JACKET = "jacket"
    PANTS = "pants"
    SHOES = "shoes"
    ACCESSORIES = "accessories"


class Season(str, Enum):
    SPRING = "spring"
    SUMMER = "summer"
    FALL = "fall"
    WINTER = "winter"
    ALL_SEASON = "all-season"


class Product(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str = Field(pattern=r"^PROD-\d{5}$")
    name: str = Field(min_length=10, max_length=100)
    category: Category
    price: float = Field(ge=10.0, le=500.0)
    currency: str = "USD"

    colors: List[str] = Field(min_length=1, max_length=5)
    materials: List[str] = Field(min_length=1)
    occasions: List[str] = []
    season: Season
    style_tags: List[str] = Field(min_length=2)

    description: str = Field(min_length=50, max_length=500)
    image_url: str
    stock_count: int = Field(ge=0, le=200)
    brand: str = Field(min_length=3, max_length=50)

    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    @field_validator("price")
    @classmethod
    def price_must_be_realistic(cls, v: float) -> float:
        return round(v, 2)

    @field_validator("colors")
    @classmethod
    def colors_must_be_valid(cls, v: List[str]) -> List[str]:
        normalized = [c.lower() for c in v]
        for color in normalized:
            if color not in VALID_COLORS:
                raise ValueError(f"Invalid color: {color!r}. Valid: {sorted(VALID_COLORS)}")
        return normalized
