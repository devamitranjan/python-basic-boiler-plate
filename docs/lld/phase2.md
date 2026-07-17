# Low-Level Design (LLD): Phase 2 — Production Ingestion Pipeline

## 1. Overview

The goal of Phase 2 is to move from a manual, script-based document upload process to a resilient, automated, and scalable production pipeline. This system ensures that data from various external sources is consistently ingested, cleaned, chunked, and synchronized with the Vector Database without manual intervention.

## 2. System Architecture

The pipeline follows a **Producer-Consumer** architecture powered by a **Distributed Task Queue**.

**High-Level Data Flow:**
`External Source` $\rightarrow$ `Change Detector (Producer)` $\rightarrow$ `Message Queue (Kafka)` $\rightarrow$ `Ingestion Worker (Consumer)` $\rightarrow$ `ETL Processor` $\rightarrow$ `Storage (Vector + Metadata)`

### Architecture Diagram

```mermaid
graph LR
    subgraph Sources
        A[S3 Buckets]
        B[Websites]
        C[SQL Databases]
        D[Notion/API]
    end

    subgraph Orchestration
        E[Change Detector]
        F[Kafka Cluster]
    end

    subgraph Processing_Layer
        G[Ingestion Workers]
        H[ETL Service]
        I[Embedding Model]
    end

    subgraph Storage
        J[(PostgreSQL Metadata)]
        K[(Qdrant Vector DB)]
    end

    A & B & C & D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    H --> J
    I --> K
```

## 3. Component Specifications

### 3.1. Connector Layer (The "Extractors")

To support multiple source types, we implement the **Strategy Pattern**. Every connector must implement a standard interface to ensure the Ingestion Worker remains agnostic of the source type.

- **BaseConnector (Abstract Class):**
  - `fetch_data()`: Logic to retrieve raw content from the source.
  - `get_metadata()`: Extracts source-specific info (e.g., URL, permissions, file size).
- **S3Connector:** Lists objects in buckets and checks `LastModified` headers.
- **WebCrawlerConnector:** Handles pagination, user-agent rotation, and HTML stripping.
- **SqlConnector:** Executes `SELECT` queries using `updated_at` filters to fetch new records.

### 3.2. Change Detection & Orchestration

This component determines _which_ data needs processing to prevent redundant work and minimize costs.

- **State Store (PostgreSQL):** Tracks the "High Water Mark" for every source.
  - `source_id`: Unique identifier for the source (e.g., "s3_marketing_bucket").
  - `last_sync_timestamp`: The timestamp of the last successfully processed record.
  - `source_type`: (e.g., 's3', 'web', 'sql').
- **Change Detector:** A scheduled service (e.g., Celery Beat or K8s CronJob) that polls sources. It compares current source timestamps against the `last_sync_timestamp` and pushes new document IDs into the Kafka `raw_ingestion` topic.

### 3.3. Ingestion Worker (The "Consumer")

A horizontally scalable service that consumes messages from Kafka.

- **Idempotency Key:** Every document is assigned a `content_hash` (SHA-256). If a hash already exists in the Metadata DB, the worker skips the embedding step to save costs.
- **Task Atomicity:** One "Source Sync" message is broken into multiple "Document Tasks." This allows parallel processing of different files/pages across multiple worker pods.

### 3.4. ETL Pipeline (The "Transformer")

A multi-stage pipeline for processing raw text:

1.  **Cleaning:** Remove HTML tags, boilerplate, and PII (Personally Identifiable Information).
2.  **Chunking:**
    - _Recursive Character Splitting:_ Ensures chunks stay within LLM token limits.
    - _Contextual Overlap:_ Ensures semantic continuity between chunks (e.g., 10-15% overlap).
3.  **Embedding:** Calls the `embedding_service` (Phase 0/1) to convert text to vectors.
4.  **Metadata Enrichment:** Attaches `source_url`, `version`, `chunk_index`, and `department` tags to the vector metadata.

---

## 4. Data Schema

### `documents` Table (PostgreSQL)

| Column         | Type      | Description                                      |
| :------------- | :-------- | :----------------------------------------------- |
| `doc_id`       | UUID (PK) | Internal unique ID                               |
| `source_id`    | String    | ID of the external source (e.g., S3 Bucket Name) |
| `external_id`  | String    | ID from the source (e.g., S3 Key or URL)         |
| `content_hash` | String    | SHA-256 of the raw content (Idempotency)         |
| `version`      | Integer   | Incremental versioning                           |
| `status`       | Enum      | `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`   |
| `last_updated` | Timestamp | Last modification in source                      |

### `chunks` Table (PostgreSQL)

| Column      | Type      | Description                                          |
| :---------- | :-------- | :--------------------------------------------------- |
| `chunk_id`  | UUID (PK) |                                                      |
| `doc_id`    | UUID (FK) | Link to documents table                              |
| `vector_id` | String    | ID in Qdrant/Vector DB                               |
| `content`   | Text      | The actual text chunk                                |
| `metadata`  | JSONB     | Filters (e.g., `{"department": "HR", "year": 2023}`) |

---

## 5. Reliability & Error Handling

### 5.1. Retry Mechanism & DLQ

- **Transient Failures:** (e.g., Network timeouts, LLM rate limits, 503 errors) $\rightarrow$ Exponential backoff retry (3 attempts).
- **Permanent Failures:** (e.g., Malformed JSON, Auth failure, 404 Not Found) $\rightarrow$ Move to **Dead Letter Queue (DLQ)**.
- **DLQ Monitoring:** Alerting system triggers if DLQ size exceeds a specific threshold.

### 5.2. Transactional Integrity

To ensure data consistency between the Metadata DB and the Vector DB:

1.  Write the "Success" status to the Metadata DB.
2.  Write the Vector to the Vector DB.
3.  If the Vector DB write fails, the Metadata DB status remains `PROCESSING`, allowing the worker to pick it up again on the next retry.

---

## 6. Sequence Diagram

```mermaid
sequenceDiagram
    participant Source as External Source (S3/Web)
    participant Detector as Change Detector
    participant Kafka as Kafka Queue
    participant Worker as Ingestion Worker
    participant ETL as ETL Processor
    participant DB as Metadata DB & Vector Store

    Detector->>Source: Poll for changes
    Source-->>Detector: New/Updated files
    Detector->>Kafka: Push Document IDs (raw_ingestion)

    loop For each Document ID
        Kafka->>Worker: Consume ID
        Worker->>DB: Check content_hash (Idempotency)
        alt Hash Exists
            Worker->>DB: Skip Processing
        else Hash New
            Worker->>Source: Fetch Raw Content
            Worker->>ETL: Clean & Chunk
            ETL-->>Worker: Chunks
            Worker->>ETL: Generate Embeddings
            ETL-->>Worker: Vectors
            Worker->>DB: Save Metadata & Vectors
            Worker->>DB: Update status to COMPLETED
        end
    end
```

## 7. Non-Functional Requirements

- **Scalability**: The Worker layer must be able to scale horizontally based on Kafka consumer lag.
- **Observability**: Every step (Extraction, Chunking, Embedding) must emit logs and metrics (Latency, Success Rate, Token Count).
- **Idempotency**: Re-running the same ingestion job must not create duplicate chunks or duplicate vector entries.
- **Cost Control**: The `content_hash` check must be strictly enforced to avoid redundant and expensive embedding API calls.
