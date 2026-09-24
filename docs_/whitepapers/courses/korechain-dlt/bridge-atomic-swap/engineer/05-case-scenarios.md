# KoreChain-DLT — Bridge & Atomic Swap — Engineer (KN-E-DLT-BAS) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Bridge & Atomic Swap Engineer credential (`KN-E-DLT-BAS`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Bridge & Atomic Swap track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `HTLC`: Incident Response

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreBridge` | **Concept.** `HTLC`

**Scenario.** A production operator invokes ``HTLC`` in ``KoreBridge`` during a live settlement window. Midway through the operation, ``KoreVault`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``HTLC`` has entered an inconsistent state. ``KoreBridge`` shows `state_code=1` but ``KoreVault`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** ISO 20022 asset-tokenisation messaging. Doctrinal pillar: *'HTLC construction and sovereign time-bounds.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``HTLC`` and ``SwapProposal``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreBridge`` and ``KoreVault`` require a Sovereign Auditor?
- What regulatory anchor (ISO 20022 asset-tokenisation messaging) requires you to preserve state during reconciliation?
- What happens to the operation if reconciliation fails within the time-bound?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-02 — `SwapProposal`: Anchor Gap Remediation

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreVault` | **Concept.** `SwapProposal`

**Scenario.** An audit inspection reveals that 12 ``SwapProposal`` records in ``KoreVault`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** FATF Rec 16 Travel Rule (VASP-to-VASP). Doctrinal pillar: *'Bridge custody keys under threshold cryptography.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``SwapProposal`` anchoring?
- Which doctrinal pillar is violated by un-anchored records?
- What is the difference between a `CASE_OPEN` and a `CASE_ELEVATED` in this context?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-03 — `BridgeCustodyKey`: Corridor Onboarding Gate

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `BridgeCustodyKey`

**Scenario.** A new corridor is being onboarded for the Bridge & Atomic Swap track. The ``BridgeCustodyKey`` configuration in ``KoreChain`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``BridgeCustodyKey`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** MiCAR — CASP requirements for crypto-asset services. Doctrinal pillar: *'Atomic swap lifecycle — propose, fund, claim, refund.'*.

**Model defence path.** (1) Refuse the test operation until the ``BridgeCustodyKey`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``ClaimProofWindow`` configuration review, regulatory anchor mapping (MiCAR — CASP requirements for crypto-asset services), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``BridgeCustodyKey`` configuration?
- Which sovereign body ratifies corridor configurations?
- What evidence must the ratification dossier contain?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-04 — `ClaimProofWindow`: Sequence Anomaly

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreNation (corridor plane)` | **Concept.** `ClaimProofWindow`

**Scenario.** A ``ReentrancyGuard`` event is received from ``KoreBridge`` that was not preceded by the expected ``ClaimProofWindow`` event from ``KoreNation (corridor plane)``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreBridge`` has accepted the ``ReentrancyGuard`` event. ``KoreNation (corridor plane)`` has no corresponding ``ClaimProofWindow`` record.

**Regulatory context.** MAS PS-N02 DPT and DPT-gateway rules. Doctrinal pillar: *'Bridge observability — flows, inventory, drift.'*.

**Model defence path.** (1) Flag the ``ReentrancyGuard`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreNation (corridor plane)`` logs for the missing ``ClaimProofWindow`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``ClaimProofWindow`` precede ``ReentrancyGuard`` in the sovereign state machine?
- What regulatory obligation (MAS PS-N02 DPT and DPT-gateway rules) requires you to flag the anomaly?
- What is the retention period for the anomaly evidence?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-05 — `ReentrancyGuard`: Re-attestation Gap

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreBridge` | **Concept.** `ReentrancyGuard`

**Scenario.** A Sovereign Auditor inspection reveals that the ``ReentrancyGuard`` rubric in ``KoreBridge`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** UK JMLSG guidance on cryptoasset onboarding. Doctrinal pillar: *'Defence against re-entrancy and partial-swap exploits.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``ReentrancyGuard``. (3) Compile evidence of all operations on ``KoreBridge`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``ReentrancyGuard`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``ReentrancyGuard`` re-attestation?
- Which regulatory anchor (UK JMLSG guidance on cryptoasset onboarding) requires regular re-attestation?
- What is the minimum evidence required for a gap analysis report?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-06 — `SovereignIntervention`: Evidence Chain Corruption

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreVault` | **Concept.** `SovereignIntervention`

