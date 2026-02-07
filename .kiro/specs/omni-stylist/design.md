# Design Document: Omni-Stylist

## Overview

Omni-Stylist is an AI-powered shopping concierge that revolutionizes product discovery through multimodal intelligence, agentic reasoning, and real-time inventory awareness. The system processes natural language queries and visual inputs (uploaded images) to understand user intent, searches a vector database of product embeddings, applies hard constraints (budget, stock availability), and returns personalized recommendations with transparent reasoning chains.

### Key Design Principles

1. **Multimodal by Design**: Text and image inputs are treated as first-class citizens, unified through CLIP embeddings in a shared semantic space
2. **Constraint Guarantees**: Hard constraints (budget, stock) are enforced in code, never delegated to LLM judgment
3. **Transparent Reasoning**: Every recommendation includes verifiable explanations referencing specific product attributes
4. **Agentic Orchestration**: LangGraph manages multi-step workflows with conditional routing and iterative refinement
5. **Production Guardrails**: No hallucinations, no out-of-stock recommendations, no budget violations

### System Capabilities

- **Text Search**: Natural language queries like "blue dress for summer wedding under $100"
- **Image Search**: Upload inspiration photos to find visually similar products
- **Hybrid Search**: Combine text context with visual similarity
- **Contextual Understanding**: Extract occasion, weather, season, style preferences from queries
- **Inventory Verification**: Real-time stock checks before recommendation
- **Explainable Ranking**: LLM-generated reasoning for each recommendation
- **Personalization**: Learn user preferences from interaction history
- **Conversational Refinement**: Iterative search with "show me cheaper options"

## Architecture

### AWS Cloud Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Layer                               │
│  ┌──────────────┐                    ┌──────────────┐          │
│  │   Web App    │◄──────────────────►│  Mobile App  │          │
│  │  (Streamlit) │                    │   (Future)   │          │
│  └──────┬───────┘                    └──────────────┘          │
└─────────┼──────────────────────────────────────────────────────┘
          │
          │ HTTPS
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      AWS Edge Layer                              │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Amazon CloudFront (CDN)                                  │  │
│  │  - Product images                                         │  │
│  │  - Static assets                                          │  │
│  │  - Global edge caching                                    │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AWS API Gateway Layer                         │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  API Gateway (REST API)                                   │  │
│  │  - /search, /chat, /inventory endpoints                   │  │
│  │  - Request throttling (1000 req/sec)                      │  │
│  │  - API key authentication                                 │  │
│  │  - Request/response validation                            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                   AWS Compute Layer                              │
│  ┌────────────────────┐         ┌────────────────────┐         │
│  │  Lambda Functions  │         │   ECS Fargate      │         │
│  │  - Intent Extract  │         │   - FastAPI App    │         │
│  │  - Search Handler  │         │   - LangGraph      │         │
│  │  - Filter Logic    │         │   - Agent Runtime  │         │
│  └────────────────────┘         └────────────────────┘         │
└─────────────────────────────────────────────────────────────────┘
          │                                  │
          ▼                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                     AWS AI/ML Layer                              │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Amazon Bedrock                                           │  │
│  │  ┌─────────────────┐  ┌─────────────────┐               │  │
│  │  │ Claude 3 Sonnet │  │ Titan Embeddings│               │  │
│  │  │ - Intent parse  │  │ - Text vectors  │               │  │
│  │  │ - Reasoning     │  │ - 1536-dim      │               │  │
│  │  │ - Explanations  │  │                 │               │  │
│  │  └─────────────────┘  └─────────────────┘               │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  SageMaker Endpoint (Optional)                            │  │
│  │  - CLIP model for image embeddings                        │  │
│  │  - Custom inference container                             │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AWS Data Layer                                │
│  ┌────────────────────┐  ┌────────────────────┐               │
│  │ Amazon OpenSearch  │  │  Amazon S3         │               │
│  │ - Product vectors  │  │  - Product images  │               │
│  │ - k-NN search      │  │  - Catalog JSON    │               │
│  │ - Metadata index   │  │  - Logs backup     │               │
│  └────────────────────┘  └────────────────────┘               │
│                                                                  │
│  ┌────────────────────┐  ┌────────────────────┐               │
│  │ ElastiCache Redis  │  │  DynamoDB          │               │
│  │ - Search cache     │  │  - User profiles   │               │
│  │ - Session state    │  │  - Interactions    │               │
│  │ - Embedding cache  │  │  - Inventory state │               │
│  └────────────────────┘  └────────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                 AWS Management Layer                             │
│  ┌────────────────────┐  ┌────────────────────┐               │
│  │  CloudWatch        │  │  Secrets Manager   │               │
│  │  - Logs            │  │  - API keys        │               │
│  │  - Metrics         │  │  - DB credentials  │               │
│  │  - Alarms          │  │  - Encryption keys │               │
│  └────────────────────┘  └────────────────────┘               │
│                                                                  │
│  ┌────────────────────┐  ┌────────────────────┐               │
│  │  Cost Explorer     │  │  X-Ray             │               │
│  │  - Budget tracking │  │  - Distributed     │               │
│  │  - Cost alerts     │  │    tracing         │               │
│  └────────────────────┘  └────────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

### AWS Service Integration Details

#### Amazon Bedrock Integration
- **Model Selection**: Claude 3 Sonnet for reasoning, Titan Embeddings for vectors
- **API Calls**: 
  - Intent extraction: ~500 tokens input, ~200 tokens output
  - Ranking/reasoning: ~2000 tokens input, ~500 tokens output
  - Embeddings: 1536-dimensional vectors
- **Cost Optimization**: Cache embeddings, batch requests where possible
- **Fallback**: OpenAI GPT-4o if Bedrock unavailable

#### Amazon OpenSearch Service
- **Instance Type**: t3.small.search (2 vCPU, 4GB RAM) for demo
- **Index Configuration**:
  - Primary index: `products` with k-NN enabled
  - Vector field: 1536 dimensions (Titan) or 3072 (OpenAI)
  - Metadata fields: price, category, colors, stock_count
- **k-NN Settings**: 
  - Algorithm: HNSW
  - Space type: cosinesimil
  - ef_construction: 256, M: 16
- **Scaling**: Single node for hackathon, 3-node cluster for production

#### Amazon S3 + CloudFront
- **Bucket Structure**:
  - `/products/images/` - Product photos
  - `/catalog/` - Product JSON files
  - `/logs/` - Application logs backup
- **Lifecycle Policies**: 
  - Transition to S3 Glacier after 90 days
  - Delete logs after 1 year
- **CloudFront Distribution**:
  - Origin: S3 bucket
  - Cache TTL: 24 hours for images
  - Compression: Gzip enabled
  - Geographic restrictions: None

#### AWS Lambda Functions
- **Intent Extraction Function**:
  - Runtime: Python 3.11
  - Memory: 512 MB
  - Timeout: 30 seconds
  - Trigger: API Gateway
  - Environment: BEDROCK_MODEL_ID, SECRETS_ARN
  
- **Search Handler Function**:
  - Runtime: Python 3.11
  - Memory: 1024 MB
  - Timeout: 60 seconds
  - Layers: LangChain, boto3, numpy
  
