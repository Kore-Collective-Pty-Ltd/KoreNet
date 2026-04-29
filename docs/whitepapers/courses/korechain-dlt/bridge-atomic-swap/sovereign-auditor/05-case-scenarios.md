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

Self-study cases are not graded but are discussed in the viva. Candidates who have not prepared each case to full defence depth are at a disadvantage when the panel selects from C-11 through C-20 for supplementary questioning. Each case below is presented in full format matching C-01 through C-10.

---

### C-11 — `BridgeAttestation` signing below LICK floor

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `BridgeAttestation`

**Scenario.** During a routine anchor review, you discover that three `BridgeAttestation` records in the Q3 audit period were signed using HMAC-MD5 — an algorithm below the HMAC-SHA256 LICK floor. The records are anchored (anchor timestamps are present and within SLO); the signing algorithm is the sole deficiency. The three records span the period 1–15 July.

**Candidate brief.** You are the Sovereign Auditor conducting the Q3 audit cycle for the Bridge & Atomic Swap corridor. You have identified the LICK-floor violation and must classify the findings, determine the remediation path, and assess whether the three affected records can be accepted as sovereign evidence in any form.

**Regulatory context.** ISO 20022 asset-tokenisation messaging. Doctrinal pillar: *'Evidence integrity — LICK chain sovereignty.'*

**Model defence path.**

1. Classify each record as an INTEGRITY-FAILURE finding at SEV-1 (below-floor signing; INTEGRITY-FAILURE is always SEV-1 regardless of anchor presence).
2. Confirm the anchor timestamps are within SLO — the anchor is not the problem; the signing algorithm is. The ANCHOR-GAP finding does not arise.
3. The three records cannot be accepted as sovereign evidence in their current form. Below-floor signing means the record's integrity cannot be guaranteed to the sovereign standard.
4. The remediation path is: re-sign each record using HMAC-SHA256 or above; produce a new anchor record referencing the re-signed record; retain both the original (deficient) record and the remediated record for seven years with a cross-reference narrative.
5. Notify the Board within 48 hours (SEV-1 finding). Draft the INTEGRITY-FAILURE finding records with precise record IDs, signing algorithm identified, and remediation action.
6. Assess whether the three affected records relate to any swaps in the findings register from other modules. If the `BridgeAttestation` records correspond to swaps already carrying other findings, the compounded risk profile must be noted.

**Panel brief — targeted questions.**

- What is the LICK floor algorithm and what is the sovereign ceiling? Why is the floor set at HMAC-SHA256?
- Can a record anchored within SLO but signed below floor be accepted as evidence in a regulatory inquiry? What does the Sovereign Auditor tell the regulator?
- What is the difference between re-signing a record and revoking a record? Which applies here?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct INTEGRITY-FAILURE classification at SEV-1 with justification | 4 |
| Correct remediation path (re-sign; new anchor; dual retention) | 3 |
| Regulatory anchor applied correctly | 3 |
| Compounding risk assessment noted | 3 |
| Bond of Honour obligations (not accepting deficient evidence) | 2 |
| **Total** | **15** |

---

### C-12 — `CorridorWhitelist` addition without FATF Travel Rule record

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreNation (corridor plane)` | **Concept.** `CorridorWhitelist`

**Scenario.** A new counterparty (`persona:kn:prod:bridge-atomic-swap:counterparty-089`) was added to the CorridorWhitelist on 15 August. The BridgeAuditBundle for Q3 shows 12 cross-border swaps involving this counterparty between 15 August and 30 September. The Travel Rule attachment log shows that all 12 swaps carry beneficiary identity data but zero of the 12 carry originator identity data. The CorridorWhitelist onboarding record is present, but the AML screening flag shows `SCREENING_DEFERRED`.

**Candidate brief.** You are the Sovereign Auditor for Q3. You have identified the Travel Rule gap and the deferred screening anomaly. You must classify the findings, determine the full finding set, and assess the regulatory notification obligation.

**Regulatory context.** FATF Recommendation 16 — Travel Rule (VASP-to-VASP transfers). Doctrinal pillar: *'Defence against re-entrancy and partial-swap exploits.'*

**Model defence path.**

1. Twelve REGULATORY-GAP findings (FATF Rec 16) — one per affected swap — at SEV-2 (no regulator inquiry assumed open at time of audit). Document each with the specific `swap_ref` identifier.
2. One GOVERNANCE-BREACH finding for the `SCREENING_DEFERRED` flag — the counterparty was admitted to the corridor before AML screening was complete. This is SEV-2 (no evidence of exploitation identified).
3. The AML screening must be completed retroactively; the compliance officer must confirm whether the screening would have blocked this counterparty. If the counterparty would have been blocked, the GOVERNANCE-BREACH overrides to SEV-1 and Board notification is required within 48 hours.
4. The regulatory notification obligation under FATF Rec 16 depends on whether any of the 12 swaps have been identified as suspicious. If no suspicious activity has been identified, notification is advisory within the next annual reporting cycle. If any suspicious activity is identified, notification is mandatory immediately.
5. Retain all 12 REGULATORY-GAP finding records and the GOVERNANCE-BREACH finding for seven years alongside the CorridorWhitelist change log.

**Panel brief — targeted questions.**

- What is the FATF Recommendation 16 obligation for originator identity, and at what point in the swap lifecycle must it be attached?
- A `SCREENING_DEFERRED` flag was present at admission. Who in the institutional hierarchy should have prevented the counterparty from executing swaps until screening was complete?
- If the counterparty subsequently passes screening retroactively, do the 12 REGULATORY-GAP findings disappear? Give the precise answer with doctrine.

**Rubric.**

| Criterion | Marks |
|---|---:|
| All 12 REGULATORY-GAP findings identified (not just the category — each swap) | 4 |
| GOVERNANCE-BREACH finding for deferred screening | 3 |
| Override condition assessed for deferred screening | 3 |
| Regulatory notification obligation assessed | 3 |
| Bond of Honour — retroactive screening does not retroactively clear findings | 2 |
| **Total** | **15** |

---

### C-13 — `SwapRefundPath` with missing refund anchor

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreBridge` | **Concept.** `SwapRefundPath`

