# Omega777 execution controls — OmegaSupreme, OmegaSovereign, OmegaAssurance, OmegaEternal, OmegaFinal

Canonical specification for the five Omega777 controls on the outbound payment path. The
machine-readable register is `KoreNet.OmegaEngine/EndState/Omega777ControlRegistry.cs`;
the capability catalogue `KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs` keeps
stable IDs and `ImplementedBy` bindings. The catalogue is extensible; the controls
currently map onto existing capabilities and can be given dedicated entries without
changing their enforcement points.

None of these controls moves money. Together they decide whether an instruction may
reach a bank transport, and what a customer is told about the outcome.

## 1. Outbound instruction trace

```
operator / API / runbook (4ONE7) / liquidity batch
  └─ {Fnb|Capitec|StandardBank}Iso20022OrchestrationService.SubmitPain001Async(request, path)
       ├─ treasury reservation (existing, idempotent on UETR)
       └─ Omega777BankBoundary.DispatchAsync                      ← final outbound boundary
            └─ RecoverableInstructionDispatcher                   (OmegaEternal)
                 ├─ IInstructionJournal.BeginAsync                 TRN identity persisted (TRN = UETR on this path)
                 ├─ Omega777OutboundExecutionGate.AuthorizeAsync
                 │    ├─ route Active + activation bound to running digest/env   (OmegaSupreme)
                 │    ├─ no suspension / open finding on the route              (OmegaAssurance)
                 │    ├─ stored scoped GO re-verified (signatures, expiry)       (OmegaSupreme)
                 │    └─ institution's current mandate + cumulative reservation  (OmegaSovereign)
                 ├─ journal → Dispatching (intent persisted before the bank call)
                 ├─ bank connector: IFnbApiService / ICapitecH2HApiService / IStandardBankH2HApiService
                 └─ journal → Transmitted | Rejected | PendingReconciliation
RTN evidence (pain.002 / pacs.002 / camt.054 / MT910 …)
  └─ RtnEvidenceIngestor.IngestAsync    dedupe on evidence id, correlate on TRN + bank reference
       └─ IUllPostingSink.PostOnceAsync  one ULL record per instruction → journal Reconciled
PCF (Common.Fabric PaymentConfirmationEngine, payment-finality-vector.v1) — unchanged
Universal Visibility / customer status
  └─ CustomerPaymentStatusProjection.Project   (OmegaFinal)
```

`InstructionTrace.From(entry)` returns TRN → bank reference → ULL record ID, plus the
evidence IDs that linked them.

## 2. Capability-to-owner mapping

| Control | Catalogue entry | Related | Owner (code) | Enforcement point |
|---|---|---|---|---|
| OmegaSupreme | OMEGA-39 OmegaDeploy | OMEGA-A14 OmegaQuorum, OMEGA-48 OmegaAudit | `Omega777/OmegaSupremeReleaseAuthority.cs` | `RouteActivationService.ActivateAsync` (`POST /api/v1/omega777/routes/{routeId}/activate`); re-verified in the gate on every transmission |
| OmegaSovereign | OMEGA-A08 OmegaSovereign | OMEGAGOVERNANCE, OMEGA-A14 | `Omega777/OmegaSovereignMandate.cs` | `Omega777OutboundExecutionGate`, all paths (Api, Operator, Scheduled, Retry, Recovery) |
| OmegaAssurance | OMEGAASSURANCE | OMEGA-26 OmegaSentinel, OMEGA-A13 OmegaVanguard | `Omega777/OmegaAssuranceRouteMonitor.cs` | `RouteAssuranceMonitor.ObserveAsync` suspends the route; the gate refuses it; activation is refused while findings are open |
| OmegaEternal | OMEGA-A10 OmegaEternal | OMEGA-45 OmegaRecovery, OMEGA-A09 OmegaRegenesis | `Omega777/OmegaEternalRecovery.cs` | `RecoverableInstructionDispatcher` (dispatch, retry, recover); `RtnEvidenceIngestor` |
| OmegaFinal | OMEGA-20 OmegaFinal | OMEGA-44 OmegaFinality, OMEGASETTLEMENT | `Common.Fabric/PaymentConfirmation/Services/CustomerPaymentStatusProjection.cs` | `CustomerPaymentStatusProjection.Project` |

### Recorded mappings and conflicts

