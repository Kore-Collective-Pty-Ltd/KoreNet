# KoreTreasury — Institutional Treasury and Liquidity Planning

**Module:** `KoreTreasury.Module/` (with `Treasury.Module/`, `NostroManagement.Module/`, `MoneySupply.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreTreasury is the institutional treasury management module of KoreNet.
It owns the forward view of liquidity — across every vault, every rail,
every corridor — and translates that view into concrete actions: nostro
funding, FX hedging, instrument rollover, and liquidity rebalancing. Where
KoreVault tracks what exists today, KoreTreasury plans for what must
exist tomorrow.

## 2. Scope & Positioning

KoreTreasury **is**:

- The forward liquidity planner.
- The nostro-management integration point (funding, drawdown scheduling,
  correspondent rebalancing).
- The FX exposure tracker (wiring into `FX.Module`).
- The money-supply calculator for issuance-backed products.

KoreTreasury **is not**:

- The executor. KoreSettlement and PayLockX execute; KoreTreasury plans.
- A price source. Prices come from `KoreOracle.Module` and
  `FinancialDataProviders.Module`.

## 3. Architecture

```
      feeds ─▶ ┌──────────────────────────────┐
               │      KoreTreasury.Module     │
  signals ──▶ │                               │
               │  TreasuryService              │
               │  NostroPlanner                │
               │  FxExposureService            │
               │  MoneySupplyService           │
               │  LiquidityRebalancer           │
               └──────────┬───────────────────┘
                          │
           ┌──────────────┼─────────────────┐
           ▼              ▼                 ▼
       KoreVault       LICK            KoreSettlement
                                         (execution)
```

## 4. Key Concepts

**Forward Position.** The projection of vault balances across a time
horizon, factoring in known inflows, outflows, and encumbrances.

**Nostro Plan.** A schedule of nostro-account fundings and drawdowns
derived from forward positions and bank cut-off times.

**FX Exposure.** The net per-currency exposure across vaults and pending
transfers. Fed into `FX.Module` for hedging decisions.

**Money Supply.** For issuance-backed products (stablecoins, NCDs, UCC),
the ratio of issued instruments to backing vault balances.

**Rebalance.** A treasury-initiated internal transfer between vaults or
nostros to keep per-rail capacity within policy.

## 5. Public Interfaces

### 5.1 REST

- `GET /api/treasury/positions?as_of=...`
- `GET /api/treasury/nostro/plans`
- `POST /api/treasury/rebalance` — propose a rebalance.
- `GET /api/treasury/fx/exposure`
- `GET /api/treasury/money-supply`

### 5.2 gRPC

- `ReadPositions`, `GetNostroPlan`, `ProposeRebalance`, `GetFxExposure`,
  `GetMoneySupply`.

## 6. Security & Compliance

- Rebalance proposals require LICK-signed approval from a treasury
  quorum before they can be executed by KoreSettlement.
- Forward-position snapshots are anchored on KoreChain for auditability.

## 7. Data & Persistence

- Forward positions and plans in PostgreSQL.
- Snapshots archived in Blob with KoreChain anchors.

## 8. Operations

- **Deployment.** AKS workload.
- **Observability.** Nostro runway (time-to-depletion), FX exposure by
  currency, rebalance success rate.

## 9. Integration Points

- **Upstream.** AdminPortal, KoreOrchestrator, QU.E.S.T.
- **Downstream.** KoreVault, KoreSettlement, FX.Module, KoreOracle,
  FinancialDataProviders.Module, NostroManagement.Module.

## 10. References

- `KoreTreasury.Module/Services/`
- `Treasury.Module/`
- `NostroManagement.Module/`
- `MoneySupply.Module/`
- `FX.Module/`
- `KoreOracle.Module/`
- `FinancialDataProviders.Module/`
