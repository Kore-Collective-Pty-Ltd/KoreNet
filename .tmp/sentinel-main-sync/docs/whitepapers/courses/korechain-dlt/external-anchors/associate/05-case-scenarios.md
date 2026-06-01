# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT External Anchors Associate credential (`KN-A-DLT-EA`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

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

**Track.** External Anchors | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `ExternalAnchorPayload`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `ConfirmationDepth`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `FeeMarketOracle`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `TRON adapter` | **Concept.** `ReorgWindow`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `BitcoinOpReturn`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `EthereumAnchorContract`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `Ethereum adapter (Nethereum)` | **Concept.** `TronAnchorTx`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `TRON adapter` | **Concept.** `AnchorWallet`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `EvidenceRecoveryKit`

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

**Track.** External Anchors | **Level.** Associate | **Module.** `Bitcoin adapter (Nethereum/NBitcoin variants)` | **Concept.** `AnchorRateLimit`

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

## Appendix A — Self-Study Case Notes (Model Paths)

The following model notes accompany the self-study cases C-11 through C-20. Candidates use these notes after completing their independent analysis to identify gaps in their reasoning. Faculty use them in Week 7 evidence bundle surgery.

---

### C-11 — ExternalChainObserver Independence Breach: Model Notes

**Scenario recap.** An `ExternalChainObserver` is configured to use the same provider endpoint as the anchor submission client. A re-org on the Bitcoin network is not independently detected; the corridor finalises an anchor record that is invalidated by the re-org.

**Model path.** The candidate should identify that `ExternalChainObserver` sovereignty requires independence from the submission client. The observation is not a redundant duplicate; it is the primary proof that an external party, not the submitting corridor, witnessed the anchor. When the observer uses the same endpoint as the submission client, independence is structurally compromised. The candidate should:

1. Name the regulatory anchor: FATF Recommendation 15 requires that evidence of crypto-asset activity be independently verifiable.
2. Identify the failure: the re-org invalidated the anchor at block height less than the sovereign confirmation depth (6 for Bitcoin). The corridor had already recorded `state_code=3` (CONFIRMED) based on the 6-block depth; the re-org removed those blocks, returning the anchor to `state_code=1` (PENDING) without the corridor detecting the reversion.
3. Describe the corrective step: all records in the affected re-org window must be flagged as `evidence_suspect=true`. The `ForensicLedger` records affected must be updated to reflect the reverted state. A Sentinel `CASE_ELEVATED` is opened. A Practitioner is engaged to invoke the `EvidenceRecoveryKit` if the re-org depth exceeds the sovereign re-org window.
4. Describe the remediation: the `ExternalChainObserver` must be reconfigured to use a different provider endpoint from the submission client. The Corridor Chamber ratifies the new configuration before anchor submissions resume.

**Regulatory context.** FATF Recommendation 15 and MiCAR both require that Virtual Asset Service Providers maintain evidence of transactions that can be independently verified by third parties. Evidence produced by the same system that generated the transaction does not satisfy this requirement. The sovereign requirement for `ExternalChainObserver` independence is a direct reflection of this regulatory principle.

---

### C-12 — ForensicLedger Root Hash Mismatch: Model Notes

**Scenario recap.** A regulator requests forensic proof that KoreChain root `b7f3d1...` was anchored on Ethereum. The `ForensicLedger` returns a record, but the `eth_tx_hash` references a transaction whose OP_RETURN payload does not match the claimed root hash.

**Model path.** The candidate should identify this as a `ForensicLedger` integrity failure. The root hash in the ledger does not correspond to the payload in the on-chain transaction. The candidate should:

