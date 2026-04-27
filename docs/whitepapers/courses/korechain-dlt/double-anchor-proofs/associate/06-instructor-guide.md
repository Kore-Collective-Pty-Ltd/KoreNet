# KoreChain-DLT — Double Anchor & Proofs — Associate (KN-A-DLT-DAP) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Double Anchor & Proofs Associate credential (`KN-A-DLT-DAP`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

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
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `DoubleAnchorReceipt` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Double Anchor & Proofs track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreChain.Validators — `InclusionProof` and `ExclusionProof`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `InclusionProof` and `ExclusionProof` | Handbook §4.2 |
| Lab | 5h | L-02 — `InclusionProof` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** The central teaching goal this week is the distinction between `InclusionProof` and `ExclusionProof` — candidates frequently merge them. Begin the lecture by presenting the same committed `MerkleRoot` twice: once with a leaf present (inclusion) and once with a leaf absent (exclusion). Walk the Merkle path for each. Emphasise that both proofs are verified against the *same* root — the distinction is entirely in the claimed membership, not in the root. Teach `ForensicReplayKit` as the verification tool — specifically what `leaf_found=true` vs. `leaf_found=false` means in each case. Highlight that corridor whitelisting (`corridor_not_whitelisted` → `state_code=0` REJECTED) is the most common reason an `InclusionProof` is rejected at the gateway. In the case seminar, ask candidates why C-02 (MerkleRoot anchor gap) is a more severe failure than a `CASE_OPEN` — expected answer: because 12 records cannot be submitted as sovereign evidence until `anchor_tx_id` is populated on each.