- **OmegaSupreme** currently maps onto OMEGA-39 for release authority, OMEGA-A14 for
  independent approval and OMEGA-48 for MQSGA. A dedicated catalogue entry may be
  added without changing the control enforcement. Signatures reuse `Harmonic.ISealSigner`.
  Approver independence reuses
  `MqsgaAuditEngine.RequireIndependent`: an approver identical to the owner is never
  counted, and an approver must hold `audit`.
- **OmegaSovereign** (candidate name) matched the existing OMEGA-A08, which covers
  corridor jurisdiction policy. That behaviour is unchanged; mandate enforcement extends
  it. The established mandate authority, `KoreNet.Ledger.Core` `IIdentityMandateService`
  / `SigningMandate`, has no route, rail or cumulative-limit scope and is not registered
  in KoreNet.API. It is not mapped, because mapping it would mean inferring scope. A
  mandate source with explicit scope must implement `IInstitutionMandateSource`.
- **OmegaAssurance** (candidate name) matched the existing Tier-20 OMEGAASSURANCE.
  Sentinel publication reuses the `sentinel-escalations` topic of
  `SentinelEscalationHandler`, with subject `omega-assurance.route-finding`.
- **OmegaEternal** extends the existing OMEGA-A10 continuity capability.
- **OmegaFinal** is extended in place. PCF's `payment-finality-vector.v1` contract is
  unchanged.

## 3. Control specifications

### OmegaSupreme — release authority and route scope
- **Decision.** `ScopedReleaseDecision` contains decisionId, verdict, `sha256:` release
  digest, environment, authorised routes and validity window. The owner authorisation
  and every independent approval sign the SHA-256 commitment of its canonical payload.
- **Rules.**
  - A GO activates only the routes it lists. A partial GO leaves every unlisted route
    blocked.
  - The digest and environment must equal `IRuntimeReleaseIdentity`, which is deployment
    metadata, never caller input.
  - A redeploy with a new digest invalidates every activation until a new GO is
    presented.
  - A GO never authorises a payment; OmegaSovereign is always evaluated as well.
- **Acceptance.** `OmegaSupremeReleaseAuthorityTests` covers a valid scoped GO, a changed
  digest, a missing independent approval, the owner as approver, a partial GO with an
  excluded route, release approval alone, and a decision tampered with after signing.

### OmegaSovereign — institutional mandate
- **Inputs.** The authenticated institution's current mandate, read on every
  authorization so that a revocation takes effect immediately.
- **Checks.**
  - The mandate is Active and within its validity period.
  - Route, rail and currency are explicitly in scope.
  - The amount is at most the per-instruction limit; the limit itself is allowed.
  - The instruction carries at least the required number of distinct, eligible, verified
    signers.
- **Cumulative limit.** Reserved atomically and idempotently per TRN. SQL uses a row
  lock with `UPDLOCK, HOLDLOCK`; memory uses a lock. Reservations are released only on
  a gate block or a definitive bank rejection.
- **API context.** The institution comes from the `korenet_institution_id` claim. The
  only verified signer is the authenticated subject. Nothing is read from the request
  body.
- **Audit.** `Omega777AuditRecord` records the instruction, path, route, failed control
  and reason. It never contains signatures, keys or tokens. Denials go to
  `korenet-payment-errors`.
- **Acceptance.** `OmegaSovereignMandateTests` covers out-of-mandate with GO (zero
  transport calls, audit asserted), a revoked mandate on retry, the at-limit and
  above-limit amounts, concurrent cumulative reservations, retry idempotency, signers
  and expiry. `FnbIso20022DispatchIntegrityTests` covers the API path.

### OmegaAssurance — continuous verification after release
- **Conditions.** `RouteApprovalConditions` are pinned at activation: certificate SHA-256
  (required), host key (optional) and mandate IDs. Route health must be `Healthy`.
- **On failure.**
  - A finding is recorded with route, failed condition, observation time and evidence
    reference.
  - The route is set to `Suspended` and the finding is published to Sentinel.
  - A repeated failure does not duplicate the finding.
- **Scope of the block.** Only new outbound instructions on that route are blocked.
  `RtnEvidenceIngestor` never consults route state.
- **Reactivation.** All three steps are required:
  1. Fresh evidence matching the pinned value, observed after the finding, clears it.
  2. Clearing alone never reactivates the route.
  3. A new verified scoped GO through `RouteActivationService` completes reactivation.
