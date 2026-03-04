# Omni-Stylist

AI-powered shopping concierge built for the Hack2Skill AWS Hackathon.

## Features

- **Multimodal Search**: Text + image queries via CLIP and Bedrock Titan embeddings
- **Agentic Reasoning**: LangGraph-orchestrated 6-node workflow with conditional routing
- **Inventory-Aware**: Real-time stock verification before recommendations
- **Transparent AI**: Every recommendation includes an explainable reasoning chain
- **AWS-Native**: Bedrock, OpenSearch, S3, CloudFront, Lambda, API Gateway via CDK

## Quick Start

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env — set LLM_PROVIDER=mock to run fully offline

# 4. Start API backend
uvicorn api.main:app --reload --port 8000

# 5. Start Streamlit UI (new terminal)
streamlit run ui/app.py
```

## Project Structure

```
omni-stylist/
├── api/            FastAPI backend (search, chat, inventory endpoints)
├── agent/          LangGraph agentic workflow (6 nodes)
├── schemas/        Pydantic V2 data models
├── services/       Embedding, search, inventory services (mock + real)
├── ui/             Streamlit web interface
├── infrastructure/ AWS CDK stack (OmniStylistStack)
├── tests/          Unit + integration + Playwright E2E tests
├── data/           Sample product catalog
└── scripts/        Catalog generation utilities
```

## LangGraph Workflow

```
User Query
    │
    ▼
[Intent Extraction] ──(clarification needed?)──► [Clarification] ──► END
    │
    ▼ (intent clear)
[Search Node] ──► [Filter Node] ──(< 3 results?)──► [Alternatives] ──► END
                       │
                       ▼ (>= 3 results)
                  [Ranking Node] ──► END
```

## Running Tests

```bash
# Unit + integration tests
pytest tests/ -v

# E2E Playwright tests (requires running UI + API)
pytest tests/e2e/ -v
```

## AWS Deployment

```bash
cd infrastructure
pip install -r requirements.txt
cdk bootstrap
cdk deploy OmniStylistStack
```

## AWS Services Used

| Service | Purpose |
|---------|---------|
| Amazon Bedrock (Claude 3 Sonnet) | Intent extraction, ranking, reasoning |
| Amazon Bedrock (Titan Embeddings) | Text vector generation |
| Amazon OpenSearch | k-NN vector similarity search |
| Amazon S3 + CloudFront | Product image storage + CDN |
| AWS Lambda | Serverless function compute |
| AWS API Gateway | REST API management + throttling |
| Amazon ElastiCache (Redis) | Session + embedding cache |
| Amazon DynamoDB | User profiles + interaction history |
| AWS Secrets Manager | API key management |
| Amazon CloudWatch | Metrics, alarms, dashboards |
| AWS CDK | Infrastructure as code |