#### Week 3: PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | PostgreSQL (Fabric.Data) — `ProofRetentionPolicy` and `ProofRevocation` | Handbook §4.3 |
| Lab | 5h | L-03 — `ProofRetentionPolicy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** This week introduces the longest-horizon sovereign obligations: 7-year retention and proof revocation. Two common errors to pre-empt: (1) Candidates describe the 7-year retention period as a database retention rule rather than a sovereign evidence obligation — the distinction matters because sovereign evidence obligations survive system migrations, technology changes, and decommissioning. (2) Candidates confuse `ProofRevocation` with record deletion. `ProofRevocation` *adds* a sovereign record (`state_code=3 CANCELLED`) to the chain — it does not remove or alter the original proof. Both the original and the revocation record are retained for seven years. In the lab, exercise L-03 should require candidates to produce a `ProofRetentionPolicy` record, then submit a corrective `ProofRevocation` against it, and confirm both are anchored on KoreChain. In the case seminar, use C-03 (InclusionProof corridor onboarding gate) to teach the principle that staged/unratified configurations can never carry `anchor_tx_id` — anchor is the confirmation of sovereign intent, not a logging step.


#### Week 4: KoreChain — `AnchorCompactor` and `ChainWitness`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `AnchorCompactor` and `ChainWitness` | Handbook §4.1 |
| Lab | 5h | L-04 — `AnchorCompactor` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** This week covers the most time-critical operations in the track: `AnchorCompactor` (300-second batch SLO) and `ChainWitness` (3-of-5 witness quorum). Lead the lecture with the two SLO values side by side — 90 seconds for individual write operations and 300 seconds for batch compaction — and explain why they differ: individual writes are lightweight single-record anchors; batch compaction constructs a full Merkle tree over potentially hundreds of records. Both SLOs are sovereign obligations; neither is a guideline. Teach the compaction escalation ladder: first failure → auto-requeue; second failure → `CASE_OPEN`; third failure → `CASE_ELEVATED` → Sovereign Auditor review. For `ChainWitness`, emphasise the 3-of-5 quorum: no sovereign witness record is complete without at least three independent co-signatures. In the case seminar, use C-04 (ExclusionProof sequence anomaly) to teach event ordering — the sequence violation is itself a sovereign evidence defect, not just an operational inconvenience. Ask: what does `sequence_anomaly=true` permanently on the record tell a future auditor? Expected answer: it tells the auditor that the system produced an out-of-order event at that timestamp, and this flag is itself part of the sovereign audit trail.


#### Week 5: KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `HashChainLedger` and `RootCommitSchedule` | Handbook §4.2 |
| Lab | 5h | L-05 — `HashChainLedger` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** This week completes the core module set. The teaching focus is on `HashChainLedger` as the ground-truth leaf record store: every `InclusionProof` and `ExclusionProof` in the system is ultimately verified by replaying the hash from a `HashChainLedger` entry. Emphasise hash function discipline — NIST SP 800-107 mandates SHA-256 as the minimum; MD5 and SHA-1 are deprecated and must not appear in any production `HashChainLedger` entry. If a candidate asks whether old records with MD5 hashes are valid: the answer is that they are a compliance risk, must be disclosed to regulators, and should be re-hashed where possible. For `RootCommitSchedule`, teach batch window boundaries — why a record can appear in two consecutive windows if a manual re-submission crosses a compaction boundary (cross-reference with self-study case C-16). In the case seminar, use C-05 (ProofRetentionPolicy re-attestation gap) to teach the difference between re-attestation (a sovereign re-examination of operational competence) and form-filling. Ask: if a holder passes re-attestation but their competence has drifted, who is responsible? Expected answer: the Lead Faculty who signed off the re-attestation is responsible under Bond of Honour.


#### Week 6: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Assessment Preparation & Mock Examination | Handbook §4.3 |
| Lab | 5h | L-06 — `DisputeResolutionPack` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for `KoreChain` is on `DoubleAnchorReceipt` and `MerkleRoot`. Candidates at the Associate tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `DoubleAnchorReceipt` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `DoubleAnchorReceipt` is: *Pair (DB write, chain anchor) emitted atomically.*  `MerkleRoot` is: *Committed root over a block of sovereign events.*

**Lab integration.** Exercise L-01 directly tests `DoubleAnchorReceipt` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreChain.Validators

The teaching emphasis for `KoreChain.Validators` is on `MerkleRoot` and `InclusionProof`. Candidates at the Associate tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Merkle root construction and witness retention.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `MerkleRoot` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `MerkleRoot` is: *Committed root over a block of sovereign events.*  `InclusionProof` is: *Merkle path proving membership of a leaf in a root.*

**Lab integration.** Exercise L-02 directly tests `MerkleRoot` in `KoreChain.Validators`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 PostgreSQL (Fabric.Data)

The teaching emphasis for `PostgreSQL (Fabric.Data)` is on `InclusionProof` and `ExclusionProof`. Candidates at the Associate tier must leave this module able to:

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

The mock examination (sat in week 6) is the primary calibration tool before the live sitting.  Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Candidates scoring below 60% on the mock receive a mandatory remediation meeting with the Lead Faculty before the live sitting.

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
| Names `DoubleAnchorReceipt`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `DoubleAnchorReceipt`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `DoubleAnchorReceipt` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `DoubleAnchorReceipt` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ProofRetentionPolicy`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ProofRetentionPolicy`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `ProofRetentionPolicy`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `ProofRetentionPolicy` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `ProofRetentionPolicy` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `HashChainLedger`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HashChainLedger`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `HashChainLedger`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `HashChainLedger` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `HashChainLedger` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 4: `AnchorCompactor` SLO breach scenario

This example calibrates operational scenario responses, not just concept recall. A candidate is asked: *"AnchorCompactor has been running for 305 seconds on a 47-record batch. State your immediate actions and explain why the 5-second overshoot matters."*

| Response type | Mark band | Rationale |
|---|---|---|
| States: do not release 47 records as evidence; open `CASE_OPEN`; monitors requeue; explains that any SLO overshoot creates a sovereign evidence gap regardless of eventual success; cites at least one regulatory anchor | Distinction (≥80%) | Operationally correct; evidence-gap reasoning present; regulatory anchor cited |
| States: open a case and requeue; knows records cannot be released; does not explain why the 5 seconds matter | Pass (≥60%) | Correct procedure; missing doctrinal explanation of why absolute SLO compliance matters |
| States: wait for anchor to succeed then release; treats 5-second overshoot as trivial | Marginal (55–59%) | Misunderstands sovereign evidence SLO — treats it as a target not an obligation |
| States: nothing wrong, anchor will succeed eventually | Fail (<55%) | No understanding of sovereign evidence SLO obligation |


#### Calibration example 5: `ExclusionProof` corridor dispute resolution

This example calibrates resolution-sequence reasoning under a contradiction scenario. A candidate is asked: *"An anchored `InclusionProof` and an anchored `ExclusionProof` exist for the same entity and the same Merkle root. Both show `state_code=1`. How do you resolve this?"*