1. Name the concept in failure: `ForensicLedger` integrity, mapped to `ExternalAnchorPayload` serialisation, mapped to pillar 5 (chain-specific forensics) and pillar 7 (evidence must survive scrutiny).
2. Identify the two possible causes: a ledger write error (the wrong `eth_tx_hash` was recorded against this root hash) or a payload construction error (the payload in the Ethereum transaction contained a different root hash than intended).
3. Describe the immediate corrective step: all `ForensicLedger` records for the affected corridor time window must be flagged as `evidence_suspect=true`. A Sentinel `CASE_ELEVATED` is opened. The Lead Faculty (in training context) or Practitioner (in operational context) is notified immediately.
4. Describe the forensic investigation path: the `ForensicLedger` record is compared against the raw Ethereum transaction payload. If the payload in the transaction matches the requested root hash, the ledger record has the wrong `eth_tx_hash` and must be corrected via the `FORENSIC_LEDGER_CORRECTION` procedure co-signed by the Sovereign Auditor. If the payload does not match, the anchor submission itself was flawed.
5. Name the regulatory consequence: under EU MiCAR, evidence submitted to a competent authority that is shown to be incorrect constitutes a material failure; the corridor must notify the authority and provide a corrected evidence bundle within the required timeframe.

---

### C-13 — AnchorRateLimit Burst Waiver Misuse: Model Notes

**Scenario recap.** A corridor operator applies a burst waiver to submit 12 Bitcoin anchor transactions in a single 15-minute window, citing a "backlog". The burst waiver is self-authorised by the operator without Corridor Chamber review.

**Model path.** The candidate should identify that self-authorised burst waivers are a sovereign control failure. The `AnchorRateLimit` burst waiver procedure requires Corridor Chamber authorisation; an operator cannot self-authorise. The candidate should:

1. Name the concept in failure: `AnchorRateLimit` and `SovereignBudgetBook`, mapped to pillar 3 (fee market posture and sovereign budget envelope) and pillar 7.
2. Identify the compounding problem: 12 submissions in a single window also creates a `SovereignBudgetBook` overrun risk unless the fee budget is 12x the normal per-period allocation. Even if the fees are within budget, the self-authorisation is a sovereign control breach.
3. Describe the immediate corrective step: the operator documents all 12 submissions. A Sentinel `CASE_OPEN` is opened for the self-authorised waiver. The Corridor Chamber is notified and retroactively reviews the submissions. If any submission is rejected by the Corridor Chamber retroactively, its associated `ForensicLedger` records must be flagged.
4. Describe the remediation: the Corridor Chamber issues written guidance clarifying that all burst waiver requests, including retrospective ratification requests, require formal authorisation. The operator record is updated to reflect the infraction.

---

### C-14 — EvidenceRecoveryKit Associate Scope Overreach: Model Notes

**Scenario recap.** An Associate credential holder attempts to directly invoke the `EvidenceRecoveryKit` during a corridor evidence gap incident. The invocation is made without escalation to a Practitioner.

**Model path.** The candidate should identify this as a scope breach. Associates do not invoke the `EvidenceRecoveryKit`; they recognise the conditions for invocation and escalate. The candidate should:

1. Name the concept in failure: `EvidenceRecoveryKit` and the Associate tier scope, mapped to pillar 5 (chain-specific forensics and evidence retrieval) and the Bond of Honour principle that each credential tier acts within its authorised scope.
2. Identify the harm: an Associate invoking the kit may not have the technical authority to co-sign the reconstruction output with the Sovereign Auditor, making the reconstructed evidence legally suspect. The invocation itself is a corridor entitlement breach.
3. Describe the correct Associate action: detect the evidence gap, flag all affected records as `evidence_suspect=true`, open a Sentinel `CASE_ELEVATED`, and escalate to a Practitioner within the SLO (90 seconds for write-path escalation or 300 seconds for batch escalation).
4. Describe the remediation: the Associate documents the evidence gap and their escalation steps. The escalation dossier is signed and submitted to the Practitioner. The Practitioner decides whether to invoke the kit. If the kit has already been invoked by the Associate, the Practitioner must review the reconstruction output and co-sign with the Sovereign Auditor only if satisfied with its integrity.

---

### C-15 — CrossChainBridgePosture Unratified Configuration: Model Notes

**Scenario recap.** An Ethereum fee ceiling breach triggers TRON fallback routing. The `CrossChainBridgePosture` document governing the fallback has not been ratified by the Corridor Chamber since the last TRON network upgrade. The fallback routing proceeds automatically but uses stale configuration.

**Model path.** The candidate should identify that an unratified bridge posture document is a sovereign governance failure. The candidate should:

