# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Validator Operations Engineer credential (`KN-E-DLT-VO`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:validator-operations:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:validator-operations:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:validator-operations:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:validator-operations:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:validator-operations:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `GenesisPipeline` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Validator Operations track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreChain — `ValidatorKeyHierarchy` and `BFTQuorum`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `ValidatorKeyHierarchy` and `BFTQuorum` | Handbook §4.2 |
| Lab | 5h | L-02 — `ValidatorKeyHierarchy` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain) and §5.2–3 (`ValidatorKeyHierarchy`, `BFTQuorum`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: KoreChain.Validators — `EpochRotation` and `SlashingLedger`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `EpochRotation` and `SlashingLedger` | Handbook §4.1 |
| Lab | 5h | L-03 — `EpochRotation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain.Validators) and §5.4–5 (`EpochRotation`, `SlashingLedger`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreMesh (validator transport) — `DoubleSignGuard` and `SafetyLivenessPair`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreMesh (validator transport) — `DoubleSignGuard` and `SafetyLivenessPair` | Handbook §4.3 |
| Lab | 5h | L-04 — `DoubleSignGuard` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreMesh (validator transport)) and §5.6–7 (`DoubleSignGuard`, `SafetyLivenessPair`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreChain — `ValidatorDossier` and `AttestationGossip`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `ValidatorDossier` and `AttestationGossip` | Handbook §4.2 |
| Lab | 5h | L-05 — `ValidatorDossier` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain) and §5.8–9 (`ValidatorDossier`, `AttestationGossip`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: KoreChain.Validators — `ConsensusReplay` and `CheckpointManifest`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `ConsensusReplay` and `CheckpointManifest` | Handbook §4.1 |
| Lab | 5h | L-06 — `ConsensusReplay` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain.Validators) and §5.10–11 (`ConsensusReplay`, `CheckpointManifest`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreMesh (validator transport) — `BondSlashSchedule` and `FinalityCertificate`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreMesh (validator transport) — `BondSlashSchedule` and `FinalityCertificate` | Handbook §4.3 |
| Lab | 5h | L-07 — `BondSlashSchedule` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreMesh (validator transport)) and §5.12–13 (`BondSlashSchedule`, `FinalityCertificate`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreChain — `ValidatorUptimeSLO` and `EpochRetroAttestation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `ValidatorUptimeSLO` and `EpochRetroAttestation` | Handbook §4.2 |
| Lab | 5h | L-08 — `ValidatorUptimeSLO` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain) and §5.14–15 (`ValidatorUptimeSLO`, `EpochRetroAttestation`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: KoreChain.Validators — `GenesisPipeline` and `SafetyLivenessPair`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `GenesisPipeline` and `SafetyLivenessPair` | Handbook §4.1 |
| Lab | 5h | L-09 — `SafetyLivenessPair` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain.Validators) and §5.1, 5.7 (`GenesisPipeline`, `SafetyLivenessPair`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreChain — `SlashingLedger` and `ValidatorDossier`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `SlashingLedger` and `ValidatorDossier` | Handbook §4.2 |
| Lab | 5h | L-10 — `ConsensusReplay` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain) and §5.5, 5.8 (`SlashingLedger`, `ValidatorDossier`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreMesh (validator transport) — `DoubleSignGuard` and `AttestationGossip`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreMesh (validator transport) — `DoubleSignGuard` and `AttestationGossip` | Handbook §4.3 |
| Lab | 5h | L-11 — `AttestationGossip` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreMesh (validator transport)) and §5.6, 5.9 (`DoubleSignGuard`, `AttestationGossip`). Lab exercise L-11. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: KoreChain.Validators — `EpochRotation` and `ConsensusReplay`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain.Validators — `EpochRotation` and `ConsensusReplay` | Handbook §4.1 |
| Lab | 5h | L-12 — `FinalityCertificate` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreChain.Validators) and §5.4, 5.10 (`EpochRotation`, `ConsensusReplay`). Lab exercise L-12. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreChain — `CheckpointManifest` and `ValidatorUptimeSLO`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `CheckpointManifest` and `ValidatorUptimeSLO` | Handbook §4.2 |
| Lab | 5h | L-13 — `EpochRetroAttestation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreChain) and §5.11, 5.14 (`CheckpointManifest`, `ValidatorUptimeSLO`). Lab exercise L-13. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Assessment Preparation & Mock Examination | Handbook §4.2 |
| Lab | 5h | L-14 — `BondSlashSchedule` | Exercise evidence bundle |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain.Validators

The teaching emphasis for `KoreChain.Validators` is on `GenesisPipeline` and `SafetyLivenessPair`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Genesis pipeline — stage-gated validator activation.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `GenesisPipeline` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `GenesisPipeline` with `SafetyLivenessPair` because both appear in `KoreChain.Validators`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `GenesisPipeline` is: *Validator activation pipeline with cryptographic stage gates.*  `SafetyLivenessPair` is: *Safety/liveness dual-property assertion per BFT round.*

**Lab integration.** Exercise L-01 directly tests `GenesisPipeline` in `KoreChain.Validators`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreChain

The teaching emphasis for `KoreChain` is on `ValidatorKeyHierarchy` and `SlashingLedger`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'BFT quorum maths and threshold-signature operation.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ValidatorKeyHierarchy` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ValidatorKeyHierarchy` with `SlashingLedger` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `ValidatorKeyHierarchy` is: *Root/Epoch/Operational key tree with HSM custody.*  `SlashingLedger` is: *On-chain forfeiture record for slashed validators.*

**Lab integration.** Exercise L-02 directly tests `ValidatorKeyHierarchy` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 KoreMesh (validator transport)

The teaching emphasis for `KoreMesh (validator transport)` is on `BFTQuorum` and `DoubleSignGuard`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Epoch rotation and key hygiene.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `BFTQuorum` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `BFTQuorum` with `DoubleSignGuard` because both appear in `KoreMesh (validator transport)`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `BFTQuorum` is: *⌈2N/3⌉+1 threshold signature rule enforced per epoch.*  `DoubleSignGuard` is: *Duplicate-signature detection and slashing trigger.*

**Lab integration.** Exercise L-03 directly tests `BFTQuorum` in `KoreMesh (validator transport)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `GenesisPipeline` with `ValidatorKeyHierarchy`

