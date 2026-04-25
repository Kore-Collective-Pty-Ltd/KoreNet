# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreBridge` | **Concept.** `HTLC`

**Scenario.** A production operator invokes ``HTLC`` in ``KoreBridge`` during a live settlement window. Midway through the operation, ``KoreVault`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``HTLC`` has entered an inconsistent state. ``KoreBridge`` shows `state_code=2` but ``KoreVault`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreVault` | **Concept.** `SwapProposal`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `BridgeCustodyKey`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreNation (corridor plane)` | **Concept.** `ClaimProofWindow`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreBridge` | **Concept.** `ReentrancyGuard`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreVault` | **Concept.** `SovereignIntervention`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `BridgeInventory`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreNation (corridor plane)` | **Concept.** `SwapTelemetry`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreBridge` | **Concept.** `PartialFillBuffer`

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

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreVault` | **Concept.** `FeeRouter`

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

*End of case defence scenarios.*
