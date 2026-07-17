```code
graph TB

%% =====================================================
%% 4. KNOWLEDGE LAYER (Defined first to allow references)
%% =====================================================
subgraph L4["4. Knowledge Layer"]
    VDB[("Vector Store")]
    GDB[("Graph Database")]
    TGDB[("Temporal Graph Store")]
    META[("Metadata Store")]
    SUMMARY[("Community Summaries")]
    CACHE[("Semantic Cache")]
end

%% =====================================================
%% USERS
%% =====================================================
USER([Users / Applications])

%% =====================================================
%% 1. API & ORCHESTRATION
%% =====================================================
subgraph L1["1. API & Orchestration Layer"]
    API["API Gateway"]
    AUTH["Authentication / Authorization"]
    ORCH["RAG Orchestrator"]
end

USER --> API
API --> AUTH
AUTH --> ORCH

%% =====================================================
%% 2. RETRIEVAL STRATEGY LAYER
%% =====================================================
subgraph L2["2. Retrieval Strategy Layer"]
    ROUTER["Retrieval Strategy Router"]
    VECTOR["Vector Retriever"]
    HYBRID["Hybrid Retriever"]
    PARENT["Parent-Child Retriever"]
    GRAPH["Graph Retriever"]
    TEMP["Temporal Retriever"]
    STAR["STAR / Rule Propagation Retriever"]
end

ORCH --> ROUTER
ROUTER --> VECTOR
ROUTER --> HYBRID
ROUTER --> PARENT
ROUTER --> GRAPH
ROUTER --> TEMP
ROUTER --> STAR

%% =====================================================
%% 3. AI PROCESSING LAYER
%% =====================================================
subgraph L3["3. AI Processing Layer"]
    EMBED["Embedding Service"]
    RERANK["Reranking Service"]
    PROMPT["Prompt Builder"]
    LLM["LLM Service"]
end

VECTOR --> EMBED
EMBED --> VDB
HYBRID --> VDB
HYBRID --> META
PARENT --> VDB
PARENT --> META
GRAPH --> GDB
TEMP --> TGDB
STAR --> GDB
STAR --> SUMMARY

VDB --> RERANK
GDB --> RERANK
TGDB --> RERANK
SUMMARY --> RERANK
RERANK --> PROMPT
PROMPT --> LLM
LLM --> ORCH
ORCH --> API

%% =====================================================
%% 5. INGESTION & INDEXING
%% =====================================================
subgraph L5["5. Ingestion & Indexing"]
    SOURCE["External Sources"]
    CHANGE["Change Detector"]
    QUEUE["Kafka / RabbitMQ"]
    INGEST["Ingestion Orchestrator"]
    VETL["Vector ETL"]
    GETL["Graph ETL"]
    TETL["Temporal ETL"]
end

SOURCE --> CHANGE
CHANGE --> QUEUE
QUEUE --> INGEST
INGEST --> VETL
INGEST --> GETL
INGEST --> TETL
VETL --> EMBED
VETL --> META
GETL --> GDB
GETL --> SUMMARY
TETL --> TGDB

%% =====================================================
%% 6. AI GOVERNANCE & OBSERVABILITY
%% =====================================================
subgraph L6["6. AI Governance & Observability"]
    EVAL["Evaluation Engine"]
    MON["Monitoring & Metrics"]
    FEEDBACK["User Feedback"]
    MODEL["Model Registry"]
    PROMPTREG["Prompt Registry"]
    EXP["Experimentation / A-B Testing"]
    COST["Cost & Token Analytics"]
    AUDIT["Audit Logs"]
    POLICY["Guardrails / Policy Engine"]
    DASH["Analytics Dashboard"]
end

ROUTER -.Telemetry.-> MON
RERANK -.Metrics.-> MON
LLM -.Latency / Tokens.-> COST
LLM -.Evaluation.-> EVAL
PROMPT -.Version.-> PROMPTREG
EMBED -.Model Version.-> MODEL
API -.User Feedback.-> FEEDBACK
ORCH -.Audit Events.-> AUDIT
POLICY -.Validate Prompt.-> PROMPT
POLICY -.Validate Response.-> LLM

MON --> DASH
EVAL --> DASH
FEEDBACK --> DASH
EXP --> DASH
COST --> DASH
AUDIT --> DASH

%% =====================================================
%% 7. PLATFORM & INFRASTRUCTURE
%% =====================================================
subgraph L7["7. Platform & Infrastructure"]
    K8S["Kubernetes"]
    SERVICE["Service Mesh"]
    SECRETS["Secrets Management"]
    IAM["IAM / RBAC"]
    CI["CI/CD"]
    LOG["Central Logging"]
    TRACE["Distributed Tracing"]
    AUTOSCALE["Auto Scaling"]
end

%% =====================================================
%% STYLING
%% =====================================================
classDef service fill:#F8F9FA,stroke:#333,stroke-width:2px;
classDef storage fill:#E3F2FD,stroke:#1565C0,stroke-width:2px,stroke-dasharray:5 5;
classDef governance fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px;
classDef pipeline fill:#FFF8E1,stroke:#F9A825,stroke-width:2px;
classDef infra fill:#ECEFF1,stroke:#546E7A,stroke-width:2px;

class API,AUTH,ORCH,ROUTER,VECTOR,HYBRID,PARENT,GRAPH,TEMP,STAR,EMBED,RERANK,PROMPT,LLM,INGEST,VETL,GETL,TETL service;
class VDB,GDB,TGDB,META,SUMMARY,CACHE storage;
class EVAL,MON,FEEDBACK,MODEL,PROMPTREG,EXP,COST,AUDIT,POLICY,DASH governance;
class QUEUE pipeline;
class K8S,SERVICE,SECRETS,IAM,CI,LOG,TRACE,AUTOSCALE infra;

```
