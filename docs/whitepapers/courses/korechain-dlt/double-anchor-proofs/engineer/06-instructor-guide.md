# KoreChain-DLT — Double Anchor & Proofs — Engineer (KN-E-DLT-DAP) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Double Anchor & Proofs Engineer credential (`KN-E-DLT-DAP`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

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
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `DoubleAnchorReceipt` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Double Anchor & Proofs track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreChain.Validators — `MerkleRoot`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `MerkleRoot` | Handbook §4.2 |
| Lab | 5h | L-02 — `MerkleRoot` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.2 (`MerkleRoot`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: PostgreSQL (Fabric.Data) — `InclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | PostgreSQL (Fabric.Data) — `InclusionProof` | Handbook §4.3 |
| Lab | 5h | L-03 — `InclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.3 (`InclusionProof`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreChain — `ExclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `ExclusionProof` | Handbook §4.1 |
| Lab | 5h | L-04 — `ExclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.4 (`ExclusionProof`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreChain.Validators — `ProofRetentionPolicy`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `ProofRetentionPolicy` | Handbook §4.2 |
| Lab | 5h | L-05 — `ProofRetentionPolicy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.5 (`ProofRetentionPolicy`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: PostgreSQL (Fabric.Data) — `ProofRevocation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | PostgreSQL (Fabric.Data) — `ProofRevocation` | Handbook §4.3 |
| Lab | 5h | L-06 — `ProofRevocation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.6 (`ProofRevocation`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `AnchorCompactor`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `AnchorCompactor` | Handbook §4.1 |
| Lab | 5h | L-07 — `AnchorCompactor` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.7 (`AnchorCompactor`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreChain.Validators — `ChainWitness`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `ChainWitness` | Handbook §4.2 |
| Lab | 5h | L-08 — `ChainWitness` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.8 (`ChainWitness`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: PostgreSQL (Fabric.Data) — `HashChainLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | PostgreSQL (Fabric.Data) — `HashChainLedger` | Handbook §4.3 |
| Lab | 5h | L-09 — `HashChainLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.9 (`HashChainLedger`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreChain — `RootCommitSchedule`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `RootCommitSchedule` | Handbook §4.1 |
| Lab | 5h | L-10 — `RootCommitSchedule` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.10 (`RootCommitSchedule`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreChain.Validators — `DisputeResolutionPack`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `DisputeResolutionPack` | Handbook §4.2 |
| Lab | 5h | AL-01 — `DisputeResolutionPack` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.11 (`DisputeResolutionPack`). Lab exercise AL-01. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: PostgreSQL (Fabric.Data) — `ProofPortal`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | PostgreSQL (Fabric.Data) — `ProofPortal` | Handbook §4.3 |
| Lab | 5h | AL-02 — `ProofPortal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.12 (`ProofPortal`). Lab exercise AL-02. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit` | Handbook §4.1 |
| Lab | 5h | AL-03 — `AuditBundleEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.13–14 (`AuditBundleEnvelope`, `ForensicReplayKit`). Lab exercise AL-03. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: KoreChain.Validators — `WitnessLedger` and Assessment Preparation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `WitnessLedger` and Assessment Preparation | Handbook §5.15 |
| Lab | 5h | Mock examination sitting (3 hours, closed-book) + debrief | Mock examination record |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §5.15 (`WitnessLedger`). Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-11 through C-14. No new lab artefact beyond the mock examination record.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for `KoreChain` is on `DoubleAnchorReceipt` and `ExclusionProof`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `DoubleAnchorReceipt` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `DoubleAnchorReceipt` with `ExclusionProof` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `DoubleAnchorReceipt` is: *Pair (DB write, chain anchor) emitted atomically.*  `ExclusionProof` is: *Proof that a claimed leaf is not in a committed root.*

**Lab integration.** Exercise L-01 directly tests `DoubleAnchorReceipt` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreChain.Validators

The teaching emphasis for `KoreChain.Validators` is on `MerkleRoot` and `ProofRetentionPolicy`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Merkle root construction and witness retention.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `MerkleRoot` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `MerkleRoot` with `ProofRetentionPolicy` because both appear in `KoreChain.Validators`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `MerkleRoot` is: *Committed root over a block of sovereign events.*  `ProofRetentionPolicy` is: *Retention schedule for proof artefacts per asset class.*

**Lab integration.** Exercise L-02 directly tests `MerkleRoot` in `KoreChain.Validators`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 PostgreSQL (Fabric.Data)

The teaching emphasis for `PostgreSQL (Fabric.Data)` is on `InclusionProof` and `ProofRevocation`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Inclusion/exclusion proof production and verification.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `InclusionProof` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `InclusionProof` with `ProofRevocation` because both appear in `PostgreSQL (Fabric.Data)`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `InclusionProof` is: *Merkle path proving membership of a leaf in a root.*  `ProofRevocation` is: *Documented revocation of a previously published proof.*

**Lab integration.** Exercise L-03 directly tests `InclusionProof` in `PostgreSQL (Fabric.Data)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `DoubleAnchorReceipt` with `MerkleRoot`

`DoubleAnchorReceipt` appears in `KoreChain` and `MerkleRoot` appears in `KoreChain.Validators`, but candidates conflate them. `DoubleAnchorReceipt` is: pair (DB write, chain anchor) emitted atomically.  `MerkleRoot` is: committed root over a block of sovereign events.  Present a side-by-side comparison using handbook §7 exemplars.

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

`ExclusionProof` is sometimes defined correctly but without its operational consequence: proof that a claimed leaf is not in a committed root. The candidate must explain what happens when `ExclusionProof` is absent or mis-applied, not just what it is. Use handbook §7.

#### 9. Anti-pattern: Treating all state codes as equivalent

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=1` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 14) is the primary calibration tool before the live sitting.  Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Candidates scoring below 70% on the mock receive a mandatory remediation meeting with the Lead Faculty before the live sitting.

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
| Names `DoubleAnchorReceipt`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `DoubleAnchorReceipt`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `DoubleAnchorReceipt` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `DoubleAnchorReceipt` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ProofRetentionPolicy`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ProofRetentionPolicy`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `ProofRetentionPolicy`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `ProofRetentionPolicy` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `ProofRetentionPolicy` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `HashChainLedger`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HashChainLedger`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `HashChainLedger`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `HashChainLedger` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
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


## 10. Marking Guidance — Section-by-Section

### 10.1 Section A short-answer marking

Each of the 20 Section A questions carries 3 marks:

| Marks | Standard |
|---|---|
| 3 | Correct definition, correct subsystem attribution, correct doctrinal implication stated |
| 2 | Correct definition and subsystem; implication missing or imprecise |
| 1 | Partial definition; subsystem wrong or absent; implication not addressed |
| 0 | No answer, wrong concept, or placeholder text |

**Faculty guidance.** The most common 3→2 slip is a correct definition without naming the owning subsystem. Reward candidates who name the subsystem explicitly. Do not reward "the system" or "KoreChain generally" as a subsystem attribution.

### 10.2 Section B scenario marking

Section B questions carry between 10 and 20 marks per question. The mark scheme is rubric-based:

| Component | Marks |
|---|---|
| Correct state classification (REJECTED/STUCK/FROZEN/CANCELLED) | 3 |
| Correct regulatory anchor identification | 4 |
| Remediation steps — technically correct and in sequence | 5 |
| Escalation path — correct persona and Sentinel action | 4 |
| Bond of Honour statement — accurate and personally attributed | 4 |

**Faculty guidance.** Candidates who give technically correct steps out of sequence lose 1 mark per transposition. Candidates who prescribe the correct action but assign it to the wrong role (for example, assigning Sovereign Auditor duties to an Engineer) lose 2 marks. The Bond of Honour statement must be in the candidate's own words; quotation of the Compact text without interpretation scores 1 of 4.

### 10.3 Section C artefact inspection marking

Section C presents three artefacts. Each carries 10 marks:

| Component | Marks |
|---|---|
| Correct field identification | 3 |
| Correct anomaly detection | 3 |
| Correct remediation action | 2 |
| Regulatory anchor cited correctly | 2 |

**Faculty guidance.** Artefacts are presented as JSON or SQL results from the sandbox environment. The candidate must identify the anomaly (for example, `anchor_pending=true` with a timestamp outside SLO) and prescribe the remediation. Partial credit applies: a candidate who correctly identifies the anomaly but prescribes no remediation scores 3 of 10.

### 10.4 Section D essay marking

The essay is marked holistically against five components:

| Component | Marks |
|---|---|
| Sovereign pillars — stated and defended | 10 |
| `DoubleAnchorReceipt`/`MerkleRoot` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |

**Faculty guidance.** A pass essay names all eight sovereign pillars and defends at least five. A distinction essay defends all eight with specific examples. Essays that recite the pillars without defence score a maximum of 5 for that component.


## 11. Faculty Calibration Session

### 11.1 Pre-cohort calibration

Before delivering the first cohort session, all faculty must complete a calibration session with the Lead Faculty. The calibration session covers:

1. Review of the marking rubrics for all four sections.
2. Blind marking of three sample answer scripts (one fail, one pass, one distinction).
3. Discussion of inter-rater reliability: faculty must agree on marks to within ±5 marks for all sample scripts before delivery begins.
4. Review of the lab environment: faculty must confirm access to the sandbox `corridor:sandbox:double-anchor-proofs` and confirm that all API endpoints are reachable.

### 11.2 Post-cohort moderation

After marking the first cohort, faculty must:

1. Submit all marked scripts to the Lead Faculty for moderation within 3 working days of the sitting.
2. Attend the moderation meeting to review inter-rater reliability across the cohort.
3. Document any marking discrepancies of >10 marks per question and the resolution agreed.
4. Submit the cohort summary to the Academy Registrar within 5 working days of the sitting.

### 11.3 Faculty development requirements

All faculty delivering the Double Anchor & Proofs Engineer credential must:

| Requirement | Frequency | Evidence |
|---|---|---|
| Re-read 02-handbook.md | Per cohort | Signed faculty declaration |
| Complete sandbox lab exercises | Per cohort | Lab completion log |
| Attend calibration session | Per cohort | Attendance record |
| Attend moderation meeting | Per cohort | Attendance record |
| Re-attest LICK entitlement | Annually | Entitlement renewal record |
| Complete Honour Compact re-attestation | Annually | Compact attestation record |


## 12. Viva Panel Guidance

### 12.1 Panel composition

The viva panel for the Engineer credential must include:

1. At least one faculty member who is themselves a credentialled KN-E-DLT-DAP holder or above.
2. At least one panel member who is not the candidate's primary instructor.
3. For distinction-level candidates, the Lead Faculty must be present or must review the panel notes before the result is ratified.

### 12.2 Question sequencing

The viva should follow this sequence:

| Stage | Duration | Purpose |
|---|---|---|
| Opening — candidate context | 3 minutes | Establish baseline; reduce candidate anxiety |
| Core doctrine — definitions | 5 minutes | Test attributable understanding of top-5 concepts |
| Scenario defence — one case | 8 minutes | Test applied understanding under pressure |
| Honour and regulatory | 5 minutes | Test ethical posture and regulatory literacy |
| Candidate closing question | 2 minutes | Candidate may raise one question for the panel |
| Panel debrief | Immediate post-session | Record marks; agree result |

### 12.3 Distinction signal in viva

A distinction viva is characterised by:

1. The candidate corrects an imprecise question from the panel with respectful precision.
2. The candidate volunteers regulatory anchor specifics without being prompted.
3. The candidate's scenario response includes at least one consideration the scenario description did not mention.
4. The candidate's Honour statement is personal, specific, and demonstrates ownership of the obligation.
5. The candidate's closing question demonstrates curiosity about the corridor's evolution — not a request for mark confirmation.

### 12.4 Fail signals in viva

| Signal | Interpretation |
|---|---|
| Candidate cannot name the owning subsystem for any top-5 concept | Insufficient sovereign literacy |
| Candidate describes correct action but assigns it to wrong role | Role confusion; suggests rote learning without understanding |
| Candidate's Honour statement is recited verbatim from the Compact | Lacks personal ownership; scores 1 of 4 |
| Candidate's scenario response is shorter than 3 minutes without prompting | Insufficient depth |
| Candidate cannot name any regulatory anchor when prompted | Insufficient regulatory literacy |


## 14. Faculty Quick Reference

| Topic | Key fact |
|---|---|
| Anchor SLO | 90 seconds from batch close |
| RootCommitSchedule cadence | Every 15 minutes |
| ChainWitness SLO | 60 minutes from root commit |
| Proof retrieval SLO | 2 seconds (critical) |
| FROZEN state code | 12 |
| Retention period | 7 years |
| LICK floor | HMAC-SHA256 |
| Sovereign ceiling | RSA-4096 HSM |
| Viva questions | 5 of 15 rotating |
| Pass mark | 120/200 (60%) |
| Distinction mark | 160/200 (80%) |


## 13. Closing Statement

The Double Anchor & Proofs Engineer credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

The standard does not vary by cohort, by candidate seniority, or by institutional pressure. A candidate who does not meet the threshold is directed to additional preparation; a credential is not awarded in anticipation of future competence. Faculty are the custodians of that standard.

*End of instructor facilitator guide.*