1. Name the concept in failure: `CrossChainBridgePosture`, mapped to pillar 1 (external chain adapter topology) and the governance requirement that all adapter configuration must be Corridor Chamber ratified before operational use.
2. Identify the immediate risk: the fallback routes to TRON using configuration that may not reflect the current TRON network state — for example, the `ConfirmationDepth` or the `ReorgWindow` may have changed. Anchor records produced during the fallback period may be based on incorrect confirmation thresholds.
3. Describe the immediate corrective step: all anchor records produced during the fallback period must be flagged as `evidence_suspect=true`. A Sentinel `CASE_ELEVATED` is opened. The Corridor Chamber is convened on an emergency basis to review and ratify the bridge posture document.
4. Describe the remediation: the corridor implements a pre-submission bridge posture version check. Before routing a transaction to TRON via fallback, the system confirms that the `CrossChainBridgePosture` version in the routing configuration matches the ratified version in the Corridor Chamber registry. A version mismatch halts routing and opens a Sentinel `CASE_OPEN`.

---

### C-16 — SovereignBudgetBook Reconciliation Overrun: Model Notes

**Scenario recap.** At period close, the `SovereignBudgetBook` shows a 35% overrun against the Bitcoin anchor fee budget. The overrun was not detected in real-time because the `AnchorRateLimit` was operating correctly within its 1-per-window limit.

**Model path.** The candidate should identify that the rate limit is a preventive control on frequency, not on fee amount. The budget book overrun arose because the Bitcoin network fee market increased significantly mid-period, causing each individual anchor transaction to cost more than budgeted. The candidate should:

1. Name the concept in failure: `SovereignBudgetBook` and `FeeMarketOracle`, mapped to pillar 3 (fee market posture and sovereign budget envelope).
2. Identify the control gap: the `FeeMarketOracle` was applying the 1.25x multiplier correctly, but the budget was set against a base fee that was no longer representative of the current fee market. The fee ceiling was not breached, but the cumulative cost exceeded the period allocation.
3. Describe the immediate corrective step: the Corridor Chamber is notified of the overrun. A `SovereignBudgetBook` overrun authorisation is requested from the Corridor Chamber. No new anchor submissions may commence for the next period until the authorisation is in place and the budget allocation is reviewed.
4. Describe the remediation: the corridor implements a mid-period budget check at 75% and 90% of the allocation. When 75% is reached, the `FeeMarketOracle` sends a budget advisory to the Corridor Chamber. When 90% is reached, submissions continue but a Board advisory is generated. The Corridor Chamber reviews budget allocations quarterly and adjusts for anticipated fee market conditions.

---

### C-17 — AnchorWallet Quorum Unavailable: Model Notes

**Scenario recap.** During a TRON anchor submission window, three of the five `AnchorWallet` custodians are unreachable. The corridor operator asks whether a 2-of-5 signature is acceptable given the urgency.

**Model path.** The candidate should identify that 2-of-5 is below the sovereign threshold and no sovereign exception exists for reducing the threshold. The candidate should:

1. Name the concept: `AnchorWallet` threshold custody (3-of-5), mapped to pillar 1 (external chain adapter topology) and pillar 7 (evidence must survive scrutiny). A 2-of-5 signed transaction cannot be proved to have been authorised by the required quorum.
2. State clearly that no urgency exception exists in the sovereign doctrine for reducing the signing threshold.
3. Describe the correct action: the corridor operator initiates the emergency custodian contact protocol. Contact attempts are documented with timestamps. If a third custodian is reached within the SLO, the submission proceeds. If no third custodian can be reached within the submission window, the anchor submission is deferred and a Sentinel `CASE_OPEN` is raised.
4. Describe the escalation path: after two failed contact cycles, the Corridor Chamber is notified. The corridor suspension is documented. If the quorum gap persists beyond 24 hours, the Board of Examiners is notified and the corridor is considered suspended for governance purposes.

---

### C-18 — ConfirmationDepth Undercount on Ethereum: Model Notes

**Scenario recap.** An Ethereum anchor record is promoted to `state_code=4` (FINALIZED) after only 10 confirmations. The sovereign confirmation depth for Ethereum is 12. The undercount was caused by an off-by-two error in the confirmation counting logic.