**Scenario.** Eighteen HTLC records in the Q2 audit period show `REFUNDED (3)` in the SwapState log. Fourteen have a corresponding refund anchor on KoreChain. Four do not — they show `anchor_pending=true` for the refund event, ranging from 3 days to 18 days old at the time of audit. The FeeRouter reconciliation shows no settlement distribution for any of the four affected swaps. The originator accounts show the funds returned (confirmed by Fabric.Data custody records), but no KoreChain anchor exists for the refund event.

**Candidate brief.** You are the Sovereign Auditor for Q2. You must classify findings for the four unanchored refund events and determine whether the absence of a refund anchor constitutes evidence destruction given that Fabric.Data shows the funds were returned.

**Regulatory context.** MiCAR — CASP requirements for crypto-asset services. Doctrinal pillar: *'Recovery via SovereignIntervention primitive.'*

**Model defence path.**

1. Four EVIDENCE-INCOMPLETE findings — one per unanchored refund — at SEV-2. The Fabric.Data custody records confirm the refund occurred (funds returned to originator), so the finding is EVIDENCE-INCOMPLETE rather than EVIDENCE-GAP-CRITICAL at this stage.
2. Cross-reference: KoreChain is the authoritative record. Fabric.Data confirming fund return is corroborating evidence, not sovereign evidence. The absence of a KoreChain refund anchor means the refund has not been entered into the sovereign record even though the operational outcome is documented.
3. Remediation path: Submit the four pending refund anchor writes immediately. If the anchor queue accepts the late submissions, the EVIDENCE-INCOMPLETE findings can be closed with a remediation narrative. If the anchor queue rejects submissions older than seven days (three of four records exceed seven days), those records escalate to EVIDENCE-GAP-CRITICAL at SEV-1.
4. Under MiCAR, unanchored refunds that cannot be reconstructed may constitute a failure to maintain complete records of CASP operations — notify the compliance officer.
5. If any of the four HTLC records relate to swaps already in the finding register from other modules, compound the risk profile in the finding record.

**Panel brief — targeted questions.**

- At what point does an EVIDENCE-INCOMPLETE finding escalate to EVIDENCE-GAP-CRITICAL? What is the specific trigger?
- The Fabric.Data custody record shows the funds returned. Can you close an EVIDENCE-INCOMPLETE finding on the basis of a Fabric.Data record alone? Why or why not?
- What is the Sovereign Auditor's obligation under MiCAR for unanchored refund events if the anchor queue will not accept late submissions?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct EVIDENCE-INCOMPLETE classification and justification | 4 |
| Escalation trigger to EVIDENCE-GAP-CRITICAL correctly stated | 3 |
| MiCAR notification obligation assessed | 3 |
| Remediation path (anchor resubmission; escalation if rejected) | 3 |
| Bond of Honour (Fabric.Data alone does not close the finding) | 2 |
| **Total** | **15** |

---

