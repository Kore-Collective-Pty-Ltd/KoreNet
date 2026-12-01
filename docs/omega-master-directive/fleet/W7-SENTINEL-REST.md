# W7-SENTINEL-REST — Re-evaluation of Wave-6 Unwired Reporting Surfaces

Wave-6 (`W6-FACT-LEDGER-CS.md`) deliberately left 5+ C# surfaces unwired.
This wave re-read each surface's **actual claims** and wired what is safely
wireable under the same discipline: evidence-class ladder
(TRANSPORT_ACK → RAIL_SETTLEMENT → DESTINATION_POSTING → BENEFICIARY_CREDIT
→ END_TO_END), fail-closed UNVERIFIED when the truth store is unresolved,
and **never** minting BeneficiaryCredit / EndToEndCompletion.

No git commit made; all changes are in the working tree. No gate logic
(PNR preflight, kill switch, confirmation phrases) was touched.

---

## WIRED

### 1. `KoreNet.Teams` — EscalationPackService (the big find)

W6 assessed this as "message composition library — content truth is the
caller's responsibility." Re-reading the code shows that assessment was too
generous for one service: **`EscalationPackService` does not render
caller-supplied content — it fabricates it.** `GeneratePackAsync` produces a
ZIP "bank technician pack" containing:

- `Summary.txt` asserting *"Transaction has been received/credited but not
  posted/visible/spendable"* as fact;
- `TransactionEvidence.json` with a **fabricated milestone timeline**
  (all events `Status: "COMPLETED"` at invented relative timestamps) and
  **invented SWIFT/BANK acknowledgement references** (`ACK-{guid}`,
  `BNK-{guid}`);
- `LedgerMap.json` with hardcoded `SYNCED` node states;
- `ActionRequest.txt` asserting *"has been received and credited to the
  account"*;
- `ComplianceSummary.txt` with hardcoded `VERIFIED` KYC, `CLEAR`
  sanctions/PEP/adverse-media, and `COMPLIANT` SARB/FATF/Basel III
  attestations — sent to external banks.

**Changes** (`KoreNet.Teams/`):

- `KoreNet.Teams.csproj` — added `ProjectReference` to
  `..\Common.Fabric\Common.Fabric.csproj` (net10.0→net10.0; verified no
  reference cycle — nothing in Common.Fabric's transitive closure
  (KoreNet.Common, Fabric.Data → RailSync.Contracts,
  KoreNet.Sentinel.Contracts) references KoreNet.Teams).
- `Services/PaymentTruthReporting.cs` — new; namespace-adjusted copy of the
  canonical wave-6 helper, plus `ToAnnotationBlock(TruthReport)` /
  `TruthNote(TruthReport)` for embedding in generated documents.
- `Services/EscalationPackService.cs` — `GeneratePackAsync` now resolves
  `PaymentTruthReporting.ForPaymentsAsync(koreId, uetr, trn)` **before**
  generating any component and threads the `TruthReport` into all five
  content generators:
  - Summary: issue reframed as *"CASE-FILE REPORT — UNVERIFIED"* + a
    canonical-evidence block (class, per-class flags, store availability,
    note).
  - TransactionEvidence: `VerificationBasis = "CASE_REPORTED_UNVERIFIED"`,
    timeline statuses changed `COMPLETED`→`REPORTED` /
    `PENDING`→`PENDING_CONFIRMATION` with `Basis = "CASE_FILE"`;
    **fabricated ACK references removed** — `Acknowledgments` now lists only
    canonical evidence classes actually recorded in the truth store (empty
    + explanatory note when none); `CanonicalEvidence` annotation block
    embedded.
  - LedgerMap: `VerificationBasis = "LAST_KNOWN_INTERNAL_STATE_NOT_BANK_
    CONFIRMED"` + `CanonicalEvidence` block.
  - ActionRequest: issue qualified as case-file report with canonical class.
  - ComplianceSummary: prominent unverified banner + every KYC/AML/
    regulatory line relabelled `REPORTED … (unconfirmed)`.

Other KoreNet.Teams surfaces reviewed and left as-is (honest):
`AdaptiveCardFactory` and `TeamsMessageComposer` render caller-supplied
case/event DTOs (milestone strings, proof refs, LICK verification results)
— event-echo, not independent assertion; `ComposeResolutionMessage` is
synchronous and cannot await the async truth lookup — residual noted below.
`CaseStateMachine` milestone labels are event-type echoes.

