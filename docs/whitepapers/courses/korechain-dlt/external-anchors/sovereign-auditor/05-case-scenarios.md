# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `ExternalAnchorPayload`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `ConfirmationDepth`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `FeeMarketOracle`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `TRON adapter` | **Concept.** `ReorgWindow`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `BitcoinOpReturn`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `EthereumAnchorContract`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `TronAnchorTx`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `TRON adapter` | **Concept.** `AnchorWallet`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `EvidenceRecoveryKit`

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

**Track.** External Anchors | **Level.** Sovereign Auditor | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `AnchorRateLimit`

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