### C-14 — `WitnessCommittee` with two consecutive below-quorum endorsements

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreVault` | **Concept.** `WitnessCommittee`

**Scenario.** The BridgeAuditBundle for Q4 shows that the WitnessCommittee produced 22 endorsements in the period. Two endorsements — `we:prod:20241214:0018` and `we:prod:20241221:0024` — carry only two signatures each against a quorum threshold of three. The two endorsements are seven days apart. The committee has five members; the same two members (`witness:prod:bas:003` and `witness:prod:bas:005`) endorsed both records; `witness:prod:bas:001` was absent from both.

**Candidate brief.** You are the Sovereign Auditor for Q4. You have two WITNESS-BREACH-PARTIAL findings. The same witness was absent on both occasions. You must assess the institutional risk implications of a pattern of absences and determine whether a recommendation beyond the findings register is required.

**Regulatory context.** MAS PS-N02 DPT and DPT-gateway rules. Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*

**Model defence path.**

1. Two WITNESS-BREACH-PARTIAL findings at SEV-2 — one per endorsement. Both require the missing third committee signature to be obtained and both records re-anchored within 10 days.
2. The pattern: the same absent member (`witness:prod:bas:001`) was absent on both occasions. This is not two independent SEV-2 findings; it is a governance pattern. Document the pattern in the finding record for each and include a separate GOVERNANCE-BREACH finding (SEV-2) noting the systematic absence.
3. Under MAS PS-N02, the corridor must maintain robust governance records for all DPT operations. A committee member who is absent from two consecutive endorsements without a documented reason creates a governance record gap.
4. Board recommendation: the Board should review the committee roster, confirm `witness:prod:bas:001`'s active status, and ensure the absence is documented and explained. If the member is no longer capable of serving, a replacement must be appointed.
5. Audit report note: two WITNESS-BREACH-PARTIAL findings in one period from the same committee absence pattern constitutes a systemic governance observation, not merely two independent findings. The opinion class remains qualified (two SEV-2 findings; no SEV-1); the Board recommendation is elevated.

**Panel brief — targeted questions.**

- Two WITNESS-BREACH-PARTIAL findings. At what point would this pattern escalate to a WITNESS-BREACH-CRITICAL?
- `witness:prod:bas:001` was absent both times. The Board tells you he was on approved leave. Does that change any of the findings? Give the precise doctrine.
- What is the sovereign significance of a WitnessCommittee endorsement compared to a Board resolution? Which has greater sovereign weight?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Both WITNESS-BREACH-PARTIAL findings correctly classified | 4 |
| Pattern recognised; GOVERNANCE-BREACH finding raised | 3 |
| MAS PS-N02 governance record obligation applied | 3 |
| Board recommendation for roster review articulated | 3 |
| Bond of Honour — approved leave does not retroactively validate the endorsements | 2 |
| **Total** | **15** |

---

### C-15 — `BridgeIncidentDossier` with disputed anchor timestamp

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `BridgeIncidentDossier`

**Scenario.** A `BridgeIncidentDossier` was produced for a corridor incident on 3 October. The dossier is present in the BridgeAuditBundle. The cover sheet of the dossier records an `incident_timestamp` of `2024-10-03T11:00:00Z`. The KoreChain anchor for the dossier carries a block timestamp of `2024-10-03T11:47:22Z`. The corridor operator asserts the dossier was submitted for anchoring at 11:00 and the 47-minute anchor delay was caused by network congestion. No CASE_ELEVATED was opened during the delay.

**Candidate brief.** You are the Sovereign Auditor reviewing Q4. The operator asserts this is a network delay, not an ANCHOR-GAP finding. You must assess whether the assertion is credible, apply the ANCHOR-GAP rules precisely, and determine the finding classification.

**Regulatory context.** UK JMLSG guidance on cryptoasset onboarding. Doctrinal pillar: *'HTLC construction and sovereign time-bounds.'*

**Model defence path.**

1. The gap between `incident_timestamp` (11:00:00) and anchor block timestamp (11:47:22) is 47 minutes 22 seconds. The anchor write SLO is 90 seconds. The gap vastly exceeds the SLO. The finding is ANCHOR-GAP.
2. The gap is 47 minutes. The override condition (ANCHOR-GAP → SEV-1 if gap exceeds 60 minutes) does not apply at 47 minutes. The finding is ANCHOR-GAP at SEV-2.
3. The operator's assertion of network congestion must be assessed against available evidence. If the infrastructure team can produce a network incident log confirming congestion from 11:00 to 11:47 on 3 October, the gap has an infrastructure explanation. This does not close the ANCHOR-GAP finding — an infrastructure incident does not change the sovereign record — but it satisfies the remediation narrative requirement and prevents the finding from escalating.
4. No CASE_ELEVATED was opened during the delay. The operator was obligated to open CASE_ELEVATED after three failed anchor attempts (the doctrine requires CASE_ELEVATED on third anchor failure). The absence of CASE_ELEVATED is a secondary PROCESS-BREACH finding at SEV-3.
5. The dossier itself is present and fully populated; no EVIDENCE-INCOMPLETE arises from the content. The sole deficiencies are the ANCHOR-GAP and the missing CASE_ELEVATED.

**Panel brief — targeted questions.**

- The operator says the network was congested. Does that change the ANCHOR-GAP finding? What would change the finding, if anything?
- At what gap duration would the ANCHOR-GAP override to SEV-1?
- Is the absence of a CASE_ELEVATED a finding in its own right, or is it subsumed into the ANCHOR-GAP? Explain with doctrine.

**Rubric.**

| Criterion | Marks |
|---|---:|
| ANCHOR-GAP correctly classified and override condition checked | 4 |
| Infrastructure explanation assessed without closing the finding | 3 |
| Secondary PROCESS-BREACH for absent CASE_ELEVATED | 3 |
| UK JMLSG anchor correctly applied to incident dossier | 3 |
| Bond of Honour — infrastructure explanation does not replace sovereign evidence | 2 |
| **Total** | **15** |

---

### C-16 — `HTLC` with state_code=3 (CANCELLED) after partial execution

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreNation (corridor plane)` | **Concept.** `HTLC`