These two concepts both appear in `KoreChain.Validators` and candidates conflate them. `GenesisPipeline` is: validator activation pipeline with cryptographic stage gates..  `ValidatorKeyHierarchy` is: root/Epoch/Operational key tree with HSM custody..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (BIS Principles for Financial Market Infrastructures) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreChain.Validators` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreChain.Validators`' without naming `SafetyLivenessPair`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `EpochRotation` without its operational consequence

`EpochRotation` is sometimes defined correctly but without its consequence: periodic epoch boundary with validator set commitment.. The candidate must explain what happens when `EpochRotation` is absent or mis-applied, not just what it is. Use handbook §7.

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

#### Calibration example 1: `GenesisPipeline`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `GenesisPipeline`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `GenesisPipeline`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `GenesisPipeline` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `GenesisPipeline` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `SlashingLedger`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `SlashingLedger`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `SlashingLedger`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `SlashingLedger` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `SlashingLedger` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `AttestationGossip`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `AttestationGossip`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `AttestationGossip`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `AttestationGossip` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `AttestationGossip` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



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

The Validator Operations Engineer credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.
---

## 10. Faculty Preparation Checklist

### 10.1 Pre-cohort preparation

Before each cohort commences, the Lead Faculty completes the following preparation checklist. Completion of the checklist is documented and anchored on KoreChain as a faculty evidence artefact.

| Preparation item | Due | Responsible party |
|---|---|---|
| Review all module materials against the current protocol version | 14 days before cohort start | Lead Faculty |
| Confirm sandbox node and test harness are running on the current anchored version | 7 days before cohort start | Technical Faculty |
| Issue candidate onboarding packs including laboratory access credentials | 5 days before cohort start | Lead Faculty |
| Verify that all candidate dossiers from prior sessions are archived and anchored | 7 days before cohort start | Lead Faculty |
| Confirm examination scheduling and invigilator assignments | 14 days before cohort start | Lead Faculty |

### 10.2 Post-cohort obligations

After each cohort concludes, the Lead Faculty: (1) archives all examination scripts, laboratory submissions, and viva recordings; (2) anchors the cohort outcome report on KoreChain; (3) submits the cohort outcome report to the Board of Examiners within 30 days; and (4) updates the cohort tracking register maintained on KoreMesh.

---

## 11. Cohort Management

### 11.1 Cohort size limits

The Engineer cohort is limited to a maximum of eight candidates per delivery cycle. This limit reflects the time required for individual viva examinations and laboratory submission reviews. Requests to exceed this limit require Board of Examiners approval.

