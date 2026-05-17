# Role Family — Operative Family — Orientation (KN-RF-OPS) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the Role Family Operative Family Orientation credential (`KN-RF-OPS`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Operative Family track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Line-operator entitlement and scope.
2. Shift handover with sovereign witness.
3. Runbook execution under LICK-signed persona.
4. Incident first-responder duties.
5. Teller operations and client-facing conduct.
6. Watch rotation and fatigue management.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `RoleClaim (OPS)`: Incident Response

**Track.** Operative Family | **Level.** Orientation | **Module.** `KoreNet.API (operations plane)` | **Concept.** `RoleClaim (OPS)`

**Scenario.** A production operator invokes ``RoleClaim (OPS)`` in ``KoreNet.API (operations plane)`` during a live settlement window. Midway through the operation, ``OmniView`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``RoleClaim (OPS)`` has entered an inconsistent state. ``KoreNet.API (operations plane)`` shows `state_code=1` but ``OmniView`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** ISO/IEC 27035 (Incident management). Doctrinal pillar: *'Line-operator entitlement and scope.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``RoleClaim (OPS)`` and ``ShiftHandoverEnvelope``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreNet.API (operations plane)`` and ``OmniView`` require a Sovereign Auditor?
- What regulatory anchor (ISO/IEC 27035 (Incident management)) requires you to preserve state during reconciliation?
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


### C-02 — `ShiftHandoverEnvelope`: Anchor Gap Remediation

**Track.** Operative Family | **Level.** Orientation | **Module.** `OmniView` | **Concept.** `ShiftHandoverEnvelope`

