# Role Family — Operative Family — Orientation (KN-RF-OPS) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the Role Family Operative Family Orientation credential (`KN-RF-OPS`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. Line-operator entitlement and scope.
2. Shift handover with sovereign witness.
3. Runbook execution under LICK-signed persona.
4. Incident first-responder duties.
5. Teller operations and client-facing conduct.
6. Watch rotation and fatigue management.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:operative:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:operative:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:operative:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:operative:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:operative:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `RoleClaim (OPS)` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Operative Family track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: OmniView — `LineRunbookEnvelope` and `FirstResponderDossier`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | OmniView — `LineRunbookEnvelope` and `FirstResponderDossier` | Handbook §4.2 |
| Lab | 5h | L-02 — `LineRunbookEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (OmniView) and §5.3–4 (`LineRunbookEnvelope`, `FirstResponderDossier`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: KorePulse — `TellerSession` and `WatchRotation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KorePulse — `TellerSession` and `WatchRotation` | Handbook §4.3 |
| Lab | 5h | L-03 — `TellerSession` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KorePulse) and §5.5–6 (`TellerSession`, `WatchRotation`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Assessment Preparation & Mock Examination | Handbook §4.4 |
| Lab | 5h | L-04 — `EscalationLadder` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreNet.API (operations plane)

The teaching emphasis for `KoreNet.API (operations plane)` is on `RoleClaim (OPS)` and `ShiftHandoverEnvelope`. Candidates at the Orientation tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Line-operator entitlement and scope.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `RoleClaim (OPS)` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `RoleClaim (OPS)` with `ShiftHandoverEnvelope` because both appear in `KoreNet.API (operations plane)`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `RoleClaim (OPS)` is: *KoreID JSON claim marking a principal as Operative family.*  `ShiftHandoverEnvelope` is: *Signed handover record with witness persona.*

**Lab integration.** Exercise L-01 directly tests `RoleClaim (OPS)` in `KoreNet.API (operations plane)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 OmniView

The teaching emphasis for `OmniView` is on `ShiftHandoverEnvelope` and `LineRunbookEnvelope`. Candidates at the Orientation tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Shift handover with sovereign witness.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ShiftHandoverEnvelope` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ShiftHandoverEnvelope` with `LineRunbookEnvelope` because both appear in `OmniView`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `ShiftHandoverEnvelope` is: *Signed handover record with witness persona.*  `LineRunbookEnvelope` is: *Signed runbook envelope tied to a specific operation.*

**Lab integration.** Exercise L-02 directly tests `ShiftHandoverEnvelope` in `OmniView`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 KorePulse

The teaching emphasis for `KorePulse` is on `LineRunbookEnvelope` and `FirstResponderDossier`. Candidates at the Orientation tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Runbook execution under LICK-signed persona.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `LineRunbookEnvelope` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `LineRunbookEnvelope` with `FirstResponderDossier` because both appear in `KorePulse`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `LineRunbookEnvelope` is: *Signed runbook envelope tied to a specific operation.*  `FirstResponderDossier` is: *Dossier produced by the first responder to an incident.*

**Lab integration.** Exercise L-03 directly tests `LineRunbookEnvelope` in `KorePulse`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.4 KoreCard (teller operations)

The teaching emphasis for `KoreCard (teller operations)` is on `FirstResponderDossier` and `TellerSession`. Candidates at the Orientation tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Incident first-responder duties.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `FirstResponderDossier` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `FirstResponderDossier` with `TellerSession` because both appear in `KoreCard (teller operations)`. A side-by-side comparison using the data model from handbook §4.4.3 resolves this. `FirstResponderDossier` is: *Dossier produced by the first responder to an incident.*  `TellerSession` is: *Authorised teller session with customer-facing entitlement.*

**Lab integration.** Exercise L-04 directly tests `FirstResponderDossier` in `KoreCard (teller operations)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `RoleClaim (OPS)` with `ShiftHandoverEnvelope`

These two concepts both appear in `KoreNet.API (operations plane)` and candidates conflate them. `RoleClaim (OPS)` is: koreID JSON claim marking a principal as Operative family..  `ShiftHandoverEnvelope` is: signed handover record with witness persona..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO/IEC 27035 (Incident management)) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreNet.API (operations plane)` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreNet.API (operations plane)`' without naming `LineRunbookEnvelope`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `FirstResponderDossier` without its operational consequence

`FirstResponderDossier` is sometimes defined correctly but without its consequence: dossier produced by the first responder to an incident.. The candidate must explain what happens when `FirstResponderDossier` is absent or mis-applied, not just what it is. Use handbook §7.

#### 9. Anti-pattern: Treating all state codes as equivalent

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=1` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 4) is the primary calibration tool before the live sitting.  Faculty must:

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

#### Calibration example 1: `RoleClaim (OPS)`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `RoleClaim (OPS)`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `RoleClaim (OPS)`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `RoleClaim (OPS)` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `RoleClaim (OPS)` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `TellerSession`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `TellerSession`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `TellerSession`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `TellerSession` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `TellerSession` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `BranchLedger`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `BranchLedger`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `BranchLedger`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `BranchLedger` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `BranchLedger` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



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

The Operative Family Orientation credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