**Scenario.** A ``SovereignIntervention`` evidence chain in ``KoreVault`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO 20022 asset-tokenisation messaging. Doctrinal pillar: *'Recovery via SovereignIntervention primitive.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (ISO 20022 asset-tokenisation messaging) applies to evidence chain integrity?
- Can an evidence chain with a known corruption gap satisfy a Board inspection?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-07 — `BridgeInventory`: Regulatory Escalation

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `BridgeInventory`

**Scenario.** A regulator requests a full audit trail of all ``BridgeInventory`` operations on corridor `bridge-atomic-swap` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreChain`` audit trail has 14,200 records covering the period.

**Regulatory context.** FATF Rec 16 Travel Rule (VASP-to-VASP). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``BridgeInventory`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreChain`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (FATF Rec 16 Travel Rule (VASP-to-VASP)) governs the regulator's request?
- What happens if some records in the audit trail have `anchor_pending=true`?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-08 — `SwapTelemetry`: Sovereign Intervention Request

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreNation (corridor plane)` | **Concept.** `SwapTelemetry`

**Scenario.** A ``SwapTelemetry`` operation in ``KoreNation (corridor plane)`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** MiCAR — CASP requirements for crypto-asset services. Doctrinal pillar: *'HTLC construction and sovereign time-bounds.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under MiCAR — CASP requirements for crypto-asset services.

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``SwapTelemetry``?
- What regulatory obligation (MiCAR — CASP requirements for crypto-asset services) applies to a sovereign intervention?
- What is the retention period for the intervention dossier?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-09 — `PartialFillBuffer`: Cross-Module Atomicity Failure

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreBridge` | **Concept.** `PartialFillBuffer`

