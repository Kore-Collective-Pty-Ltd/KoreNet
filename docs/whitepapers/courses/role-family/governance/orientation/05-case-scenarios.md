# Role Family — Governance Family — Orientation (KN-RF-GOV) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the Role Family Governance Family Orientation credential (`KN-RF-GOV`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Governance Family track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `RoleClaim (GOV)`: Incident Response

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreNation (governance fabric)` | **Concept.** `RoleClaim (GOV)`

**Scenario.** A production operator invokes ``RoleClaim (GOV)`` in ``KoreNation (governance fabric)`` during a live settlement window. Midway through the operation, ``KoreID (governance plane)`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``RoleClaim (GOV)`` has entered an inconsistent state. ``KoreNation (governance fabric)`` shows `state_code=1` but ``KoreID (governance plane)`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** OECD Principles of Corporate Governance. Doctrinal pillar: *'Sovereign doctrine authoring and ratification.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``RoleClaim (GOV)`` and ``DoctrineEnvelope``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreNation (governance fabric)`` and ``KoreID (governance plane)`` require a Sovereign Auditor?
- What regulatory anchor (OECD Principles of Corporate Governance) requires you to preserve state during reconciliation?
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


### C-02 — `DoctrineEnvelope`: Anchor Gap Remediation

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreID (governance plane)` | **Concept.** `DoctrineEnvelope`

**Scenario.** An audit inspection reveals that 12 ``DoctrineEnvelope`` records in ``KoreID (governance plane)`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** Basel Committee — Corporate governance principles for banks. Doctrinal pillar: *'Bond of Honour issuance, retention, and revocation.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``DoctrineEnvelope`` anchoring?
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


### C-03 — `SovereignQuorum`: Corridor Onboarding Gate

**Track.** Governance Family | **Level.** Orientation | **Module.** `Sentinel (enforcement lane)` | **Concept.** `SovereignQuorum`

**Scenario.** A new corridor is being onboarded for the Governance Family track. The ``SovereignQuorum`` configuration in ``Sentinel (enforcement lane)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``SovereignQuorum`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** ISO 37001 (Anti-bribery management). Doctrinal pillar: *'Quorum maths for sovereign approvals.'*.

**Model defence path.** (1) Refuse the test operation until the ``SovereignQuorum`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``BondOfHonour`` configuration review, regulatory anchor mapping (ISO 37001 (Anti-bribery management)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``SovereignQuorum`` configuration?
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


### C-04 — `BondOfHonour`: Sequence Anomaly

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreNation (governance fabric)` | **Concept.** `BondOfHonour`

**Scenario.** A ``AppealDossier`` event is received from ``KoreID (governance plane)`` that was not preceded by the expected ``BondOfHonour`` event from ``KoreNation (governance fabric)``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreID (governance plane)`` has accepted the ``AppealDossier`` event. ``KoreNation (governance fabric)`` has no corresponding ``BondOfHonour`` record.

**Regulatory context.** ISO 37301 (Compliance management). Doctrinal pillar: *'Appeals and Bond Court procedure.'*.

**Model defence path.** (1) Flag the ``AppealDossier`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreNation (governance fabric)`` logs for the missing ``BondOfHonour`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``BondOfHonour`` precede ``AppealDossier`` in the sovereign state machine?
- What regulatory obligation (ISO 37301 (Compliance management)) requires you to flag the anomaly?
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


### C-05 — `AppealDossier`: Re-attestation Gap

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreID (governance plane)` | **Concept.** `AppealDossier`

**Scenario.** A Sovereign Auditor inspection reveals that the ``AppealDossier`` rubric in ``KoreID (governance plane)`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** UN Convention against Corruption. Doctrinal pillar: *'Treaty making with external sovereign partners.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``AppealDossier``. (3) Compile evidence of all operations on ``KoreID (governance plane)`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``AppealDossier`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``AppealDossier`` re-attestation?
- Which regulatory anchor (UN Convention against Corruption) requires regular re-attestation?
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


### C-06 — `RatificationLedger`: Evidence Chain Corruption

**Track.** Governance Family | **Level.** Orientation | **Module.** `Sentinel (enforcement lane)` | **Concept.** `RatificationLedger`

**Scenario.** A ``RatificationLedger`` evidence chain in ``Sentinel (enforcement lane)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** OECD Principles of Corporate Governance. Doctrinal pillar: *'Governance transparency and public ledger posture.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (OECD Principles of Corporate Governance) applies to evidence chain integrity?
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


### C-07 — `TreatyInstrument`: Regulatory Escalation

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreNation (governance fabric)` | **Concept.** `TreatyInstrument`

**Scenario.** A regulator requests a full audit trail of all ``TreatyInstrument`` operations on corridor `governance` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreNation (governance fabric)`` audit trail has 14,200 records covering the period.

**Regulatory context.** Basel Committee — Corporate governance principles for banks. Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``TreatyInstrument`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreNation (governance fabric)`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (Basel Committee — Corporate governance principles for banks) governs the regulator's request?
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


### C-08 — `GovernanceBallot`: Sovereign Intervention Request

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreID (governance plane)` | **Concept.** `GovernanceBallot`

