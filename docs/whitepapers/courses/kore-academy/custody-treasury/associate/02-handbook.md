# Kore Academy — Custody & Treasury — Associate (KN-A-CT) — Student Handbook

## 1. Abstract

This handbook introduces the sovereign custody and treasury plane for Associate
candidates. It explains how `KoreVault`, `KoreTreasury`, `PayLockX`, `Escrow`,
and `KoreSettlement` hold, classify, constrain, and release value without
allowing visibility to become unauthorised spendability. The Associate tier is
concerned with doctrinal precision: the candidate must understand what a vault
compartment is, what a lock does, why a quorum matters, and how treasury events
become reviewable evidence.

## 2. Sovereign Pillars

1. Custody exists to preserve bounded release, not just secure storage.
2. Liquidity classification is a control action, not a reporting afterthought.
3. Locks and escrow prevent premature movement of value.
4. Double anchoring protects treasury truth from silent alteration.
5. Treaty and jurisdiction boundaries are part of custody itself.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored a separate custody plane

The Kore Nation distinguishes between moving value and holding value because the
constitutional risks differ. Settlement may be transient, but custody is about
ongoing authority over who may extract, pledge, reserve, or segregate value and
on what evidence. A sovereign platform cannot leave these questions implicit.

### 3.2 Sovereign posture

The sovereign posture of the custody plane is evidence-first, quorum-aware, and
jurisdiction-bound. `KoreVault` defines the custodial envelope, `KoreTreasury`
classifies and plans liquidity, `PayLockX` serialises critical holds, `Escrow`
implements conditional release, and `KoreSettlement` helps reconcile when value
has lawfully completed its movement.

### 3.3 Failure modes the track guards against

The key failure modes are silent release, invisible encumbrance, rehypothecation
of segregated value, premature treasury sweep, misclassification of liquidity,
and the absence of double-anchored evidence after a release or denial. The
Associate is expected to recognise these failure types before being trusted with
higher-order operations.

## 4. Module Deep-Dive

### 4.1 KoreVault

#### 4.1.1 Purpose & charter

`KoreVault` is the sovereign custody module. Its charter is to preserve named
custodial balances inside treaty- and jurisdiction-bound envelopes and to expose
release only through signed, witnessed, and reviewable discipline.

#### 4.1.2 Subsystems and named components

1. `VaultCompartment`
2. `ApoStateMachine`
3. `ExtractionQuorum`
4. `CustodyAttestation`
5. `DoubleAnchorReceipt`
6. `SettlementFingerprint`

#### 4.1.3 Data model and retention

Core custody fields include compartment identifier, jurisdiction code, asset
class, balance visibility, APO state, encumbrance flags, quorum status,
attestation reference, chain anchor reference, and retention classification.
Terminal release and denial records are retained for seven years minimum; treaty-
bound compartments may have longer retention obligations.

#### 4.1.4 Public interfaces

The custodial plane exposes compartment review, release request submission,
quorum confirmation, attestation upload, and evidence export surfaces. Associate
candidates are taught to read these interfaces and the resulting evidence, not
to alter production controls.

#### 4.1.5 State machines