**Scenario.** A cross-module operation requires ``PartialFillBuffer`` in ``KoreBridge`` and ``FeeRouter`` in ``KoreVault`` to complete atomically. ``KoreBridge`` succeeds; ``KoreVault`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** MAS PS-N02 DPT and DPT-gateway rules. Doctrinal pillar: *'Bridge custody keys under threshold cryptography.'*.

**Model defence path.** (1) Flag the ``PartialFillBuffer`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreVault`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (MAS PS-N02 DPT and DPT-gateway rules) requires cross-module atomicity?
- How does the rollback path differ from the Sovereign Intervention path?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-10 — `FeeRouter`: Quorum Dispute

**Track.** Bridge & Atomic Swap | **Level.** Engineer | **Module.** `KoreVault` | **Concept.** `FeeRouter`

**Scenario.** The Bridge & Atomic Swap track's witness committee cannot reach quorum: two of five witnesses are offline. A ``FeeRouter`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``FeeRouter`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** UK JMLSG guidance on cryptoasset onboarding. Doctrinal pillar: *'Atomic swap lifecycle — propose, fund, claim, refund.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under UK JMLSG guidance on cryptoasset onboarding.

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Bridge & Atomic Swap witness committee?
- What regulatory obligation (UK JMLSG guidance on cryptoasset onboarding) applies when a quorum gap suspends operations?
- What is the difference between a corridor suspension and a Sovereign Intervention?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---



## 5. Self-Study Cases (C-11 — C-20)

### C-11 — Self-Study: `BridgeAttestation` in `KoreChain`

**Scenario brief.** A `BridgeAttestation` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *ISO 20022 asset-tokenisation messaging*.  The applicable pillar is *'Bridge observability — flows, inventory, drift.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `CorridorWhitelist` in `KoreNation (corridor plane)`

**Scenario brief.** A `CorridorWhitelist` operation in `KoreNation (corridor plane)` enters an unexpected state.  The regulatory anchor is *FATF Rec 16 Travel Rule (VASP-to-VASP)*.  The applicable pillar is *'Defence against re-entrancy and partial-swap exploits.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `SwapRefundPath` in `KoreBridge`

**Scenario brief.** A `SwapRefundPath` operation in `KoreBridge` enters an unexpected state.  The regulatory anchor is *MiCAR — CASP requirements for crypto-asset services*.  The applicable pillar is *'Recovery via SovereignIntervention primitive.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `WitnessCommittee` in `KoreVault`

**Scenario brief.** A `WitnessCommittee` operation in `KoreVault` enters an unexpected state.  The regulatory anchor is *MAS PS-N02 DPT and DPT-gateway rules*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `BridgeIncidentDossier` in `KoreChain`

**Scenario brief.** A `BridgeIncidentDossier` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *UK JMLSG guidance on cryptoasset onboarding*.  The applicable pillar is *'HTLC construction and sovereign time-bounds.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `HTLC` in `KoreNation (corridor plane)`

**Scenario brief.** A `HTLC` operation in `KoreNation (corridor plane)` enters an unexpected state.  The regulatory anchor is *ISO 20022 asset-tokenisation messaging*.  The applicable pillar is *'Bridge custody keys under threshold cryptography.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `SwapProposal` in `KoreBridge`

**Scenario brief.** A `SwapProposal` operation in `KoreBridge` enters an unexpected state.  The regulatory anchor is *FATF Rec 16 Travel Rule (VASP-to-VASP)*.  The applicable pillar is *'Atomic swap lifecycle — propose, fund, claim, refund.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `BridgeCustodyKey` in `KoreVault`

**Scenario brief.** A `BridgeCustodyKey` operation in `KoreVault` enters an unexpected state.  The regulatory anchor is *MiCAR — CASP requirements for crypto-asset services*.  The applicable pillar is *'Bridge observability — flows, inventory, drift.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `ClaimProofWindow` in `KoreChain`

**Scenario brief.** A `ClaimProofWindow` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *MAS PS-N02 DPT and DPT-gateway rules*.  The applicable pillar is *'Defence against re-entrancy and partial-swap exploits.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `ReentrancyGuard` in `KoreNation (corridor plane)`

**Scenario brief.** A `ReentrancyGuard` operation in `KoreNation (corridor plane)` enters an unexpected state.  The regulatory anchor is *UK JMLSG guidance on cryptoasset onboarding*.  The applicable pillar is *'Recovery via SovereignIntervention primitive.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*



## 6. Assessment Rubric

| Criterion | Weight |
|---|---:|
| Doctrinal accuracy | 25% |
| Evidence discipline | 25% |
| Regulatory anchoring | 20% |
| Escalation procedure | 15% |
| Bond of Honour posture | 15% |

Viva sessions are 20–30 minutes per candidate.  Two panel members minimum.  Written notes are prohibited during the viva; the candidate speaks from sovereign understanding.

## 7. Closing Statement

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Bridge & Atomic Swap operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

## 8. Engineer-Level Implementation Deep-Dives

The following deep-dives address the implementation scenarios that distinguish the Engineer tier from the Practitioner tier.  Candidates must demonstrate command of the code-level constructs, not merely the conceptual doctrine.

### 8.1 Diagnosing an HTLC Timelock Failure

The most common HTLC failure at the Engineer level is a missed `htlc_timelock_expiry` processing event.  The watcher process polls for timelocked swaps and emits a refund trigger when the expiry timestamp passes.  When the watcher misses an expiry window — whether through infrastructure outage, message queue backlog, or clock skew — the following symptoms appear:

1. The `korebridge_htlc` record remains in `state_code=2` (TIMELOCKED) past its `htlc_timelock_expiry` field value.
2. The `SwapRefundPath` watcher emits no refund event for the affected swap.
3. `SwapTelemetry` from `KoreNation (corridor plane)` continues reporting the swap as active.

**Engineer-level diagnostic.**  The first step is to query the database for all HTLC records where `state_code=2` and `htlc_timelock_expiry < NOW()`.  Any record matching this predicate is in a watcher-missed state.  The correct resolution is not to manually update `state_code`; the correct resolution is to re-queue the refund trigger in the watcher message queue and allow the refund path to execute normally, producing the terminal record with `state_code=3` (REFUNDED) and an `anchor_tx_id` populated within the 90-second write SLO.

**Escalation condition.**  If the watcher queue cannot be re-queued because the counterparty system has already settled on the other leg, the operator opens a `BridgeIncidentDossier` immediately and prepares a `SovereignIntervention` dossier.  The intervention requires 3-of-5 `WitnessCommittee` co-signatures and a KoreChain anchor record documenting the grounds and the resolution.  The intervention is the last resort; it is never invoked before confirming that the watcher path is genuinely irrecoverable.

**Evidence obligation.**  Whether the refund is resolved via the watcher path or via `SovereignIntervention`, the evidence bundle must contain: (1) the original HTLC record; (2) the refund trigger record; (3) the terminal HTLC record with `state_code=3` and `anchor_tx_id`; (4) the timeline of events from `htlc_timelock_expiry` to resolution; (5) any Sentinel case records opened during the delay.  All records are retained for seven years.

### 8.2 Resolving a `PartialFillBuffer` Replay Vulnerability

A `PartialFillBuffer` replay vulnerability occurs when the idempotency key on the fill submission is insufficiently unique, allowing a retried submission to create a second fill record for the same fill event.  The canonical prevention is a database-level conflict clause:

```sql
INSERT INTO korebridge_partial_fill
    (fill_id, swap_ref, amount, idempotency_key, state_code, recorded_at)
