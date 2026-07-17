# Low-Level Design (LLD): Phase 7 — Community Summaries & STAR Retrieval

## 1. Overview

Phase 7 introduces **Advanced Reasoning** capabilities. While Phase 5 (Knowledge Graph) allows us to find connected facts, Phase 7 allows the system to reason over **clusters of knowledge** (Communities) and provide a structured, multi-layered response using the **STAR framework**.

This is designed for complex enterprise questions like: _"How does the change in the remote work policy impact the engineering team's operational capacity?"_

This requires:

1.  **Summaries** of high-level concepts (Remote Work Policy, Engineering Capacity).
2.  **Traces** of how those concepts are linked in the graph.
3.  **Evidence** of specific facts supporting the reasoning.

---

## 2. System Architecture (STAR Reasoning)

**Data Flow:**

1.  **Query:** User asks a complex, multi-hop question.
2.  **Community Router:** Identifies which "Communities" (clusters) are relevant.
3.  **Summary Retrieval:** Fetches high-level summaries of those communities.
4.  **Graph Traversal (Trace):** Finds the path/dependencies between the communities.
5.  **Evidence Extraction:** Pulls specific nodes/edges from the graph.
6.  **STAR Synthesis:** The LLM constructs the final answer using the STAR format.

**Architecture Diagram:**

```mermaid
graph TD
    User((User)) --> API[API Gateway]
    API --> Orchestrator[Reasoning Orchestrator]

    subgraph "Reasoning Engine"
        Orchestrator --> CommunityRouter[Community Router]
        CommunityRouter --> SummaryStore[(Community Summary Store)]
        CommunityRouter --> GraphTraverser[Graph Traversal Engine]
        GraphTraverser --> Neo4j[(Neo4j)]
    end

    subgraph "STAR Framework"
        Orchestrator --> STAR_Builder[STAR Context Builder]
        SummaryStore -.-> STAR_Builder
        GraphTraverser -.-> STAR_Builder
        STAR_Builder --> LLM[LLM]
    end

    LLM --> User
```

---

## 3. Data Models

### 3.1 Community Schema

A "Community" is a cluster of nodes identified by graph algorithms (e.g., Louvain or Leiden).

| Property         | Type       | Description                                         |
| :--------------- | :--------- | :-------------------------------------------------- |
| `community_id`   | UUID       | Unique ID                                           |
| `label`          | String     | Human-readable name (e.g., "Remote Work Policy")    |
| `centroid_nodes` | List[UUID] | The most central nodes in this cluster              |
| `summary`        | Text       | LLM-generated summary of the cluster's core meaning |
| `impact_score`   | Float      | Importance weight for the router                    |

### 3.2 STAR Context Object

This is the structured object passed to the LLM for the final response.

```python
{
    "summary": "High-level overview of the relevant concepts.",
    "trace": [
        {"step": 1, "description": "Policy X defines Remote Work."},
        {"step": 2, "description": "Policy X links to Engineering Resource Allocation."},
        {"step": 3, "description": "Engineering Capacity is limited by X."}
    ],
    "evidence": [
        {"fact": "Remote work is now 3 days a week.", "source": "Doc_ID_101"},
        {"fact": "Engineering team capacity decreased by 10%.", "source": "Doc_ID_202"}
    ],
    "reasoning": "Because Policy X limits X, the resulting impact is Y."
}
```

---

## 4. Component Specifications

### 4.1 Community Detector (Batch Process)

Runs as part of the `etl/` pipeline.

- **Algorithm:** Louvain Method or Leiden Algorithm.
- **Function:** Analyzes the Graph DB and groups nodes into communities based on edge density.
- **Output:** Updates the `Community` table in the Metadata DB.

### 4.2 Summary Generator

- **Input:** All nodes and edges within a detected Community.
- **Process:**
  1. Extract all text from nodes in the community.
  2. Pass to LLM: _"Summarize the core facts and implications of this group of documents."_
- **Output:** Populates the `summary` field in the Community Store.

### 4.3 STAR Retriever

The core reasoning logic. It handles the "Multi-hop" logic.

1.  **Identify Communities:** Use Vector Search on the `Community Summary Store` to find the top 3-5 relevant communities.
2.  **Trace Path:** Use Neo4j Cypher to find the shortest path between the identified communities.
3.  **Gather Evidence:** Collect the raw facts (nodes) along that path.
4.  **Assemble STAR:** Combine Summaries + Traces + Evidence into a structured prompt.

---

## 5. Implementation Plan (Phase 7)

### Step 1: Community Detection Pipeline

- Integrate `python-louvain` or `networkx` into the ETL service.
- Create a cron job to run community detection every 24 hours (or upon significant data changes).

### Step 2: Summary Generation & Storage

- Build a worker that takes community IDs, fetches their content, generates summaries, and saves them to the Metadata DB/Vector DB.

### Step 3: Graph Traversal Engine

- Develop a Cypher query generator that can take two "Community IDs" and return the path of relationships between them.
- _Example:_ `MATCH p = shortestPath((a:Community {id:1})-[*..5]-(b:Community {id:2})) RETURN p`

### Step 4: The STAR Prompt Template

Create a system prompt that forces the LLM to follow the STAR structure:

```text
You are an expert analyst. Use the provided context to answer the user query.
Structure your response as follows:

SUMMARY: [Provide a 2-sentence high-level overview]
TRACE: [Step-by-step logical flow of how the facts connect]
EVIDENCE: [Bullet points of specific facts with source IDs]
REASONING: [Your final synthesis and conclusion based on the evidence]
```

---

## 6. Example Use Case

**User Query:** _"How does the new security protocol affect the developer onboarding flow?"_

**System Action:**

1.  **Community Router** finds "Security Protocols" and "Developer Onboarding."
2.  **Summary Store** provides:
    - _Security:_ "New MFA and VPN requirements for all internal tools."
    - _Onboarding:_ "Process for getting new hires set up with hardware and access."
3.  **Graph Traversal** finds the link: `Security Protocol` $\rightarrow$ `Tool Access` $\rightarrow$ `Onboarding Step`.
4.  **STAR Builder** assembles the context.

**Final Response:**

- **SUMMARY:** The new security protocols introduce mandatory MFA/VPN steps that directly impact the onboarding timeline.
- **TRACE:** Security Protocol $\rightarrow$ Tool Access Requirements $\rightarrow$ Onboarding Step 4 (Access Provisioning).
- **EVIDENCE:**
  - "MFA is now mandatory for all internal tools" (Source: Sec_Doc_01).
  - "Onboarding Step 4 takes 48 hours for VPN provisioning" (Source: HR_Ops_Doc).
- **REASONING:** Because the new security protocol adds a VPN provisioning step that takes 48 hours, the developer onboarding flow will be delayed by approximately 2 days compared to the previous process.

---

## 7. Success Metrics

| Metric                 | Target                                                                    |
| :--------------------- | :------------------------------------------------------------------------ |
| **Multi-hop Accuracy** | > 85% (Correctly linking 3+ disconnected facts)                           |
| **Hallucination Rate** | < 2% (Ensuring "Evidence" section matches actual DB facts)                |
| **Reasoning Depth**    | Qualitative check: Does the system explain "Why" rather than just "What"? |