**Model path.** The candidate should identify this as a `ConfirmationDepth` sovereign violation. FINALIZED evidence on Ethereum requires a minimum of 12 confirmations. Evidence finalised at 10 is not sovereign-compliant and must not be used in a regulatory submission. The candidate should:

1. Name the concept: `ConfirmationDepth`, mapped to pillar 4 (re-org tolerance and confirmation depth discipline) and pillar 7.
2. Identify all affected records: all Ethereum anchor records finalised with fewer than 12 confirmations during the affected period are sovereign violations.
3. Describe the corrective step: all affected records have their `state_code` reverted to `state_code=3` (CONFIRMED) and flagged as `evidence_suspect=true`. The records may be re-promoted to `state_code=4` only when the on-chain confirmation depth has been independently verified at 12 or greater.
4. Describe the root cause remediation: the confirmation counting logic is patched. The fix is tested in the sandbox against all three chain types (Bitcoin 6, Ethereum 12, TRON 19). The patch is ratified by the Corridor Chamber before deployment to the live corridor.

---

### C-19 — TronAnchorTx Missing Resource Limit: Model Notes

**Scenario recap.** A TRON anchor transaction is submitted without a resource limit configured. The transaction depletes the corridor wallet bandwidth limit and is processed but the remaining bandwidth is insufficient for subsequent transactions in the same window.

**Model path.** The candidate should identify the `TronAnchorTx` resource governance failure. The candidate should:

1. Name the concept: `TronAnchorTx`, mapped to pillar 3 (fee market posture and sovereign budget envelope) for TRON networks, where resource limits replace Ethereum fee markets.
2. Identify the consequence: subsequent anchor submissions in the same window cannot proceed until bandwidth is replenished. The corridor enters a de facto STUCK state for TRON operations.
3. Describe the corrective step: the operator calculates the remaining bandwidth and determines whether any additional anchors can proceed in the current window. If not, the window is deferred to the next KoreChain cadence (15 minutes). Affected records are flagged as at risk of missing the write-path SLO.
4. Describe the remediation: the corridor implements bandwidth pre-flight checks before each TRON anchor submission. The pre-flight check queries the TRON network for the corridor wallet bandwidth balance and compares it against the expected transaction cost. If insufficient bandwidth is available, the submission is queued for the next window and a Sentinel advisory is raised.

---

### C-20 — BitcoinOpReturn Payload Truncation: Model Notes

**Scenario recap.** A `BitcoinOpReturn` anchor payload is constructed using an 84-byte payload where the OP_RETURN script allows a maximum of 80 bytes. The transaction is rejected by the Bitcoin network as non-standard.

**Model path.** The candidate should identify this as a `BitcoinOpReturn` serialisation failure caused by exceeding the OP_RETURN payload size limit. The candidate should:

1. Name the concept: `BitcoinOpReturn` and `ExternalAnchorPayload`, mapped to pillar 1 (external chain adapter topology) and pillar 5 (chain-specific forensics and evidence retrieval).
2. Identify the Bitcoin protocol constraint: standard OP_RETURN scripts in Bitcoin allow a maximum of 80 bytes of arbitrary data. Payloads exceeding this limit are rejected by non-upgraded nodes as non-standard.
3. Describe the consequence of the rejection: `state_code` remains at `state_code=1` (PENDING); the transaction is rejected before mempool acceptance. The anchor is not recorded on Bitcoin for this window.
4. Describe the corrective step: the corridor operator identifies the payload construction error, corrects the serialisation logic to produce a payload within 80 bytes, and resubmits the anchor transaction. The original failed submission is recorded with `state_code=0` (REJECTED) and flagged in the corridor error log.
5. Describe the root cause remediation: the `ExternalAnchorPayload` serialisation function for the Bitcoin adapter is updated to enforce an 80-byte hard limit before transmission. A payload that exceeds 80 bytes raises a `PAYLOAD_OVERFLOW_EXCEPTION` and prevents submission. The exception is a Sentinel advisory event.

---

## Appendix B — Case Defence Rubric: Detailed Criteria Guidance

The following detailed guidance supplements the rubric table at §10 of the main case scenarios document.

**Criterion 1 — Doctrinal accuracy (3 marks).** The candidate correctly names the primary concept in failure, maps it to the correct sovereign pillar, and uses the canonical concept name without prompting. Partial marks are awarded if the concept is named but the pillar mapping is incorrect, or if the concept is described accurately but not named.

