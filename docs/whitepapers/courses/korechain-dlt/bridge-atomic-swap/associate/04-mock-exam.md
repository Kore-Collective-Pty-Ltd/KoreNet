# KoreChain-DLT — Bridge & Atomic Swap — Associate (KN-A-DLT-BAS) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal
of the written assessment component of the Associate credential.
It is authored from the production codebase and sovereign
operating doctrine of the Kore Nation. The mock carries the same
structural weight as the live sitting: four sections (A, B, C,
D), 200 marks, three hours, closed-book. Candidates sit the
mock under invigilated conditions in the final week of the
programme; the mark contributes to formative feedback, not to
the credential.

The live written examination is set and marked by the Board of
Examiners (DLT chamber). The mock is set by the Academy and
calibrated against the live standard. Candidates who pass the
mock are on track for the live sitting; candidates who fail are
directed to handbook re-reading and additional lab repetition
before the live sitting.

## 2. Sovereign Pillars

1. **Closed-book discipline.**
2. **Sovereign prose.** Third-person, formal, British English.
3. **Named subsystems.** Every answer cites concrete components.
4. **Enum fidelity.** All enum references are canonical.
5. **Regulatory anchoring.** Every answer touches a regulatory
   anchor where relevant.
6. **Doctrinal alignment.** Sovereign pillars are cited.
7. **Bond of Honour.** The sitting is under Bond.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.
- Individual sitting.
- Invigilator present.
- No electronic devices except the Academy-issued workstation
  in review mode.
- Handwritten answers on Academy-issued sheets; typed answers
  on Academy-issued workstation only.
- Candidate identifies themselves to the invigilator with
  KoreID persona certificate.

### 3.2 Allowed material

- Academy-issued pen.
- Academy-issued reference card (syllabus §15 Appendix D
  glossary quick card).
- Water.

### 3.3 Mark allocation

| Section | Weight | Marks |
|---------|-------:|------:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.4 Thresholds

- Pass: 120 of 200 (60%).
- Distinction: 160 of 200 (80%).
- Section B gate: 35 of 70 (50%) minimum regardless of
  aggregate.
- Mandatory outcomes across instruments.

### 3.5 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

Candidates who complete early may review but may not leave the
sitting early.

## 4. Section A — Short-Answer Questions (60 marks)

Thirty short-answer questions; each carries 2 marks. Answers are
3–6 sentences; model answers cite concrete subsystems, enums,
or regulatory anchors.

### A.01 — What are the four phases of the atomic swap lifecycle?

*Model answer.* The four phases are propose (via
`SwapProposalService`), fund (via `BridgeFunder`), claim (via
`ClaimWitness` with preimage reveal), and refund (via
`RefundConductor` on expiry or counterparty failure). The
lifecycle is recorded on the `SwapState` enum with values
`PROPOSED (0), FUNDED (1), CLAIMED (2), REFUNDED (3),
CANCELLED (4), STUCK (5)`. The sovereign posture is that every
swap traverses a deterministic state machine.

### A.02 — Define HTLC.

*Model answer.* An HTLC is a Hashed Time-Locked Contract: a
cross-ledger contract gated by (a) knowledge of a preimage
whose SHA-256 digest is the hash lock and (b) the claim being
made within the sovereign time-bound. Expiry without claim
triggers refund. The Kore Nation's HTLC discipline binds the
preimage to the sovereign claimant and the time-bound to the
`HtlcTimekeeper`.

### A.03 — What is the default quorum for `BridgeCustodyKey`?

*Model answer.* The default quorum is 3-of-5 custodians. The
key family is HSM-bound (Azure Key Vault) and registered in the
`KeyFamilyRegistry`. Attempts below quorum are refused at the
HSM boundary.

### A.04 — What is a `WitnessCommittee`?

*Model answer.* The `WitnessCommittee` is the sovereign
validator set attesting to dual-chain events. Witnesses attest;
they do not sign swap transactions or author dossiers.
Committees rotate quarterly.

### A.05 — What is `ClaimProofWindow`?

*Model answer.* `ClaimProofWindow` is the fixed window from
funding confirmation within which claim proofs must be
presented. A claim outside the window is rejected; the swap
proceeds to refund.

### A.06 — What is `ReentrancyGuard`?