- **Inventory Check Function**:
  - Runtime: Python 3.11
  - Memory: 256 MB
  - Timeout: 10 seconds
  - Trigger: EventBridge (scheduled) + API Gateway

#### Amazon ElastiCache (Redis)
- **Node Type**: cache.t3.micro (0.5 GB) for demo
- **Cache Strategy**:
  - Search results: TTL 5 minutes
  - Product embeddings: TTL 24 hours
  - Session state: TTL 1 hour
- **Eviction Policy**: allkeys-lru
- **Backup**: Daily snapshots

#### AWS Secrets Manager
- **Secrets Stored**:
  - `omni-stylist/openai-api-key` (fallback)
  - `omni-stylist/opensearch-credentials`
  - `omni-stylist/redis-password`
- **Rotation**: Automatic 90-day rotation
- **Access**: IAM role-based, least privilege

#### Amazon CloudWatch
- **Metrics Tracked**:
  - API latency (P50, P95, P99)
  - Error rates by endpoint
  - Bedrock API call count and cost
  - OpenSearch query latency
  - Cache hit/miss rates
- **Alarms**:
  - P95 latency > 3 seconds
  - Error rate > 1%
  - Daily cost > $10
- **Logs**: 
  - Lambda function logs
  - API Gateway access logs
  - Application logs from ECS

### High-Level System Architecture


```mermaid
graph TB
    User[User] -->|Text Query + Image| UI[Streamlit UI]
    UI --> API[FastAPI Backend]
    
    API --> Agent[LangGraph Agent]
    Agent --> Intent[Intent Extraction Node]
    Intent --> Search[Search Node]
    Search --> Filter[Filter Node]
    Filter --> Rank[Ranking Node]
    Rank --> API
    
    Search --> Embed[Embedding Service]
    Embed --> CLIP[CLIP Model]
    Embed --> OpenAI[OpenAI Embeddings]
    
    Search --> VectorDB[(Milvus Vector DB)]
    Filter --> Inventory[Inventory API]
    
    VectorDB --> Products[(Product Catalog)]
    
    API --> Cache[(Redis Cache)]
    API --> UI
```

### Component Layers

**Presentation Layer**
- Streamlit web interface for user interaction
- Text input, image upload, constraint forms
- Product card display with images and reasoning

**API Layer**
- FastAPI REST endpoints for search and chat
- Request validation with Pydantic V2
- Response formatting and error handling

**Agent Layer**
- LangGraph orchestration of multi-step reasoning
- Conditional routing based on intermediate results
- State management across conversation turns

**Search Layer**
- Multimodal embedding generation (CLIP + OpenAI)
- Hybrid vector search (dense + sparse)
- Result fusion and reranking

**Data Layer**
- Milvus vector database for embeddings
- Product catalog with rich metadata
- Redis cache for performance optimization

**Integration Layer**
- Inventory API for stock verification
- LLM services (GPT-4o) for reasoning
- Image processing pipeline



### Technology Stack

| Component | Technology | Justification |
|-----------|-----------|---------------|
| **LLM** | AWS Bedrock (Claude 3 Sonnet) | Native AWS integration, pay-per-use, no API key management |
| **Alternative LLM** | AWS Bedrock (Titan Text) | Cost-effective option, AWS-native |
| **Fallback LLM** | GPT-4o (OpenAI) | Backup option if Bedrock unavailable |
| **Text Embeddings** | AWS Bedrock (Titan Embeddings) | 1536 dimensions, AWS-native, cost-effective |
| **Alternative Embeddings** | text-embedding-3-large (OpenAI) | 3072 dimensions, higher quality |
| **Image Embeddings** | CLIP-ViT-L/14 | 512 dimensions, proven text-image alignment |
| **Agent Framework** | LangGraph 0.2.x | Stateful workflows, conditional routing, cyclic graphs |
| **LLM Toolkit** | LangChain 0.3.x | Tool integration, prompt templates, structured output |
| **Vector Database** | Amazon OpenSearch Service | AWS-native, vector search with k-NN, managed service |
| **Alternative Vector DB** | Milvus 2.4 (self-hosted) | Hybrid search, high performance, cost control |
| **Image Storage** | Amazon S3 + CloudFront | Scalable storage, global CDN, cost-effective |
| **API Gateway** | AWS API Gateway | Managed REST API, throttling, authentication |
| **Compute** | AWS Lambda + ECS Fargate | Serverless for API, containers for long-running services |
| **Caching** | Amazon ElastiCache (Redis) | Managed Redis, session state, embedding cache |
| **Secrets Management** | AWS Secrets Manager | Secure API key storage, automatic rotation |
| **Monitoring** | Amazon CloudWatch | Logs, metrics, alarms, cost tracking |
| **Data Validation** | Pydantic V2 | Type safety, automatic validation, JSON schema generation |
| **API Framework** | FastAPI 0.115+ | Async support, automatic OpenAPI docs, high performance |
| **UI Framework** | Streamlit 1.40+ | Rapid prototyping, built-in chat components, image upload |
| **Alternative UI** | Chainlit | Conversational interface, better for chat-first UX |
| **Infrastructure as Code** | AWS CDK (Python) | Type-safe infrastructure, AWS best practices |
| **Alternative IaC** | AWS CloudFormation | Template-based, AWS-native |

## Components and Interfaces

### 1. Synthetic Data Factory

**Purpose**: Generate realistic product catalog with rich metadata and embeddings

**Inputs**:
- Category distribution configuration
- Price range parameters
- Style and attribute taxonomies

**Outputs**:
- `products.json`: 1,000 validated product records
- Product images (synthetic or URLs)
- Text and image embeddings in Milvus

**Key Functions**:

```python
def generate_product(category: Category, style: str, price_range: tuple) -> Product:
    """Generate single product using LLM with Pydantic validation"""
    
def generate_catalog(count: int = 1000) -> List[Product]:
    """Generate full catalog with diversity enforcement"""
    
def create_embeddings(product: Product) -> tuple[np.ndarray, np.ndarray]:
    """Generate text and image embeddings for product"""
    
def populate_vector_db(products: List[Product]) -> None:
    """Store products and embeddings in Milvus"""
```

**Data Schema**:

```python
class Product(BaseModel):
    id: str = Field(pattern=r'^PROD-\d{5}$')
    name: str = Field(min_length=10, max_length=100)
    category: Category  # Enum: dress, jacket, pants, shoes, accessories
    price: float = Field(ge=10, le=500)
    currency: str = "USD"
    colors: List[str] = Field(min_items=1, max_items=5)
    materials: List[str] = Field(min_items=1)
    occasions: List[str] = []
    season: Season  # Enum: spring, summer, fall, winter, all-season
    style_tags: List[str] = Field(min_items=2)
    description: str = Field(min_length=50, max_length=500)
    image_url: str
    stock_count: int = Field(ge=0, le=200)
    brand: str
```



### 2. Multimodal Embedding Engine

**Purpose**: Convert text and images into vector representations for semantic search

**Inputs**:
- Text queries (natural language)
- Image data (JPEG, PNG, WebP)
- Product descriptions and metadata

