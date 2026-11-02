# Omega Convergence — Phase 1 Discovery

> Scope: KoreNet Fabric, Payment Confirmation Fabric (PCF), Ledger Truth Mesh,
> KoreOracle, Universal Liquidity Ledger (ULL), Universal Settlement, Omega777,
> MQSGA. Source: `origin/main` at `72864699ac`, static inspection only.
>
> **Runtime state (AKS pods, images, Service Bus namespaces) was NOT inspected**
> — no authenticated Azure session was available. Every classification below is
> a *code* classification; none implies production readiness.

## 1. Component classification

| Component | Where it actually lives | Class | Evidence |
|---|---|---|---|
| KoreNet Fabric | `Common.Fabric/`, `Fabric.Data/` (gRPC protos: `korefabric`, `payments`, `post_settlement`, `paylockx_vault_service`, …), `Fabric.Host/`, `KoreNet.API/` (YARP gateway) | PARTIALLY_IMPLEMENTED | Typed gRPC contracts exist; no contract registry, no schema registry, no compatibility tests found. |
| PCF | `services/payment-confirmation-fabric/pcf/` (Python, MSSQL state store, `k8s.yaml` image `payment-confirmation-fabric:1.3.1`) | IMPLEMENTED (code) | Authority levels 0–9 (`ledger_live.py`), lifecycle gating (`ledger_truth.py`), 11-leg delivery vector (`convergence.py`), no-recredit (`norecredit.py`), nostro, flight recorder. Test suite: 286 passed, 15 skipped locally. |
| Ledger Truth Mesh | No service by that name. Pieces: `pcf/ledger_truth.py` (LedgerTruthDecision), `pcf/ledger_recon.py` (deterministic matching), `services/payment-confirmation-reconciler/` (read-only MSSQL reconciler), `Sentinel.LedgerFinality/` (EF Core + SQL Server migration, SLA/spendability workers), `SettlementClearing.Module/` (HTTP proxy, in-memory health only) | DUPLICATED / PARTIALLY_IMPLEMENTED | Four reconciliation/finality engines with overlapping ownership of "is this payment final". |
| KoreOracle | `KoreOracle.Module/` (.NET) | MISCONFIGURED (role mismatch) | Endpoints are price feed / FX / market / chain data / provenance (`KoreOracleApiEndpoints.cs`). It does **not** assess payment evidence. The evidence-assessment role in the directive is currently performed by PCF `ledger_truth.py` + `authority.py`. |
| Swift gpi oracle | `services/swift-gpi-oracle/` | PARTIALLY_IMPLEMENTED | Read-only reader of `settlement.bank_ack`, `inward_confirmations`, etc. Real gpi status needs a SWIFT gpi API key (not configured — see `RailSync SwiftGpiExternalTracker` NOT_CONFIGURED). |
| ULL | `ULL.Module/` (.NET, gRPC `ull.proto`) + `KoreNet.API/Controllers/{FabricUll,ULLBroadcast,ULLComplianceBroadcast}Controller.cs` | PARTIALLY_IMPLEMENTED | `ULLService` is a proxy to `api.korenet.cloud/api/v1/ull` and `Fabric.Data` gRPC; no own ledger store, no double-entry, no reservation/encumbrance model. Event publishing shadowed (`ULL.Module/Program.cs:71`). Spendable ≠ recorded distinction absent. |
| Universal Settlement | `Common.Fabric/Services/UniversalSettlementService.cs` (+ `KoreSettlement.Module/`, `services/koresettle/`) | DEFECTIVE — see G-01/G-02 | Returns `Success=true` / `SettledAt=UtcNow` from internal steps; SWIFT path fabricates success. |
| Omega777 | `korenet-omega777/` (Python), `KoreNet.OmegaEngine/` (.NET) | DISCONNECTED (role mismatch) | `korenet-omega777` is a KUSDv2 monetary/arbitrage engine (NAV, mint/burn, exchange execution) — not a workflow orchestrator. `KoreNet.OmegaEngine` publishes interventions (suspend pipeline, freeze vault, pause corridor) to Service Bus. Neither consumes PCF/Oracle/ULL events. |
| MQSGA | One enum comment in `UniversalOnboarding.Module/Entities/UniversalLibraryEntities.cs` | MISSING | No audit-chain implementation under that name. Closest existing: PCF flight recorder (hash-chained per payment), `Common.Fabric/Audit/TripleAuditService.cs`, `ledger.LedgerEvents` (append-only). |
| Payment Finality Vector | `pcf/convergence.py` (`DeliveryLeg`, 11 legs), recorded as `vectorSignature` in `pcf/service.py` | PARTIALLY_IMPLEMENTED | Exists inside PCF only; not a shared contract; no instruction-validity / compliance-authorization / evidence-authenticity dimensions; not consumed by ULL, Settlement or Omega. |

