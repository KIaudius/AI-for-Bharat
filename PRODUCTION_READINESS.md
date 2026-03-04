# Omni-Stylist: Production Readiness Assessment

> **Last updated:** March 4, 2026
> **Status:** Demo / Prototype (Hackathon-ready)

This document provides a complete inventory of what is currently in
demo/prototype state, what works end-to-end, and every step required to
make Omni-Stylist production-ready.

---

## Table of Contents

1. [Current State Summary](#1-current-state-summary)
2. [What Works Today (Demo Mode)](#2-what-works-today-demo-mode)
3. [Mock / Prototype Components](#3-mock--prototype-components)
4. [API Keys & Credentials Required](#4-api-keys--credentials-required)
5. [Production Upgrade Checklist](#5-production-upgrade-checklist)
6. [Architecture: Demo vs Production](#6-architecture-demo-vs-production)
7. [Infrastructure Deployment Steps](#7-infrastructure-deployment-steps)
8. [Security Hardening](#8-security-hardening)
9. [Estimated Effort](#9-estimated-effort)

---

## 1. Current State Summary

| Area | Demo Status | Production Status |
|------|-------------|-------------------|
| **FastAPI backend** | Fully functional (3 endpoints) | Ready — needs real service backends |
| **LangGraph agent** | 6-node graph compiled and running | Needs real LLM (Bedrock/OpenAI) |
| **Pydantic schemas** | Complete, validated, 14 unit tests | Production-ready |
| **Vector search** | In-memory cosine similarity + BM25 RRF | Needs Amazon OpenSearch |
| **Inventory service** | In-memory mock (random 80/20 stock) | Needs DynamoDB or Shopify API |
| **Embeddings** | Random pseudo-vectors (deterministic) | Needs Bedrock Titan / OpenAI |
| **LLM reasoning** | FakeChatModel returns `"{}"` | Needs Bedrock Claude / OpenAI GPT-4o |
| **Chat sessions** | In-memory Python dict | Needs ElastiCache Redis |
| **User profiles** | In-memory Python dict | Needs DynamoDB |
| **Product catalog** | 50 static JSON products | Needs real catalog + OpenSearch index |
| **Streamlit UI** | Fully functional, styled | Ready — update API URL for prod |
| **AWS CDK stack** | Synthesizes 71 resources | Ready to deploy (needs AWS account) |
| **Tests** | 31/31 passing | Add integration tests for real services |
| **Playwright E2E** | 12 tests written | Needs running UI + API to execute |

---

## 2. What Works Today (Demo Mode)

With `LLM_PROVIDER=mock` and `EMBEDDING_PROVIDER=mock`, the application
runs **fully offline** with zero external dependencies:

- **API server** starts via `uvicorn api.main:app --reload`
- **Search endpoint** (`POST /api/v1/search`) returns product
  recommendations with reasoning chains, budget filtering, inventory
  checking, and relevance scores
- **Chat endpoint** (`POST /api/v1/chat`) supports multi-turn
  conversation with session continuity
- **Inventory endpoint** (`POST /api/v1/inventory/check`) returns stock
  counts from the mock catalog
- **Streamlit UI** renders with sidebar constraints, text/image input,
  product cards, and expandable reasoning
- **Budget constraint** enforced at 100% adherence (hard filter)
- **Out-of-stock products** excluded from all results
- **OpenAPI docs** available at `/docs` and `/redoc`
- **CDK stack** synthesizes to valid CloudFormation template

### Limitations in Demo Mode

- LLM always returns `"{}"` so intent extraction produces empty intents
- Embeddings are random vectors, so semantic relevance is approximate at best
- Search results are ranked by keyword overlap + random vector similarity
- Session state and user profiles lost on every restart
- Catalog is fixed at 50 hand-crafted products

---

## 3. Mock / Prototype Components

### 3.1 CRITICAL — Must Replace for Production

#### Mock LLM (FakeChatModel)

| Detail | Value |
|--------|-------|
| **File** | `agent/llm.py` (lines 34-37) |
| **Current behavior** | Returns hardcoded `"{}"` for every prompt |
| **Impact** | Intent extraction, ranking, clarification, and alternatives nodes produce no useful output |
| **Production replacement** | Set `LLM_PROVIDER=bedrock` or `LLM_PROVIDER=openai` |
| **Requires** | AWS Bedrock access or OpenAI API key |

#### Mock Embedding Service

| Detail | Value |
|--------|-------|
| **File** | `services/embedding.py` (lines 27-37) |
| **Current behavior** | Generates deterministic pseudo-random vectors seeded by text hash |
| **Impact** | Vector search returns results based on hash collisions, not semantic meaning |
| **Production replacement** | Set `EMBEDDING_PROVIDER=bedrock` (Titan) or `EMBEDDING_PROVIDER=openai` (text-embedding-3-large) |
| **Requires** | AWS Bedrock access or OpenAI API key |

#### In-Memory Search Engine

| Detail | Value |
|--------|-------|
| **File** | `services/search_engine.py` (entire file, 150 lines) |
| **Current behavior** | Loads 50 products from JSON, brute-force numpy cosine similarity + simplified BM25 |
| **Impact** | Cannot scale beyond ~1,000 products; always uses mock embeddings for catalog indexing |
| **Production replacement** | Amazon OpenSearch Service with k-NN plugin (already defined in CDK stack) |
| **Requires** | Deploy CDK stack, index products into OpenSearch |

#### Mock Inventory Service

| Detail | Value |
|--------|-------|
| **File** | `services/inventory.py` (entire file, 62 lines) |
| **Current behavior** | In-memory Python dict, loads stock counts from sample JSON (80% in-stock) |
| **Impact** | No real stock data; lost on restart; `reserve_stock` is not durable |
| **Production replacement** | DynamoDB table (CDK provisions it) or Shopify Inventory API |
| **Requires** | Deploy CDK stack, populate inventory table |

#### In-Memory Chat Sessions

| Detail | Value |
|--------|-------|
| **File** | `api/routers/chat.py` (lines 17-19) |
| **Current behavior** | `_sessions: Dict[str, ShoppingState] = {}` — all sessions lost on restart |
| **Impact** | Cannot scale horizontally; unbounded memory growth |
| **Production replacement** | ElastiCache Redis (already provisioned in CDK stack) |
| **Requires** | Deploy CDK stack, implement Redis session serialization |

#### In-Memory Personalization / User Profiles

| Detail | Value |
|--------|-------|
| **File** | `services/personalization.py` (lines 13-14) |
| **Current behavior** | `_profiles: Dict[str, UserProfile] = {}` — all data lost on restart |
| **Impact** | No persistent user preferences; personalization resets every deployment |
| **Production replacement** | DynamoDB user profiles table |
| **Requires** | DynamoDB table, repository pattern implementation |

### 3.2 HIGH — Should Fix Before Production

#### Catalog: Always Uses Mock Embeddings

| Detail | Value |
|--------|-------|
| **File** | `services/search_engine.py` (line 15, 36) |
| **Current behavior** | Imports and calls `_mock_text_embedding` directly, ignoring `EMBEDDING_PROVIDER` |
| **Fix** | In production, catalog embeddings are pre-computed during indexing into OpenSearch |

#### Silent CLIP Fallback to Mock

| Detail | Value |
|--------|-------|
| **File** | `services/embedding.py` (lines 70-71) |
| **Current behavior** | If `transformers`/`torch` not installed, silently returns random vectors |
| **Fix** | Raise `ImportError` with clear message; or use SageMaker endpoint for CLIP |

#### Lambda Inventory: Random Data Fallback

| Detail | Value |
|--------|-------|
| **File** | `infrastructure/lambda/inventory/inventory.py` (lines 54-56) |
| **Current behavior** | On DynamoDB error, returns `random.randint(0, 50)` for every product |
| **Fix** | Return HTTP 503 error instead of fabricated data |

#### Static Sample Catalog (50 items)

| Detail | Value |
|--------|-------|
| **File** | `data/sample_products.json` |
| **Current behavior** | 50 hand-crafted products with Unsplash image URLs |
| **Fix** | Ingest from real product feed; generate 1,000+ items via `scripts/generate_catalog.py` with real LLM |

#### Synthetic Catalog Generator

| Detail | Value |
|--------|-------|
| **File** | `scripts/generate_catalog.py` |
| **Current behavior** | Generates random products with fake brands and `picsum.photos` placeholders |
| **Fix** | Use Bedrock to generate realistic product descriptions; use real product images from S3 |

### 3.3 MEDIUM — Configuration Hardcoding

| Item | File | Current | Production Fix |
|------|------|---------|---------------|
| CORS wildcard `"*"` | `api/main.py:53-58` | Allows all origins | Read from `ALLOWED_ORIGINS` env var |
| API URL default | `ui/app.py:20` | `http://localhost:8000` | Set via env var, no localhost default |
| Currency hardcoded | Multiple files | `"USD"` everywhere | Support multi-currency via locale |
| Model IDs hardcoded | `agent/llm.py`, Lambda handlers | Fixed model strings | Read from environment variables |
| LLM temperature | `agent/llm.py:18,31` | `0.1` hardcoded | Configurable per use case |
| Request timeout | `ui/app.py:21` | `30.0` hardcoded | Environment variable |

### 3.4 LOW — Polish Items

| Item | File | Current | Production Fix |
|------|------|---------|---------------|
| Budget slider range | `ui/app.py:186-192` | Fixed $10-$500 | Derive from catalog data |
| Color list in UI | `ui/app.py:194-199` | Hardcoded 16 colors | Fetch from API/catalog |
| Category list in UI | `ui/app.py:181-184` | Hardcoded 5 categories | Fetch from API/catalog |
| Demo scenarios | `ui/app.py:245-257` | 3 canned queries | Replace with trending searches |
| Lambda `response_time_ms` | `lambda/search/search.py:147` | Always `0` | Measure actual elapsed time |

---

## 4. API Keys & Credentials Required

### Required for Core Functionality

| Credential | Purpose | Where to Set | How to Obtain |
|------------|---------|------------|---------------|
| **AWS Account** | All AWS services | AWS CLI / env vars | [aws.amazon.com](https://aws.amazon.com) |
| **AWS Access Key + Secret** | Programmatic access | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | IAM console |
| **Bedrock Model Access** | Claude 3 Sonnet + Titan Embeddings | AWS Bedrock console | Request access in us-east-1 |

### Required for Fallback / Alternatives

| Credential | Purpose | Where to Set | How to Obtain |
|------------|---------|------------|---------------|
| **OpenAI API Key** | Fallback LLM + embeddings | `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) |

### Generated by CDK Stack (No User Action)

| Secret | Auto-created | Storage |
|--------|-------------|---------|
| OpenSearch admin password | Yes (CDK `generateSecretString`) | AWS Secrets Manager |
| Redis connection details | Yes (CDK output) | Stack output |
| API Gateway key | Yes (CDK `addApiKey`) | API Gateway console |

### Full `.env` for Production

```bash
# Provider selection
LLM_PROVIDER=bedrock           # or "openai"
EMBEDDING_PROVIDER=bedrock     # or "openai"

# AWS
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
BEDROCK_MODEL_ID=anthropic.claude-3-sonnet-20240229-v1:0
BEDROCK_EMBEDDING_MODEL_ID=amazon.titan-embed-text-v2:0

# OpenSearch (from CDK output)
OPENSEARCH_ENDPOINT=https://search-omni-stylist-xxx.us-east-1.es.amazonaws.com
OPENSEARCH_USERNAME=omni-admin
OPENSEARCH_PASSWORD=<from Secrets Manager>

# Redis (from CDK output)
REDIS_URL=redis://omni-stylist-xxx.cache.amazonaws.com:6379

# OpenAI (fallback only)
OPENAI_API_KEY=sk-...

# API
API_BASE_URL=https://<api-gateway-id>.execute-api.us-east-1.amazonaws.com/v1
ALLOWED_ORIGINS=https://your-domain.com
```

---

## 5. Production Upgrade Checklist

### Phase A: AWS Foundation (Day 1)

- [ ] Create/configure AWS account with billing alerts ($50 budget)
- [ ] Request Bedrock model access for Claude 3 Sonnet + Titan Embeddings
- [ ] Run `cdk bootstrap aws://ACCOUNT/us-east-1`
- [ ] Deploy: `cd infrastructure && cdk deploy OmniStylistStack`
- [ ] Note stack outputs: API Gateway URL, OpenSearch endpoint, CloudFront domain, Redis endpoint

### Phase B: Data Pipeline (Day 1-2)

- [ ] Generate 200+ product catalog using `scripts/generate_catalog.py` with `LLM_PROVIDER=bedrock`
- [ ] Upload product images to S3: `aws s3 sync ./images s3://BUCKET/products/images/`
- [ ] Update image URLs to use CloudFront domain
- [ ] Generate real embeddings for all products using Bedrock Titan
- [ ] Index products + embeddings into OpenSearch with k-NN enabled

### Phase C: Service Integration (Day 2)

- [ ] Set `LLM_PROVIDER=bedrock` in environment
- [ ] Set `EMBEDDING_PROVIDER=bedrock` in environment
- [ ] Implement `OpenSearchService` to replace in-memory `search_engine.py`
- [ ] Implement `RedisSessionStore` to replace in-memory `_sessions` dict
- [ ] Implement `DynamoDBInventoryService` to replace `MockInventoryService`
- [ ] Implement `DynamoDBProfileStore` to replace in-memory `_profiles` dict
- [ ] Remove all silent mock fallbacks (CLIP, Lambda inventory)
- [ ] Remove `"*"` from CORS origins

### Phase D: Testing & Validation (Day 2-3)

- [ ] Run full test suite against real services
- [ ] Verify budget constraint 100% adherence with real LLM
- [ ] Verify out-of-stock exclusion with DynamoDB inventory
- [ ] Verify reasoning chains are coherent (not `"fake response"`)
- [ ] Load test: verify < 2s response time at P95
- [ ] Run Playwright E2E tests against deployed Streamlit + API

### Phase E: Security & Operations (Day 3)

- [ ] Remove wildcard CORS, set to specific domain(s)
- [ ] Enable API Gateway API key requirement
- [ ] Configure CloudWatch alarms (already in CDK stack)
- [ ] Set up cost alerts via AWS Budgets
- [ ] Enable CloudTrail for audit logging
- [ ] Rotate Secrets Manager secrets
- [ ] Configure VPC flow logs

---

## 6. Architecture: Demo vs Production

### Demo Mode (Current)

```
User -> Streamlit UI -> FastAPI (localhost:8000)
                            |
                            +-> LangGraph Agent
                            |       +-> FakeChatModel (returns "{}")
                            |       +-> Mock Embeddings (random vectors)
                            |       +-> In-Memory Search (numpy cosine sim)
                            |       +-> Mock Inventory (Python dict)
                            |
                            +-> In-Memory Sessions (Python dict)
                            +-> In-Memory Profiles (Python dict)
```

### Production Mode (Target)

```
User -> CloudFront CDN -> API Gateway (throttled, API key auth)
                              |
                              +-> Lambda / ECS Fargate
                              |       +-> Bedrock Claude 3 Sonnet (LLM)
                              |       +-> Bedrock Titan Embeddings
                              |       +-> OpenSearch k-NN (vector search)
                              |       +-> DynamoDB (inventory)
                              |
                              +-> ElastiCache Redis (sessions)
                              +-> DynamoDB (user profiles)
                              +-> S3 (product images)
                              +-> CloudWatch (monitoring)
                              +-> Secrets Manager (credentials)
```

---

## 7. Infrastructure Deployment Steps

### Prerequisites

```bash
# Install AWS CLI and CDK
npm install -g aws-cdk
pip install aws-cdk-lib constructs boto3

# Configure credentials
aws configure
# Region: us-east-1
# Output: json
```

### Deploy Stack

```bash
cd omni-stylist/infrastructure

# First time only
cdk bootstrap aws://ACCOUNT_ID/us-east-1

# Deploy all resources
cdk deploy OmniStylistStack

# Expected output:
# OmniStylistStack.APIGatewayURL = https://xxx.execute-api.us-east-1.amazonaws.com/v1/
# OmniStylistStack.CloudFrontDomain = https://dxxxxx.cloudfront.net
# OmniStylistStack.OpenSearchEndpoint = search-omni-stylist-xxx.us-east-1.es.amazonaws.com
# OmniStylistStack.ImageBucketName = omnistyliststack-productimagesbucket-xxx
# OmniStylistStack.RedisEndpoint = omni-stylist-xxx.cache.amazonaws.com
```

### Resources Provisioned (71 total)

| Resource Type | Count | Purpose |
|--------------|-------|---------|
| VPC + Subnets | 1 VPC, 4 subnets | Network isolation |
| Security Groups | 3 | Lambda, OpenSearch, Redis access control |
| S3 Bucket | 1 | Product images (Glacier lifecycle at 90 days) |
| CloudFront Distribution | 1 | Image CDN with HTTPS |
| OpenSearch Domain | 1 | k-NN vector search (t3.small, 20GB GP3) |
| ElastiCache Redis | 1 | Session cache (cache.t3.micro) |
| Lambda Functions | 3 | Intent (512MB/30s), Search (1GB/60s), Inventory (256MB/10s) |
| API Gateway | 1 | REST API with throttling (1000 req/s) |
| IAM Roles | 2 | Lambda execution + API Gateway |
| Secrets Manager | 3 | OpenSearch creds, OpenAI key, Redis password |
| CloudWatch | 1 dashboard, 2 alarms | P95 latency > 3s, 5XX error rate |
| SNS Topic | 1 | Alarm notifications |

### Estimated AWS Cost (3-day Hackathon)

| Service | Estimated Cost |
|---------|---------------|
| Bedrock (Claude 3 Sonnet, 1000 req/day) | $6.00 |
| Bedrock (Titan Embeddings, 5000 req/day) | $0.50 |
| OpenSearch (t3.small, 1 node) | $2.40 |
| ElastiCache (t3.micro, 1 node) | $0.50 |
| Lambda (10K invocations) | $0.20 |
| API Gateway (10K requests) | $0.04 |
| S3 + CloudFront | $4.75 |
| CloudWatch | $1.00 |
| **Total** | **~$15.39** |

---

## 8. Security Hardening

### Before Going to Production

| Risk | Current State | Fix |
|------|--------------|-----|
| CORS allows `"*"` | Any origin can call API | Set specific domain(s) in `ALLOWED_ORIGINS` |
| No authentication | API endpoints are open | Enable API Gateway API keys (already in CDK) |
| No rate limiting (local) | No throttling on FastAPI | Use API Gateway throttling (1000 req/s configured) |
| Secrets in `.env` file | Plaintext on disk | Use AWS Secrets Manager (already provisioned) |
| No input sanitization | User queries passed directly to LLM | Add input sanitization + prompt injection guards |
| No HTTPS (local) | HTTP only on localhost | CloudFront + API Gateway enforce HTTPS |
| OpenSearch public | In VPC but accessible | CDK places in private subnet with security group |
| Lambda cold starts | Potential latency | Use Lambda SnapStart or provisioned concurrency |

---

## 9. Estimated Effort

### To Production-Ready (with real AWS services)

| Task | Effort | Dependency |
|------|--------|-----------|
| Deploy CDK stack | 1 hour | AWS account + Bedrock access |
| Generate & index product catalog | 2 hours | Bedrock Titan access |
| Implement OpenSearch search service | 4 hours | CDK deployed |
| Implement Redis session store | 2 hours | CDK deployed |
| Implement DynamoDB inventory service | 2 hours | CDK deployed |
| Implement DynamoDB profile store | 2 hours | CDK deployed |
| Switch LLM/embedding to Bedrock | 30 min | Environment config |
| Security hardening (CORS, auth, input) | 2 hours | — |
| Integration testing with real services | 3 hours | All above |
| **Total** | **~18 hours** | |

### Already Done (No Additional Work Needed)

- Pydantic V2 schemas (production-ready)
- FastAPI endpoints and routing (production-ready)
- LangGraph agent graph structure (production-ready)
- CDK infrastructure definitions (production-ready)
- Unit and integration test suite (31 tests)
- Streamlit UI (production-ready, update API URL)
- Prompt templates (production-ready)
- Error handling and validation (production-ready)
