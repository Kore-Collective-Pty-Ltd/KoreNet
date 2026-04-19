# OmniView — Multi-Tier Ledger Visibility (UV / Omnivision)

**Modules:** `OmniView.Module/` and `OmniView/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

OmniView — internally UV (Omnivision) — is KoreNet's multi-tier ledger
visibility service. It reads five independent ledger layers for any
transaction (KoreVault, Fabric.Data, KoreChain, bank statement, rail
connector) and presents a reconciled, drift-scored view that operators,
auditors, and external counterparties can depend on. OmniView is the
single pane of glass for "is this transaction consistent across every
layer we own?"

## 2. Scope & Positioning

OmniView **is**:

- A reconciliation and visibility service.
- The drift-score authority.
- The assembler of operator- and auditor-grade visibility packs.

OmniView **is not**:

- A write path. It only reads.
- An alerting product. It publishes signals to KorePulse / Sentinel;
  those are the alerting paths.

## 3. Architecture

```
        ┌──────────────────────────────────┐
        │          OmniView.Module         │
        │                                  │
        │  Controllers / Interfaces         │
        │  VisibilityService                │
        │  DriftScorer                      │
        │  ReportAssembler                  │
        └──────────┬───────────────────────┘
                   │
   ┌───────────────┼──────────────────────────────────┐
   ▼               ▼              ▼              ▼    ▼
 KoreVault     Fabric.Data    KoreChain      rail    bank
 (balances)   (audit/state)   (anchors)    connector statement
```

## 4. Key Concepts

**Five-Layer Read.** Every OmniView read consults all five layers.
Missing layers are explicit — a layer that cannot be read is reported
as `UNAVAILABLE`, never silently omitted.

**Drift Score.** A weighted metric of disagreement across layers. A zero
drift score means all layers agree on state and hash; a non-zero score
localises the disagreement.

**Visibility Pack.** A PDF/JSON artefact suitable for correspondent-bank
sharing that presents the five-layer view and the drift score.

**UV Tiers.** The UI tiers exposed by OmniView: `Operator`, `Auditor`,
`Counterparty`, `Regulator`. Field visibility is tier-gated.

## 5. Public Interfaces

### 5.1 REST

- `GET /api/omniview/transactions/{uetr}` — reconciled view.
- `GET /api/omniview/vaults/{id}/layers` — per-layer balance view.
- `POST /api/omniview/packs` — assemble a visibility pack.
- `GET /api/omniview/drift?since=...` — drift events over a window.

### 5.2 gRPC

- `ReadReconciledView`, `ReadVaultLayers`, `AssemblePack`,
  `SubscribeDrift`.

## 6. Security & Compliance

- Tier-gated field visibility per the UV tier assigned via KoreID.
- Every assembled pack is LICK-signed.
- All reads are audit-logged; audit is anchored on KoreChain.

## 7. Data & Persistence

OmniView does not own ledger state. It caches layer reads in Redis for
recent UETRs and archives generated packs in Azure Blob.

## 8. Operations

- **Deployment.** AKS workload; read-only scoped secrets.
- **Observability.** Per-layer availability, drift event rate, pack
  assembly latency.

## 9. Integration Points

- **Upstream.** AdminPortal, InspectorGadget.Web, external counterparties.
- **Downstream.** KoreVault.Module, Fabric.Data, KoreChain, rail
  connectors (via `korenet_infrastructure`), bank statement loaders.

## 10. References

- `OmniView.Module/`
- `OmniView/`
- `KoreReconcile.Module/`
- `KoreReconcile.Services/`
- `KoreReconcile.Data/`