*Model answer.* The state-lock discipline preventing re-entrant
invocation of claim or refund paths at a given swap row.
Re-entrant attempts are denied with `reason=reentrancy` and
Sentinel opens `CASE_ELEVATED`.

### A.07 — What is `SovereignIntervention`?

*Model answer.* The quorum-gated primitive rescuing stuck
swaps. Requires 3-of-5 Board of Reliability quorum, a
witness-committee countersignature, and a contemporaneous
written narrative. Invocation is anchored on KoreChain.

### A.08 — What does `BridgeInventory` represent?

*Model answer.* The live per-asset-class, per-corridor
inventory ledger held by the Kore Nation bridge. Updated on
every swap phase; reconciled against vault compartments every
15 minutes.

### A.09 — Define `PartialFillBuffer`.

*Model answer.* The transient buffer holding partially-filled
swaps. Partial fills do not touch inventory; they are buffered
until the full swap completes. The discipline prevents
partial-swap exploits.

### A.10 — What does `FeeRouter` do?

*Model answer.* The `FeeRouter` partitions fees across Kore
Nation, corridor, and operator accounts. Default partition is
60/30/10; the partition is set by the corridor manifest and is
ratified by the Board.

### A.11 — Define `BridgeAttestation`.

*Model answer.* A periodic cryptographic attestation of bridge
state (inventory and state digests, witness signatures).
Default cadence 15 minutes; anchored on KoreChain.

### A.12 — What is a `CorridorWhitelist`?

*Model answer.* The ratified whitelist of permitted bridge
corridors per counterparty. Ratified by the Corridor Chamber;
anchored on KoreChain; retired by Board minute.

### A.13 — Define `SwapRefundPath`.

*Model answer.* The deterministic refund sequence invoked on
expiry or counterparty failure. Executed by the
`RefundConductor`; releases compartment encumbrance; no fee is
posted.

### A.14 — What is a `BridgeIncidentDossier`?

*Model answer.* The canonical contemporaneous dossier
recording a bridge incident and its resolution. Authored by the
Reliability chamber, anchored on KoreChain, retained seven
years.

### A.15 — Which regulation governs VASP-to-VASP travel rule?

*Model answer.* FATF Recommendation 16 (VASPs). The sovereign
interpretation requires a complete originator and beneficiary
attribution chain on every swap, including Kore Nation
operator persona and counterparty VASP certificate.

### A.16 — Which regulation governs EU CASPs?

*Model answer.* MiCAR (Markets in Crypto-Assets Regulation,
Regulation (EU) 2023/1114). CASPs are subject to risk-management,
governance, disclosure, and market-integrity obligations; the
Kore Nation's discipline exceeds the MiCAR floor.

### A.17 — Which MAS notice governs DPT gateways?

*Model answer.* MAS Notice PS-N02. It governs Digital Payment
Tokens and DPT-gateway operations. The Kore Nation binds
PS-N02 to corridors touching Singapore counterparties.

### A.18 — What is JMLSG guidance?

*Model answer.* The UK Joint Money Laundering Steering Group
guidance; the cryptoasset section governs UK counterparty
onboarding; the Kore Nation's onboarding discipline exceeds
the JMLSG floor.

### A.19 — Name the `SwapState` enum values in order.

*Model answer.* `PROPOSED (0), FUNDED (1), CLAIMED (2),
REFUNDED (3), CANCELLED (4), STUCK (5)`.

### A.20 — Name the APO pipeline states.

*Model answer.* `VISIBLE (0), DEPENDABLE (1), AVAILABLE (2),
SPENDABLE (3)`. In the bridge context, inventory at
`DEPENDABLE (1)` is encumbered against an in-flight swap;
inventory at `AVAILABLE (2)` is free for funding.

### A.21 — What is the difference between `CorridorWhitelist` and `CorridorManifest`?

*Model answer.* The whitelist is the ratified governance
record; the manifest is the runtime configuration derived from
the whitelist. They are consistent but distinct records; the
whitelist is anchored on KoreChain.

### A.22 — What is the cadence of `BridgeAttestation`?

*Model answer.* Default 15 minutes.

### A.23 — What crypto primitive is used for the hash lock?

*Model answer.* SHA-256 (see RFC 6234). The preimage is a
sovereign secret held by the claimant; its digest is the hash
lock carried in the HTLC.

### A.24 — What crypto primitive is used for LICK?

