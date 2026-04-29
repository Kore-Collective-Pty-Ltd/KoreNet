# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Validator Operations Engineer credential (`KN-E-DLT-VO`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Validator Operations track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `GenesisPipeline`: Incident Response

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `GenesisPipeline`

**Scenario.** A production operator invokes ``GenesisPipeline`` in ``KoreChain.Validators`` during a live settlement window. Midway through the operation, ``KoreChain`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``GenesisPipeline`` has entered an inconsistent state. ``KoreChain.Validators`` shows `state_code=1` (ACCEPTED) but ``KoreChain`` shows the corridor as `state_code=0` (REJECTED). Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** BIS Principles for Financial Market Infrastructures. Doctrinal pillar: *'Genesis pipeline — stage-gated validator activation.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``GenesisPipeline`` and ``ValidatorKeyHierarchy``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreChain.Validators`` and ``KoreChain`` require a Sovereign Auditor?
- What regulatory anchor (BIS Principles for Financial Market Infrastructures) requires you to preserve state during reconciliation?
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


### C-02 — `ValidatorKeyHierarchy`: Anchor Gap Remediation

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `ValidatorKeyHierarchy`

**Scenario.** An audit inspection reveals that 12 ``ValidatorKeyHierarchy`` records in ``KoreChain`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** MAS Notice PSN02 (PT & DPT operators). Doctrinal pillar: *'BFT quorum maths and threshold-signature operation.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``ValidatorKeyHierarchy`` anchoring?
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


### C-03 — `BFTQuorum`: Corridor Onboarding Gate

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreMesh (validator transport)` | **Concept.** `BFTQuorum`

**Scenario.** A new corridor is being onboarded for the Validator Operations track. The ``BFTQuorum`` configuration in ``KoreMesh (validator transport)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``BFTQuorum`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** ISO/IEC 27035 (Incident management). Doctrinal pillar: *'Epoch rotation and key hygiene.'*.

**Model defence path.** (1) Refuse the test operation until the ``BFTQuorum`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``EpochRotation`` configuration review, regulatory anchor mapping (ISO/IEC 27035 (Incident management)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``BFTQuorum`` configuration?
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


### C-04 — `EpochRotation`: Sequence Anomaly

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `EpochRotation`

**Scenario.** A ``SlashingLedger`` event is received from ``KoreChain`` that was not preceded by the expected ``EpochRotation`` event from ``KoreChain.Validators``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreChain`` has accepted the ``SlashingLedger`` event. ``KoreChain.Validators`` has no corresponding ``EpochRotation`` record.

**Regulatory context.** SOC 2 Type II. Doctrinal pillar: *'Slashing conditions and forfeiture ledger.'*.

**Model defence path.** (1) Flag the ``SlashingLedger`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreChain.Validators`` logs for the missing ``EpochRotation`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``EpochRotation`` precede ``SlashingLedger`` in the sovereign state machine?
- What regulatory obligation (SOC 2 Type II) requires you to flag the anomaly?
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


### C-05 — `SlashingLedger`: Re-attestation Gap

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `SlashingLedger`

**Scenario.** A Sovereign Auditor inspection reveals that the ``SlashingLedger`` rubric in ``KoreChain`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** IOSCO Principles for the oversight of ETN/ETP markets. Doctrinal pillar: *'Validator observability — DriftScore, QuestLedger.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``SlashingLedger``. (3) Compile evidence of all operations on ``KoreChain`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``SlashingLedger`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``SlashingLedger`` re-attestation?
- Which regulatory anchor (IOSCO Principles for the oversight of ETN/ETP markets) requires regular re-attestation?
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


### C-06 — `DoubleSignGuard`: Evidence Chain Corruption

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreMesh (validator transport)` | **Concept.** `DoubleSignGuard`

**Scenario.** A ``DoubleSignGuard`` evidence chain in ``KoreMesh (validator transport)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO/IEC 27035 (Incident management). Doctrinal pillar: *'Disaster recovery with deterministic replay.'*.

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


### C-07 — `SafetyLivenessPair`: Regulatory Escalation

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `SafetyLivenessPair`

**Scenario.** A regulator requests a full audit trail of all ``SafetyLivenessPair`` operations on corridor `validator-operations` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreChain.Validators`` audit trail has 14,200 records covering the period.

**Regulatory context.** BIS Principles for Financial Market Infrastructures. Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``SafetyLivenessPair`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreChain.Validators`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (BIS Principles for Financial Market Infrastructures) governs the regulator's request?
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


### C-08 — `ValidatorDossier`: Sovereign Intervention Request

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `ValidatorDossier`

**Scenario.** A ``ValidatorDossier`` operation in ``KoreChain`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** MAS Notice PSN02 (PT & DPT operators). Doctrinal pillar: *'BFT quorum maths and threshold-signature operation.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under MAS Notice PSN02 (PT & DPT operators).

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``ValidatorDossier``?
- What regulatory obligation (MAS Notice PSN02 (PT & DPT operators)) applies to a sovereign intervention?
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


### C-09 — `AttestationGossip`: Cross-Module Atomicity Failure

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreMesh (validator transport)` | **Concept.** `AttestationGossip`

**Scenario.** A cross-module operation requires ``AttestationGossip`` in ``KoreMesh (validator transport)`` and ``ConsensusReplay`` in ``KoreChain.Validators`` to complete atomically. ``KoreMesh (validator transport)`` succeeds; ``KoreChain.Validators`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** ISO/IEC 27035 (Incident management). Doctrinal pillar: *'Epoch rotation and key hygiene.'*.