## 2. Dependency graph (as implemented)

```mermaid
flowchart LR
  API[KoreNet.API / YARP] --> US[UniversalSettlementService<br/>Common.Fabric]
  API --> FCS[ForcedCreditService]
  API --> GFO[GfoForcedOperationsController]
  FCS --> US
  GFO --> US
  OEO[OmegaEscrowOrchestrator] -->|ExecuteSwiftTransferAsync| US
  US -->|BroadcastToULLAsync| ULLAPI[api/v1/ull controllers]
  ULL[ULL.Module] -->|HTTP| ULLAPI
  ULL -->|gRPC| FD[Fabric.Data]
  PCF[PCF] -->|read| SQL[(KoreNetProd MSSQL)]
  PCR[payment-confirmation-reconciler] -->|read-only| SQL
  GPI[swift-gpi-oracle] -->|read-only| SQL
  SLF[Sentinel.LedgerFinality] --> SQL
  PCF -->|ledger-events, korenet-payment-events| SB{{Service Bus}}
  OE[KoreNet.OmegaEngine] -->|interventions| SB
  KO[KoreOracle.Module] -->|price/FX providers| EXT[(market data)]
```

Missing edges the target architecture needs: PCF → ULL (spendability), PCF/Mesh → Universal Settlement (finality gate), any → Omega777 (exceptions), any → MQSGA.

## 3. Gap register

| ID | Sev | Component | Finding | Evidence | Remediation (proposed) |
|---|---|---|---|---|---|
| G-01 | P0 | Universal Settlement | `ExecuteSwiftTransferAsync` sends nothing: it hashes the payload, writes an audit log, and returns `Success=true`, `ExecutedAt=UtcNow`. | `Common.Fabric/Services/UniversalSettlementService.cs:1235-1297`; caller `OmegaEscrowOrchestrator.cs:575` | Return `SUBMITTED_NOT_CONFIRMED` (or fail closed) unless a real gateway ack is received; never `Success=true`. |
| G-02 | P0 | Universal Settlement | `InitiateSettlementAsync` returns `SettledAt=UtcNow` after internal reserve + internal transaction + ULL broadcast; no external evidence required. | same file `:114-212` | Rename result to "instructed"; derive `Settled` only from a PCF/Ledger-Truth decision ≥ level 7. |
| G-03 | P0 | API | Forced-credit / forced-settlement paths call Universal Settlement with placeholder accounts (`forced-credit-destination`). | `KoreNet.API/Services/ForcedCreditService.cs:283-292,669`, `KoreNet.API/Controllers/GfoForcedOperationsController.cs:630` | Gate behind approval envelope + PCF finality; label outputs INTERNAL. |
| G-04 | P0 | Common.Fabric | `GlobalForceReleaseService` accepts `BypassGate`, `BypassHumanAck`, `BypassLickValidation`, `BypassPreservation` flags. | `Common.Fabric/Services/GlobalForceReleaseService.cs:91-131` | Owner decision required (AGENTS.md: gate logic is governance-gated). Recommend removing bypass flags. |
| G-05 | P1 | Ledger Truth Mesh | Four overlapping finality/reconciliation engines; no single owner of reconciliation outcome. | §1 row "Ledger Truth Mesh" | Option 3: consolidate behind PCF `ledger_truth` + `ledger_recon` contracts; others become sources. |
| G-06 | P1 | KoreOracle | Named "Oracle" but is a market-data service; directive's evidence-assessment role sits in PCF. | `KoreOracle.Module/KoreOracleApiEndpoints.cs:16-25` | Keep KoreOracle as market data; expose PCF assessment as the evidence oracle contract (don't duplicate). |
| G-07 | P1 | Finality Vector | Vector is PCF-internal, lacks instruction-validity, compliance-authorization and evidence-authenticity dimensions; no consumers outside PCF. | `pcf/convergence.py:80-91` | Option 2. |
| G-08 | P1 | ULL | No own ledger, no reservation/encumbrance, no recorded-vs-spendable split; event publishing shadowed. | `ULL.Module/Services/ULLService.cs:15-60`, `ULL.Module/Program.cs:71` | Consume Finality Vector; restrict liquidity until `spendable` leg PROVEN. |
| G-09 | P1 | Service Bus | Topic names drift: PCF defaults `payment.confirmation.events`, `nostro.events`, `ledger.events`, `payment.lifecycle.events`; its manifest overrides two to `ledger-events`, `korenet-payment-events`. Bicep provisions neither naming (`messaging.bicep`: `vault.operations`, `payment.*`, `settlement.relay`; `korenet-core-topics.bicep`: error/sentinel/telemetry topics); `ledger-events` / `korenet-payment-events` appear only in the k8s job `Infrastructure/k8s/jobs/provision-sovereign-topics.yaml`. `korenet-core-topics.bicep` states live topics have duplicate detection **off** (immutable), so PCF's "deterministic message ID → Service Bus swallows replays" assumption is not backed by the namespace. | `pcf/events.py:1-20,168-169`, `services/payment-confirmation-fabric/k8s.yaml:84-87`, `Infrastructure/bicep/messaging.bicep:17-30`, `Infrastructure/bicep/korenet-core-topics.bicep:7-12` | One topic registry; consumer-side idempotency (store processed message IDs in MSSQL) instead of relying on broker dedup; verify against the live namespace (needs Azure access). |
| G-10 | P1 | Omega777 | `korenet-omega777` is a monetary/arbitrage engine with exchange execution clients — outside the directive's "coordinate, never override" role. No consumer for confirmation exceptions. | `korenet-omega777/README.md`, `korenet-omega777/services/execution_engine.py` | Route exceptions to `KoreNet.OmegaEngine` (already Service-Bus based) instead; keep `korenet-omega777` out of the finality path. |
| G-11 | P2 | MQSGA | Not implemented. | §1 | Build on PCF flight recorder (already hash-chained) + `ledger.LedgerEvents`; don't add a third audit store. |
| G-12 | P2 | Images | ULL, KoreOracle, Sentinel.LedgerFinality, KoreSettlement, PCR, koresettle manifests pin `:latest`. | respective `k8s.yaml` | Pin immutable tags for rollback readiness. |
| G-13 | P2 | Evidence data | Known internally-written "bank" evidence: OmegaFinal MT910 CREDITED rows (no MAC, written from 127.0.0.1); 74 impossible UETRs ratcheted in `tests/fabricated_uetr_baseline.txt`. | `docs/omegafinal/BANK-CONFIRMATION-PROVENANCE-REPORT.md`, `tests/fabricated_uetr_baseline.txt` | Classify INSUFFICIENT_EVIDENCE / DISPUTED in the vector; never PROVEN. |
| G-14 | P2 | Directive | Directive says .NET 9; repo targets `net10.0` (`docs/architecture/REPO-MAP.md`). | — | Stay on .NET 10. |

