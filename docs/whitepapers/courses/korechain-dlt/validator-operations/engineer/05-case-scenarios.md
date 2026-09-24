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
---

## 8. Extended Self-Study Cases (C-21 — C-23)

The following three cases are provided for extended self-study. They reflect composite incidents drawn from multiple real operational contexts and require the candidate to exercise integration-level judgement across all competency domains.

---

### C-21: The Cascading Bond Signal Failure

**Background**

A KoreChain production node serving a mid-tier validator experiences an outage of its NTP synchronisation daemon. The validator's internal clock drifts by 47 seconds over a 12-hour period. Because the bond signal emission logic uses local system time, bond signals begin emitting outside the expected 120-second cadence. After 8 hours, three consecutive bond signals arrive at intervals of 934 seconds, 941 seconds, and 928 seconds — all above the 900-second SLO threshold. The monitoring system raises three SL-04 BondSignalLapse alerts in rapid succession.

**Complicating factor**

The engineer on duty receives the first alert while executing a scheduled epoch key rotation. The rotation window is 90 seconds from the epoch boundary. The engineer faces an immediate choice between abandoning the rotation — which would trigger SL-02 EpochKeyLapse — or continuing the rotation while the BondSignalLapse alerts accumulate.

**Primary challenge**

Describe the decision framework the engineer applies in the first 90 seconds after the first SL-04 alert arrives during the rotation window. Identify which SLO breach is more consequential from a sovereign doctrine perspective and justify that classification with reference to the Bond of Honour standard and the slashing condition registry.

**Regulatory overlay**

The validator is operated under MAS Notice PSN02. Identify whether the cascading bond signal failure constitutes a material operational event requiring regulatory notification. State the notification decision-making chain and the evidence artefacts that must accompany any notification.

**Resolution and evidence**

After the rotation completes successfully, the engineer opens separate incident cases for SL-04 and investigates the NTP daemon failure. Describe the preservation, analysis, and disposition phases for this incident. Specify which evidence artefacts must be anchored on KoreChain and within what time SLOs each must be submitted.

**Assessment rubric**

| Dimension | Excellent | Competent | Developing |
|---|---|---|---|
| Decision framework articulation | Correctly identifies priority; applies sovereign doctrine | Correctly identifies priority without doctrine reference | Confuses priority; incomplete rationale |
| Regulatory overlay analysis | Correctly identifies PSN02 trigger; names chain | Correctly identifies trigger; chain partially complete | Misidentifies trigger or omits chain |
| Evidence anchoring specification | All artefacts named with correct time SLOs | Most artefacts named; minor SLO errors | Significant artefacts missing |
| Causal root cause depth | NTP root cause fully traced to bond logic | Root cause identified; incomplete trace | Root cause not identified |

---

### C-22: The Double-Validator Key Rotation Collision

**Background**

Two validators in the same quorum — Validator A and Validator B — have epoch signing keys derived from the same sovereign root key material due to a misconfiguration in the HSM provisioning script. The misconfiguration went undetected during onboarding because the quorum verification procedure only checks that each validator's public key is unique at the public-key level; it does not check derivation lineage. Both validators successfully attest blocks for three consecutive epochs before a third-party sovereign auditor, performing a dossier review, notices that the derivation salt for both validators resolves to the same intermediate HKDF value.

**Primary challenge**

Classify this finding under the SL-code registry. Identify all validators and all epochs affected by the shared derivation salt. Describe the immediate operational response, including which validator operations must be halted and in which order. Identify the Board notification triggers that apply.

**Complicating factor**

Validator A has an active attestation quest in the current epoch. Halting it immediately will cause an SL-05 AttestationAbsence for the current epoch. Describe how the engineer navigates the obligation to halt versus the attestation obligation, and identify which sovereign doctrine takes precedence.

**Regulatory overlay**

Under BIS PFMI Principle 8, consider whether any settled transactions attested by Validator A or Validator B during the three affected epochs are at risk. Explain why the KoreChain settlement finality guarantee is or is not compromised by the shared derivation salt, and specify the evidence required to demonstrate that settlement finality was preserved.

**Resolution and evidence**

Describe the remediation pathway for re-provisioning both validators with correctly isolated key derivation lineages. Specify the re-attestation obligations for both validators before they may return to active quorum participation.