- **Acceptance.** `OmegaAssuranceRouteMonitorTests` covers a certificate mismatch on
  route A with route B unaffected and a late RTN for A ingested, the reactivation
  conditions, mandate-revocation detection and finding de-duplication.

### OmegaEternal — recovery without duplicate payment
- **States.** `Prepared → Dispatching → Transmitted | Rejected | PendingReconciliation →
  Reconciled`, plus `Blocked`, which can be retried through the gate. Transitions are
  compare-and-swap on `version`. The idempotency key `omega777:{TRN}` is stable across
  attempts.
- **Ambiguous outcomes.**
  - A restart that finds `Dispatching`, or a transport exception, leads to
    `PendingReconciliation`, and the instruction is never resent blindly.
  - Resolution comes only from an authenticated status enquiry (accepted, rejected or
    not-received) or from authenticated RTN evidence.
  - A rail whose contract guarantees de-duplication on the key (`SafeReplay`) may be
    retried through the gate.
- **ULL posting.** At most one per instruction, linked TRN → bank reference → ULL
  record.
- **Acceptance.** `OmegaEternalRecoveryTests` covers:
  - Interrupt after bank acceptance, restart, delayed RTN delivered twice: exactly 1
    transmission, 1 posting and a full trace.
  - Evidence unavailable: the instruction stays pending and visible.
  - A status enquiry resolves the instruction without retransmission.
  - Mismatched, unauthenticated or unmatched evidence is not applied.

### OmegaFinal — evidence-backed customer status
- **Statuses.** `AwaitingBankEvidence`, `Delivered`, `AcceptedByBank`, `Posted`,
  `AvailableToSpend`, `Rejected`, `Returned`, `UnderReview`.
- **Evidence required per status:**

  | Status | Required evidence |
  |---|---|
  | Delivered | A transport acknowledgement type under the bank/rail contract. |
  | AcceptedByBank | A bank-originated acceptance type. |
  | Posted | A bank-originated posting type under the contract, authenticated, correlated to the TRN/UETR, for the beneficiary account, amount and currency. |
  | AvailableToSpend | A bank-originated availability type under the contract for the account, with available amount ≥ payment amount after holds. |

- **Never sufficient.** A balance snapshot or a generic acknowledgement never establishes
  posting. If the contract has no availability types, the highest evidenced status is
  retained.
- **Evaluation.** Evidence is evaluated as a set, so duplicates and out-of-order
  delivery cannot move the status. Mismatched account, amount or transaction evidence is
  refused with a disposition.
- **Reversals and corrections.** A reversal moves the status to `Returned`. A bank
  correction supersedes the evidence it names. An authenticated rejection together with
  acceptance or posting evidence, and no reversal, gives `UnderReview`.
- **Internal records.** ULL anchors, oracle broadcasts, connector-ledger entries and PCF
  events keep their source reference and never upgrade the status.
- **Customer text for "bank posting confirmed, funds availability unverified":**
  *"Posted to the beneficiary account. The bank has not yet confirmed the funds are
  available to spend."* `PostingConfirmed=true`, `AvailabilityConfirmed=false`.
- **Acceptance.** `Common.Fabric.Tests:CustomerPaymentStatusProjectionTests`.

## 4. Compatibility and migration

- `migrations-sql/omega777-execution-controls.sql` creates schema `omega777` and tables
  only. It inserts no data, infers no mandate and records no bank confirmation for
  existing payments.
- Historical payments with no evidence project to `AwaitingBankEvidence`. Their legacy
  status string is surfaced only as `LegacyStatusUnverified`.
- In-flight FNB, Capitec and Standard Bank instructions keep their existing reservation
  idempotency (`*-iso20022:{UETR}`). A resubmission of an instruction the journal already
  holds is not retransmitted.
- A transport exception after the bank call now **keeps** the funds reservation and
  marks the instruction `PendingReconciliation`. Previously the reservation was released
  while the bank outcome was unknown.
- **FNB, Capitec and Standard Bank.** `*Iso20022InitiationResult.Transmitted` is
  tri-state on all three connectors. Only an explicit `false` (failure before the
  POST, so provably not sent) is a rejection that releases the reservation. `null`
  (the POST or reply read threw) and `true` without success (non-2xx, or a missing
  payment id) hold the reservation pending reconciliation.
  `FnbIso20022ReservationTests` and `H2HTransmissionOutcomeTests` pin these cases;
  they replace the earlier FNB test that released the reservation on an unknown
  outcome.