**Outputs**:
- Text embeddings (3072-dimensional vectors)
- Image embeddings (512-dimensional vectors)
- Normalized vectors ready for cosine similarity

**Key Functions**:

```python
async def encode_text(text: str) -> np.ndarray:
    """Generate text embedding using OpenAI API"""
    # Returns 3072-dim vector, normalized
    
async def encode_image(image_bytes: bytes) -> np.ndarray:
    """Generate image embedding using CLIP"""
    # Returns 512-dim vector, normalized
    
async def encode_multimodal(text: str, image_bytes: bytes, 
                            text_weight: float = 0.6) -> np.ndarray:
    """Combine text and image embeddings with weighting"""
    # Returns weighted average of both embeddings
```

**Processing Pipeline**:

1. **Text Processing**:
   - Normalize text (lowercase, trim whitespace)
   - Call OpenAI text-embedding-3-large API
   - L2 normalize resulting vector
   - Cache embedding with TTL

2. **Image Processing**:
   - Validate format (JPEG, PNG, WebP)
   - Validate size (max 10MB)
   - Resize to 224x224 for CLIP
   - Encode with CLIP ViT-L/14
   - L2 normalize resulting vector
   - Cache embedding with TTL

3. **Hybrid Processing**:
   - Generate both embeddings in parallel
   - Apply weights (default: 60% text, 40% image)
   - Compute weighted average
   - Normalize combined vector

### 3. Vector Search Engine

**Purpose**: Perform hybrid search combining semantic similarity and keyword matching

**Inputs**:
- Query embedding (text, image, or combined)
- Optional filters (category, price range)
- Result limit (default: 20)

**Outputs**:
- Ranked list of product IDs with similarity scores
- Metadata for each result

**Key Functions**:

```python
async def dense_search(embedding: np.ndarray, limit: int = 50) -> List[SearchResult]:
    """Semantic search using vector similarity"""
    # HNSW index search in Milvus
    
async def sparse_search(query_text: str, limit: int = 50) -> List[SearchResult]:
    """Keyword search using BM25"""
    # Sparse inverted index search in Milvus
    
async def hybrid_search(embedding: np.ndarray, query_text: str, 
                       limit: int = 20) -> List[SearchResult]:
    """Combine dense and sparse search with RRF fusion"""
    # Reciprocal Rank Fusion algorithm
```

**Hybrid Search Algorithm**:

```
1. Execute dense search → top 50 results by cosine similarity
2. Execute sparse search → top 50 results by BM25 score
3. Apply Reciprocal Rank Fusion:
   For each product in either list:
     RRF_score = sum(1 / (60 + rank_in_list)) for each list
4. Sort by RRF_score descending
5. Return top 20 results
```

**Milvus Collection Schema**:

```python
collection_schema = {
    "fields": [
        {"name": "id", "type": "VARCHAR", "is_primary": True, "max_length": 20},
        {"name": "text_embedding", "type": "FLOAT_VECTOR", "dim": 3072},
        {"name": "image_embedding", "type": "FLOAT_VECTOR", "dim": 512},
        {"name": "product_json", "type": "JSON"},
        {"name": "name", "type": "VARCHAR", "max_length": 100},
        {"name": "description", "type": "VARCHAR", "max_length": 500},
        {"name": "price", "type": "FLOAT"},
        {"name": "category", "type": "VARCHAR", "max_length": 50}
    ],
    "indexes": [
        {"field": "text_embedding", "type": "HNSW", "params": {"M": 16, "efConstruction": 256}},
        {"field": "image_embedding", "type": "HNSW", "params": {"M": 16, "efConstruction": 256}},
        {"field": "name", "type": "SPARSE_INVERTED_INDEX"},
        {"field": "description", "type": "SPARSE_INVERTED_INDEX"}
    ]
}
```



### 4. LangGraph Agent Orchestrator

**Purpose**: Manage multi-step reasoning workflow with conditional routing

**State Definition**:

```python
class ShoppingState(TypedDict):
    # User inputs
    messages: List[BaseMessage]
    user_query: str
    image_data: Optional[bytes]
    session_id: str
    
    # Extracted intent
    occasion: Optional[str]
    season: Optional[str]
    category: Optional[str]
    budget_min: Optional[float]
    budget_max: Optional[float]
    colors: List[str]
    materials: List[str]
    style_preferences: List[str]
    
    # Search results
    search_candidates: List[Dict]
    filtered_products: List[Dict]
    final_recommendations: List[Dict]
    
    # Agent control
    clarification_needed: bool
    clarification_question: Optional[str]
    step: Literal["intent", "clarify", "search", "filter", "rank", "done"]
```

**Node Implementations**:

**Node 1: Intent Extraction**
```python
def intent_extraction_node(state: ShoppingState) -> ShoppingState:
    """Extract structured intent from natural language query"""
    prompt = f"""Extract shopping intent from: {state['user_query']}
    Return JSON with: occasion, season, category, budget_min, budget_max, 
    colors, materials, style_preferences"""
    
    response = llm.invoke(prompt, response_format=IntentSchema)
    
    # Update state with extracted intent
    state.update(response)
    
    # Check if critical info missing
    if not state['budget_max']:
        state['clarification_needed'] = True
        state['step'] = 'clarify'
    else:
        state['step'] = 'search'
    
    return state
```

**Node 2: Clarification (Optional)**
```python
def clarification_node(state: ShoppingState) -> ShoppingState:
    """Generate clarifying question for missing information"""
    missing_fields = [k for k, v in state.items() if v is None and k in REQUIRED_FIELDS]
    
    question = f"I can help you find the perfect {state['category']}. "
    if 'budget_max' in missing_fields:
        question += "What's your budget?"
    
    state['clarification_question'] = question
    state['step'] = 'done'  # Wait for user response
    
    return state
```

**Node 3: Search**
```python
async def search_node(state: ShoppingState) -> ShoppingState:
    """Execute multimodal search"""
    # Build search query from intent
    query_text = construct_query(state)
    
    # Generate embeddings
    if state['image_data']:
        embedding = await encode_multimodal(query_text, state['image_data'])
    else:
        embedding = await encode_text(query_text)
    
    # Hybrid search
    results = await hybrid_search(embedding, query_text, limit=50)
    
    state['search_candidates'] = results
    state['step'] = 'filter'
    
    return state
```

**Node 4: Filter**
```python
async def filter_node(state: ShoppingState) -> ShoppingState:
    """Apply hard constraints and verify inventory"""
    candidates = state['search_candidates']
    
    # Apply budget constraint (hard filter)
    if state['budget_max']:
        candidates = [p for p in candidates if p['price'] <= state['budget_max']]
    
    # Apply category filter
    if state['category']:
        candidates = [p for p in candidates if p['category'] == state['category']]
    
    # Apply color filter
    if state['colors']:
        candidates = [p for p in candidates 
                     if any(c in p['colors'] for c in state['colors'])]
    
    # Verify inventory
    product_ids = [p['id'] for p in candidates]
    inventory = await check_inventory(product_ids)
    
    # Exclude out-of-stock
    candidates = [p for p in candidates if inventory[p['id']] > 0]
    
    # Update stock counts
    for p in candidates:
        p['stock_count'] = inventory[p['id']]
    
    state['filtered_products'] = candidates
    
    # Route based on result count
    if len(candidates) >= 3:
        state['step'] = 'rank'
    else:
        state['step'] = 'alternatives'
    
    return state
```