**Assessment rubric**

| Dimension | Excellent | Competent | Developing |
|---|---|---|---|
| SL-code classification | Correct code(s) identified with full rationale | Correct code(s); partial rationale | Incorrect classification |
| Halt order and doctrine | Correct halt order; sovereignty doctrine cited | Correct halt; doctrine absent | Incorrect halt order |
| Settlement finality analysis | Correctly exonerates or implicates with evidence chain | Correct conclusion; evidence chain incomplete | Incorrect conclusion |
| Remediation pathway | Complete; re-attestation obligations fully specified | Mostly complete; minor gaps | Incomplete pathway |

---

### C-23: The Deterministic Replay Divergence

**Background**

Following a planned disaster recovery test, the engineering team executes a deterministic replay from the most recent genesis snapshot. The replay processes 12 epochs successfully. On epoch 13, the replay engine produces a state hash that differs from the anchored epoch 13 summary hash by a single bit in the APO state for one account. The account in question had its APO state transition from DEPENDABLE to AVAILABLE during epoch 13. The live chain shows AVAILABLE. The replay shows DEPENDABLE. All other accounts replay correctly.

**Primary challenge**

Classify this discrepancy under the SL-code registry. Describe the four-phase slashing investigation as it applies to a ReplayNonDeterminism finding. Identify the sources of non-determinism that could explain a one-account, one-epoch divergence in the APO state machine, and rank them by likelihood.

**Complicating factor**

The genesis snapshot used for the replay is 47 days old. The team discovers that two protocol patches were applied between the snapshot date and epoch 13 — one affecting the APO DEPENDABLE-to-AVAILABLE transition logic. Identify how this changes the investigation and whether the SL-08 classification stands after the patch history is established.

**Regulatory overlay**

Identify the SOC 2 Type II processing integrity control implications of a confirmed non-deterministic replay. Specify what evidence must be provided to the SOC 2 auditor and what remediation steps are required before the next audit period.

**Resolution and evidence**

Describe the full evidence bundle that must be assembled and anchored at the conclusion of the investigation, regardless of whether the outcome is confirmed SL-08, false positive, or protocol-patch-explained divergence. Specify the minimum retention period for all artefacts.

**Assessment rubric**

| Dimension | Excellent | Competent | Developing |
|---|---|---|---|
| SL-08 classification and conditioning | Correctly classifies; correctly conditions on patch history | Classifies; conditioning incomplete | Misclassifies |
| Non-determinism sources | Four or more plausible sources ranked correctly | Two or three sources; ranking reasonable | One source or no ranking |
| SOC 2 implications | Fully specified with evidence artefacts and remediation | Mostly complete; evidence partially specified | Incomplete or incorrect |
| Evidence bundle specification | All artefacts named; retention periods correct | Most artefacts; minor retention errors | Significant gaps |

---

### C-24: The Cross-Epoch Evidence Gap

**Background**

A Validator Operations Engineer undergoes a 24-month full re-attestation. During the evidence review, the Board of Examiners discovers that the epoch lifecycle evidence for a 47-day window — spanning three full epochs — is missing from the validator dossier. The Engineer claims the evidence was anchored but the anchor proofs cannot be located. The KoreChain anchor search tool finds no transaction corresponding to the claimed epoch summaries for those three epochs. The evidence gap spans a period during which the Engineer was on approved leave and a temporary substitute validator was in operation.

**Primary challenge**

Classify the evidence gap under the sovereign evidence policy and identify whether the missing anchor proofs constitute a compliance finding, a slashing condition, or both. Describe the investigation procedure the Board of Examiners would follow to determine whether the evidence was never anchored, was anchored under an incorrect key reference, or was deliberately omitted.

**Complicating factor**

The temporary substitute validator was operated by a different credentialled Engineer. That Engineer's dossier contains epoch summaries for the same three epochs — but the quorum configuration during those epochs included both the primary validator and the substitute. Identify how the investigation uses the substitute Engineer's records and what obligations the primary Engineer bears for the temporary operator's evidence.

**Regulatory overlay**

Under the SOC 2 Type II availability and processing integrity controls, identify whether the 47-day evidence gap constitutes a control failure. Specify what the organisation must report to the SOC 2 auditor and what remediation evidence must be provided before the next audit period closes.