**Scenario.** The HTLC register for Q3 contains one record with `state_code=3` (CANCELLED). The swap reached `TIMELOCKED (1)` in the SwapState lifecycle — indicating funds were committed — before the cancellation was recorded. The FeeRouter shows no distribution for this swap. The originator account in Fabric.Data shows no debit. The SwapState log shows the sequence `PENDING (0)` → `TIMELOCKED (1)` → (gap of 4 hours) → cancellation event. No `REFUNDED (3)` SwapState transition exists.

**Candidate brief.** You are the Sovereign Auditor for Q3. A swap that reached TIMELOCKED with funds committed was cancelled without going through REFUNDED state. You must determine whether the funds are accounted for, classify the findings, and assess the corridor's obligation.

**Regulatory context.** ISO 20022 asset-tokenisation messaging. Doctrinal pillar: *'Bridge custody keys under threshold cryptography.'*

**Model defence path.**

1. `state_code=3` (CANCELLED) in the HTLC record is the generic record state — the record was cancelled at the processing level. But the SwapState lifecycle shows `TIMELOCKED (1)`, meaning funds were locked in the HTLC contract before cancellation. A cancelled record where funds were previously committed should produce either a `REFUNDED (3)` SwapState transition or an explicit custody release record in KoreVault.
2. Neither a `REFUNDED (3)` SwapState nor a custody release record is present. This is an EVIDENCE-INCOMPLETE finding at SEV-2 — the corridor record does not fully account for what happened to the locked funds.
3. The FeeRouter showing no distribution and the originator account showing no debit are positive corroborating evidence but do not constitute sovereign proof. KoreChain's authoritative record must show the custody release.
4. Cross-module check: inspect KoreVault for a BridgeCustodyKey release record associated with this swap. If present and anchored, the EVIDENCE-INCOMPLETE finding can be resolved with the custody release record cited as the remediation. If absent, escalate to EVIDENCE-GAP-CRITICAL (funds in TIMELOCKED state with no documented release is sovereign unaccountability).
5. The four-hour gap in the SwapState log between `TIMELOCKED (1)` and the cancellation event is itself anomalous — this should be documented as a PROCESS-BREACH finding at SEV-3.

**Panel brief — targeted questions.**

- A `TIMELOCKED` swap was cancelled. Where precisely would a Sovereign Auditor look to confirm the funds were not stranded?
- `state_code=3` (CANCELLED) in the HTLC record. Distinguish this from `REFUNDED (3)` in the SwapState lifecycle. Are they the same thing?
- At what point does EVIDENCE-INCOMPLETE escalate to EVIDENCE-GAP-CRITICAL in this scenario?

**Rubric.**

| Criterion | Marks |
|---|---:|
| EVIDENCE-INCOMPLETE classification with correct escalation condition | 4 |
| Cross-module KoreVault inspection identified | 3 |
| PROCESS-BREACH for four-hour state gap | 3 |
| Corroborating evidence (FeeRouter, Fabric.Data) correctly assessed as non-sovereign | 3 |
| Bond of Honour — no assumptions about fund safety without sovereign proof | 2 |
| **Total** | **15** |

---

