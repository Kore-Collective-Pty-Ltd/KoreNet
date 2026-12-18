# KoreNet Omega 20 — Access & Entitlement Intelligence (AEI)

> Upgrade #16 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only access + entitlement intelligence layer that turns a raw IAM
> access snapshot into explainable, LICK-signed intelligence — per-identity
> over-privilege, dormancy, RBAC drift and MFA-gap scoring — and PROPOSES gated
> revoke / disable / enforce-MFA / rightsize runbooks. **It revokes no
> permission, disables no identity, enforces no MFA and edits no role.** Ratios
> are exact Decimal.

---

## 1. Executive Summary

KoreNet runs a large identity footprint across users and service principals with
sprawling role and permission grants. AEI gives security/IAM engineers a single,
auditable answer to "which identities are over-privileged, dormant, drifting
from baseline, or missing MFA, and what should we safely tighten?". It scores
each identity's unused-permission ratio, dormancy, RBAC drift and MFA posture,
assigns an exact-Decimal risk score, then PROPOSES revoke-unused / disable-dormant
/ enforce-MFA / rightsize-role runbooks for a human to confirm.

## 2. Problem Statement

- Permission grants accrete; nobody sees the unused-vs-granted ratio per identity.
- Dormant identities linger long after a user or service goes idle.
- Role assignments drift from the least-privilege baseline unnoticed.
- Privileged identities without MFA are a standing, unquantified risk.
- "Which identities are unsafe, and why?" has no signed, explainable answer.

## 3. Goals / Non-Goals

**Goals:** deterministic over-privilege / dormancy / RBAC-drift / MFA scoring;
exact-Decimal unused-permission ratios and risk score; propose-only remediation
runbooks; full auditability (LICK-signed, correlationId, persisted).

