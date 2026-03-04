"""
Intent Extraction Lambda Handler.

Receives an API Gateway event, extracts shopping intent using AWS Bedrock,
and returns structured JSON intent.
"""
from __future__ import annotations

import json
import logging
import os

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

BEDROCK_MODEL_ID = os.environ.get(
    "BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0"
)
REGION = os.environ.get("AWS_REGION_NAME", "us-east-1")

_bedrock_client = None


def _get_bedrock():
    global _bedrock_client
    if _bedrock_client is None:
        _bedrock_client = boto3.client("bedrock-runtime", region_name=REGION)
    return _bedrock_client


INTENT_PROMPT = """\
Extract shopping intent from the user query and return JSON only.
Fields: occasion, season, category, budget_min, budget_max, colors, materials,
style_preferences, weather_context, activity.
Use null for unknown fields. Return only valid JSON.

User query: {query}"""


def extract_intent(query: str) -> dict:
    bedrock = _get_bedrock()
    body = json.dumps(
        {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 512,
            "temperature": 0.1,
            "messages": [
                {"role": "user", "content": INTENT_PROMPT.format(query=query)}
            ],
        }
    )
    response = bedrock.invoke_model(modelId=BEDROCK_MODEL_ID, body=body)
    result = json.loads(response["body"].read())
    text = result["content"][0]["text"]
    return json.loads(text)


def handler(event: dict, context) -> dict:
    """API Gateway Lambda handler for intent extraction."""
    logger.info("Intent extraction invoked: %s", json.dumps(event)[:500])

    try:
        body = json.loads(event.get("body") or "{}")
        query = body.get("text_query", "")
        if not query:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "text_query is required"}),
            }

        intent = extract_intent(query)
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(intent),
        }
    except Exception as exc:
        logger.error("Intent extraction error: %s", exc, exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(exc)}),
        }
