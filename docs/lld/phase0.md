# Phase 0 LLD: RAG Platform Foundation

## 1. System Architecture Overview

The system follows a **decoupled, micro-modular architecture**.

- **Synchronous Flow:** API $\rightarrow$ Orchestrator $\rightarrow$ Services (for real-time RAG queries).
- **Asynchronous Flow:** Ingestion $\rightarrow$ Kafka $\rightarrow$ ETL $\rightarrow$ Storage (for document processing).

### Technology Stack Summary

| Layer                 | Technology                            |
| :-------------------- | :------------------------------------ |
| **API Gateway / Web** | FastAPI (Python)                      |
| **Message Broker**    | Kafka                                 |
| **Vector Database**   | Qdrant                                |
| **Graph Database**    | Neo4j                                 |
| **Metadata Store**    | PostgreSQL (with SQLAlchemy/SQLModel) |
| **Cache**             | Redis                                 |
| **Object Store**      | MinIO (S3 compatible)                 |
| **Embeddings**        | BGE / OpenAI                          |
| **LLM**               | OpenAI / Llama 3                      |
| **Observability**     | Prometheus, Grafana, OpenTelemetry    |
| **Deployment**        | Kubernetes, Terraform, Docker         |

---

## 2. Project Directory Structure

```text
rag-platform/
├── api/                        # FastAPI Endpoints & Request Validation
│   ├── v1/                    # Versioned API routes
│   ├── dependencies.py        # Auth, DB sessions, etc.
│   └── middleware.py          # Logging, CORS, Rate Limiting
├── orchestrator/               # The "Brain" - manages RAG workflows
│   ├── engines/               # Logic for choosing retrieval paths
│   ├── prompts/               # Prompt templates & versioning
│   └── workflow.py            # State machine for query execution
├── services/                   # Independent logic modules
│   ├── embedding/             # Embedding generation & model management
│   ├── retrieval/             # Vector, Hybrid, Graph logic
│   ├── reranker/              # Cross-encoder/Listwise ranking
│   └── llm/                   # LLM providers, streaming, & token counts
├── ingestion/                 # Data Pipeline
│   ├── ingestion-service/     # Entry point for files/URLs
│   └── etl/                   # Chunking, NER, Relationship Extraction
├── storage/                   # Data Access Layer (DAL)
│   ├── vector/                # Qdrant wrappers
│   ├── graph/                 # Neo4j Cypher query builders
│   └── metadata/              # Postgres models & migrations
├── shared/                    # Cross-cutting concerns
│   ├── schemas/               # Pydantic models & Protobuf definitions
│   ├── clients/               # Singleton clients for Kafka, Redis, DBs
│   ├── configs/               # Environment & App configurations
│   └── utils/                 # Logging, Tracing, Helpers
├── infra/                     # DevOps
│   ├── docker/                # Dockerfiles & Compose
│   ├── kubernetes/            # Helm charts & Manifests
│   └── terraform/             # IaC for Cloud resources
├── scripts/                   # Migration & Seed scripts
└── requirements.txt
```

## Data Contracts & Communication

Every request/response between the **Orchestrator** and **Services** must use shared schemas (Pydantic for sync, Protobuf for high-performance/async).

### Core Schema Examples:

- **QueryRequest**: `{user_id, query_text, filters, session_id}`
- **RetrievalResult**: `{chunk_id, content, score, metadata, source_uri}`
- **LLMResponse**: `{completion, tokens_used, model_id, latency}`

## Logging & Error Handling

- **Logging Format:** JSON (Standard for ELK/Grafana).
  - **Fields:** `timestamp`, `request_id`, `user_id`, `level`, `message`, `trace_id`.
- **Error Handling:** Global Exception Handler in FastAPI.
- **Standard Codes:**
  - `400`: Validation Error (Pydantic)
  - `401`: Auth Failure
  - `429`: Rate Limit (Redis)
  - `500`: Internal (Orchestrator failure)
  - `503`: Downstream Timeout (LLM/VectorDB)

## Component Specifications

### 4.1 Shared Layer (The Foundation)

- **Clients:** Every external service (Redis, Qdrant, Kafka) must have a wrapper in `shared/clients/`. This allows switching from, e.g., Qdrant to Milvus, by changing only one file.
- **Configs:** Use Pydantic Settings to manage `.env` variables.

### 4.2 API Layer

- **Auth:** JWT-based authentication.
- **Endpoints:**
  - `/v1/query`: Standard RAG query.
  - `/v1/ingest`: Upload document (triggers Kafka message).
  - `/v1/status`: Check ingestion job status via `request_id`.

### 4.3 Orchestrator

The Orchestrator receives a `QueryRequest` and:

1. Validates the user session.
2. Calls `embedding_service` to turn text into vectors.
3. Calls `retrieval_service` to get candidate chunks.
4. Calls `reranker_service` (optional/conditional).
5. Constructs the final prompt using `orchestrator/prompts/`.
6. Calls `llm_service` and streams the response back.

### 4.4 Ingestion & ETL

- **Ingestion Service:** Receives a file $\rightarrow$ Stores in MinIO $\rightarrow$ Pushes message to Kafka.
- **ETL Service:** Consumes Kafka $\rightarrow$ Fetches from MinIO $\rightarrow$ Chunks $\rightarrow$ Calls `embedding_service` $\rightarrow$ Writes to `storage/vector` and `storage/metadata`.

## Infrastructure & Observability

- **Tracing:** OpenTelemetry must be initialized in the `shared/` layer to track a request from API $\rightarrow$ Orchestrator $\rightarrow$ LLM.
- **Metrics:** Prometheus metrics for:
  - `inference_latency_seconds`
  - `embedding_generation_time`
  - `vector_search_hit_rate`
  - `token_usage_count`

## Phase 0 Success Criteria

- [ ] Project structure created with all folders.
- [ ] Docker Compose setup with Postgres, Redis, Qdrant, and Kafka.
- [ ] Shared Client classes for all 3 databases working.
- [ ] Pydantic schemas defined for Query and Document.
- [ ] Centralized Logging and OpenTelemetry tracing active.
- [ ] A "Hello World" flow: API $\rightarrow$ Orchestrator $\rightarrow$ Mock LLM Response.
