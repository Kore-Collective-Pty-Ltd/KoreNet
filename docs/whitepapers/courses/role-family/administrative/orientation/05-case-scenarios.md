# Role Family — Administrative Family — Orientation (KN-RF-ADM) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the Role Family Administrative Family Orientation credential (`KN-RF-ADM`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Administrative Family track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Records discipline and cryptographic archival.
2. Vendor onboarding with sovereign entitlement binding.
3. Treaty administration and counterparty registry.
4. Separation of duties between ADM and TEC/GOV.
5. Administrative reporting cadence and audit trail.
6. Escalation paths to Sovereign Auditor / Bond Court.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `RoleClaim (ADM)`: Incident Response

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreID (admin plane)` | **Concept.** `RoleClaim (ADM)`

**Scenario.** A production operator invokes ``RoleClaim (ADM)`` in ``KoreID (admin plane)`` during a live settlement window. Midway through the operation, ``KoreNation (administrative fabric)`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``RoleClaim (ADM)`` has entered an inconsistent state. ``KoreID (admin plane)`` shows `state_code=1` but ``KoreNation (administrative fabric)`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** ISO 9001 (Quality management). Doctrinal pillar: *'Records discipline and cryptographic archival.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``RoleClaim (ADM)`` and ``CounterpartyRegistry``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreID (admin plane)`` and ``KoreNation (administrative fabric)`` require a Sovereign Auditor?
- What regulatory anchor (ISO 9001 (Quality management)) requires you to preserve state during reconciliation?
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


### C-02 — `CounterpartyRegistry`: Anchor Gap Remediation

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreNation (administrative fabric)` | **Concept.** `CounterpartyRegistry`

**Scenario.** An audit inspection reveals that 12 ``CounterpartyRegistry`` records in ``KoreNation (administrative fabric)`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** ISO 30301 (Records management). Doctrinal pillar: *'Vendor onboarding with sovereign entitlement binding.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``CounterpartyRegistry`` anchoring?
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


### C-03 — `TreatyManifest`: Corridor Onboarding Gate

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreVault (records)` | **Concept.** `TreatyManifest`

