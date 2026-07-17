# Low-Level Design (LLD): Phase 9 — Platform Engineering

## 1. Overview

The goal of Phase 9 is to transition the RAG Platform from a functional prototype to a production-grade, cloud-native system. This involves implementing automated scaling, high availability, robust observability, and a standardized CI/CD pipeline.

## 2. Infrastructure Architecture (Kubernetes)

### 2.1 Cluster Topology

The system will be deployed on a managed Kubernetes cluster (e.g., EKS, GKE, or AKS).

- **Namespaces:**
  - `rag-platform-prod`: Production workloads.
  - `rag-platform-staging`: Pre-production testing.
  - `rag-platform-infra`: Shared services (Prometheus, Jaeger, ELK).
  - `rag-platform-tools`: CI/CD runners, ArgoCD.

### 2.2 Compute & Scaling

- **Workload Types:**
  - **Deployment:** For stateless services (API, Orchestrator, Ingestion Service).
  - **StatefulSet:** For databases (PostgreSQL, Qdrant, Neo4j, Redis).
  - **Jobs/CronJobs:** For ETL batch processing and periodic indexing.
- **Horizontal Pod Autoscaler (HPA):**
  - **API/Orchestrator:** Scale based on CPU (>70%) and Custom Metrics (Request Queue Depth).
  - **Ingestion Service:** Scale based on Kafka Consumer Lag.
- **Cluster Autoscaler:** Scale underlying nodes based on aggregate Pod resource requests.

### 2.3 Networking & Connectivity

- **Ingress Controller:** Nginx Ingress or Traefik for SSL termination and path-based routing.
- **Service Mesh (Istio):**
  - **mTLS:** Mutual TLS for all internal service-to-service communication.
  - **Retries/Timeouts:** Declarative handling of transient failures.
  - **Circuit Breakers:** Prevent cascading failures when the LLM provider or Vector DB is latent.
- **Load Balancing:** External Cloud Load Balancer -> Ingress -> Service Mesh -> Pod.

---

## 3. Observability Stack

### 3.1 Logging Pipeline

Flow: `Application` $\rightarrow$ `FluentBit` $\rightarrow$ `Elasticsearch` $\rightarrow$ `Kibana/Grafana`.

- **Standardized Format:** All logs must be JSON formatted.
  ```json
  {
    "timestamp": "ISO8601",
    "level": "INFO/ERROR",
    "service": "orchestrator",
    "trace_id": "uuid",
    "span_id": "uuid",
    "message": "...",
    "context": {
      "user_id": "...",
      "request_id": "...",
      "latency_ms": 450
    }
  }
  ```

### 3.2 Metrics & Monitoring

Flow: `Application` $\rightarrow$ `Prometheus Exporter` $\rightarrow$ `Prometheus` $\rightarrow$ `Grafana`.

- **Key Metrics to Track:**
  - **RAG Latency:** Time from Request $\rightarrow$ LLM $\rightarrow$ Response.
  - **Retrieval Accuracy:** Similarity scores (distribution).
  - **Token Usage:** Tokens per request (cost tracking).
  - **Error Rates:** 4xx and 5xx counts per service.
  - **Database Health:** Qdrant query latency, Neo4j connection pool status.

### 3.3 Distributed Tracing

Flow: `Application` $\rightarrow$ `OpenTelemetry SDK` $\rightarrow$ `OTel Collector` $\rightarrow$ `Jaeger`.

- **Instrumentation Points:**
  - `api_request_received`
  - `embedding_generation_start` / `end`
  - `vector_search_query`
  - `reranker_execution`
  - `llm_generation_start` / `end`

---

## 4. CI/CD & Deployment Strategy

### 4.1 Pipeline Flow

1.  **Commit:** Developer pushes to Git.
2.  **Lint/Test:** Run `pytest`, `ruff`, `mypy`.
3.  **Build:** Build Docker images for each service.
4.  **Scan:** Scan images for vulnerabilities (Trivy/Snyk).
5.  **Registry:** Push to Private Container Registry (ECR/GCR/DockerHub).
6.  **Deploy:** ArgoCD detects change in GitOps repository and syncs K8s manifests.

### 4.2 GitOps Workflow

- **Repository Structure:**
  - `app-repo`: Source code for all services.
  - `infra-repo`: Terraform code and K8s Manifests/Helm Charts.
- **Deployment Strategy:**
  - **Blue/Green:** For major API changes.
  - **Canary:** Roll out new Orchestrator versions to 10% of traffic to monitor for hallucination spikes.

---

## 5. Security & Secrets Management

### 5.1 Secrets

- **Provider:** HashiCorp Vault or AWS Secrets Manager.
- **Injection:** Inject secrets into Pods as environment variables/files via External Secrets Operator.
- **Rotation:** Automated rotation for Database credentials and LLM API keys.

### 5.2 Network Policy

- **Default Deny:** All namespaces default to no ingress/egress.
- **Explicit Allow:**
  - `api` can talk to `orchestrator`.
  - `orchestrator` can talk to `vector`, `graph`, `llm`.
  - `ingestion` can talk to `metadata` and `vector`.

---

## 6. Infrastructure as Code (IaC) Structure

```terraform
# Example Folder Structure
infrastructure/
├── modules/
│   ├── eks_cluster/
│   ├── vpc/
│   ├── rds_postgres/
│   ├── qdrant_self_hosted/
│   └── opentelemetry/
├── environments/
│   ├── dev/
│   │   └── main.tf
│   └── prod/
│       └── main.tf
```

## 7. Summary of Platform Goals

| Feature           | Technology                | Purpose                                  |
| :---------------- | :------------------------ | :--------------------------------------- |
| **Orchestration** | Kubernetes                | Scaling and Lifecycle Management         |
| **Service Mesh**  | Istio                     | mTLS, Retries, and Circuit Breaking      |
| **Metrics**       | Prometheus + Grafana      | Real-time dashboarding of RAG health     |
| **Tracing**       | OpenTelemetry + Jaeger    | Debugging high-latency retrieval paths   |
| **Logging**       | FluentBit + Elasticsearch | Centralized audit and error logs         |
| **CI/CD**         | ArgoCD + GitHub Actions   | Automated, reproducible deployments      |
| **Secrets**       | HashiCorp Vault           | Secure handling of API keys and DB creds |
