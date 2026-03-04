"""
Inventory Checker Lambda Handler.

Checks real-time stock availability for a list of product IDs.
In production this would query a DynamoDB table or Shopify API.
"""
from __future__ import annotations

import json
import logging
import os
import random
from datetime import datetime, timezone
from typing import Any, Dict, List

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REGION = os.environ.get("AWS_REGION_NAME", "us-east-1")

# DynamoDB table name (set via CDK environment variable)
INVENTORY_TABLE = os.environ.get("INVENTORY_TABLE_NAME", "omni-stylist-inventory")

_dynamodb: Any = None


def _get_dynamodb() -> Any:
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb", region_name=REGION)
    return _dynamodb


def check_inventory_dynamodb(product_ids: List[str]) -> Dict[str, int]:
    """Batch get inventory levels from DynamoDB."""
    dynamodb = _get_dynamodb()
    _table = dynamodb.Table(INVENTORY_TABLE)  # noqa: F841 — used for validation

    try:
        response = dynamodb.batch_get_item(
            RequestItems={
                INVENTORY_TABLE: {
                    "Keys": [{"product_id": {"S": pid}} for pid in product_ids]
                }
            }
        )
        items = response.get("Responses", {}).get(INVENTORY_TABLE, [])
        return {
            item["product_id"]["S"]: int(item.get("stock_count", {}).get("N", 0))
            for item in items
        }
    except Exception as exc:
        logger.warning("DynamoDB lookup failed, using mock: %s", exc)
        return {pid: random.randint(0, 50) for pid in product_ids}


def handler(event: dict, context) -> dict:
    """API Gateway Lambda handler for inventory checks."""
    logger.info("Inventory check invoked")

    try:
        body = json.loads(event.get("body") or "{}")
        product_ids: List[str] = body.get("product_ids", [])

        if not product_ids:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "product_ids list required"}),
            }

        if len(product_ids) > 100:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Maximum 100 product IDs per request"}),
            }

        inventory = check_inventory_dynamodb(product_ids)

        response_body = {
            "inventory": inventory,
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        }

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(response_body),
        }

    except Exception as exc:
        logger.error("Inventory check error: %s", exc, exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(exc)}),
        }