**Criterion 2 — Evidence discipline (3 marks).** The candidate identifies the specific evidence artefact type affected, describes the evidence state change required (for example, flagging records as `evidence_suspect=true`), and understands the difference between evidence that is usable and evidence that is suspect. Partial marks are awarded if the candidate identifies the affected artefact but does not describe the state change obligation.

**Criterion 3 — Regulatory anchoring (3 marks).** The candidate names the correct regulatory anchor (FATF Rec 15, MiCAR, FCA regime, MAS PS-N02, or FinCEN 31 CFR 1010), states its geographic or institutional scope, and explains its applicability to the scenario. Naming the anchor without scope or applicability earns partial marks.

**Criterion 4 — Escalation procedure (3 marks).** The candidate identifies the correct escalation path (Sentinel CASE_OPEN, CASE_ELEVATED, Lead Faculty, Board, Sovereign Auditor, Corridor Chamber), states the timeframe, and explains what evidence is produced by the escalation act itself. Identifying escalation without specifying the target or timeframe earns partial marks.

**Criterion 5 — Bond of Honour posture (3 marks).** The candidate closes the defence with a Bond of Honour affirmation, applies Bond of Honour framing to the responsibility for the incident, and correctly identifies whether the incident creates a Bond reportable event. Omitting Bond of Honour entirely earns zero marks on this criterion regardless of the quality of the doctrinal analysis.

*End of case scenarios and model notes.*

## Appendix C — Evidentiary Recording Standards for Case Defences

Every active case defence at the Associate tier produces a sovereign evidence record. The following standards apply to the evidentiary record of a viva or case exercise session.

**Record content.** The evidentiary record of a case defence contains: the case identifier, the candidate reference, the date and time, the names of the panel members, the scenario text presented, each panel question asked (verbatim), a summary of the candidate response, and the rubric score awarded for each criterion.

**Record custody.** The evidentiary record is produced by the panel immediately after the candidate leaves the room. The record is LICK-signed by the Lead Panel Member. The record is retained for seven years from the date of the defence.

**Record correction.** If a panel member disputes the summary of a candidate response, the correction is noted alongside the original record with the dissenting member signature. The correction does not change the rubric score without a formal moderation review.

**Candidate access.** The candidate receives the rubric score sheet (criterion scores and aggregate) within 24 hours. The full evidentiary record is not released to the candidate except under a formal appeal procedure.

## Appendix D — Panel Question Bank for Supplementary Viva Practice

The following questions are drawn from the governing concepts not already covered in cases C-01 through C-10. They are suitable for supplementary viva practice in Week 7 and for faculty use in identification spot-checks throughout delivery.

**ForensicLedger retrieval.**
1. A regulator asks you to prove that KoreChain root `r9a2e7...` was anchored on Bitcoin. Walk me through every step of the retrieval, naming each API endpoint and each data field you inspect.
2. The `ForensicLedger` returns a record but the `btc_tx_hash` field is null. What does this tell you, and what do you do?
3. Can a `ForensicLedger` record be deleted or corrected without a co-signed correction procedure? Explain the consequence if it were deleted without authorisation.

**ExternalChainObserver.**
4. Why must the `ExternalChainObserver` use a different provider endpoint from the anchor submission client? What regulatory principle supports this requirement?
5. The `ExternalChainObserver` has been offline for four hours. What is the sovereign consequence for all anchor records produced during that period?
6. Can an anchor record be promoted to FINALIZED without `ExternalChainObserver` confirmation? Explain your answer with reference to the state machine.

**ChainSelectionMatrix.**
7. The `ChainSelectionMatrix` is used to determine which external chain to anchor against. What factors does it evaluate?
8. A corridor is configured to use Bitcoin as primary and Ethereum as secondary. The `ChainSelectionMatrix` has not been updated since the Ethereum confirmation depth changed. What is the consequence?
9. Who is authorised to update the `ChainSelectionMatrix`? What evidence must be produced when it is updated?

