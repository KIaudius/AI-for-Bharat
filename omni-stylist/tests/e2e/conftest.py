"""
E2E test configuration.

The E2E tests require BOTH the FastAPI backend and the Streamlit UI
to be running locally before execution:

    # Terminal 1 — API backend
    cd omni-stylist
    LLM_PROVIDER=mock EMBEDDING_PROVIDER=mock uvicorn api.main:app --port 8000

    # Terminal 2 — Streamlit UI
    cd omni-stylist
    API_BASE_URL=http://localhost:8000 streamlit run ui/app.py --server.port 8501

    # Terminal 3 — Run E2E tests
    pytest tests/e2e/ -v

Environment variables:
    STREAMLIT_URL   base URL of Streamlit app  (default: http://localhost:8501)
    API_URL         base URL of FastAPI backend (default: http://localhost:8000)
"""
from __future__ import annotations

import os

import pytest

STREAMLIT_URL = os.getenv("STREAMLIT_URL", "http://localhost:8501")
API_URL = os.getenv("API_URL", "http://localhost:8000")