*Model answer.* HMAC-SHA256 (see RFC 2104), with keys bound to
an HSM family under `KeyFamilyRegistry`.

### A.25 — What is UETR?

*Model answer.* The Unique End-to-End Transaction Reference; a
UUIDv4 (RFC 4122); 36 characters in reference form
(`xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`), 32 hex characters in
operational form. Bridge swaps carry UETRs for end-to-end
traceability.

### A.26 — Where does the preimage live before reveal?

*Model answer.* With the sovereign claimant. Not on the
bridge; not on any Kore Nation module. The bridge holds the
hash lock, not the preimage.

### A.27 — Name two services that must cosign a `SovereignIntervention`.

*Model answer.* The Board of Reliability (3-of-5 quorum) and
the `WitnessCommittee` (countersignature). The
`SovereignInterventionCoordinator` orchestrates the
invocation.

### A.28 — Who ratifies a `CorridorWhitelist`?

*Model answer.* The Corridor Chamber (Board of Reliability
representative, Compliance chamber representative, Treasury
chamber representative; 3-of-3 vote).

### A.29 — What happens to fees when a swap is refunded?

*Model answer.* No fee is posted. The `FeeRouter` does not
enact a partition for refunded swaps; the fee ledger carries
no row for the swap.

### A.30 — What is the retention period for bridge evidence artefacts?

*Model answer.* Seven years, under the sovereign data-governance
policy. KoreChain anchors are retained indefinitely on-chain.

## 5. Section B — Scenario Questions (70 marks)

Ten scenarios; each carries 7 marks. Each scenario is 150–300
words; candidates answer three to five sub-questions with full
model answers.

### B.01 — Clean swap

An institutional originator submits a swap of ZAR 10,000,000
for USDC 500,000 via corridor
`corridor:sandbox:ka-dlt-bas-a`. The proposal admits. The
`BridgeFunder` funds leg A. The `WitnessCommittee` attests.
The counterparty funds leg B. The preimage is revealed; the
`ClaimWitness` verifies it; the swap completes.

1. Name the enum state at each phase transition.
2. Name the subsystem responsible for each phase.
3. Identify the fee partition and explain how it is set.
4. Identify the evidence anchors.

*Model answer.* (1) `PROPOSED (0) → FUNDED (1) → CLAIMED (2)`.
(2) `SwapProposalService`, `BridgeFunder`, `ClaimWitness`, with
`FeeRouter` posting fees. (3) 60/30/10 Kore Nation / corridor /
operator per the corridor manifest ratified by the Board. (4)
Evidence anchors: swap-evidence anchor on KoreChain; attestation
anchor at next cadence; fee ledger rows.

### B.02 — Expiry-triggered refund

A swap is proposed with a 30-minute expiry. The `BridgeFunder`
funds leg A at minute 2. The counterparty fails to fund leg B.
Expiry is reached at minute 30. The `HtlcTimekeeper` signals
expiry; the `RefundConductor` invokes refund.

1. Name the enum transitions.
2. Name the subsystems.
3. Explain what happens to compartment APO and inventory.
4. Explain what happens to fees.
5. Identify the Sentinel outcome.

*Model answer.* (1) `PROPOSED (0) → FUNDED (1) → REFUNDED (3)`.
(2) `HtlcTimekeeper`, `RefundConductor`, `VaultCompartmentLocker`.
(3) Compartment encumbrance is released; `ApoState` returns
from `DEPENDABLE (1)` to `AVAILABLE (2)`; `BridgeInventory`
delta is reversed. (4) No fee is posted. (5) Sentinel opens
`CASE_OPEN` for counterparty drift review.

### B.03 — Stuck swap and intervention

Both legs are funded; the beneficiary's chain suffers a
validator outage before preimage reveal. The swap is marked
`STUCK`. The Board convenes 3-of-5 quorum; witnesses
countersign. `SovereignIntervention` is invoked.

1. Narrate the enum transitions.
2. Identify the sovereign gates.
3. Explain the anchor pattern on KoreChain.
4. Explain the dossier authoring cadence.

*Model answer.* (1) `PROPOSED → FUNDED → STUCK → CLAIMED or REFUNDED`
depending on sovereign decision. (2) Quorum of 3-of-5 Reliability
Board; witness countersignature; contemporaneous narrative. (3)
Anchors: swap-evidence, intervention, dossier; all on KoreChain.
(4) Dossier is authored contemporaneously with the intervention;
retrospective authoring is a Bond breach.

