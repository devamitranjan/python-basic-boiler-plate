This Low-Level Design (LLD) focuses on **Phase 8: Governance**. This phase transforms a functional RAG system into an enterprise-grade platform by adding observability, quality gates, cost controls, and experimentation capabilities.

---

# Low-Level Design (LLD): Governance & Evaluation Layer

## 1. Overview

The Governance Layer provides the "Control Plane" for the RAG platform. It ensures that every interaction is measurable, every prompt is versioned, every model is audited, and every dollar spent is tracked. It interacts primarily with the **Orchestrator** and **LLM Services** to intercept requests/responses and record metadata.

## 2. System Architecture (Governance Scope)

The Governance layer consists of five core sub-modules:

1.  **Eval Engine**: Automated RAG evaluation (RAGAS/TruLens style).
2.  **Registry Services**: Versioning for Prompts and Models.
3.  **Experimentation Engine**: A/B testing and traffic splitting.
4.  **Cost & Telemetry**: Real-time token and latency tracking.
5.  **Feedback Loop**: Capturing and processing human-in-the-loop signals.

## 3. Data Models (PostgreSQL / Metadata Store)

### 3.1 Prompt Registry

```sql
CREATE TABLE prompt_registry (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL, -- e.g., "document_summarizer"
    description TEXT,
    version INT NOT NULL,
    template_content TEXT NOT NULL, -- The actual prompt with {context} variables
    config JSONB, -- {"temperature": 0.7, "top_p": 1.0, "max_tokens": 512}
    status VARCHAR(50), -- "production", "staging", "deprecated"
    created_at TIMESTAMP DEFAULT NOW()
);
```

### 3.2 Model Registry

```sql
CREATE TABLE model_registry (
    id UUID PRIMARY KEY,
    model_name VARCHAR(255) NOT NULL, -- e.g., "gpt-4o", "llama-3-70b"
    provider VARCHAR(50), -- "openai", "anthropic", "vllm"
    embedding_dim INT,
    cost_per_1k_tokens_input FLOAT,
    cost_per_1k_tokens_output FLOAT,
    is_active BOOLEAN DEFAULT TRUE,
    metadata JSONB -- {"max_context": 128000, "latency_p99": 450}
);
```

### 3.3 Evaluation Results

```sql
CREATE TABLE evaluation_runs (
    id UUID PRIMARY KEY,
    dataset_id VARCHAR(100),
    prompt_id UUID REFERENCES prompt_registry(id),
    model_id UUID REFERENCES model_registry(id),
    run_timestamp TIMESTAMP DEFAULT NOW(),
    metrics JSONB -- {"faithfulness": 0.92, "precision": 0.88, "recall": 0.85, "hallucination_rate": 0.02}
);
```

### 3.4 Feedback & Analytics

```sql
CREATE TABLE user_feedback (
    id UUID PRIMARY KEY,
    request_id UUID, -- Link to Orchestrator trace ID
    user_id VARCHAR(255),
    rating INT, -- 1 (thumbs down) to 5 (thumbs up)
    comment TEXT,
    retrieval_quality_score FLOAT, -- Calculated by governance engine
    created_at TIMESTAMP DEFAULT NOW()
);
```

## 4. API Specifications

### 4.1 Prompt Management

| Endpoint                 | Method | Description                       |
| :----------------------- | :----- | :-------------------------------- |
| `/prompts`               | GET    | List all prompts                  |
| `/prompts/{id}`          | GET    | Get specific prompt and version   |
| `/prompts`               | POST   | Create new prompt version         |
| `/prompts/{id}/activate` | POST   | Promote a version to "production" |

### 4.2 Evaluation Engine

| Endpoint        | Method | Description                                                   |
| :-------------- | :----- | :------------------------------------------------------------ |
| `/eval/run`     | POST   | Trigger a batch eval (Input: Dataset ID, Model ID, Prompt ID) |
| `/eval/results` | GET    | Fetch results for a specific run                              |

### 4.3 Analytics & Cost

| Endpoint              | Method | Description                                     |
| :-------------------- | :----- | :---------------------------------------------- |
| `/analytics/cost`     | GET    | Get total cost breakdown (Tokens/Provider/Date) |
| `/analytics/feedback` | GET    | Get aggregated user feedback metrics            |

## 5. Component Logic & Workflow

### 5.1 The "Judge" Workflow (Evaluation)

To calculate **Faithfulness** and **Hallucination**:

1.  **Input**: A set of `(Question, Context, Answer)` triplets from a golden dataset.
2.  **Execution**:
    - Pass `Context` and `Answer` to a "Judge LLM".
    - **Prompt**: "Given the context, does the answer contain information not present in the context? Answer Yes/No and provide a score 0-1."
3.  **Aggregation**: Average scores across the dataset to produce a "Quality Score" for a specific Prompt/Model combination.

### 5.2 The Experimentation Middleware

When the Orchestrator calls the LLM service:

1.  **Interceptor**: Checks the `Experimentation Engine` for active A/B tests.
2.  **Traffic Split**: If `Experiment_A` is active (10% Traffic), the engine returns `Model_B` instead of the default `Model_A`.
3.  **Tracking**: The Orchestrator tags the request with `experiment_id`.
4.  **Comparison**: Feedback and Latency metrics are grouped by `experiment_id` in Grafana.

### 5.3 Cost Tracking Middleware

Implemented in the `llm/` service:

1.  **Pre-call**: Log `request_id` and `prompt_id`.
2.  **Post-call**: Extract `usage` object from provider response (e.g., OpenAI's `prompt_tokens`, `completion_tokens`).
3.  **Async Write**: Push usage data to a Kafka topic (or Redis stream) to be consumed by the `Cost Analytics` worker.

## 6. Observability Requirements (Prometheus/Grafana)

### 6.1 Key Performance Indicators (KPIs)

- **TTFT (Time to First Token)**: Latency measurement.
- **Tokens Per Second (TPS)**: Throughput measurement.
- **Cost Per Request**: `(Input Tokens * Cost_In) + (Output Tokens * Cost_Out)`.
- **Faithfulness Score**: Trend line of RAG accuracy over time.

### 6.2 Alerting Rules

- **High Hallucination**: Alert if Faithfulness score drops below 0.8 in production.
- **Cost Spike**: Alert if daily spend exceeds $X.
- **Latency Degradation**: Alert if P99 latency exceeds 3 seconds.

## 7. Integration Points with Previous Phases

- **Phase 1 (Basic RAG)**: Provides the core flow that Governance monitors.
- **Phase 4 (AI Processing)**: Governance provides the "Prompt Registry" that the Prompt Builder queries.
- **Phase 7 (Knowledge Graph)**: Governance evaluates the "Faithfulness" of Graph-based retrievals specifically.
