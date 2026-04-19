# KoreVault — Sovereign Vault and Institutional Custody

**Module:** `KoreVault.Module/` (with `KoreVault.Master/`, `KoreVault.CreditReconciliation/`, `KoreVaultDAO.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreVault is the institutional custody layer of KoreNet. It models sovereign
and institutional liquidity containers — vaults — and provides the
authoritative balance, encumbrance, and movement ledger for every asset the
platform holds. All inbound liquidity (bank nostro drawdowns, crypto
acquisitions, CBDC mint) is credited to a vault; all outbound settlement
debits a vault. KoreVault is the single source of truth for "how much is
there, and how much is free to spend".

## 2. Scope & Positioning

KoreVault **is**:

- The authoritative balance ledger for every asset under KoreNet custody.
- The enforcement point for vault-level policy: entitlement, rate limits,
  daily/weekly/monthly caps, and multi-signature quorum.
- The interlock between off-chain balances (bank nostros) and on-chain
  balances (crypto, CBDC, tokenised assets).

KoreVault **is not**:

- A payment execution engine. That is `KoreSettlement.Module` /
  `PayLockX` / the rail connectors.
- A signer. Signing is delegated to `LICK.Module`.
- A compliance engine. KoreVault consults `Common.Fabric.Compliance` but
  does not own sanctions or KYC logic.

## 3. Architecture

```
    ┌──────────────────────────────┐
    │       KoreVault.Module       │
    │                              │
    │  KoreVaultService             │
    │  KoreVaultGrpcService         │
    │  KoreVaultUetrSearchService   │
    └───────────┬──────────────────┘
                │
     ┌──────────┼──────────┐
     ▼          ▼          ▼
  Fabric.Data  LICK   KoreChain
 (PostgreSQL)  Module   (anchor)
```

Related modules:

- **KoreVault.Master** — the global vault catalogue.
- **KoreVault.CreditReconciliation** — nightly reconciliation between
  vault balances and bank statements.
- **KoreVaultDAO.Module** — DAO-governed tokenised-asset vaults.

## 4. Key Concepts

**Vault.** A bounded liquidity container scoped by currency, jurisdiction,
and entitled principals. Identified by a stable vault id (for example
`KORE-KCSA-EUR500B`).

**Nostro Pairing.** The mapping of a vault to one or more external bank
nostro accounts (Investec, FNB, ABSA, Capitec, HSBC-HK, Citibank, etc.).
Balances are reconciled against those external statements daily.

**APO Pipeline.** The state machine every unit of liquidity moves through:
`Visible → Encumbered → Committed → Cleared → Spendable`. Only
`Spendable` units may be debited for outbound settlement.

**Drift Score.** The metric that compares five ledger layers (KoreVault,
Fabric.Data, KoreChain, bank statement, rail connector) and reports
inconsistency.

**Encumbrance.** A soft-lock on a portion of a vault balance tied to a
specific UETR; released on settlement finality or on evidence-driven
cancellation.

**PayLockX Lock.** A threading-aware, escrow-grade lock held by the
PayLockX execution engine during active transfers (see PayLockX paper).

## 5. Public Interfaces

### 5.1 gRPC (`korevault.proto`)

| RPC | Purpose |
|-----|---------|
| `GetVault` / `ListVaults` | Read vault catalogue. |
| `GetBalance` | Read APO-tiered balance. |
| `Encumber` / `ReleaseEncumbrance` | Soft-lock / unlock. |
| `Credit` / `Debit` | Authoritative balance movement (LICK-signed). |
| `Reconcile` | Trigger or read reconciliation state. |
| `SearchByUetr` | Look up movements by UETR. |

### 5.2 REST (via KoreNet.API)

- `GET /api/vaults/{id}`
- `GET /api/vaults/{id}/balance`
- `POST /api/vaults/{id}/encumbrances`
- `GET /api/vaults/{id}/movements`

## 6. Security & Compliance

- **Multi-signature.** Every `Credit` or `Debit` RPC requires a LICK
  signature plus a quorum of signer certificates issued by KoreID. Quorum
  size is vault-configurable (typically 2-of-N).
- **Dual-control.** Large movements (configurable threshold, for example
  ≥5 B ZAR) require "enhanced authorisation": an additional signer tier
  and a Sentinel pre-flight check.
- **Fail-closed.** Any drift-score breach, expired encumbrance, or
  evidence-gap halts movement on the affected vault.
- **Audit.** Every movement is anchored to KoreChain and mirrored in
  `KoreReconcile.Services`.

## 7. Data & Persistence

- PostgreSQL via `Fabric.Data`, schema in `KoreNet.Persistence.Postgres`.
- Hot-path balance lookups served from Redis with Service Bus–driven
  invalidation on every movement.
- Reconciliation outputs stored under `KoreReconcile.Data`.

## 8. Operations

- **Deployment.** AKS workload; per-region active-active for hot vaults.
- **Observability.** Drift score, encumbrance aging, reconciliation
  lag, and top-N vault movement rates are first-class dashboards.
- **Disaster recovery.** Vault state can be rebuilt from KoreChain
  anchors + bank statements alone; PostgreSQL is recoverable but not
  the sole source of truth.

## 9. Integration Points

- **Upstream.** KoreNet.API, PayLockX, KoreSettlement.Module,
  KoreBridge.Module, Stablecoin.Module, Tokenization.Module.
- **Downstream.** Fabric.Data, LICK.Module, KoreChain, KoreReconcile.

## 10. References

- `KoreVault.Module/`
- `KoreVault.Master/`
- `KoreVault.CreditReconciliation/`
- `KoreVaultDAO.Module/`
- `Fabric.Data/`