### B.04 — Reentrancy attack blocked

A hostile counterparty invokes a second claim call during the
claim state transition.

1. Name the defending subsystem.
2. Name the denial reason.
3. Explain the Sentinel outcome.
4. Explain the post-incident consequences.

*Model answer.* (1) `ReentrancyGuard`. (2)
`reason=reentrancy`. (3) Sentinel opens `CASE_ELEVATED`
automatically. (4) The hostile counterparty persona is
recorded; the Corridor Chamber may retire the counterparty
from the whitelist.

### B.05 — Partial-fill exploit blocked

A counterparty submits a partial funding of leg B and attempts
to claim as if leg B is fully funded.

1. Name the defending subsystem.
2. Name the denial reason.
3. Explain what happens to inventory.
4. Name the outcome if expiry is reached without full funding.

*Model answer.* (1) `PartialFillBuffer` and `ClaimWitness`. (2)
`reason=leg_b_partial`. (3) Inventory is not updated; the
partial fill lives in the buffer. (4) On expiry, the
`RefundConductor` invokes refund; the partial fill in the
buffer is returned to the counterparty.

### B.06 — Witness rotation mid-swap

A witness committee rotates while a swap is in flight.

1. Explain which committee attests to the in-flight swap.
2. Explain how the rotation is anchored.
3. Identify the sovereign calendar for witness rotation.

*Model answer.* The committee version captured at proposal
admission attests to the in-flight swap; the new committee
attests to subsequent swaps. The rotation is anchored on
KoreChain; the sovereign calendar schedules rotations for 07:00
UTC first Wednesday of the quarter, 60-minute window.

### B.07 — Custody key rotation under load

A custody key family rotates while a swap is in flight.

1. Explain the grace window.
2. Identify the subsystem that rotates.
3. Explain how the HSM handles the grace window.

*Model answer.* The grace window is 30 minutes during which
both old and new key families are valid for signing.
`BridgeKeyRotator` performs the rotation; the HSM holds both
families during the grace window and retires the old family
thereafter.

### B.08 — Corridor whitelist supersession

A ratified whitelist is superseded by a new ratification.

1. Explain what happens to in-flight swaps.
2. Explain the manifest propagation.
3. Identify the Corridor Chamber's role.

*Model answer.* In-flight swaps complete under the manifest
version captured at proposal admission. The new manifest takes
effect at the next hot-reload (within 60 seconds). The
Corridor Chamber ratifies the new whitelist (3-of-3 vote);
the old whitelist is retired; the new is anchored on
KoreChain.

### B.09 — Cross-jurisdictional regulatory conflict

A corridor admits a swap where the originator's jurisdiction
is the EU (MiCAR) and the beneficiary's is Singapore
(MAS PS-N02).

1. Explain the sovereign posture.
2. Identify the rules applied.
3. Identify the chamber that reviews.

*Model answer.* The sovereign posture is that the stricter rule
applies. Both MiCAR and MAS PS-N02 obligations are enforced;
originator and beneficiary attribution per FATF Rec 16 is
common. The Compliance chamber reviews; the Corridor Chamber
has already ratified the corridor.

### B.10 — Counterparty certificate expiry

A VASP certificate expires mid-swap.

1. Explain the sovereign posture.
2. Identify the Sentinel response.
3. Explain the resolution path.

*Model answer.* The swap is paused at its current phase;
Sentinel opens `CASE_ELEVATED`; the Corridor Chamber ratifies
a renewal certificate; the swap resumes under the renewed
certificate. If renewal is refused, the swap proceeds to
refund at expiry.

## 6. Section C — Artefact Inspection (30 marks)

Six questions; each carries 5 marks. Each presents a
real-shaped envelope or record fragment; the candidate
identifies errors, missing fields, or anti-patterns.

### C.01 — SwapProposal with missing hash lock

```json
{
  "type": "bridge.swap.propose",
  "proposal_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "corridor": "corridor:sandbox:ka-dlt-bas-a",
  "leg_a": {"ledger": "kn-fiat", "currency": "ZAR", "amount_minor": 100000},
  "leg_b": {"ledger": "external", "asset_class": "USDC", "amount_minor": 5000},
  "expiry": "2026-01-01T10:00:00Z"
}
```