### 11.2 Candidate progress tracking

The Lead Faculty maintains a candidate progress tracker on KoreMesh, updated after each module and each assessment event. The tracker records: module attendance; laboratory submission status; mock examination completion; viva scheduling; and any remediation requirements.

### 11.3 At-risk candidate intervention

A candidate is classified as at-risk when they: fail two or more mock examination sections; fail to submit a laboratory exercise within the grace period; or miss more than 20% of scheduled module sessions. The Lead Faculty initiates a one-to-one intervention session within five working days of the at-risk classification. The intervention outcome is documented and anchored.

---

## 12. Competency Benchmarks for Faculty Assessment

### 12.1 Benchmark purpose

Competency benchmarks enable consistent grading across different faculty members and examination sittings. Benchmarks define the observable behaviours that distinguish Excellent, Competent, and Developing performance in the viva and case defence settings.

### 12.2 Viva benchmarks

| Competency domain | Excellent behaviour | Competent behaviour | Developing behaviour |
|---|---|---|---|
| Technical implementation | Correct answer with unsolicited depth; anticipates follow-on questions | Correct answer; depth only when prompted | Partially correct; significant gaps |
| Regulatory knowledge | Cites specific instrument clauses; links to operational obligation | Names correct instruments; link to obligation incomplete | Instrument names missing or incorrect |
| Incident management | Articulates four-phase procedure fluently; prioritises correctly under pressure | Articulates procedure; prioritisation hesitant | Phase sequence incomplete or incorrect |
| Evidence management | Names all artefact types, retention periods, and anchor obligations without prompting | Names most artefact types; minor gaps | Significant artefact types missing |

### 12.3 Laboratory submission benchmarks

Laboratory submissions are assessed against three criteria: technical correctness (the procedures produce the expected KoreChain outcomes); evidence completeness (all required artefacts are present and anchored); and methodology clarity (the written notes explain the approach in a manner that could be followed by another Engineer). A submission that fails any one criterion fails the laboratory regardless of performance on the other two.

---

## 13. Examination Administration Errors

### 13.1 Common errors and remediation

Faculty must be familiar with the following common examination administration errors and their remediation procedures.

| Error | Detection | Remediation |
|---|---|---|
| Candidate given incorrect formula sheet version | Discovered during examination | Stop examination; replace sheet; extend time by 5 minutes; document |
| Laboratory sandbox on superseded protocol version | Discovered during laboratory session | Halt session; restore correct version; reschedule if restoration takes more than 30 minutes |
| Viva recording equipment failure | Discovered during viva | Pause viva; resolve equipment issue; if unresolvable, reschedule to next available slot |
| Examination script anonymisation breach | Discovered before marking | Re-anonymise; assign scripts to examiners who have not seen candidate identifiers |

### 13.2 Escalation for examination irregularities

Any suspected examination irregularity — including suspected collusion, candidate impersonation, or evidence fabrication — is escalated to the Board of Examiners immediately. Faculty must not attempt to resolve irregularities independently. The Board of Examiners convenes an irregularity panel within five working days and issues a ruling within 30 days.

---

## 14. Regulatory Reference for Faculty

### 14.1 Faculty obligations under applicable standards

Faculty members who administer the Engineer examination are bound by the same regulatory obligations as candidates with respect to evidence integrity. Specifically: SOC 2 Type II processing integrity controls apply to all examination records; ISO/IEC 27035 incident management obligations apply to any examination security incident; and MAS Notice PSN02 obligations apply if a faculty member becomes aware of a material operational breach by a candidate during the examination period.

### 14.2 Faculty evidence retention obligations

All examination and laboratory records generated by faculty must be retained for a minimum of 2555 days from the date of creation. Faculty are prohibited from destroying examination records, modifying marks after anchoring, or sharing examination content outside the authorised faculty channel. Breaches of these obligations are reportable to the Board of Examiners and may constitute grounds for faculty credential suspension.

---

## 15. Document Control

| Field | Value |
|---|---|
| Document identifier | KN-CM-DLT-VO-EN-006 |
| Version | 1.0 |
| Status | Approved |
| Author | Kore Academy — Curriculum Development Unit |
| Approver | Board of Examiners |
| Issue date | 2025-01-01 |
| Next review | 12 months from issue date |

---

## 16. Continuous Faculty Development

### 16.1 Faculty CPD obligations