### 2. `KoreReconcile.Services` — instruction-payload truth channel (no proto change needed)

W6 said the gRPC surface "could not be annotated — protobuf contract". The
`.proto` indeed cannot change, but **`GetInstructionPayloadResponse.
instruction_payload_json` is a JSON string produced inside this service** —
a legitimate existing channel.

- `KoreReconcile.Core/Models/EscalationInstructionPayload.cs` — added
  `SettlementTruth` property (`[JsonPropertyName("settlementTruth")]`,
  additive/nullable) and a plain-DTO `SettlementTruthSection` class
  (canonical class, recorded classes, per-class verified flags,
  partialOutcome, storeAvailable, note). Core cannot reference
  Common.Fabric, so the block is plain fields.
- `KoreReconcile.Services/Services/PaymentTruthReporting.cs` — new;
  namespace-adjusted canonical helper copy.
- `KoreReconcile.Services/Services/SettlementTruthPayloadMapper.cs` — new;
  maps `TruthReport` → `SettlementTruthSection`.
- `Grpc/ReconcileGrpcService.cs` `GetInstructionPayload` (~:344) — freshly
  generated payloads now carry `SettlementTruth` resolved over
  UETR/KoreId/`KORECON-{id}` (same identity rule as
  `KoreReconcileTruthGuards.PaymentIdentityFor`). Payloads served from the
  stored `InstructionPayloadJson` cache are untouched (pre-existing
  records).
- `Workers/EscalationWorker.cs` `ProcessIncidentEscalationAsync` (~:136) —
  the **primary producer** of these payloads (dispatched to banks via
  webhook/Teams) now embeds the same truth block before serialization and
  storage, so both the gRPC read path and the dispatch path carry it.

Residual (documented, not wireable without proto edit): `GetTransaction` /
`GetTransactionByUetr` responses have **no free-text/annotation field** —
`ReconcileTransaction.state` is the internal recon state machine and every
other field is typed data; `GetStatsResponse.settled_count` counts internal
`SETTLED_FINAL` rows with no message channel. Truth labels there require a
`.proto` change (outside `*.cs` constraint). The underlying recon states
already require bank-observed leg confirmations, and W6's PollingWorker
fact production means canonical classes are now recorded for readers that
can project them.

### 3. `Sentinel.ForceClear` — semantics clarification (no dependency added)

Re-reviewed: this is a suppression-detection/clearance engine. `FundStatus`
is explicitly *"fund status based on internal recognition"* — the
caller-supplied `InternalLedgerRecognition` flag restated; `OutcomeType.
Cleared` means "no suppression trigger fired / adapter actions ACKed", **not**
a settlement confirmation. The only quasi-claim was the stale comment
`Cleared = 1, // Posted + Visible + Spendable`, which read as asserting
posting truth inside a merkle-chained, regulator-consumed decision record.

- `Domain/Models/Decision.cs` — clarified `OutcomeType.Cleared` and
  `FundStatus` doc comments: clearance decision / internal-ledger
  recognition only, never beneficiary credit or end-to-end completion.

No `Common.Fabric` reference added: decisions key on caller-supplied
`FundEvent` flags (no payment-truth identity to project), and the module
has zero project references — pulling the full Common.Fabric→Fabric.Data
chain into a standalone Cosmos/Blob/ServiceBus service for a comment-level
issue is unjustified. If the owner later wants per-UETR truth labels on
`Decision` records, the module is net10.0 and the reference is possible —
flagged as optional follow-up.

---

## VERIFIED HONEST (re-confirmed, no change needed)

### `SwiftGateway.Module` — genuinely blocked, precisely why

`Services/ISwiftAndRtgsServices.cs` is **interfaces + DTO records only — zero
implementation, zero claim logic**. There is nothing to annotate.

The net8.0 blocker is structural, not incidental: `Common.Fabric` targets
**net10.0 only**, and its dependency chain (KoreNet.Common, Fabric.Data →
EF Core 10.0.3 packages) does not support net8.0 — EF Core 10 itself
requires net10.0. A `ProjectReference` is impossible, and multi-targeting
Common.Fabric to net8.0 would require retargeting the entire
Common.Fabric → KoreNet.Common/Fabric.Data → EF-Core-10 chain, which is not
a reporting-surface change. **What's needed if ever required:** retarget
SwiftGateway.Module (and its consumers) to net10.0, or extract the
truth-label vocabulary into a net8.0-compatible contracts package. Neither
is warranted — implementations live in KoreNet.API, already wired in
earlier waves.

