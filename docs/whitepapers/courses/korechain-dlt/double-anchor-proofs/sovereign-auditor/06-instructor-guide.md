# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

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

#### Week 1: Orientation & `DoubleAnchorReceipt` (KoreChain)

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Orientation & Track Foundation — `DoubleAnchorReceipt` | Handbook §4.1 |
| Lab | 4h | L-01-sa — `DoubleAnchorReceipt` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Double Anchor & Proofs track and sovereign posture. Teach handbook §4.1 (KoreChain) and §5.1 (`DoubleAnchorReceipt`). Lab exercise L-01-sa. Case defence preparation with C-01. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreChain.Validators — `MerkleRoot`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `MerkleRoot` | Handbook §4.2 |
| Lab | 4h | L-02-sa — `MerkleRoot` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.2 (`MerkleRoot`). Lab exercise L-02-sa. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: PostgreSQL (Fabric.Data) — `InclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `InclusionProof` | Handbook §4.3 |
| Lab | 4h | L-03-sa — `InclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.3 (`InclusionProof`). Lab exercise L-03-sa. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreChain — `ExclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ExclusionProof` | Handbook §4.1 |
| Lab | 4h | L-04-sa — `ExclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.4 (`ExclusionProof`). Lab exercise L-04-sa. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreChain.Validators — `ProofRetentionPolicy`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `ProofRetentionPolicy` | Handbook §4.2 |
| Lab | 4h | L-05-sa — `ProofRetentionPolicy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.5 (`ProofRetentionPolicy`). Lab exercise L-05-sa. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: PostgreSQL (Fabric.Data) — `ProofRevocation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ProofRevocation` | Handbook §4.3 |
| Lab | 4h | L-06-sa — `ProofRevocation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.6 (`ProofRevocation`). Lab exercise L-06-sa. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `AnchorCompactor`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AnchorCompactor` | Handbook §4.1 |
| Lab | 4h | L-07-sa — `AnchorCompactor` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.7 (`AnchorCompactor`). Lab exercise L-07-sa. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreChain.Validators — `ChainWitness`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `ChainWitness` | Handbook §4.2 |
| Lab | 4h | L-08-sa — `ChainWitness` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.8 (`ChainWitness`). Lab exercise L-08-sa. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: PostgreSQL (Fabric.Data) — `HashChainLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `HashChainLedger` | Handbook §4.3 |
| Lab | 4h | L-09-sa — `HashChainLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.9 (`HashChainLedger`). Lab exercise L-09-sa. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreChain — `RootCommitSchedule`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `RootCommitSchedule` | Handbook §4.1 |
| Lab | 4h | L-10-sa — `RootCommitSchedule` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.10 (`RootCommitSchedule`). Lab exercise L-10-sa. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreChain.Validators — `DisputeResolutionPack`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `DisputeResolutionPack` | Handbook §4.2 |
| Lab | 4h | AL-01-sa — `DisputeResolutionPack` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.11 (`DisputeResolutionPack`). Lab exercise AL-01-sa. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: PostgreSQL (Fabric.Data) — `ProofPortal`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | PostgreSQL (Fabric.Data) — `ProofPortal` | Handbook §4.3 |
| Lab | 4h | AL-02-sa — `ProofPortal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (PostgreSQL (Fabric.Data)) and §5.12 (`ProofPortal`). Lab exercise AL-02-sa. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `AuditBundleEnvelope` and `ForensicReplayKit` | Handbook §4.1 |
| Lab | 4h | AL-03-sa — `AuditBundleEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain) and §5.13–14 (`AuditBundleEnvelope`, `ForensicReplayKit`). Lab exercise AL-03-sa. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: Assessment Preparation & `WitnessLedger` (KoreChain.Validators)

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain.Validators — `WitnessLedger` | Handbook §4.2 |
| Lab | 4h | L-14-sa — `WitnessLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | Mock examination sitting | Mock exam artefact |

**Faculty notes.** Teach handbook §4.2 (KoreChain.Validators) and §5.15 (`WitnessLedger`). Lab exercise L-14-sa. Full mock examination sitting (3 hours, closed-book). Debrief and feedback. No new material after the mock.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for `KoreChain` is on `DoubleAnchorReceipt` and `ExclusionProof`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `DoubleAnchorReceipt` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `DoubleAnchorReceipt` with `ExclusionProof` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `DoubleAnchorReceipt` is: *Pair (DB write, chain anchor) emitted atomically.*  `ExclusionProof` is: *Proof that a claimed leaf is not in a committed root.*

**Lab integration.** Exercise L-01-sa directly tests `DoubleAnchorReceipt` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreChain.Validators

The teaching emphasis for `KoreChain.Validators` is on `MerkleRoot` and `ProofRetentionPolicy`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Merkle root construction and witness retention.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `MerkleRoot` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `MerkleRoot` with `ProofRetentionPolicy` because both appear in `KoreChain.Validators`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `MerkleRoot` is: *Committed root over a block of sovereign events.*  `ProofRetentionPolicy` is: *Minimum-2555-day retention mandate for sovereign proof records.*

**Lab integration.** Exercise L-02-sa directly tests `MerkleRoot` in `KoreChain.Validators`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 PostgreSQL (Fabric.Data)

The teaching emphasis for `PostgreSQL (Fabric.Data)` is on `InclusionProof` and `ProofRevocation`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Inclusion/exclusion proof production and verification.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `InclusionProof` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `InclusionProof` with `ProofRevocation` because both appear in `PostgreSQL (Fabric.Data)`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `InclusionProof` is: *Merkle path proving membership of a leaf in a root.*  `ProofRevocation` is: *CANCELLED-state record (state_code=3) terminating a proof's sovereign lifecycle.*

**Lab integration.** Exercise L-03-sa directly tests `InclusionProof` in `PostgreSQL (Fabric.Data)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `DoubleAnchorReceipt` with `ExclusionProof`

