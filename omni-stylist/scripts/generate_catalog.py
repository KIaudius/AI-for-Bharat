"""
Catalog generation script.
Generates a synthetic product catalog using an LLM.
Usage: python scripts/generate_catalog.py --count 200 --output data/products.json
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from schemas.product import Category, Season

BRANDS = [
    "SunBloom", "WinterLux", "UrbanEdge", "SoleStory", "LuxeWrap",
    "NorthWave", "EveningGlam", "CoastalChic", "DenimCo", "GlimmerCo",
    "ActiveCore", "NaturalThread", "OfficeMuse", "MotoLux", "CarryLux",
    "StreetStep", "CozyKnit", "NightGlam", "SunShade", "ClassicCoat",
]

CATEGORY_TEMPLATES: dict[str, dict] = {
    Category.DRESS: {
        "style_tags": ["floral", "maxi", "midi", "mini", "wrap", "slip", "shirt-dress", "bodycon", "off-shoulder"],
        "occasions": ["casual", "wedding", "formal", "party", "beach", "work"],
        "seasons": [Season.SUMMER, Season.SPRING, Season.ALL_SEASON],
        "price_range": (30, 200),
    },
    Category.JACKET: {
        "style_tags": ["blazer", "bomber", "trench", "puffer", "moto", "denim", "quilted"],
        "occasions": ["casual", "work", "outdoor", "formal"],
        "seasons": [Season.FALL, Season.WINTER, Season.SPRING],
        "price_range": (50, 350),
    },
    Category.PANTS: {
        "style_tags": ["slim-fit", "wide-leg", "straight", "cropped", "cargo", "jogger", "flare"],
        "occasions": ["casual", "work", "formal", "athletic"],
        "seasons": [Season.ALL_SEASON, Season.FALL, Season.SPRING],
        "price_range": (40, 150),
    },
    Category.SHOES: {
        "style_tags": ["sneaker", "boot", "sandal", "loafer", "mule", "heel", "platform"],
        "occasions": ["casual", "work", "formal", "athletic"],
        "seasons": [Season.ALL_SEASON, Season.SUMMER, Season.FALL],
        "price_range": (40, 300),
    },
    Category.ACCESSORIES: {
        "style_tags": ["minimal", "statement", "classic", "bold", "delicate"],
        "occasions": ["casual", "work", "formal", "party"],
        "seasons": [Season.ALL_SEASON],
        "price_range": (15, 200),
    },
}

VALID_COLORS = [
    "red", "blue", "green", "black", "white", "brown",
    "gray", "yellow", "orange", "purple", "pink", "navy",
    "beige", "gold", "silver", "teal", "coral", "cream",
]


def _random_product(index: int) -> dict:
    """Generate a single random product dict (no LLM, pure synthetic)."""
    category = random.choice(list(Category))
    tmpl = CATEGORY_TEMPLATES[category]
    price_lo, price_hi = tmpl["price_range"]
    price = round(random.uniform(price_lo, price_hi), 2)
    season = random.choice(tmpl["seasons"])
    colors = random.sample(VALID_COLORS, random.randint(1, 3))
    style_tags = random.sample(tmpl["style_tags"], min(2, len(tmpl["style_tags"])))
    occasions = random.sample(tmpl["occasions"], random.randint(1, 3))
    brand = random.choice(BRANDS)

    return {
        "id": f"PROD-{index:05d}",
        "name": f"{style_tags[0].title()} {category.value.title()} {brand} Edition",
        "category": category.value,
        "price": price,
        "currency": "USD",
        "colors": colors,
        "materials": ["cotton"],
        "occasions": occasions,
        "season": season.value,
        "style_tags": style_tags,
        "description": (
            f"A {style_tags[0]} {category.value} from {brand}. "
            f"Perfect for {occasions[0]} occasions in {season.value} weather. "
            f"Crafted with quality materials for lasting style and comfort. "
            f"Available in {', '.join(colors)}."
        ),
        "image_url": f"https://picsum.photos/seed/{index}/400/500",
        "stock_count": random.randint(0, 150),
        "brand": brand,
    }


def generate_catalog(count: int, start_index: int = 51) -> list[dict]:
    """Generate `count` products starting from start_index."""
    return [_random_product(i) for i in range(start_index, start_index + count)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic product catalog")
    parser.add_argument("--count", type=int, default=200, help="Number of products to generate")
    parser.add_argument(
        "--output",
        type=str,
        default="data/products_generated.json",
        help="Output JSON file path",
    )
    parser.add_argument(
        "--merge-with-sample",
        action="store_true",
        help="Prepend the 50-item sample catalog before generated products",
    )
    args = parser.parse_args()

    products = generate_catalog(args.count)

    if args.merge_with_sample:
        sample_path = Path(__file__).parent.parent / "data" / "sample_products.json"
        if sample_path.exists():
            with open(sample_path) as f:
                sample = json.load(f)
            products = sample + products

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(products, f, indent=2, default=str)

    print(f"Generated {len(products)} products -> {out_path}")


if __name__ == "__main__":
    main()
