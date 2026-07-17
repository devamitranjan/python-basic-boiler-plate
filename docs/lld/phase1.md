# Low-Level Design (LLD): Phase 1 — Basic RAG MVP

## 1. Overview

The goal of Phase 1 is to build a functional "Basic RAG" pipeline. This allows the system to ingest a document, store it in a vector database, and answer user questions based on that document's content.

## 2. System Architecture

### Data Flow: Ingestion

`User Upload` $\rightarrow$ `API` $\rightarrow$ `Ingestion Service` $\rightarrow$ `Chunking` $\rightarrow$ `Embedding Service` $\rightarrow$ `Vector DB + Metadata DB`

### Data Flow: Querying

`User Query` $\rightarrow$ `API` $\rightarrow$ `Orchestrator` $\rightarrow$ `Embedding Service` $\rightarrow$ `Vector Search` $\rightarrow$ `Prompt Builder` $\rightarrow$ `LLM` $\rightarrow$ `Response`

---

## 3. Component Specifications

### A. Ingestion Layer (`ingestion/`)

Responsible for preparing raw data into a machine-readable format.

- **Document Loader:** Handles file reading for `.pdf`, `.txt`, and `.md`.
- **Chunking Service:**
  - **Strategy:** Recursive Character Splitting.
  - **Parameters:** `chunk_size=1000`, `chunk_overlap=100`.
  - **Logic:** Splits text into manageable pieces while ensuring context is preserved via overlap.
- **Ingestion Worker:** Orchestrates the flow from raw file $\rightarrow$ chunks $\rightarrow$ vector storage.

### B. Service Layer (`services/`)

- **Embedding Service:**
  - **Provider:** OpenAI (`text-embedding-3-small`) or HuggingFace (BGE).
  - **Function:** Converts text strings into numerical vectors.
- **Retrieval Service:**
  - **Provider:** Qdrant.
  - **Function:** Performs similarity search (Cosine Similarity) to find top-K most relevant chunks.
- **LLM Service:**
  - **Provider:** OpenAI (`gpt-4o`) or Llama 3.
  - **Function:** Sends the final prompt to the model and returns the raw string response.
- **Prompt Builder:**
  - **Function:** Constructs the "Context + Question" string.
  - **Template:**
    > "You are a helpful assistant. Use the following pieces of retrieved context to answer the question. If you don't know the answer, say you don't know.
    >
    > Context: {context}
    >
    > Question: {query}"

### C. Storage Layer (`storage/`)

- **Vector Database (Qdrant):**
  - Stores the `vector` and `chunk_id`.
- **Metadata Database (PostgreSQL):**
  - Stores document metadata (filename, upload timestamp, owner).
  - **Schema:**
    - `documents`: `id (UUID)`, `filename (String)`, `created_at (Timestamp)`
    - `chunks`: `id (UUID)`, `document_id (FK)`, `content (Text)`, `vector_id (String)`

---

## 4. API Contracts

### Ingestion API

**Endpoint:** `POST /v1/ingest`

- **Request Body:** `file: UploadFile`
- **Response:**
  ```json
  {
    "status": "success",
    "document_id": "uuid-string",
    "chunks_count": 42
  }
  ```

### Query API

**Endpoint:** `POST /v1/query`

- **Request Body:**
  ```json
  {
    "query": "What is the company's remote work policy?"
  }
  ```
- **Response:**
  ```json
  {
    "answer": "Employees are allowed to work remotely up to 3 days a week...",
    "sources": ["employee_handbook.pdf"],
    "metadata": {
      "latency_ms": 1200,
      "context_chunks": 3
    }
  }
  ```

markdown

## 5. Implementation Roadmap (Phase 1)

### Milestone 1: Foundation & Storage

- [ ] Set up Docker Compose (PostgreSQL, Qdrant, Redis).
- [ ] Define Pydantic schemas for `Chunk` and `QueryRequest`.
- [ ] Initialize DB connections and migration scripts.

### Milestone 2: Ingestion Pipeline

- [ ] Build `DocumentLoader` for PDF and TXT.
- [ ] Implement `ChunkingService` with overlap logic.
- [ ] Implement `EmbeddingService` wrapper with batch processing.
- [ ] Create the "Upsert" logic (Save to Postgres + Save to Qdrant).

### Milestone 3: Retrieval & LLM

- [ ] Implement `RetrievalService` (Similarity Search).
- [ ] Build `PromptBuilder` with configurable templates.
- [ ] Connect `LLMService` to OpenAI/Local LLM.
- [ ] Create the `Orchestrator` to stitch all services together.

### Milestone 4: API & Testing

- [ ] Build FastAPI endpoints.
- [ ] Implement basic logging (Request ID tracking).
- [ ] Test end-to-end: Upload a doc $\rightarrow$ Ask a question $\rightarrow$ Get answer.

---

## 6. Error Handling Strategy

| Scenario               | Handling Strategy                                                                                 |
| :--------------------- | :------------------------------------------------------------------------------------------------ |
| **File too large**     | Return `413 Payload Too Large`                                                                    |
| **Embedding API Down** | Retry with Exponential Backoff                                                                    |
| **No Context Found**   | LLM should respond: _"I'm sorry, I couldn't find information on that in the provided documents."_ |
| **LLM Timeout**        | Return `504 Gateway Timeout`                                                                      |
