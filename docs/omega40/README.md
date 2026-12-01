# KoreNet Omega 40 — Roadmap of Record

> The Omega 40 wave extends the completed **Omega 10** (top-10 intelligence
> upgrades, #1–10), **Omega 20** (20 platform-intelligence services, #11–30) and
> **Omega 30** (10 Sovereign Financial-Crime, Risk & Regulatory Intelligence
> services, #31–40) with **10 further read-only / propose-only Markets, Growth &
> Customer Intelligence services** (#41–50). Where Omega 20 made the *platform*
> observable and self-tuning and Omega 30 made the *money* observable (AML,
> sanctions, reconciliation, liquidity, regulatory, ...), Omega 40 makes
> *growth, markets and customers* observable — corridor performance, customer
> journey, churn, pricing, revenue assurance, disputes, partners, product
> adoption, campaigns and market-making inventory — as pure surveillance /
> intelligence.
>
> Every Omega 40 upgrade follows the identical, proven bar:
>
> - FastAPI service (deterministic, explainable core), matching MCP server,
>   k8s + HPA/PDB/CSI, mTLS ingress, Terraform + Bicep, Azure DevOps pipeline,
>   GitHub Actions CI/CD (OIDC, health-gated + rollback), and a 10-artifact doc
>   set + README. Mirrors the `recon-intelligence` (#33) reference exactly.
> - **Read-only / propose-only.** Executes nothing; reroutes no traffic, changes
>   no price, moves no money. Every action is a gated `RunbookProposal` carrying
>   the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase; execution stays with the
>   runbook executor (confirmation phrase + PNR preflight). **No financial
>   execution** — Omega 40 detects and proposes; humans decide.
> - Fail-closed, LICK-signed, `correlationId` everywhere, errors →
>   `korenet-infrastructure-errors` (mapped topic), secrets in Key Vault only,
>   exact `Decimal` for money/ratios/bps, PII minimised and never emitted to
>   logs/events.
>
> **This roadmap is a plan of record — it does NOT authorize spawning undirected
> parallel agents on shared prod.** Each item is delivered one at a time,
> collision-checked against `services/`, refreshed against `origin/main` first,
> and merged via an isolated worktree. Numbering continues from Omega 30.

## Status legend
`DONE` — service+tests+MCP+IaC+docs complete & merged  ·  `WIP` — in progress  ·  `PLANNED` — not started

| # | Upgrade | Package | Purpose | Status |
|---|---|---|---|---|
| 41 | Corridor Performance Intelligence | `services/omega40/corridor-intelligence` (`corridor/`) | Per-corridor success-rate / latency / cost / FX-spread scoring, SLA-breach detection, route recommendations, reroute/renegotiate/throttle proposals | DONE (service+tests+MCP+IaC+docs complete) |
| 42 | Customer Journey / CX Intelligence | `services/omega40/cx-intelligence` (`cx/`) | Onboarding-funnel drop-off, journey friction, time-to-first-value, CX-remediation proposals | PLANNED |
| 43 | Churn & Retention Intelligence | `services/omega40/churn-intelligence` (`churn/`) | Churn-risk scoring, dormancy signals, cohort retention drift, save-offer proposals | PLANNED |
| 44 | Pricing & Fee Optimization Intelligence | `services/omega40/pricing-intelligence` (`pricing/`) | Fee elasticity, corridor/segment price competitiveness, margin-erosion detection, reprice proposals | PLANNED |
| 45 | Revenue Assurance Intelligence | `services/omega40/revenue-assurance-intelligence` (`revassure/`) | Fee leakage, under-billing / mis-rating detection, reconciliation of billed vs earned, recovery proposals | PLANNED |
| 46 | Dispute & Chargeback Intelligence | `services/omega40/dispute-intelligence` (`dispute/`) | Dispute-rate spikes, chargeback typology, win-rate drift, evidence-pack proposals | PLANNED |
| 47 | Partner & Ecosystem Intelligence | `services/omega40/partner-intelligence` (`partner/`) | Partner/PSP performance, integration health, SLA adherence, partner-review proposals | PLANNED |
| 48 | Product Adoption Intelligence | `services/omega40/product-analytics-intelligence` (`product/`) | Feature adoption, activation funnels, usage-decay signals, enablement proposals | PLANNED |
| 49 | Growth / Campaign Intelligence | `services/omega40/growth-intelligence` (`growth/`) | Campaign attribution, acquisition-channel efficiency, CAC/LTV drift, spend-reallocation proposals | PLANNED |
| 50 | Market-Making & Inventory Intelligence | `services/omega40/inventory-intelligence` (`inventory/`) | FX/asset inventory imbalance, quote competitiveness, spread capture, rebalance proposals | PLANNED |

## Delivery order (proposed)
Sequenced to front-load the highest revenue-and-routing value and reuse shared scoring:

1. **Wave A (routing & economics):** #41 Corridor, #44 Pricing, #45 Revenue Assurance
2. **Wave B (customer value):** #42 CX, #43 Churn, #48 Product Adoption
3. **Wave C (risk-adjacent growth):** #46 Dispute, #47 Partner
4. **Wave D (growth rollup):** #49 Growth, #50 Market-Making (consume signals from #41–48)

Each vertical is built full-parity (service+tests+MCP+IaC+docs), validated green
(pytest + black/isort + MCP `npm build/lint` + Bicep 0-errors), and merged one at
a time via an isolated worktree.

## Cross-integration (read-only inputs)
Omega 40 services consume existing KoreNet read surfaces only:
- Settlement / corridor observability (`mcp-settlement`, `mcp-korenet`) for
  payment-corridor performance and routing context.
- KoreOracle price/FX/market feeds (LICK-anchored) for pricing, inventory and
  competitiveness.
- PostgreSQL read-only (`postgres-mcp`) for customer/transaction/partner context.
- Fabric read views; EventBus for signal emission + error routing.
None hold write access to payment, settlement, or ledger state.

## Governance
Omega 40 is **shadow-mode / observability** under KoreNet MACHINE LAW: fail-closed,
visible, auditable, revokable, no silent execution. A finding never triggers a
reroute, reprice, throttle, or payment reversal — it emits a LICK-signed report
and a gated `RunbookProposal`. Tier-2 (money/settlement/routing) actions remain
owner-gated via the runbook executor for every agent.
