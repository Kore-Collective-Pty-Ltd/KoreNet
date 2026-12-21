# W6-FACT-LEDGER-CS — C# Reporting/Monitoring Truth Wiring (Wave 6)

Wires the remaining C# **read/report/monitoring** surfaces (the "~25 C#
reporting/monitoring surfaces should consume FactLedger" follow-up from
CONSOLIDATED-GAPS wave-5) to the canonical settlement-truth stores
(`Common.Fabric/SettlementTruth/` — `PaymentTruthStores`,
`ISettlementEvidenceRegister`, `SettlementFactJournal`, evidence-class
ladder TRANSPORT_ACK → RAIL_SETTLEMENT → DESTINATION_POSTING →
BENEFICIARY_CREDIT → END_TO_END).

No git commit made; all changes are in the working tree. No gate logic
(PNR preflight, kill switch, confirmation phrases) was touched — this wave
only changes how status is **reported** and which facts are **produced**
into the journal by read-side evidence observers. `BeneficiaryCredit` /
`EndToEndCompletion` are **never** minted anywhere in this wave — no
authenticated beneficiary-credit evidence channel exists.

## Shared read-side helper

Each touched project carries a `Services/PaymentTruthReporting.cs`
(namespace-adjusted copy of one canonical implementation) exposing:

- `ForPaymentsAsync(ids)` / `ForPaymentAsync(id)` — projects
  `PaymentTruthStores.ResolveEvidenceRegister()` (durable JSONL register +
  shared `SettlementFactJournal` under `KORENET_PAYMENT_TRUTH_STORE_DIR` /
  `PaymentTruth:StoreDirectory`) and merges facts across candidate
  identities (UETR / KoreId / TRN / transaction id).
- `Snapshot()` + `Find(snapshot, ids...)` — one journal read for aggregate
  dashboards (no N+1).
- `Annotate(dict, report)` — injects `canonicalEvidenceClass`,
  `recordedEvidenceClasses`, `transportAckVerified`,
  `railSettlementVerified`, `destinationPostingVerified`,
  `beneficiaryCreditVerified`, `endToEndVerified`, `partialOutcome`,
  `settlementTruthStoreAvailable`, `settlementTruthNote`.
- Fail-closed: store unresolvable (e.g. Production without a durable dir)
  → `StoreAvailable=false`, `CanonicalEvidenceClass=UNVERIFIED` /
  `PENDING_EVIDENCE` — surfaces report UNVERIFIED rather than asserting
  state. Highest-class mapping can only reach BENEFICIARY_CREDIT /
  END_TO_END if authenticated facts were actually recorded.

---

## WIRED — UETR-search / payment-lookup read surfaces (10)

All returned internal `core_status`/`kore_status` (POSTED/SETTLED/SYNCED/
ANCHORED/VERIFIED) and provider attestations with **no evidence-class
labelling**. Each `SearchByUetrAsync` now annotates the result payload
(`AdditionalData`/`ProviderData`) with the canonical projection before
return. Internal status fields are preserved but sit beside explicit
evidence-class labels.

| # | Surface | File:line (approx) | Before → After |
|---|---|---|---|
| 1 | Bloomberg UETR search | `FinancialDataProviders.Module/Services/BloombergUetrSearchService.cs:~169` | raw core/kore status → + canonical evidence annotation |
| 2 | Clearstream UETR search | `.../ClearstreamUetrSearchService.cs:~169` | same |
| 3 | Euroclear UETR search | `.../EuroclearUetrSearchService.cs:~169` | same |
| 4 | Fitch UETR search | `.../FitchUetrSearchService.cs:~169` | same |
| 5 | GPITracker UETR search | `.../GPITrackerUetrSearchService.cs:~169` | same |
| 6 | Moody's UETR search | `.../MoodysUetrSearchService.cs:~169` | same |
| 7 | S&P UETR search | `.../StandardAndPoorsUetrSearchService.cs:~169` | same |
| 8 | KoreISO UETR search | `KoreISO20022.Module/Services/KoreISOUetrSearchService.cs:~274` | same (AdditionalData) |
| 9 | KoreReconcile UETR search | `KoreReconcile.Module/Services/KoreReconcileUetrSearchService.cs:~274` | same (AdditionalData) |
| 10 | OmniView UETR search | `OmniView.Module/Services/OmniViewUetrSearchService.cs:~278` | same (AdditionalData) |