**Resolution and evidence**

Describe the outcome pathways: (a) evidence was anchored under an incorrect key reference and can be recovered; (b) evidence was never anchored due to a tooling defect; and (c) evidence was deliberately omitted. For each pathway, specify the consequence for the primary Engineer's credential, the documentation required, and the re-attestation implications.

**Assessment rubric**

| Dimension | Excellent | Competent | Developing |
|---|---|---|
| Gap classification | Correctly classifies across policy and SL registry | Correctly classifies under one framework | Misclassifies |
| Investigation procedure | All three pathways described with decision logic | Two pathways; decision logic incomplete | One pathway or no decision logic |
| SOC 2 analysis | Control failure correctly identified; remediation specified | Failure identified; remediation partial | Failure not identified |
| Outcome consequences | All three outcomes fully specified for credential | Two outcomes complete | One outcome or significant gaps |

---

## 9. Faculty Guidance for Extended Cases

The extended self-study cases C-21 through C-24 are designed for candidates who have completed the active case series and seek preparation beyond the minimum examination standard. Faculty may use these cases as live viva scenarios for distinction-level candidates. Each case requires the candidate to reason under genuine ambiguity — the complicating factors are not resolvable by citing a single policy rule, but require the integration of multiple sovereign doctrine elements.

When using these cases in a live viva, the examiner presents the background and primary challenge, then withholds the complicating factor until the candidate has committed to an initial position. Introducing the complicating factor tests whether the candidate can revise a well-reasoned position in response to new information — a core competency of the Engineer tier that is difficult to assess in a written examination format.

---

## 10. Examination Preparation Cross-Reference

### 10.1 Case-to-examination section mapping

The table below maps each case in this casebook to the corresponding examination section in the Engineer Paper 1 and Paper 2 mock examinations. Candidates are advised to complete the relevant examination sections before attempting the corresponding case defence, so that the case defence experience consolidates knowledge already applied in structured examination conditions.

| Case identifier | Topic area | Mock exam section | Paper |
|---|---|---|---|
| C-01 | Epoch lifecycle initiation | Section A Q1–3; Section B Q11–12 | Paper 1 |
| C-02 | Slashing condition SL-01 DoubleSign | Section B Q13; Section C Exhibit 2 | Paper 1 |
| C-03 | BFT quorum threshold breach | Section B Q14–15; Section D Essay 1 | Paper 1 |
| C-04 | Evidence anchoring SLO breach | Section A Q4–6; Section C Exhibit 3 | Paper 1 |
| C-05 | Epoch key rotation race condition | Section B Q16–17; Section D Essay 2 | Paper 1 |
| C-06 | Bond signal gap — SL-04 | Section A Q7–9; Section C Exhibit 4 | Paper 2 |
| C-07 | Regulatory notification — PSN02 | Section B Q18–19; Section D Essay 3 | Paper 2 |
| C-08 | APO state machine analysis | Section A Q10–12; Section C Exhibit 5 | Paper 2 |
| C-09 | Dossier staleness — SL-03 | Section B Q20–22; Section C Exhibit 6 | Paper 2 |
| C-10 | Disaster recovery replay | Section B Q23–24; Section D Essay 4 | Paper 2 |
| C-21 | Cascading bond signal failure | Section B Q14–15; Section D Essay 1 | Paper 2 |
| C-22 | Double-validator key collision | Section B Q16–17; Section D Essay 2 | Paper 2 |
| C-23 | Deterministic replay divergence | Section B Q18–20; Section D Essay 3 | Paper 2 |
| C-24 | Cross-epoch evidence gap | Section C Exhibit 5–6; Section D Essay 4 | Paper 2 |

### 10.2 Sovereign doctrine integration checklist

Before each case defence viva, the candidate reviews the following sovereign doctrine elements and confirms they can articulate each one without reference to notes:

1. The four APO states and the transition rules governing each progression.
2. The BFT quorum formula and the minimum quorum required for a network of seven validators.
3. The ten SL-codes, their triggering conditions, and the consequences of each under the Bond of Honour standard.
4. The epoch key rotation procedure including the 90-second SLO and the zeroisation requirement.
5. The five-year evidence retention minimum and the anchor cadence SLO.
6. The regulatory notification chain under MAS Notice PSN02 and BIS PFMI Principle 8.
7. The four phases of the slashing investigation procedure.
8. The three tiers of the ValidatorKeyHierarchy and the derivation method for each tier.
9. The SOC 2 Type II controls relevant to Validator Operations and their audit evidence requirements.
10. The re-attestation schedule for the Engineer credential including the 24-month full renewal cycle.

A candidate who cannot articulate any one of these elements without reference to notes is not prepared for the viva component of the Engineer examination.

### 10.3 Recommended self-study sequence

The following self-study sequence is recommended for candidates preparing for the Engineer credential examination. The sequence interleaves handbook study, laboratory practice, and case defence preparation in a deliberate order designed to build and consolidate competency incrementally.

**Weeks 1–2: Foundation modules**
Complete §§1–4 of the Engineer Handbook (KN-CM-DLT-VO-EN-002). Complete Laboratory Exercises 1 and 2 from the Lab Runbook. Review Cases C-01 and C-02 without reference to the assessment rubrics.

**Weeks 3–4: Epoch management and key hierarchy**
Complete §§5–7 of the Engineer Handbook. Complete Laboratory Exercises 3 and 4. Review Cases C-03, C-04, and C-05. Attempt Paper 1 Section A of the mock examination.

**Weeks 5–6: Slashing conditions and incident management**
Complete §§8–12 of the Engineer Handbook. Complete Laboratory Exercises 5 and 6. Review Cases C-06, C-07, and C-08. Attempt Paper 1 Sections B and C of the mock examination.

**Weeks 7–8: Regulatory compliance and evidence management**
Complete §§13–16 of the Engineer Handbook. Complete Laboratory Exercise 7. Review Cases C-09 and C-10. Attempt Paper 1 Section D and full Paper 2 of the mock examination.

**Weeks 9–10: Integration and extended cases**
Review all ten SL-codes and the Bond of Honour standard against the full slashing condition registry. Complete Laboratory Exercise 8. Attempt extended self-study Cases C-21 through C-24 under timed conditions. Conduct a self-assessment against the Sovereign Doctrine Integration Checklist in §10.2 of this casebook.

**Weeks 11–12: Final preparation**
Review all examination sections where mock examination scores fell below 60%. Conduct a full timed practice viva with a study partner, using a case from the casebook that was not previously attempted. Review all artefact types, SLOs, and regulatory instruments without reference to notes. Submit any outstanding laboratory exercises for faculty review.

### 10.4 Casebook limitations

This casebook presents scenarios that, while production-faithful, are necessarily simplified for educational purposes. In live operations, scenarios are rarely isolated; a bond signal gap may co-occur with an epoch rotation, and a dossier review finding may surface during an active quorum recovery event. The candidate who performs well in the Engineer examination is the candidate who treats each case as one instance of a broader operational reality, not as a self-contained puzzle.

### 10.5 Evidence anchoring practice

Candidates are strongly encouraged to practise the evidence anchoring sequence for each case before the examination. For each case in this casebook, the candidate should: (1) identify all required evidence artefacts by type; (2) state the KoreChain anchor transaction structure for each artefact; (3) state the applicable SLO for anchor submission; and (4) describe the escalation pathway if the SLO cannot be met due to a technical failure.

This anchoring practice reinforces the procedural knowledge tested in Section C of both examination papers and in the laboratory exercise submissions. Candidates who can perform the anchoring sequence fluently under timed conditions consistently outperform candidates who can describe the theory but have not practised the procedural steps.

### 10.6 Common examination errors to avoid

Faculty analysis of prior Engineer cohorts has identified the following recurring errors in examination and viva performance. Candidates are advised to review this list actively.

1. Applying the BFT quorum formula with rounding down rather than ceiling division. The correct formula is Q = ⌈ 2N/3 ⌉ + 1.
2. Citing SL-03 DossierStaleness when the correct classification is SL-04 BondSignalLapse, or vice versa. These are distinct slashing conditions with different triggering conditions and evidence requirements.
3. Omitting the zeroisation requirement when describing epoch key rotation. Zeroisation of the prior epoch signing key is a mandatory step with a 300-second SLO.
4. Confusing DEPENDABLE and AVAILABLE APO states. DEPENDABLE is APO state 2; AVAILABLE is APO state 3. AVAILABLE is required before a balance is SPENDABLE.
5. Failing to name the regulatory instrument when stating a compliance finding. Stating that a notification is required is insufficient; the candidate must name the instrument — for example, MAS Notice PSN02 or BIS PFMI Principle 8.
6. Treating a false-positive slashing alert as a completed SL-code finding. A finding is not confirmed until the four-phase slashing investigation concludes.

