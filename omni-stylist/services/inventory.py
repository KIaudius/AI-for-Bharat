"""
Inventory service with mock and production (Shopify) implementations.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List


class MockInventoryService:
    """Mock inventory service for demo and local development.

    Initializes from product catalog with 80% of products in-stock.
    """

    def __init__(self) -> None:
        self._db: Dict[str, int] = {}
        self._initialized = False

    def initialize(self, products: List[Dict[str, Any]]) -> None:
        """Populate inventory from product list. Respects existing stock_count."""
        for product in products:
            pid = product["id"]
            if pid not in self._db:
                existing = product.get("stock_count", -1)
                if existing >= 0:
                    self._db[pid] = existing
                elif random.random() < 0.8:
                    self._db[pid] = random.randint(1, 100)
                else:
                    self._db[pid] = 0
        self._initialized = True

    async def check_inventory(self, product_ids: List[str]) -> Dict[str, int]:
        """Return stock counts for the given product IDs."""
        if not self._initialized:
            return {pid: random.randint(0, 50) for pid in product_ids}
        return {pid: self._db.get(pid, 0) for pid in product_ids}

    async def reserve_stock(self, product_id: str, quantity: int = 1) -> bool:
        """Atomically reserve stock. Returns True on success."""
        current = self._db.get(product_id, 0)
        if current >= quantity:
            self._db[product_id] = current - quantity
            return True
        return False

    async def update_stock(self, product_id: str, quantity: int) -> None:
        """Directly set stock count (admin operation)."""
        self._db[product_id] = max(0, quantity)

    def get_all_inventory(self) -> Dict[str, int]:
        return dict(self._db)


# Global singleton used across the application
_inventory_service: MockInventoryService = MockInventoryService()


def get_inventory_service() -> MockInventoryService:
    return _inventory_service
