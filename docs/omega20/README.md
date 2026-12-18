# KoreNet Omega 20 ╬ô├ç├╢ Roadmap of Record

> The Omega 20 wave extends the completed Omega 10 top-10 intelligence upgrades
> with 20 further read-only / propose-only platform-intelligence services. Every
> Omega 20 upgrade follows the identical, proven bar:
>
> - FastAPI service (deterministic, explainable core), matching MCP server,
>   k8s + HPA/PDB/CSI, mTLS ingress, Terraform + Bicep, Azure DevOps pipeline,
>   GitHub Actions CI/CD (OIDC, health-gated + rollback), 10 doc artifacts + a
>   25-section README.
> - **Read-only / propose-only.** Executes nothing; every action is a gated
>   `RunbookProposal` carrying the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase.
> - Fail-closed, LICK-signed, correlationId everywhere, errors ╬ô├Ñ├å
>   `korenet-infrastructure-errors` (or the mapped topic), secrets in Key Vault
>   only, exact `Decimal` for money.
>
> **This roadmap is a plan of record ╬ô├ç├╢ it does NOT authorize spawning undirected
> parallel agents on shared prod.** Each item is delivered one at a time,
> collision-checked against `services/`, and merged via an isolated worktree.

## Status legend
╬ô┬ú├á done Γö¼Γòû Γëí╞Æ╞Æ├¡ in progress Γö¼Γòû ╬ô┬╝┬ú planned

| # | Upgrade | Package | Purpose | Status |
|---|---|---|---|---|
| 11 | Platform FinOps Intelligence | `services/omega20/finops-intelligence` (`fin/`) | Cloud cost + efficiency: rightsizing, idle/waste, cost anomalies, budget forecast, commitment gaps | Γò¼├┤Γö¼├║Γö£├í (service+MCP+IaC+docs merged; deployed live 2/2 + 1/1) |
| 12 | SLO / Error-Budget Intelligence | `services/omega20/slo-intelligence` (`slo/`) | SLI ingestion, SLO burn-rate, error-budget forecast, release-freeze proposals | Γò¼├┤Γö¼├║Γö£├í (service+MCP+IaC+docs complete) |
| 13 | Capacity & Scaling Intelligence | `services/omega20/capacity-intelligence` (`cap/`) | Headroom, saturation forecast, HPA/node-pool sizing proposals | Γò¼├┤Γö¼├║Γö£├í (service+MCP+IaC+docs complete) |
| 14 | Data Quality Intelligence | `services/omega20/data-quality-intelligence` (`dq/`) | Freshness, completeness, schema-drift, null/dup anomaly detection | Γ£à (service+tests+MCP+IaC+docs complete) |
| 15 | Dependency & Supply-Chain Intelligence | `supplychain-intelligence` (`sci/`) | SBOM diff, CVE exposure, license risk, provenance attestation checks | Γ£à (service+tests+MCP+IaC+docs complete) |
| 16 | Access & Entitlement Intelligence | `access-intelligence` (`aei/`) | Over-privilege detection, dormant identity, RBAC drift, least-privilege proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 17 | Network Path Intelligence | `network-intelligence` (`net/`) | Reachability, NSG/UDR drift, egress exposure, latency-path analysis | Γ£à (service+tests+MCP+IaC+docs complete) |
| 18 | Data Residency & Sovereignty Intelligence | `residency-intelligence` (`res/`) | Region-of-record checks, cross-border flow detection, residency policy gaps | Γ£à (service+tests+MCP+IaC+docs complete) |
| 19 | Carbon / Sustainability Intelligence | `services/omega20/carbon-intelligence` (`carb/`) | kgCO2e per workload, carbon-aware scheduling proposals | ╬ô┬ú├á (service+MCP+IaC+docs complete) |
| 20 | Release Train Intelligence | `release-intelligence` (`rel/`) | Cross-service release readiness, change-collision detection, train scheduling | ✅ (service+tests+MCP+IaC+docs complete) |
| 21 | Chaos / Resilience Intelligence | `resilience-intelligence` (`res2/`) | Blast-radius modelling, dependency-failure simulation, drill proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 22 | Secret & Certificate Lifecycle Intelligence | `secrets-intelligence` (`sec/`) | Expiry forecast, rotation staleness, exposure scan, rotation proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 23 | Incident Pattern Intelligence | `incident-pattern-intelligence` (`ipi/`) | Recurring-incident clustering, MTTR drivers, prevention proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 24 | API Contract Intelligence | `api-contract-intelligence` (`api/`) | Breaking-change detection, deprecation tracking, consumer-impact analysis | Γ£à (service+tests+MCP+IaC+docs complete) |
| 25 | Data Lineage Intelligence | `lineage-intelligence` (`lin/`) | End-to-end lineage graph, impact analysis, orphan-dataset detection | Γ£à (service+tests+MCP+IaC+docs complete) |
| 26 | Licensing & Vendor Spend Intelligence | `vendor-intelligence` (`ven/`) | SaaS/license utilisation, renewal forecast, consolidation proposals | ✅ (service+tests+MCP+IaC+docs complete) |
| 27 | Observability Coverage Intelligence | `obs-coverage-intelligence` (`obs/`) | Trace/metric/log coverage gaps, alerting-blindspot detection | Γ£à (service+tests+MCP+IaC+docs complete) |
| 28 | Backup & DR Readiness Intelligence | `dr-intelligence` (`dr/`) | Backup freshness, RPO/RTO gap analysis, restore-drill proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 30 | Sovereign Treasury Efficiency Intelligence | `treasury-efficiency-intelligence` (`tei/`) | Idle-liquidity detection, corridor-cost efficiency, rebalance proposals | Γ£à (service+tests+MCP+IaC+docs complete) |
| 29 | Config Drift Intelligence | `config-drift-intelligence` (`cfg/`) | Desired-vs-actual drift across k8s/IaC, reconcile proposals | Γ£à (service+tests+MCP+IaC+docs complete) |

## Delivery discipline

1. **Collision check first** ╬ô├ç├╢ `list services/omega20/` and grep `services/` for
   the domain before starting; never touch another session's WIP.
2. **One at a time** ╬ô├ç├╢ full end-to-end (service + MCP + IaC + docs + tests), all
   green (pytest + black/isort + npm build/lint + Bicep 0-errors), before the next.
3. **Isolated-worktree merge** ╬ô├ç├╢ branch off `origin/main`, copy only the new
   files (exclude `node_modules`/`dist`/`__pycache__`), PR, squash-merge.
4. **Deploy** ╬ô├ç├╢ build images to ACR; first-time cluster bring-up as a reversible
   bootstrap; shared-infra provisioning (UAMI + Key Vault + RBAC) only via a
   gated runbook with human confirmation.
