# ESSL - Ecosystem Stress Test Lab

A microservices-based platform for modeling, simulating, and scoring ecosystem-level stress cascades across **financial**, **environmental**, and **enterprise** domains.

## Quickstart

### Prerequisites

- Docker & Docker Compose
- Make
- Python 3.11+ (for scripts)

### 1. Clone and Setup

```bash
git clone <repo-url>
cd ESSL
cp .env.example .env
```

### 2. Start All Services

```bash
make up
```

This starts: PostgreSQL, Neo4j, Redis, Redpanda (Kafka), MinIO, API Gateway, Graph Service, Ingestion Service, Simulation Service, Scoring Service, and the React UI.

### 3. Seed Demo Data

```bash
make seed
```

Seeds a cross-domain cascade example:
**Drought → Crop Failure → Food Inflation → FX Stress → Bank Liquidity → Corporate Defaults**

### 4. Run a Sample Scenario

```bash
make run-sample
```

Executes a cascade simulation and Monte Carlo analysis, printing results to stdout.

### 5. Access the Dashboard

- **UI**: http://localhost:3000
- **API Gateway**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

**Login**: `admin` / `admin123`

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────────┐
│  React UI   │────▶│ API Gateway  │────▶│ Graph Service     │
│  :3000      │     │ :8000        │     │ :8001 (Neo4j)     │
└─────────────┘     │              │     └──────────────────┘
                    │              │────▶┌──────────────────┐
                    │              │     │ Ingestion Service │
                    │              │     │ :8002 (Kafka)     │
                    │              │     └──────────────────┘
                    │              │────▶┌──────────────────┐
                    │              │     │ Simulation Svc    │
                    │              │     │ :8003 (Workers)   │
                    │              │     └──────────────────┘
                    │              │────▶┌──────────────────┐
                    └──────────────┘     │ Scoring Service   │
                                        │ :8004 (Workers)   │
                                        └──────────────────┘
```

## Make Targets

| Target | Description |
|--------|-------------|
| `make up` | Start all services |
| `make down` | Stop all services |
| `make down-clean` | Stop and remove volumes |
| `make logs` | Tail service logs |
| `make test` | Run unit tests |
| `make seed` | Seed demo data |
| `make run-sample` | Run sample scenario |
| `make migrate` | Run database migrations |
| `make lint` | Lint Python code |
| `make format` | Format Python code |
| `make typecheck` | Run mypy type checker |
| `make build` | Build Docker images |
| `make health` | Check service health |
| `make clean` | Remove build artifacts |

## Project Structure

```
ESSL/
├── services/
│   ├── api-gateway/          # Auth, routing, CRUD (FastAPI)
│   ├── graph-service/        # Neo4j graph operations
│   ├── ingestion-service/    # Signal ingestion + Kafka
│   ├── simulation-service/   # Cascade sim + Monte Carlo
│   └── scoring-service/      # Criticality/fragility scoring
├── ui/                       # React + TypeScript dashboard
├── shared/python/essl_common/ # Shared Python libraries
├── scripts/                  # seed.py, run_sample.py
├── infra/
│   ├── terraform/            # Azure IaC
│   └── helm/                 # Kubernetes Helm charts
├── docs/                     # Architecture, API, runbooks
├── tests/                    # Unit, integration, smoke tests
├── docker-compose.yml
├── Makefile
└── azure-pipelines.yml       # CI/CD pipeline
```

## Documentation

- [Architecture](docs/architecture.md) - System design with Mermaid diagrams
- [API Reference](docs/api.md) - All endpoints with curl examples
- [Data Model](docs/data-model.md) - PostgreSQL + Neo4j schemas
- [Scenarios Guide](docs/scenarios.md) - Templates and guidance
- [Security](docs/security.md) - Auth, secrets, OWASP baseline
- [Azure Deployment](docs/deployment-azure.md) - Terraform + Helm + Pipelines
- [Roadmap](docs/roadmap.md) - v1 through v5
- [Runbooks](docs/runbooks/) - Incident response, scaling

## Core Algorithms

### Criticality Score
```
Criticality = degree_centrality × betweenness × (1/substitutability_mean) × impact_weight(type)
```

### Fragility Score
```
Fragility = (exposure × sensitivity) - buffers
```

### Cascade Simulation
- Stepwise network contagion with time lags
- Node fails when stress ≥ failure_threshold
- Stress accumulates from upstream failed nodes weighted by edge strength

### Monte Carlo
- N iterations (default 200) with randomized shock parameters
- Returns P50/P95/P99 failure distributions and confidence intervals

## License

MIT
