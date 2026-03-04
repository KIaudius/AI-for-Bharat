"""
Embedding service with three backend modes:
  mock    – fast random unit vectors for local development (no API calls)
  openai  – OpenAI text-embedding-3-large + CLIP for images
  bedrock – AWS Bedrock Titan Embeddings for text
"""
from __future__ import annotations

import io
import os
from typing import Optional

import numpy as np

PROVIDER = os.getenv("EMBEDDING_PROVIDER", "mock").lower()
TEXT_DIM = 1536
IMAGE_DIM = 512


def _l2_normalize(v: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(v)
    return v / norm if norm > 0 else v


# ── Mock backend ─────────────────────────────────────────────────────────────

def _mock_text_embedding(text: str) -> np.ndarray:
    """Deterministic pseudo-random vector seeded by text content."""
    seed = abs(hash(text)) % (2**31)
    rng = np.random.default_rng(seed)
    return _l2_normalize(rng.standard_normal(TEXT_DIM).astype(np.float32))


def _mock_image_embedding(image_bytes: bytes) -> np.ndarray:
    seed = abs(hash(image_bytes[:64])) % (2**31)
    rng = np.random.default_rng(seed)
    return _l2_normalize(rng.standard_normal(IMAGE_DIM).astype(np.float32))


# ── OpenAI backend ───────────────────────────────────────────────────────────

def _openai_text_embedding(text: str) -> np.ndarray:
    from openai import OpenAI  # type: ignore[import]

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.embeddings.create(
        model="text-embedding-3-large",
        input=text,
        dimensions=TEXT_DIM,
    )
    vec = np.array(response.data[0].embedding, dtype=np.float32)
    return _l2_normalize(vec)


def _clip_image_embedding(image_bytes: bytes) -> np.ndarray:
    """CLIP ViT-L/14 via transformers (if available) else falls back to mock."""
    try:
        from PIL import Image as PILImage  # type: ignore[import]
        from transformers import CLIPModel, CLIPProcessor  # type: ignore[import]
        import torch  # type: ignore[import]

        model = CLIPModel.from_pretrained("openai/clip-vit-large-patch14")
        processor = CLIPProcessor.from_pretrained("openai/clip-vit-large-patch14")
        image = PILImage.open(io.BytesIO(image_bytes)).convert("RGB")
        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            features = model.get_image_features(**inputs)
        vec = features[0].numpy().astype(np.float32)
        return _l2_normalize(vec)
    except ImportError:
        return _mock_image_embedding(image_bytes)


# ── Bedrock backend ──────────────────────────────────────────────────────────

def _bedrock_text_embedding(text: str) -> np.ndarray:
    import json
    import boto3  # type: ignore[import]

    model_id = os.getenv("BEDROCK_EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
    region = os.getenv("AWS_REGION", "us-east-1")
    client = boto3.client("bedrock-runtime", region_name=region)
    body = json.dumps({"inputText": text})
    response = client.invoke_model(modelId=model_id, body=body)
    data = json.loads(response["body"].read())
    vec = np.array(data["embedding"], dtype=np.float32)
    return _l2_normalize(vec)


# ── Public API ───────────────────────────────────────────────────────────────

async def encode_text(text: str) -> np.ndarray:
    """Generate text embedding (1536-dim, L2-normalized)."""
    if PROVIDER == "openai":
        return _openai_text_embedding(text)
    if PROVIDER == "bedrock":
        return _bedrock_text_embedding(text)
    return _mock_text_embedding(text)


async def encode_image(image_bytes: bytes) -> np.ndarray:
    """Generate image embedding (512-dim, L2-normalized) using CLIP."""
    if PROVIDER in ("openai", "bedrock"):
        return _clip_image_embedding(image_bytes)
    return _mock_image_embedding(image_bytes)


async def encode_multimodal(
    text: str,
    image_bytes: bytes,
    text_weight: float = 0.6,
) -> np.ndarray:
    """Combine text and image embeddings with weighted average.

    Both embeddings are projected to the same dimension before averaging
    to produce a combined 1536-dim vector.
    """
    text_emb = await encode_text(text)          # 1536-dim
    image_emb = await encode_image(image_bytes)  # 512-dim

    # Pad image embedding to text dimension
    if image_emb.shape[0] < TEXT_DIM:
        padded = np.zeros(TEXT_DIM, dtype=np.float32)
        padded[: image_emb.shape[0]] = image_emb
        image_emb = _l2_normalize(padded)

    combined = text_weight * text_emb + (1 - text_weight) * image_emb
    return _l2_normalize(combined)