*Model answer.* Missing: `hash_lock`, `proposer_persona`.
The envelope is not a valid HTLC without a hash lock;
`SwapProposalService` rejects with
`reason=hash_lock_missing`. Without `proposer_persona`, the
LICK binding cannot be verified.

### C.02 — SwapProposal with past expiry

```json
{
  "type": "bridge.swap.propose",
  "proposal_id": "b2c3d4e5-...-cdef",
  "corridor": "corridor:sandbox:ka-dlt-bas-a",
  "leg_a": {"...": "..."},
  "leg_b": {"...": "..."},
  "hash_lock": "0x....",
  "expiry": "2020-01-01T10:00:00Z"
}
```

*Model answer.* Expiry in the past. `SwapProposalService`
rejects with `reason=expiry_outside_tolerance`.

### C.03 — Claim envelope with missing preimage

```json
{
  "type": "bridge.swap.claim",
  "swap_id": "a1b2c3d4-...-cdef",
  "claimant_persona": "persona:..."
}
```

*Model answer.* Missing `preimage`. `ClaimWitness` refuses.

### C.04 — Intervention envelope with single-signer quorum

```json
{
  "type": "bridge.intervention.invoke",
  "swap_id": "...",
  "quorum": ["persona:kn:board:reliability:01"],
  "witness_committee": [],
  "narrative": "Rescue swap."
}
```

*Model answer.* Quorum is below the 3-of-5 required. Witness
committee is empty. Narrative is cursory. The
`SovereignInterventionCoordinator` refuses.

### C.05 — BridgeAttestation with stale timestamp

```json
{
  "type": "bridge.attestation.publish",
  "attestation_id": "...",
  "as_of": "2025-12-31T09:00:00Z",
  "inventory_digest": "...",
  "state_digest": "...",
  "witness_set": ["persona:..."]
}
```

*Model answer.* Stale (24 hours old); witness set is below
quorum (3 required). `BridgeAttestation` emitter rejects.

### C.06 — Fee ledger row with negative partition

```json
{
  "type": "bridge.fee.posted",
  "swap_id": "...",
  "kn_share_minor": -100,
  "corridor_share_minor": 200,
  "operator_share_minor": 100,
  "currency": "ZAR"
}
```

*Model answer.* Negative partition is invalid; `FeeRouter`
rejects. All partitions must be non-negative and sum to the
total fee per the corridor manifest.

## 7. Section D — Doctrinal Essay (40 marks)

Three essay prompts; candidates answer two; each essay carries
20 marks. Answers are 600–900 words; essays are marked on
doctrinal grounding, named-subsystem discipline, regulatory
anchoring, and prose.

### D.01 — Argue: HTLCs are sovereign instruments

Argue that HTLCs are sovereign instruments, not merely
technical primitives. Cite the Kore Nation's sovereign
posture, the `HtlcTimekeeper`, the `WitnessCommittee`, and the
regulatory context.

*Model paragraph outline.*

1. Introduction — sovereign posture.
2. HTLC construction and sovereign time-bound.
3. Witness-committee attestation as sovereign evidence.
4. Regulatory anchoring (FATF Rec 16, MiCAR).
5. Sovereign intervention as the exceptional path.
6. Conclusion — sovereign instrument.

### D.02 — Argue: threshold custody is a Bond discipline

Argue that threshold-signed custody is as much a Bond
discipline as a cryptographic one. Cite `BridgeCustodyKey`,
the HSM binding, the quorum, and the Honour Ledger.

*Model paragraph outline.*

1. Introduction — Bond posture.
2. Threshold cryptography and the HSM.
3. Quorum and the sovereign persona.
4. Honour Ledger and Bond Court.
5. Doctrinal conclusion.

### D.03 — Argue: sovereign intervention is the sovereign's burden

Argue that `SovereignIntervention` is a sovereign burden, not a
convenience. Cite the quorum, the witness countersignature, the
dossier, and the sovereign calendar.

*Model paragraph outline.*

1. Introduction — sovereign burden.
2. Quorum and Board of Reliability.
3. Witness countersignature.
4. Contemporaneous dossier authoring.
5. KoreChain anchor.
6. Post-incident review.
7. Conclusion — sovereign burden.

## 8. Marking Matrix

