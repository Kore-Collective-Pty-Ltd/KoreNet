# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:external-anchors:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:external-anchors:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:external-anchors:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:external-anchors:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:external-anchors:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 4h | L-01 — `ExternalAnchorPayload` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the External Anchors track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: Bitcoin adapter (Nethereum/NBitcoin variants) — `FeeMarketOracle` and `ReorgWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Bitcoin adapter (Nethereum/NBitcoin variants) — `FeeMarketOracle` and `ReorgWindow` | Handbook §4.2 |
| Lab | 4h | L-02 — `FeeMarketOracle` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (Bitcoin adapter (Nethereum/NBitcoin variants)) and §5.3–4 (`FeeMarketOracle`, `ReorgWindow`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: Ethereum adapter (Nethereum) — `BitcoinOpReturn` and `EthereumAnchorContract`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Ethereum adapter (Nethereum) — `BitcoinOpReturn` and `EthereumAnchorContract` | Handbook §4.3 |
| Lab | 4h | L-03 — `BitcoinOpReturn` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (Ethereum adapter (Nethereum)) and §5.5–6 (`BitcoinOpReturn`, `EthereumAnchorContract`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: TRON adapter — `TronAnchorTx` and `AnchorWallet`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | TRON adapter — `TronAnchorTx` and `AnchorWallet` | Handbook §4.4 |
| Lab | 4h | L-04 — `TronAnchorTx` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (TRON adapter) and §5.7–8 (`TronAnchorTx`, `AnchorWallet`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreChain — `EvidenceRecoveryKit` and `AnchorRateLimit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `EvidenceRecoveryKit` and `AnchorRateLimit` | Handbook §4.1 |
| Lab | 4h | L-05 — `EvidenceRecoveryKit` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.9–10 (`EvidenceRecoveryKit`, `AnchorRateLimit`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: Bitcoin adapter (Nethereum/NBitcoin variants) — `ExternalChainObserver` and `ForensicLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Bitcoin adapter (Nethereum/NBitcoin variants) — `ExternalChainObserver` and `ForensicLedger` | Handbook §4.2 |
| Lab | 4h | L-06 — `ExternalChainObserver` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (Bitcoin adapter (Nethereum/NBitcoin variants)) and §5.11–12 (`ExternalChainObserver`, `ForensicLedger`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: Ethereum adapter (Nethereum) — `ChainSelectionMatrix` and `SovereignBudgetBook`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Ethereum adapter (Nethereum) — `ChainSelectionMatrix` and `SovereignBudgetBook` | Handbook §4.3 |
| Lab | 4h | L-07 — `ChainSelectionMatrix` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (Ethereum adapter (Nethereum)) and §5.13–14 (`ChainSelectionMatrix`, `SovereignBudgetBook`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: TRON adapter — `CrossChainBridgePosture` and `ExternalAnchorPayload`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | TRON adapter — `CrossChainBridgePosture` and `ExternalAnchorPayload` | Handbook §4.4 |
| Lab | 4h | L-08 — `CrossChainBridgePosture` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (TRON adapter) and §5.15–1 (`CrossChainBridgePosture`, `ExternalAnchorPayload`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: KoreChain — `ConfirmationDepth` and `FeeMarketOracle`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ConfirmationDepth` and `FeeMarketOracle` | Handbook §4.1 |
| Lab | 4h | L-09 — `ConfirmationDepth` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.2–3 (`ConfirmationDepth`, `FeeMarketOracle`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: Bitcoin adapter (Nethereum/NBitcoin variants) — `ReorgWindow` and `BitcoinOpReturn`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Bitcoin adapter (Nethereum/NBitcoin variants) — `ReorgWindow` and `BitcoinOpReturn` | Handbook §4.2 |
| Lab | 4h | L-10 — `ReorgWindow` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (Bitcoin adapter (Nethereum/NBitcoin variants)) and §5.4–5 (`ReorgWindow`, `BitcoinOpReturn`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: Ethereum adapter (Nethereum) — `EthereumAnchorContract` and `TronAnchorTx`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Ethereum adapter (Nethereum) — `EthereumAnchorContract` and `TronAnchorTx` | Handbook §4.3 |
| Lab | 4h | L-11 — `EthereumAnchorContract` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (Ethereum adapter (Nethereum)) and §5.6–7 (`EthereumAnchorContract`, `TronAnchorTx`). Lab exercise L-11. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: TRON adapter — `AnchorWallet` and `EvidenceRecoveryKit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | TRON adapter — `AnchorWallet` and `EvidenceRecoveryKit` | Handbook §4.4 |
| Lab | 4h | L-12 — `AnchorWallet` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (TRON adapter) and §5.8–9 (`AnchorWallet`, `EvidenceRecoveryKit`). Lab exercise L-12. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreChain — `AnchorRateLimit` and `ExternalChainObserver`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AnchorRateLimit` and `ExternalChainObserver` | Handbook §4.1 |
| Lab | 4h | L-13 — `AnchorRateLimit` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.10–11 (`AnchorRateLimit`, `ExternalChainObserver`). Lab exercise L-13. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: Bitcoin adapter (Nethereum/NBitcoin variants) — `ForensicLedger` and `ChainSelectionMatrix`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Bitcoin adapter (Nethereum/NBitcoin variants) — `ForensicLedger` and `ChainSelectionMatrix` | Handbook §4.2 |
| Lab | 4h | L-14 — `ForensicLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (Bitcoin adapter (Nethereum/NBitcoin variants)) and §5.12–13 (`ForensicLedger`, `ChainSelectionMatrix`). Lab exercise L-14. Case defence preparation with C-14. Conclude with doctrinal pillar re-statement from §2.


#### Week 15: Ethereum adapter (Nethereum) — `SovereignBudgetBook` and `CrossChainBridgePosture`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Ethereum adapter (Nethereum) — `SovereignBudgetBook` and `CrossChainBridgePosture` | Handbook §4.3 |
| Lab | 4h | L-15 — `SovereignBudgetBook` | Exercise evidence bundle |
| Case/Seminar | 5h | C-15 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (Ethereum adapter (Nethereum)) and §5.14–15 (`SovereignBudgetBook`, `CrossChainBridgePosture`). Lab exercise L-15. Case defence preparation with C-15. Conclude with doctrinal pillar re-statement from §2.


#### Week 16: TRON adapter — `ExternalAnchorPayload` and `ConfirmationDepth`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | TRON adapter — `ExternalAnchorPayload` and `ConfirmationDepth` | Handbook §4.4 |
| Lab | 4h | L-16 — `ExternalAnchorPayload` | Exercise evidence bundle |
| Case/Seminar | 5h | C-16 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (TRON adapter) and §5.1–2 (`ExternalAnchorPayload`, `ConfirmationDepth`). Lab exercise L-16. Case defence preparation with C-16. Conclude with doctrinal pillar re-statement from §2.


#### Week 17: KoreChain — `FeeMarketOracle` and `ReorgWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `FeeMarketOracle` and `ReorgWindow` | Handbook §4.1 |
| Lab | 4h | L-17 — `FeeMarketOracle` | Exercise evidence bundle |
| Case/Seminar | 5h | C-17 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.3–4 (`FeeMarketOracle`, `ReorgWindow`). Lab exercise L-17. Case defence preparation with C-17. Conclude with doctrinal pillar re-statement from §2.


#### Week 18: Bitcoin adapter (Nethereum/NBitcoin variants) — `BitcoinOpReturn` and `EthereumAnchorContract`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Bitcoin adapter (Nethereum/NBitcoin variants) — `BitcoinOpReturn` and `EthereumAnchorContract` | Handbook §4.2 |
| Lab | 4h | L-18 — `BitcoinOpReturn` | Exercise evidence bundle |
| Case/Seminar | 5h | C-18 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (Bitcoin adapter (Nethereum/NBitcoin variants)) and §5.5–6 (`BitcoinOpReturn`, `EthereumAnchorContract`). Lab exercise L-18. Case defence preparation with C-18. Conclude with doctrinal pillar re-statement from §2.


#### Week 19: Ethereum adapter (Nethereum) — `TronAnchorTx` and `AnchorWallet`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Ethereum adapter (Nethereum) — `TronAnchorTx` and `AnchorWallet` | Handbook §4.3 |
| Lab | 4h | L-19 — `TronAnchorTx` | Exercise evidence bundle |
| Case/Seminar | 5h | C-19 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (Ethereum adapter (Nethereum)) and §5.7–8 (`TronAnchorTx`, `AnchorWallet`). Lab exercise L-19. Case defence preparation with C-19. Conclude with doctrinal pillar re-statement from §2.


#### Week 20: TRON adapter — `EvidenceRecoveryKit` and `AnchorRateLimit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | TRON adapter — `EvidenceRecoveryKit` and `AnchorRateLimit` | Handbook §4.4 |
| Lab | 4h | L-20 — `EvidenceRecoveryKit` | Exercise evidence bundle |
| Case/Seminar | 5h | C-20 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (TRON adapter) and §5.9–10 (`EvidenceRecoveryKit`, `AnchorRateLimit`). Lab exercise L-20. Case defence preparation with C-20. Conclude with doctrinal pillar re-statement from §2.


#### Week 21: KoreChain — `ExternalChainObserver` and `ForensicLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ExternalChainObserver` and `ForensicLedger` | Handbook §4.1 |
| Lab | 4h | L-21 — `ExternalChainObserver` | Exercise evidence bundle |
| Case/Seminar | 5h | C-21 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.11–12 (`ExternalChainObserver`, `ForensicLedger`). Lab exercise L-21. Case defence preparation with C-21. Conclude with doctrinal pillar re-statement from §2.


#### Week 22: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Assessment Preparation & Mock Examination | Handbook §4.2 |
| Lab | 4h | L-22 — `ChainSelectionMatrix` | Exercise evidence bundle |
| Case/Seminar | 5h | C-22 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for `KoreChain` is on `ExternalAnchorPayload` and `ConfirmationDepth`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'External chain adapter topology and custody.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ExternalAnchorPayload` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ExternalAnchorPayload` with `ConfirmationDepth` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `ExternalAnchorPayload` is: *Chain-specific payload embedding a KoreChain root.*  `ConfirmationDepth` is: *Sovereign confirmation depth per external chain.*

**Lab integration.** Exercise L-01 directly tests `ExternalAnchorPayload` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 Bitcoin adapter (Nethereum/NBitcoin variants)

The teaching emphasis for `Bitcoin adapter (Nethereum/NBitcoin variants)` is on `ConfirmationDepth` and `FeeMarketOracle`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ConfirmationDepth` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ConfirmationDepth` with `FeeMarketOracle` because both appear in `Bitcoin adapter (Nethereum/NBitcoin variants)`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `ConfirmationDepth` is: *Sovereign confirmation depth per external chain.*  `FeeMarketOracle` is: *Oracle producing dynamic fee bids per chain.*

**Lab integration.** Exercise L-02 directly tests `ConfirmationDepth` in `Bitcoin adapter (Nethereum/NBitcoin variants)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 Ethereum adapter (Nethereum)

The teaching emphasis for `Ethereum adapter (Nethereum)` is on `FeeMarketOracle` and `ReorgWindow`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Fee market posture and sovereign budget envelope.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `FeeMarketOracle` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `FeeMarketOracle` with `ReorgWindow` because both appear in `Ethereum adapter (Nethereum)`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `FeeMarketOracle` is: *Oracle producing dynamic fee bids per chain.*  `ReorgWindow` is: *Maximum allowed depth for reorganisation tolerance.*

**Lab integration.** Exercise L-03 directly tests `FeeMarketOracle` in `Ethereum adapter (Nethereum)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.4 TRON adapter

The teaching emphasis for `TRON adapter` is on `ReorgWindow` and `BitcoinOpReturn`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Re-org tolerance and confirmation depth discipline.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ReorgWindow` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ReorgWindow` with `BitcoinOpReturn` because both appear in `TRON adapter`. A side-by-side comparison using the data model from handbook §4.4.3 resolves this. `ReorgWindow` is: *Maximum allowed depth for reorganisation tolerance.*  `BitcoinOpReturn` is: *OP_RETURN commitment embedding the KoreChain root.*

**Lab integration.** Exercise L-04 directly tests `ReorgWindow` in `TRON adapter`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `ExternalAnchorPayload` with `ConfirmationDepth`

These two concepts both appear in `KoreChain` and candidates conflate them. `ExternalAnchorPayload` is: chain-specific payload embedding a KoreChain root..  `ConfirmationDepth` is: sovereign confirmation depth per external chain..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (FATF Rec 15 (New Technologies)) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreChain` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreChain`' without naming `FeeMarketOracle`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `ReorgWindow` without its operational consequence

`ReorgWindow` is sometimes defined correctly but without its consequence: maximum allowed depth for reorganisation tolerance.. The candidate must explain what happens when `ReorgWindow` is absent or mis-applied, not just what it is. Use handbook §7.

#### 9. Anti-pattern: Treating all state codes as equivalent

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=2` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 22) is the primary calibration tool before the live sitting.  Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Candidates scoring below 75% on the mock receive a mandatory remediation meeting with the Lead Faculty before the live sitting.

### 7.2 Viva preparation

Candidates prepare for the viva using cases C-01 to C-10 from the casebook.  Faculty should:

1. Run at least two unannounced practice viva sessions per candidate.
2. Use the panel questions from the casebook without warning.
3. Record practice sessions for candidate review (not for assessment).
4. Flag any candidate who cannot defend C-01 through C-05 fluently for additional coaching.

### 7.3 Rubric calibration

Faculty calibrate marking against the following examples:

#### Calibration example 1: `ExternalAnchorPayload`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ExternalAnchorPayload`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `ExternalAnchorPayload`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `ExternalAnchorPayload` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `ExternalAnchorPayload` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `BitcoinOpReturn`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `BitcoinOpReturn`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `BitcoinOpReturn`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `BitcoinOpReturn` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `BitcoinOpReturn` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `EvidenceRecoveryKit`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `EvidenceRecoveryKit`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `EvidenceRecoveryKit`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `EvidenceRecoveryKit` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `EvidenceRecoveryKit` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



## 8. Escalation Paths

| Event | Faculty action | Escalation target |
|---|---|---|
| Candidate Bond of Honour breach | Halt session, document, escalate immediately | Academy Registrar → Board of Examiners |
| Evidence fabrication in lab | Preserve state, document, escalate | Academy Registrar → Sovereign Auditor |
| Faculty entitlement gap | Halt delivery until renewed | Academy Registrar |
| Systemic lab failure | Open session incident, credit lost time | Academy Infrastructure Team |
| Candidate medical/personal emergency | Pause session, escalate | Academy Welfare Officer → Registrar |
| External examiner rubric disagreement | Document disagreement, escalate | Board of Examiners |
| Cohort pass-rate below 50% | Convene emergency faculty review | Lead Faculty → Board of Examiners |

## 9. Closing Statement

The External Anchors Sovereign Auditor credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