All faculty members who deliver the Validator Operations Engineer credential are required to complete a minimum of 10 hours of continuing professional development per year relevant to the credential content. Faculty CPD activities include: attendance at KoreChain protocol update briefings; participation in cross-track faculty review sessions; review of examination outcome statistics and trend analysis; and peer review of examination materials produced by other faculty members.

### 16.2 Faculty dossier

Each faculty member maintains a faculty dossier on KoreMesh. The dossier records: CPD activity logs; examination administration records; cohort outcome contributions; and any irregularity or remediation events. The faculty dossier is reviewed by the Lead Faculty at each annual cycle and is submitted to the Board of Examiners as part of the faculty annual review.

### 16.3 Faculty credential renewal

Faculty credentials are renewed on a 24-month cycle. The renewal assessment reviews: the faculty member's CPD record; the cohort outcomes attributable to their delivery; any examination administration errors recorded in their dossier; and a peer review of one module delivery within the renewal period. Faculty who do not meet the renewal standard are placed on a supervised delivery programme for one cohort before re-assessment.

### 16.4 Faculty peer review process

The peer review component of faculty credential renewal requires the faculty member to be observed delivering one live module session by a co-faculty reviewer appointed by the Lead Faculty. The co-faculty reviewer completes a standardised observation form assessing: technical accuracy of content delivered; accuracy of sovereign doctrine presentation; handling of candidate questions; and adherence to the pedagogical guidelines in this guide. The observation form is submitted to the Lead Faculty and becomes part of the faculty member's dossier. The faculty member has the right to respond to the observation form in writing within 10 days of receipt.

### 16.5 Faculty escalation for unresolved pedagogical disputes

Where a faculty member disagrees with a curriculum position, examination marking standard, or pedagogical guideline in this guide, the dispute is escalated to the Lead Faculty in writing. If the Lead Faculty cannot resolve the dispute within 10 working days, the matter is referred to the Board of Examiners. The Board of Examiners issues a binding determination within 30 days. Faculty members must not act contrary to the current approved guidelines while a dispute is under review. Escalation does not suspend any existing obligation.

### 16.6 Faculty recognition

The Lead Faculty nominates one faculty member per annual cycle for the KoreChain Faculty Excellence recognition. The nominee is the faculty member who, in the Lead Faculty's assessment, has made the most significant contribution to sovereign credential quality during the year. The recognition is recorded in the faculty dossier, communicated to the Board of Examiners, and noted in the annual cohort report. The recognition does not confer any additional authority or remuneration; it is a standing record of distinguished contribution to the sovereign credential programme.

### 16.7 Faculty succession planning

The Lead Faculty identifies at least one faculty member per track as a nominated successor. The nominated successor receives additional delivery experience during the current cycle, is copied on all escalation communications, and participates in Board of Examiners sessions as an observer. Succession nominations are reviewed annually. The absence of a named successor for any credential track is reported to the Board of Examiners as a governance finding.

### 16.8 Annual faculty review cycle

The annual faculty review cycle runs from the first day of the third calendar month to the last day of the second calendar month of the following year. The Lead Faculty submits the annual faculty review report to the Board of Examiners by the 15th day of the third calendar month following the cycle close. The report records: each faculty member's CPD hours, cohort contributions, examination administration record, peer review outcome, and succession development activities. The Board reviews the report within 30 days and communicates any required actions to the Lead Faculty. Actions must be resolved within the following 90 days.

### 16.9 Document version and review

This instructor facilitator guide is issued under document identifier KN-CM-DLT-VO-EN-006, version 1.0, approved 2025-01-01. The document is reviewed on a 24-month cycle by the Lead Faculty and the Board of Examiners. Faculty members who identify errors, gaps, or superseded regulatory references should submit a written notice to the Lead Faculty within 30 days of identification. The Lead Faculty logs all notices and includes them in the next scheduled document review. Critical errors that affect active cohorts are corrected by interim bulletin without waiting for the scheduled review cycle.

Faculty who have contributed to a document review cycle are acknowledged by name in the document revision history, which is maintained by the Lead Faculty and submitted to the Board of Examiners as an annex to the annual faculty review report.

The revision history is the authoritative record of all changes to this guide and is stored on KoreMesh with a KoreChain anchor transaction confirming the version hash at each review cycle close. The version hash is included in the document header of each published revision.

| Version | Approval date | Approved by |
|---|---|---|
| 1.0 | 2025-01-01 | Board of Examiners |

*End of instructor facilitator guide.*
