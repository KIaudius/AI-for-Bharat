"""
Search Handler Lambda.

Receives API Gateway event, runs vector similarity search against OpenSearch,
applies constraint filtering, and returns ranked recommendations.
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any, Dict, List, Optional

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

OPENSEARCH_ENDPOINT = os.environ.get("OPENSEARCH_ENDPOINT", "")
BEDROCK_EMBEDDING_MODEL_ID = os.environ.get(
    "BEDROCK_EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0"
)
REGION = os.environ.get("AWS_REGION_NAME", "us-east-1")

_bedrock_client = None


def _get_bedrock():
    global _bedrock_client
    if _bedrock_client is None:
        _bedrock_client = boto3.client("bedrock-runtime", region_name=REGION)
    return _bedrock_client


def generate_embedding(text: str) -> List[float]:
    """Generate text embedding using Bedrock Titan."""
    bedrock = _get_bedrock()
    body = json.dumps({"inputText": text})
    response = bedrock.invoke_model(modelId=BEDROCK_EMBEDDING_MODEL_ID, body=body)
    data = json.loads(response["body"].read())
    return data["embedding"]


def opensearch_knn_search(
    embedding: List[float],
    budget_max: float | None = None,
    category: str | None = None,
    k: int = 20,
) -> List[Dict[str, Any]]:
    """Execute k-NN search against OpenSearch."""
    import urllib.request
    import urllib.parse

    query: Dict[str, Any] = {
        "size": k,
        "query": {
            "knn": {
                "text_embedding": {
                    "vector": embedding,
                    "k": k,
                }
            }
        },
    }

    # Apply pre-filter for budget and category
    filters = []
    if budget_max is not None:
        filters.append({"range": {"price": {"lte": budget_max}}})
    if category:
        filters.append({"term": {"category": category}})
    if filters:
        query["query"] = {
            "bool": {
                "must": [{"knn": {"text_embedding": {"vector": embedding, "k": k}}}],
                "filter": filters,
            }
        }

    url = f"https://{OPENSEARCH_ENDPOINT}/products/_search"
    data = json.dumps(query).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")

    with urllib.request.urlopen(req, timeout=10) as resp:
        result = json.loads(resp.read())

    hits = result.get("hits", {}).get("hits", [])
    return [
        {**hit["_source"], "_score": hit["_score"]}
        for hit in hits
    ]


def handler(event: dict, context) -> dict:
    """API Gateway Lambda handler for product search."""
    logger.info("Search handler invoked")

    try:
        body = json.loads(event.get("body") or "{}")
        text_query = body.get("text_query", "")
        filters = body.get("filters") or {}
        budget_max = filters.get("max_price")
        category = filters.get("category")
        limit = min(int(body.get("limit", 5)), 20)

        if not text_query:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "text_query required"}),
            }

        embedding = generate_embedding(text_query)
        results = opensearch_knn_search(embedding, budget_max, category, k=50)

        # Apply stock filter
        in_stock = [r for r in results if r.get("stock_count", 0) > 0]

        # Format response
        recommendations = [
            {
                "product_id": r.get("id", ""),
                "name": r.get("name", ""),
                "price": r.get("price", 0),
                "currency": "USD",
                "image_url": r.get("image_url", ""),
                "stock_count": r.get("stock_count", 0),
                "relevance_score": min(1.0, max(0.0, float(r.get("_score", 0)) / 2)),
                "reasoning": {
                    "why_recommended": [f"Matches your search: {text_query}"],
                    "tradeoffs": [],
                    "similarity_score": min(1.0, max(0.0, float(r.get("_score", 0)) / 2)),
                    "constraint_satisfaction": {
                        "budget": budget_max is None or r.get("price", 0) <= budget_max,
                        "in_stock": r.get("stock_count", 0) > 0,
                    },
                },
            }
            for r in in_stock[:limit]
        ]

        response_body = {
            "query_id": str(uuid.uuid4()),
            "results": recommendations,
            "total_found": len(in_stock),
            "response_time_ms": 0,
            "cached": False,
        }

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(response_body),
        }

    except Exception as exc:
        logger.error("Search handler error: %s", exc, exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(exc)}),
        }
