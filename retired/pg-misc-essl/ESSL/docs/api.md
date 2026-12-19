<<<<<<< origin/main
# ESSL API Reference

Base URL: `http://localhost:8000` (local dev) | `https://essl-api.korenet.cloud` (production)

## Authentication

### Login
```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'
```
Response: `{"access_token": "eyJ...", "token_type": "bearer"}`

### Register
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "email": "admin@essl.dev", "password": "admin123", "tenant_name": "my-tenant"}'
```

All subsequent requests require: `Authorization: Bearer <token>`

## Projects

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/ | List projects |
| POST | /projects/ | Create project |
| GET | /projects/{id} | Get project |
| PUT | /projects/{id} | Update project |
| DELETE | /projects/{id} | Delete project |

## Entities

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/entities/ | List entities |
| POST | /projects/{pid}/entities/ | Create entity |
| POST | /projects/{pid}/entities/bulk | Bulk import entities |
| GET | /projects/{pid}/entities/{id} | Get entity |
| PUT | /projects/{pid}/entities/{id} | Update entity |
| DELETE | /projects/{pid}/entities/{id} | Delete entity |

### Create Entity Example
```bash
curl -X POST http://localhost:8000/projects/{pid}/entities/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "bank",
    "name": "First National Bank",
    "region": "Southern Africa",
    "buffer_capacity": 0.6,
    "failure_threshold": 0.85
  }'
```

## Dependencies

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/dependencies/ | List dependencies |
| POST | /projects/{pid}/dependencies/ | Create dependency |
| POST | /projects/{pid}/dependencies/bulk | Bulk import |
| GET | /projects/{pid}/dependencies/{id} | Get dependency |
| DELETE | /projects/{pid}/dependencies/{id} | Delete dependency |

## Signals

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /projects/{pid}/signals/ | Ingest signal |
| POST | /projects/{pid}/signals/bulk | Bulk ingest |
| GET | /projects/{pid}/signals/ | Query signals |

Query params: `entity_id`, `signal_type`, `start_time`, `end_time`

## Scenarios

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/scenarios/ | List scenarios |
| POST | /projects/{pid}/scenarios/ | Create scenario |
| GET | /projects/{pid}/scenarios/{id} | Get scenario |
| PUT | /projects/{pid}/scenarios/{id} | Update scenario |
| DELETE | /projects/{pid}/scenarios/{id} | Delete scenario |

## Runs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /runs/start | Start scenario run |
| GET | /runs/{id} | Get run status/results |
| GET | /runs/ | List runs |

## Alerts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/alerts/ | List alerts |
| POST | /projects/{pid}/alerts/ | Create alert |
| PUT | /projects/{pid}/alerts/{id}/resolve | Resolve alert |

## Reports

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /reports/generate | Generate report from run |

## Graph Service (port 8001)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /graph/centrality | Compute centrality rankings |
| GET | /graph/neighbors/{id} | Get entity neighbors |
| GET | /graph/path?source_id=X&target_id=Y | Find shortest path |
| GET | /graph/stats | Graph statistics |
| GET | /graph/subgraph?entity_id=X&depth=2 | Extract subgraph |

## Simulation Service (port 8003)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /simulation/cascade | Run cascade simulation |
| POST | /simulation/monte-carlo | Run Monte Carlo simulation |

## Scoring Service (port 8004)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /scoring/criticality | Criticality rankings |
| GET | /scoring/fragility | Fragility rankings |
| POST | /scoring/scorecard | Generate scorecard |
| GET | /scoring/recommendations | Get recommendations |

## Health & Metrics

All services expose:
- `GET /health` - Health check with dependency status
- `GET /metrics` - Prometheus metrics
=======
# ESSL API Reference

Base URL: `http://localhost:8000` (local dev) | `https://essl-api.korenet.cloud` (production)

## Authentication

### Login
```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "REDACTED_ROTATE"}'
```
Response: `{"access_token": "eyJ...", "token_type": "bearer"}`

### Register
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "email": "admin@essl.dev", "password": "REDACTED_ROTATE", "tenant_name": "my-tenant"}'
```

All subsequent requests require: `Authorization: Bearer <token>`

## Projects

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/ | List projects |
| POST | /projects/ | Create project |
| GET | /projects/{id} | Get project |
| PUT | /projects/{id} | Update project |
| DELETE | /projects/{id} | Delete project |

## Entities

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/entities/ | List entities |
| POST | /projects/{pid}/entities/ | Create entity |
| POST | /projects/{pid}/entities/bulk | Bulk import entities |
| GET | /projects/{pid}/entities/{id} | Get entity |
| PUT | /projects/{pid}/entities/{id} | Update entity |
| DELETE | /projects/{pid}/entities/{id} | Delete entity |

### Create Entity Example
```bash
curl -X POST http://localhost:8000/projects/{pid}/entities/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "bank",
    "name": "First National Bank",
    "region": "Southern Africa",
    "buffer_capacity": 0.6,
    "failure_threshold": 0.85
  }'
```

## Dependencies

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/dependencies/ | List dependencies |
| POST | /projects/{pid}/dependencies/ | Create dependency |
| POST | /projects/{pid}/dependencies/bulk | Bulk import |
| GET | /projects/{pid}/dependencies/{id} | Get dependency |
| DELETE | /projects/{pid}/dependencies/{id} | Delete dependency |

## Signals

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /projects/{pid}/signals/ | Ingest signal |
| POST | /projects/{pid}/signals/bulk | Bulk ingest |
| GET | /projects/{pid}/signals/ | Query signals |

Query params: `entity_id`, `signal_type`, `start_time`, `end_time`

## Scenarios

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/scenarios/ | List scenarios |
| POST | /projects/{pid}/scenarios/ | Create scenario |
| GET | /projects/{pid}/scenarios/{id} | Get scenario |
| PUT | /projects/{pid}/scenarios/{id} | Update scenario |
| DELETE | /projects/{pid}/scenarios/{id} | Delete scenario |

## Runs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /runs/start | Start scenario run |
| GET | /runs/{id} | Get run status/results |
| GET | /runs/ | List runs |

## Alerts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{pid}/alerts/ | List alerts |
| POST | /projects/{pid}/alerts/ | Create alert |
| PUT | /projects/{pid}/alerts/{id}/resolve | Resolve alert |

## Reports

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /reports/generate | Generate report from run |

## Graph Service (port 8001)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /graph/centrality | Compute centrality rankings |
| GET | /graph/neighbors/{id} | Get entity neighbors |
| GET | /graph/path?source_id=X&target_id=Y | Find shortest path |
| GET | /graph/stats | Graph statistics |
| GET | /graph/subgraph?entity_id=X&depth=2 | Extract subgraph |

## Simulation Service (port 8003)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /simulation/cascade | Run cascade simulation |
| POST | /simulation/monte-carlo | Run Monte Carlo simulation |

## Scoring Service (port 8004)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /scoring/criticality | Criticality rankings |
| GET | /scoring/fragility | Fragility rankings |
| POST | /scoring/scorecard | Generate scorecard |
| GET | /scoring/recommendations | Get recommendations |

## Health & Metrics

All services expose:
- `GET /health` - Health check with dependency status
- `GET /metrics` - Prometheus metrics
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
