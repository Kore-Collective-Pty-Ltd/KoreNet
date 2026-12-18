# KoreNet Omega 20 — Strategic Platform Upgrade Roadmap

> The Omega 10 program (top-10 strategic upgrades) is complete and deployed.
> Omega 20 is the next tranche of 20 read-only / propose-only intelligence and
> platform-hardening upgrades. Every item follows the Omega doctrine:
> **read-only / propose-only, fail-closed, LICK-signed, correlationId
> everywhere, errors → mapped Service Bus topic, secrets in Key Vault, no
> financial/state execution — humans + gated runbooks act.**
>
> Each upgrade ships the full stack: FastAPI service, TypeScript MCP server,
> Terraform + Bicep + k8s + Azure DevOps + GitHub Actions IaC/CI-CD, OpenAPI +
> GraphQL + EventGrid/EventBus schemas + PostgreSQL DDL, Fabric + Teams/Copilot
> integration, observability dashboard, security architecture, and a 25-section
> design README — with a green test suite.

## Status legend
`PLANNED` · `IN-PROGRESS` · `DONE`

## The 20

| # | Upgrade | Prefix | One-line scope | Status |
|---|---|---|---|---|
| 11 | **Platform FinOps Intelligence** | `FIN_` | Azure cost + resource-efficiency intelligence: rightsizing, idle detection, cost-anomaly, budget forecast, commitment-coverage gap; propose-only rightsize/deallocate/commit runbooks. | **IN-PROGRESS** |
| 12 | Data Quality & Lineage Observatory | `DQO_` | Cross-dataset freshness/completeness/schema-drift scoring + lineage graph; propose-only quarantine/backfill. | PLANNED |
| 13 | Capacity & Scaling Forecaster | `CAP_` | Time-series demand forecast → capacity/HPA recommendations; propose-only scale runbooks. | PLANNED |
| 14 | SLO & Error-Budget Manager | `SLO_` | SLI ingestion, error-budget burn-rate, multi-window alerts; propose-only freeze/relax. | PLANNED |
| 15 | Supply-Chain / SBOM Risk | `SBOM_` | Dependency + SBOM ingestion, CVE correlation, license risk; propose-only pin/block. | PLANNED |
| 16 | Access Review & Least-Privilege Auditor | `ACC_` | RBAC/entitlement snapshot, over-privilege + dormant-grant scoring; propose-only revoke. | PLANNED |
| 17 | Resilience / Chaos Scorer | `RES_` | Failure-injection result scoring, blast-radius + recovery grading; propose-only game-day. | PLANNED |
| 18 | Carbon & Sustainability Observatory | `CO2_` | Per-workload energy/carbon estimation + efficiency scoring; propose-only shift/consolidate. | PLANNED |
| 19 | Release Train Orchestrator | `REL_` | Cross-service release-readiness aggregation + dependency ordering; propose-only train dispatch. | PLANNED |
| 20 | Contract / API Compatibility Guardian | `API_` | OpenAPI/GraphQL/proto diff + breaking-change detection across versions; propose-only gate. | PLANNED |
| 21 | Secret Hygiene & Rotation Intelligence | `SEC_` | Secret age/exposure/rotation-due scoring across Key Vault; propose-only rotate. | PLANNED |
| 22 | Tenant Health & Onboarding Intelligence | `TEN_` | Per-tenant provisioning/health/entitlement scoring; propose-only remediate. | PLANNED |
| 23 | Fraud & AML Signal Correlator | `FRD_` | Cross-stream behavioural anomaly correlation (read-only); propose-only SAR/hold. | PLANNED |
| 24 | Liquidity Stress & Scenario Lab | `LSL_` | Deterministic liquidity stress scenarios + shortfall detection; propose-only funding. | PLANNED |
| 25 | Corridor Performance Intelligence | `COR_` | Per-corridor latency/cost/success scoring + routing recommendations; propose-only reroute. | PLANNED |
| 26 | Customer Journey / CX Analytics | `CX_` | Funnel + friction + churn-risk scoring (read-only); propose-only outreach. | PLANNED |
| 27 | Regulatory Change Radar | `REG_` | Obligation change ingestion + impact mapping; propose-only control-update. | PLANNED |
| 28 | Model Governance & Drift Registry | `MDL_` | ML model registry, drift/eval scoring, lineage; propose-only retrain/rollback. | PLANNED |
| 29 | Evidence & Audit Pack Builder | `EVD_` | Automated, LICK-anchored evidence-pack assembly for audits (read-only). | PLANNED |
| 30 | Sovereign Cost-of-Trust Ledger | `COT_` | Aggregate cost/risk/assurance scoring across the fleet; executive read-only index. | PLANNED |

## Sequencing
Build in ascending order unless a dependency dictates otherwise. Each is
independently shippable. `#11` is built first as the flagship; the rest are
scoped identically and can be delegated to parallel sessions **provided each
claims its `services/omega20/<name>/` directory first** (collision-avoidance —
check the directory exists before starting).

## Non-negotiables (every item)
- No financial or state execution. Propose-only, gated runbooks, PNR-preflighted.
- Deterministic, explainable scoring (auditable). No LLM in the hot path.
- Decimal money (never float). Fail-closed on missing security material.
- 20+ unit tests green; black + isort clean; MCP build + lint clean; Bicep 0 errors.
