# KoreNet Omega 20 — Data Residency & Sovereignty Intelligence (RES)

> Upgrade #18 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only data-residency + sovereignty intelligence layer that turns a raw
> data-asset snapshot into explainable, LICK-signed intelligence — per-asset
> sovereignty scoring across residency / boundary / cross-border / policy
> dimensions — and PROPOSES gated remediation runbooks. **It migrates nothing,
> blocks no flow, attaches no policy, and pins no region.** Scores are exact
> Decimal.

---

## 1. Executive Summary

KoreNet stores regulated data (PII, PCI, PHI, SECRET) across many regions.
RES gives compliance/platform engineers a single, auditable answer to "is every
data asset inside its allowed residency boundary, and where is sovereignty at
risk?". It scores each asset's region-of-record, out-of-boundary replication,
cross-border flows, and residency-policy coverage, then PROPOSES migrate /
block-cross-border / attach-policy / pin-region runbooks for a human to confirm.

## 2. Problem Statement

- Data residency posture is opaque; no single explainable sovereignty view.
- Region-of-record drift outside the allowed set goes unnoticed.
- Replicas and cross-border flows land in disallowed zones silently.
- Residency-requiring classifications (PII/PCI/PHI/SECRET) run without a policy.
- "Which assets are non-compliant, and what should we safely do?" has no signed
  answer.

## 3. Goals / Non-Goals

**Goals:** deterministic per-asset sovereignty scoring; region-of-record and
boundary assessment; cross-border flow detection; residency-policy coverage;
propose-only remediation runbooks; full auditability (LICK-signed,
correlationId, persisted); exact Decimal scores.

**Non-Goals:** RES does not migrate data, block a flow, attach a policy, or pin
a region. No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Source
    S1[Data assets: region-of-record + actual regions + allowed regions]
    S2[Cross-border flows + residency policy + classification]
  end
  Source -->|read-only snapshot| RES
  subgraph RES[omega20-residency-intelligence]
    R1[checks.py residency/boundary/cross-border/policy]
    R2[engine.py]
    R3[runbooks.py propose-only]
    R4[security.py LICK + JWT]
    R5[upstream.py fail-closed catalog client]
  end
  RES -->|LICK-signed report| Consumers[Compliance / Copilot / Teams]
  RES -->|events| SB[(sentinel-events)]
  RES -->|errors| ERR[(korenet-infrastructure-errors)]
  RES -->|audit| PG[(PostgreSQL residency)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; sovereignty scores are `Decimal`. |
| `checks.py` | Deterministic residency/boundary/cross-border/policy scoring. |
| `runbooks.py` | Propose-only migrate/block/attach/pin runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only catalog snapshot client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `DataAsset` (name, namespace, classification, regionOfRecord,
actualRegions, allowedRegions, crossBorderFlows, residencyPolicy) and
`ResidencySnapshot` (assets + capturedAt). Outputs: `DimensionResult`,
`AssetResidency`, `RunbookProposal`, and the top-level `ResidencyReport`
(LICK-signed). Sovereignty scores are exact `Decimal`.

## 7. Residency Dimension

Region-of-record posture. Region-of-record outside the allowed set → FAIL
(score 0). A residency-requiring asset (classification in
`RES_CLASSIFICATIONS_REQUIRING_RESIDENCY`) with no pinned region-of-record →
WARN (score 0.5). Region-of-record inside the allowed set → PASS (score 1). All
exact Decimal.

## 8. Boundary Dimension

Out-of-boundary replication. `outOfBoundary = actualRegions − allowedRegions`.
Any out-of-boundary replica → FAIL with score `1 − (outOfBoundary / actualRegions)`.
No allowed boundary or no actual regions declared → not assessable (PASS).

## 9. Cross-Border Dimension

Disallowed flow destinations. `crossBorder = crossBorderFlows − allowedRegions`.
Any disallowed flow → FAIL with score `1 − (crossBorder / crossBorderFlows)`. No
allowed boundary or no flows declared → not assessable (PASS).

## 10. Policy Dimension

Residency-policy coverage. Not required (classification not in the residency set)
or policy present → PASS. Residency-requiring asset with no policy and
`RES_REQUIRE_POLICY=true` → FAIL (score 0). Same gap with enforcement disabled →
WARN (score 0.5, advisory).

## 11. Sovereignty Score & Asset Status

`sovereigntyScore` is the exact-Decimal mean of the four dimension scores,
quantized to 4 places (`ROUND_HALF_UP`). Asset status: **VIOLATION** on any hard
breach (region-of-record violation, out-of-boundary replication, disallowed
cross-border flow, or an enforced policy gap); **WARN** on a soft signal
(advisory policy gap or an unpinned residency-requiring region); else
**COMPLIANT**. Assets are sorted VIOLATION → WARN → COMPLIANT, then by ascending
sovereignty score.

## 12. Health Verdict

`allAssetsCompliant` is true only when every asset is COMPLIANT. `violationCount`
counts VIOLATION assets. Any violation raises the emitted `res.report.generated`
event severity to MEDIUM.

## 13. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-RES-MIGRATE-ASSET-001` | Region-of-record violation or out-of-boundary replication. |
| `RB-RES-BLOCK-CROSSBORDER-001` | Disallowed cross-border flow(s). |
| `RB-RES-ATTACH-POLICY-001` | Residency-requiring asset with no policy. |
| `RB-RES-PIN-REGION-001` | Residency-requiring asset with no pinned region-of-record. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Proposals are capped at
50 assets per report.

## 14. API Surface

REST: `/api/v1/residency/analyze`, `/report`, `/score`, plus `/health`,
`/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-res-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json). Emitted event types:
`res.service.started`, `res.report.generated`.

## 16. Persistence

Optional PostgreSQL schema `residency` (append-only `residency_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (RES stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, all-assets-compliant status, violation count, error rate, latency,
readiness.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Data Residency & Sovereignty" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for violations, cross-border flows, and policy gaps; read-only
Copilot tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Configuration

All via environment. Key knobs: `RES_CLASSIFICATIONS_REQUIRING_RESIDENCY`
(default `PII,PCI,PHI,SECRET`), `RES_REQUIRE_POLICY` (default true),
`RES_AUTH_ENFORCE`, `RES_AUTH_AUDIENCE` (`korenet-fleet`), `RES_AUTH_ISSUER`
(`https://auth.korenet.cloud`), `RES_LICK_KEY`, `RES_METRICS_API_BASE_URL`,
`RES_UPSTREAM_TIMEOUT_SECONDS`, `RES_EVENT_TOPIC` (`sentinel-events`),
`RES_ERROR_TOPIC` (`korenet-infrastructure-errors`).

## 22. Failure Modes & Recovery

| Failure | Behaviour |
|---|---|
| Upstream down | `UPSTREAM_UNREACHABLE` / `UPSTREAM_HTTP_ERROR` (502) + error routed; `/analyze` and `/score` still work with supplied assets. |
| Upstream unset | `UPSTREAM_NOT_CONFIGURED` (503) fail-closed on `/report`. |
| LICK key missing | `LICK_KEY_NOT_PROVISIONED` (503). |
| JWT enforced, key missing | `JWT_KEY_NOT_PROVISIONED` (503); bad/absent token → `JWT_INVALID` / `JWT_MISSING` (401). |
| PostgreSQL down | Persistence no-ops; core analysis unaffected. |
| Service Bus down | Events log-only (`res.bus.unavailable`); no crash. |

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal scores •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