| Section | Dimension | Weight |
|---------|-----------|-------:|
| A | Accuracy of subsystem and enum citation | 100% |
| B | Named subsystem | 25% |
| B | Enum transition accuracy | 25% |
| B | Evidence identification | 20% |
| B | Regulatory anchoring | 15% |
| B | Prose discipline | 15% |
| C | Error identification | 60% |
| C | Corrective doctrine | 40% |
| D | Doctrinal grounding | 40% |
| D | Named-subsystem discipline | 25% |
| D | Regulatory anchoring | 15% |
| D | Prose discipline | 20% |

## 9. Appeals Doctrine

Candidates may appeal a mark within 14 days of the result. The
appeal is heard by the Board of Examiners (DLT chamber) in a
panel of three. The panel re-marks the script independently and
either upholds, raises, or lowers the mark. The sovereign
posture is that the panel's mark stands; further appeal is to
the Bond Court only on procedural grounds.

## 10. Closing Statement

The mock examination is the sovereign rehearsal of the live
sitting. Candidates who sit the mock honourably, receive
feedback, and correct their discipline are on track for the
live sitting. The sovereign standard is the live sitting; the
mock is calibration. The Bond of Honour binds both.

## 11. Appendix A — Additional reference questions (self-study)

Twenty additional reference short-answer questions for
self-study. Candidates may write answers and compare with
faculty office hours.

### A'.01 — What is `HtlcTimekeeper`?

Enforces sovereign time-bounds on HTLC expiry.

### A'.02 — What is `BridgeFunder`?

Executes leg A funding; holds partial fills.

### A'.03 — What is `ClaimWitness`?

Verifies preimage; advances to `CLAIMED`.

### A'.04 — What is `RefundConductor`?

Invokes refund on expiry.

### A'.05 — What is `SwapProposalService`?

Validates and admits SwapProposals.

### A'.06 — What is `BridgeAttestation` emitter?

Emits periodic attestations.

### A'.07 — What is `EvidenceAnchorer`?

Anchors bridge evidence on KoreChain.

### A'.08 — What is `VaultApoPromoter`?

Promotes compartment APO on evidence.

### A'.09 — What is `VaultCompartmentLocker`?

Locks compartments during swap execution.

### A'.10 — What is `VaultCompartmentReconciler`?

Reconciles vault compartments against bridge inventory.

### A'.11 — What is `BridgeKeyRotator`?

Rotates custody key families.

### A'.12 — What is `SovereignInterventionCoordinator`?

Orchestrates SovereignIntervention under quorum.

### A'.13 — What is `BridgeIncidentDossier` authoring?

Contemporaneous dossier authoring on incidents.

### A'.14 — What is `CorridorChamber`?

The sovereign chamber ratifying whitelists.

### A'.15 — What is `FeePartitionRatifier`?

Ratifies fee partition updates.

### A'.16 — What is `KoreChainValidator`?

Validates KoreChain anchor transactions.

### A'.17 — What is `ChainReader`?

Reads anchors on demand.

### A'.18 — What is `AnchorRetryBackoff`?

Retries failed anchors on back-off.

### A'.19 — What is `CorridorCertRegistry`?

Registry of counterparty certificates per corridor.

### A'.20 — What is Omnivision UV?

The sovereign reconciliation plane comparing ledger layers.

## 12. Appendix B — Extended scenario bank (self-study)

### B'.01 — Attestation failure and recovery

An attestation anchor fails due to KoreChain validator
outage. The attestation retries on back-off. Sentinel opens
`CASE_OPEN`. On chain recovery, the anchor lands; Omnivision
reconciles.

### B'.02 — Witness complicity detected

A witness attests falsely; the Bond Court retires the witness
persona; Honour Ledger row opens.

### B'.03 — Cross-corridor inventory drift

Inventory drift across two corridors is detected by
Omnivision; Sentinel opens `CASE_OPEN`; reconciliation
envelope resolves.

### B'.04 — Operator persona retired mid-swap

An operator persona is retired mid-swap; the swap completes
under the persona at admission; the operator is retired
from active sovereign roles.

### B'.05 — Corridor retirement with in-flight swaps

A corridor is retired; in-flight swaps complete under the old
manifest; no new swaps are admitted.

## 13. Appendix C — Extended artefact inspection bank (self-study)

### C'.01 — SwapProposal with invalid corridor

Corridor not on whitelist. Denied by `SwapProposalService`.

### C'.02 — Refund envelope without expiry reference