**Node 5: Ranking**
```python
def ranking_node(state: ShoppingState) -> ShoppingState:
    """LLM reranking with explanation generation"""
    products = state['filtered_products'][:20]  # Top 20 for reranking
    
    prompt = f"""Rank these products for: {state['user_query']}
    Context: occasion={state['occasion']}, season={state['season']}, 
             budget={state['budget_max']}, colors={state['colors']}
    
    For each product, explain why it matches the requirements.
    Return top 5 with reasoning."""
    
    response = llm.invoke(prompt, response_format=RankedProductsSchema)
    
    state['final_recommendations'] = response['products']
    state['step'] = 'done'
    
    return state
```

**Node 6: Alternatives**
```python
def alternatives_node(state: ShoppingState) -> ShoppingState:
    """Suggest alternatives when insufficient results"""
    prompt = f"""No exact matches for: {state['user_query']} 
    with budget ${state['budget_max']}.
    
    Suggest alternatives: slightly over budget, different colors, 
    or similar categories. Explain tradeoffs clearly."""
    
    response = llm.invoke(prompt)
    
    state['final_recommendations'] = response['alternatives']
    state['step'] = 'done'
    
    return state
```

**Conditional Edges**:

```python
def route_after_intent(state: ShoppingState) -> str:
    if state['clarification_needed']:
        return "clarify"
    return "search"

def route_after_filter(state: ShoppingState) -> str:
    if len(state['filtered_products']) >= 3:
        return "rank"
    return "alternatives"

# Build graph
workflow = StateGraph(ShoppingState)
workflow.add_node("intent", intent_extraction_node)
workflow.add_node("clarify", clarification_node)
workflow.add_node("search", search_node)
workflow.add_node("filter", filter_node)
workflow.add_node("rank", ranking_node)
workflow.add_node("alternatives", alternatives_node)

workflow.set_entry_point("intent")
workflow.add_conditional_edges("intent", route_after_intent)
workflow.add_edge("search", "filter")
workflow.add_conditional_edges("filter", route_after_filter)
workflow.add_edge("rank", END)
workflow.add_edge("alternatives", END)
workflow.add_edge("clarify", END)

agent = workflow.compile()
```



### 5. Inventory Integration Layer

**Purpose**: Verify real-time stock availability before recommendation

**Mock Implementation (Demo)**:

```python
class MockInventoryService:
    def __init__(self):
        self.inventory_db = {}
    
    def initialize(self, products: List[Product]):
        """Populate with random stock levels"""
        for product in products:
            # 80% in stock, 20% out of stock
            if random.random() < 0.8:
                self.inventory_db[product.id] = random.randint(1, 100)
            else:
                self.inventory_db[product.id] = 0
    
    async def check_inventory(self, product_ids: List[str]) -> Dict[str, int]:
        """Return stock counts for given products"""
        return {pid: self.inventory_db.get(pid, 0) for pid in product_ids}
    
    async def reserve_stock(self, product_id: str, quantity: int = 1) -> bool:
        """Reserve stock for checkout"""
        current = self.inventory_db.get(product_id, 0)
        if current >= quantity:
            self.inventory_db[product_id] = current - quantity
            return True
        return False
```

**Real Integration (Production)**:

```python
class ShopifyInventoryService:
    def __init__(self, api_key: str, shop_domain: str):
        self.api_key = api_key
        self.shop_domain = shop_domain
        self.base_url = f"https://{shop_domain}/admin/api/2024-01"
    
    async def check_inventory(self, product_ids: List[str]) -> Dict[str, int]:
        """Query Shopify inventory API"""
        results = {}
        async with aiohttp.ClientSession() as session:
            for pid in product_ids:
                url = f"{self.base_url}/products/{pid}/variants.json"
                async with session.get(url, headers=self._auth_headers()) as resp:
                    data = await resp.json()
                    results[pid] = data['variants'][0]['inventory_quantity']
        return results
```

**Caching Strategy**:

```python
async def check_inventory_cached(product_ids: List[str]) -> Dict[str, int]:
    """Check inventory with Redis caching"""
    cache_keys = [f"inventory:{pid}" for pid in product_ids]
    
    # Try cache first
    cached = await redis.mget(cache_keys)
    results = {}
    uncached_ids = []
    
    for pid, cached_value in zip(product_ids, cached):
        if cached_value is not None:
            results[pid] = int(cached_value)
        else:
            uncached_ids.append(pid)
    
    # Fetch uncached from API
    if uncached_ids:
        fresh_data = await inventory_service.check_inventory(uncached_ids)
        results.update(fresh_data)
        
        # Cache for 30 seconds
        for pid, count in fresh_data.items():
            await redis.setex(f"inventory:{pid}", 30, count)
    
    return results
```

### 6. Personalization Engine

**Purpose**: Learn user preferences and adapt recommendations over time

**User Profile Schema**:

```python
class UserProfile(BaseModel):
    user_id: str
    interaction_history: List[Interaction]
    preferred_categories: Dict[str, float]  # category -> weight
    preferred_colors: Dict[str, float]  # color -> weight
    preferred_brands: Dict[str, float]  # brand -> weight
    typical_budget_range: tuple[float, float]
    style_embedding: Optional[np.ndarray]  # Learned style vector

class Interaction(BaseModel):
    timestamp: datetime
    product_id: str
    action: Literal["view", "click", "purchase"]
    query_context: str
```

**Key Functions**:

```python
async def record_interaction(user_id: str, product_id: str, 
                            action: str, context: str):
    """Record user interaction with product"""
    interaction = Interaction(
        timestamp=datetime.now(),
        product_id=product_id,
        action=action,
        query_context=context
    )
    
    await db.append_interaction(user_id, interaction)
    
    # Update profile asynchronously
    asyncio.create_task(update_user_profile(user_id))

async def update_user_profile(user_id: str):
    """Recompute user preferences from interaction history"""
    interactions = await db.get_interactions(user_id)
    
    # Weight by action type
    weights = {"view": 1.0, "click": 2.0, "purchase": 5.0}
    
    # Aggregate preferences
    category_scores = defaultdict(float)
    color_scores = defaultdict(float)
    brand_scores = defaultdict(float)
    
    for interaction in interactions:
        product = await db.get_product(interaction.product_id)
        weight = weights[interaction.action]
        
        category_scores[product.category] += weight
        for color in product.colors:
            color_scores[color] += weight
        brand_scores[product.brand] += weight
    
    # Normalize to probabilities
    profile = UserProfile(
        user_id=user_id,
        interaction_history=interactions,
        preferred_categories=normalize(category_scores),
        preferred_colors=normalize(color_scores),
        preferred_brands=normalize(brand_scores)
    )
    
    await db.save_profile(profile)

async def personalize_search(user_id: str, base_results: List[Product]) -> List[Product]:
    """Rerank results based on user preferences"""
    profile = await db.get_profile(user_id)
    
    if not profile:
        return base_results  # No personalization for new users
    
    # Compute personalization score for each product
    for product in base_results:
        score = 0.0
        score += profile.preferred_categories.get(product.category, 0) * 0.3
        score += sum(profile.preferred_colors.get(c, 0) for c in product.colors) * 0.3
        score += profile.preferred_brands.get(product.brand, 0) * 0.2
        
        # Combine with base relevance score
        product.personalized_score = product.relevance_score * 0.7 + score * 0.3
    
    # Re-sort by personalized score
    return sorted(base_results, key=lambda p: p.personalized_score, reverse=True)
```