For KoreVault the canonical state machine is always the four-state APO ladder
published in `RailSync.Module/Services/UniversalVisibilityService.cs`:
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`. Where custody action intersects
Sentinel escalation or value freeze, candidates must still read the actual
`TransactionState` and `SentinelState` enums correctly, including
`FROZEN = 12` and the absence of any `LEGAL_HOLD` enum.

#### 4.1.6 Security posture

Security risks include unauthorised extraction, invisible encumbrance changes,
quorum spoofing, missing evidence, and unauthorized asset reuse. Controls rely
on signed events, bounded compartments, double anchoring, and denial on any
evidence gap.

#### 4.1.7 Operational posture

Operationally, custodial teams monitor compartment drift, attestation freshness,
quorum completion, and release backlogs. A release backlog may be inconvenient,
but a release without evidence is unconstitutional.

### 4.2 KoreTreasury

#### 4.2.1 Purpose & charter

`KoreTreasury` governs sovereign liquidity posture. Its charter is to classify,
plan, sweep, and stress-test liquidity without compromising custody boundaries.

#### 4.2.2 Subsystems and named components

1. `LiquidityTierLadder`
2. `RiskWeightedPosture`
3. `TreasurySweepJob`
4. `CorridorBalancer`
5. `LiquidityStressKit`
6. `NCDInstrument`

#### 4.2.3 Data model and retention

Core treasury fields include liquidity tier, duration bucket, corridor exposure,
risk weight, encumbrance status, sweep target, stress result, and instrument
metadata such as maturity and coupon. Treasury planning artefacts are retained
as planning evidence; executed treasury events must be preserved as part of the
operational audit trail.

#### 4.2.4 Public interfaces

The treasury plane exposes liquidity posture views, sweep planning surfaces,
instrument review records, and stress summaries. Associates must be able to read
the meaning of these outputs and connect them to custody doctrine.

#### 4.2.5 State machines

Treasury action must never invent a private spendability ladder. Any liquidity
becoming releasable must still align with APO and with the custody envelope that
holds it. Treasury planning may recommend movement; it does not create lawful
extraction authority.

#### 4.2.6 Security posture

Risks include misclassification, over-sweeping, hidden concentration, stale
attestation assumptions, and pressure to treat available planning capacity as
actual custodial release power.

#### 4.2.7 Operational posture

Teams review posture daily, run `LiquidityStressKit` nightly, and compare sweep
plans to corridor and treaty constraints before any execution is proposed.

### 4.3 PayLockX

#### 4.3.1 Purpose & charter

`PayLockX` is the sovereign hold-and-locking primitive. It exists so that
concurrent requests cannot dissolve serial discipline around value movement or
release.

#### 4.3.2 Subsystems and named components

1. `PayLockX Lock`
2. lock owner record
3. lock expiry metadata
4. release gate
5. contention trace
6. hold witness log

#### 4.3.3 Data model and retention

Important fields include lock identifier, lock owner, protected compartment,
contention count, expiry, release reason, and witness record. Contention traces
are retained because they reveal attempted concurrency abuse.

#### 4.3.4 Public interfaces

Lock acquisition, lock inspection, and lock release views show whether a custody
event is serialised properly.

#### 4.3.5 State machines

Locking states must remain explicit and reviewable. A missing or ambiguous lock
state is a denial or pause condition, not an invitation to continue manually.

#### 4.3.6 Security posture

Threats include race conditions, lock bypass, hidden expiry extension, and
operator attempts to force release while contention remains unresolved.

#### 4.3.7 Operational posture

Operators monitor stale locks, repeated contention, and unexpected manual
interventions. Locks are sovereign brakes, not nuisances.

### 4.4 Escrow

#### 4.4.1 Purpose & charter

`Escrow` provides conditional custodial release. It exists so that value is
held, witnessed, and released only when signed conditions are satisfied.

#### 4.4.2 Subsystems and named components

1. `EscrowContract`
2. release conditions set
3. beneficiary binding
4. failure branch record
5. timeout rule
6. release witness trace

#### 4.4.3 Data model and retention

An escrow dossier includes contract ID, counterparties, conditions, deadlines,
release path, denial notes, and witness artefacts. These are retained as part of
the contract and post-release evidence file.

#### 4.4.4 Public interfaces

Candidates read escrow-condition views, release status, and evidence export.

#### 4.4.5 State machines

Escrow can transition only through condition satisfaction, timeout, denial, or
cancelled-by-doctrine pathways. It does not bypass compartment or quorum rules.

#### 4.4.6 Security posture

Primary threats are premature release, silent contract amendment, missing
counterparty binding, and condition spoofing.

#### 4.4.7 Operational posture

Operations staff review ageing escrow, expiring conditions, and release queues.

### 4.5 KoreSettlement

#### 4.5.1 Purpose & charter

`KoreSettlement` reconciles completed settlement events with the custody plane.

#### 4.5.2 Subsystems and named components

1. settlement event log
2. `SettlementFingerprint`
3. reconciliation note
4. corridor reference
5. release completion marker
6. evidence export link

#### 4.5.3 Data model and retention

Key fields include settlement reference, corridor, beneficiary, amount,
fingerprint, timestamp, and final evidence pointer.

#### 4.5.4 Public interfaces

Associates use settlement review and reconciliation views.

#### 4.5.5 State machines

Settlement finality does not nullify custody evidence duties. The candidate must
understand that settlement completion and lawful evidence closure are linked but
not identical.

#### 4.5.6 Security posture

Threats include silent mismatch between settlement and custody state, and false
closure without fingerprint reconciliation.

#### 4.5.7 Operational posture

Operations staff compare settlement completion to vault and chain evidence before
declaring an event truly closed.

## 5. Cross-Module Flows

### 5.1 Locked custody release flow

| Step | Module | Action | Failure mode |
|---|---|---|---|
| 1 | KoreVault | Identify `VaultCompartment` and current APO state | Wrong compartment chosen |
| 2 | PayLockX | Acquire `PayLockX Lock` | Contention unresolved |
| 3 | Escrow | Check `EscrowContract` conditions | Condition missing or expired |
| 4 | KoreVault | Confirm `ExtractionQuorum` where required | Quorum incomplete |
| 5 | KoreChain | Record `DoubleAnchorReceipt` | Anchor missing |

### 5.2 Treasury sweep with custody safeguards

| Step | Module | Action | Failure mode |
|---|---|---|---|
| 1 | KoreTreasury | Read `LiquidityTierLadder` and posture | Misclassification |
| 2 | CorridorBalancer | Propose sweep path | Corridor constraint ignored |
| 3 | KoreVault | Check compartment eligibility | Encumbrance overlooked |
| 4 | PayLockX | Serialise movement | Lock bypass |
| 5 | KoreSettlement | Reconcile final event | Settlement fingerprint mismatch |

### 5.3 Instrument maturity and release review

| Step | Module | Action | Expected evidence |
|---|---|---|---|
| 1 | KoreTreasury | Review matured `NCDInstrument` | Instrument dossier |
| 2 | KoreVault | Check compartment availability | APO state evidence |
| 3 | Escrow | Confirm no conditional hold remains | Release or denial note |
| 4 | KoreChain | Inspect double anchor | Proof reference |
| 5 | Faculty archive | Preserve event pack | Retention pointer |

## 6. Regulatory & Standards Anchors

1. Basel III HQLA doctrine informs sovereign liquidity classification, but Kore
   doctrine adds custody evidence and compartment constraints rather than relying
   on classification alone.
2. ISO 20022 `camt.*` standards shape treasury and cash-management evidence, but
   Kore requires those messages to live inside a wider signed evidence envelope.
3. EMIR and Dodd-Frank custody and reporting rules inform segregated holdings and
   reporting expectations, interpreted through treaty-bound compartments.
4. MiFID II safeguarding doctrine reinforces the separation of client assets and
   institutional discipline, which Kore encodes in custodial envelopes and
   release controls.
5. UCC Article 9 offers secured-transactions logic that informs escrow doctrine,
   but Kore imposes stronger chain-anchored evidence and quorum obligations.

## 7. Concept Catalogue

`VaultCompartment` is the jurisdiction-bound envelope for custodial balances.
`PayLockX Lock` is the threading-aware hold preventing concurrent misuse.
`NCDInstrument` is a treasury funding instrument with maturity and coupon facts.
`LiquidityTierLadder` is the classification ladder used before sweep or release.
`DoubleAnchorReceipt` is the dual evidence unit combining vault write and chain
anchor. `ExtractionQuorum` is the multi-party release requirement. `CustodyAttestation`
is the periodic witnessed snapshot of custody state. `RehypothecationGuard`
blocks unauthorised reuse of held value.

## 8. Worked Exemplars

### 8.1 Visible but not releasable

Scenario: a balance appears in the relevant `VaultCompartment`, but APO remains
at `VISIBLE` and quorum is not complete. Expected outcome: denial of release.

### 8.2 Escrow condition failed

Scenario: a candidate reviews an `EscrowContract` where one counterparty proof is
missing. Expected outcome: pause or denial, not manual override.

### 8.3 Treasury sweep blocked by classification

Scenario: `CorridorBalancer` proposes a move, but liquidity is not in the
required tier. Expected outcome: sweep denied until posture changes.

### 8.4 Double anchor incomplete

Scenario: vault evidence exists but chain proof is absent. Expected outcome:
event remains incomplete and cannot be treated as fully closed.

### 8.5 Rehypothecation attempt prevented

Scenario: pledged value is mistakenly proposed for another use. Expected outcome:
`RehypothecationGuard` blocks the reuse and the incident is logged.

## 9. Common Pitfalls & Corrective Doctrine

1. Confusing visible custody with releasable custody.
2. Treating a lock as advisory instead of binding.
3. Assuming a sweep plan creates release authority.
4. Ignoring treaty or jurisdiction labels on compartments.
5. Accepting one side of a double anchor as enough.
6. Forgetting escrow timeout or condition failure branches.
7. Treating classification as a reporting-only step.
8. Overlooking attestation freshness.
9. Ignoring rehypothecation warnings.
10. Closing events without settlement fingerprint reconciliation.

Corrective doctrine in each case is the same pattern: pause movement, recover the
missing evidence, re-evaluate authority, and preserve the denial or hold record.

## 10. Exam Preparation Map

Topic 1 and Topic 2 map directly to LO-CT-A-01, LO-CT-A-02, and LO-CT-A-14.
Topic 3 and Topic 7 map to LO-CT-A-03, LO-CT-A-04, and LO-CT-A-07. Topic 4, 5,
and 8 support LO-CT-A-05, LO-CT-A-06, LO-CT-A-10, and LO-CT-A-13. Topic 6 maps
to LO-CT-A-08, LO-CT-A-12, and LO-CT-A-15.

## 11. Reading List

1. Custody & Treasury Associate syllabus.
2. KoreVault doctrine pack.
3. KoreTreasury doctrine pack.
4. PayLockX locking note.
5. Escrow doctrine note.
6. KoreSettlement reconciliation note.
7. Basel III HQLA materials.
8. ISO 20022 `camt.*` guidance.
9. EMIR custody materials.
10. Dodd-Frank reporting materials.
11. MiFID II safeguarding guidance.
12. UCC Article 9 reference note.
13. Bond of Honour operating code.
14. Double-anchoring operations note.
15. Settlement fingerprint review memo.

## 12. Closing Statement

Custody and treasury discipline begin with one constitutional truth: the Kore
Nation does not release value because it is visible, but only because the full
evidence of lawful release is present.