Missing expiry reference. `RefundConductor` refuses.

### C'.03 — Attestation with digest mismatch

`inventory_digest` does not match the recomputed digest.
Attestation is invalid; retry required.

## 14. Appendix D — Glossary reference

See handbook §16 Appendix D (sovereign glossary, long form)
for all definitions used in this mock examination.

## 15. Appendix E — Revision pointers

Candidates in revision use the following pointers to direct
their study after the mock.

### 15.1 Section A weak spots

If a candidate loses marks in Section A, the typical weak
spots are:

- Fabricating enum states (LEGAL_HOLD and similar are not
  real). Correction: re-read handbook §4 for the canonical
  enums.
- Confusing APO states with `TransactionState` values.
  Correction: handbook §7.1.
- Reusing language from prior experience (accept / reject
  rather than admit / deny). Correction: handbook §13.
- Incomplete regulatory citation. Correction: handbook §6.

### 15.2 Section B weak spots

If a candidate loses marks in Section B, the typical weak
spots are:

- Narrating an event without naming the subsystem. Correction:
  always cite the responsible subsystem.
- Missing the APO and inventory implication. Correction:
  always address compartment and inventory consequence.
- Missing the Sentinel outcome. Correction: any anomalous flow
  opens a case.
- Missing the evidence anchor. Correction: every flow ends in
  an anchor.

### 15.3 Section C weak spots

If a candidate loses marks in Section C, the typical weak
spots are:

- Identifying only one error and missing the second.
  Correction: read the artefact twice.
- Missing the corrective doctrine. Correction: every
  identification should be paired with the sovereign
  remediation.
- Hand-waving the policy reason. Correction: cite the
  canonical `reason=...` strings from the runbook and the
  handbook.

### 15.4 Section D weak spots

If a candidate loses marks in Section D, the typical weak
spots are:

- Essay reads as commentary rather than sovereign argument.
  Correction: write third-person sovereign prose.
- Essay cites no named subsystems. Correction: cite at least
  six.
- Essay lacks regulatory anchoring. Correction: every essay
  should touch at least three regulatory standards.

## 16. Appendix F — Worked full-length sample

A worked full-length sample is provided in the faculty office.
Candidates may request it after the mock. The sample is a
previous cohort's anonymised distinction script and
illustrates the sovereign standard.

## 17. Appendix G — Invigilation standing order

The invigilator observes candidates continuously. No phones, no
notes beyond the allowed reference card, no inter-candidate
communication. Water and Academy-issued pens only. A candidate
who requires welfare accommodation applies in advance; the
Registrar rules.

## 18. Appendix H — Closing sovereign note

The mock examination is the sovereign rehearsal of the live
sitting. Its authority is pedagogical, not certifying. The
live sitting is authored by the Board of Examiners (DLT
chamber) and carries the sovereign certification. The
candidate who sits both with sovereign seriousness completes
the sovereign discipline of the Associate credential and is
ready for the sovereign charge.

## 19. Appendix I — Final reminder on the Bond

The Bond of Honour binds every sitting. A candidate who
breaches the Bond in the mock is not marked; the Bond Court
adjudicates; the cohort continues. The sovereign posture is
unambiguous: there are no shortcuts, and there are no exceptions.

## 20. Appendix J — Post-mock review

After the mock, the faculty schedule a 90-minute review with
each candidate. The review covers:

1. Section-by-section mark.
2. Weak spots identified.
3. Revision plan for the live sitting.
4. Laboratory and viva readiness.
5. Pastoral considerations.

The review is recorded on the cohort evidence seal.

## 21. Appendix K — End of mock

The mock examination ends. Candidates submit scripts to the
invigilator; scripts are sealed; marks are returned within
five working days. The sovereign discipline continues.

## 22. Appendix L — Faculty calibration note

Faculty calibrating against this mock should ensure their marks
align within 10 percentage points of the median. Calibration
conversations chaired by the Registrar resolve outliers. The
mock is pegged to the live standard by the Board of Examiners
at each cohort opening.

## 23. Appendix M — End note

The sovereign posture throughout the mock is unchanged from
live: third-person sovereign prose, named subsystems, enum
fidelity, regulatory anchoring, doctrinal alignment, Bond of
Honour. The candidate who carries these disciplines through
the mock carries them through the live sitting and onward into
sovereign practice.