**Scenario.** An audit inspection reveals that 12 ``ShiftHandoverEnvelope`` records in ``OmniView`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** ISO 22301 (Business continuity management). Doctrinal pillar: *'Shift handover with sovereign witness.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``ShiftHandoverEnvelope`` anchoring?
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


### C-03 — `LineRunbookEnvelope`: Corridor Onboarding Gate

**Track.** Operative Family | **Level.** Orientation | **Module.** `KorePulse` | **Concept.** `LineRunbookEnvelope`

**Scenario.** A new corridor is being onboarded for the Operative Family track. The ``LineRunbookEnvelope`` configuration in ``KorePulse`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``LineRunbookEnvelope`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** ISO 10002 (Customer complaint handling). Doctrinal pillar: *'Runbook execution under LICK-signed persona.'*.

**Model defence path.** (1) Refuse the test operation until the ``LineRunbookEnvelope`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``FirstResponderDossier`` configuration review, regulatory anchor mapping (ISO 10002 (Customer complaint handling)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``LineRunbookEnvelope`` configuration?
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


### C-04 — `FirstResponderDossier`: Sequence Anomaly

**Track.** Operative Family | **Level.** Orientation | **Module.** `KoreCard (teller operations)` | **Concept.** `FirstResponderDossier`

**Scenario.** A ``TellerSession`` event is received from ``KoreNet.API (operations plane)`` that was not preceded by the expected ``FirstResponderDossier`` event from ``KoreCard (teller operations)``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreNet.API (operations plane)`` has accepted the ``TellerSession`` event. ``KoreCard (teller operations)`` has no corresponding ``FirstResponderDossier`` record.

**Regulatory context.** FCA / FINRA conduct of business rules. Doctrinal pillar: *'Incident first-responder duties.'*.

**Model defence path.** (1) Flag the ``TellerSession`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreCard (teller operations)`` logs for the missing ``FirstResponderDossier`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``FirstResponderDossier`` precede ``TellerSession`` in the sovereign state machine?
- What regulatory obligation (FCA / FINRA conduct of business rules) requires you to flag the anomaly?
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


### C-05 — `TellerSession`: Re-attestation Gap

**Track.** Operative Family | **Level.** Orientation | **Module.** `KoreNet.API (operations plane)` | **Concept.** `TellerSession`

**Scenario.** A Sovereign Auditor inspection reveals that the ``TellerSession`` rubric in ``KoreNet.API (operations plane)`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** OSH / ILO guidelines on shift work. Doctrinal pillar: *'Teller operations and client-facing conduct.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``TellerSession``. (3) Compile evidence of all operations on ``KoreNet.API (operations plane)`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``TellerSession`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``TellerSession`` re-attestation?
- Which regulatory anchor (OSH / ILO guidelines on shift work) requires regular re-attestation?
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


### C-06 — `WatchRotation`: Evidence Chain Corruption

**Track.** Operative Family | **Level.** Orientation | **Module.** `OmniView` | **Concept.** `WatchRotation`

**Scenario.** A ``WatchRotation`` evidence chain in ``OmniView`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO/IEC 27035 (Incident management). Doctrinal pillar: *'Watch rotation and fatigue management.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (ISO/IEC 27035 (Incident management)) applies to evidence chain integrity?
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


### C-07 — `EscalationLadder`: Regulatory Escalation

**Track.** Operative Family | **Level.** Orientation | **Module.** `KorePulse` | **Concept.** `EscalationLadder`

**Scenario.** A regulator requests a full audit trail of all ``EscalationLadder`` operations on corridor `operative` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KorePulse`` audit trail has 14,200 records covering the period.

**Regulatory context.** ISO 22301 (Business continuity management). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``EscalationLadder`` operation types and which personas. (2) Extract the canonical audit trail from ``KorePulse`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (ISO 22301 (Business continuity management)) governs the regulator's request?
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


### C-08 — `OperativeAttestation`: Sovereign Intervention Request

**Track.** Operative Family | **Level.** Orientation | **Module.** `KoreCard (teller operations)` | **Concept.** `OperativeAttestation`

**Scenario.** A ``OperativeAttestation`` operation in ``KoreCard (teller operations)`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** ISO 10002 (Customer complaint handling). Doctrinal pillar: *'Line-operator entitlement and scope.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under ISO 10002 (Customer complaint handling).

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``OperativeAttestation``?
- What regulatory obligation (ISO 10002 (Customer complaint handling)) applies to a sovereign intervention?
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


### C-09 — `BranchLedger`: Cross-Module Atomicity Failure

**Track.** Operative Family | **Level.** Orientation | **Module.** `KoreNet.API (operations plane)` | **Concept.** `BranchLedger`

**Scenario.** A cross-module operation requires ``BranchLedger`` in ``KoreNet.API (operations plane)`` and ``CustomerContactLog`` in ``OmniView`` to complete atomically. ``KoreNet.API (operations plane)`` succeeds; ``OmniView`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** FCA / FINRA conduct of business rules. Doctrinal pillar: *'Shift handover with sovereign witness.'*.

**Model defence path.** (1) Flag the ``BranchLedger`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``OmniView`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (FCA / FINRA conduct of business rules) requires cross-module atomicity?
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


### C-10 — `CustomerContactLog`: Quorum Dispute

**Track.** Operative Family | **Level.** Orientation | **Module.** `OmniView` | **Concept.** `CustomerContactLog`

**Scenario.** The Operative Family track's witness committee cannot reach quorum: two of five witnesses are offline. A ``CustomerContactLog`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``CustomerContactLog`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** OSH / ILO guidelines on shift work. Doctrinal pillar: *'Runbook execution under LICK-signed persona.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under OSH / ILO guidelines on shift work.

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Operative Family witness committee?
- What regulatory obligation (OSH / ILO guidelines on shift work) applies when a quorum gap suspends operations?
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

### C-11 — Self-Study: `FloorManagerManifest` in `KorePulse`

**Scenario brief.** A `FloorManagerManifest` operation in `KorePulse` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27035 (Incident management)*.  The applicable pillar is *'Incident first-responder duties.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `OpsBreakGlass` in `KoreCard (teller operations)`

**Scenario brief.** A `OpsBreakGlass` operation in `KoreCard (teller operations)` enters an unexpected state.  The regulatory anchor is *ISO 22301 (Business continuity management)*.  The applicable pillar is *'Teller operations and client-facing conduct.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `OpsReattestation` in `KoreNet.API (operations plane)`

**Scenario brief.** A `OpsReattestation` operation in `KoreNet.API (operations plane)` enters an unexpected state.  The regulatory anchor is *ISO 10002 (Customer complaint handling)*.  The applicable pillar is *'Watch rotation and fatigue management.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `OperationalCapacityBudget` in `OmniView`

**Scenario brief.** A `OperationalCapacityBudget` operation in `OmniView` enters an unexpected state.  The regulatory anchor is *FCA / FINRA conduct of business rules*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `WatchIncidentRegister` in `KorePulse`

**Scenario brief.** A `WatchIncidentRegister` operation in `KorePulse` enters an unexpected state.  The regulatory anchor is *OSH / ILO guidelines on shift work*.  The applicable pillar is *'Line-operator entitlement and scope.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `RoleClaim (OPS)` in `KoreCard (teller operations)`

**Scenario brief.** A `RoleClaim (OPS)` operation in `KoreCard (teller operations)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27035 (Incident management)*.  The applicable pillar is *'Shift handover with sovereign witness.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `ShiftHandoverEnvelope` in `KoreNet.API (operations plane)`

**Scenario brief.** A `ShiftHandoverEnvelope` operation in `KoreNet.API (operations plane)` enters an unexpected state.  The regulatory anchor is *ISO 22301 (Business continuity management)*.  The applicable pillar is *'Runbook execution under LICK-signed persona.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `LineRunbookEnvelope` in `OmniView`

**Scenario brief.** A `LineRunbookEnvelope` operation in `OmniView` enters an unexpected state.  The regulatory anchor is *ISO 10002 (Customer complaint handling)*.  The applicable pillar is *'Incident first-responder duties.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `FirstResponderDossier` in `KorePulse`

**Scenario brief.** A `FirstResponderDossier` operation in `KorePulse` enters an unexpected state.  The regulatory anchor is *FCA / FINRA conduct of business rules*.  The applicable pillar is *'Teller operations and client-facing conduct.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `TellerSession` in `KoreCard (teller operations)`

**Scenario brief.** A `TellerSession` operation in `KoreCard (teller operations)` enters an unexpected state.  The regulatory anchor is *OSH / ILO guidelines on shift work*.  The applicable pillar is *'Watch rotation and fatigue management.'*.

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

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Operative Family operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
