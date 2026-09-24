# KoreNet Governance Pipeline - Architecture & Implementation

## Overview

The KoreNet Governance Pipeline enforces mandatory governance evaluation on every money-moving operation across the platform. No financial transaction can bypass the governance engine — every fund movement, settlement dispatch, ledger finalization, vault transfer, and treasury operation must pass through the full governance pipeline before execution.

## Architecture

### Transaction Flow

```
Transaction Request
  -> Entry Point (Controller / Handler / Orchestrator)
  -> Transaction Context Builder
  -> Governance Pipeline
    -> 12 Banking Layers (sequential/parallel evaluation)
    -> 3 Omega Layers (sequential evaluation)
  -> Composite Governance Decision
  -> Governance Verdict (Allow / Hold / Reject / Escalate / KillSwitch)
  -> Execute or Block
  -> Settlement Release Gate (revalidation before irreversible ops)
  -> Ledger Finalization / External Dispatch / Vault Movement
```

### Core Modules

| Module | Purpose |
|--------|---------|
| `KoreNet.Governance` | Core contracts, models, composite engine, audit persistence |
| `KoreNet.BankingLayers` | 12 banking layer evaluators with provider abstractions |
| `KoreNet.OmegaEngine` | 3 omega layers, monitoring service, Sentinel escalation |
| `KoreNet.TransactionGate` | Enforcement middleware, settlement release gate, bypass detection |
| `KoreNet.Topology` | PostgreSQL-backed topology graph discovery |
| `KoreNet.GovernanceDashboard` | Blazor + SignalR real-time governance dashboard |
| `KoreNet.Governance.Tests` | Unit, integration, and scenario tests |

## 12 Banking Layers

Each banking layer evaluates a specific financial governance concern:

| # | Layer | Provider | Concern |
|---|-------|----------|---------|
| 1 | Liquidity | ILiquidityProvider | Available liquidity >= transaction amount |
| 2 | CapitalAdequacy | IExposureProvider | Capital adequacy ratio >= 8% threshold |
| 3 | CounterpartyExposure | IExposureProvider | Counterparty exposure within limits |
| 4 | CorridorEligibility | ICorridorPolicyProvider | Corridor eligible and not paused |
| 5 | ComplianceSanctions | ISanctionsComplianceProvider | Counterparty not sanctioned, corridor not prohibited |
| 6 | CreditLines | IExposureProvider | Credit line utilization within limits |
| 7 | SettlementRisk | ISettlementRiskProvider | Settlement method supported, risk score acceptable |
| 8 | LiquidityCoverageRatio | ILiquidityProvider | LCR >= 1.0 regulatory minimum |
| 9 | SystemicExposure | IExposureProvider | Systemic exposure within limits |
| 10 | ReserveIntegrity | IReserveProvider | Reserve backing intact, ratio >= 1.0 |
| 11 | TreasuryPolicy | ITreasuryRulesProvider | Within treasury policy, strategic capital aligned |
| 12 | FinalSettlementIntegrity | ILedgerIntegrityProvider, ISettlementRiskProvider | Ledger coherent, no duplicates, settlement consistent |

## 3 Omega Layers

| # | Layer | Concern |
|---|-------|---------|
| 1 | Reflexive | Ledger coherence, duplicate detection, contradictory state, re-entrant execution |
| 2 | Teleological | Liquidity band positioning, strategic capital use, corridor suitability |
| 3 | SovereignFoundational | Reserve backing integrity, sovereign constraints, survivability thresholds |

## Governance Decisions

| Decision | Meaning |
|----------|---------|
| Allow | Transaction approved |
| AllowWithConditions | Approved with conditions (e.g., manual review required) |
| Hold | Temporarily held pending resolution |
| Reject | Hard rejection — transaction blocked |
| Escalate | Escalated to Sentinel for human review |
| KillSwitch | Emergency stop — pipeline suspended |

## Decision Logic