New helper files: `FinancialDataProviders.Module/Services/PaymentTruthReporting.cs`,
`KoreISO20022.Module/Services/PaymentTruthReporting.cs`,
`KoreReconcile.Module/Services/PaymentTruthReporting.cs`,
`OmniView.Module/Services/PaymentTruthReporting.cs`.

## WIRED — GBCC.TransactionFlow dashboard read paths (3)

| Surface | File:line | Before → After |
|---|---|---|
| Dashboard summary | `GBCC.TransactionFlow/Services/GbccPipelineOrchestrator.cs:GetDashboardSummaryAsync` (~:250) | counts only → + `SettlementTruthStoreAvailable`, `SettlementLedgerCanonicalEvidenceCount` (entries backed by RailSettlement/DestinationPosting facts), `SettlementLedgerBeneficiaryCreditCount`, `SettlementTruthNote` |
| Transaction summaries | same file `ToSummary`/`GetDashboardSummaryAsync` | no evidence label → `GbccTransactionSummary.CanonicalEvidenceClass` = highest fact class, `UNVERIFIED` when `SettledAt` set without facts, `PENDING_EVIDENCE` otherwise |
| Settlement-ledger endpoint | `GBCC.TransactionFlow/Controllers/GbccDashboardController.cs:GetSettlementLedger` (~:105) | "promoted and confirmed" entries → each entry's `Metadata` gains `canonicalEvidenceClass` / `beneficiaryCreditVerified` / `settlementTruthNote` |

Model additions (additive): `GbccModels.cs` `GbccDashboardSummary`
(+4 fields), `GbccTransactionSummary.CanonicalEvidenceClass`.
New helper: `GBCC.TransactionFlow/Services/PaymentTruthReporting.cs`.

## WIRED — evidence production feeding the readers (KoreReconcile.Services)

The reconciliation `PollingWorker` observes bank-side facts but never
published them to the canonical journal — so every reader above would
have seen PENDING_EVIDENCE forever. New
`KoreReconcile.Services/KoreReconcileTruthGuards.cs` records:

- `TransportAck` fact when the message-ACK provider reports
  `AckReceived` (`Workers/PollingWorker.cs` ~:153).
- `DestinationPosting` fact when the inbound-visibility provider reports
  `CreditPosted` on the beneficiary leg (~:299). **Never**
  BeneficiaryCredit — a provider observation is not the authenticated
  beneficiary-credit channel.

Nostro debits and GPI intermediate statuses deliberately record nothing
(internal rail mechanics, not destination evidence). csproj gained a
`Common.Fabric` ProjectReference. gRPC read path
(`Grpc/ReconcileGrpcService.cs`) could **not** be annotated — the
response contract is protobuf (`Protos/reconcile.proto`) and `.proto`
edits are outside this wave's file constraints; documented as residual.

## WIRED — Sentinel.LedgerFinality (3 surfaces)

| Surface | File:line | Before → After |
|---|---|---|
| Regulator bundle | `Services/RegulatorBundleService.cs` `GenerateBundleAsync`/`BuildLegalFraming`/`BuildSettlementProof`/`GetStateDescription` | asserted "Funds were settled via {rail}" and "Funds posted to beneficiary account" → legal framing + settlement-proof JSON now carry a `CanonicalEvidence` block (class, per-class verified flags, partialOutcome, store-available) and the settlement claim is qualified as internal ledger state; state descriptions relabelled as internal-state semantics |
| Replay settlement evidence | `Services/ReplaySettlementService.cs` `ReconcileClearingAccountsAsync`/`CollectEvidenceAsync` | `SettlementConfirmation.Status` was **hardcoded `"CONFIRMED"`** → now the canonical evidence class (`UNVERIFIED` when store absent); both evidence JSONs gain a `CanonicalEvidence` block |
| Posting attestation → POSTED | `Services/PostingAttestationService.cs` `HandleConfirmedAttestation` (~:237) | bank-confirmed posting now records a `DestinationPosting` fact (new `Services/SentinelLedgerFinalityTruthGuards.cs`) so downstream readers see it; never BeneficiaryCredit |

