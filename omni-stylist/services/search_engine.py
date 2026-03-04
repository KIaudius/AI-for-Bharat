"""
In-memory search engine using cosine similarity over the sample product catalog.
Implements dense search, sparse keyword search, and RRF hybrid fusion.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from services.embedding import TEXT_DIM, _l2_normalize, _mock_text_embedding

_CATALOG_PATH = Path(__file__).parent.parent / "data" / "sample_products.json"

# Singleton product store
_products: List[Dict[str, Any]] = []
_embeddings: Optional[np.ndarray] = None  # (N, TEXT_DIM) float32


def _load_products() -> None:
    global _products, _embeddings
    if _products:
        return

    with open(_CATALOG_PATH) as f:
        _products = json.load(f)

    # Pre-compute text embeddings for each product
    vecs = []
    for p in _products:
        text = f"{p['name']} {p['description']} {' '.join(p['style_tags'])} {' '.join(p['colors'])}"
        vecs.append(_mock_text_embedding(text))
    _embeddings = np.stack(vecs, axis=0)  # (N, TEXT_DIM)


def get_all_products() -> List[Dict[str, Any]]:
    _load_products()
    return _products


def _cosine_similarity(query: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Compute cosine similarities between query vector and all rows in matrix."""
    # Both should already be L2-normalized
    return matrix @ query  # (N,)


def _bm25_scores(query_text: str, top_k: int = 50) -> List[tuple[int, float]]:
    """Simplified BM25-like sparse keyword scoring."""
    _load_products()
    tokens = set(re.findall(r"[a-z]+", query_text.lower()))
    if not tokens:
        return []

    scores: List[tuple[int, float]] = []
    for idx, product in enumerate(_products):
        searchable = (
            f"{product['name']} {product['description']} "
            f"{' '.join(product['style_tags'])} {product['category']} "
            f"{' '.join(product['colors'])} {' '.join(product['occasions'])}"
        ).lower()
        product_tokens = re.findall(r"[a-z]+", searchable)
        matches = sum(1 for t in tokens if t in searchable)
        if matches > 0:
            score = matches / (len(product_tokens) + 1e-6) * 10
            scores.append((idx, score))

    scores.sort(key=lambda x: -x[1])
    return scores[:top_k]


async def dense_search(
    embedding: np.ndarray,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Semantic search using cosine similarity."""
    _load_products()
    assert _embeddings is not None

    # Ensure query is the right dimension
    if embedding.shape[0] != TEXT_DIM:
        padded = np.zeros(TEXT_DIM, dtype=np.float32)
        padded[: min(embedding.shape[0], TEXT_DIM)] = embedding[: TEXT_DIM]
        embedding = _l2_normalize(padded)

    sims = _cosine_similarity(embedding, _embeddings)
    top_indices = np.argsort(sims)[::-1][:limit]

    results = []
    for rank, idx in enumerate(top_indices):
        product = dict(_products[idx])
        product["_similarity_score"] = float(sims[idx])
        product["_dense_rank"] = rank + 1
        results.append(product)
    return results


async def sparse_search(
    query_text: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Keyword-based sparse search using BM25-like scoring."""
    _load_products()
    scored = _bm25_scores(query_text, top_k=limit)
    results = []
    for rank, (idx, score) in enumerate(scored):
        product = dict(_products[idx])
        product["_bm25_score"] = score
        product["_sparse_rank"] = rank + 1
        results.append(product)
    return results


async def hybrid_search(
    embedding: np.ndarray,
    query_text: str,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Combine dense and sparse results using Reciprocal Rank Fusion (RRF)."""
    dense = await dense_search(embedding, limit=50)
    sparse = await sparse_search(query_text, limit=50)

    # Build RRF score map: product_id -> sum(1 / (60 + rank))
    rrf: Dict[str, float] = {}
    id_to_product: Dict[str, Dict[str, Any]] = {}

    for rank, product in enumerate(dense, start=1):
        pid = product["id"]
        rrf[pid] = rrf.get(pid, 0.0) + 1.0 / (60.0 + rank)
        id_to_product[pid] = product

    for rank, product in enumerate(sparse, start=1):
        pid = product["id"]
        rrf[pid] = rrf.get(pid, 0.0) + 1.0 / (60.0 + rank)
        if pid not in id_to_product:
            id_to_product[pid] = product

    sorted_pids = sorted(rrf.keys(), key=lambda p: -rrf[p])[:limit]
    results = []
    for pid in sorted_pids:
        product = dict(id_to_product[pid])
        product["_rrf_score"] = rrf[pid]
        product.setdefault("_similarity_score", 0.5)
        results.append(product)

    return results
