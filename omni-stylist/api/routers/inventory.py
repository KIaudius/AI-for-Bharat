from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from schemas.inventory import InventoryCheckRequest, InventoryCheckResponse
from services.inventory import get_inventory_service

router = APIRouter()


@router.post("/inventory/check", response_model=InventoryCheckResponse)
async def check_inventory(request: InventoryCheckRequest) -> InventoryCheckResponse:
    """Check real-time stock availability for a list of product IDs."""
    svc = get_inventory_service()
    inventory = await svc.check_inventory(request.product_ids)
    return InventoryCheckResponse(
        inventory=inventory,
        timestamp=datetime.now(tz=timezone.utc),
    )