- **SovereignFoundational hard invariant failure** -> Reject or KillSwitch
- **Sanctions/prohibited corridor** -> Reject
- **Material capital inadequacy/reserve break** -> Hold or Reject
- **Conditional issues** -> AllowWithConditions or Escalate
- **Systemic multi-layer threat** -> Escalate or KillSwitch

## Enforcement Middleware

`GovernanceEnforcementMiddleware` wraps every money-moving operation:

```csharp
var context = await _transactionContextBuilder.BuildAsync(request, cancellationToken);
var verdict = await _governanceEngine.EvaluateAsync(context, cancellationToken);
if (!verdict.Allowed)
    throw new GovernanceRejectionException(verdict);
```

## Settlement Release Gate

Final revalidation before irreversible operations (bank payment dispatch, blockchain broadcast, vault release, treasury transfer):

```csharp
var releaseVerdict = await _settlementReleaseGate.RevalidateBeforeReleaseAsync(context, cancellationToken);
if (!releaseVerdict.Allowed)
    throw new GovernanceRejectionException(releaseVerdict);
```

## Bypass Detection

`BypassDetectionService` scans loaded assemblies at startup to detect any money-moving method that doesn't reference governance evaluation. Detects patterns: TransferAsync, SendPayment, PostLedgerEntry, ExecuteSettlement, DispatchFunds, MoveLiquidity, ReleaseVaultFunds, etc.

## Observability

- **OpenTelemetry**: Metrics (governance evaluations, layer latency, rejections, escalations, kill switches) and traces
- **Structured Logging**: Correlation IDs on every governance decision
- **Application Insights**: Integrated via existing App Insights configuration (korenetai)

## Topology Discovery

`TopologyDiscoveryService` discovers the system topology from PostgreSQL schemas:
- Account/vault/wallet tables
- Ledger relationships
- Transaction logs
- Payment connector configs
- Corridor definitions
- Treasury links

Builds graph nodes (banks, vaults, accounts, wallets, ledgers, corridors, services) and edges (settlement routes, corridor links, vault pairings, liquidity paths).

## Dashboard

Blazor Server app with SignalR real-time updates:
- Governance decision stream
- Transaction flow tracking
- Corridor and vault health
- Exposure heatmap
- Bypass detection status
- Kill switch state

## Database

### PostgreSQL Migrations

`001_CreateGovernanceAuditRecords.sql` creates:
- `governance.audit_records` — Immutable governance evaluation audit trail
- `governance.layer_evaluations` — Per-layer evaluation results
- `governance.governance_conditions` — Conditions attached to verdicts
- Indexes on transaction_id, correlation_id, decision, evaluated_at_utc

### Connection

Uses Azure Database for PostgreSQL: `Host=korenetprog.postgres.database.azure.com`

## Sentinel Integration

For Escalate/KillSwitch decisions:
- `SentinelEscalationHandler` publishes events to Azure Service Bus
- Supports: NotifyOperators, InvestigationWorkflow, FreezeComponent, PauseCorridors, TriggerKRPT, ControlledOverride

## .NET 10 Alignment

All 390 csproj files already target `net10.0`. No selective upgrades were needed. SDK version: 10.0.103.

## Deployment

### Helm Charts

New Helm charts added to `Infrastructure/helm/korenet-umbrella/charts/`:
- `governance` — Composite governance engine
- `governance-dashboard` — Blazor dashboard with SignalR
- `topology` — Topology discovery service
- `transaction-gate` — Enforcement middleware

All charts follow existing patterns: deployment, service, ingress with TLS, health probes.

### AKS

Deployed to `akskoreneet` cluster, `korenet` namespace. Container images from `korenetsacr.azurecr.io`.

## Rollback

To disable governance enforcement without removing code:
1. Scale down governance services via Helm: `helm upgrade --set governance.enabled=false`
2. Remove `GovernanceEnforcementMiddleware` from DI pipeline
3. The settlement release gate can be bypassed by removing the gate call from release services

This is NOT recommended for production — governance should always be enforced.