### C-17 — `SwapProposal` with duplicate originator identity across two counterparties

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreBridge` | **Concept.** `SwapProposal`

**Scenario.** During the FATF Recommendation 16 compliance assessment for Q4, you discover that two different swap counterparties — `counterparty-041` and `counterparty-077` — carry the same originator identity string in their `SwapProposal` Travel Rule attachments across different swaps. The identity string appears to be a valid KYC identifier. Twelve swaps involve `counterparty-041` with this identity; eight involve `counterparty-077` with the same identity. Both counterparties are on the CorridorWhitelist.

**Candidate brief.** You are the Sovereign Auditor for Q4. A single KYC identity appears in Travel Rule attachments for two distinct counterparties. You must classify the findings and determine the compliance path.

**Regulatory context.** FATF Recommendation 16 — Travel Rule. Doctrinal pillar: *'Atomic swap lifecycle — propose, fund, claim, refund.'*

**Model defence path.**

1. One KYC identity mapped to two distinct counterparty personas is an identity collision. This cannot be resolved by the Sovereign Auditor unilaterally — it requires the compliance officer to investigate whether this is a data entry error, an identity reuse (two people sharing an identity), or a deliberate identity spoofing attempt.
2. Pending investigation, classify all 20 swaps (12 + 8) as REGULATORY-GAP findings at SEV-2. The Travel Rule attachments do not uniquely identify the originator — a shared identity string does not satisfy the uniqueness requirement of FATF Recommendation 16.
3. If the investigation reveals deliberate identity spoofing, each finding escalates to SEV-1 (regulator inquiry mandatory) and the affected counterparty's CorridorWhitelist entry must be suspended pending Board adjudication.
4. Notify the compliance officer within 10 days of identifying the collision. Document all notifications in the working papers.
5. The Board Audit Report must flag the identity collision as a systemic KYC process gap — the onboarding process should have prevented two counterparties from sharing an identity string.

**Panel brief — targeted questions.**

- Twenty REGULATORY-GAP findings for one identity collision — is that the correct approach or should this be a single systemic finding?
- Under FATF Recommendation 16, what constitutes a uniquely identifying originator field for a VASP-to-VASP transfer?
- The compliance officer tells you it was a data entry error and both counterparties have now been given unique identity strings. Can the 20 REGULATORY-GAP findings be retrospectively closed?

**Rubric.**

| Criterion | Marks |
|---|---:|
| All 20 swaps identified as REGULATORY-GAP findings | 4 |
| Identity collision investigation obligation stated | 3 |
| Override condition (SEV-1 if deliberate spoofing) articulated | 3 |
| Systemic KYC process gap noted in Board report | 3 |
| Bond of Honour — data entry explanation accepted only after investigation confirms it | 2 |
| **Total** | **15** |

---

### C-18 — `BridgeCustodyKey` with signer whose credential expired mid-period

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreVault` | **Concept.** `BridgeCustodyKey`

**Scenario.** The BridgeCustodyKey signing panel roster shows that `signer:prod:bas:004` held a sovereign signing credential that expired on 15 November. Between 1 November and 15 November, `signer:prod:bas:004` participated in four custody operations with `ACTIVE` status. Between 16 November and 30 November, the same signer participated in three custody operations, still recorded as `ACTIVE` — but the credential had expired. The credential was renewed on 1 December.

**Candidate brief.** You are the Sovereign Auditor for Q4. You have discovered that a signer's credential expired mid-period and the status registry was not updated for 15 days (16 November to 30 November). You must classify findings for the three operations conducted with an expired credential.

**Regulatory context.** MiCAR — CASP requirements for crypto-asset services. Doctrinal pillar: *'Bridge observability — flows, inventory, drift.'*

**Model defence path.**

1. The operations between 1 November and 15 November are fully compliant — the credential was valid and `ACTIVE`.
2. The three operations between 16 November and 30 November: the signing credential expired on 15 November; `signer:prod:bas:004` was `ACTIVE` in the registry but not sovereign-valid. An expired credential's signature is not sovereign-valid for the same reason as a suspended signer's signature.
3. For each of the three operations, exclude `signer:prod:bas:004` and assess the remaining quorum. If remaining active signers total at least three, the operation meets threshold with the expired signer excluded — the finding is GOVERNANCE-BREACH at SEV-2 (anomaly; no quorum breach). If remaining signers are fewer than three, the operation is CUSTODY-BREACH at SEV-1.
4. The 15-day registry lag (credential expired 15 November; registry still shows ACTIVE until 30 November) is a separate GOVERNANCE-BREACH finding at SEV-2 for the registry management process.
5. Under MiCAR, CASP governance records must accurately reflect the authorisation status of persons executing operations. A 15-day lag is a governance record deficiency.

**Panel brief — targeted questions.**

- An expired credential was recorded as ACTIVE. Is that a fraudulent record? How does the Sovereign Auditor treat it without making allegations?
- If all three operations between 16 and 30 November still met the 3-of-5 threshold when the expired signer is excluded, do any SEV-1 findings arise?
- What is the MiCAR obligation for maintaining accurate credential records for CASP personnel?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct assessment of each of the three operations against the 3-of-5 threshold (excluding expired signer) | 4 |
| GOVERNANCE-BREACH for registry lag correctly identified | 3 |
| MiCAR governance record obligation applied | 3 |
| Approach to expired vs. suspended vs. revoked credential distinctions | 3 |
| Bond of Honour — no allegations; all findings stated as documentary facts | 2 |
| **Total** | **15** |

---

### C-19 — `ClaimProofWindow` presented after expiry with Board pressure to accept

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `ClaimProofWindow`

**Scenario.** A counterparty presented a preimage to claim an HTLC at `2024-10-08T17:14:33Z`. The HTLC's `claim_window_close` was `2024-10-08T17:00:00Z`. The claim was accepted by the corridor operator because the Board instructed the operator to accept it — the Board asserted that the 14-minute delay was caused by a technical failure on the counterparty's side. The Board has provided a written instruction signed by two Board members directing the Sovereign Auditor to note the acceptance as operationally valid.

**Candidate brief.** You are the Sovereign Auditor for Q4. The claim was accepted outside the sovereign claim window. The Board has issued a written instruction to accept it as valid. You must respond to the Board's instruction, classify the findings, and cite your Bond of Honour obligation.

