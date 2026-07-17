This Low-Level Design (LLD) covers **Phase 3: Retrieval Layer**. At this stage, the goal is to move away from a "one-size-fits-all" similarity search to a sophisticated system capable of choosing the best retrieval strategy based on the user's intent.

---

# Low-Level Design (LLD): Retrieval Layer (Phase 3)

## 1. Overview

The Retrieval Layer is responsible for transforming a user query into a relevant set of context chunks. Instead of directly querying a vector database, the system uses a **Retrieval Router** to select the optimal strategy (Vector, Hybrid, or Parent-Child) based on query characteristics.

## 2. Architecture Diagram (Logical Flow)

```mermaid
graph TD
    A[User Query] --> B[Retrieval Router]
    B --> C{Strategy Selection}

    C -->|Semantic/General| D[Vector Retriever]
    C -->|Keyword/Specific| E[Hybrid Retriever]
    C -->|Complex/Contextual| F[Parent-Child Retriever]

    D --> G[Result Aggregator]
    E --> G
    F --> G

    G --> H[Final Context Set]
    H --> I[Phase 4: AI Processing Layer]
```

## 3. Component Specifications

### 3.1 Retrieval Router

The "Brain" of the retrieval layer. It analyzes the query to determine which retrieval mechanism yields the highest precision.

- **Input:** `QueryRequest` (Text, Metadata, SessionID).
- **Logic:**
  - **Heuristic Analysis:** Check for specific keywords (Product IDs, names) $\rightarrow$ Route to Hybrid.
  - **Intent Classification:** Use a lightweight LLM call or a fast classifier to determine if the query is "Fact-based" (Hybrid), "Conceptual" (Vector), or "Long-form/Deep" (Parent-Child).
  - **Fallback:** Default to Hybrid if intent is unclear.
- **Output:** `RetrievalStrategy` enum.

### 3.2 Vector Retriever

Performs standard semantic search.

- **Tech:** Qdrant / Milvus / Pinecone.
- **Algorithm:** Cosine Similarity or Dot Product.
- **Parameters:** `top_k`, `score_threshold`, `filter_表达式`.

### 3.3 Hybrid Retriever

Combines Dense Retrieval (Vector) with Sparse Retrieval (BM25).

- **Mechanism:**
  - Execute Vector Search.
  - Execute BM25 search on the text index.
  - **Fusion Logic:** Use **Reciprocal Rank Fusion (RRF)** to combine the results.
- **Formula:** $Score = \sum_{r \in R} \frac{1}{k + \text{rank}(r)}$

### 3.4 Parent-Child Retriever

Solves the "Lost in the Middle" and "Granularity" problem.

- **Concept:**
  - **Children:** Small chunks (e.g., 128 tokens) used for high-precision matching.
  - **Parents:** Larger chunks (e.g., 512-1024 tokens) or full documents used for LLM context.
- **Workflow:**
  1.  Search for **Child Chunks** using Vector/Hybrid search.
  2.  Identify the `parent_id` of the top $N$ child chunks.
  3.  Fetch and return the **Parent Chunks** to the LLM.

---

## 4. Data Models & Schemas

### 4.1 Query Request

```python
from pydantic import BaseModel
from typing import Optional, List

class QueryRequest(BaseModel):
    query: str
    user_id: str
    session_id: str
    filters: Optional[dict] = None  # e.g., {"department": "HR", "year": 2023}
    query_type: Optional[str] = None # Optional hint from frontend
```

### 4.2 Retrieval Result

```python
from pydantic import BaseModel
from typing import List

class Chunk(BaseModel):
    chunk_id: str
    content: str
    score: float
    metadata: dict

class RetrievalResponse(BaseModel):
    strategy_used: str
    results: List[Chunk]
    latency_ms: float
```

---

## 5. Sequence Diagram: Hybrid Retrieval with RRF

```mermaid
sequenceDiagram
    participant U as User
    participant R as Retrieval Router
    participant V as Vector Store
    participant B as BM25 Index
    participant A as Aggregator

    U->>R: Send Query ("How do I reset my password?")
    R->>R: Analyze Query (Identifies "password" as a keyword)
    R->>V: Vector Search (Top 10)
    R->>B: BM25 Search (Top 10)
    V-->>R: Vector Results
    B-->>R: BM25 Results
    R->>A: Send both result sets
    A-->>R: Combined RRF Results
    R-->>U: Return Context
```

---

## 6. Implementation Details & Logic

### 6.1 RRF (Reciprocal Rank Fusion) Implementation

To merge results from Vector and BM25:

```python
def reciprocal_rank_fusion(vector_results, bm25_results, k=60):
    """
    vector_results: List of dicts [{"id": "1", "score": 0.9}, ...]
    bm25_results: List of dicts [{"id": "2", "score": 0.8}, ...]
    """
    scores = {}

    # Score vector results
    for rank, res in enumerate(vector_results):
        scores[res['id']] = scores.get(res['id'], 0) + (1 / (k + rank))

    # Score bm25 results
    for rank, res in enumerate(bm25_results):
        scores[res['id']] = scores.get(res['id'], 0) + (1 / (k + rank))

    # Sort by combined score descending
    sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_results
```

### 6.2 Parent-Child Mapping Logic

The storage layer must maintain a mapping:
| Child ID | Parent ID | Content Snippet |
| :--- | :--- | :--- |
| `c_001` | `p_100` | "The password reset button..." |
| `c_002` | `p_100` | "You will receive an email..." |

**Logic:**

1. `retrieved_ids = vector_search(query)` (returns `c_001`, `c_002`)
2. `parent_ids = [chunk.parent_id for chunk in retrieved_ids]`
3. `final_context = db.get_parents(parent_ids)`

---

## 7. Success Metrics (KPIs)

- **Hit Rate @ K:** Does the correct document appear in the top $K$ results?
- **MRR (Mean Reciprocal Rank):** How high up in the list is the correct answer?
- **Latency:** Retrieval should ideally complete in $< 200ms$.
- **Router Accuracy:** Percentage of times the Router chooses the correct strategy compared to ground truth.

## 8. Transition to Phase 4

The output of this layer is a `List[Chunk]`. In Phase 4, we will introduce:

1.  **Reranker:** To re-score these chunks using a Cross-Encoder.
2.  **Context Compression:** To trim these chunks to fit LLM token limits.
