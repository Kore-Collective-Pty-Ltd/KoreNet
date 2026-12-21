# ALIE Specification Suite

**Autonomous Liquidity Intelligence Engine** — Complete production-ready configuration, contract, and governance artifact suite for regulated financial environments.

## Repository Layout

```
alie-spec/
  README.md                                          ← This file

  config/
    liquidity_objective.schema.json                  ← JSON Schema (draft-07) for objective configuration
    alie_policy.default.yaml                         ← Default policy ruleset (PEP, risk, governance, audit)

  openapi/
    alie.openapi.v1.yaml                             ← OpenAPI 3.1 contract (REST API)

  proto/
    alie.v1.proto                                    ← gRPC proto3 contract (9 services)

  events/
    cloudevents.envelope.schema.json                 ← CloudEvents 1.0 envelope schema
    payloads/
      alie.decision.made.v1.schema.json              ← Decision event payload schema
      alie.pep.authorization.v1.schema.json          ← PEP authorization event payload schema
      alie.execution.updated.v1.schema.json          ← Execution state-change event payload schema
      alie.schema.deprecation.v1.schema.json         ← Schema deprecation event payload schema
    examples/
      decision_made.event.json                       ← Realistic decision event example
      pep_authorized.event.json                      ← PEP authorization event example
      execution_updated.event.json                   ← Execution updated event example
      schema_deprecation.event.json                  ← Schema deprecation event example

  pep/
    opa/
      alie_pep.rego                                  ← OPA Rego policy (default-deny, obligations)
      data.static.json                               ← Static reference data (limits, allowed instruments)
      README.md                                      ← OPA usage, testing, input schema
    cedar/
      alie_pep.cedar                                 ← Cedar policy alternative
      README.md                                      ← Cedar entity model, testing

  kafka/
    topics.yaml                                      ← Topic definitions (partitions, retention, compression)
    acls.yaml                                        ← ACL examples (producer, consumer, admin, ops)
    conventions.md                                   ← Topic naming, partition key strategy, ordering
    retention_compaction.md                           ← Retention and compaction policy per topic
    dlq_contract.schema.json                         ← Dead letter queue record schema
    dlq_handler_pseudocode.md                        ← DLQ handler logic (retry, park, alert)
    consumer_group_naming.md                         ← Consumer group naming convention and registry

  governance/
    idempotency_and_versioning.md                    ← Idempotency scope, retention, replay, versioning
    state_machines.md                                ← Objective, decision, execution, policy lifecycles
    error_codes.md                                   ← Canonical error codes, HTTP/gRPC mapping, retryability
    slos_and_rate_limits.md                           ← SLOs per endpoint, rate limits, backoff, circuit breaker
```

## Architecture

ALIE operates across three planes:

### Control Plane (REST/gRPC API)

The control plane manages ALIE configuration and governance:

- **Objectives**: Define liquidity targets, constraints, risk policies, and execution parameters.
- **Policies**: Immutable policy versions with dual-approval governance.
- **Approvals**: Human approval workflows for stressed-market and high-risk decisions.
- **Telemetry**: Health checks, metrics, and engine state.

API contracts are defined in `openapi/alie.openapi.v1.yaml` (REST) and `proto/alie.v1.proto` (gRPC). Both contracts are semantically aligned — field names, enums, and error codes are consistent across both.

### Hot Path (PEP + Execution)

The hot path handles real-time decision evaluation and trade execution:

```
Decision Engine → PEP Authorize → Execution Submit → Venue
```

1. Engine evaluates market conditions and generates a decision.
2. PEP evaluates the decision against OPA/Cedar policy. Returns `allow`, `deny`, or `allow_with_obligations`.
3. If allowed, execution is submitted with a `pep_attestation_token` (60-second TTL).
4. Execution state transitions are tracked through the state machine (`PENDING_PEP` → `AUTHORIZED` → `SUBMITTED` → `FILLED`).

**Default-deny**: Execution submission requires a valid PEP attestation. Without it, the request is rejected with `ALIE-4222`.

### Event Plane (Kafka + CloudEvents)

The event plane provides an immutable, ordered record of all ALIE activity:

- **CloudEvents 1.0 envelope** with required extensions: `correlation_id`, `partitionkey`, optional `traceparent`.
- **At-least-once delivery** with consumer deduplication on event `id`.
- **Partition key = `objective_id`** for per-objective ordering.
- **6 topics**: `alie.decisions`, `alie.pep`, `alie.executions`, `alie.governance` (compacted), `alie.system`, `alie.dlq`.

## Quickstart Validation

### 1. Validate JSON Schemas

```bash
# Install ajv-cli
npm install -g ajv-cli

# Validate objective schema is valid JSON Schema draft-07
ajv compile -s config/liquidity_objective.schema.json --spec=draft7

# Validate CloudEvents envelope schema
ajv compile -s events/cloudevents.envelope.schema.json --spec=draft7

# Validate event examples against envelope schema
ajv validate -s events/cloudevents.envelope.schema.json -d events/examples/decision_made.event.json --spec=draft7
ajv validate -s events/cloudevents.envelope.schema.json -d events/examples/pep_authorized.event.json --spec=draft7
ajv validate -s events/cloudevents.envelope.schema.json -d events/examples/execution_updated.event.json --spec=draft7
ajv validate -s events/cloudevents.envelope.schema.json -d events/examples/schema_deprecation.event.json --spec=draft7

# Validate DLQ contract schema
ajv compile -s kafka/dlq_contract.schema.json --spec=draft7
```

### 2. Validate YAML

```bash
# Install yamllint
pip install yamllint

# Validate policy YAML
yamllint config/alie_policy.default.yaml

# Validate Kafka topics YAML
yamllint kafka/topics.yaml

# Validate Kafka ACLs YAML
yamllint kafka/acls.yaml
```