### 7. API Layer (FastAPI)

**Purpose**: Expose REST endpoints for search and conversational interaction

**Endpoint Specifications**:

**POST /api/v1/search**

Request:
```python
class SearchRequest(BaseModel):
    text_query: Optional[str] = None
    image_base64: Optional[str] = None
    filters: Optional[SearchFilters] = None
    limit: int = Field(default=5, ge=1, le=20)
    user_id: Optional[str] = None

class SearchFilters(BaseModel):
    category: Optional[str] = None
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    colors: Optional[List[str]] = None
    in_stock_only: bool = True
```

Response:
```python
class SearchResponse(BaseModel):
    query_id: str
    results: List[ProductRecommendation]
    total_found: int
    response_time_ms: int

class ProductRecommendation(BaseModel):
    product_id: str
    name: str
    price: float
    currency: str
    image_url: str
    stock_count: int
    relevance_score: float
    reasoning: ReasoningChain

class ReasoningChain(BaseModel):
    why_recommended: List[str]
    tradeoffs: List[str]
```

Implementation:
```python
@app.post("/api/v1/search", response_model=SearchResponse)
async def search_products(request: SearchRequest):
    start_time = time.time()
    
    # Validate inputs
    if not request.text_query and not request.image_base64:
        raise HTTPException(400, "Must provide text_query or image_base64")
    
    # Initialize agent state
    state = ShoppingState(
        user_query=request.text_query or "",
        image_data=decode_base64(request.image_base64) if request.image_base64 else None,
        budget_max=request.filters.max_price if request.filters else None,
        category=request.filters.category if request.filters else None,
        colors=request.filters.colors if request.filters else []
    )
    
    # Run agent workflow
    result = await agent.ainvoke(state)
    
    # Format response
    response = SearchResponse(
        query_id=generate_query_id(),
        results=result['final_recommendations'][:request.limit],
        total_found=len(result['filtered_products']),
        response_time_ms=int((time.time() - start_time) * 1000)
    )
    
    # Record interaction if user_id provided
    if request.user_id:
        for product in response.results:
            await record_interaction(request.user_id, product.product_id, "view", request.text_query)
    
    return response
```

**POST /api/v1/chat**

Request:
```python
class ChatRequest(BaseModel):
    session_id: str
    message: str
    image: Optional[str] = None  # base64
    user_id: Optional[str] = None
```

Response:
```python
class ChatResponse(BaseModel):
    session_id: str
    response_type: Literal["products", "clarification", "message"]
    message: str
    products: Optional[List[ProductRecommendation]] = None
    clarification_question: Optional[str] = None
    context: Dict[str, Any]
```

Implementation:
```python
@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    # Retrieve session state from Redis
    session_state = await redis.get(f"session:{request.session_id}")
    
    if session_state:
        state = ShoppingState(**json.loads(session_state))
        state['messages'].append(HumanMessage(content=request.message))
    else:
        state = ShoppingState(
            session_id=request.session_id,
            user_query=request.message,
            messages=[HumanMessage(content=request.message)]
        )
    
    # Add image if provided
    if request.image:
        state['image_data'] = decode_base64(request.image)
    
    # Run agent
    result = await agent.ainvoke(state)
    
    # Save session state
    await redis.setex(
        f"session:{request.session_id}",
        3600,  # 1 hour TTL
        json.dumps(result)
    )
    
    # Format response
    if result['step'] == 'done' and result['final_recommendations']:
        response = ChatResponse(
            session_id=request.session_id,
            response_type="products",
            message=f"Found {len(result['final_recommendations'])} products for you:",
            products=result['final_recommendations'],
            context=extract_context(result)
        )
    elif result['clarification_question']:
        response = ChatResponse(
            session_id=request.session_id,
            response_type="clarification",
            message=result['clarification_question'],
            clarification_question=result['clarification_question'],
            context=extract_context(result)
        )
    else:
        response = ChatResponse(
            session_id=request.session_id,
            response_type="message",
            message="I'm processing your request...",
            context=extract_context(result)
        )
    
    return response
```

**POST /api/v1/inventory/check**

Request:
```python
class InventoryCheckRequest(BaseModel):
    product_ids: List[str] = Field(min_items=1, max_items=100)
```

Response:
```python
class InventoryCheckResponse(BaseModel):
    inventory: Dict[str, int]
    timestamp: datetime
```

Implementation:
```python
@app.post("/api/v1/inventory/check", response_model=InventoryCheckResponse)
async def check_inventory_endpoint(request: InventoryCheckRequest):
    inventory = await check_inventory_cached(request.product_ids)
    
    return InventoryCheckResponse(
        inventory=inventory,
        timestamp=datetime.now()
    )
```



### 8. User Interface (Streamlit)

**Purpose**: Provide intuitive web interface for product search and discovery

**Key Components**:

```python
import streamlit as st
from PIL import Image
import base64

def main():
    st.set_page_config(page_title="Omni-Stylist", layout="wide")
    
    # Header
    st.title("🛍️ Omni-Stylist")
    st.subheader("Your AI Shopping Concierge")
    
    # Sidebar for constraints
    with st.sidebar:
        st.header("Search Preferences")
        
        category = st.selectbox(
            "Category",
            ["All", "Dress", "Jacket", "Pants", "Shoes", "Accessories"]
        )
        
        budget_max = st.slider(
            "Maximum Budget ($)",
            min_value=10,
            max_value=500,
            value=100,
            step=10
        )
        
        colors = st.multiselect(
            "Preferred Colors",
            ["Red", "Blue", "Green", "Black", "White", "Brown", "Gray", "Yellow"]
        )
        
        in_stock_only = st.checkbox("In Stock Only", value=True)
    
    # Main content area
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Text input
        query = st.text_input(
            "What are you looking for?",
            placeholder="e.g., blue dress for summer wedding under $100"
        )
        
        # Example queries
        st.caption("Try: 'hiking boots for rainy weather' or 'red leather jacket'")
    
    with col2:
        # Image upload
        uploaded_file = st.file_uploader(
            "Or upload inspiration image",
            type=["jpg", "jpeg", "png", "webp"]
        )
        
        if uploaded_file:
            image = Image.open(uploaded_file)
            st.image(image, caption="Your inspiration", width=200)
    
    # Search button
    if st.button("Search", type="primary"):
        if not query and not uploaded_file:
            st.error("Please provide a text query or upload an image")
        else:
            with st.spinner("Finding perfect matches..."):
                # Prepare request
                image_base64 = None
                if uploaded_file:
                    image_bytes = uploaded_file.read()
                    image_base64 = base64.b64encode(image_bytes).decode()
                
                # Call API
                response = search_api(
                    text_query=query,
                    image_base64=image_base64,
                    category=category if category != "All" else None,
                    max_price=budget_max,
                    colors=colors if colors else None,
                    in_stock_only=in_stock_only
                )
                
                # Display results
                display_results(response)

def display_results(response):
    """Display product recommendations with reasoning"""
    st.success(f"Found {response['total_found']} products in {response['response_time_ms']}ms")
    
    for product in response['results']:
        with st.container():
            col1, col2 = st.columns([1, 2])
            
            with col1:
                # Product image
                st.image(product['image_url'], width=200)
            
            with col2:
                # Product details
                st.subheader(product['name'])
                st.write(f"**${product['price']}** | {product['stock_count']} in stock")
                
                # Reasoning
                with st.expander("Why recommended?"):
                    for reason in product['reasoning']['why_recommended']:
                        st.write(f"✓ {reason}")
                    
                    if product['reasoning']['tradeoffs']:
                        st.write("**Tradeoffs:**")
                        for tradeoff in product['reasoning']['tradeoffs']:
                            st.write(f"⚠️ {tradeoff}")
                
                # Actions
                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button(f"View Details", key=f"view_{product['product_id']}"):
                        st.info("Opening product page...")
                with col_b:
                    if st.button(f"Add to Cart", key=f"cart_{product['product_id']}"):
                        st.success("Added to cart!")
            
            st.divider()

def search_api(text_query, image_base64, category, max_price, colors, in_stock_only):
    """Call FastAPI search endpoint"""
    import requests
    
    payload = {
        "text_query": text_query,
        "image_base64": image_base64,
        "filters": {
            "category": category,
            "max_price": max_price,
            "colors": colors,
            "in_stock_only": in_stock_only
        },
        "limit": 5
    }
    
    response = requests.post("http://backend:8000/api/v1/search", json=payload)
    return response.json()

if __name__ == "__main__":
    main()
```

**Alternative: Chainlit Interface**

```python
import chainlit as cl
from chainlit.input_widget import Select, Slider

@cl.on_chat_start
async def start():
    # Initialize session
    cl.user_session.set("session_id", generate_session_id())
    
    # Welcome message
    await cl.Message(
        content="👋 Hi! I'm your AI shopping concierge. Tell me what you're looking for, or upload an inspiration photo!"
    ).send()
    
    # Settings
    settings = await cl.ChatSettings(
        [
            Select(
                id="category",
                label="Category",
                values=["All", "Dress", "Jacket", "Pants", "Shoes", "Accessories"],
                initial_value="All"
            ),
            Slider(
                id="budget",
                label="Maximum Budget ($)",
                initial=100,
                min=10,
                max=500,
                step=10
            )
        ]
    ).send()

@cl.on_message
async def main(message: cl.Message):
    session_id = cl.user_session.get("session_id")
    settings = cl.user_session.get("chat_settings")
    
    # Handle image attachments
    image_base64 = None
    if message.elements:
        for element in message.elements:
            if isinstance(element, cl.Image):
                image_base64 = element.content
    
    # Call chat API
    response = await chat_api(
        session_id=session_id,
        message=message.content,
        image=image_base64,
        budget=settings["budget"],
        category=settings["category"]
    )
    
    # Display response
    if response['response_type'] == "products":
        await cl.Message(content=response['message']).send()
        
        for product in response['products']:
            # Create product card
            elements = [
                cl.Image(url=product['image_url'], name=product['name'], size="medium")
            ]
            
            reasoning = "\n".join([f"✓ {r}" for r in product['reasoning']['why_recommended']])
            
            await cl.Message(
                content=f"**{product['name']}** - ${product['price']}\n\n{reasoning}",
                elements=elements
            ).send()
    
    elif response['response_type'] == "clarification":
        await cl.Message(content=response['clarification_question']).send()
```



## Data Models

### Product Catalog Schema

```python
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from enum import Enum
from datetime import datetime

class Category(str, Enum):
    DRESS = "dress"
    JACKET = "jacket"
    PANTS = "pants"
    SHOES = "shoes"
    ACCESSORIES = "accessories"

class Season(str, Enum):
    SPRING = "spring"
    SUMMER = "summer"
    FALL = "fall"
    WINTER = "winter"
    ALL_SEASON = "all-season"

class Product(BaseModel):
    id: str = Field(pattern=r'^PROD-\d{5}$')
    name: str = Field(min_length=10, max_length=100)
    category: Category
    price: float = Field(ge=10, le=500)
    currency: str = "USD"
    
    colors: List[str] = Field(min_items=1, max_items=5)
    materials: List[str] = Field(min_items=1)
    occasions: List[str] = []
    season: Season
    style_tags: List[str] = Field(min_items=2)
    
    description: str = Field(min_length=50, max_length=500)
    image_url: str
    stock_count: int = Field(ge=0, le=200)
    brand: str = Field(min_length=3, max_length=50)
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    @validator('price')
    def price_must_be_realistic(cls, v):
        if v < 10 or v > 500:
            raise ValueError('Price must be between $10 and $500')
        return round(v, 2)
    
    @validator('colors')
    def colors_must_be_valid(cls, v):
        valid_colors = {"red", "blue", "green", "black", "white", "brown", 
                       "gray", "yellow", "orange", "purple", "pink", "navy"}
        for color in v:
            if color.lower() not in valid_colors:
                raise ValueError(f'Invalid color: {color}')
        return v
```

### Search Intent Schema

```python
class SearchIntent(BaseModel):
    occasion: Optional[str] = None
    season: Optional[str] = None
    category: Optional[str] = None
    budget_min: Optional[float] = Field(None, ge=0)
    budget_max: Optional[float] = Field(None, ge=0)
    colors: List[str] = []
    materials: List[str] = []
    style_preferences: List[str] = []
    weather_context: Optional[str] = None
    activity: Optional[str] = None
    
    @validator('budget_max')
    def budget_max_must_exceed_min(cls, v, values):
        if v and values.get('budget_min') and v < values['budget_min']:
            raise ValueError('budget_max must be >= budget_min')
        return v
```

### Recommendation Schema

```python
class ReasoningChain(BaseModel):
    why_recommended: List[str] = Field(min_items=1)
    tradeoffs: List[str] = []
    similarity_score: float = Field(ge=0, le=1)
    constraint_satisfaction: Dict[str, bool]

class ProductRecommendation(BaseModel):
    product_id: str
    name: str
    price: float
    currency: str
    image_url: str
    stock_count: int
    relevance_score: float = Field(ge=0, le=1)
    reasoning: ReasoningChain
    
    # Optional personalization
    personalized_score: Optional[float] = None
    user_affinity: Optional[float] = None
```

### User Profile Schema

```python
class Interaction(BaseModel):
    timestamp: datetime
    product_id: str
    action: Literal["view", "click", "purchase", "add_to_cart"]
    query_context: str
    session_id: str

class UserProfile(BaseModel):
    user_id: str
    created_at: datetime
    last_active: datetime
    
    interaction_history: List[Interaction] = []
    
    # Learned preferences (normalized weights)
    preferred_categories: Dict[str, float] = {}
    preferred_colors: Dict[str, float] = {}
    preferred_brands: Dict[str, float] = {}
    preferred_price_range: Optional[tuple[float, float]] = None
    
    # Embedding representation of style
    style_embedding: Optional[List[float]] = None
    
    # Metadata
    total_searches: int = 0
    total_purchases: int = 0
    conversion_rate: float = 0.0
```

