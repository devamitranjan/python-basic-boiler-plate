# Low-Level Design (LLD): Phase 6 — Temporal Intelligence

## 1. Overview

Phase 6 introduces **Temporal Intelligence** to the RAG platform. The goal is to enable the system to reason about facts that change over time (e.g., "Who was the CEO in 2022?", "What was the company policy before the 2023 update?"). This moves the system from a "Current State" knowledge base to a "Historical Timeline" knowledge base.

## 2. System Architecture (Temporal Component)

The Temporal Intelligence layer sits on top of the **Knowledge Graph (Neo4j)**. It introduces a new retrieval strategy where queries are filtered by a **Time Window**.

**Data Flow:**

1. **User Query:** "Who was the CEO of TechCorp in 2022?"
2. **Temporal Query Parser:** Extracts the `Entity` (CEO, TechCorp) and the `Time Window` (2022-01-01 to 2022-12-31).
3. **Query Rewriter:** Constructs a Cypher query with temporal constraints.
4. **Temporal Graph Store:** Executes the query on Neo4j.
5. **Context Assembler:** Merges the temporal facts into the prompt.

---

## 3. Data Models

### 3.1 Temporal Graph Schema

Instead of simple edges, we use **Versioned Edges** and **Temporal Properties**.

#### Node (Entity) Schema

| Property     | Type      | Description                                              |
| :----------- | :-------- | :------------------------------------------------------- |
| `id`         | UUID      | Unique identifier                                        |
| `type`       | String    | e.g., "Person", "Company", "Policy"                      |
| `properties` | JSONB     | Static attributes                                        |
| `valid_from` | Timestamp | When this entity/version became active                   |
| `valid_to`   | Timestamp | When this entity/version was superseded (Null = Current) |
| `version`    | Integer   | Incremental versioning                                   |

#### Edge (Relationship) Schema

| Property     | Type      | Description                              |
| :----------- | :-------- | :--------------------------------------- |
| `source_id`  | UUID      | Source Node ID                           |
| `target_id`  | UUID      | Target Node ID                           |
| `type`       | String    | e.g., "WORKS_AT", "OWNED_BY"             |
| `valid_from` | Timestamp | Start of validity                        |
| `valid_to`   | Timestamp | End of validity                          |
| `metadata`   | JSONB     | Contextual data (e.g., "Salary", "Role") |

---

## 4. Component Specifications

### 4.1 Temporal Query Parser (TQP)

This service is responsible for converting Natural Language into a structured `TemporalContext`.

**Input:** "Who was the CEO in 2022?"
**Output:**

```python
{
    "entities": ["CEO", "TechCorp"],
    "time_window": {
        "start": "2022-01-01T00:00:00Z",
        "end": "2022-12-31T23:59:59Z",
        "is_relative": false
    },
    "intent": "historical_lookup"
}
```

### 4.2 Temporal Graph Store (TGS)

A wrapper around the Neo4j client that injects temporal logic into Cypher queries.

**Logic:**

- If `valid_to` is `null`, it is considered "Current".
- A query for time $T$ must satisfy: `valid_from <= T` AND (`valid_to >= T` OR `valid_to IS NULL`).

### 4.3 Ingestion Logic (Temporal Versioning)

When updating data (e.g., a CEO change), the system must:

1. Identify the existing relationship: `(Person)-[WORKS_AT]->(Company)`.
2. Update the old relationship: Set `valid_to = current_timestamp`.
3. Create the new relationship: Set `valid_from = current_timestamp`, `valid_to = null`.

---

## 5. API Definitions

### 5.1 `POST /v1/temporal/parse`

Parses a raw query into temporal constraints.

- **Request:** `{ "query": "Who was the CEO in 2022?" }`
- **Response:** `{ "temporal_context": { ... }, "refined_query": "..." }`

### 5.2 `GET /v1/graph/temporal-search`

Executes the graph search with temporal filters.

- **Request:** `{ "entity_ids": [...], "start_time": "...", "end_time": "..." }`
- **Response:** `{ "results": [ { "entity": "...", "relation": "...", "valid_period": "..." } ] }`

---

## 6. Sequence Diagram: Temporal Retrieval

```mermaid
sequenceDiagram
    participant U as User
    participant O as Orchestrator
    participant TQP as Temporal Query Parser
    participant RG as Retrieval Router
    participant TGS as Temporal Graph Store
    participant LLM as LLM

    U->>O: "Who was the CEO of TechCorp in 2022?"
    O->>TQP: Parse Query
    TQP-->>O: {Entity: TechCorp, Time: 2022}
    O->>RG: Route to Temporal Strategy
    RG->>TGS: Query with valid_from/valid_to filters
    TGS-->>RG: Returns "John Doe" (CEO in 2022)
    RG-->>O: Context: "In 2022, the CEO was John Doe."
    O->>LLM: Generate final answer with context
    LLM-->>U: "The CEO of TechCorp in 2022 was John Doe."
```

---

## 7. Implementation Plan (Phase 6)

### Step 1: Schema Migration

- Update Neo4j schema to include `valid_from` and `valid_to` on all relationship types.
- Update PostgreSQL metadata to store version history.

### Step 2: Temporal Query Parser Development

- Create an LLM prompt specifically for **Time & Entity Extraction**.
- Handle relative dates (e.g., "last year", "yesterday") by resolving them against `current_timestamp` in the parser.

### Step 3: Cypher Query Generator

- Build a utility to dynamically append `WHERE` clauses to Cypher queries.
- Example: `MATCH (a)-[r:WORKS_AT]->(b) WHERE r.valid_from <= $end AND (r.valid_to >= $start OR r.valid_to IS NULL)`.

### Step 4: Temporal ETL Pipeline

- Modify the `ingestion-service` to handle "Upserts" as "Versions".
- When a document is updated, the system should automatically calculate the `valid_to` of the previous version.

## 8. Success Metrics

| Metric                | Target                                                                 |
| :-------------------- | :--------------------------------------------------------------------- |
| **Temporal Accuracy** | > 90% accuracy on "Who was X in [Year]?" queries                       |
| **Query Latency**     | < 500ms for temporal graph lookups                                     |
| **Version Integrity** | 0% overlap of `valid_from` and `valid_to` for the same entity/relation |