VALUES ($1, $2, $3, $4, 0, NOW())
ON CONFLICT (idempotency_key) DO NOTHING;
```

If `DO NOTHING` causes silent double-fill acceptance because the application checks only `rowsAffected > 0`, the fix requires an additional post-insert re-select: the application re-fetches by `idempotency_key` and verifies that the returned record's `fill_id` matches the submitted `fill_id`.  A mismatch is a replay signal; the application must reject the submission and open a Sentinel `CASE_OPEN` with both the original fill record and the replay attempt record attached before any downstream evidence is released.

**Engineer checklist for replay defence.**

1. Confirm the `idempotency_key` generation is `SHA-256(swap_ref ‖ fill_amount ‖ requester_persona_ref ‖ timestamp_rounded_to_second)`.
2. Confirm the database constraint is `UNIQUE(idempotency_key)` on the `korebridge_partial_fill` table.
3. Confirm the application code performs the post-insert re-select and compares `fill_id` values.
4. Confirm the replay signal triggers a Sentinel `CASE_OPEN` before any downstream record is anchored.

### 8.3 Handling `BridgeCustodyKey` Provisioning Errors

During a custody key provisioning ceremony, the most common error class is an HSM attestation failure: one of the five signing stations cannot produce a valid key-share attestation because the HSM firmware is out of date or the ceremony token has expired.  When this occurs:

```
Error: HSM attestation verification failed on station 3.
  hsm_version: 3.1.4
  required_minimum: 3.2.0
  ceremony_token_expiry: 2024-01-10T12:00:00Z
  current_time:         2024-01-15T09:00:00Z
