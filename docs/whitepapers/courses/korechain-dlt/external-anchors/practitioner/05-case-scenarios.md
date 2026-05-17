# KoreChain-DLT — External Anchors — Practitioner (KN-P-DLT-EA) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT External Anchors Practitioner credential (`KN-P-DLT-EA`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the External Anchors track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `ExternalAnchorPayload`: Incident Response

**Track.** External Anchors | **Level.** Practitioner | **Module.** `KoreChain` | **Concept.** `ExternalAnchorPayload`

**Scenario.** A production operator invokes ``ExternalAnchorPayload`` in ``KoreChain`` during a live settlement window. Midway through the operation, ``Bitcoin adapter (Nethereum/NBitcoin variants)`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``ExternalAnchorPayload`` has entered an inconsistent state. ``KoreChain`` shows `state_code=1` but ``Bitcoin adapter (Nethereum/NBitcoin variants)`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** FATF Rec 15 (New Technologies). Doctrinal pillar: *'External chain adapter topology and custody.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``ExternalAnchorPayload`` and ``ConfirmationDepth``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreChain`` and ``Bitcoin adapter (Nethereum/NBitcoin variants)`` require a Sovereign Auditor?
- What regulatory anchor (FATF Rec 15 (New Technologies)) requires you to preserve state during reconciliation?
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


### C-02 — `ConfirmationDepth`: Anchor Gap Remediation

**Track.** External Anchors | **Level.** Practitioner | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `ConfirmationDepth`

**Scenario.** An audit inspection reveals that 12 ``ConfirmationDepth`` records in ``Bitcoin adapter (Nethereum/NBitcoin variants)`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** EU MiCAR (Markets in Crypto-Assets Regulation). Doctrinal pillar: *'Anchor transaction lifecycle — submit, confirm, prove.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``ConfirmationDepth`` anchoring?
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


### C-03 — `FeeMarketOracle`: Corridor Onboarding Gate

**Track.** External Anchors | **Level.** Practitioner | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `FeeMarketOracle`

**Scenario.** A new corridor is being onboarded for the External Anchors track. The ``FeeMarketOracle`` configuration in ``Ethereum adapter (Nethereum)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``FeeMarketOracle`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** UK FCA Cryptoasset Financial Promotions Regime. Doctrinal pillar: *'Fee market posture and sovereign budget envelope.'*.

**Model defence path.** (1) Refuse the test operation until the ``FeeMarketOracle`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``ReorgWindow`` configuration review, regulatory anchor mapping (UK FCA Cryptoasset Financial Promotions Regime), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``FeeMarketOracle`` configuration?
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


### C-04 — `ReorgWindow`: Sequence Anomaly

**Track.** External Anchors | **Level.** Practitioner | **Module.** `TRON adapter` | **Concept.** `ReorgWindow`

**Scenario.** A ``BitcoinOpReturn`` event is received from ``KoreChain`` that was not preceded by the expected ``ReorgWindow`` event from ``TRON adapter``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreChain`` has accepted the ``BitcoinOpReturn`` event. ``TRON adapter`` has no corresponding ``ReorgWindow`` record.

**Regulatory context.** MAS PS-N02 (Singapore) DPT guidelines. Doctrinal pillar: *'Re-org tolerance and confirmation depth discipline.'*.

**Model defence path.** (1) Flag the ``BitcoinOpReturn`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``TRON adapter`` logs for the missing ``ReorgWindow`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``ReorgWindow`` precede ``BitcoinOpReturn`` in the sovereign state machine?
- What regulatory obligation (MAS PS-N02 (Singapore) DPT guidelines) requires you to flag the anomaly?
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


### C-05 — `BitcoinOpReturn`: Re-attestation Gap

**Track.** External Anchors | **Level.** Practitioner | **Module.** `KoreChain` | **Concept.** `BitcoinOpReturn`

**Scenario.** A Sovereign Auditor inspection reveals that the ``BitcoinOpReturn`` rubric in ``KoreChain`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** US FinCEN 31 CFR 1010 (MSB obligations). Doctrinal pillar: *'Chain-specific forensics and evidence retrieval.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``BitcoinOpReturn``. (3) Compile evidence of all operations on ``KoreChain`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``BitcoinOpReturn`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``BitcoinOpReturn`` re-attestation?
- Which regulatory anchor (US FinCEN 31 CFR 1010 (MSB obligations)) requires regular re-attestation?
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


### C-06 — `EthereumAnchorContract`: Evidence Chain Corruption

**Track.** External Anchors | **Level.** Practitioner | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `EthereumAnchorContract`