These two concepts both appear in `KoreChain` and candidates conflate them. `DoubleAnchorReceipt` is: pair (DB write, chain anchor) emitted atomically..  `ExclusionProof` is: proof that a claimed leaf is not in a committed root..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO 20022 — asset tokenisation messaging) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreChain` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreChain`' without naming `DoubleAnchorReceipt`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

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

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=1` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 14) is the primary calibration tool before the live sitting.  Faculty must:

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

## 10. Supplementary Pedagogical Notes — Individual Concepts

The module-level notes in §5 address the three deployment modules (KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data)). This section provides concept-level notes for each of the seven remaining core concepts taught across those modules. Faculty should use these notes when a concept requires more focused attention than the module-level note provides.

### 10.1 ExclusionProof

The key teaching challenge is that candidates understand InclusionProof intuitively (a record is in the tree) but struggle with ExclusionProof (proving a record is not in the tree). The recommended approach is to begin with a hypothetical dispute: a counterparty claims that a transaction was submitted and anchored; the operator denies it. Ask candidates: *'What evidence would you produce?'* The answer is an ExclusionProof against the committed root of the relevant block. If the candidate answers 'there is no evidence because the record does not exist', they have not yet grasped the sovereign concept.

**Common error.** Candidates describe ExclusionProof as a 'negative receipt'. This framing is acceptable at Pass level but insufficient at Distinction level; the candidate must explain the Merkle path construction that makes the proof cryptographically verifiable.

### 10.2 ProofRetentionPolicy

The regulatory anchor here is ISO/IEC 27037 and the 2,555-day (seven-year) retention minimum. The teaching challenge is translating this into operational terms: *'Seven years from what date?'* Faculty should emphasise that the retention period runs from the date the proof was produced (not the date of the underlying operation). A proof produced on day 1 of an operation that ran for two years has a 7-year clock beginning on day 1.

**Common error.** Candidates treat the ProofRetentionPolicy as an automated system that requires no human oversight. The correct position is that the Policy is an auditable sovereign obligation: the auditor must confirm the policy is active, has not expired, and covers all dependent proofs.

### 10.3 ProofRevocation

The teaching challenge is that candidates understand deletion but not revocation. A ProofRevocation does not delete the record; it transitions it to state_code=3 (CANCELLED). The original proof record remains in the ledger, anchored and immutable, with a cancellation record alongside it. Faculty should ask: *'If you delete the record and issue a new one, is the original proof still valid?'* The answer is yes — the deletion attempt fails because the record is immutable; only a ProofRevocation transitions its state.

**Common error.** Candidates describe the 90-second SLO as applying to the revocation itself, rather than to the notification of downstream parties. The revocation takes effect immediately on state_code=3; the SLO applies to informing parties who hold the original proof.

### 10.4 AnchorCompactor

The teaching challenge is the concept of compaction epochs and why they matter to the auditor. Faculty should use the analogy of an accounting period: each epoch is a closed accounting period with a committed MerkleRoot. If an epoch fails to close (PARTIAL state), the records in that epoch are in limbo — they exist in the database but are not yet sovereign evidence. The auditor's role is to identify PARTIAL epochs and flag them as open deficiencies.

**Common error.** Candidates treat a PARTIAL epoch as equivalent to a COMMITTED epoch with a known gap. They are not equivalent: a PARTIAL epoch has no committed MerkleRoot, which means no InclusionProof can be produced against it. A COMMITTED epoch with a gap is a different deficiency (missing records) but the epoch itself is closed.

### 10.5 ChainWitness

The teaching challenge is the witness committee structure: 3-of-5 quorum, institutional diversity, LICK key validity. Faculty should give each of these three requirements equal weight and ask candidates to describe what happens if each requirement is violated independently. This surfaces the candidate's understanding of why each requirement exists.

**Common error.** Candidates over-weight the mathematical quorum (3-of-5) and under-weight the institutional diversity and LICK key validity requirements. A quorum of three witnesses from the same institution is not a valid quorum under the sovereign doctrine.

### 10.6 HashChainLedger

The teaching challenge is the cross-module atomicity requirement: a HashChainLedger operation in PostgreSQL (Fabric.Data) and a RootCommitSchedule operation in KoreChain must complete together or not at all. Faculty should use the analogy of a two-phase commit: both legs must confirm before the composite operation is released.

**Common error.** Candidates understand the atomicity requirement in isolation but fail to apply it when a scenario presents only one leg of the operation. When presented with a split state (one leg accepted, one leg rejected), candidates sometimes treat the accepted leg as valid evidence. Faculty must emphasise that a split-state record is marked cross_module_anomaly=true and is not usable as sovereign evidence.

### 10.7 RootCommitSchedule

The teaching challenge is the interaction between the regular cadence (KoreChain anchors a new MerkleRoot every 15 minutes) and the SLO (corridor operations complete within 60 minutes). Faculty should ask: *'If the RootCommitSchedule is four cadences behind, what is the maximum exposure time before the corridor SLO is breached for a new operation?'* The answer requires understanding that a new operation submitted just after a missed anchor must wait for the next successful anchor, and the accumulated delay may breach the SLO.

**Common error.** Candidates describe the RootCommitSchedule solely in terms of the 15-minute cadence and do not address the SLO interaction. At Distinction level, the candidate must be able to trace through a scenario where cadence delays accumulate and identify the point at which the SLO is breached.

## 11. Guest Practitioner Guidelines

### 11.1 Purpose and scope

The programme includes one optional guest practitioner session per cohort, scheduled in week 7 (between the proof-type modules and the advanced-concept modules). The guest practitioner is a credentialed Sovereign Auditor with operational experience in the Double Anchor & Proofs track. The session is not assessed but counts toward cohort engagement.

### 11.2 Pre-session requirements

Faculty must confirm three things before confirming a guest practitioner session. First, the practitioner's Sovereign Auditor credential must be current and in good standing. Faculty verify this through the Academy Registry before the session is confirmed. Second, the practitioner must be briefed on the session boundaries: they may describe real operations in general terms but must not disclose specific corridor configurations, counterparty identities, or non-public operational details. Third, the practitioner must agree to the Bond of Honour obligations that apply to their session role.

### 11.3 Recommended session structure

The session runs for three hours. The first hour is a structured presentation by the practitioner covering their operational role, a generalised description of a real deficiency they have encountered, and how it was resolved. The second hour is candidate questions, facilitated by a faculty member who redirects off-scope questions. The third hour is a faculty-led debrief translating the practitioner's experience into the sovereign concepts taught in the curriculum.

### 11.4 Post-session debriefing obligation

Within 72 hours of the guest session, the lead faculty member must produce a brief written summary of the session for the course file, noting: the concepts covered, the questions asked, and any domain knowledge that supplements the handbook. This summary is not circulated to candidates but is available to the Board of Examiners on request.

## 12. Cohort Management Notes

### 12.1 Cohort size and composition

The programme is designed for cohorts of eight to sixteen candidates. Cohorts smaller than eight are not cost-effective for case-defence viva scheduling; cohorts larger than sixteen place disproportionate load on the moderation process. Where demand exceeds capacity, a waiting list is maintained by the Academy Registry.

### 12.2 Candidate readiness check

At the end of week 2, faculty conduct an informal readiness check: each candidate is asked to name one concept from each module and state its sovereign role. This is not assessed but gives faculty early visibility of candidates who may struggle. Candidates who cannot name any concepts from a module at end of week 2 are flagged for additional support.

### 12.3 Bond of Honour breaches

Any candidate Bond of Honour breach during the programme — including in lab exercises — must be escalated to the Academy Registrar within 24 hours. Faculty do not resolve Bond of Honour breaches independently. The Registrar and the Board of Examiners determine the consequence, which ranges from a formal caution to withdrawal from the programme.

### 12.4 Cohort debrief at programme close

At the end of week 14 (after the mock examination), faculty conduct a structured cohort debrief. The debrief addresses: the concepts that the cohort found most challenging; the anti-patterns that appeared most frequently in lab work; and the regulatory anchors that were most often mis-cited. The debrief output is a one-page cohort report submitted to the Board of Examiners. This report informs the calibration of the formal examination paper.

*End of instructor facilitator guide — KoreChain-DLT Double Anchor & Proofs Sovereign Auditor (KN-SA-DLT-DAP)*

## 13. Formal Examination Administration

### 13.1 Paper preparation

The formal examination paper is prepared by the Lead Faculty and reviewed by an External Examiner appointed by the Board of Examiners. The paper must include one Section A question for each of the eleven sovereign concepts (minimum eleven questions for twenty marks total), one Section B scenario per each of the three doctrinal pillars, and one Section D essay drawing on at least two of the five regulatory anchors. The paper is finalised at least three weeks before the examination date and lodged with the Academy Registry.

### 13.2 Examination environment requirements

The examination is conducted in a supervised, closed-book environment. Candidates are permitted no reference materials, no electronic devices, and no notes. The invigilator verifies candidate identity and LICK credential status before admitting each candidate to the examination hall. Any candidate whose LICK credential is not current in good standing is not admitted and is referred to the Academy Registry.

### 13.3 Marking and moderation timeline

Scripts are marked by faculty within ten working days of the examination. The External Examiner reviews all scripts in the Distinction band (≥90%), all scripts in the Fail band (<55%), and a 20 per cent stratified sample of scripts in the Merit and Pass bands. Moderation is completed within five working days of the initial mark being submitted. Final results are submitted to the Board of Examiners for ratification.

### 13.4 Results and credential issuance

The Board of Examiners ratifies results and authorises credential issuance within ten working days of receiving the final marks. Credentials are issued by the Academy Registry. Candidates who fail the formal examination may resit once within six months. A candidate who fails the resit is withdrawn from the programme and must re-apply from the beginning.

### 13.5 Appeals procedure

A candidate may appeal a result on the grounds of procedural irregularity or material marking error. The appeal must be submitted in writing to the Academy Registrar within fifteen working days of result notification. The Board of Examiners appoints an Independent Appeal Panel that does not include any faculty member who marked the original script. The Appeal Panel's determination is final.

### 13.6 Record retention

All examination scripts, mark sheets, moderation records, and Appeal Panel determinations are retained by the Academy Registry for the retention period specified in the ProofRetentionPolicy governing the programme — minimum 2,555 days from the examination date. This requirement is a sovereign obligation, not a discretionary policy.


## 14. Credential Renewal and Re-attestation

### 14.1 Renewal cycle

The Sovereign Auditor credential for the Double Anchor & Proofs track is valid for three years from the date of issuance. Holders must submit to re-attestation before the expiry date. Re-attestation is not automatic: the holder must apply to the Academy Registry and be allocated to a re-attestation cohort.

### 14.2 Re-attestation format

Re-attestation consists of a closed-book written examination covering only the concepts that have been updated since the holder's last examination, plus a viva on one case from the current case casebook. The re-attestation paper is abbreviated (two hours, 100 marks) but requires the same Pass threshold (75%) as the initial examination.

### 14.3 Faculty obligations for re-attestation cohorts

Faculty teaching a re-attestation cohort must review the current version of the handbook before each delivery cycle and update their lecture materials to reflect any changes to sovereign constants, regulatory anchors, or concept definitions. The Faculty Declaration (§1.5) applies equally to re-attestation delivery.

### 14.4 Lapsed credentials

A holder whose credential expires without re-attestation may not perform sovereign audit functions under this credential until re-attestation is complete. Faculty who become aware that a credential holder is performing sovereign audit functions on a lapsed credential must report this to the Academy Registrar and the Board of Examiners immediately. The Registrar notifies the Corridor Chamber of the lapsed credential.

### 14.5 Concept-specific refresher notes for re-attestation

Faculty preparing re-attestation cohorts should pay particular attention to three concepts where operational experience tends to produce incorrect heuristics. First, ProofRetentionPolicy: experienced operators sometimes believe that a policy is implicitly renewed when operations continue beyond its nominal expiry; it is not. Second, AnchorCompactor: experienced operators sometimes believe that a PARTIAL epoch that has been waiting more than 24 hours without resolution is automatically treated as VOID; it is not. Third, ChainWitness: experienced operators sometimes believe that a witness who was present at the start of an operation but left the committee before the quorum vote can be counted in the quorum; they cannot.

*End of instructor facilitator guide — KoreChain-DLT Double Anchor & Proofs Sovereign Auditor (KN-SA-DLT-DAP) — revised edition.*

## 15. Faculty Quick-Reference: Sovereign Constants

The following constants are cited throughout delivery and are frequently mis-stated by candidates in examination. Faculty should memorise these values and correct candidates immediately when an error is heard.

| Constant | Value | Source |
|---|---|---|
| Bond of Honour cadence | Continuous | Sovereign Doctrine |
| KoreChain anchor interval | 15 minutes | KoreChain module |
| Intra-operation SLO | 90 seconds | Corridor Charter |
| Inter-module SLO | 300 seconds (5 minutes) | Corridor Charter |
| Retention period | 2,555 days (7 years) | ISO/IEC 27037 |
| LICK algorithm | HMAC-SHA256 / RSA-4096 | Sovereign Key Registry |
| Witness quorum | 3-of-5 | ChainWitness specification |
| ProofRetentionPolicy expiry — High threshold | 7 days before | Audit Protocol §6 |
| ProofRetentionPolicy expiry — Medium threshold | 30 days before | Audit Protocol §6 |
| Regulation: asset tokenisation messaging | ISO 20022 | Regulatory Schedule |
| Regulation: cryptoasset prudential treatment | Basel Committee | Regulatory Schedule |
| Regulation: hash function security | NIST SP 800-107 | Regulatory Schedule |
| Regulation: Merkle tree patterns | RFC 6962 | Regulatory Schedule |
| Regulation: digital evidence handling | ISO/IEC 27037 | Regulatory Schedule |