### 10.7 Viva preparation checklist

In the two weeks before the viva examination, the candidate completes the following preparation steps and records completion in their personal study log.

| Preparation step | Target completion |
|---|---|
| Rehearse articulation of all ten SL-codes and their triggering conditions without notes | Day 1 |
| Complete a timed case defence for one case from each thematic group | Days 2–3 |
| Review all applicable regulatory instruments by name and relevant clause | Day 4 |
| Practise the four-phase slashing investigation procedure end-to-end verbally | Day 5 |
| Complete the sovereign doctrine integration checklist (§10.2) without notes | Day 6 |
| Conduct a practice viva with a study partner using a case not previously rehearsed | Day 7 |
| Review laboratory exercise outcomes and identify any evidence anchoring gaps | Days 8–9 |
| Final review of the mock examination sections where scores were below 70% | Days 10–11 |
| Rest and review only the key formula sheet content | Day 12 |

A candidate who completes each step sincerely, and not merely as a checklist exercise, is prepared for the viva component of the Engineer credential examination.

### 10.8 Post-examination reflection

Following the completion of the Engineer credential examination, whether the outcome is a pass or a refer, the candidate is encouraged to conduct a structured post-examination reflection. The reflection addresses: which case defence scenarios were handled with confidence; which sovereign doctrine elements required the most in-examination effort; and which knowledge gaps, if any, were exposed by the examination that were not anticipated during preparation. The reflection is documented by the candidate and, where the outcome is a refer, submitted to the Lead Faculty as part of the remediation plan discussion. Post-examination reflection is not assessed and is not submitted as part of the formal credential process; it is an instrument of professional development that supports continuous competency growth beyond the credential threshold.

### 10.9 Casebook version and applicability

This casebook is issued under document identifier KN-CM-DLT-VO-EN-005, version 1.0, approved 2025-01-01. All cases, assessment rubrics, sovereign doctrine references, regulatory citations, and SLO values in this casebook are current as at the document approval date. Candidates and faculty should confirm with the Lead Faculty that no interim bulletin or errata notice has been issued before the examination date.

Where an interim bulletin supersedes a specific case analysis or regulatory citation in this casebook, the bulletin takes precedence for examination purposes. The Lead Faculty communicates all active bulletins to enrolled candidates no later than 14 days before the scheduled examination date. Candidates who sit the examination without receipt of all active bulletins should notify the Board of Examiners in writing before the examination commences.

### 10.10 Acknowledgement of casebook receipt

Each enrolled candidate acknowledges receipt of this casebook by signing the cohort enrolment declaration held on KoreMesh. The enrolment declaration records: the candidate's full name; the cohort identifier; the document identifier and version number; and the date of receipt. Faculty retain a copy of all signed declarations in the cohort record for a minimum of 2555 days from the cohort close date. The absence of a signed declaration for any enrolled candidate is reported by faculty to the Lead Faculty within five working days of discovery.

Where a candidate declines to sign the acknowledgement declaration, the candidate is not admitted to the examination. The Board of Examiners is notified and records the declination in the credential registry. A candidate who declines and later reconsiders must re-enrol in the next available cohort. Re-enrolment is subject to the standard admission requirements and does not carry forward any credit from the prior enrolment. The re-enrolling candidate acknowledges receipt of the then-current version of this casebook, which may differ from the version in effect at the time of the prior enrolment.

**Table 10.10-A: Evidence retention obligations for casebook acknowledgement records**

| Record type | Minimum retention period | Storage location |
|---|---|---|
| Signed enrolment declaration | 2555 days from cohort close | KoreMesh cohort record |
| Declination notice | 2555 days from cohort close | KoreMesh credential registry |
| Re-enrolment acknowledgement | 2555 days from new cohort close | KoreMesh cohort record |

*End of case defence scenarios.*