Helpers: `Sentinel.LedgerFinality/Services/PaymentTruthReporting.cs`,
`Sentinel.LedgerFinality/Services/SentinelLedgerFinalityTruthGuards.cs`.

## WIRED — Sentinel.Inbound.Module regulator surfaces (2)

Inbound signals are **caller-supplied claims** (`signal.Signals.
SettlementConfirmed`/`LedgerPosted`) that previously flowed into
regulator documents labelled "SWIFT"/"Resolved – Posted".

| Surface | File:line | Before → After |
|---|---|---|
| Regulator briefing | `Services/RegulatorBriefingGenerator.cs` `BuildBriefingAsync`/`BuildFactualTimeline`/`RenderSection6CurrentStatus`; `Models/RegulatorBriefingModels.cs` `RegulatorBriefing` | timeline event "Settlement Confirmed" sourced "SWIFT" → "Settlement Confirmed (inbound-signal claim — unverified)" sourced "Inbound Signal"; briefing gains `CanonicalEvidenceClass`, `BeneficiaryCreditVerified`, `EndToEndVerified`, `SettlementTruthNote`, rendered in Section 6 |
| Evidence pack | `Services/EvidencePackGenerator.cs` `BuildEvidencePackAsync` + identification render; `Models/RegulatorBriefingModels.cs` `EvidencePack` | pack gains the same four truth fields; PDF identification block prints canonical class + verified flags |

Helper: `Sentinel.Inbound.Module/Services/PaymentTruthReporting.cs`.

## WIRED — SentinelWebApi (3 controllers)

| Surface | File:line | Before → After |
|---|---|---|
| MT103 trace | `Controllers/MT103TraceController.cs` `GetMT103Trace`/`GenerateMT103TraceFromRequest`/`FormatMT103Trace` | `Status: COMPLETED` in trace text → `TRACE RETRIEVED (API success — not a settlement/credit confirmation)`; JSON responses gain `canonicalEvidenceClass`, `beneficiaryCreditVerified`, `endToEndVerified`, `settlementTruthNote` |
| Payments | `Controllers/PaymentsController.cs` `GetTransaction`/`GetPaymentMonitoring` | `Status: "Completed"` hardcoded → canonical evidence class (`UNVERIFIED` when store absent); monitoring payload gains `settlementTruthStoreAvailable` + note that aggregates are operational metrics, not settlement evidence |
| Payment documentation | `Controllers/PaymentDocumentationController.cs` `GeneratePaymentDocumentation` | generated `payment_trace` asserted `Status: COMPLETED` → evidence-class label + `canonical_evidence_class`/`beneficiary_credit_verified`/`end_to_end_verified` fields |

Helper: `SentinelWebApi/PaymentTruthReporting.cs` (namespace `SentinelWebApi`).

---

## REVIEWED — could NOT safely wire (honest residuals)