### API Request/Response Schemas

```python
class SearchFilters(BaseModel):
    category: Optional[str] = None
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    colors: Optional[List[str]] = None
    materials: Optional[List[str]] = None
    occasions: Optional[List[str]] = None
    in_stock_only: bool = True

class SearchRequest(BaseModel):
    text_query: Optional[str] = Field(None, min_length=1, max_length=500)
    image_base64: Optional[str] = None
    filters: Optional[SearchFilters] = None
    limit: int = Field(default=5, ge=1, le=20)
    user_id: Optional[str] = None
    
    @validator('text_query', 'image_base64')
    def at_least_one_input(cls, v, values):
        if not v and not values.get('image_base64'):
            raise ValueError('Must provide text_query or image_base64')
        return v

class SearchResponse(BaseModel):
    query_id: str
    results: List[ProductRecommendation]
    total_found: int
    response_time_ms: int
    cached: bool = False

class ErrorResponse(BaseModel):
    error: str
    detail: str
    timestamp: datetime
    request_id: str
```



---

## AWS Deployment Architecture

### Infrastructure as Code (AWS CDK)

```python
from aws_cdk import (
    Stack,
    aws_lambda as lambda_,
    aws_apigateway as apigw,
    aws_s3 as s3,
    aws_cloudfront as cloudfront,
    aws_opensearchservice as opensearch,
    aws_elasticache as elasticache,
    aws_ecs as ecs,
    aws_ec2 as ec2,
    Duration,
)

class OmniStylistStack(Stack):
    def __init__(self, scope, id, **kwargs):
        super().__init__(scope, id, **kwargs)
        
        # VPC for private resources
        vpc = ec2.Vpc(self, "OmniStylistVPC",
            max_azs=2,
            nat_gateways=1
        )
        
        # S3 bucket for product images
        image_bucket = s3.Bucket(self, "ProductImages",
            versioned=False,
            public_read_access=False,
            lifecycle_rules=[
                s3.LifecycleRule(
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90)
                        )
                    ]
                )
            ]
        )
        
        # CloudFront distribution
        distribution = cloudfront.Distribution(self, "ImageCDN",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3Origin(image_bucket),
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                compress=True
            )
        )
        
        # OpenSearch domain
        opensearch_domain = opensearch.Domain(self, "ProductVectorDB",
            version=opensearch.EngineVersion.OPENSEARCH_2_11,
            capacity=opensearch.CapacityConfig(
                data_node_instance_type="t3.small.search",
                data_nodes=1
            ),
            ebs=opensearch.EbsOptions(
                volume_size=20,
                volume_type=ec2.EbsDeviceVolumeType.GP3
            ),
            vpc=vpc,
            zone_awareness=opensearch.ZoneAwarenessConfig(
                enabled=False
            )
        )
        
        # ElastiCache Redis
        redis_cluster = elasticache.CfnCacheCluster(self, "SearchCache",
            cache_node_type="cache.t3.micro",
            engine="redis",
            num_cache_nodes=1,
            vpc_security_group_ids=[vpc.vpc_default_security_group]
        )
        
        # Lambda function for intent extraction
        intent_lambda = lambda_.Function(self, "IntentExtractor",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="intent.handler",
            code=lambda_.Code.from_asset("lambda/intent"),
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "BEDROCK_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
                "OPENSEARCH_ENDPOINT": opensearch_domain.domain_endpoint
            }
        )
        
        # API Gateway
        api = apigw.RestApi(self, "OmniStylistAPI",
            rest_api_name="Omni-Stylist API",
            description="AI Shopping Concierge API",
            deploy_options=apigw.StageOptions(
                throttling_rate_limit=1000,
                throttling_burst_limit=2000
            )
        )
        
        # API endpoints
        search = api.root.add_resource("search")
        search.add_method("POST", 
            apigw.LambdaIntegration(intent_lambda)
        )
```

### Deployment Steps

#### 1. Prerequisites
```bash
# Install AWS CDK
npm install -g aws-cdk

# Install Python dependencies
pip install aws-cdk-lib constructs boto3

# Configure AWS credentials
aws configure
```

#### 2. Deploy Infrastructure
```bash
# Bootstrap CDK (first time only)
cdk bootstrap aws://ACCOUNT-ID/REGION

# Synthesize CloudFormation template
cdk synth

# Deploy stack
cdk deploy OmniStylistStack

# Outputs will include:
# - API Gateway URL
# - CloudFront distribution URL
# - OpenSearch endpoint
```

#### 3. Initialize Data
```bash
# Generate synthetic product catalog
python scripts/generate_catalog.py --count 200

# Upload images to S3
aws s3 sync ./data/images s3://BUCKET-NAME/products/images/

# Index products in OpenSearch
python scripts/index_products.py \
  --opensearch-endpoint ENDPOINT \
  --catalog ./data/products.json
```

#### 4. Deploy Application
```bash
# Build and push Docker image to ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin ACCOUNT.dkr.ecr.us-east-1.amazonaws.com

docker build -t omni-stylist-api .
docker tag omni-stylist-api:latest ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/omni-stylist-api:latest
docker push ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/omni-stylist-api:latest

# Deploy to ECS Fargate
aws ecs update-service \
  --cluster omni-stylist-cluster \
  --service api-service \
  --force-new-deployment
```

#### 5. Verify Deployment
```bash
# Test API endpoint
curl -X POST https://API-GATEWAY-URL/search \
  -H "Content-Type: application/json" \
  -d '{
    "text_query": "blue dress for summer wedding under $100",
    "limit": 5
  }'

# Check CloudWatch logs
aws logs tail /aws/lambda/IntentExtractor --follow

# Monitor metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/ApiGateway \
  --metric-name Latency \
  --dimensions Name=ApiName,Value=Omni-Stylist \
  --start-time 2026-02-07T00:00:00Z \
  --end-time 2026-02-07T23:59:59Z \
  --period 3600 \
  --statistics Average
```

### Cost Optimization Strategy

#### Estimated AWS Costs (Hackathon Period - 3 Days)

| Service | Configuration | Estimated Cost |
|---------|--------------|----------------|
| **Amazon Bedrock** | Claude 3 Sonnet: 1000 requests/day | $6.00 |
| | Titan Embeddings: 5000 requests/day | $0.50 |
| **OpenSearch** | t3.small.search, 1 node, 20GB | $2.40 |
| **ElastiCache** | cache.t3.micro, 1 node | $0.50 |
| **Lambda** | 10,000 invocations, 512MB, 5s avg | $0.20 |
| **API Gateway** | 10,000 requests | $0.04 |
| **S3** | 10GB storage, 50GB transfer | $0.50 |
| **CloudFront** | 50GB data transfer | $4.25 |
| **CloudWatch** | Logs and metrics | $1.00 |
| **Data Transfer** | Inter-service communication | $0.50 |
| **Total** | | **~$15.89** |