| Response type | Mark band | Rationale |
|---|---|---|
| States: run `ForensicReplayKit` against the retained leaf records; the proof that fails replay is false; issue `ProofRevocation` (state_code=3) for the false proof with SA countersign; anchor the revocation; notify the regulator; cites RFC 6962 | Distinction (≥80%) | Correct resolution sequence; identifies `ForensicReplayKit` as the arbiter; cites correct regulatory anchor |
| States: run `ForensicReplayKit`; issue revocation for the false proof; does not name RFC 6962 or does not mention regulator notification | Pass (≥60%) | Correct technical sequence; missing regulatory anchor or disclosure obligation |
| States: one of the proofs must be revoked but does not explain how to determine which one | Marginal (55–59%) | Understands revocation is required; does not know how to determine which proof is false |
| States: both proofs are valid because both are anchored | Fail (<55%) | Fundamental misunderstanding — anchor confirms submission, not correctness |


## 8. Resource Pack

Each faculty member receives the following resource packs at the start of delivery. All packs are Faculty-Confidential unless marked otherwise.

### 8.1 Lab Workbook

**Format.** Printed A4, spiral-bound, one copy per registered candidate, Faculty-Confidential (not distributed until lab session opens).

**Contents.** Step-by-step operational runbook for all six lab exercises (L-01 through L-06), with expected evidence artefact states at each step. Includes: the required `anchor_tx_id` state for each artefact at exercise completion, the Sentinel escalation trigger conditions, and the evidence bundle submission checklist.

**Faculty ownership.** Lead Faculty issues one copy per candidate at the start of each lab session and collects all copies at session close. Candidates do not retain lab workbooks between sessions.

### 8.2 Evidence Template Library

**Format.** Digital (PDF + editable DOCX), distributed via Academy portal, Faculty-Confidential.

**Contents.** Pre-formatted evidence templates for each artefact type covered in the track: `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation`, `AnchorCompactor`, `ChainWitness`, `HashChainLedger`, `RootCommitSchedule`, `ForensicReplayKit`, `DisputeResolutionPack`, `AuditBundleEnvelope`, `WitnessLedger`, `ProofPortal`. Each template includes required fields, the mandatory `anchor_tx_id` field, and the regulatory anchor annotation row.

**Faculty ownership.** Associate Faculty may distribute templates to candidates in open-book preparation sessions only. Templates are not permitted in the lab or in the closed-book examination.

### 8.3 Regulatory Anchor Reference Card

**Format.** Single laminated A5 card per faculty member, Candidate-Visible (candidates may reference this card during open-book preparation sessions; not permitted in the closed-book examination).

**Contents.** Quick-reference listing all five regulatory anchors with their scope in this track:

| Anchor | Scope in this track |
|---|---|
| ISO 20022 — asset tokenisation messaging | Asset record integrity, corridor messaging, cross-system event ordering |
| Basel Committee — cryptoasset prudential treatment | Capital-affecting records, regulatory reporting, audit trail completeness |
| NIST SP 800-107 — hash function security | Hash algorithm requirements (SHA-256 minimum), deprecated algorithm detection |
| RFC 6962 — Certificate Transparency, Merkle tree patterns | Audit log consistency, Merkle tree construction, append-only witness log |
| ISO/IEC 27037 — digital evidence handling | Chain-of-custody, evidence extraction, scope declaration, immediate access SLA |

**Faculty ownership.** Lead Faculty distributes reference cards at the start of week 1 and collects at the end of week 6. Each card is numbered and tracked against the faculty register.


## 9. Escalation Paths

| Event | Faculty action | Escalation target |
|---|---|---|
| Candidate Bond of Honour breach | Halt session, document, escalate immediately | Academy Registrar → Board of Examiners |
| Evidence fabrication in lab | Preserve state, document, escalate | Academy Registrar → Sovereign Auditor |
| Faculty entitlement gap | Halt delivery until renewed | Academy Registrar |
| Systemic lab failure | Open session incident, credit lost time | Academy Infrastructure Team |
| Candidate medical/personal emergency | Pause session, escalate | Academy Welfare Officer → Registrar |
| External examiner rubric disagreement | Document disagreement, escalate | Board of Examiners |
| Cohort pass-rate below 50% | Convene emergency faculty review | Lead Faculty → Board of Examiners |

## 10. Closing Statement

The Double Anchor & Proofs Associate credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
