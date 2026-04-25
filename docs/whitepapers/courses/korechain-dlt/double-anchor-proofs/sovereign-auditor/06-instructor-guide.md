# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:double-anchor-proofs:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:double-anchor-proofs:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:double-anchor-proofs:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:double-anchor-proofs:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:double-anchor-proofs:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 4h | L-01 — `DoubleAnchorReceipt` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Double Anchor & Proofs track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreChain.Validators — `InclusionProof` and `ExclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `InclusionProof` and `ExclusionProof` | Handbook §4.2 |
| Lab | 4h | L-02 — `InclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.3–4 (`InclusionProof`, `ExclusionProof`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation` | Handbook §4.3 |
| Lab | 4h | L-03 — `ProofRetentionPolicy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.5–6 (`ProofRetentionPolicy`, `ProofRevocation`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreChain — `AnchorCompactor` and `ChainWitness`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AnchorCompactor` and `ChainWitness` | Handbook §4.1 |
| Lab | 4h | L-04 — `AnchorCompactor` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.7–8 (`AnchorCompactor`, `ChainWitness`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule` | Handbook §4.2 |
| Lab | 4h | L-05 — `HashChainLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.9–10 (`HashChainLedger`, `RootCommitSchedule`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: PostgreSQL (Fabric.Data) — `DisputeResolutionPack` and `ProofPortal`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `DisputeResolutionPack` and `ProofPortal` | Handbook §4.3 |
| Lab | 4h | L-06 — `DisputeResolutionPack` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.11–12 (`DisputeResolutionPack`, `ProofPortal`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit` | Handbook §4.1 |
| Lab | 4h | L-07 — `AuditBundleEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.13–14 (`AuditBundleEnvelope`, `ForensicReplayKit`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreChain.Validators — `WitnessLedger` and `DoubleAnchorReceipt`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `WitnessLedger` and `DoubleAnchorReceipt` | Handbook §4.2 |
| Lab | 4h | L-08 — `WitnessLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.15–1 (`WitnessLedger`, `DoubleAnchorReceipt`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: PostgreSQL (Fabric.Data) — `MerkleRoot` and `InclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `MerkleRoot` and `InclusionProof` | Handbook §4.3 |
| Lab | 4h | L-09 — `MerkleRoot` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.2–3 (`MerkleRoot`, `InclusionProof`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreChain — `ExclusionProof` and `ProofRetentionPolicy`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ExclusionProof` and `ProofRetentionPolicy` | Handbook §4.1 |
| Lab | 4h | L-10 — `ExclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.4–5 (`ExclusionProof`, `ProofRetentionPolicy`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreChain.Validators — `ProofRevocation` and `AnchorCompactor`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `ProofRevocation` and `AnchorCompactor` | Handbook §4.2 |
| Lab | 4h | L-11 — `ProofRevocation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.6–7 (`ProofRevocation`, `AnchorCompactor`). Lab exercise L-11. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: PostgreSQL (Fabric.Data) — `ChainWitness` and `HashChainLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ChainWitness` and `HashChainLedger` | Handbook §4.3 |
| Lab | 4h | L-12 — `ChainWitness` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.8–9 (`ChainWitness`, `HashChainLedger`). Lab exercise L-12. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreChain — `RootCommitSchedule` and `DisputeResolutionPack`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `RootCommitSchedule` and `DisputeResolutionPack` | Handbook §4.1 |
| Lab | 4h | L-13 — `RootCommitSchedule` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.10–11 (`RootCommitSchedule`, `DisputeResolutionPack`). Lab exercise L-13. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: KoreChain.Validators — `ProofPortal` and `AuditBundleEnvelope`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `ProofPortal` and `AuditBundleEnvelope` | Handbook §4.2 |
| Lab | 4h | L-14 — `ProofPortal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.12–13 (`ProofPortal`, `AuditBundleEnvelope`). Lab exercise L-14. Case defence preparation with C-14. Conclude with doctrinal pillar re-statement from §2.


#### Week 15: PostgreSQL (Fabric.Data) — `ForensicReplayKit` and `WitnessLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ForensicReplayKit` and `WitnessLedger` | Handbook §4.3 |
| Lab | 4h | L-15 — `ForensicReplayKit` | Exercise evidence bundle |
| Case/Seminar | 5h | C-15 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.14–15 (`ForensicReplayKit`, `WitnessLedger`). Lab exercise L-15. Case defence preparation with C-15. Conclude with doctrinal pillar re-statement from §2.


#### Week 16: KoreChain — `DoubleAnchorReceipt` and `MerkleRoot`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `DoubleAnchorReceipt` and `MerkleRoot` | Handbook §4.1 |
| Lab | 4h | L-16 — `DoubleAnchorReceipt` | Exercise evidence bundle |
| Case/Seminar | 5h | C-16 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.1–2 (`DoubleAnchorReceipt`, `MerkleRoot`). Lab exercise L-16. Case defence preparation with C-16. Conclude with doctrinal pillar re-statement from §2.


#### Week 17: KoreChain.Validators — `InclusionProof` and `ExclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `InclusionProof` and `ExclusionProof` | Handbook §4.2 |
| Lab | 4h | L-17 — `InclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-17 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.3–4 (`InclusionProof`, `ExclusionProof`). Lab exercise L-17. Case defence preparation with C-17. Conclude with doctrinal pillar re-statement from §2.


#### Week 18: PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation` | Handbook §4.3 |
| Lab | 4h | L-18 — `ProofRetentionPolicy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-18 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.5–6 (`ProofRetentionPolicy`, `ProofRevocation`). Lab exercise L-18. Case defence preparation with C-18. Conclude with doctrinal pillar re-statement from §2.


#### Week 19: KoreChain — `AnchorCompactor` and `ChainWitness`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AnchorCompactor` and `ChainWitness` | Handbook §4.1 |
| Lab | 4h | L-19 — `AnchorCompactor` | Exercise evidence bundle |
| Case/Seminar | 5h | C-19 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.7–8 (`AnchorCompactor`, `ChainWitness`). Lab exercise L-19. Case defence preparation with C-19. Conclude with doctrinal pillar re-statement from §2.


#### Week 20: KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule` | Handbook §4.2 |
| Lab | 4h | L-20 — `HashChainLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-20 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.9–10 (`HashChainLedger`, `RootCommitSchedule`). Lab exercise L-20. Case defence preparation with C-20. Conclude with doctrinal pillar re-statement from §2.


#### Week 21: PostgreSQL (Fabric.Data) — `DisputeResolutionPack` and `ProofPortal`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `DisputeResolutionPack` and `ProofPortal` | Handbook §4.3 |
| Lab | 4h | L-21 — `DisputeResolutionPack` | Exercise evidence bundle |
| Case/Seminar | 5h | C-21 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.11–12 (`DisputeResolutionPack`, `ProofPortal`). Lab exercise L-21. Case defence preparation with C-21. Conclude with doctrinal pillar re-statement from §2.


#### Week 22: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Assessment Preparation & Mock Examination | Handbook §4.1 |
| Lab | 4h | L-22 — `AuditBundleEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-22 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for `KoreChain` is on `DoubleAnchorReceipt` and `MerkleRoot`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `DoubleAnchorReceipt` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `DoubleAnchorReceipt` is: *Pair (DB write, chain anchor) emitted atomically.*  `MerkleRoot` is: *Committed root over a block of sovereign events.*

**Lab integration.** Exercise L-01 directly tests `DoubleAnchorReceipt` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreChain.Validators

The teaching emphasis for `KoreChain.Validators` is on `MerkleRoot` and `InclusionProof`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Merkle root construction and witness retention.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `MerkleRoot` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `MerkleRoot` is: *Committed root over a block of sovereign events.*  `InclusionProof` is: *Merkle path proving membership of a leaf in a root.*

**Lab integration.** Exercise L-02 directly tests `MerkleRoot` in `KoreChain.Validators`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 PostgreSQL (Fabric.Data)

The teaching emphasis for `PostgreSQL (Fabric.Data)` is on `InclusionProof` and `ExclusionProof`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Inclusion/exclusion proof production and verification.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `InclusionProof` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `InclusionProof` with `ExclusionProof` because both appear in `PostgreSQL (Fabric.Data)`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `InclusionProof` is: *Merkle path proving membership of a leaf in a root.*  `ExclusionProof` is: *Proof that a claimed leaf is not in a committed root.*

**Lab integration.** Exercise L-03 directly tests `InclusionProof` in `PostgreSQL (Fabric.Data)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `DoubleAnchorReceipt` with `MerkleRoot`

These two concepts both appear in `KoreChain` and candidates conflate them. `DoubleAnchorReceipt` is: pair (DB write, chain anchor) emitted atomically..  `MerkleRoot` is: committed root over a block of sovereign events..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO 20022 — asset tokenisation messaging) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreChain` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreChain`' without naming `InclusionProof`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `ExclusionProof` without its operational consequence

`ExclusionProof` is sometimes defined correctly but without its consequence: proof that a claimed leaf is not in a committed root.. The candidate must explain what happens when `ExclusionProof` is absent or mis-applied, not just what it is. Use handbook §7.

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

#### Calibration example 1: `DoubleAnchorReceipt`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `DoubleAnchorReceipt`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `DoubleAnchorReceipt`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `DoubleAnchorReceipt` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `DoubleAnchorReceipt` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ProofRetentionPolicy`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ProofRetentionPolicy`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `ProofRetentionPolicy`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `ProofRetentionPolicy` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `ProofRetentionPolicy` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `HashChainLedger`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HashChainLedger`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `HashChainLedger`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `HashChainLedger` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `HashChainLedger` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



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

The Double Anchor & Proofs Sovereign Auditor credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