**SovereignBudgetBook.**
10. Explain the difference between the `AnchorRateLimit` as a preventive control and the `SovereignBudgetBook` as a detective control.
11. A period ends with a 20% budget overrun. What must happen before the next period anchor submissions can commence?
12. The `SovereignBudgetBook` reconciliation record is not LICK-signed. Is it a sovereign evidence artefact? Explain.

**CrossChainBridgePosture.**
13. A `CrossChainBridgePosture` document is in draft stage when a fee ceiling breach triggers fallback routing. What happens?
14. How often must the `CrossChainBridgePosture` be reviewed and re-ratified?
15. Name two conditions that would trigger an automatic update obligation for the `CrossChainBridgePosture`.

**AnchorRateLimit.**
16. State the default Bitcoin anchor submission rate limit and the burst allowance. Who authorises the burst waiver?
17. What is the consequence of sustaining a rate limit breach beyond the waiver window?
18. Can the `AnchorRateLimit` be set to zero? What is the operational consequence?

**TronAnchorTx.**
19. Describe the TRON-specific resource constraints that govern anchor transaction submission. How do they differ from Ethereum fee mechanics?
20. A TRON anchor transaction is stuck in PENDING after 20 blocks. What does this indicate and what action do you take?
21. State the TRON sovereign confirmation depth and explain how it was calibrated against the Bitcoin and Ethereum depths.

**AnchorWallet.**
22. What is the minimum signing quorum for `AnchorWallet` threshold custody? What happens if quorum is unavailable?
23. One of the five custodians has resigned from the corridor. What must be done before the next anchor submission window?
24. Is it acceptable for one custodian to hold two of the five keys? Explain the sovereign governance position.

## Appendix E — Assessment Rubric Numerical Reference

| Criterion | Marks available | Distinguishing mark (80%+) | Pass mark (60-79%) | Fail mark (<60%) |
|---|---|---|---|---|
| Doctrinal accuracy | 3 | Names concept, pillar, and module without prompting | Names concept and pillar; module inferred | Concept misidentified or unnamed |
| Evidence discipline | 3 | Names artefact, state change, and retention standard | Names artefact and state change | Artefact not identified |
| Regulatory anchoring | 3 | Names anchor, scope, and applicability | Names anchor and scope | Anchor not named |
| Escalation procedure | 3 | Names target, timeframe, and evidence produced | Names target and timeframe | Escalation not identified |
| Bond of Honour posture | 3 | Bond invoked; Bond-reportable status stated | Bond invoked | Bond omitted |
| **Total per case** | **15** | **≥12** | **9–11** | **<9** |

A candidate who scores 0 on the Bond of Honour criterion for three or more cases is referred for a Bond of Honour review regardless of their aggregate case score.

*End of appendices. The case scenarios and model notes are sovereign artefacts. They are retained for seven years and reviewed before each new cohort.*

## Appendix F — Regulatory Anchor Quick Reference for Case Preparation

| Regulatory anchor | Jurisdiction | Core obligation for External Anchors | Key concept tested |
|---|---|---|---|
| FATF Recommendation 15 | International (FATF member states) | VASPs must apply FATF standards to virtual asset activities; evidence of crypto-asset transactions must be independently verifiable | ExternalChainObserver independence; ForensicLedger integrity |
| EU MiCAR | European Union | Crypto-asset service providers must maintain accurate, verifiable records of all transactions; audit trail must survive regulatory inspection | ExternalAnchorPayload integrity; evidence retention for 5+ years (minimum under MiCAR; 7 years under sovereign standard) |
| UK FCA Cryptoasset Financial Promotions Regime | United Kingdom | Firms communicating with UK persons about cryptoassets must be FCA registered or exempt; evidence standards apply to all communicated claims | Fee market posture (FeeMarketOracle) in promotional materials; EvidenceRecoveryKit for disputed claims |
| MAS PS-N02 | Singapore | Payment service licensees must maintain electronic records of all transactions and produce them on request within required timeframes | ForensicLedger retrieval within 72-hour window; ExternalAnchorPayload completeness |
| US FinCEN 31 CFR Part 1010 | United States | Money services businesses must maintain records of transactions above threshold values and produce them to FinCEN on request | AnchorRateLimit as evidence of transaction volume control; SovereignBudgetBook for fee audit trail |

