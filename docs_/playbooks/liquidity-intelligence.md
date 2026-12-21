# Autonomous Liquidity Intelligence Engine (ALIE) — Playbook

## Architecture

ALIE is a self-stabilizing liquidity infrastructure engine that sits above the Asset Engine, Rails Engine, Settlement Engine, TreasuryOps, Risk Engine, Monitoring Layer, and Orchestrator.

**Design Principle**: Intelligence suggests. Policy decides. Engine executes.

### Engine Modules

| Module | Purpose |
|--------|---------|
| Liquidity Telemetry Grid | Continuous signal ingestion: levels, depth, spread, velocity, flow, throughput, pressure, rates, drift, latency, balances, exposures |
| Predictive Liquidity Model | Forecast shortages, surpluses, congestion, run risk, settlement failure probability, volatility spikes, redemption waves |
| Liquidity Optimization Engine | Optimal routing for transfers, settlements, collateral, swaps, rail selection, allocation |
| Intervention Engine | Automated actions: rebalance pools, throttle flows, redirect settlements, request injection, freeze/downgrade assets |
| Liquidity Strategy Engine | Yield optimization, treasury balancing, reserve allocation, routing strategy, capital efficiency |
| Cross-Asset Intelligence | Correlation, dependency, systemic risk, contagion risk, substitution paths |
| Rail Intelligence Layer | Continuous evaluation: latency, reliability, congestion, failure rate, throughput, cost |
| Sovereign + Platform Awareness | Jurisdiction rules, sovereign restrictions, cross-border limitations |
| Decision Safety System | Policy engine, risk engine, approval rules, constraint validation |
| Liquidity Intelligence Outputs | Scores, indices, forecasts, recommendations, suggestions |

### Communication

- **Internal**: gRPC (port 50051), RabbitMQ, Redis via Common.Fabric
- **External**: REST API (port 8080), SignalR hub (`/hubs/alie`)
- **Dashboards**: `/api/ALIE/dashboard`

### Data Flow

```
Signals → Telemetry Grid → Normalized Store
                              ↓
                    Predictive Model → Scores + Forecasts
                              ↓
                    Optimization Engine → Routing Plans
                              ↓
                    Decision Safety → Policy Validation
                              ↓
                    Intervention Engine → Actions (with rollback)
                              ↓
                    Reporting + Dashboards → Outputs
```

## Strategies

### Optimization Targets

| Target | Description |
|--------|-------------|
| MinimizeCost | Lowest transaction and operational cost |
| MinimizeLatency | Fastest settlement time |
| MaximizeStability | Highest system stability score |
| MaximizeUtilization | Optimal resource utilization |
| MinimizeSystemicRisk | Lowest contagion and systemic risk |
| Balanced | Weighted combination of all targets |

### Strategy Types

- YieldOptimization — maximize returns on idle liquidity
- TreasuryBalancing — maintain optimal treasury ratios
- ReserveAllocation — allocate reserves across jurisdictions
- RoutingOptimization — select optimal rails dynamically
- CapitalEfficiency — minimize capital lock-up
- ConcentrationReduction — reduce single-entity exposure
- ContagionMitigation — minimize systemic risk propagation
- EmergencyLiquidity — rapid response to liquidity crises

### Strategy Lifecycle

1. Create → Draft
2. Test → Validate against scenario simulations
3. Activate → Live execution
4. Monitor → Continuous performance tracking
5. Deactivate → Graceful shutdown

## Thresholds

### Signal Types

| Signal | Unit | Description |
|--------|------|-------------|
| AssetLiquidityLevel | units | Available liquid assets |
| PoolDepth | units | Market depth of liquidity pool |
| Spread | bps | Bid-ask spread |
| Velocity | units/hr | Transaction velocity |
| TransferFlow | units/hr | Transfer throughput |
| SettlementThroughput | txn/hr | Settlement processing rate |
| RedemptionPressure | ratio | Redemption-to-mint ratio |
| MintRate | units/hr | Asset minting rate |
| BurnRate | units/hr | Asset burning rate |
| LedgerDrift | units | Ledger discrepancy |
| CrossRailLatency | ms | Cross-rail transfer latency |
| TreasuryBalance | currency | Treasury account balance |
| EntityExposure | currency | Entity liquidity exposure |
| VolatilityIndex | index | Market volatility indicator |
| CongestionIndex | index | Network congestion level |