| Surface | Why not wired |
|---|---|
| `SwiftGateway.Module` (`ISwiftAndRtgsServices.cs`) | Interface/DTO contracts only — no implementation in this project; targets **net8.0** while `Common.Fabric` is net10.0, so a ProjectReference is impossible. Implementations live in KoreNet.API (already wired in earlier waves). No status-claim code exists here to annotate. |
| `Sentinel.Escalation.Module` (dashboard, case documents) | Case/escalation workflow entities carry UETR+amount but no Common.Fabric reference; adding the heavy Common.Fabric→Fabric.Data dependency chain to this EF module risks build breakage for marginal gain — escalation case status is a compliance workflow state, not a settlement claim. Flagged for a follow-up wave with DI-based injection rather than static resolution. |
| `Sentinel.ForceClear` | Force-clear decision engine (`FundStatus` classification, merkle evidence chain) — compliance suppression decisions, not settlement/payment status claims. No Common.Fabric ref (would need csproj change); reviewed, no beneficiary-credit assertions found. |
| `SentinelLiveMonitor.Module` | Thin host (`Program.cs` DI wiring only); all status logic lives in `Sentinel.Core`/`Fabric.Data` which earlier waves already wired or which are out of this wave's scope. |
| `MLG.AnomalyHunt.Module` (CaseIndexDashboard, EvidencePackGenerator) | Anomaly-case reporting about **missing/uncredited** funds — the evidence pack asks banks to *confirm* credits; it asserts no settlement success. Reviewed: no truth-violating claims found. |
| `KoreNet.Teams` (TeamsMessageComposer, EscalationPackService, AdaptiveCardFactory) | Message composition library — renders caller-supplied card content; no Common.Fabric ref (heavy dep for a Graph/Teams library). Content truth is the caller's responsibility; flagged for follow-up. |
| `OmniView.Module` report/visibility/webhook services (`OmniViewReportGeneratorService`, `OmniViewVisibilityEngine`, `OmniViewWebhookMonitorService`, `OmniViewVaultBankTraceService`) | UETR-search surface wired (above). Remaining services report beneficiary-intelligence aggregates, vault connectivity and webhook delivery — reviewed; `ReconciliationStatus`/"RECONCILED" labels are internal vault↔bank event matching, not settlement claims. Flagged for follow-up if owner wants per-trace evidence labels. |
| `KoreReconcile.Services/Grpc/ReconcileGrpcService.cs` | gRPC/protobuf contract — cannot add fields without editing `Protos/reconcile.proto` (outside *.cs constraint). Underlying recon states already require bank-observed leg confirmations; canonical facts are now produced by PollingWorker (above). |
| `Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` | Ingest-side: writes caller-signal claims onto incident entities. Changing ingest validation is executor-scope (and would alter incident semantics); the reporting surfaces that consume those flags are now annotated instead. |
| `KoreNet.Data.Reconciler` | SQL↔Postgres row-parity report — not a payment-truth surface. |
| `KoreNet.API` reporting controllers | KoreNet.API executor paths were wired in waves 4–5; its ~300 controllers include many report/PDF surfaces beyond this wave's audit-listed ~25 — flagged for a dedicated follow-up sweep. |

## Build receipts

`dotnet build` per touched project — **0 errors** each:

- `FinancialDataProviders.Module` — 0 errors, 0 warnings
- `KoreISO20022.Module` — 0 errors
- `KoreReconcile.Module` — 0 errors
- `OmniView.Module` — 0 errors (1 pre-existing MSB3277)
- `GBCC.TransactionFlow` — 0 errors
- `KoreReconcile.Services` — 0 errors (MSB3277 Azure.Identity 1.13.1↔1.14.2 unify warnings only, introduced by the new Common.Fabric ProjectReference — same class of warning prior waves accepted)
- `Sentinel.LedgerFinality` — 0 errors (MSB3277 only)
- `Sentinel.Inbound.Module` — 0 errors
- `SentinelWebApi` — 0 errors

No tests were added: none of the touched projects ship a dedicated test
project for these surfaces (`KoreReconcile.Tests`,
`Sentinel.LedgerFinality.Tests`, `Sentinel.Module.Tests` exist but cover
other units; the read-side helper is exercised indirectly through the
canonical `Common.Fabric.Tests/SettlementTruth` suite, 57/57 per W5).

## Evidence-class discipline maintained

- `BeneficiaryCredit` / `EndToEndCompletion` minted **nowhere** — every
  producer records at most `TransportAck` (message ACK) or
  `DestinationPosting` (bank-attested / inbound-observed posting).
- RailSettlement/DestinationPosting facts are reported with their true
  class and `partialOutcome` is surfaced — never collapsed into "settled".
- Every annotated payload carries `settlementTruthNote` stating that
  internal/transport/provider status is not beneficiary credit.