## 5. Fail-closed defaults and deployment prerequisites

`AddOmega777ExecutionControls` blocks every transmission until all of the following are
provisioned. This is intended: the FNB, Capitec and Standard Bank initiation endpoints
return `Omega777 blocked transmission: …` until then.

1. **Running release digest and environment.** Set `Omega777:ReleaseDigest` /
   `KORENET_RELEASE_DIGEST` and `Omega777:Environment` / `KORENET_ENVIRONMENT` from
   deployment metadata.
2. **Release trust.** Register `ReleaseAuthorityTrust` with owner and independent-approver
   verifiers. Key material comes from Key Vault or HSM; the default trust is empty.
3. **Mandate source.** Provide an `IInstitutionMandateSource` with explicit route, rail,
   currency and limit scope (default `NoMandateSource`). Authenticated principals must
   carry `korenet_institution_id`.
4. **Durable stores.** Apply `omega777-execution-controls.sql`, then set
   `Omega777:SqlStores=true` (or `OMEGA777_SQL_STORES=true`). The API then uses the
   host's validated Azure SQL connection for all six tables: journal, mandate usage and
   reservations, release decisions, route activations and findings. Every replica
   shares route state. Without the flag all stores are in-memory per process; that
   still fails closed, but each replica must be activated separately and recovery does
   not survive a restart.
5. **Integration adapters.**
   - **Status enquiry (done).** `H2HBankStatusEnquiry` polls FNB, Capitec and Standard
     Bank status (pain.002/pacs.002) over their authenticated APIs. `RJCT` means
     rejected; any acceptance code means the bank holds the instruction; no status is
     "unavailable" and never "not received".
   - **Recovery worker (done).** `Omega777RecoveryWorker` runs `RecoverAsync` every
     `Omega777:RecoveryIntervalSeconds` (default 300).
   - **Still needed:**
     - A production `IUllPostingSink`.
     - Feeding inbound bank acknowledgements into `RtnEvidenceIngestor`. Today
       acknowledgements update only the connector ack stores; the journal is updated
       by recovery.
     - Route observations (TLS/host-key pins, mandate registry) feeding
       `RouteAssuranceMonitor`.
     - Bank/rail evidence contracts and wiring of `CustomerPaymentStatusProjection`
       into the API, portal and notification surfaces.
6. **Mandate signers.** Mandates requiring more than one signer need a verified
   co-signature path, for example completed Ledger.Core signing sessions. The API
   currently supplies only the authenticated subject.

## 6. Verification levels

| Capability | Repository implementation | Controlled-test verification | Production verification |
|---|---|---|---|
| OmegaSupreme | Yes | `OmegaSupremeReleaseAuthorityTests` | Not performed |
| OmegaSovereign | Yes (gate + API boundary) | `OmegaSovereignMandateTests`, `FnbIso20022DispatchIntegrityTests`, `Omega777RegistrationTests` | Not performed; no mandate source provisioned |
| OmegaAssurance | Yes | `OmegaAssuranceRouteMonitorTests` | Not performed; no live observation feed |
| OmegaEternal | Yes (in-memory + SQL stores; status-poll recovery worker in the API) | `OmegaEternalRecoveryTests`, `H2HTransmissionOutcomeTests`, `Omega777RecoveryTests`; SQL stores and migration verified on SQL Server LocalDB (see below) | Not performed |

**SQL verification (LocalDB, 2026-12-13).** The migration was checked three ways:
a fresh apply, a repair of a partially applied schema, and an idempotent rerun. A
non-shipped harness then ran 17 checks, all passing:
- Journal CAS, including refusal of a stale version.
- 24 concurrent 30.00 reservations against a 100.00 limit: exactly 3 reserved.
- Idempotent re-reservation, release, and an amount exactly at the remaining limit.
- Decision immutability and a signed round-trip.
- Route activation, an end-to-end dispatch with replay suppression, and suspension
  visible to and enforced by a second replica.
- A finding cleared without deletion.

The run also found and fixed one defect: the filtered indexes need
`QUOTED_IDENTIFIER ON`, which the migration now sets.
| OmegaFinal | Yes (shared projection) | `CustomerPaymentStatusProjectionTests` | Not performed; not yet consumed by API/portal/notification surfaces |