**Scenario.** A new corridor is being onboarded for the Administrative Family track. The ``TreatyManifest`` configuration in ``KoreVault (records)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``TreatyManifest`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** GDPR / POPIA (data protection). Doctrinal pillar: *'Treaty administration and counterparty registry.'*.

**Model defence path.** (1) Refuse the test operation until the ``TreatyManifest`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``VendorOnboardingDossier`` configuration review, regulatory anchor mapping (GDPR / POPIA (data protection)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``TreatyManifest`` configuration?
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


### C-04 — `VendorOnboardingDossier`: Sequence Anomaly

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreID (admin plane)` | **Concept.** `VendorOnboardingDossier`

**Scenario.** A ``RecordsLedger`` event is received from ``KoreNation (administrative fabric)`` that was not preceded by the expected ``VendorOnboardingDossier`` event from ``KoreID (admin plane)``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreNation (administrative fabric)`` has accepted the ``RecordsLedger`` event. ``KoreID (admin plane)`` has no corresponding ``VendorOnboardingDossier`` record.

**Regulatory context.** ISO 27005 (Risk management). Doctrinal pillar: *'Separation of duties between ADM and TEC/GOV.'*.

**Model defence path.** (1) Flag the ``RecordsLedger`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreID (admin plane)`` logs for the missing ``VendorOnboardingDossier`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``VendorOnboardingDossier`` precede ``RecordsLedger`` in the sovereign state machine?
- What regulatory obligation (ISO 27005 (Risk management)) requires you to flag the anomaly?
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


### C-05 — `RecordsLedger`: Re-attestation Gap

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreNation (administrative fabric)` | **Concept.** `RecordsLedger`

**Scenario.** A Sovereign Auditor inspection reveals that the ``RecordsLedger`` rubric in ``KoreNation (administrative fabric)`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** BCBS 230 (Operational risk management). Doctrinal pillar: *'Administrative reporting cadence and audit trail.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``RecordsLedger``. (3) Compile evidence of all operations on ``KoreNation (administrative fabric)`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``RecordsLedger`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``RecordsLedger`` re-attestation?
- Which regulatory anchor (BCBS 230 (Operational risk management)) requires regular re-attestation?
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


### C-06 — `AdministrativeReviewQuorum`: Evidence Chain Corruption

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreVault (records)` | **Concept.** `AdministrativeReviewQuorum`

**Scenario.** A ``AdministrativeReviewQuorum`` evidence chain in ``KoreVault (records)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO 9001 (Quality management). Doctrinal pillar: *'Escalation paths to Sovereign Auditor / Bond Court.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (ISO 9001 (Quality management)) applies to evidence chain integrity?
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


### C-07 — `ConsentRegister`: Regulatory Escalation

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreID (admin plane)` | **Concept.** `ConsentRegister`

**Scenario.** A regulator requests a full audit trail of all ``ConsentRegister`` operations on corridor `administrative` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreID (admin plane)`` audit trail has 14,200 records covering the period.

**Regulatory context.** ISO 30301 (Records management). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``ConsentRegister`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreID (admin plane)`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (ISO 30301 (Records management)) governs the regulator's request?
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


### C-08 — `AdminAttestation`: Sovereign Intervention Request

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreNation (administrative fabric)` | **Concept.** `AdminAttestation`

**Scenario.** A ``AdminAttestation`` operation in ``KoreNation (administrative fabric)`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** GDPR / POPIA (data protection). Doctrinal pillar: *'Records discipline and cryptographic archival.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under GDPR / POPIA (data protection).

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``AdminAttestation``?
- What regulatory obligation (GDPR / POPIA (data protection)) applies to a sovereign intervention?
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


### C-09 — `RetentionSchedule`: Cross-Module Atomicity Failure

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreVault (records)` | **Concept.** `RetentionSchedule`

**Scenario.** A cross-module operation requires ``RetentionSchedule`` in ``KoreVault (records)`` and ``PrivacyImpactAssessment`` in ``KoreID (admin plane)`` to complete atomically. ``KoreVault (records)`` succeeds; ``KoreID (admin plane)`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** ISO 27005 (Risk management). Doctrinal pillar: *'Vendor onboarding with sovereign entitlement binding.'*.

**Model defence path.** (1) Flag the ``RetentionSchedule`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreID (admin plane)`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (ISO 27005 (Risk management)) requires cross-module atomicity?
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


### C-10 — `PrivacyImpactAssessment`: Quorum Dispute

**Track.** Administrative Family | **Level.** Orientation | **Module.** `KoreID (admin plane)` | **Concept.** `PrivacyImpactAssessment`

**Scenario.** The Administrative Family track's witness committee cannot reach quorum: two of five witnesses are offline. A ``PrivacyImpactAssessment`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``PrivacyImpactAssessment`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** BCBS 230 (Operational risk management). Doctrinal pillar: *'Treaty administration and counterparty registry.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under BCBS 230 (Operational risk management).

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Administrative Family witness committee?
- What regulatory obligation (BCBS 230 (Operational risk management)) applies when a quorum gap suspends operations?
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

### C-11 — Self-Study: `VendorRiskScoring` in `KoreNation (administrative fabric)`

**Scenario brief.** A `VendorRiskScoring` operation in `KoreNation (administrative fabric)` enters an unexpected state.  The regulatory anchor is *ISO 9001 (Quality management)*.  The applicable pillar is *'Separation of duties between ADM and TEC/GOV.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `AdminBreakGlass` in `KoreVault (records)`

**Scenario brief.** A `AdminBreakGlass` operation in `KoreVault (records)` enters an unexpected state.  The regulatory anchor is *ISO 30301 (Records management)*.  The applicable pillar is *'Administrative reporting cadence and audit trail.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `RegulatorRegistry` in `KoreID (admin plane)`

**Scenario brief.** A `RegulatorRegistry` operation in `KoreID (admin plane)` enters an unexpected state.  The regulatory anchor is *GDPR / POPIA (data protection)*.  The applicable pillar is *'Escalation paths to Sovereign Auditor / Bond Court.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `BondCourtDossier` in `KoreNation (administrative fabric)`

**Scenario brief.** A `BondCourtDossier` operation in `KoreNation (administrative fabric)` enters an unexpected state.  The regulatory anchor is *ISO 27005 (Risk management)*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `AdminReattestation` in `KoreVault (records)`

**Scenario brief.** A `AdminReattestation` operation in `KoreVault (records)` enters an unexpected state.  The regulatory anchor is *BCBS 230 (Operational risk management)*.  The applicable pillar is *'Records discipline and cryptographic archival.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `RoleClaim (ADM)` in `KoreID (admin plane)`

**Scenario brief.** A `RoleClaim (ADM)` operation in `KoreID (admin plane)` enters an unexpected state.  The regulatory anchor is *ISO 9001 (Quality management)*.  The applicable pillar is *'Vendor onboarding with sovereign entitlement binding.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `CounterpartyRegistry` in `KoreNation (administrative fabric)`

**Scenario brief.** A `CounterpartyRegistry` operation in `KoreNation (administrative fabric)` enters an unexpected state.  The regulatory anchor is *ISO 30301 (Records management)*.  The applicable pillar is *'Treaty administration and counterparty registry.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `TreatyManifest` in `KoreVault (records)`

**Scenario brief.** A `TreatyManifest` operation in `KoreVault (records)` enters an unexpected state.  The regulatory anchor is *GDPR / POPIA (data protection)*.  The applicable pillar is *'Separation of duties between ADM and TEC/GOV.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `VendorOnboardingDossier` in `KoreID (admin plane)`

**Scenario brief.** A `VendorOnboardingDossier` operation in `KoreID (admin plane)` enters an unexpected state.  The regulatory anchor is *ISO 27005 (Risk management)*.  The applicable pillar is *'Administrative reporting cadence and audit trail.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `RecordsLedger` in `KoreNation (administrative fabric)`

**Scenario brief.** A `RecordsLedger` operation in `KoreNation (administrative fabric)` enters an unexpected state.  The regulatory anchor is *BCBS 230 (Operational risk management)*.  The applicable pillar is *'Escalation paths to Sovereign Auditor / Bond Court.'*.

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

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Administrative Family operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
