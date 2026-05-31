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

#### Calibration example 1: `RoleClaim (TEC)`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `RoleClaim (TEC)`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `RoleClaim (TEC)`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `RoleClaim (TEC)` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `RoleClaim (TEC)` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `IncidentScribe`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `IncidentScribe`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
| Names `IncidentScribe`, states definition, cites one anchor or pillar | Pass (≥60%) | Core understanding present; one element missing |
| Names `IncidentScribe` but conflates with another concept | Marginal (55–59%) | Partial understanding; fails on precision |
| Does not name `IncidentScribe` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `ReattestationWindow`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ReattestationWindow`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥80%) | All sovereign elements present |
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

---

## 10. Assessment Administration and Mark Entry

### 10.1 Assessment Components

The programme delivers three assessed components. All marks are sovereign records sealed with the
Lead Instructor's `CodeCustodyKey` and anchored to the KoreChain within 15 minutes of mark entry.

| Component | Marks | Weight | Week |
|---|---|---|---|
| Written Assessment | 80 | 40% | 08 |
| Lab Assessment | 80 | 40% | 09 |
| Viva | 40 | 20% | 10 |
| **Total** | **200** | **100%** | — |

### 10.2 Passing Thresholds

A candidate must achieve a total of at least 120 marks (60%) to pass. Distinction requires 160
marks (80%). No component may be scored below 30% of its own maximum; a component score below
this threshold constitutes a component fail and results in an overall programme fail regardless
of the total.

### 10.3 Mark Sheet Submission

Mark sheets must be submitted to the Sovereign Auditor within 48 hours of each assessment
closing. Late submission is a faculty Bond of Honour breach and must be reported by the Lead
Instructor to the Academy Registrar.

A second faculty member must counter-sign every mark sheet as independent moderator. The
moderator must have reviewed at least 20% of the candidate responses independently before
signing.

### 10.4 Supplementary Assessment

A candidate who fails one or more components may apply for a supplementary sitting within 30
calendar days of mark publication. The supplementary covers the failed component only. A second
failure in the supplementary requires full programme re-enrolment. There is no third attempt
within the same enrolment cycle.

---

## 11. Lab Assessment Task Bank

The lab assessment draws eight tasks from the bank below. Each task is worth 10 marks and is
performed inside the candidate's active `SandboxEnvelope` in the corridor
`corridor:sandbox:technical-or`.

| Task ID | Description | Primary Artefact |
|---|---|---|
| L-01 | Read and verify the candidate's `RoleClaim (TEC)` | `RoleClaim (TEC)` |
| L-02 | Create, route, and seal a `ChangeEnvelope` | `ChangeEnvelope` |
| L-03 | Raise and close an `IncidentScribe` entry | `IncidentScribe` |
| L-04 | Issue and scope a `SandboxEnvelope` | `SandboxEnvelope` |
| L-05 | Record a `ChaosDrillLog` entry and verify the 90-day clock reset | `ChaosDrillLog` |
| L-06 | Issue an `ArtefactAttestation` and verify the KoreChain anchor | `ArtefactAttestation` |
| L-07 | Retrieve the active `OnCallManifest` and confirm the rotation state | `OnCallManifest` |
| L-08 | Query a `PerformanceBudgetContract` and identify an SLO threshold breach | `PerformanceBudgetContract` |
| L-09 | Check the `KnownDependencyRegistry` for a flagged dependency | `KnownDependencyRegistry` |
| L-10 | Check a `ContributorBond` status and trigger a re-attestation window | `ContributorBond` |

Faculty must select exactly eight tasks for each cohort's lab assessment. The selection must
include L-01, L-02, and L-03 in every sitting. The remaining five are chosen from L-04 through
L-10 by the Lead Instructor.

---

## 12. Viva Question Bank

The viva panel selects twelve questions from the bank below, drawn from five domains (at least
two per domain). All questions are third-person and system-oriented.

### 12.1 Domain A — Sovereign Artefacts

A-01. State the six mandatory fields of a `ChangeEnvelope` and explain the Bond of Honour
      consequence of omitting any one of them.
A-02. Describe the state transition model of a `ReviewQuorum` and identify the two conditions
      under which it may be reverted to `OPEN` state.
A-03. Explain the difference between a `BuildProvenance` record and an `ArtefactAttestation`.
A-04. State the three artefacts that must be present before a `DeployEntitlement` may be
      exercised in a production corridor.
A-05. Describe the `ReattestationWindow` lifecycle and state the trigger events that open a new
      window outside the scheduled annual cycle.

### 12.2 Domain B — KoreChain and Anchoring

B-01. State the maximum permitted latency between a sovereign act and its KoreChain anchor.
B-02. Explain what LICK signing provides that a standard digital signature alone does not.
B-03. State the SLO for a non-urgent anchor commit and the consequence of exceeding it.
B-04. Describe the chain verification procedure a TEC engineer uses to confirm that a record has
      been correctly anchored.
B-05. State the retention period for KoreChain anchor records and the regulatory standard that
      mandates it.

### 12.3 Domain C — Incident and Chaos

C-01. State the maximum time between a fault detection and the first `IncidentScribe` entry.
C-02. Describe the `OnCallManifest` rotation protocol during a corridor incident.
C-03. State the minimum chaos drill frequency and the artefact used to record each drill.
C-04. Explain the sovereign obligation of the TEC engineer named in an `IncidentScribe` entry
      after the incident is closed.
C-05. Describe the postmortem retention obligation and the two regulatory standards it satisfies.

### 12.4 Domain D — Regulatory Anchors

D-01. State which regulatory standard governs incident management in the programme curriculum.
D-02. Explain the relevance of BCBS 239 to the `ChangeEnvelope` data model.
D-03. State which elements of the `BuildProvenance` record satisfy NIST SP 800-53 supply chain
      controls.
D-04. Describe how SOC 2 Type II audit evidence is satisfied by the KoreChain anchor trail.
D-05. State which regulatory standard mandates the `ArtefactAttestation` revocation procedure.

### 12.5 Domain E — Bond of Honour Conduct

E-01. State the Bond of Honour obligation of a TEC engineer who discovers an artefact that was
      sealed without a valid `ReviewQuorum`.
E-02. Describe the escalation path when a manager fails to log a `ChaosDrillLog` entry within
      the 90-day window.
E-03. State the Bond of Honour consequence for a TEC engineer who deploys to production without
      a sealed `ChangeEnvelope`.
E-04. Describe the re-attestation obligation triggered by a `ContributorBond` suspension.
E-05. State the Bond of Honour obligation of a Lead Instructor who discovers a candidate has
      submitted fabricated lab evidence.

---

## 13. Cohort Intake Checklist

The following checklist is completed by the Lead Instructor before the first session of each
cohort. The completed checklist is anchored to the KoreChain as a programme initiation record.

| Step | Action | Artefact |
|---|---|---|
| CK-01 | Verify all candidate `ContributorBond` records are `ACTIVE` | `ContributorBond` |
| CK-02 | Confirm all candidate `RoleClaim (TEC)` records are unexpired | `RoleClaim (TEC)` |
| CK-03 | Issue `SandboxEnvelope` for each candidate | `SandboxEnvelope` |
| CK-04 | Confirm corridor `corridor:sandbox:technical-or` health | Corridor health report |
| CK-05 | Confirm gateway `gw.sandbox.technical.kore.net` reachability | Connectivity test |
| CK-06 | Distribute programme schedule and handbook link | Signed delivery receipt |
| CK-07 | Record Bond of Honour recitation for each candidate | Session log |
| CK-08 | Confirm Faculty Confidential Supplement is restricted-access only | Access control check |
| CK-09 | Verify faculty entitlements are current | Faculty entitlement registry |
| CK-10 | Anchor cohort initiation record to KoreChain | KoreChain anchor receipt |

---

## 14. Credential Issuance Protocol

### 14.1 Eligibility Confirmation

After the final mark sheet is submitted and ratified by the Sovereign Auditor, the Lead
Instructor confirms the following for each passing candidate:

1. Total marks meet or exceed 120 (Pass) or 160 (Distinction).
2. No component falls below the 30% component minimum.
3. No open `IncidentScribe` entries name the candidate in a pending conduct review.
4. The candidate's `ContributorBond` is in `ACTIVE` state.
5. The candidate's `ReattestationWindow` is in `COMPLETED` state for the programme cycle.

### 14.2 Credential Record

The credential record is created in the Kore Nation Academy registry under the reference
`KN-CM-RF-TEC-ORI-001`. The record contains:

- Candidate persona identifier.
- Cohort reference.
- Issue date.
- Expiry date (3 years from issue).
- Grade (Pass or Distinction).
- Lead Instructor signature.
- Sovereign Auditor countersignature.
- KoreChain anchor reference.

### 14.3 Credential Expiry and Renewal

The credential expires three years from the date of issue. Renewal requires a new `ReattestationWindow`
covering all five competence domains. A candidate who does not renew by the expiry date loses the
active `RoleClaim (TEC)` associated with the credential. A lapsed credential may not be
re-instated; the candidate must re-enrol in the full programme.

---

## 15. Programme Quality Review

### 15.1 Annual Review

The programme is reviewed annually by the Board of Examiners. The review covers:

- Cohort pass rate by component.
- Common anti-patterns observed across cohorts.
- Rubric calibration consistency across faculty.
- Candidate feedback themes.
- Regulatory anchor updates requiring material changes.

### 15.2 Material Update Protocol

Material updates require a `ChangeEnvelope` in the academy corridor, a `ReviewQuorum` of two
faculty members and the Programme Director, and a minimum 14-day notice period before any
assessment the updated material will affect. Updates that are purely corrective (typographical or
formatting) may be applied without the 14-day hold.

### 15.3 External Examiner Appointment

An external examiner is appointed for each annual review cycle. The external examiner reviews
the assessment rubric, samples 10% of marked scripts, and confirms the rubric is consistent with
the sovereign doctrine stated in the handbook. The external examiner's report is anchored to the
KoreChain as a quality assurance record and retained for 7 years.

---

*End of Instructor Facilitator Guide — `KN-CM-RF-TEC-ORI-001`.*
*This document is classified Faculty Restricted. It may not be shared with candidates or external
parties without written authorisation from the Sovereign Auditor.*

---

## 16. Faculty Conduct and Bond of Honour

### 16.1 Faculty Bond of Honour Obligations

Every faculty member operates under the Bond of Honour throughout the programme lifecycle. The
following obligations are unconditional:

- Faculty must not share the Faculty Confidential Supplement with candidates under any
  circumstances, including after the programme closes.
- Faculty must not alter marks after the KoreChain anchor is committed without a formal dispute
  record and Sovereign Auditor approval.
- Faculty must not deliver sessions while any competence entitlement is expired or suspended.
- Faculty must not accept gifts or inducements from candidates that could impair marking
  impartiality.
- Faculty must not certify a candidate's competence they have not personally observed or
  assessed.

### 16.2 Faculty Re-attestation

Faculty entitlements are subject to the same `ReattestationWindow` obligations as those of
candidates. The Lead Instructor's window is reviewed by the Academy Registrar. Associate
Faculty and Lab Invigilators are reviewed by the Lead Instructor. Re-attestation must be
completed at least 14 days before any cohort the faculty member is scheduled to deliver.

A faculty member whose `ReattestationWindow` enters `OVERDUE` state is suspended from delivery
until the window is closed. Suspended delivery obligations must be covered by another qualified
faculty member.

### 16.3 Conflict of Interest

A faculty member who has a personal or professional relationship with a candidate that could
impair impartiality must declare this to the Academy Registrar before the cohort commences.
The Registrar decides whether the faculty member may continue in their role, must be restricted
from marking that candidate's work, or must withdraw from the cohort entirely.

---

## 17. Sandbox Corridor Operations Reference

The sandbox corridor for this programme is `corridor:sandbox:technical-or`. The corridor
gateway is `gw.sandbox.technical.kore.net`. The following operations are available to
candidates under an `ACTIVE` `SandboxEnvelope`:

| Operation class | Read | Write | Requires scope expansion |
|---|---|---|---|
| RoleClaim query | Yes | No | No |
| ChangeEnvelope create | No | Yes | Default scope |
| IncidentScribe raise | No | Yes | Default scope |
| ArtefactAttestation issue | No | Yes | Default scope |
| ChaosDrillLog entry | No | Yes | Default scope |
| PerformanceBudgetContract query | Yes | No | No |
| KnownDependencyRegistry query | Yes | No | No |
| ContributorBond status query | Yes | No | No |
| Write-privileged operations | No | No | Yes — GOV approval required |

Faculty must verify that the candidate's `SandboxEnvelope` scope matches the tasks in the lab
assessment before each session. Scope mismatches cause task failures that cannot be credited.

---

*End of Instructor Facilitator Guide (complete) — `KN-CM-RF-TEC-ORI-001`.*
*Retained under ISO/IEC 20000-1 and SOC 2 Type II for a minimum of 7 years.*

---

### 17.1 Scope Expansion Approval Path

When a lab task requires write-privileged scope and the candidate's SandboxEnvelope does not yet
include it, the Lab Facilitator submits a scope expansion request to the Lead Instructor. The Lead
Instructor approves and issues an expansion record, which the Lab Facilitator applies before the
task commences. The entire process must complete within the 15-minute KoreChain anchor SLO. Any
expansion granted outside this path is a Bond of Honour breach by the issuing faculty member.

---

*Addendum complete — document version 1.0 — KN-CM-RF-TEC-ORI-001.*