**Model defence path.** (1) Flag the ``AttestationGossip`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreChain.Validators`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (ISO/IEC 27035 (Incident management)) requires cross-module atomicity?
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


### C-10 — `ConsensusReplay`: Quorum Dispute

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `ConsensusReplay`

**Scenario.** The Validator Operations track's witness committee cannot reach quorum: two of five witnesses are offline. A ``ConsensusReplay`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``ConsensusReplay`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** SOC 2 Type II. Doctrinal pillar: *'Slashing conditions and forfeiture ledger.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under SOC 2 Type II.

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Validator Operations witness committee?
- What regulatory obligation (SOC 2 Type II) applies when a quorum gap suspends operations?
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

*Self-study cases are not graded but may be discussed in the viva. Engineer-level candidates are expected to trace state machines, specify corrective engineering actions, and provide production-faithful artefact analysis.*

### C-11 — Self-Study: `CheckpointManifest` in `KoreChain`

**Track.** Validator Operations | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `CheckpointManifest`

**Scenario.** The `CheckpointManifest` for epoch 55 is written to KoreChain and anchored. A QuestLedger review three days later reveals that three validators (V-005, V-011, V-022) had DriftScore readings above the alert threshold at checkpoint creation but no QuestLedger entries were raised. The observability automation pipeline is suspected of a silent-drop defect. An IOSCO inspection report has cited the gap.

**Candidate brief.** You are the engineer responsible for the observability automation pipeline. The IOSCO inspector requires a root-cause analysis, a corrected evidence package, and a remediation design. Trace the QuestLedger raise path to identify the silent drop.

**Regulatory context.** IOSCO Principles for the oversight of ETN/ETP markets. Doctrinal pillar: *'Validator observability — DriftScore, QuestLedger.'*

**Model defence path.** (1) Pull the DriftScore event stream for V-005, V-011, V-022 at epoch 55 boundary — confirm the threshold-breach events were emitted by the DriftScore monitor. (2) Trace the DriftScore-to-QuestLedger raise pipeline: identify at which pipeline stage the events were dropped (event bus, QuestLedger write handler, or anchor queue). (3) Retrieve the `CheckpointManifest` anchor proof from KoreChain to confirm the canonical validator set; cross-reference against QuestLedger to confirm the entries are genuinely absent. (4) Open a Sentinel `CASE_ELEVATED` with the pipeline trace log, the DriftScore event stream, and the QuestLedger audit log. (5) Engineer the retroactive QuestLedger writes (if permitted under the `SovereignIntervention` clearance) using the event timestamps from the original DriftScore stream — do not fabricate timestamps. (6) Implement a pipeline monitoring fix: add a dead-letter queue alert to catch future silent drops; validate with a test DriftScore breach event before deploying to production.

**Panel brief — targeted questions.**

- Describe the engineering architecture of the DriftScore-to-QuestLedger raise pipeline. At which stage could a silent drop occur?
- If the QuestLedger entries are written retroactively, which `state_code` do they receive, and what authorisation is required?
- Design a monitoring check that would detect a silent-drop defect in the observability pipeline within one epoch boundary cycle.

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


### C-12 — Self-Study: `BondSlashSchedule` in `KoreMesh (validator transport)`

**Scenario brief.** A `BondSlashSchedule` operation in `KoreMesh (validator transport)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27035 (Incident management)*.  The applicable pillar is *'Disaster recovery with deterministic replay.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `FinalityCertificate` in `KoreChain.Validators`

**Scenario brief.** A `FinalityCertificate` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *BIS Principles for Financial Market Infrastructures*.  The applicable pillar is *'Genesis pipeline — stage-gated validator activation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `ValidatorUptimeSLO` in `KoreChain`

**Scenario brief.** A `ValidatorUptimeSLO` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *MAS Notice PSN02 (PT & DPT operators)*.  The applicable pillar is *'BFT quorum maths and threshold-signature operation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `EpochRetroAttestation` in `KoreMesh (validator transport)`

**Scenario brief.** A `EpochRetroAttestation` operation in `KoreMesh (validator transport)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27035 (Incident management)*.  The applicable pillar is *'Epoch rotation and key hygiene.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `GenesisPipeline` in `KoreChain.Validators`

**Scenario brief.** A `GenesisPipeline` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *BIS Principles for Financial Market Infrastructures*.  The applicable pillar is *'Genesis pipeline — stage-gated validator activation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `ValidatorKeyHierarchy` in `KoreChain`

**Scenario brief.** A `ValidatorKeyHierarchy` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *MAS Notice PSN02 (PT & DPT operators)*.  The applicable pillar is *'BFT quorum maths and threshold-signature operation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `BFTQuorum` in `KoreMesh (validator transport)`

**Scenario brief.** A `BFTQuorum` operation in `KoreMesh (validator transport)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27035 (Incident management)*.  The applicable pillar is *'Epoch rotation and key hygiene.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `EpochRotation` in `KoreChain.Validators`

**Scenario brief.** A `EpochRotation` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *SOC 2 Type II*.  The applicable pillar is *'Slashing conditions and forfeiture ledger.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `SlashingLedger` in `KoreChain`

**Scenario brief.** A `SlashingLedger` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *IOSCO Principles for the oversight of ETN/ETP markets*.  The applicable pillar is *'Validator observability — DriftScore, QuestLedger.'*.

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

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Validator Operations operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