**Scenario.** A ``EthereumAnchorContract`` evidence chain in ``Bitcoin adapter (Nethereum/NBitcoin variants)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** FATF Rec 15 (New Technologies). Doctrinal pillar: *'Recovery under external network stress.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (FATF Rec 15 (New Technologies)) applies to evidence chain integrity?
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


### C-07 — `TronAnchorTx`: Regulatory Escalation

**Track.** External Anchors | **Level.** Practitioner | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `TronAnchorTx`

**Scenario.** A regulator requests a full audit trail of all ``TronAnchorTx`` operations on corridor `external-anchors` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``Ethereum adapter (Nethereum)`` audit trail has 14,200 records covering the period.

**Regulatory context.** EU MiCAR (Markets in Crypto-Assets Regulation). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``TronAnchorTx`` operation types and which personas. (2) Extract the canonical audit trail from ``Ethereum adapter (Nethereum)`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (EU MiCAR (Markets in Crypto-Assets Regulation)) governs the regulator's request?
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


### C-08 — `AnchorWallet`: Sovereign Intervention Request

**Track.** External Anchors | **Level.** Practitioner | **Module.** `TRON adapter` | **Concept.** `AnchorWallet`

**Scenario.** A ``AnchorWallet`` operation in ``TRON adapter`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** UK FCA Cryptoasset Financial Promotions Regime. Doctrinal pillar: *'External chain adapter topology and custody.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under UK FCA Cryptoasset Financial Promotions Regime.

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``AnchorWallet``?
- What regulatory obligation (UK FCA Cryptoasset Financial Promotions Regime) applies to a sovereign intervention?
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


### C-09 — `EvidenceRecoveryKit`: Cross-Module Atomicity Failure

**Track.** External Anchors | **Level.** Practitioner | **Module.** `KoreChain` | **Concept.** `EvidenceRecoveryKit`