### Liquidity Scores

| Score | Range | Meaning |
|-------|-------|---------|
| LiquidityHealth | 0-100 | Depth + velocity composite |
| Stability | 0-100 | Volatility risk inverse |
| Resilience | 0-100 | Shock absorption capacity |
| FlowEfficiency | 0-100 | Settlement efficiency |
| SystemicRisk | 0-100 | Contagion potential (lower = safer) |

## Interventions

### Automatic Intervention Matrix

| Condition | Action | Auto-Approved |
|-----------|--------|--------------|
| Low liquidity | Inject or reroute | Yes (if within policy) |
| High congestion | Redirect rails | Yes |
| High volatility | Throttle flows | Yes |
| Run risk | Freeze mint | Requires approval |
| Ledger drift | Suspend transfers | Requires approval |
| Settlement failure spike | Fallback routing | Yes |

### Intervention Types

| Action | Description | Reversible |
|--------|-------------|-----------|
| RebalancePool | Redistribute liquidity across pools | Yes |
| ThrottleFlow | Reduce transaction throughput | Yes |
| RedirectSettlement | Reroute to alternative rail | Yes |
| InjectLiquidity | Request emergency liquidity | No |
| FreezeAsset | Halt trading of specific asset | Yes |
| DowngradeAssetTier | Lower asset classification | Yes |
| InitiateDissolutionReview | Begin dissolution assessment | No |
| AlertOps | Notify operations team | N/A |
| ActivateFallbackRouting | Switch to backup rails | Yes |
| SuspendTransfers | Halt transfers temporarily | Yes |
| RequestManualReview | Escalate to human review | N/A |
| AdjustCollateral | Modify collateral requirements | Yes |
| HedgeExposure | Execute hedging strategy | No |
| ActivateEmergencyProtocol | Full emergency response | No |

### Rollback

All reversible actions maintain a rollback plan. Rollback:
- Records the original state before intervention
- Can be triggered manually via API or automatically on failure detection
- Generates a full audit trail entry
- Requires the action to be in `Executing` or `Completed` status

## Emergency Controls

### Safety Guardrails

The engine **NEVER**:
- Overrides policy
- Bypasses approvals
- Mints assets without authorization
- Burns assets without authorization
- Dissolves assets without authorization

### Decision Validation Pipeline

Every automated action must pass ALL of:

1. **Policy Approval** — Validates against governance policies
2. **Risk Approval** — Checks risk thresholds and limits
3. **Constraint Validation** — Verifies operational constraints
4. **Approval Rules** — Confirms required approvals are in place

If ANY check fails → **No execution**. Decision is logged with rejection reason.

### Prohibited Auto-Decisions

These decision types always require manual approval:
*(mandatory: irreversible/fund-affecting actions — freezing assets, dissolution
review and emergency protocol can destroy value on a wrong verdict; role:
treasury/risk approver per the delegated-authority matrix; resume automation:
never — these are exactly the actions the auto-decision boundary exists to
exclude.)*
- AssetFreeze
- DissolutionReview
- EmergencyProtocol

### High-Risk Decisions

These require elevated scrutiny:
- LiquidityInjection
- CollateralAdjustment
- TierDowngrade

### Cryptographic Signing

All decisions and validation results are cryptographically signed using SHA256 for:
- Tamper detection
- Audit trail integrity
- Replay verification

## Escalation

### Escalation Flow

```
Signal Detected
    ↓
Threshold Exceeded?  → No → Continue monitoring
    ↓ Yes
Generate Forecast
    ↓
Propose Intervention
    ↓
Safety Validation
    ↓
Pass? → No → Alert Ops + Log rejection
    ↓ Yes
Auto-Approved? → No → Queue for manual approval
    ↓ Yes
Execute Intervention
    ↓
Monitor Outcome
    ↓
Success? → Yes → Log + Update scores
    ↓ No
Rollback Available? → Yes → Execute rollback
    ↓ No
Escalate to Emergency Protocol
```

