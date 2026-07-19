# CORRIDOR Security Architecture

Corridor Performance Intelligence is a **read-only / propose-only** corridor
intelligence service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `COR_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `corridor.corridor_report` audit table; all outputs signed. |
| **Information disclosure** | No PII (opaque corridor/route identifiers only). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body validation, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All success rates, scores, cost ratios, FX spreads (bps) and tail-latency ratios
use exact `decimal.Decimal` (Python) / `NUMERIC`-equivalent decimal-string
serialization end-to-end — never IEEE-754 float. Ratios/scores/bps are serialized
as decimal strings across the API and events. No silent rounding (`ROUND_HALF_UP`
at fixed precision only where the model defines it).

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but no token** → `JWT_MISSING` (HTTP 401).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT invalid** → `JWT_INVALID` (HTTP 401).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); CORRIDOR
  refuses to fabricate a corridor view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

CORRIDOR has no execution surface. It cannot reroute traffic, throttle a corridor,
raise an alert, or change a fee. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Trigger | Meaning |
|---|---|---|
| `RB-COR-REROUTE-CORRIDOR-001` | Success rate below the reliability floor (FAILING) | Propose rerouting to a higher-reliability corridor on the same route. |
| `RB-COR-RAISE-SLA-ALERT-001` | p95 latency over the corridor target (breach) | Propose raising a latency SLA alert with the operator. |
| `RB-COR-RENEGOTIATE-FEE-001` | Cost ratio or FX spread over ceiling | Propose renegotiating the corridor fee / spread. |
| `RB-COR-THROTTLE-CORRIDOR-001` | DEGRADED with tail ratio (p99/p50) over ceiling | Propose throttling volume pending a stability review. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `COR_LICK_KEY` | Key Vault `corridor-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `COR_LICK_ALLOW_DEV_KEY=true` (never in
production).