**Using this table in case preparation.** When preparing for a viva or case exercise, candidates should for each scenario: identify the primary regulatory anchor, state its jurisdiction and the specific obligation it imposes on the corridor, and explain how the named concept failure creates a regulatory breach. A candidate who names the anchor without stating the obligation earns partial marks; a candidate who names neither earns zero marks on the regulatory anchoring criterion.

## Appendix G — Case Preparation Self-Assessment Checklist

Candidates use the following checklist before each case practice session or viva to confirm they are ready to defend the scenario.

| Preparation item | Self-assessment question |
|---|---|
| Concept identification | Can I name the primary concept in failure without prompting? |
| Pillar mapping | Can I state which of the seven sovereign pillars this concept belongs to? |
| Module mapping | Can I identify which module (KoreChain / Bitcoin adapter / Ethereum adapter / TRON adapter) owns this concept? |
| Failure consequence | Can I describe in one sentence what breaks when this concept fails? |
| Evidence artefact | Can I name the specific evidence artefact affected and its state change obligation? |
| Regulatory anchor | Can I name the regulatory anchor, its jurisdiction, and its obligation? |
| Escalation path | Can I name the escalation target, the timeframe, and the evidence produced by the escalation act? |
| Corrective action | Can I describe the corrective action in three steps or fewer? |
| Bond of Honour framing | Can I close my defence with a Bond of Honour affirmation that is specific to this scenario? |
| Sovereign constants | Can I state all relevant sovereign constants (confirmation depths, SLO values, fee parameters) without reference to notes? |

A candidate who cannot answer yes to at least eight of these ten questions before entering the viva is not ready. The candidate should identify which questions they are unable to answer and focus preparation on those areas.

*End of case scenarios document.*

## Appendix H — Sovereign Evidence Checklist for Case Artefacts

When a case defence requires the candidate to produce or reference an evidence artefact, the following checklist confirms that the artefact meets the sovereign standard.

| Check | Requirement | Status field |
|---|---|---|
| anchor_tx_id populated | The external chain transaction hash must be present; null is not acceptable for FINALIZED evidence | anchor_tx_id |
| state_code correct | For presentation as sovereign evidence, state_code must be 4 (FINALIZED) or above; CONFIRMED (3) may be used only under documented Corridor Chamber waiver | state_code |
| LICK signature present | The record must carry a valid HMAC-SHA256 integrity layer and RSA-4096 non-repudiation signature | lick_signature |
| Retention timestamp | The record must carry the timestamp from which the seven-year retention period is counted | created_at or anchored_at |
| evidence_suspect flag clear | If evidence_suspect=true, the artefact must not be presented as sovereign evidence without Practitioner clearance | evidence_suspect |
| Confirmation depth satisfied | The on-chain confirmation count at FINALIZED must be at or above the sovereign depth for the chain (Bitcoin 6, Ethereum 12, TRON 19) | confirmation_depth |
| ForensicLedger entry present | A ForensicLedger record must exist linking the KoreChain root_hash to the external_tx_hash for this chain | ForensicLedger.root_hash |

A candidate who references an artefact that fails any of these checks without identifying the failure earns zero marks on the evidence discipline criterion for that question.

*This checklist is a study aid; it is not provided to candidates during examination.*

---

**Document information.** Case scenarios version: current. Credential: KN-A-DLT-EA. Programme: KoreChain-DLT. Track: External Anchors. Tier: Associate. Retention: seven years from date of issue. Classification: Candidate and Faculty.

---

**Acknowledgement of Bond of Honour.** Every candidate who uses this document acknowledges that the case scenarios and model paths contained within it are sovereign institutional materials. Reproducing, distributing, or discussing the model paths with candidates who have not yet sat the relevant assessment is a Bond of Honour infraction. The candidate who discovers such a disclosure is under Bond obligation to report it to the Lead Faculty immediately and unconditionally.

**Corrigenda.** Any factual error in this document is reported to the Lead Faculty. The Lead Faculty and External Examiner co-sign a corrigendum before the correction is published. A corrigendum is itself a sovereign artefact retained alongside the document it corrects.



The Kore Nation Academy issues this document under the authority of the Board of Examiners. It is issued to registered credential candidates and faculty only.