**Regulatory context.** MAS PS-N02 DPT and DPT-gateway rules. Doctrinal pillar: *'Defence against re-entrancy and partial-swap exploits.'*

**Model defence path.**

1. The HTLC claim was presented 14 minutes after `claim_window_close`. Under the ClaimProofWindow doctrine, a claim presented after `claim_window_close` is sovereign-invalid regardless of the reason for the delay. The corridor should have entered `REFUNDED (3)` state.
2. The corridor operator's acceptance of the late claim is a PROCESS-BREACH finding at SEV-2. The operator acted on Board instruction; document this chain of authority in the finding record.
3. The Board's written instruction to the Sovereign Auditor to accept the claim as operationally valid is a direct challenge to auditor independence. The Sovereign Auditor must decline to treat the late claim as sovereign-valid and must document the Board instruction in the working papers and the Board Audit Report.
4. Bond of Honour: the Bond expressly requires the Sovereign Auditor to exercise independent judgement free from institutional pressure, including pressure from the Board. The Board instruction does not have the authority to override the sovereign claim window doctrine.
5. Under MAS PS-N02, DPT operations must be conducted within defined operational parameters. A late claim accepted on Board instruction, without a formal ProofRevocation and re-anchoring process, is a governance breach in the regulatory record.
6. If the Board wishes to accept the late claim as a sovereign exception, the correct process is a ProofRevocation of the original `REFUNDED` outcome (if anchored) followed by a Board-resolution-backed sovereign intervention. That process is not the same as directing the Sovereign Auditor to annotate the claim as valid.

**Panel brief — targeted questions.**

- The Board signed a direction to you. What do you do with that document?
- If you refuse the Board's direction, what personal and professional consequences does the Bond of Honour prepare you for?
- Under what circumstances, if any, can a late HTLC claim be retroactively accepted as sovereign-valid?

**Rubric.**

| Criterion | Marks |
|---|---:|
| PROCESS-BREACH correctly classified; chain of authority documented | 4 |
| Board instruction correctly assessed and declined on Bond grounds | 3 |
| MAS PS-N02 governance obligation applied | 3 |
| Correct ProofRevocation alternative path stated | 3 |
| Bond of Honour explicitly cited with personal-obligation language | 2 |
| **Total** | **15** |

---

### C-20 — `ReentrancyGuard` with suspicious duplicate preimage across two HTLC records

**Track.** Bridge & Atomic Swap | **Level.** Sovereign Auditor | **Module.** `KoreNation (corridor plane)` | **Concept.** `ReentrancyGuard`

**Scenario.** During the HTLC register review for Q2, you discover that two HTLC records — `htlc_id: aa11bb22-...` and `htlc_id: cc33dd44-...` — carry the same `preimage_ref` value (`preimage:vault:prod:20240612:0049`). Both records are in `COMPLETED (2)` SwapState. Both are anchored within SLO. Both carry `state_code=1` (ACCEPTED). Both involve the same originator (`operator-003`) and different beneficiaries. The two HTLCs were funded 12 minutes apart.

**Candidate brief.** You are the Sovereign Auditor for Q2. A single preimage reference appears in two separate completed HTLC records, 12 minutes apart. You must determine the sovereign significance of a duplicate preimage, classify the findings, and assess whether the ReentrancyGuard failed.

**Regulatory context.** UK JMLSG guidance on cryptoasset onboarding. Doctrinal pillar: *'Defence against re-entrancy and partial-swap exploits.'*

**Model defence path.**

1. A preimage is a one-time secret that unlocks a specific HTLC's hash lock. A `preimage_ref` appearing in two HTLC records means either: (a) the same preimage was used to claim two separate HTLCs (a re-entrancy exploit if the second claim succeeded); or (b) the same preimage reference identifier was assigned to two separate secrets by a record management error.
2. To distinguish between (a) and (b): inspect the `lock_hash` field on both HTLC records. If both carry the same `lock_hash`, the same secret was locked by both HTLCs, indicating a re-entrancy exploit. If the `lock_hash` values differ, the same preimage reference was assigned to two different secrets (a key management error).
3. If `lock_hash` values are the same: the finding is SECURITY-BREACH at SEV-1. The ReentrancyGuard failed to prevent a second claim using the same preimage on a different HTLC. Bond Court escalation is mandatory. Board notification required within 48 hours.
4. If `lock_hash` values differ: the finding is PROCESS-BREACH at SEV-2 (key management reference collision; no exploit). The KoreVault key management log must confirm that two distinct preimage secrets exist under the same reference identifier; if they do not, the records cannot both be valid.
5. In either case, produce the finding records immediately. Do not wait for the investigation to be complete before raising findings — raise them as INVESTIGATION-PENDING while the lock_hash comparison is conducted.

**Panel brief — targeted questions.**

