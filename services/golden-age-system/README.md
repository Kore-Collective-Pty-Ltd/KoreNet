# Golden Age System (G.A.S.)

The Golden Age System is the evidence-verification and genesis-lifecycle
backbone for the KoreNet sovereign stack. It ingests LICK-signed sovereign
transaction receipts, evaluates 7-stage evidence chains using the canonical
`korenet_infrastructure/sovereign/transaction_blueprint.py` verifier
(vendored byte-identical at `goldenage/blueprint.py`, with a byte-equality
drift guard test), drives the 13-state GENESIS lifecycle against verified
evidence, and emits sovereign certification manifests.

**Execution posture:** this service never authorizes or performs financial
execution. `executionAuthorized` is a structural invariant — always `false`.
Receipts without a valid LICK signature are rejected before persistence.

## Architecture

| Module | Responsibility |
|---|---|
| `config.py` | Env parsing + provisioned-surface report (never logs secrets) |
| `lick.py` | HMAC-SHA256 LICK signing / verification (`hmac-sha256:` scheme) |
| `evidence.py` | Vendored shared evidence primitives (`korenet_infrastructure/sovereign/_evidence.py`) |
| `blueprint.py` | Vendored canonical verifier (`korenet_infrastructure/sovereign/transaction_blueprint.py`) — drift-guarded |
| `store.py` | `SqlServerStore` (durable, `gas.*` schema) + `VolatileStore` (honest degraded mode) |
| `events.py` | Transactional outbox → Service Bus dispatcher (at-least-once) |
| `receipts.py` | Receipt shape validation, hash/signature verification, idempotent ingest |
| `genesis.py` | 13-state GENESIS lifecycle, evidence-gated transitions, Block-07 probes |
| `gates.py` | Certification gates 01–10 + certification manifest (signed only when a key is provisioned AND all gates pass) |
| `capabilities.py` | Capability register with honest state classification |
| `desired_state.py` | Desired/observed state manifests + drift report (reported, never auto-remediated) |
| `korechain.py` | KoreChain RPC probe for Genesis Block 07 verification |
| `app.py` | FastAPI surface |

## Persistence

Microsoft SQL Server / Azure SQL exclusively. Schema: `migrations/001_golden_age_system.sql`
(applied through the reviewed `db/azure-sql` migration pipeline — never
auto-applied at startup). Tables: `gas.receipt`, `gas.evaluation`,
`gas.outbox`, `gas.genesis_state`, `gas.genesis_transition`,
`gas.audit_event`, `gas.gate_result`.

Without `GAS_SQL_CONNECTION_STRING` the service runs a `VolatileStore`
(readiness reports `durable=false` — honest degraded mode, never a false
durable claim). Outbox events queue until `SERVICE_BUS_NAMESPACE_FQDN` is
reachable and the workload identity holds Data-Sender.

## Configuration

| Variable | Purpose |
|---|---|
| `GAS_SQL_CONNECTION_STRING` | MSSQL/Azure SQL connection (required for durable mode) |
| `SERVICE_BUS_NAMESPACE_FQDN` | Service Bus namespace for outbox dispatch |
| `GAS_RECEIPT_LICK_KEY` | HMAC key verifying inbound receipt signatures (hex or UTF-8) |
| `GAS_SIGNING_LICK_KEY` | HMAC key signing certification manifests |
| `GAS_AUTH_ENFORCE` | `true` → mutating routes require fleet JWT |
| `GAS_JWT_PUBLIC_KEY` / `GAS_JWT_AUDIENCE` / `GAS_JWT_ISSUER` | Fleet JWT verification |
| `KORECHAIN_RPC_URL` | KoreChain JSON-RPC for Block 07 probe |
| `KORENET_SOVEREIGN_EVIDENCE_DIR` | Sealed evidence directory (falls back to writable temp) |
| `GAS_OUTBOX_DISPATCH_SECONDS` | Outbox sweep interval (default 10) |
| `GAS_MAX_RECEIPT_AGE_SECONDS` | Receipt freshness bound (default 3600) |

All secrets resolve through Key Vault / CSI — never committed.

## API surface

```
GET  /healthz · /readyz · /
POST /api/v1/gas/receipts                ingest a LICK-signed receipt (idempotent)
GET  /api/v1/gas/receipts/{t}/{txn}      chain state
POST /api/v1/gas/evaluate                run the blueprint verifier over the chain
GET  /api/v1/gas/evaluations[/{t}/{txn}] persisted evaluations
GET  /api/v1/gas/genesis                 lifecycle state + evidence
POST /api/v1/gas/genesis/advance         one evidence-gated transition
POST /api/v1/gas/genesis/drive           advance until first unmet gate (BLOCKED carries criteria)
GET  /api/v1/gas/capabilities            capability register
GET  /api/v1/gas/desired-state · /observed-state · /drift
GET  /api/v1/gas/gates                   gates 01–10 (fresh evaluation)
GET  /api/v1/gas/certification           certification manifest (unsigned candidate until authorized)
GET  /api/v1/gas/dashboard               real-state operational summary
```

## Genesis lifecycle

13 states, each with entry/exit criteria and evidence requirements:

`GENESIS_DISCOVERY → GENESIS_RECONCILIATION → GENESIS_DEPENDENCY_VALIDATION →
GENESIS_PRE_ACTIVATION_AUDIT → GENESIS_IMPLEMENTATION →
GENESIS_BLOCK07_VERIFICATION → GENESIS_MONETARY_LAYER_VALIDATION →
GENESIS_TRUST_ANCHOR_VALIDATION → GENESIS_GAS_INTEGRATION →
GENESIS_PRODUCTION_READINESS → GENESIS_FINAL_AUDIT →
GENESIS_SEAL_VERIFICATION → GENESIS_ACTIVATED`

Transitions that fail entry criteria return `BLOCKED` with the unmet
criteria — they never self-remediate gated surfaces.

## Tests

```bash
python -m pytest tests -q
```

Covers: vendored-engine byte parity with the canonical blueprint, receipt
ingest (valid, unsigned, tampered, duplicate), complete/incomplete chain
evaluation, genesis gating (cannot activate without evidence), certification
manifest signature posture, capability classification, honest drift/observed
state.

## Deployment

- `deploy/golden-age-system/k8s.yaml` — SA + ConfigMap + Deployment (2 replicas,
  non-root, read-only FS, topology spread) + Service + PDB + HPA.
- `deploy/golden-age-system/ingress.yaml` — mTLS-enforced ingress at
  `gas.korenet.cloud`.
- `config/fleet/service-inventory.option3.yaml` — registered under the
  `sovereign-lifecycle` domain.
- `config/registry/estate-discovery.vol3.yaml` — `KORE-MOD-05849`.