### 3. Validate OpenAPI

```bash
# Install spectral
npm install -g @stoplight/spectral-cli

# Lint OpenAPI contract
spectral lint openapi/alie.openapi.v1.yaml
```

### 4. Validate Protobuf

```bash
# Install protoc (protocol buffer compiler)
# Compile proto to verify syntax
protoc --proto_path=proto --descriptor_set_out=/dev/null proto/alie.v1.proto
```

### 5. Test OPA Policy

```bash
# Install OPA
# https://www.openpolicyagent.org/docs/latest/#running-opa

# Evaluate a sample input
opa eval -d pep/opa/alie_pep.rego -d pep/opa/data.static.json \
  -i <(echo '{
    "action": "execute_rebalance",
    "objective_id": "OBJ-TREA-USD00001",
    "context": {
      "instrument": "US-TBILL-3M",
      "venue": "TRACE",
      "notional": 2500000,
      "side": "buy",
      "market_regime": "normal"
    },
    "risk_flags": {
      "var_breached": false,
      "liquidity_floor_breached": false,
      "volatility_cap_breached": false
    },
    "pep_attestation_present": true
  }') "data.alie.pep.result"
```

## Cross-Artifact Consistency

All artifacts share the same field names and semantics:

| Concept | OpenAPI Field | Proto Field | CloudEvents Field | OPA Input Field |
|---------|--------------|-------------|-------------------|-----------------|
| Objective ID | `objective_id` | `objective_id` | `data.objective_id` | `input.objective_id` |
| Decision outcome | `decision` (allow/deny/allow_with_obligations) | `PEPDecision` enum | `data.decision` | `result.decision` |
| PEP attestation | `pep_attestation_token` | `pep_attestation_token` | `data.attestation_id` | N/A (output) |
| Market condition | `market_condition` | `MarketCondition` enum | `data.market_condition` | `input.context.market_regime` |
| Execution status | `status` enum (8 states) | `ExecutionStatus` enum | `data.status` | N/A |
| Correlation ID | Header `X-Correlation-ID` | metadata | `correlation_id` extension | N/A |
| Idempotency key | Header `Idempotency-Key` | metadata | N/A | N/A |
| Version (concurrency) | `expected_version` / `version` | `expected_version` / `version` | N/A | N/A |

## Production Hardening Checklist

### Security

- [ ] TLS 1.3 minimum on all endpoints (API, gRPC, Kafka)
- [ ] mTLS between ALIE engine and all internal services
- [ ] JWT validation with RS256 or ES256 (no HS256 in production)
- [ ] HMAC-SHA256 webhook signatures verified by all subscribers
- [ ] OPA/Cedar policy deployed as sidecar or embedded (not remote HTTP)
- [ ] Azure Key Vault for all secrets (attestation signing keys, webhook secrets, Kafka credentials)
- [ ] Key rotation every 30 days (automated via Key Vault rotation policy)
- [ ] PEP bypass disabled (`pep.bypass_allowed: false`) and verified in CI

### Data Integrity

- [ ] Idempotency keys stored in Azure Redis Cache with 48-hour TTL
- [ ] Optimistic concurrency enforced on all mutable resources
- [ ] Kafka producers configured with `acks=all`, `enable.idempotence=true`
- [ ] Kafka `min.insync.replicas=2` on all topics
- [ ] Consumer deduplication store (Redis) with 48-hour retention
- [ ] Audit trail entries include SHA-256 hash for tamper detection
- [ ] Config registry is append-only (immutable versions)

### Availability

- [ ] PEP service: 99.99% availability (< 53 minutes downtime/year)
- [ ] Execution service: 99.99% availability
- [ ] Health check endpoint responds in < 10ms p99
- [ ] Circuit breaker configured for all external dependencies
- [ ] Graceful degradation: engine halts on PEP unavailability (fail-closed)
- [ ] Kubernetes readiness/liveness probes connected to `/telemetry/health`

### Observability

- [ ] Distributed tracing with W3C `traceparent` header propagation
- [ ] `correlation_id` propagated across all events in a decision chain
- [ ] Structured JSON logging with `correlation_id`, `objective_id`, `decision_id`
- [ ] Prometheus metrics exported at `/telemetry/metrics`
- [ ] Consumer group lag monitored with alerting thresholds (see `retention_compaction.md`)
- [ ] DLQ message count monitored with WARNING (> 0) and CRITICAL (> 100) thresholds

### Governance

- [ ] Dual-approval enforced for all policy changes
- [ ] Same-role approval prohibited
- [ ] Human approval required in stressed market conditions
- [ ] All decisions include explainability trace (rationale + factors)
- [ ] Audit trail retained for 10 years (3,650 days)
- [ ] Schema deprecation follows 90-day dual-emit window

### Kafka Operations

- [ ] Topics created with correct partition counts and replication factor (see `topics.yaml`)
- [ ] ACLs applied per `acls.yaml` (principle of least privilege)
- [ ] Consumer groups registered in `consumer_group_naming.md` before deployment
- [ ] Schema Registry subjects registered with BACKWARD compatibility
- [ ] DLQ handler deployed and monitored
- [ ] Compaction verified on `alie.governance` topic

### Pre-Deployment Validation

- [ ] All JSON schemas compile with `ajv compile --spec=draft7`
- [ ] All event examples validate against envelope + payload schemas
- [ ] OpenAPI contract lints clean with Spectral
- [ ] Proto compiles with `protoc` without errors
- [ ] OPA policy evaluates correctly with sample inputs
- [ ] Integration test: decision → PEP → execution → event emission → webhook delivery