**Scenario.** A ``GovernanceBallot`` operation in ``KoreID (governance plane)`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** ISO 37001 (Anti-bribery management). Doctrinal pillar: *'Sovereign doctrine authoring and ratification.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under ISO 37001 (Anti-bribery management).

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``GovernanceBallot``?
- What regulatory obligation (ISO 37001 (Anti-bribery management)) applies to a sovereign intervention?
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


### C-09 — `RevocationDecree`: Cross-Module Atomicity Failure

**Track.** Governance Family | **Level.** Orientation | **Module.** `Sentinel (enforcement lane)` | **Concept.** `RevocationDecree`

**Scenario.** A cross-module operation requires ``RevocationDecree`` in ``Sentinel (enforcement lane)`` and ``ConsentOfTheGoverned`` in ``KoreNation (governance fabric)`` to complete atomically. ``Sentinel (enforcement lane)`` succeeds; ``KoreNation (governance fabric)`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** ISO 37301 (Compliance management). Doctrinal pillar: *'Bond of Honour issuance, retention, and revocation.'*.

**Model defence path.** (1) Flag the ``RevocationDecree`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreNation (governance fabric)`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (ISO 37301 (Compliance management)) requires cross-module atomicity?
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


### C-10 — `ConsentOfTheGoverned`: Quorum Dispute

**Track.** Governance Family | **Level.** Orientation | **Module.** `KoreNation (governance fabric)` | **Concept.** `ConsentOfTheGoverned`

**Scenario.** The Governance Family track's witness committee cannot reach quorum: two of five witnesses are offline. A ``ConsentOfTheGoverned`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``ConsentOfTheGoverned`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** UN Convention against Corruption. Doctrinal pillar: *'Quorum maths for sovereign approvals.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under UN Convention against Corruption.

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Governance Family witness committee?
- What regulatory obligation (UN Convention against Corruption) applies when a quorum gap suspends operations?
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

### C-11 — Self-Study: `GovernanceTransparencyReport` in `KoreID (governance plane)`

**Scenario brief.** A `GovernanceTransparencyReport` operation in `KoreID (governance plane)` enters an unexpected state.  The regulatory anchor is *OECD Principles of Corporate Governance*.  The applicable pillar is *'Appeals and Bond Court procedure.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `EthicsCommitteeManifest` in `Sentinel (enforcement lane)`

**Scenario brief.** A `EthicsCommitteeManifest` operation in `Sentinel (enforcement lane)` enters an unexpected state.  The regulatory anchor is *Basel Committee — Corporate governance principles for banks*.  The applicable pillar is *'Treaty making with external sovereign partners.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `SanctionedActionsLedger` in `KoreNation (governance fabric)`

**Scenario brief.** A `SanctionedActionsLedger` operation in `KoreNation (governance fabric)` enters an unexpected state.  The regulatory anchor is *ISO 37001 (Anti-bribery management)*.  The applicable pillar is *'Governance transparency and public ledger posture.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `PublicRecordBundle` in `KoreID (governance plane)`

**Scenario brief.** A `PublicRecordBundle` operation in `KoreID (governance plane)` enters an unexpected state.  The regulatory anchor is *ISO 37301 (Compliance management)*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `SovereignJudgement` in `Sentinel (enforcement lane)`

**Scenario brief.** A `SovereignJudgement` operation in `Sentinel (enforcement lane)` enters an unexpected state.  The regulatory anchor is *UN Convention against Corruption*.  The applicable pillar is *'Sovereign doctrine authoring and ratification.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `RoleClaim (GOV)` in `KoreNation (governance fabric)`

**Scenario brief.** A `RoleClaim (GOV)` operation in `KoreNation (governance fabric)` enters an unexpected state.  The regulatory anchor is *OECD Principles of Corporate Governance*.  The applicable pillar is *'Bond of Honour issuance, retention, and revocation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `DoctrineEnvelope` in `KoreID (governance plane)`

**Scenario brief.** A `DoctrineEnvelope` operation in `KoreID (governance plane)` enters an unexpected state.  The regulatory anchor is *Basel Committee — Corporate governance principles for banks*.  The applicable pillar is *'Quorum maths for sovereign approvals.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `SovereignQuorum` in `Sentinel (enforcement lane)`

**Scenario brief.** A `SovereignQuorum` operation in `Sentinel (enforcement lane)` enters an unexpected state.  The regulatory anchor is *ISO 37001 (Anti-bribery management)*.  The applicable pillar is *'Appeals and Bond Court procedure.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `BondOfHonour` in `KoreNation (governance fabric)`

**Scenario brief.** A `BondOfHonour` operation in `KoreNation (governance fabric)` enters an unexpected state.  The regulatory anchor is *ISO 37301 (Compliance management)*.  The applicable pillar is *'Treaty making with external sovereign partners.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `AppealDossier` in `KoreID (governance plane)`

**Scenario brief.** A `AppealDossier` operation in `KoreID (governance plane)` enters an unexpected state.  The regulatory anchor is *UN Convention against Corruption*.  The applicable pillar is *'Governance transparency and public ledger posture.'*.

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

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Governance Family operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