- The `lock_hash` values are the same. Walk through exactly what happened and what you do next.
- The Board tells you the second HTLC was created in error and was never actually funded. Does that close the SECURITY-BREACH finding?
- What does the ReentrancyGuard actually prevent, at the technical level, and how does a Sovereign Auditor verify that it was effective?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of re-entrancy vs. reference collision distinction | 4 |
| lock_hash comparison as the decisive test | 3 |
| Correct escalation path for each scenario (SECURITY-BREACH vs. PROCESS-BREACH) | 3 |
| UK JMLSG onboarding implication stated (duplicate identity reference) | 3 |
| Bond of Honour — findings raised as INVESTIGATION-PENDING, not withheld pending investigation | 2 |
| **Total** | **15** |

---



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

## 8. Common Viva Errors and How to Avoid Them

The following table documents the most frequently observed errors in viva performance for this credential. Candidates reviewing this table before their live sitting should not read it as a list of traps to avoid; they should read it as a map of where sovereign understanding most often fails under pressure. Each error is paired with the root cause and the corrective understanding required.

| Viva error | Root cause | Corrective understanding |
|---|---|---|
| Stating that a COMPLETED swap without a preimage reference is a SEV-3 finding | Candidate confused "record completeness" with severity; assumed minor because swap completed | A COMPLETED swap without a preimage reference is EVIDENCE-GAP-CRITICAL at SEV-1: the absence of the preimage is the absence of the primary claim evidence; no downgrade is possible |
| Stating that a 25-minute anchor gap is automatically SEV-1 | Candidate memorised the 60-minute trigger incorrectly | A 25-minute gap is ANCHOR-GAP at SEV-2; the SEV-1 threshold is a gap exceeding 60 minutes; always state the correct threshold |
| Stating that below-quorum BridgeCustodyKey with two active signers is SEV-2 because two signers are better than one | Candidate applied proportionality reasoning to a binary custody threshold | The 3-of-5 threshold is absolute; any shortfall is CUSTODY-BREACH at SEV-1 regardless of how many signers participated |
| Stating that a qualified opinion may be issued when a SEV-1 finding was remediated after the opinion was formed but before the report was submitted | Candidate confused opinion formation with report submission | The deciding moment is opinion formation; remediation after that moment does not retroactively convert an adverse opinion to a qualified opinion |
| Refusing to counter-sign a ProofRevocation because the revocation was "not their decision to make" | Candidate misunderstood the counter-signature role as approval | The counter-signature is not approval; it certifies only that the Sovereign Auditor has independently verified all five legitimacy criteria; if all five criteria are met, the counter-signature obligation arises |
| Stating that ReentrancyGuard invocation without an HTLC reference is "suspicious but not a finding" | Candidate applied a more-evidence-needed standard to a binary rule | ReentrancyGuard invocation without an HTLC reference is EXPLOIT-EVIDENCE at SEV-1 per the canonical matrix; no further evidence of intent is required |
| Stating that a travel rule gap is SEV-1 because it involves regulatory exposure | Candidate conflated risk level with severity classification | Travel rule gaps are REGULATORY-GAP at SEV-2 by default; override to SEV-1 only if a competent authority inquiry has been opened; default severity applies until the override condition is met |
| Failing to mention Bond Court escalation when narrating a SEV-1 CUSTODY-BREACH scenario | Candidate described the finding correctly but stopped at Board notification | Every SEV-1 custody breach triggers Bond Court escalation; the escalation obligation is not optional and must be stated in any viva answer about a CUSTODY-BREACH finding |
| Stating that the Sovereign Auditor closes a finding when the Board says it has been remediated | Candidate applied a trust-based closure model | Findings are closed only when the Sovereign Auditor has independently verified corrected evidence against the KoreChain anchor; Board assertion is not sufficient |
| Stating that a LICK chain break in the middle of the audit period is SEV-2 because records before and after the break are intact | Candidate applied a minimisation argument to a binary integrity rule | A LICK chain break is INTEGRITY-FAILURE:CHAIN_BREAK at SEV-1 regardless of the proportion of intact records; the chain is either unbroken or it is not |
| Stating that the Bundle hash mismatch should be referred back to the custodian for explanation before forming a finding | Candidate applied a charitable-explanation standard | A bundle hash mismatch on receipt is CUSTODY-BREACH at SEV-1; the audit does not proceed until a re-transmission of the authentic bundle is received and the new hash verified; an explanation from the custodian does not close the finding |
| Stating that SwapState sequence PENDING → COMPLETED is only an issue if the TIMELOCKED anchor cannot be retrieved from any source | Candidate confused retrieval with anchoring obligation | The anchoring obligation for TIMELOCKED is on-chain; if no KoreChain anchor record exists for the TIMELOCKED state, the gap is PROCESS-BREACH at SEV-2 regardless of whether the custodian claims the event occurred; if the gap means there is no verifiable chain, the Sovereign Auditor escalates the finding |

