# Low-Level Design (LLD): Phase 5 — Knowledge Graph Integration

## 1. Overview

The goal of Phase 5 is to transition from a purely "flat" vector-based retrieval system to a "relational" knowledge graph (KG) architecture. This allows the system to reason over complex relationships (e.g., "How does Project X impact Department Y's budget?") which are often lost in standard vector similarity searches.

## 2. Architecture Diagram (Logic Flow)

```mermaid
graph TD
    subgraph "Write Path (Graph ETL)"
    A[Raw Documents] --> B[Chunking Service]
    B --> C[LLM Extraction Service]
    C --> D[Entity & Relation Extraction]
    D --> E[Entity Resolution / De-duplication]
    E --> F[(Neo4j Knowledge Graph)]
    end

    subgraph "Read Path (Graph Retrieval)"
    G[User Query] --> H[Query Intent Classifier]
    H --> I{Router}
    I -->|Graph Strategy| J[Text-to-Cypher Generator]
    J --> K[Neo4j Cypher Execution]
    K --> L[Context Aggregator]
    L --> M[LLM Response]
    end
```

## 3. Data Schema & Modeling

### 3.1 Entity Types (Labels)

| Entity Label   | Properties                      | Example                |
| :------------- | :------------------------------ | :--------------------- |
| `Person`       | name, title, bio, employee_id   | "John Doe", "CTO"      |
| `Organization` | name, industry, location        | "TechCorp", "Software" |
| `Project`      | name, status, budget, owner_id  | "Apollo", "Active"     |
| `Policy`       | title, category, effective_date | "Remote Work Policy"   |
| `Concept`      | term, definition                | "Kubernetes"           |

### 3.2 Relationship Types (Edges)

| Relation Type | Source         | Target         | Properties        |
| :------------ | :------------- | :------------- | :---------------- |
| `WORKS_AT`    | `Person`       | `Organization` | start_date, role  |
| `PART_OF`     | `Project`      | `Organization` | department_id     |
| `DEPENDS_ON`  | `Project`      | `Project`      | criticality_score |
| `AUTHORED_BY` | `Policy`       | `Person`       | version_no        |
| `LOCATED_IN`  | `Organization` | `Location`     |                   |

## 4. Component Specifications

### 4.1 Graph ETL Service (`ingestion/graph_etl/`)

This service processes document chunks to populate the graph.

- **Extractor Module**:
  - Uses an LLM with a specific schema (JSON mode) to extract triplets: `(Subject, Predicate, Object)`.
  - _Prompt Strategy_: "Extract all entities and their relationships from the following text. Format: `{"entities": [...], "relations": [...]}`."
- **Entity Resolution (ER) Service**:
  - Prevents duplicate nodes (e.g., "Apple" vs "Apple Inc.").
  - Logic: Check if an entity with a high similarity score (via Vector DB) already exists in the graph before creating a new node.
- **Graph Writer**:
  - Handles `MERGE` operations in Cypher to ensure idempotency.

### 4.2 Graph Query Engine (`orchestrator/graph_retriever/`)

This service converts natural language into graph traversals.

- **Text-to-Cypher Generator**:
  - Takes the user query + the Graph Schema.
  - Generates a Cypher query.
  - _Example_: "Who manages Project Apollo?" $\rightarrow$ `MATCH (p:Person)-[:MANAGES]->(prj:Project {name: 'Apollo'}) RETURN p.name`.
- **Context Aggregator**:
  - Collects the results of the Cypher query.
  - Expands the neighborhood (e.g., if "Project Apollo" is found, also fetch its "Dependencies").
  - Flattens the graph results into a text string for the LLM.

## 5. Sequence Diagrams

### 5.1 Ingestion Flow (Document to Graph)

```python
# Logic Flow for Graph ETL
def process_document_to_graph(document_chunk):
    # 1. Extract Triplets
    triplets = llm_extractor.extract(document_chunk)
    # Example: [{"sub": "John", "rel": "WORKS_AT", "obj": "TechCorp"}]

    for triple in triplets:
        # 2. Entity Resolution
        subject_node = entity_resolver.get_or_create(triple['sub'])
        obj_node = entity_resolver.get_or_create(triple['obj'])

        # 3. Write to Neo4j
        graph_db.execute(
            "MERGE (a:Entity {id: $sub_id}) "
            "MERGE (b:Entity {id: $obj_id}) "
            "MERGE (a)-[:RELATION {type: $rel_type}]->(b)"
        )
```

### 5.2 Retrieval Flow (Query to Answer)

```python
# Logic Flow for Graph Retrieval
def graph_retrieval_strategy(user_query):
    # 1. Generate Cypher
    cypher_query = text_to_cypher_llm.generate(user_query, schema_context)

    # 2. Execute Query
    raw_results = neo4j_client.run(cypher_query)

    # 3. Neighborhood Expansion (Optional but Recommended)
    # If we found Project X, fetch all related Projects
    expanded_context = graph_db.get_neighborhood(raw_results, depth=2)

    # 4. Construct Final Prompt
    return prompt_builder.build(
        query=user_query,
        context=expanded_context
    )
```

## 6. API Contracts (Internal)

### 6.1 Graph Extraction API

`POST /ingestion/graph/extract`

- **Request**: `{ "chunk_id": "uuid", "content": "string" }`
- **Response**: `{ "entities": [...], "relations": [...] }`

### 6.2 Graph Query API

`POST /orchestrator/graph/query`

- **Request**: `{ "query": "string", "top_k": 5 }`
- **Response**: `{ "nodes": [...], "edges": [...], "context_summary": "string" }`

## 7. Key Performance Indicators (KPIs) for Phase 5

1.  **Extraction Accuracy**: % of correct triplets extracted vs. ground truth.
2.  **Cypher Success Rate**: % of NL queries successfully converted to valid Cypher without errors.
3.  **Retrieval Recall**: Improvement in "Multi-hop" questions (e.g., "How is X related to Y through Z?") compared to Vector search.
4.  **Latency**: Goal < 2s for Graph Query + Expansion.

## 8. Implementation Notes

- **Hybrid Approach**: The Retrieval Router (Phase 3) should decide whether to use Vector or Graph. If the query contains "Who", "Where", or "How is [X] related to [Y]", prioritize Graph.
- **Entity Linking**: Use a Vector DB to perform "Entity Linking" during ETL to ensure that "Tesla" and "Tesla Motors" point to the same Node ID.
