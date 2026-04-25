# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:bridge-atomic-swap:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:bridge-atomic-swap:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:bridge-atomic-swap:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:bridge-atomic-swap:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:bridge-atomic-swap:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 4h | L-01 — `HTLC` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Bridge & Atomic Swap track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreVault — `BridgeCustodyKey` and `ClaimProofWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `BridgeCustodyKey` and `ClaimProofWindow` | Handbook §4.2 |
| Lab | 4h | L-02 — `BridgeCustodyKey` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.3–4 (`BridgeCustodyKey`, `ClaimProofWindow`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: KoreChain — `ReentrancyGuard` and `SovereignIntervention`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ReentrancyGuard` and `SovereignIntervention` | Handbook §4.3 |
| Lab | 4h | L-03 — `ReentrancyGuard` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.5–6 (`ReentrancyGuard`, `SovereignIntervention`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry` | Handbook §4.4 |
| Lab | 4h | L-04 — `BridgeInventory` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.7–8 (`BridgeInventory`, `SwapTelemetry`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreBridge — `PartialFillBuffer` and `FeeRouter`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `PartialFillBuffer` and `FeeRouter` | Handbook §4.1 |
| Lab | 4h | L-05 — `PartialFillBuffer` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.9–10 (`PartialFillBuffer`, `FeeRouter`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: KoreVault — `BridgeAttestation` and `CorridorWhitelist`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `BridgeAttestation` and `CorridorWhitelist` | Handbook §4.2 |
| Lab | 4h | L-06 — `BridgeAttestation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.11–12 (`BridgeAttestation`, `CorridorWhitelist`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `SwapRefundPath` and `WitnessCommittee`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `SwapRefundPath` and `WitnessCommittee` | Handbook §4.3 |
| Lab | 4h | L-07 — `SwapRefundPath` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.13–14 (`SwapRefundPath`, `WitnessCommittee`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC` | Handbook §4.4 |
| Lab | 4h | L-08 — `BridgeIncidentDossier` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.15–1 (`BridgeIncidentDossier`, `HTLC`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: KoreBridge — `SwapProposal` and `BridgeCustodyKey`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `SwapProposal` and `BridgeCustodyKey` | Handbook §4.1 |
| Lab | 4h | L-09 — `SwapProposal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.2–3 (`SwapProposal`, `BridgeCustodyKey`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreVault — `ClaimProofWindow` and `ReentrancyGuard`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `ClaimProofWindow` and `ReentrancyGuard` | Handbook §4.2 |
| Lab | 4h | L-10 — `ClaimProofWindow` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.4–5 (`ClaimProofWindow`, `ReentrancyGuard`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreChain — `SovereignIntervention` and `BridgeInventory`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `SovereignIntervention` and `BridgeInventory` | Handbook §4.3 |
| Lab | 4h | L-11 — `SovereignIntervention` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.6–7 (`SovereignIntervention`, `BridgeInventory`). Lab exercise L-11. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: KoreNation (corridor plane) — `SwapTelemetry` and `PartialFillBuffer`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `SwapTelemetry` and `PartialFillBuffer` | Handbook §4.4 |
| Lab | 4h | L-12 — `SwapTelemetry` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.8–9 (`SwapTelemetry`, `PartialFillBuffer`). Lab exercise L-12. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreBridge — `FeeRouter` and `BridgeAttestation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `FeeRouter` and `BridgeAttestation` | Handbook §4.1 |
| Lab | 4h | L-13 — `FeeRouter` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.10–11 (`FeeRouter`, `BridgeAttestation`). Lab exercise L-13. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: KoreVault — `CorridorWhitelist` and `SwapRefundPath`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `CorridorWhitelist` and `SwapRefundPath` | Handbook §4.2 |
| Lab | 4h | L-14 — `CorridorWhitelist` | Exercise evidence bundle |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.12–13 (`CorridorWhitelist`, `SwapRefundPath`). Lab exercise L-14. Case defence preparation with C-14. Conclude with doctrinal pillar re-statement from §2.


#### Week 15: KoreChain — `WitnessCommittee` and `BridgeIncidentDossier`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `WitnessCommittee` and `BridgeIncidentDossier` | Handbook §4.3 |
| Lab | 4h | L-15 — `WitnessCommittee` | Exercise evidence bundle |
| Case/Seminar | 5h | C-15 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.14–15 (`WitnessCommittee`, `BridgeIncidentDossier`). Lab exercise L-15. Case defence preparation with C-15. Conclude with doctrinal pillar re-statement from §2.


#### Week 16: KoreNation (corridor plane) — `HTLC` and `SwapProposal`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `HTLC` and `SwapProposal` | Handbook §4.4 |
| Lab | 4h | L-16 — `HTLC` | Exercise evidence bundle |
| Case/Seminar | 5h | C-16 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.1–2 (`HTLC`, `SwapProposal`). Lab exercise L-16. Case defence preparation with C-16. Conclude with doctrinal pillar re-statement from §2.


#### Week 17: KoreBridge — `BridgeCustodyKey` and `ClaimProofWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `BridgeCustodyKey` and `ClaimProofWindow` | Handbook §4.1 |
| Lab | 4h | L-17 — `BridgeCustodyKey` | Exercise evidence bundle |
| Case/Seminar | 5h | C-17 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.3–4 (`BridgeCustodyKey`, `ClaimProofWindow`). Lab exercise L-17. Case defence preparation with C-17. Conclude with doctrinal pillar re-statement from §2.


#### Week 18: KoreVault — `ReentrancyGuard` and `SovereignIntervention`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `ReentrancyGuard` and `SovereignIntervention` | Handbook §4.2 |
| Lab | 4h | L-18 — `ReentrancyGuard` | Exercise evidence bundle |
| Case/Seminar | 5h | C-18 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.5–6 (`ReentrancyGuard`, `SovereignIntervention`). Lab exercise L-18. Case defence preparation with C-18. Conclude with doctrinal pillar re-statement from §2.


#### Week 19: KoreChain — `BridgeInventory` and `SwapTelemetry`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `BridgeInventory` and `SwapTelemetry` | Handbook §4.3 |
| Lab | 4h | L-19 — `BridgeInventory` | Exercise evidence bundle |
| Case/Seminar | 5h | C-19 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.7–8 (`BridgeInventory`, `SwapTelemetry`). Lab exercise L-19. Case defence preparation with C-19. Conclude with doctrinal pillar re-statement from §2.


#### Week 20: KoreNation (corridor plane) — `PartialFillBuffer` and `FeeRouter`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `PartialFillBuffer` and `FeeRouter` | Handbook §4.4 |
| Lab | 4h | L-20 — `PartialFillBuffer` | Exercise evidence bundle |
| Case/Seminar | 5h | C-20 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.9–10 (`PartialFillBuffer`, `FeeRouter`). Lab exercise L-20. Case defence preparation with C-20. Conclude with doctrinal pillar re-statement from §2.


#### Week 21: KoreBridge — `BridgeAttestation` and `CorridorWhitelist`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `BridgeAttestation` and `CorridorWhitelist` | Handbook §4.1 |
| Lab | 4h | L-21 — `BridgeAttestation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-21 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.11–12 (`BridgeAttestation`, `CorridorWhitelist`). Lab exercise L-21. Case defence preparation with C-21. Conclude with doctrinal pillar re-statement from §2.


#### Week 22: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Assessment Preparation & Mock Examination | Handbook §4.2 |
| Lab | 4h | L-22 — `SwapRefundPath` | Exercise evidence bundle |
| Case/Seminar | 5h | C-22 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreBridge

The teaching emphasis for `KoreBridge` is on `HTLC` and `SwapProposal`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'HTLC construction and sovereign time-bounds.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `HTLC` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `HTLC` with `SwapProposal` because both appear in `KoreBridge`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `HTLC` is: *Hashed time-locked contract governing an atomic swap.*  `SwapProposal` is: *Originator proposal describing both legs and expiry.*

**Lab integration.** Exercise L-01 directly tests `HTLC` in `KoreBridge`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreVault

The teaching emphasis for `KoreVault` is on `SwapProposal` and `BridgeCustodyKey`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge custody keys under threshold cryptography.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `SwapProposal` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `SwapProposal` with `BridgeCustodyKey` because both appear in `KoreVault`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `SwapProposal` is: *Originator proposal describing both legs and expiry.*  `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*

**Lab integration.** Exercise L-02 directly tests `SwapProposal` in `KoreVault`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 KoreChain

The teaching emphasis for `KoreChain` is on `BridgeCustodyKey` and `ClaimProofWindow`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `BridgeCustodyKey` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `BridgeCustodyKey` with `ClaimProofWindow` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*  `ClaimProofWindow` is: *Window within which claim proofs must be presented.*

**Lab integration.** Exercise L-03 directly tests `BridgeCustodyKey` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.4 KoreNation (corridor plane)

The teaching emphasis for `KoreNation (corridor plane)` is on `ClaimProofWindow` and `ReentrancyGuard`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge observability — flows, inventory, drift.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ClaimProofWindow` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ClaimProofWindow` with `ReentrancyGuard` because both appear in `KoreNation (corridor plane)`. A side-by-side comparison using the data model from handbook §4.4.3 resolves this. `ClaimProofWindow` is: *Window within which claim proofs must be presented.*  `ReentrancyGuard` is: *Defence preventing re-entrant claim or refund attempts.*

**Lab integration.** Exercise L-04 directly tests `ClaimProofWindow` in `KoreNation (corridor plane)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `HTLC` with `SwapProposal`

These two concepts both appear in `KoreBridge` and candidates conflate them. `HTLC` is: hashed time-locked contract governing an atomic swap..  `SwapProposal` is: originator proposal describing both legs and expiry..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO 20022 asset-tokenisation messaging) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreBridge` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreBridge`' without naming `BridgeCustodyKey`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `ClaimProofWindow` without its operational consequence

`ClaimProofWindow` is sometimes defined correctly but without its consequence: window within which claim proofs must be presented.. The candidate must explain what happens when `ClaimProofWindow` is absent or mis-applied, not just what it is. Use handbook §7.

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

#### Calibration example 1: `HTLC`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HTLC`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `HTLC`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `HTLC` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `HTLC` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ReentrancyGuard`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ReentrancyGuard`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `ReentrancyGuard`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `ReentrancyGuard` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `ReentrancyGuard` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `PartialFillBuffer`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `PartialFillBuffer`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `PartialFillBuffer`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `PartialFillBuffer` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `PartialFillBuffer` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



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

The Bridge & Atomic Swap Sovereign Auditor credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
