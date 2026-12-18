# KoreNet Omega 20 - Dependency & Supply-Chain Intelligence (SCI)

> Upgrade #15 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only supply-chain intelligence layer that turns a raw supply-chain
> snapshot (components + SBOM baseline) into explainable, LICK-signed
> intelligence - per-component CVE exposure, license risk, provenance
> attestation, and an SBOM diff - then PROPOSES gated patch/upgrade/replace/block
> runbooks. **It patches, upgrades, replaces, and blocks nothing.** Risk scores
> are exact Decimal.

---

## 1. Executive Summary

KoreNet ships dozens of services with large, transitive dependency graphs. SCI
gives platform/security engineers a single, auditable answer to "which
components are risky, why, and what should we safely do about it?". For each
component it scores CVE exposure (counts by severity + CISA KEV), license risk
(deny/warn lists), and provenance attestation, diffs the current component set
against an SBOM baseline, then PROPOSES patch / upgrade / replace / block
runbooks for a human to confirm.

## 2. Problem Statement

- Dependency risk is opaque; no single explainable per-component verdict.
- Known-exploited (KEV) CVEs and critical/high CVEs are noticed late.
- Restricted-license components (AGPL/SSPL/GPL-3.0) leak into builds.
- Components drift out of line with the approved SBOM baseline.
- Unattested (no provenance) components enter the supply chain unnoticed.

## 3. Goals / Non-Goals

**Goals:** deterministic per-component risk scoring; SBOM diff; propose-only
remediation runbooks; full auditability (LICK-signed, correlationId, persisted);
exact Decimal risk scores.

