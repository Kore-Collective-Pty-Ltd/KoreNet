# Role Family — Technical Family — Orientation (KN-RF-TEC) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the Role Family Technical Family Orientation credential (`KN-RF-TEC`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:technical:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:technical:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:technical:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:technical:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:technical:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `RoleClaim (TEC)` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Technical Family track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: All core platform, DLT, and observability modules — `ReviewQuorum` and `DeployEntitlement`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | All core platform, DLT, and observability modules — `ReviewQuorum` and `DeployEntitlement` | Handbook §4.1 |
| Lab | 5h | L-02 — `ReviewQuorum` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (All core platform, DLT, and observability modules) and §5.3–4 (`ReviewQuorum`, `DeployEntitlement`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: All core platform, DLT, and observability modules — `IncidentScribe` and `OnCallManifest`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | All core platform, DLT, and observability modules — `IncidentScribe` and `OnCallManifest` | Handbook §4.1 |
| Lab | 5h | L-03 — `IncidentScribe` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (All core platform, DLT, and observability modules) and §5.5–6 (`IncidentScribe`, `OnCallManifest`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Assessment Preparation & Mock Examination | Handbook §4.1 |
| Lab | 5h | L-04 — `SandboxEnvelope` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 All core platform, DLT, and observability modules

The teaching emphasis for `All core platform, DLT, and observability modules` is on `RoleClaim (TEC)` and `ChangeEnvelope`. Candidates at the Orientation tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV consent.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `RoleClaim (TEC)` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `RoleClaim (TEC)` with `ChangeEnvelope` because both appear in `All core platform, DLT, and observability modules`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `RoleClaim (TEC)` is: *KoreID JSON claim marking a principal as Technical family.*  `ChangeEnvelope` is: *Signed change record covering a code or config change.*

**Lab integration.** Exercise L-01 directly tests `RoleClaim (TEC)` in `All core platform, DLT, and observability modules`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `RoleClaim (TEC)` with `ChangeEnvelope`

These two concepts both appear in `All core platform, DLT, and observability modules` and candidates conflate them. `RoleClaim (TEC)` is: koreID JSON claim marking a principal as Technical family..  `ChangeEnvelope` is: signed change record covering a code or config change..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO/IEC 27001 (Information security management)) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `All core platform, DLT, and observability modules` without naming the specific concept

A common viva failure is 'the answer is handled by `All core platform, DLT, and observability modules`' without naming `ReviewQuorum`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `DeployEntitlement` without its operational consequence

`DeployEntitlement` is sometimes defined correctly but without its consequence: entitlement permitting deploy to a specific sovereign corridor.. The candidate must explain what happens when `DeployEntitlement` is absent or mis-applied, not just what it is. Use handbook §7.

#### 9. Anti-pattern: Treating all state codes as equivalent

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=2` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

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

#### Calibration example 1: `RoleClaim (TEC)`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `RoleClaim (TEC)`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥75%) | All sovereign elements present |
| Names `RoleClaim (TEC)`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `RoleClaim (TEC)` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `RoleClaim (TEC)` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `IncidentScribe`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `IncidentScribe`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥75%) | All sovereign elements present |
| Names `IncidentScribe`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `IncidentScribe` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `IncidentScribe` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `ReattestationWindow`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ReattestationWindow`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥75%) | All sovereign elements present |
| Names `ReattestationWindow`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `ReattestationWindow` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `ReattestationWindow` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |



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

The Technical Family Orientation credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
