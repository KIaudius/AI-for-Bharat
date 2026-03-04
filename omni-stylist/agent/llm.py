"""LLM provider factory with mock, openai, and bedrock backends."""
from __future__ import annotations

import os
from typing import Any


def get_llm() -> Any:
    """Return the configured LangChain chat model."""
    provider = os.getenv("LLM_PROVIDER", "mock").lower()

    if provider == "openai":
        from langchain_openai import ChatOpenAI  # type: ignore[import-untyped]

        api_key = os.getenv("OPENAI_API_KEY", "")
        return ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.1,
            api_key=api_key,  # type: ignore[arg-type]
        )

    if provider == "bedrock":
        from langchain_aws import ChatBedrock  # type: ignore[import-untyped]

        return ChatBedrock(  # type: ignore[call-arg]
            model_id=os.getenv(
                "BEDROCK_MODEL_ID",
                "anthropic.claude-3-sonnet-20240229-v1:0",
            ),
            region_name=os.getenv("AWS_REGION", "us-east-1"),
            model_kwargs={"temperature": 0.1, "max_tokens": 2048},
        )

    # Default: mock LLM that returns deterministic canned responses
    from langchain_core.language_models.fake_chat_models import FakeChatModel

    return FakeChatModel(responses=["{}"])  # type: ignore[call-arg]