**Non-Goals:** SCI does not patch, upgrade, replace, or block any component. No
autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Source
    C1[Components: name, version, license, attested, vulnerabilities]
    C2[SBOM baseline: name, version]
  end
  Source -->|read-only snapshot| SCI
  subgraph SCI[omega20-supplychain-intelligence]
    R1[risk.py assess_components + diff_sbom]
    R2[engine.py pipeline]
    R3[runbooks.py propose-only]
    R4[security.py LICK + JWT]
    R5[upstream.py read-only scan source]
  end
  SCI -->|LICK-signed report| Consumers[Security / SRE / Copilot / Teams]
  SCI -->|events| SB[(sentinel-events)]
  SCI -->|errors| ERR[(korenet-infrastructure-errors)]
  SCI -->|audit| PG[(PostgreSQL supplychain)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | `new_correlation_id`, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; `riskScore` is `Decimal`. |
| `risk.py` | Per-component CVE/license/provenance scoring + `diff_sbom`. |
| `runbooks.py` | Propose-only patch/upgrade/replace/block runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only scan/SBOM client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `Component` (name, version, license, direct, attested, `vulnerabilities`
- each a `Vulnerability` with id, severity, `fixedVersion`, `kev`) and
`BaselineEntry` (name, version), wrapped in `SupplyChainSnapshot`. Outputs:
`ComponentRisk`, `SbomDiff`, `RunbookProposal`, and the top-level
`SupplyChainReport` (LICK-signed). `riskScore` is exact `Decimal`.

## 7. Per-Component Risk Scoring

Deterministic points total (`risk.py`), capped at 100:

| Signal | Points |
|---|---|
| CVE (per finding) | CRITICAL 40, HIGH 20, MEDIUM 8, LOW 2 |
| Any KEV present | +25 |
| License DENIED | +30 |
| License WARN | +10 |
| Missing attestation (when required) | +15 |

`riskScore = min(100, sum)`. Findings are counted per severity and the highest
severity becomes `maxSeverity`. `fixable` is true when a critical/high CVE has a
published `fixedVersion`. All arithmetic is exact `Decimal`.

## 8. License Risk

License id is checked against `SCI_LICENSE_DENYLIST`
(default `AGPL-3.0,SSPL-1.0,GPL-3.0,commercial-restricted`) then
`SCI_LICENSE_WARNLIST` (default `GPL-2.0,LGPL-3.0,LGPL-2.1`), yielding
`DENIED` / `WARN` / `ALLOWED`.

## 9. Component Status Verdict

- **FAIL** when any of: `criticalCount > SCI_MAX_CRITICAL_CVES`,
  `highCount > SCI_MAX_HIGH_CVES`, license `DENIED`, KEV present, or
  (attestation required and not attested).
- **WARN** when license `WARN`, or any medium CVE, or not attested.
- **OK** otherwise. Components are sorted by `riskScore` descending.

## 10. SBOM Diff

`diff_sbom` compares the current component name/version map against the baseline:
`added` (names not in baseline), `removed` (baseline names not present), and
`versionChanged` (`name:old->new`). `hasChange` is true when any list is
non-empty.

## 11. Health Verdict

`allComponentsHealthy` is true only when every component is `OK`. `failingCount`
counts `FAIL` components. Any failure flips the report and raises the emitted
`sci.report` event severity to HIGH.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-SCI-PATCH-CVE-001` | Fixable critical/high CVE (fixed version known). |
| `RB-SCI-UPGRADE-COMPONENT-001` | Component behind SBOM baseline, or critical/high CVE with no published fix. |
| `RB-SCI-REPLACE-LICENSE-RISK-001` | Denied-license component. |
| `RB-SCI-BLOCK-UNATTESTED-001` | Missing provenance attestation (when required). |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase and
`executionTool: runbooks_execute`. Execution is out of band via the gated
runbook executor + PNR preflight. SCI itself executes nothing.

## 13. API Surface

REST: `/api/v1/supplychain/analyze`, `/report`, `/components`, `/sbom-diff`,
plus `/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-supplychain-intelligence-server` exposes read-only tools
(`sci_getReport`, `sci_analyze`, `sci_components`, `sci_sbomDiff`) over stdio +
HTTP `/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events -> `sentinel-events` (subscription `korenet-sci-consumer`), authoritative
type `sci.report`. Errors -> `korenet-infrastructure-errors` (SecurityError
severity HIGH, UpstreamError severity MEDIUM). Bus lifecycle log events:
`sci.bus.connected`, `sci.bus.unavailable`, `sci.bus.publish_failed`. Contracts
in [eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `supplychain` (append-only `supplychain_report`). DDL
in [postgres-schema.sql](postgres-schema.sql). No connection string
(`KORENET_PG_CONNECTION_STRING` unset) => store is a no-op (SCI stays fully
functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed (`NO_SIGNATURE_NO_TRUST`), JWT-verified (RS256, enforced
via `SCI_AUTH_ENFORCE`), mTLS at ingress, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces (Azure Monitor + OTLP exporters),
dashboard in [observability-dashboard.json](observability-dashboard.json). Key
SLIs: report rate, all-components-healthy, failing count, component-FAIL events,
SBOM changes, remediation proposals, error rate, latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze->silver->gold) feeding a
Power BI supply-chain posture model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for failing components, SBOM changes, and remediation proposals;
read-only Copilot tools. See
[teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/supplychain-intelligence/` - `k8s.yaml` (SCI + MCP deployments,
HPA, PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-sci-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see
[.env.example](../../../services/omega20/supplychain-intelligence/.env.example)).
Key knobs: `SCI_METRICS_API_BASE_URL`, `SCI_UPSTREAM_TIMEOUT_SECONDS`,
`SCI_LICENSE_DENYLIST`, `SCI_LICENSE_WARNLIST`, `SCI_MAX_CRITICAL_CVES`,
`SCI_MAX_HIGH_CVES`, `SCI_REQUIRE_ATTESTATION`, `SCI_AUTH_ENFORCE`,
`SCI_LICK_KEY`, `SCI_LICK_ALLOW_DEV_KEY`.

## 23. Testing

Unit tests (`pytest`) covering CVE severity counting + KEV, license deny/warn,
attestation gating, component status verdicts, risk-score points cap, SBOM diff
(added/removed/version-changed), engine + LICK signing, propose-only runbooks,
healthy-snapshot no-op, LICK sign/verify, JWT fail-closed, and upstream
fail-closed. Lint: `black` + `isort`. MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega20/supplychain-intelligence
export PYTHONPATH=$PWD SCI_LICK_ALLOW_DEV_KEY=true
python -m pytest tests/ -q
```

## 24. Failure Modes & Recovery

| Failure | Behaviour |
|---|---|
| Upstream down | `UPSTREAM_UNREACHABLE` (502) + error routed; `/analyze` still works with supplied snapshots. |
| Upstream HTTP error | `UPSTREAM_HTTP_ERROR` (502) + error routed. |
| Upstream unset | `UPSTREAM_NOT_CONFIGURED` (503) fail-closed on `/report`. |
| LICK key missing | `LICK_KEY_NOT_PROVISIONED` (503); no unsigned authoritative output. |
| JWT enforced, key missing | `JWT_KEY_NOT_PROVISIONED` (503). |
| JWT missing / invalid | `JWT_MISSING` (401) / `JWT_INVALID` (401). |
| PostgreSQL down | Persistence no-ops; core analysis unaffected. |
| Service Bus down | Events log-only; no crash. |

## 25. Roadmap

- VEX (Vulnerability Exploitability eXchange) ingestion to suppress non-exploitable CVEs.
- EPSS scoring overlay to prioritise fixable CVEs by exploit probability.
- Transitive dependency graph analysis (direct vs indirect blast radius).
- License-obligation join (copyleft propagation) with the compliance mesh.

---

**Doctrine:** read-only - propose-only - LICK-signed - exact Decimal scores -
correlationId everywhere - errors -> `korenet-infrastructure-errors` -
fail-closed - no silent execution.