## 4. Responsibility matrix (current owner → target owner)

| Question | Today | Target |
|---|---|---|
| What evidence exists for payment X, at what authority? | PCF (`ledger_live`, `authority`) | PCF |
| Is payment X final? | PCF `ledger_truth`, PCF `convergence`, PCR, Sentinel.LedgerFinality, Universal Settlement (self-asserted) | PCF Finality Vector (single answer); others are evidence sources |
| Do internal and external records agree? | PCF `ledger_recon`, PCR, SettlementClearing | Ledger Truth Mesh (Option 3) on PCF recon contracts |
| Is liquidity spendable? | ULL (no rule), Sentinel spendability tests | ULL, gated on vector `spendable` + `liquidityAvailability` |
| Who escalates exceptions? | KoreNet.OmegaEngine → Sentinel | Same; subscribes to vector/mesh exception events |
| Immutable audit | PCF flight recorder, TripleAuditService, LedgerEvents | MQSGA facade over those (later) |

## 5. Not verified / blocked

- Live AKS deployment status, image versions and pod health for every component — needs authenticated `az aks command invoke`.
- Live Service Bus topics/subscriptions — needs Azure access.
- Any external bank confirmation — needs bank H2H/SFTP credentials or SWIFT gpi API key (`config/omegafinal/bank-evidence-access.v1.yaml`: all MISSING/BANK_APPROVAL_REQUIRED).
- .NET module test suites were not run in this phase.

## 6. Next phases in this series

1. **Payment Finality Vector** — shared contract in PCF covering the directive's ten dimensions, mapped from existing `convergence` legs; Scenario B/C/E tests.
2. **Ledger Truth Mesh** — consolidate reconciliation behind PCF `ledger_truth`/`ledger_recon` with deterministic rules and discrepancy escalation on MSSQL.

G-01 to G-04 touch settlement execution and gate logic; they are listed, not changed, pending owner decision.