```

The ceremony must be suspended immediately.  A suspended ceremony must not produce a partial key manifest — all five stations must complete successfully or none.  The operator: (1) records the suspension in the ceremony log with a precise timestamp; (2) revokes the expired ceremony token via the KoreVault ceremony management API; (3) schedules a new ceremony with an updated ceremony token and the firmware-updated station; (4) anchors the suspension record on KoreChain.  The corrected ceremony is conducted on a new ceremony token and is entirely independent of the suspended attempt; there is no continuation of a partially completed ceremony.

### 8.4 Circuit-Breaker Tripping and Compaction SLO Breach

The compaction service in `KoreChain` runs batch compaction every 300 seconds.  When the compaction SLO is breached, a circuit-breaker trips at the gateway, preventing new write operations from being accepted.  The breach state presents as:

```
compaction_lag_seconds: 347
bridge_write_queue_depth: 1142
circuit_breaker_state: OPEN
```

**Engineer-level recovery procedure.**

1. Do not force new writes into the queue while the circuit-breaker is open; doing so increases queue depth and extends recovery time.
2. Identify the compaction bottleneck: disk I/O saturation, database lock contention, or memory pressure on the compaction worker.
3. Resolve the bottleneck; compaction resumes automatically once the root cause is cleared.
4. The circuit-breaker resets to `CLOSED` after two successful compaction cycles complete without errors.
5. Document the breach duration, the in-flight swaps affected, and the resolution in the `BridgeIncidentDossier`.

A compaction SLO breach does not invalidate records written before the breach; those records retain their `anchor_tx_id` values.  Records written during the breach window carry `anchor_pending=true` until compaction resumes.  Those records are in a valid pending state and are not evidence gaps until the 90-second write SLO expires without resolution.  Engineers must distinguish between a compaction lag (a performance event) and an anchor failure (a sovereign evidence event): they require different escalation paths.


## 9. Model Notes for Self-Study Cases (C-11 — C-20)

These model notes are issued by faculty for the self-study cases.  They are placed at the end of the casebook because self-study cases are intended for independent preparation first.  Candidates are expected to have worked through all four self-study tasks before consulting these notes.

### C-11 — Model Notes: `BridgeAttestation` in `KoreChain`

**Evidence the operator produces.**  (1) The `BridgeAttestation` record with `anchor_tx_id` populated.  (2) The Sentinel case record with full timeline from detection to resolution.  (3) The corrective action narrative signed by a Sovereign Auditor.  (4) The KoreChain anchor of the corrective record.

**Escalation path.**  The operator flags the unexpected state in the Sentinel console, opens a `CASE_ELEVATED`, and escalates to the Sovereign Auditor within four hours.  The Sovereign Auditor reviews the evidence and either approves the corrective action or escalates to the Board of Examiners if the state cannot be resolved.

**Corrective action plan outline.**  (1) Preserve current state; do not attempt to overwrite the anomalous record.  (2) Re-queue the record for re-attestation if the state is recoverable.  (3) If the state is irrecoverable, open a `BridgeIncidentDossier` and escalate.  (4) Submit a written corrective action report to the Board of Examiners within 24 hours.

**Retention.**  All records — including the anomalous record and its corrective replacement — are retained for seven years under sovereign doctrine.

---

### C-12 — Model Notes: `CorridorWhitelist` in `KoreNation (corridor plane)`

**Evidence the operator produces.**  (1) The `CorridorWhitelist` record in its unexpected state with `anchor_tx_id` populated.  (2) The Sentinel case record.  (3) The corridor gate rejection log for the affected counterparty.  (4) The corrective whitelist update record and its KoreChain anchor.

**Escalation path.**  A `CorridorWhitelist` rejection is logged at `state_code=0` (REJECTED) in `KoreNation`.  The operator verifies the rejection is not a legitimate gate rejection; if the whitelist entry is erroneous, the operator submits a whitelist correction request to the Corridor Chamber.  The Chamber must approve before the entry is modified.

**Corrective action plan outline.**  (1) Identify the cause: erroneous entry, stale entry, or gateway misconfiguration.  (2) Submit the correction request with evidence to the Corridor Chamber.  (3) Await Corridor Chamber approval before applying the correction.  (4) Anchor the corrected whitelist record alongside the approval attestation.

**Retention.**  Seven years; the rejected record is retained alongside the corrected record.

---

### C-13 — Model Notes: `SwapRefundPath` in `KoreBridge`

**Evidence the operator produces.**  (1) The `SwapRefundPath` trigger record with its `anchor_tx_id`.  (2) The HTLC record showing `state_code=3` (REFUNDED) after the refund path executed.  (3) The timeline of events from `htlc_timelock_expiry` to refund completion.  (4) Any Sentinel case opened during the refund delay.

**Escalation path.**  If the `SwapRefundPath` fails to trigger within 60 seconds of `htlc_timelock_expiry`, the operator opens a Sentinel `CASE_OPEN`.  If the path has not executed within 15 minutes, the case escalates to `CASE_ELEVATED` and a Sovereign Auditor is engaged.

**Corrective action plan outline.**  (1) Confirm whether the watcher process is running and the queue is healthy.  (2) If the queue is healthy but the trigger has not fired, manually re-queue the refund trigger.  (3) If the queue is unhealthy, follow the circuit-breaker recovery procedure described in §8.4.  (4) Document the delay and its root cause in the `BridgeIncidentDossier`.

**Retention.**  Seven years; both the delayed trigger and the eventual resolution record are retained.

---

### C-14 — Model Notes: `WitnessCommittee` in `KoreVault`

**Evidence the operator produces.**  (1) The `WitnessCommittee` quorum record showing the active signatory count at the time of the unexpected state.  (2) The witness invitation log confirming the absent witnesses were notified via the emergency contact protocol.  (3) The intervention or quorum-exception record with its KoreChain anchor.  (4) The corridor suspension record if the operation could not proceed.

**Escalation path.**  The operator notifies the Sovereign Auditor of the quorum gap immediately.  The Sovereign Auditor has authority to designate temporary witnesses from the Practitioner registry if quorum cannot otherwise be assembled within four hours.

**Corrective action plan outline.**  (1) Attempt to reach the absent witnesses via emergency contact protocol.  (2) If quorum cannot be assembled, suspend the operation requiring witness attestation.  (3) Submit the quorum gap report to the Corridor Chamber within 24 hours.  (4) Ensure all four required evidence artefacts are produced and anchored.

**Retention.**  Seven years; the quorum gap record and all witness notifications are retained.

---

### C-15 — Model Notes: `BridgeIncidentDossier` in `KoreChain`

**Evidence the operator produces.**  (1) The `BridgeIncidentDossier` opening record with the triggering event referenced.  (2) The timeline of the incident from detection to resolution.  (3) The resolution narrative signed by the Sovereign Auditor.  (4) The KoreChain anchor of the closed dossier.  (5) Any regulatory notification records where a competent authority was informed.

**Escalation path.**  A `BridgeIncidentDossier` that cannot be closed within 48 hours is automatically escalated to a `CASE_ELEVATED` and the Board of Examiners is notified.  The notification must include the current state of all evidence artefacts and the projected resolution timeline.

**Corrective action plan outline.**  (1) Open the dossier immediately on detection.  (2) Populate the dossier incrementally as new evidence is gathered.  (3) Assign a named owner responsible for resolution.  (4) Close the dossier only after the Sovereign Auditor signs off on the resolution narrative and all records are anchored.

**Retention.**  Seven years; a `BridgeIncidentDossier` that enters Bond Court proceedings is retained indefinitely until the matter is closed.

---

### C-16 — Model Notes: `HTLC` in `KoreNation (corridor plane)`

**Evidence the operator produces.**  (1) The HTLC corridor-plane configuration record showing the `ClaimProofWindow` and `htlc_timelock_expiry` values at the time of the unexpected state.  (2) The corridor event log showing the full sequence of state transitions.  (3) The corrective action record and its KoreChain anchor.

**Escalation path.**  A corridor-plane HTLC anomaly is escalated to the KoreNation Corridor Chamber.  The Chamber reviews the corridor configuration and determines whether the anomaly is a configuration error or a counterparty failure.

**Corrective action plan outline.**  (1) Capture the corridor HTLC configuration at the time of the unexpected state.  (2) Compare against the ratified corridor configuration in the Chamber registry.  (3) If misconfiguration is found, submit a configuration correction request.  (4) Do not allow new swaps on the affected corridor until the Chamber ratifies the corrected configuration.

**Retention.**  Seven years; configuration records are retained alongside the operational records of all swaps affected by the misconfiguration.

---

### C-17 — Model Notes: `SwapProposal` in `KoreBridge`

**Evidence the operator produces.**  (1) The `SwapProposal` record with its `anchor_tx_id` and the Travel Rule data block.  (2) The Sentinel case record showing the unexpected state and the timeline.  (3) The terminal record (COMPLETED, REFUNDED, or CANCELLED) after resolution and its KoreChain anchor.

**Escalation path.**  A `SwapProposal` in an unexpected state is a FATF Rec 16 concern: the Travel Rule data block must be preserved regardless of the proposal outcome.  The operator informs the compliance function, which determines whether a suspicious transaction report is required under the applicable jurisdiction.

**Corrective action plan outline.**  (1) Preserve the proposal record and all associated Travel Rule data immediately.  (2) Open a Sentinel case.  (3) Determine whether the proposal can be resubmitted or must be cancelled.  (4) If cancelled, produce a CANCELLED terminal record with `anchor_tx_id` and retain it alongside the original proposal.

**Retention.**  Seven years; Travel Rule data blocks associated with swap proposals are retained under FATF Rec 16 irrespective of the proposal outcome.

---

### C-18 — Model Notes: `BridgeCustodyKey` in `KoreVault`

**Evidence the operator produces.**  (1) The `BridgeCustodyKey` manifest record showing the threshold state at the time of the unexpected state.  (2) The HSM attestations for all active signatories.  (3) The suspension record if the threshold fell below 3-of-5.  (4) The provisioning ceremony record and its KoreChain anchor.

**Escalation path.**  A threshold breach on the `BridgeCustodyKey` requires immediate escalation to the Corridor Chamber and — if the breach persists beyond 24 hours — notification to the relevant competent authority under MiCAR.  The Chamber must convene within four hours of notification.

**Corrective action plan outline.**  (1) Suspend all operations using the affected key immediately.  (2) Escalate to the Corridor Chamber.  (3) Conduct the emergency provisioning ceremony under the KoreVault ceremony protocol.  (4) Restore operations only after the Chamber ratifies the new key manifest and the KoreChain anchor is confirmed.

**Retention.**  Seven years; provisioning ceremony records are retained for the full key lifecycle plus seven years.

---

### C-19 — Model Notes: `ClaimProofWindow` in `KoreChain`

**Evidence the operator produces.**  (1) The `ClaimProofWindow` configuration record for the affected corridor.  (2) The claim proof submission record and its timestamp relative to the window boundary.  (3) The HTLC terminal state record that resulted from the window outcome.

**Escalation path.**  A `ClaimProofWindow` that has closed without a claim proof transitions the HTLC to the `SwapRefundPath`.  If the window appears to have closed erroneously due to clock skew, the operator opens a Sentinel case and escalates to the KoreNation Corridor Chamber for a window parameter review.

**Corrective action plan outline.**  (1) Verify the window parameters against the ratified corridor configuration.  (2) If clock skew is suspected, produce the NTP synchronisation log for both the corridor plane and the `KoreBridge` instance.  (3) Submit the evidence to the Corridor Chamber.  (4) Do not re-open a closed window without Chamber authorisation.

**Retention.**  Seven years; window configuration records are retained alongside the affected HTLC records.

---

### C-20 — Model Notes: `ReentrancyGuard` in `KoreNation (corridor plane)`

**Evidence the operator produces.**  (1) The `ReentrancyGuard` event record from the corridor plane showing the detected re-entrant attempt.  (2) The original claim or refund record that triggered the guard.  (3) The Sentinel case record.  (4) The KoreChain anchor of the guard event and its resolution.

**Escalation path.**  A re-entrancy event in the corridor plane is a security signal: it indicates a claim or refund is being attempted more than once on the same swap.  The operator opens a `CASE_ELEVATED` immediately and notifies the security function.  If the re-entrant attempt appears to originate from an external party rather than an internal retry, it is treated as a potential attack and escalated to the Sovereign Auditor and the compliance function.

**Corrective action plan outline.**  (1) Confirm the original claim or refund record is in the correct terminal state.  (2) Document the re-entrant attempt and its originating system.  (3) If internal retry: correct the retry logic and anchor the guard event record.  (4) If external: escalate to the security function and the Corridor Chamber; consider corridor suspension pending investigation.

**Retention.**  Seven years; re-entrancy guard events are retained as security evidence and are subject to regulatory disclosure on request.

---


## 10. Viva Examination Guidance

### 10.1 What the Panel Expects

The viva panel draws on cases C-01 to C-10 and may reference any concept from the full curriculum.  The panel does not read questions from a script; it probes for understanding.  The candidate should expect:

1. An opening prompt derived from one of the active cases, presented without the case number.
2. Follow-up questions that extend beyond the model defence path into implementation specifics.
3. Edge-case questions: what happens when the circuit-breaker is open during a refund? What happens when the `BridgeCustodyKey` threshold falls below 3 during a live swap?
4. Questions about the regulatory jurisdiction for specific operations.
5. A closing question about Bond of Honour obligations specific to the candidate's declared practice area.

### 10.2 What Earns Distinction

The panel awards distinction when the candidate demonstrates integration: the ability to hold multiple sovereign pillars in simultaneous tension and reason through their interaction without losing doctrinal accuracy.  Specific signals that earn distinction:

- Cites the enum value (`state_code=2` for TIMELOCKED, `state_code=3` for REFUNDED) without being prompted.
- States the SLO unprompted (90 seconds for writes, 300 seconds for compaction).
- Names the regulatory anchor for the jurisdiction of the scenario before the panel asks.
- Closes every answer with a Bond of Honour statement specific to the scenario, not generic.
- Offers a circuit-breaker or re-entrancy insight without being prompted by the panel.

### 10.3 What Earns a Fail

The panel awards a fail when the candidate:

1. Cannot name the named primitives without the panel providing the names.
2. Describes escalation and recovery as a single undifferentiated step.
3. States that an un-anchored record is acceptable sovereign evidence.
4. Cannot name any of the five regulatory anchors for the track.
5. Treats the Bond of Honour as optional or conditional on the outcome of the operation.

### 10.4 Bond of Honour Acknowledgement

Every viva answer involving a failure mode or a corrective action should close with a Bond of Honour acknowledgement.  The substance — not the exact wording — must be present in every such answer:

*"Under Bond of Honour, the operator is personally responsible for the accuracy of this record and its preservation for seven years.  The operator's name is on the anchor."*

The candidate who delivers this acknowledgement consistently across all viva answers, without prompting, demonstrates that the Bond is not a memorised phrase but an internalised sovereign commitment.  The panel cannot award distinction to a candidate who treats Bond of Honour as a closing formality.

---

## 11. Doctrinal Reference Card for Viva Preparation

The following reference card summarises the key doctrinal facts that every Engineer-tier candidate must hold in memory for the viva.  This is not a substitute for handbook study; it is a final-preparation aide-mémoire confirming mastery of the core primitives, state codes, SLOs, and regulatory anchors.

### 11.1 Named Primitives and Their Subsystems

| Primitive | Subsystem | Sovereign definition |
|---|---|---|
| `HTLC` | `KoreBridge` | Hashed time-locked contract governing an atomic swap |
| `SwapProposal` | `KoreBridge`, `KoreVault` | Originator proposal describing both legs and expiry |
| `BridgeCustodyKey` | `KoreVault`, `KoreChain` | Threshold-signed custody key holding bridge inventory |
| `ClaimProofWindow` | `KoreNation (corridor plane)` | Window within which claim proofs must be presented |
| `ReentrancyGuard` | `KoreBridge`, `KoreNation` | Defence preventing re-entrant claim or refund attempts |
| `SovereignIntervention` | `KoreVault` | Quorum-gated last-resort rescue primitive |
| `PartialFillBuffer` | `KoreBridge` | Accumulation buffer for partial swap fills |
| `BridgeAuditBundle` | `KoreBridge` | Audit evidence bundle for fill and void events |
| `FeeRouter` | `KoreVault` | Corridor fee routing and distribution primitive |
| `BridgeAttestation` | `KoreChain` | Periodic cryptographic attestation of bridge state |
| `CorridorWhitelist` | `KoreNation (corridor plane)` | Sovereign-governed access control list for corridor counterparties |
| `SwapRefundPath` | `KoreBridge`, `KoreChain` | Automated refund trigger on timelock expiry |
| `WitnessCommittee` | `KoreVault`, `KoreChain` | Independent co-signature committee for sovereign operations |
| `BridgeIncidentDossier` | `KoreChain`, `KoreNation` | Structured sovereign evidence bundle for incidents |
| `SwapTelemetry` | `KoreNation (corridor plane)` | Periodic swap state telemetry emission |
| `BridgeInventory` | `KoreChain` | Corridor-plane bridge inventory state record |

### 11.2 Canonical State Codes

| `state_code` | Name | Sovereign implication |
|---|---|---|
| 0 | REJECTED | Operation rejected at gateway or by Sentinel; evidence retained |
| 1 | ACCEPTED | Operation accepted; anchor pending or confirmed |
| 2 | TIMELOCKED | HTLC in timelock state; awaiting claim proof or expiry |
| 3 | REFUNDED / CANCELLED | Terminal refund or void state; anchor mandatory |
| 5 | STUCK | Operation cannot progress automatically; escalation required |

### 11.3 Sovereign SLOs and Thresholds

| Parameter | Value |
|---|---|
| Write SLO | 90 seconds |
| Compaction SLO | 300 seconds |
| KoreChain anchor frequency | Every 15 minutes |
| Evidence retention minimum | 7 years |
| `BridgeCustodyKey` threshold | 3-of-5 signatories |
| LICK floor | HMAC-SHA256 |
| LICK ceiling | RSA-4096 HSM |
| HTLC hash algorithm | SHA-256 |
| `WitnessCommittee` quorum | 3-of-5 |

### 11.4 Regulatory Anchors and Their Jurisdictions

| Anchor | Jurisdiction | Primary applicability in this track |
|---|---|---|
| ISO 20022 | Global | Message format for all swap envelopes and confirmations |
| FATF Rec 16 | Global (VASP-to-VASP) | Travel Rule data block on above-threshold swaps |
| MiCAR | European Union | Custody (`BridgeCustodyKey`); CASP requirements |
| MAS PS-N02 | Singapore | DPT gateway admission; corridor whitelist requirements |
| UK JMLSG | United Kingdom | KYC/AML for UK-registered corridor counterparties |

---

*End of case defence scenarios.  This casebook is a sovereign instrument and forms part of credential pack `KN-CM-DLT-BAS-E-001`.  Unauthorised reproduction is prohibited.*
