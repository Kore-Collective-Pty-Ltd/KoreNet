# PayLockX — Ultra-High-Value Payment Orchestration and Multi-Signature

**Modules:** `PayLockX/`, `PayLockX.Module/` (if present), `PayBlockX.Module/`, `PayLocksX.Module/`; related companion repo `Kore-Collective-Pty-Ltd/PayLockx`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production (ULTRA_CRITICAL security level)

## 1. Abstract

PayLockX is the ultra-high-value payment execution engine of the KoreNet
platform. It wraps the canonical transfer path with threading-aware
escrow-grade locking, multi-signature quorum collection, invisible-force
validation, and a comprehensive audit-trail assembler. PayLockX is the
module operators use when the transaction size, the counterparty
sensitivity, or the rail combination means that the default transfer path
is not enough — where every transfer must carry a full RM-proof dossier
before the first outbound byte is sent.

## 2. Scope & Positioning

PayLockX **is**:

- The high-value transfer execution engine.
- The multi-signature authorisation collector (2+ signers, typically
  including "General Benjii" and "BW Maiden").
- The locking authority (the `PayLockX Lock` used by KoreVault during a
  live transfer).
- The producer of the comprehensive trace pack (copy slip, mirror-ledger
  trace, SniffSniff AI trace, HB777 trace).

PayLockX **is not**:

- A ledger. Balances stay in KoreVault.
- A signer. Signing is LICK.
- A rail connector. Rails are `korenet_infrastructure` and
  `CoreBanking.Connectors.Module`.

## 3. Architecture

```
   KoreNet.API / Quest ─▶ ┌──────────────────────────────────┐
                          │         PayLockX engine           │
                          │                                    │
                          │  VaultTransactionProcessor         │
                          │  InvisibleForceValidator           │
                          │  MultiSignatureCollector           │
                          │  LICK integration                  │
                          │  TraceGenerators                   │
                          │  PdfPackAssembler                  │
                          └──────────┬───────────────────────┘
                                     │
              ┌──────────────────────┼──────────────────────┐
              ▼                      ▼                      ▼
         KoreVault               LICK                   rail connectors
         (encumber/debit)        (sign)               (FNB/ABSA/Investec/
                                                      Capitec/HSBC/...)
```

The companion Python implementation in the PayLockX repo exposes the
FastAPI "KOREVAULT ENGINE" (`backend/app/main.py`), with the
`VaultTransactionProcessor`, `GlobalFinancialGateway`,
`SettlementMatrix`, `QuantumRouter`, `ComplianceNexus`, and `AISupervisor`
components.

## 4. Key Concepts

**Transaction Lifecycle.** `initiate → add co-signer approvals →
(on quorum) execute → attest`. Initiation starts a 300-second timer;
approvals must arrive within it or the transaction auto-expires.

**InvisibleForceValidator.** Strict JSON-schema validation, short-lived
X.509 signer certificates (15 min, RSA-2048), vault-wide rate limiting
(10 × required_signers per hour with 24-hour freeze), proof-of-work
requirement (SHA3-256 with "0000" difficulty) for rejection votes, and
hybrid ECDSA + Dilithium3-SHA3 signatures.

**PayLockX Lock.** A threading-aware lock that reserves the exact vault
capacity required, including fee buffer, for the duration of the
transfer. Released on settlement finality or on signed abort.

**Trace Pack.** Four traces for every transaction — copy slip, mirror
ledger, SniffSniff AI, HB777 — combined into a single comprehensive PDF
built from the Kore Collective template (A4, word-wrapped tables,
non-breaking sections, reserved header/footer space).

**Forced Credit Processor.** The T+0 path for specific rails
(Investec nostro, Zimbabwe nostro). Sets
`settlement_mode="T+0_IMMEDIATE"` and `processing_priority="EMERGENCY"`
after dual-control approval.

## 5. Public Interfaces

### 5.1 REST (companion service — `backend/app/main.py`)

- `POST /api/v1/transactions/initiate`
- `POST /api/v1/transactions/{id}/approve`
- `POST /api/v1/transactions/{id}/execute`
- `GET /api/v1/transactions/{id}`
- `POST /api/v1/kcsa/investec-nostro-operations`
- `POST /api/v1/kcsa/10b-zar-escrow-drawdown-release`
- `POST /api/v1/vault/kcsa/execute-usdt-purchase`

### 5.2 gRPC (`paylockx.proto` / `payblockx.proto` where present)

- `InitiateTransaction`, `AddApproval`, `ExecuteTransaction`,
  `GetTransaction`, `AbortTransaction`.

## 6. Security & Compliance

- **ULTRA_CRITICAL security level.** Every endpoint requires a LICK-signed
  JWT plus a signer certificate quorum.
- **Multi-signature.** Minimum 2 authorised signers plus at least one
  LICK signature.
- **Production gating.** Explicit environment flags
  (`FORCE_OKX_PRODUCTION`, `FORCE_KRAKEN_PRODUCTION`, `BLOCKCHAIN_MODE`)
  prevent accidental real-money execution.
- **Certificate expiry.** 15-minute signer certs; rejection PoW prevents
  spam rejections.
- **Audit.** Every transaction produces a multi-layered PDF audit pack,
  anchored on KoreChain, archived in Blob.

## 7. Data & Persistence

Transaction state in PostgreSQL (via `Fabric.Data` in .NET; via the
PayLockX FastAPI engine's own DB in the Python path). Audit packs in
Azure Blob. Hot-path correlation in Redis
(`production_cache_manager`, `credit_cache_optimizer`,
`korenet_cache_bridge`).

## 8. Operations

- **Deployment.** AKS workload; PCI-adjacent scoping where crypto
  custody touches card flows. Backend Poetry project in the companion
  repo.
- **Observability.** Per-rail approval time, quorum completion rate,
  forced-credit success, LICK signature latency, drift score on
  completion.
- **Disaster recovery.** Transaction state is rebuildable from signed
  approval events; none of those events is mutable.

## 9. Integration Points

- **Upstream.** KoreNet.API, KoreOrchestrator.Module, QU.E.S.T.,
  AdminPortal.
- **Downstream.** KoreVault.Module, LICK.Module, KoreSettlement.Module,
  GBCC.Module, rail connectors, KoreBridge.Module,
  `korenet_infrastructure`.

## 10. References

- `PayLockX/` (TypeScript frontend + shared code)
- `PayBlockX.Module/`, `PayLocksX.Module/` (.NET variants where present)
- Companion repo: `Kore-Collective-Pty-Ltd/PayLockx`
  - `backend/app/main.py`
  - `backend/app/vault_transactions.py`
  - `backend/app/security_validation.py`
  - `backend/app/lick_key_management.py`
  - `backend/app/global_financial_gateway.py`
  - `backend/app/settlement_matrix.py`
  - `backend/app/kore_pdf_service.py`
  - `backend/quest_cli.py`