**Non-Goals:** AEI does not revoke permissions, disable identities, enforce MFA
or edit roles. No autonomous execution. No LLM in the hot path (deterministic
core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph IAM
    I1[Identities: roles + baseline + granted/used permissions]
    I2[Last-active days + MFA state + privileged flag]
  end
  IAM -->|read-only snapshot| AEI
  subgraph AEI[omega20-access-intelligence]
    R1[access.py scoring]
    R2[engine.py]
    R3[runbooks.py propose-only]
    R4[security.py LICK + JWT]
    R5[upstream.py fail-closed IAM client]
  end
  AEI -->|LICK-signed report| Consumers[Security / Copilot / Teams]
  AEI -->|events| SB[(sentinel-events)]
  AEI -->|errors| ERR[(korenet-infrastructure-errors)]
  AEI -->|audit| PG[(PostgreSQL access)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; ratios are `Decimal`. |
| `access.py` | Per-identity over-privilege, dormancy, RBAC drift, MFA-gap scoring. |
| `runbooks.py` | Propose-only revoke / disable / enforce-MFA / rightsize runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only IAM snapshot client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Input: `Identity` (name, type user/service, roles, baselineRoles,
grantedPermissions, usedPermissions, lastActiveDaysAgo, mfaEnabled, privileged)
carried inside an `AccessSnapshot`. Outputs: `IdentityRisk` (status, riskScore,
unusedPermissions, unusedRatio, overPrivileged, dormant, daysInactive, mfaGap,
extraRoles, missingRoles, rationale), `RunbookProposal`, and the top-level
`AccessReport` (LICK-signed). Ratios and the risk score are exact `Decimal`.

## 7. Over-Privilege Scoring

`unusedRatio = |granted − used| / |granted|` (exact Decimal, 4dp). An identity is
`overPrivileged` when it has ≥1 granted permission and `unusedRatio ≥
AEI_OVERPRIVILEGE_RATIO` (default 0.3).

## 8. Dormancy

An identity is `dormant` when `lastActiveDaysAgo ≥ AEI_DORMANT_DAYS`
(default 90). Dormancy alone flips the identity to `FAIL`.

## 9. RBAC Drift

Against a supplied `baselineRoles` set: `extraRoles = roles − baseline` and
`missingRoles = baseline − roles`. Extra roles beyond baseline raise the risk
score and (absent a harder failure) set status to `WARN`.

## 10. MFA Gap

`mfaGap` is true when an identity is `privileged`, `AEI_REQUIRE_MFA_FOR_PRIVILEGED`
is set (default true) and MFA is not enabled. An MFA gap flips the identity to
`FAIL`.

## 11. Risk Score & Status

Exact-Decimal points, capped at 100: `unusedRatio·40` + `30` if dormant + `25`
if MFA gap + `10` per extra role + `15` if privileged **and** over-privileged.
Status is `FAIL` when dormant, MFA-gapped, or privileged-and-over-privileged;
`WARN` when over-privileged or role-drifted; else `OK`. Identities are returned
sorted by descending risk score.

## 12. Health Verdict

`allIdentitiesHealthy` is true only when every identity is `OK`. `failingCount`
counts `FAIL` identities. Any failure flips the report and raises the emitted
event severity to HIGH.

## 13. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-AEI-REVOKE-UNUSED-PERM-001` | Over-privileged identity (unused grants). |
| `RB-AEI-DISABLE-DORMANT-001` | Dormant identity (inactive ≥ threshold). |
| `RB-AEI-ENFORCE-MFA-001` | Privileged identity without MFA. |
| `RB-AEI-RIGHTSIZE-ROLE-001` | RBAC drift (roles beyond baseline). |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. AEI only proposes.

## 14. API Surface

REST: `/api/v1/access/analyze`, `/api/v1/access/report`,
`/api/v1/access/identities`, `/api/v1/access/drift`, plus `/health`, `/readyz`.
Optional GraphQL at `/graphql`. Full contract in [openapi.yaml](openapi.yaml)
and [schema.graphql](schema.graphql).

## 15. MCP Server

`mcp-access-intelligence-server` proxies the read-only REST surface for fleet
tooling over stdio + HTTP `/mcp`. Every call is correlationId-tagged; failures
route to `korenet-infrastructure-errors`.

## 16. Event Model

Events → `sentinel-events` (subscription `korenet-aei-consumer`) as
`aei.report`. Errors → `korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 17. Persistence

Optional PostgreSQL schema `access` (append-only `access_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (AEI stays fully functional as a pure analyzer).

## 18. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 19. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, identity health, failing-identity count, error rate, latency.

## 20. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Access & Entitlement Intelligence" model. See
[fabric-integration.md](fabric-integration.md).

## 21. Teams / Copilot Integration

Adaptive Cards for over-privilege, dormancy, RBAC drift and MFA gaps; read-only
Copilot tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 22. Deployment

`deploy/omega20/access-intelligence/` — `ingress.yaml` (mTLS), `terraform/`,
`bicep/` (`main.bicep`, `main.bicepparam`), `azure-devops/pipeline.yml`. CI/CD
via `.github/workflows/omega20-aei-cicd.yml` (OIDC only, per-run
`AZURE_CONFIG_DIR` isolation, health-gated rollout with auto-rollback).

## 23. Configuration

All via environment (see [.env.example](../../../services/omega20/access-intelligence/.env.example)).
Key knobs: `AEI_DORMANT_DAYS`, `AEI_OVERPRIVILEGE_RATIO`,
`AEI_REQUIRE_MFA_FOR_PRIVILEGED`, `AEI_AUTH_ENFORCE`, `AEI_LICK_ALLOW_DEV_KEY`,
`AEI_METRICS_API_BASE_URL`, `AEI_EVENT_TOPIC`, `AEI_ERROR_TOPIC`.

## 24. Testing

8 unit tests (`pytest`) covering identity statuses, analysis detail, engine
signed report + proposals, LICK sign/verify, LICK-disabled refusal, JWT
fail-closed (enforced/missing), JWT not-enforced anonymous, and upstream
fail-closed. Lint: `black` + `isort`.

```bash
cd services/omega20/access-intelligence
export PYTHONPATH=$PWD AEI_LICK_ALLOW_DEV_KEY=true
python -m pytest tests/ -q
```

## 25. Failure Modes & Recovery

| Failure | Behaviour |
|---|---|
| Upstream down | `UPSTREAM_UNREACHABLE` (502) + error routed; `/analyze` still works with supplied snapshots. |
| Upstream unset | `UPSTREAM_NOT_CONFIGURED` (503) fail-closed. |
| LICK key missing | `LICK_KEY_NOT_PROVISIONED` (503). |
| JWT missing/invalid (enforced) | `JWT_MISSING` (401) / `JWT_INVALID` (401). |
| PostgreSQL down | Persistence no-ops; core analysis unaffected. |
| Service Bus down | Events log-only; no crash. |

## 26. Roadmap

- Time-decayed permission-usage windows (30/60/90-day rolling ratios).
- Peer-group baseline inference for identities with no supplied baseline.
- Just-in-time / standing-access separation and expiry recommendations.
- Cross-join with the Audit #? and Compliance mesh for evidence-linked findings.

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal ratios •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