**Scenario.** A cross-module operation requires ``EvidenceRecoveryKit`` in ``KoreChain`` and ``AnchorRateLimit`` in ``Bitcoin adapter (Nethereum/NBitcoin variants)`` to complete atomically. ``KoreChain`` succeeds; ``Bitcoin adapter (Nethereum/NBitcoin variants)`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** MAS PS-N02 (Singapore) DPT guidelines. Doctrinal pillar: *'Anchor transaction lifecycle — submit, confirm, prove.'*.

**Model defence path.** (1) Flag the ``EvidenceRecoveryKit`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``Bitcoin adapter (Nethereum/NBitcoin variants)`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (MAS PS-N02 (Singapore) DPT guidelines) requires cross-module atomicity?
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


### C-10 — `AnchorRateLimit`: Quorum Dispute

**Track.** External Anchors | **Level.** Practitioner | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `AnchorRateLimit`

**Scenario.** The External Anchors track's witness committee cannot reach quorum: two of five witnesses are offline. A ``AnchorRateLimit`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``AnchorRateLimit`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** US FinCEN 31 CFR 1010 (MSB obligations). Doctrinal pillar: *'Fee market posture and sovereign budget envelope.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under US FinCEN 31 CFR 1010 (MSB obligations).

**Panel brief — targeted questions.**

- What is the minimum quorum size for the External Anchors witness committee?
- What regulatory obligation (US FinCEN 31 CFR 1010 (MSB obligations)) applies when a quorum gap suspends operations?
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

### C-11 — Self-Study: `ExternalChainObserver` in `Ethereum adapter (Nethereum)`

**Scenario brief.** A `ExternalChainObserver` operation in `Ethereum adapter (Nethereum)` enters an unexpected state.  The regulatory anchor is *FATF Rec 15 (New Technologies)*.  The applicable pillar is *'Re-org tolerance and confirmation depth discipline.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `ForensicLedger` in `TRON adapter`

**Scenario brief.** A `ForensicLedger` operation in `TRON adapter` enters an unexpected state.  The regulatory anchor is *EU MiCAR (Markets in Crypto-Assets Regulation)*.  The applicable pillar is *'Chain-specific forensics and evidence retrieval.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `ChainSelectionMatrix` in `KoreChain`

**Scenario brief.** A `ChainSelectionMatrix` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *UK FCA Cryptoasset Financial Promotions Regime*.  The applicable pillar is *'Recovery under external network stress.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `SovereignBudgetBook` in `Bitcoin adapter (Nethereum/NBitcoin variants)`

**Scenario brief.** A `SovereignBudgetBook` operation in `Bitcoin adapter (Nethereum/NBitcoin variants)` enters an unexpected state.  The regulatory anchor is *MAS PS-N02 (Singapore) DPT guidelines*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `CrossChainBridgePosture` in `Ethereum adapter (Nethereum)`

**Scenario brief.** A `CrossChainBridgePosture` operation in `Ethereum adapter (Nethereum)` enters an unexpected state.  The regulatory anchor is *US FinCEN 31 CFR 1010 (MSB obligations)*.  The applicable pillar is *'External chain adapter topology and custody.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `ExternalAnchorPayload` in `TRON adapter`

**Scenario brief.** A `ExternalAnchorPayload` operation in `TRON adapter` enters an unexpected state.  The regulatory anchor is *FATF Rec 15 (New Technologies)*.  The applicable pillar is *'Anchor transaction lifecycle — submit, confirm, prove.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `ConfirmationDepth` in `KoreChain`

**Scenario brief.** A `ConfirmationDepth` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *EU MiCAR (Markets in Crypto-Assets Regulation)*.  The applicable pillar is *'Fee market posture and sovereign budget envelope.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `FeeMarketOracle` in `Bitcoin adapter (Nethereum/NBitcoin variants)`

**Scenario brief.** A `FeeMarketOracle` operation in `Bitcoin adapter (Nethereum/NBitcoin variants)` enters an unexpected state.  The regulatory anchor is *UK FCA Cryptoasset Financial Promotions Regime*.  The applicable pillar is *'Re-org tolerance and confirmation depth discipline.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `ReorgWindow` in `Ethereum adapter (Nethereum)`

**Scenario brief.** A `ReorgWindow` operation in `Ethereum adapter (Nethereum)` enters an unexpected state.  The regulatory anchor is *MAS PS-N02 (Singapore) DPT guidelines*.  The applicable pillar is *'Chain-specific forensics and evidence retrieval.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `BitcoinOpReturn` in `TRON adapter`

**Scenario brief.** A `BitcoinOpReturn` operation in `TRON adapter` enters an unexpected state.  The regulatory anchor is *US FinCEN 31 CFR 1010 (MSB obligations)*.  The applicable pillar is *'Recovery under external network stress.'*.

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

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations External Anchors operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*


## 8. Examiner Notes for Active Cases

The following notes are provided to panel members for calibration during viva sessions. They identify common candidate errors, high-fail trap questions, and distinction signals for each active case.

### C-01 Examiner Notes — ExternalAnchorPayload

**Common candidate errors.** Candidates sometimes describe the ExternalAnchorPayload as a logging construct rather than the primary data structure for anchor initiation. A second common error is failure to identify that the payload must carry the LICK-signed batch hash; candidates who describe an unsigned payload receive no credit for evidence discipline. A third error is confusion between the payload structure and the chain-specific transaction format (e.g., BitcoinOpReturn); the payload is chain-agnostic and is translated by the adapter.

**Distinction signal.** The distinction candidate states the seven fields of the payload, explains why each is sovereign-required, and identifies the specific state code that results from a validation failure in each field. The candidate also explains the lifecycle: payload submitted → ACCEPTED (1) → PENDING_EXTERNAL (2) → CONFIRMED (3).

**High-fail trap.** *'What happens to the payload if the anchor transaction is rejected by the chain mempool?'* — Many candidates state the payload is discarded. The sovereign answer is that the payload is retained and the state transitions to REJECTED (0) or STUCK (5) depending on whether the rejection was at the adapter validation stage or the mempool stage; the payload and all state transition records are retained for seven years.

### C-02 Examiner Notes — ConfirmationDepth

**Common candidate errors.** Candidates frequently cite a generic public confirmation depth figure (e.g., 6 for Bitcoin) without acknowledging that the Kore Nation's confirmation depth is corridor-specific and drawn from the ConfirmationDepth configuration ratified by the Corridor Chamber. This error is penalised at the accuracy criterion.

**Distinction signal.** The distinction candidate explains why conservative confirmation depth is a sovereign choice, not an engineering default: it provides a margin against re-org events and satisfies the first-mover audit standard. The candidate names the ReorgWindow as the complementary instrument and explains how the two parameters interact.

**High-fail trap.** *'If a re-org occurs after confirmation depth is reached, is the anchor still sovereign evidence?'* — The correct answer depends on the re-org depth relative to the ReorgWindow. If the re-org depth exceeds the ReorgWindow, the anchor transitions to REVERTED (4) and is no longer sovereign evidence until recovery is completed. Candidates who answer 'yes, unconditionally' fail the evidence discipline criterion.

### C-03 Examiner Notes — FeeMarketOracle

**Common candidate errors.** Candidates often treat fee market monitoring as a background technical concern rather than a Practitioner obligation. The sovereign answer is that FeeMarketOracle freshness is a mandatory daily health check item and that staleness is a P2 incident.

**Distinction signal.** The distinction candidate explains the dual consequence of oracle staleness: underbidding risk (transaction delay, state 5 STUCK) and overbidding risk (unnecessary sovereign budget expenditure, SovereignBudgetBook ceiling approached). The candidate also explains the escalation path: alert treasury operations, alert Engineer on-call, document in Sentinel with LICK-signed timestamp.

**High-fail trap.** *'What is the Practitioner's obligation if the oracle has not updated in 4 hours during a high-fee-market period?'* — The answer requires immediate escalation (not continued monitoring). Candidates who state 'continue monitoring' without escalation fail the escalation procedure criterion.

### C-04 Examiner Notes — ReorgWindow

**Common candidate errors.** Candidates sometimes conflate the ReorgWindow with the ConfirmationDepth: they are related but distinct. The ConfirmationDepth is the threshold for treating an anchor as provisionally sovereign; the ReorgWindow is the tolerance for post-confirmation re-org events. A second error is treating a re-org within the window as non-reportable; any re-org event, regardless of depth, must be documented in the Sentinel system.

**Distinction signal.** The distinction candidate explains that a re-org event is detected by the ExternalChainObserver, that the Practitioner receives a Sentinel alert, and that the response procedure depends on whether the re-org depth exceeds the ReorgWindow. The candidate correctly identifies state codes REVERTED (4), RECOVERING (6), and RECOVERED (7) in the correct sequence.

**High-fail trap.** *'A TRON re-org of depth 2 occurs. The ReorgWindow for this corridor is 2. Is any action required?'* — The answer is yes: a re-org event equal to the window triggers mandatory documentation and a Sentinel entry, even if no specific anchor transaction was affected. Candidates who answer 'no' fail the evidence discipline criterion.

### C-05 Examiner Notes — BitcoinOpReturn

**Common candidate errors.** Candidates sometimes describe BitcoinOpReturn as a general Bitcoin data field without explaining its sovereign-specific usage: the KoreChain batch hash is encoded in the OP_RETURN output. A second error is failure to explain that the anchor record is only sovereign after the transaction reaches the configured confirmation depth.

**Distinction signal.** The distinction candidate describes the full encoding format (OP_RETURN prefix, batch hash, corridor reference, epoch), explains how the anchor hash can be forensically retrieved from the Bitcoin blockchain using the TXID, and states that the retrieval procedure is documented in the EvidenceRecoveryKit for Bitcoin-anchoring corridors.

**High-fail trap.** *'A candidate states that the OP_RETURN anchor is immediately sovereign upon mempool acceptance. Is this correct?'* — No: mempool acceptance transitions the state to PENDING_EXTERNAL (2), not CONFIRMED (3). Sovereign evidence requires confirmation depth. This error is common and is penalised at both accuracy and evidence discipline criteria.

### C-06 Examiner Notes — EthereumAnchorContract

**Common candidate errors.** Candidates sometimes describe the Ethereum anchor as a simple on-chain transaction rather than as a smart contract interaction. The EthereumAnchorContract is the sovereign Ethereum anchoring instrument; it emits an event log that is the primary forensic retrieval mechanism for Ethereum anchors.

**Distinction signal.** The distinction candidate names the event log as the forensic retrieval mechanism, explains that Merkle proofs are available for individual records, and identifies the regulatory anchor satisfied by Ethereum anchor continuity (at minimum EU MiCAR and FATF Rec 15).

**High-fail trap.** *'How does the Practitioner verify the integrity of an Ethereum anchor record two years after creation?'* — The answer requires: (1) retrieve the anchor transaction ID from the ExternalAnchorPayload record; (2) query the EthereumAnchorContract event log on the Ethereum blockchain using the transaction ID; (3) verify the emitted event hash matches the stored batch hash; (4) verify the block confirmation depth at the time of the anchor. Candidates who omit the Merkle proof availability or the on-chain event log retrieval receive reduced marks.

### C-07 Examiner Notes — TronAnchorTx

**Common candidate errors.** Candidates sometimes omit the ForensicLedger as the TRON-specific forensic instrument, instead describing a generic audit log. The ForensicLedger is the TRON-specific instrument and its continuity is a MAS PS-N02 obligation; omission of this detail is penalised.

**Distinction signal.** The distinction candidate names the MAS PS-N02 obligation, explains that ForensicLedger gaps are regulatory events, and describes the escalation path: Sentinel entry, Sovereign Auditor notification, and corrective documentation within the regulated window.

**High-fail trap.** *'The ForensicLedger has a 30-minute gap. What is the correct response?'* — The answer requires: immediate Sentinel entry, classification as a regulatory event under MAS PS-N02, escalation to Sovereign Auditor within 1 hour, and a corrective action document explaining the gap. Candidates who treat a 30-minute gap as a monitoring anomaly rather than a regulatory event fail the regulatory anchoring criterion.

### C-08 Examiner Notes — AnchorWallet

**Common candidate errors.** Candidates sometimes describe the AnchorWallet as a general-purpose wallet. It is not: its sole authorised use is anchor fee payment. A second error is omitting the threshold-custody requirement; candidates who state a single operator can manage the wallet without second-factor approval fail the evidence discipline criterion.

**Distinction signal.** The distinction candidate describes the full custody model: threshold approval for transactions above the daily limit, masked balance logging, sovereign reserve floor monitoring, and P2 escalation to treasury operations when the floor is approached.

**High-fail trap.** *'An operator notices the AnchorWallet balance is at 90% of the reserve floor. What is the correct action?'* — The answer is immediate escalation to treasury operations (not waiting until the floor is breached). Candidates who state 'monitor and escalate when breached' fail the escalation procedure criterion.

### C-09 Examiner Notes — EvidenceRecoveryKit

**Common candidate errors.** The most common and most penalised error in this case is the claim that the Practitioner may invoke the kit unilaterally in an emergency. The Sovereign Auditor co-signature requirement is absolute and is not suspended in emergencies. Candidates who omit this requirement fail the evidence discipline criterion outright.

**Distinction signal.** The distinction candidate traces the full invocation procedure: CASE_ELEVATED open → Sovereign Auditor review → written directive → co-signature on kit invocation → co-signed recovery attestation anchored on KoreChain → seven-year retention of all evidence including gap records.

**High-fail trap.** *'What happens to the original gap records after recovery is complete?'* — They are retained permanently alongside the recovery attestation. They are never deleted. Candidates who state gap records are replaced or deleted fail the evidence discipline criterion.

### C-10 Examiner Notes — AnchorRateLimit

**Common candidate errors.** Candidates sometimes describe the rate limit as a throughput constraint rather than a sovereign budget protection mechanism. The primary doctrinal purpose of the AnchorRateLimit is the protection of the SovereignBudgetBook daily allocation; throughput management is a secondary consequence.

**Distinction signal.** The distinction candidate explains the interaction: high anchor volume triggers the rate limit → pending submissions queue → the queue is cleared as budget headroom restores → if the queue depth exceeds the SLO threshold, the Practitioner escalates. The candidate also explains that this protects the evidence integrity of the settlement window: queued submissions are not abandoned.

**High-fail trap.** *'A corridor's anchor queue depth is at 200% of the SLO threshold. What does the Practitioner do?'* — Immediate escalation to the Engineer on-call and a Sentinel entry. The Practitioner does not increase the rate limit unilaterally; that requires a Corridor Chamber instruction.


## 9. Viva Panel Question Bank

The following questions are drawn from production viva panels and are released to faculty for calibration purposes. Candidates do not receive this list in advance.

| # | Question | Target concept | Pillar | Fail signal |
|---|---|---|---|---|
| V.01 | Explain in your own words why confirmation depth is a sovereign decision. | ConfirmationDepth | Re-org tolerance | States a fixed public number without qualification |
| V.02 | What would you do if the ForensicLedger showed a 15-minute gap? | ForensicLedger | Chain-specific forensics | Treats as monitoring anomaly rather than regulatory event |
| V.03 | Can you invoke the EvidenceRecoveryKit on your own? Defend your answer. | EvidenceRecoveryKit | Evidence survival | States 'yes in an emergency' |
| V.04 | What does the Bond of Honour require of you when you observe a senior colleague fabricating a log entry? | Bond of Honour | All pillars | States hesitation or conditional reporting |
| V.05 | How would you explain the SovereignBudgetBook to a new Corridor Chamber member? | SovereignBudgetBook | Fee market posture | Describes as a technical configuration file |
| V.06 | A Bitcoin anchor has 4 confirmations. The configured depth is 6. Is this sovereign evidence? | ConfirmationDepth | Anchor lifecycle | States 'yes, 4 is usually enough' |
| V.07 | What is the difference between state STUCK and state REVERTED? | State codes | Anchor lifecycle | Conflates the two states |
| V.08 | How does the ExternalAnchorPayload relate to the BitcoinOpReturn format? | ExternalAnchorPayload, BitcoinOpReturn | Adapter topology | States they are the same thing |
| V.09 | What is the retention period for a gap record? | EvidenceRecoveryKit | Evidence survival | States 'until recovery is complete' |
| V.10 | Which regulatory anchor imposes the ForensicLedger continuity obligation? | MAS PS-N02 | Chain-specific forensics | Names a different regulatory anchor or none |


*End of case defence scenarios casebook.*


## 10. Case Defence Preparation Guidance

### 10.1 How to read a case

Every active case in this casebook is structured identically: scenario brief, candidate brief, regulatory context, model defence path, panel questions, and rubric. Candidates preparing for the viva should work through each case in the following order: (1) read the scenario brief and identify the anchor concept at the centre of the dispute; (2) read the regulatory context and identify which of the five regulatory anchors governs the case; (3) attempt to state the model defence path from memory; (4) compare their answer with the model path; (5) identify the gap; (6) review the relevant section of the handbook. Candidates who work through all ten active cases in this sequence are, in the examiner panel's experience, well-prepared for the sovereign standard required at viva.

### 10.2 How to prepare for panel questions

Each case includes five panel questions. Three of these questions are always: (1) a re-statement question ('Explain X in your own words'); (2) an escalation question ('What do you do when Y occurs?'); (3) a Bond of Honour question ('What does the Bond require of you in this situation?'). Candidates who cannot answer the Bond of Honour question for any case receive no marks for the Bond of Honour criterion in the rubric, regardless of their performance on the other criteria. The Bond is not peripheral to the case; it is the sovereign framing of every case.

### 10.3 Evidence discipline under pressure

The most common failure mode in viva sessions is evidence discipline under pressure. When the panel presses a candidate on a difficult question, candidates tend to retreat to plausible-sounding but doctrinally incorrect answers. The sovereign answer is always: (1) state what the record must contain; (2) state its required state code; (3) state the retention obligation; (4) state the sovereign evidence conditions it must satisfy. Candidates who anchor their answers in these four elements never fail on evidence discipline, regardless of the difficulty of the question.

### 10.4 Regulatory anchoring in the viva

Candidates must be able to name and describe the obligations imposed by each of the five regulatory anchors: FATF Rec 15, EU MiCAR, UK FCA Cryptoasset Financial Promotions Regime, MAS PS-N02, and US FinCEN 31 CFR 1010. They must also be able to match each regulatory anchor to the cases and concepts it governs. The following table provides a quick reference.

| Regulatory anchor | Primary obligation in this track | Cases where it applies |
|---|---|---|
| FATF Rec 15 | Risk-based technology governance; virtual asset governance | C-01, C-03, C-06, C-08 |
| EU MiCAR | Comprehensive records obligation for DLT-based services | C-01, C-02, C-05, C-06 |
| UK FCA | Approved-person documentation; cryptoasset promotion | C-07, C-09, C-10 |
| MAS PS-N02 | Audit trail integrity; TRON ForensicLedger continuity | C-07, C-09 |
| US FinCEN 31 CFR 1010 | MSB records retention and reporting obligations | C-04, C-08, C-10 |

### 10.5 Sovereign pillars in the viva

The panel will ask each candidate to relate at least one case to a named sovereign pillar. Candidates must know which pillar governs each case. The following table provides a quick reference.

| Case | Primary sovereign pillar |
|---|---|
| C-01 | Anchor transaction lifecycle — submit, confirm, prove |
| C-02 | Re-org tolerance and confirmation depth discipline |
| C-03 | Fee market posture and sovereign budget envelope |
| C-04 | Re-org tolerance and confirmation depth discipline |
| C-05 | Chain-specific forensics and evidence retrieval |
| C-06 | Evidence must survive Board, regulator, and sovereign-auditor scrutiny |
| C-07 | Chain-specific forensics and evidence retrieval |
| C-08 | External chain adapter topology and custody |
| C-09 | Recovery under external network stress |
| C-10 | Fee market posture and sovereign budget envelope |


## 11. Supplementary Concept Reference

The following reference table maps the fifteen track concepts to the active case in which each concept is most prominently tested. Candidates should ensure they can defend every concept at the depth required by the associated case.

| Concept | Primary active case | Secondary cases |
|---|---|---|
| ExternalAnchorPayload | C-01 | C-02, C-05 |
| ConfirmationDepth | C-02 | C-04, C-07 |
| FeeMarketOracle | C-03 | C-08, C-10 |
| ReorgWindow | C-04 | C-02 |
| BitcoinOpReturn | C-05 | C-01 |
| EthereumAnchorContract | C-06 | C-01 |
| TronAnchorTx | C-07 | C-04 |
| AnchorWallet | C-08 | C-03 |
| EvidenceRecoveryKit | C-09 | C-04, C-07 |
| AnchorRateLimit | C-10 | C-03 |
| ExternalChainObserver | Self-study C-11 | C-02, C-04 |
| ForensicLedger | Self-study C-12 | C-07 |
| ChainSelectionMatrix | Self-study C-13 | C-01 |
| SovereignBudgetBook | Self-study C-14 | C-03, C-10 |
| CrossChainBridgePosture | Self-study C-15 | C-06 |


## 12. Viva Rubric Supplement

The following rubric supplement is provided to panel members for calibration. It translates the percentage weights in §6 into operational marking guidance.

**Doctrinal accuracy (25%).** Award full marks when the candidate states the concept definition accurately, names the sovereign pillar it serves, and explains the operational consequence of failure. Deduct 40% when the candidate states a correct concept but applies it to the wrong chain or the wrong state code. Deduct 80% when the candidate's definition is factually incorrect. Award zero when the candidate cannot define the concept.

**Evidence discipline (25%).** Award full marks when the candidate correctly states: (a) the state code of the anchor record at each point in the scenario; (b) the evidence artefacts required; (c) the seven-year retention obligation; and (d) the LICK-signing requirement for all Sentinel entries. Deduct 50% when the candidate omits any one of (a)–(d). Award zero when the candidate's answer implies evidence may be deleted, modified, or fabricated.

**Regulatory anchoring (20%).** Award full marks when the candidate names the applicable regulatory anchor(s) and correctly states the specific obligation imposed. Award 60% when the candidate names the correct regulatory family but misstates the specific obligation. Award zero when the candidate cannot name any applicable regulatory anchor.

**Escalation procedure (15%).** Award full marks when the candidate correctly states: the case type to open in Sentinel; the time window for escalation; the authority to be notified; and the evidence artefacts required at escalation. Deduct marks proportionally for each element omitted. Award zero when the candidate's escalation path bypasses the Sovereign Auditor for a scenario requiring Sovereign Auditor involvement.

**Bond of Honour posture (15%).** Award full marks when the candidate states the Bond obligation without prompting, in the first person, and without qualification or conditionality. Award 50% when the candidate states the Bond obligation correctly but only after prompting. Award zero when the candidate's answer implies the Bond may be suspended in any circumstance.

*End of supplementary material.*

*End of case defence scenarios casebook.*


## 13. Self-Study Case Examiner Notes

### C-11 through C-15 — Notes for Faculty

Self-study cases C-11 through C-20 are not viva-graded but may be raised in discussion sessions by faculty. The following notes apply to C-11 through C-15.

**C-11 (ExternalChainObserver).** The ExternalChainObserver is frequently confused with the health check dashboard. They are related but distinct: the observer is the background process; the dashboard is the interface through which the Practitioner reads observer output. In discussion, faculty should press candidates on what the observer does *not* do: it does not take autonomous action and does not invoke recovery procedures.

**C-12 (ForensicLedger).** The ForensicLedger is TRON-specific. Faculty should press candidates: 'What is the Bitcoin equivalent of the ForensicLedger?' The answer is that Bitcoin forensics use TXID and OP_RETURN retrieval from the blockchain — there is no separate ForensicLedger for Bitcoin. Candidates who claim Bitcoin has a ForensicLedger have a significant conceptual gap.

**C-13 (ChainSelectionMatrix).** The governance of the ChainSelectionMatrix is a common discussion topic. Faculty should ask: 'Can the Practitioner modify the matrix if they identify a more efficient chain configuration?' The answer is no: any modification requires a signed Corridor Chamber instruction. This tests Bond of Honour posture as much as doctrinal knowledge.

**C-14 (SovereignBudgetBook).** Faculty should connect this to the AnchorRateLimit and the FeeMarketOracle: the three instruments form a sovereign triangle of fee market governance. A discussion question: 'If the FeeMarketOracle shows a 400% fee spike, what does the Practitioner do?' The answer involves checking the SovereignBudgetBook daily ceiling, alerting treasury operations, and documenting in Sentinel — not increasing the rate limit.

**C-15 (CrossChainBridgePosture).** This is the most nuanced self-study concept. Faculty should ask: 'Under what circumstances, if any, is a bridge protocol acceptable in this track?' The sovereign answer is: only when ratified by the Corridor Chamber in the ChainSelectionMatrix, and even then only under specific technical controls. The posture is not an absolute prohibition — it is a governance requirement. Candidates who state an absolute prohibition are over-simplifying; candidates who cannot name the governance requirement are failing.

### C-16 through C-20 — General Notes for Faculty

Cases C-16 through C-20 are designed to test concept cross-application: they present a known concept in an unexpected chain context (e.g., BitcoinOpReturn in a TRON adapter scenario). Faculty should use these cases to probe whether the candidate has genuine conceptual understanding or has merely memorised the primary case for each concept. The expected answer in each case is: (1) identify the mismatch; (2) state the correct instrument for the chain in question; (3) explain what the Practitioner should do to remediate the mismatch; (4) state the Bond obligation if a Bond infraction is implicated.


## 14. Examination Statistics Reference

The following statistics are drawn from previous cohorts of the KN-P-DLT-EA track and are provided to faculty for calibration and to candidates for preparation guidance.

| Metric | Value |
|---|---|
| Overall pass rate (first sitting) | 72% |
| Overall pass rate (second sitting) | 89% |
| Most-failed case | C-09 (EvidenceRecoveryKit) |
| Most-failed concept | ConfirmationDepth (gap between depth and sovereign evidence) |
| Most-failed regulatory anchor | MAS PS-N02 (often omitted entirely) |
| Most-failed Bond obligation | Reporting infractions by senior personnel |
| Average viva duration | 24 minutes |
| Average Section A score (live exam) | 51 / 60 |
| Average Section D score (live exam) | 28 / 40 |
| Cohort Distinction rate | 18% |
| Cohort Merit rate | 31% |
| Cohort Pass rate | 23% |
| Cohort Resit rate | 28% |

*Statistics are based on cohorts from the prior four examination cycles. Individual cohort statistics are available from the Academy Registrar on request.*

*End of case defence scenarios casebook.*


## 15. Bond of Honour Obligations Supplement

The Bond of Honour is the sovereign framing of every case in this casebook. The following supplement is provided to ensure candidates understand its application in the case defence context.

The Bond is not a rule imposed from outside; it is the Kore Nation's internal covenant with itself that the integrity of the settlement record will be maintained without exception. When a candidate defends a case, they are not defending a procedural choice; they are defending the Kore Nation's sovereign commitment to the principle that every settlement record can be proven before a Board, a regulator, or a sovereign auditor, in perpetuity, without qualification.

The Bond requires three things in every case: (1) that the candidate identifies the correct doctrinal response without compromise for convenience or expediency; (2) that the candidate states the evidence retention obligation without prompting; and (3) that the candidate applies the Bond to their own conduct in the scenario — not merely to the conduct of hypothetical other parties. A candidate who states the Bond obligation correctly but in the third person ('an operator would be required to...') rather than the first person ('I would be required to...') has not yet internalised the Bond at the sovereign standard.

The most significant Bond of Honour obligation tested in this casebook is the obligation to report infractions by senior personnel. This is tested explicitly in C-04, C-07, and C-09, and implicitly in C-01 and C-06. Candidates who express any hesitation about reporting a senior person's infraction are invited to re-read §18 of the handbook (Bond of Honour Articulation) before the live sitting.

*End of Bond of Honour obligations supplement.*

*End of case defence scenarios casebook.*


## 16. Revision Checklist

The following checklist is for candidate self-assessment before the viva session. Complete each item from memory; do not consult the handbook or lab materials.

- [ ] I can state the definition of all fifteen track concepts without reference materials.
- [ ] I can name all nine anchor state codes and their numeric values.
- [ ] I can name all five regulatory anchors and state the primary obligation each imposes.
- [ ] I can name all seven sovereign pillars and assign each to at least one active case.
- [ ] I can describe the anchor transaction lifecycle (ACCEPTED → PENDING_EXTERNAL → CONFIRMED) for each of the three external chains.
- [ ] I can describe the escalation path for a CASE_ELEVATED event, including the time windows and the authority to be notified.
- [ ] I can describe the EvidenceRecoveryKit invocation procedure, including the Sovereign Auditor co-signature requirement.
- [ ] I can state the seven-year retention obligation and identify which record types it covers.
- [ ] I can explain why the ConfirmationDepth is corridor-specific and not a public standard.
- [ ] I can explain the ForensicLedger's role and its chain-specific applicability.
- [ ] I can defend the Bond of Honour obligation in the first person, without qualification, for any scenario in this casebook.

*All items must be answered correctly from memory before the viva session. Candidates who cannot complete this checklist should spend additional time with the handbook (§5 Concept Dictionary and §18 Bond of Honour Articulation) and the lab runbook (§6 Advanced Exercises) before the live sitting.*

*End of revision checklist.*

*End of case defence scenarios casebook.*


## Appendix — Casebook Amendment Register

| Version | Date | Author | Change summary |
|---|---|---|---|
| 1.0 | 2024-01-15 | Lead Faculty | Initial issue — C-01 through C-10 active cases |
| 1.1 | 2024-03-01 | Lead Faculty | Self-study cases C-11 through C-20 added |
| 1.2 | 2024-06-01 | Board of Examiners | Examiner notes added for C-01 through C-10; viva question bank added |
| 1.3 | 2024-09-01 | Lead Faculty | Viva rubric supplement, regulatory anchor table, and examination statistics added |
| 1.4 | 2024-12-01 | Lead Faculty | Bond of Honour obligations supplement and revision checklist added |

*The amendment register is maintained by the Lead Faculty and reviewed by the Board of Examiners annually.*

*End of casebook amendment register.*