#### Cost Optimization Techniques

1. **Caching Strategy**
   - Cache Bedrock responses for identical queries (5 min TTL)
   - Cache embeddings indefinitely (immutable)
   - Target 70% cache hit rate → reduces Bedrock costs by 70%

2. **Request Batching**
   - Batch embedding generation (up to 25 items per request)
   - Reduces API calls by 25x

3. **Lambda Optimization**
   - Use Lambda SnapStart for faster cold starts
   - Right-size memory allocation (512MB vs 1024MB)
   - Reduce timeout to minimum required

4. **OpenSearch Optimization**
   - Use t3.small instead of m5.large (80% cost reduction)
   - Single node for demo (no replica overhead)
   - Disable unnecessary features (alerting, SQL)

5. **S3 Lifecycle Policies**
   - Transition old logs to Glacier after 30 days
   - Delete temporary files after 7 days

6. **Free Tier Utilization**
   - Lambda: 1M free requests/month
   - API Gateway: 1M free requests/month
   - CloudWatch: 10 custom metrics free
   - S3: 5GB free storage

7. **Budget Alerts**
   ```bash
   aws budgets create-budget \
     --account-id ACCOUNT-ID \
     --budget file://budget.json \
     --notifications-with-subscribers file://notifications.json
   ```

### Monitoring and Observability

#### CloudWatch Dashboard

```python
dashboard = cloudwatch.Dashboard(self, "OmniStylistDashboard",
    dashboard_name="Omni-Stylist-Metrics"
)

dashboard.add_widgets(
    cloudwatch.GraphWidget(
        title="API Latency",
        left=[
            api_latency_metric.with_stat("Average"),
            api_latency_metric.with_stat("p95")
        ]
    ),
    cloudwatch.GraphWidget(
        title="Error Rate",
        left=[error_rate_metric]
    ),
    cloudwatch.SingleValueWidget(
        title="Total Requests Today",
        metrics=[request_count_metric]
    ),
    cloudwatch.GraphWidget(
        title="Bedrock API Costs",
        left=[bedrock_cost_metric]
    )
)
```

#### Key Metrics to Track

1. **Performance Metrics**
   - API response time (P50, P95, P99)
   - OpenSearch query latency
   - Lambda cold start frequency
   - Cache hit/miss ratio

2. **Business Metrics**
   - Total searches per day
   - Conversion rate (search → click)
   - Average products per search
   - User session duration

3. **Cost Metrics**
   - Bedrock API spend per day
   - Total AWS cost per search
   - Cost per conversion
   - Budget utilization percentage

4. **Error Metrics**
   - API error rate by endpoint
   - Lambda timeout rate
   - OpenSearch connection errors
   - Bedrock throttling events

#### Alarms Configuration

```python
# High latency alarm
high_latency_alarm = cloudwatch.Alarm(self, "HighLatencyAlarm",
    metric=api_latency_metric,
    threshold=3000,  # 3 seconds
    evaluation_periods=2,
    datapoints_to_alarm=2,
    alarm_description="API latency exceeded 3 seconds"
)

# High error rate alarm
error_rate_alarm = cloudwatch.Alarm(self, "ErrorRateAlarm",
    metric=error_rate_metric,
    threshold=1,  # 1%
    evaluation_periods=1,
    alarm_description="Error rate exceeded 1%"
)

# Cost alarm
cost_alarm = cloudwatch.Alarm(self, "CostAlarm",
    metric=daily_cost_metric,
    threshold=20,  # $20/day
    evaluation_periods=1,
    alarm_description="Daily cost exceeded budget"
)
```

### Security Best Practices

1. **IAM Roles and Policies**
   - Least privilege access for Lambda functions
   - Service-specific roles (Lambda, ECS, OpenSearch)
   - No hardcoded credentials

2. **Network Security**
   - OpenSearch in private VPC subnet
   - Security groups restrict access to known sources
   - API Gateway with API keys or Cognito auth

3. **Data Encryption**
   - S3 bucket encryption at rest (AES-256)
   - OpenSearch encryption at rest and in transit
   - Secrets Manager for sensitive data

4. **API Security**
   - Rate limiting (1000 req/sec)
   - Request validation
   - CORS configuration
   - API key rotation

5. **Monitoring and Auditing**
   - CloudTrail for API audit logs
   - VPC Flow Logs for network monitoring
   - GuardDuty for threat detection

---

## Hackathon-Specific Implementation Guide

### Day 1: Core MVP (8 hours)

**Hour 1-2: AWS Setup**
- Create AWS account and configure credentials
- Deploy basic CDK stack (S3, Lambda, API Gateway)
- Set up Bedrock access and test API calls

**Hour 3-4: Data Generation**
- Generate 200-item synthetic product catalog
- Create embeddings using Bedrock Titan
- Upload to S3 and index in OpenSearch

**Hour 5-6: Basic Search**
- Implement text search Lambda function
- Connect to Bedrock for intent extraction
- Query OpenSearch for vector similarity

**Hour 7-8: Simple UI**
- Create Streamlit app with text input
- Display search results with images
- Deploy to ECS or EC2

### Day 2: Enhanced Features (8 hours)

**Hour 1-3: Multimodal Search**
- Add image upload to UI
- Implement CLIP encoding (SageMaker or local)
- Combine text + image embeddings

**Hour 4-5: Agentic Workflow**
- Implement LangGraph with 3 nodes
- Add budget filtering logic
- Generate reasoning explanations

**Hour 6-7: Inventory Integration**
- Create mock inventory API
- Add stock checking to workflow
- Display availability in UI

**Hour 8: Polish**
- Add example queries
- Improve UI styling
- Test end-to-end scenarios

### Day 3: Demo Preparation (4-8 hours)

**Hour 1-2: Demo Scenarios**
- Script 3 compelling demos
- Prepare test queries and images
- Practice presentation flow

**Hour 3-4: Documentation**
- Create architecture diagram
- Document AWS services used
- Write README with setup instructions

**Hour 5-6: Video Recording**
- Record 3-minute demo video
- Show key differentiators
- Highlight AWS integration

**Hour 7-8: Final Testing**
- End-to-end testing
- Performance optimization
- Cost verification

### Critical Success Factors

1. **Focus on Differentiators**
   - Multimodal search (text + image)
   - Inventory awareness (no out-of-stock)
   - Transparent reasoning (explainable AI)

2. **AWS Integration Showcase**
   - Clearly label AWS services in UI
   - Include architecture diagram in presentation
   - Demonstrate cost optimization

3. **Working Demo**
   - Prioritize functionality over perfection
   - Have fallback plans for failures
   - Test thoroughly before presentation

4. **Clear Value Proposition**
   - 35% conversion uplift
   - 10x faster than traditional search
   - Zero stockout frustration

### Common Pitfalls to Avoid

1. **Over-engineering**: Don't build features not needed for demo
2. **Bedrock Limits**: Test API quotas early, have OpenAI fallback
3. **Cold Starts**: Warm up Lambda functions before demo
4. **Cost Overruns**: Monitor spending daily, set budget alerts
5. **Data Quality**: Ensure synthetic catalog is realistic and diverse
