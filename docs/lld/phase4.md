# Low-Level Design (LLD): Phase 4 — AI Processing Layer

## 1. Overview

The **AI Processing Layer** sits between the Retrieval Layer (Phase 3) and the LLM Generation Layer. Its primary goal is to transform "raw" retrieved documents into a high-quality, condensed, and relevant context window. This layer ensures that the LLM receives the most relevant information while staying within token limits and minimizing noise (which prevents hallucination and reduces costs).

## 2. Architecture Diagram (Sequence)

```mermaid
graph TD
    A[Retrieved Contexts] --> B[Duplicate Remover]
    B --> C[Metadata Filter]
    C --> D[Reranker]
    D --> E[Context Compressor]
    E --> F[Token Budgeter]
    F --> G[Prompt Builder]
    G --> H[LLM]
```

---

## 3. Component Specifications

### 3.1. Duplicate Remover

Identifies and removes redundant chunks from the retrieval results to prevent the LLM from seeing the same information multiple times (which can skew attention).

- **Logic:**
  - Exact match removal.
  - Semantic similarity thresholding (e.g., if two chunks have >0.95 cosine similarity, keep only the one with the higher relevance score).
- **Input:** `List[RetrievedChunk]`
- **Output:** `List[RetrievedChunk]`

### 3.2. Metadata Filter

Enforces hard constraints based on user permissions or specific query filters.

- **Logic:**
  - Filter chunks based on `tenant_id`, `user_role`, or `document_type`.
  - Support "Hard Filters" (must match) and "Soft Filters" (prioritize).
- **Input:** `List[RetrievedChunk]`, `FilterCriteria`
- **Output:** `List[RetrievedChunk]`

### 3.3. Reranker (Cross-Encoder)

While Vector DBs provide "Approximate Nearest Neighbors," the Reranker provides "Exact Relevance" by scoring the query against each chunk.

- **Models Supported:**
  - Cohere Rerank
  - BGE-Reranker
  - Custom Cross-Encoder (HuggingFace)
- **Logic:**
  - Batch the query + chunks into the reranker.
  - Sort chunks by the returned score.
- **Input:** `Query`, `List[RetrievedChunk]`
- **Output:** `List[SortedRetrievedChunk]`

### 3.4. Context Compressor

Reduces the volume of text while preserving the "signal."

- **Strategies:**
  - **Top-K Selection:** Simply take the top $N$ chunks after reranking.
  - **Summarization:** Pass the top $M$ chunks to a smaller LLM to generate a concise summary.
  - **Maximal Marginal Relevance (MMR):** Balance relevance and diversity.
- **Input:** `List[SortedRetrievedChunk]`, `CompressionStrategy`
- **Output:** `List[CompressedContext]`

### 3.5. Token Budgeter

Ensures the final prompt does not exceed the LLM's context window (e.g., 8k, 32k, 128k).

- **Logic:**
  - Calculate tokens for: `System Prompt` + `History` + `Compressed Context` + `User Query`.
  - If `Total > Limit`:
    - Truncate Context (starting from lowest rerank score).
    - Summarize History (if history is too long).
- **Input:** `Final_Prompt_Draft`, `Max_Tokens`
- **Output:** `Final_Prompt_Ready_For_LLM`

### 3.6. Prompt Builder

The final assembly line. It constructs the string/object required by the LLM provider.

- **Template Structure:**
  - `System_Message`: Global instructions.
  - `Developer_Message`: Model-specific behavioral tweaks.
  - `Conversation_History`: Previous 3-5 turns (condensed).
  - `Retrieved_Context`: The "knowledge" injected.
  - `User_Query`: The current question.
- **Input:** `All_Components`, `Prompt_Template_ID`
- **Output:** `LLM_Request_Payload`

---

## 4. Data Schemas (Protobuf/JSON)

### RetrievedChunk

```json
{
  "chunk_id": "uuid",
  "content": "string",
  "score": "float",
  "metadata": {
    "source": "string",
    "page_number": "int",
    "tenant_id": "string",
    "embedding_vector": "vector"
  }
}
```

### PromptRequest

```json
{
  "query": "string",
  "conversation_id": "uuid",
  "history": [
    { "role": "user", "content": "string" },
    { "role": "assistant", "content": "string" }
  ],
  "filters": {
    "tenant_id": "string",
    "allowed_docs": ["list"]
  },
  "config": {
    "max_tokens": 4096,
    "reranker_model": "cohere_v3",
    "compression_strategy": "top_k"
  }
}
```

---

## 5. Implementation Logic (Pseudocode)

```python
class AIProcessingLayer:
    def process(self, query, raw_chunks, history, config):
        # 1. Cleaning
        chunks = DuplicateRemover.remove(raw_chunks)

        # 2. Filtering
        chunks = MetadataFilter.apply(chunks, config.filters)

        # 3. Reranking
        # Query: "How to reset password?"
        # Chunks: [ChunkA(score 0.8), ChunkB(score 0.9)] -> [ChunkB, ChunkA]
        sorted_chunks = Reranker.rank(query, chunks, model=config.reranker_model)

        # 4. Compression
        if config.compression_strategy == "top_k":
            compressed_context = sorted_chunks[:config.top_k]
        else:
            compressed_context = ContextCompressor.summarize(sorted_chunks)

        # 5. Token Budgeting & Assembly
        # Calculate: System + History + Context + Query
        final_prompt = PromptBuilder.assemble(
            system_msg=config.system_prompt,
            history=history,
            context=compressed_context,
            query=query
        )

        if TokenBudgeter.count(final_prompt) > config.max_tokens:
            final_prompt = TokenBudgeter.truncate(final_prompt, compressed_context)

        return final_prompt
```

---

## 6. Edge Cases & Error Handling

| Scenario                      | Handling Strategy                                                                   |
| :---------------------------- | :---------------------------------------------------------------------------------- |
| **Reranker Timeout**          | Fallback to raw Vector DB scores (with warning log).                                |
| **Context too large for LLM** | Recursive summarization or hard truncation of lowest-scoring chunks.                |
| **Empty Context**             | Inject "I couldn't find any relevant information in the documents" into the prompt. |
| **Duplicate Context**         | Remove 100% exact matches; use 0.95 similarity for semantic duplicates.             |
| **Token Budget Overrun**      | Prioritize `User Query` and `System Prompt`, truncate `History` before `Context`.   |

## 7. Key Performance Indicators (KPIs)

1.  **Context Precision:** Percentage of retrieved chunks that are actually relevant to the query.
2.  **Token Efficiency:** Ratio of `Tokens Used` / `Information Density`.
3.  **Latency:** Processing time of the Reranker and Compressor (Target: <500ms).
4.  **Hallucination Rate:** Measured via automated evaluation (Phase 8).