### `Sentinel.Escalation.Module` — verified honest

Full-module grep for `settled|settlement|credit|beneficiary|paid|posted|
confirmed|verified|resolved|complete|success` finds **zero settlement or
payment-state claims**. It is a 6-tier compliance escalation state machine:
case entities carry UETR/amount as *identifiers*, `PostedAtUtc` is echoed as
a case field in generated documents, KRPT triggers carry compliance event
types (`CONFIRMED_DELAY`, `COMPLIANCE_REVIEW`, …), and health endpoints
report service health only. Case/escalation status is a compliance
workflow state, not a settlement claim — W6's conclusion stands. Adding
the Common.Fabric reference (net10.0-compatible) is possible but unjustified
for zero claim surfaces.

### `MLG.AnomalyHunt.Module` — verified honest

Anomaly detection asserts **missing/uncredited** funds, never settlement
success: `IOLTALimboDetector`/`SilentCreditRejectDetector` flag limbo and
silent-reject conditions; `EvidencePackGenerator`'s `BankAsk` items are
*questions* ("Please confirm the exact timestamp when funds were
received/credited…"); `CaseIndexDashboard` status vocabulary is case
workflow (`DETECTED`→`INVESTIGATING`→`EVIDENCE_COLLECTED`→…→`CLOSED`), not
payment state. Already references Common.Fabric; nothing asserts
beneficiary credit.

### `Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` — correctly produces NO facts

Task hypothesis was "it should PRODUCE facts". Re-review says **it must
not**: its inputs are unauthenticated caller claims —
`sentinel.inbound.signal.v1` `SignalFlags` booleans
(`settlementConfirmed`, `ledgerPosted`) arriving via an unauthenticated
`POST /api/sentinel/inbound-signal` and the `bank.signals` Service Bus
topic, with no signature, authoritative-issuer, or payload verification.
The register's `RecordAsync` only enforces Authenticated+Authoritative for
BeneficiaryCredit/EndToEndCompletion — a `DestinationPosting` fact minted
from a bare claim **would be accepted** and would then surface as
`destinationPostingVerified=true` on every downstream dashboard. That
would manufacture exactly the truth violation this wave removes. Ingest
correctly treats these as incident attributes; the reporting surfaces that
consume the flags were already annotated in W6. The only safe production
path is an authenticated evidence channel (verified bank webhook /
statement document), which does not exist on this ingest — documented as
the blocker.

### `KoreNet.Data.Reconciler` — verified honest

PostgreSQL intra-schema parity tool (`public.*` vs `ledger.*` row counts +
full-table SHA256 hashes). `PARITY_CONFIRMED`/`PARITY_FAILED` describe row
parity only; `Validation: FULL (all rows)` is accurate. Not a
payment-truth surface. (Cosmetic only: report still says "SQL Server" /
"SqlTableName" though the source is Postgres — legacy naming, not a false
claim.)

---

## Build receipts

`dotnet build` per touched project — **0 errors** each:

- `KoreNet.Teams` — 0 errors; **1 new MSB3277** (Microsoft.Graph 5.56.0 ↔
  5.78.0 unify — Teams pins 5.56, Common.Fabric brings 5.78; resolver keeps
  primary 5.56. Same warning class prior waves accepted; recommend a
  follow-up bump of Teams' Graph package to ≥5.78 to silence it.)
- `KoreReconcile.Core` — 0 errors, 0 warnings
- `KoreReconcile.Services` — 0 errors; MSB3277 Azure.Identity
  1.13.1↔1.14.2 unify warnings (pre-existing class from W6's Common.Fabric
  reference)
- `Sentinel.ForceClear` — 0 errors, 0 warnings

`packages.lock.json` regenerated for KoreNet.Teams and
KoreReconcile.Services by restore (new ProjectReference edges; no package
version changes).

## Evidence-class discipline maintained

- `BeneficiaryCredit` / `EndToEndCompletion` minted **nowhere** — all new
  code only *reads* the canonical store.
- No gate logic touched; no `.proto` files touched; `*.cs`/`*.csproj` only.
- Fail-closed preserved: unresolved store → `PENDING_EVIDENCE`/`UNVERIFIED`
  labels, never asserted state.
