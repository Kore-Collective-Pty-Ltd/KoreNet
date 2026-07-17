# ESSL Architecture

## Overview

The Ecosystem Stress Test Lab (ESSL) is a microservices-based platform for modeling, simulating, and scoring ecosystem-level stress cascades across financial, environmental, and enterprise domains.

## Architecture Diagram

```mermaid
graph TB
    subgraph "Client Layer"
        UI[React Dashboard]
        CLI[CLI / Scripts]
        API_EXT[External API Clients]
    end

    subgraph "API Layer"
        GW[API Gateway :8000]
    end

    subgraph "Service Layer"
        GS[Graph Service :8001]
        IS[Ingestion Service :8002]
        SS[Simulation Service :8003]
        SC[Scoring Service :8004]
    end

    subgraph "Worker Layer"
        SW[Simulation Worker]
        SCW[Scoring Worker]
    end

    subgraph "Data Layer"
        PG[(PostgreSQL)]
        N4J[(Neo4j)]
        RD[(Redis)]
        KF[Redpanda/Kafka]
        S3[MinIO/Azure Blob]
    end

    UI --> GW
    CLI --> GW
    API_EXT --> GW

    GW --> PG
    GW --> N4J
    GW --> RD
    GW --> KF

    GS --> N4J
    GS --> RD

    IS --> KF
    IS --> RD

    SS --> N4J
    SS --> PG
    SS --> RD

    SC --> N4J
    SC --> PG
    SC --> RD

    SW --> N4J
    SW --> S3
    SW --> RD

    SCW --> N4J
    SCW --> S3
    SCW --> RD

    KF --> IS
```

## Service Descriptions

### API Gateway (port 8000)
- Central entry point for all API requests
- JWT authentication and authorization
- CRUD operations for projects, entities, dependencies, signals, scenarios, runs, alerts
- Report generation and storage
- Database migrations (Alembic)

### Graph Service (port 8001)
- Neo4j graph CRUD operations
- Centrality computation (degree, betweenness proxy)
- Shortest path finding
- Subgraph extraction
- Graph statistics

### Ingestion Service (port 8002)
- Signal/event ingestion with validation
- Batch and single signal processing
- Event publishing to Kafka/Redpanda bus
- Signal type classification (market, climate, operational)

### Simulation Service (port 8003)
- Cascade simulation engine (network contagion)
- Monte Carlo analysis with configurable iterations
- Stepwise propagation with time lags
- Failure timeline and path analysis

### Scoring Service (port 8004)
- Criticality scoring (degree * betweenness * 1/substitutability * impact_weight)
- Fragility scoring (exposure * sensitivity - buffers)
- Rule-based recommendations engine
- Scorecard generation

## Data Flow

```mermaid
sequenceDiagram
    participant U as User
    participant GW as API Gateway
    participant PG as PostgreSQL
    participant N4J as Neo4j
    participant KF as Kafka
    participant SS as Simulation
    participant SC as Scoring
    participant S3 as Storage

    U->>GW: Create entities & dependencies
    GW->>PG: Store metadata
    GW->>N4J: Sync graph nodes & edges

    U->>GW: Ingest signals
    GW->>PG: Store signals
    GW->>KF: Publish signal events

    U->>GW: Create & run scenario
    GW->>SS: Execute cascade simulation
    SS->>N4J: Load graph topology
    SS->>SS: Run Monte Carlo iterations
    SS->>S3: Store results
    SS->>GW: Return run status

    U->>GW: Get scorecard
    GW->>SC: Compute scores
    SC->>N4J: Load graph data
    SC->>SC: Calculate criticality & fragility
    SC->>GW: Return scorecard + recommendations
```

## Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| API Framework | FastAPI + Uvicorn | High-performance async Python API |
| Relational DB | PostgreSQL 16 | Metadata, users, projects |
| Graph DB | Neo4j 5.x | Dependency graph, centrality |
| Cache | Redis 7 | Caching, job status, Celery broker |
| Event Bus | Redpanda/Kafka | Signal and event streaming |
| Object Storage | MinIO / Azure Blob | Reports, run artifacts |
| Task Queue | Celery | Async simulation/scoring workers |
| UI Framework | React 18 + TypeScript | Dashboard |
| UI Components | Material UI 5 | Component library |
| Charts | Recharts | Data visualization |
| IaC | Terraform | Azure infrastructure |
| Container Orchestration | AKS + Helm | Kubernetes deployment |
| CI/CD | Azure Pipelines | Build, test, deploy |
| Observability | OpenTelemetry + Prometheus | Tracing, metrics |
| Logging | structlog (JSON) | Structured logging |

## Security

- JWT-based authentication (local static secret for dev, Key Vault for prod)
- CORS middleware with configurable origins
- Network policies in Kubernetes
- Secrets stored in Azure Key Vault (korenet-kv for certs, koreconfigsa for app secrets)
- TLS termination at ingress with wildcard certificates (korenetcloud)
- Non-root container execution
- Dependency scanning in CI pipeline