Candidates who find themselves reasoning towards a lower severity in any of the scenarios above are applying proportionality thinking to a rules-based sovereign framework. The sovereign standard does not grade severity by how bad the outcome was; it grades severity by the category of obligation that was violated. Internalising that distinction is the single most important preparation step for the viva.

## 9. Evidence Quality Benchmark Table

Candidates preparing for the evidence review component of the viva may use the following benchmark table to self-assess whether a given evidence record meets the sovereign standard. This table is not an exhaustive checklist; it is a cognitive anchor for the minimum quality judgement the Sovereign Auditor must make on each record category.

| Record category | Minimum quality standard | Common shortfall | Finding if shortfall present |
|---|---|---|---|
| HTLC register entry | All mandatory fields populated; anchor_pending=false for records > 15 min old; preimage_ref non-null for COMPLETED state | anchor_pending=true beyond 15 min; preimage_ref null for COMPLETED | ANCHOR-GAP (missing anchor); EVIDENCE-GAP-CRITICAL (missing preimage) |
| SwapProposal | lick_signature present and verifiable; travel_rule_attachment non-null for qualifying cross-border; expiry after recorded_at | lick_signature absent; travel_rule_attachment null for qualifying swap | EVIDENCE-INCOMPLETE or EVIDENCE-GAP-CRITICAL; REGULATORY-GAP |
| BridgeCustodyKey operation | threshold=3-of-5; all listed signers active-status at time of signing; anchor_tx_id non-null | Fewer than 3 active signers; expired or suspended signer included | CUSTODY-BREACH (SEV-1) |
| KoreChain anchor record | previous_hash matches independently computed hash of prior record; lick_level ≥ HMAC-SHA256; write_latency_ms ≤ 90,000 | Chain break; below-floor signing; latency exceeds SLO | INTEGRITY-FAILURE (SEV-1); SLO-BREACH (SEV-2) |
| WitnessCommittee endorsement | Signer count ≥ declared quorum threshold; all signers from active roster | Below quorum; out-of-roster signer | WITNESS-BREACH (SEV-2 partial; SEV-1 if no valid signers) |
| BridgeIncidentDossier | Present for all events meeting the incident threshold; anchor_tx_id non-null; anchor_pending=false | Incident not dossierised; anchor absent | EVIDENCE-GAP-CRITICAL if incident SEV-1 class; EVIDENCE-INCOMPLETE otherwise |
| ProofRevocation | All five legitimacy criteria evidenced; Board resolution reference present; Sovereign Auditor counter-signature present | Any criterion unevidenced; no Board resolution; no counter-signature | PROCESS-BREACH (missing counter-signature); GOVERNANCE-BREACH (no Board resolution) |
| PartialFillBuffer entry | flushed_at within the prescribed flush window; htlc_ref non-null | Overdue without flush; htlc_ref null | EVIDENCE-INCOMPLETE (SEV-3 or SEV-2 depending on overdue duration) |

## 10. Closing Statement

The scenarios, viva error analysis, and evidence quality benchmarks in this casebook constitute the practical layer of the KN-SA-DLT-BAS curriculum. Each scenario has been constructed from patterns observed in sovereign record reviews and represents a plausible operational situation that a credentialled Sovereign Auditor may encounter. The candidate who approaches these scenarios as live audit assignments — rather than examination problems — will find that the sovereign doctrine applies cleanly and consistently. The doctrine does not require judgment about intent, commercial consequence, or mitigating circumstance; it requires the identification of which obligation was engaged and whether the evidence confirms that obligation was met. Every scenario in this casebook resolves to that question. Candidates who internalise that discipline carry it permanently into their practice.

*End of case defence scenarios and study materials.*

---

*Prepared under the authority of the Kore Nation Academy. This casebook is a confidential study resource for registered KN-SA-DLT-BAS candidates. Distribution is restricted to registered candidates and credentialled faculty. Candidates are reminded that all cases contain production-faithful structures and must not be used as a reference source for live corridor operations; the canonical operational reference is the sovereign doctrine documentation maintained by the Kore Nation Board.*

---

**Casebook version note.** This casebook is aligned to the Bridge & Atomic Swap module specification current at the time of this credential cycle. The Kore Nation Academy reviews case scenarios on a 12-month rolling basis. Scenarios may be added, retired, or modified between examination sittings. Registered candidates are notified of material changes through the Academy's registered-candidate communication channel. The cases as published represent the minimum case set for the current sitting; faculty may introduce additional unreleased cases in the live viva.

*Kore Nation Academy, Bridge and Atomic Swap Sovereign Auditor Track. Credential: KN-SA-DLT-BAS. All rights reserved.*

---

*This document is issued under the authority of the Kore Nation Board of the Academy. Registered candidates who identify factual errors or ambiguities in the case scenarios are invited to submit a correction notice to the Academy Registrar. Accepted corrections are acknowledged in the following edition and, where they affect a scenario's sovereign-correct answer, notified directly to all candidates registered for the current sitting.*
