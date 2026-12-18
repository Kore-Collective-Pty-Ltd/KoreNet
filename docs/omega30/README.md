# KoreNet Omega 30 ΓÇö Roadmap of Record

> The Omega 30 wave extends the completed **Omega 10** (top-10 intelligence
> upgrades, #1ΓÇô10) and **Omega 20** (20 platform-intelligence services, #11ΓÇô30)
> with **10 further read-only / propose-only Sovereign Financial-Crime, Risk &
> Regulatory Intelligence services** (#31ΓÇô40). Where Omega 20 made the *platform*
> observable and self-tuning (capacity, SLO, FinOps, drift, access, ΓÇª), Omega 30
> makes the *money* observable ΓÇö AML, sanctions, reconciliation, liquidity,
> regulatory reporting, counterparty/credit, fraud, market abuse, KYC lifecycle,
> and settlement risk ΓÇö as pure surveillance/intelligence.
>
> Every Omega 30 upgrade follows the identical, proven bar:
>
> - FastAPI service (deterministic, explainable core), matching MCP server,
>   k8s + HPA/PDB/CSI, mTLS ingress, Terraform + Bicep, Azure DevOps pipeline,
>   GitHub Actions CI/CD (OIDC, health-gated + rollback), 10 doc artifacts + a
>   25-section README. Mirrors the `capacity-intelligence` (#13) template.
> - **Read-only / propose-only.** Executes nothing; issues no payment, freeze,
>   block, or filing. Every action is a gated `RunbookProposal` carrying the exact
>   `CONFIRM RUNBOOK EXECUTION: <id>` phrase; execution stays with the runbook
>   executor (confirmation phrase + PNR preflight). **No financial execution** ΓÇö
>   Omega 30 detects and proposes; humans decide.
> - Fail-closed, LICK-signed, `correlationId` everywhere, errors ΓåÆ
>   `korenet-compliance-errors` / `korenet-infrastructure-errors` (mapped topic),
>   secrets in Key Vault only, exact `Decimal` for money, PII minimised and never
>   emitted to logs/events.
>
> **This roadmap is a plan of record ΓÇö it does NOT authorize spawning undirected
> parallel agents on shared prod.** Each item is delivered one at a time,
> collision-checked against `services/`, refreshed against `origin/main` first,
> and merged via an isolated worktree. Numbering continues from Omega 20.
>
> **Reconciliation note:** an in-flight `aml-intelligence` build may exist on a
> wave-2 branch under `services/omega20/`. It should be reconciled under this
> Omega 30 charter (#31, `services/omega30/aml-intelligence`) so the financial-
> risk tier lives in one program.

## Status legend
`DONE` ΓÇö service+tests+MCP+IaC+docs complete & merged  ┬╖  `WIP` ΓÇö in progress  ┬╖  `PLANNED` ΓÇö not started

| # | Upgrade | Package | Purpose | Status |
|---|---|---|---|---|
| 31 | AML / Transaction Monitoring Intelligence | `services/omega30/aml-intelligence` (`aml/`) | Typology detection (structuring, smurfing, layering), alert scoring, mule-network signals, SAR-proposal | DONE (service+tests+MCP+IaC+docs complete) |
| 32 | Sanctions & Watchlist Screening Intelligence | `services/omega30/sanctions-intelligence` (`sanc/`) | Name/entity screening, list-freshness drift, fuzzy-match tuning, false-positive-reduction proposals | DONE (service+tests+MCP+IaC+docs complete) |
| 33 | Settlement Reconciliation Intelligence | `services/omega30/recon-intelligence` (`recon/`) | Nostro/vostro break detection, unmatched-item aging, reconcile proposals | DONE (service+tests+MCP+IaC+docs complete) |
| 34 | Liquidity Risk Intelligence | `services/omega30/liquidity-intelligence` (`liq/`) | Intraday liquidity, LCR/NSFR proxy, buffer-breach forecast, funding-gap proposals | DONE (service+tests+MCP+IaC+docs complete) |
| 35 | Regulatory Reporting Intelligence | `services/omega30/regreporting-intelligence` (`reg/`) | Report completeness/timeliness (Basel III/IV, CRS, FATCA, MiFIR), submission-gap detection | DONE (service+tests+MCP+IaC+docs complete) |
| 36 | Counterparty & Credit Risk Intelligence | `services/omega30/counterparty-intelligence` (`cpty/`) | Exposure concentration, limit-utilisation drift, downgrade-signal detection | DONE (service+tests+MCP+IaC+docs complete) |
| 37 | Fraud Pattern Intelligence | `services/omega30/fraud-intelligence` (`fraud/`) | Anomalous payment behaviour, account-takeover signals, velocity/geo anomaly detection | DONE (service+tests+MCP+IaC+docs complete) |
| 38 | Market Abuse Surveillance Intelligence | `services/omega30/surveillance-intelligence` (`surv/`) | Wash-trade / spoofing / layering detection for KoreExchange & DEX order flow | DONE (service+tests+MCP+IaC+docs complete) |
| 39 | KYC / CDD Lifecycle Intelligence | `services/omega30/kyc-intelligence` (`kyc/`) | Re-KYC due, document expiry, risk-rating drift, EDD-trigger proposals | DONE (service+tests+MCP+IaC+docs complete) |
| 40 | Settlement & Payment Risk Intelligence | `services/omega30/settlement-risk-intelligence` (`setrisk/`) | Herstatt / settlement-timing risk, failed-trade forecast, CLS-eligibility gaps | DONE (service+tests+MCP+IaC+docs complete) |

## Delivery order (proposed)
Sequenced to front-load the highest compliance value and reuse shared scoring:

1. **Wave A (detection core):** #31 AML, #33 Recon, #32 Sanctions
2. **Wave B (risk forecasting):** #34 Liquidity, #36 Counterparty, #40 Settlement Risk
3. **Wave C (surveillance & lifecycle):** #37 Fraud, #38 Market Abuse, #39 KYC
4. **Wave D (regulatory rollup):** #35 Regulatory Reporting (consumes signals from #31ΓÇô40)

Each vertical is built full-parity (service+tests+MCP+IaC+docs), validated green
(pytest + black/isort + MCP `npm build/lint` + Bicep 0-errors), and merged one at
a time via an isolated worktree ΓÇö **after** this charter is approved.

## Cross-integration (read-only inputs)
Omega 30 services consume existing KoreNet read surfaces only:
- Settlement / reconciliation observability (`mcp-settlement`, `mcp-korenet`).
- KoreOracle price/FX/market feeds (LICK-anchored) for liquidity & surveillance.
- PostgreSQL read-only (`postgres-mcp`) for entity/transaction context.
- Fabric read views; EventBus for signal emission + error routing.
None hold write access to payment, settlement, or ledger state.

## Governance
Omega 30 is **shadow-mode / observability** under KoreNet MACHINE LAW: fail-closed,
visible, auditable, revokable, no silent execution. A finding never triggers a
freeze, block, filing, or payment reversal ΓÇö it emits a LICK-signed report and a
gated `RunbookProposal`. Tier-2 (money/settlement) actions remain owner-gated via
the runbook executor for every agent.