### Reporting

| Report | Frequency | Description |
|--------|-----------|-------------|
| DailyLiquidity | Daily | Comprehensive liquidity status |
| StabilityReport | Daily | System stability assessment |
| TreasuryEfficiency | Weekly | Treasury utilization metrics |
| RailPerformance | Daily | Rail health and performance |
| SystemicRisk | Daily | Systemic risk summary |
| ComplianceReport | Weekly | Regulatory compliance status |

### Subscriptions

Reports can be subscribed to via:
- API: `POST /api/ALIE/subscriptions`
- gRPC: `SubscribeToReport`
- SignalR: `SubscribeToAlerts`

## Sovereign Awareness

### Configured Jurisdictions

| Code | Name | Policies |
|------|------|----------|
| ZA | South Africa | SARB compliance, Exchange controls, Cross-border limits |
| US | United States | OFAC compliance, FinCEN reporting, Dodd-Frank |
| GB | United Kingdom | FCA compliance, Ring-fencing rules, PSD2 |
| AE | United Arab Emirates | CBUAE compliance, Free zone rules, Cross-border limits |
| SG | Singapore | MAS compliance, Cross-border limits, Digital asset rules |
| KE | Kenya | CBK compliance, Mobile money rules, Cross-border limits |

### Sanctioned Jurisdictions (Blocked)

KP, IR, SY, CU, VE — All routing blocked automatically.

## API Reference

### REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/ALIE/health` | Engine health status |
| GET | `/api/ALIE/system-index` | System liquidity index |
| GET | `/api/ALIE/dashboard` | Dashboard snapshot |
| POST | `/api/ALIE/signals` | Ingest signal |
| POST | `/api/ALIE/signals/batch` | Batch ingest |
| GET | `/api/ALIE/signals/{assetId}` | Get signals for asset |
| GET | `/api/ALIE/scores/{assetId}` | Get asset scores |
| GET | `/api/ALIE/forecasts/{assetId}` | Get forecasts |
| POST | `/api/ALIE/optimize/routing` | Optimize routing |
| POST | `/api/ALIE/interventions/propose` | Propose intervention |
| POST | `/api/ALIE/interventions/{id}/execute` | Execute intervention |
| POST | `/api/ALIE/interventions/{id}/rollback` | Rollback action |
| GET | `/api/ALIE/rails` | Get all rail metrics |
| POST | `/api/ALIE/rails/select` | Select optimal rail |
| POST | `/api/ALIE/strategies` | Create strategy |
| GET | `/api/ALIE/strategies/active` | List active strategies |
| POST | `/api/ALIE/reports` | Generate report |
| POST | `/api/ALIE/analysis/run` | Run analysis cycle |

### gRPC Service

Service: `ALIEGrpc` on port 50051

18 RPC methods covering all engine modules.

### SignalR Hub

Hub: `/hubs/alie`

Methods: `GetDashboard`, `GetSystemIndex`, `GetAssetScores`, `GetRailMetrics`, `SubscribeToAsset`, `SubscribeToAlerts`, `SubscribeToInterventions`

## Deployment

### Helm Chart

```yaml
# Infrastructure/helm/korenet-umbrella/charts/alie/
alie:
  enabled: true
  image:
    repository: korenetsacr.azurecr.io/alie
    tag: 7.7.7
  service:
    http: 80 → 8080
    grpc: 50051
  ingress:
    - alie.korenet.cloud
    - liquidity.korenet.cloud
  grpcIngress:
    - alie-grpc.korenet.cloud
    - liquidity-grpc.korenet.cloud
```

### Health Endpoints

- `/health` — Basic health check
- `/health/ready` — Readiness probe
- `/health/live` — Liveness probe
- `/health/omniversal` — Full capability status
- `/health/lick` — LICK authentication status

### Version

All components: **7.7.7**
