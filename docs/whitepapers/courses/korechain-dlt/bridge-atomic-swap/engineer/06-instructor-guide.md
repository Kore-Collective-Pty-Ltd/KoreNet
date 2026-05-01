# KoreChain-DLT — Bridge & Atomic Swap — Engineer (KN-E-DLT-BAS) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Bridge & Atomic Swap Engineer credential (`KN-E-DLT-BAS`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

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
| Lecture | 5h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 5h | L-01 — `HTLC` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Bridge & Atomic Swap track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreVault — `BridgeCustodyKey` and `ClaimProofWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreVault — `BridgeCustodyKey` and `ClaimProofWindow` | Handbook §4.2 |
| Lab | 5h | L-02 — `BridgeCustodyKey` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.3–4 (`BridgeCustodyKey`, `ClaimProofWindow`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: KoreChain — `ReentrancyGuard` and `SovereignIntervention`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `ReentrancyGuard` and `SovereignIntervention` | Handbook §4.3 |
| Lab | 5h | L-03 — `ReentrancyGuard` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.5–6 (`ReentrancyGuard`, `SovereignIntervention`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry` | Handbook §4.4 |
| Lab | 5h | L-04 — `BridgeInventory` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.7–8 (`BridgeInventory`, `SwapTelemetry`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreBridge — `PartialFillBuffer` and `FeeRouter`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreBridge — `PartialFillBuffer` and `FeeRouter` | Handbook §4.1 |
| Lab | 5h | L-05 — `PartialFillBuffer` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.9–10 (`PartialFillBuffer`, `FeeRouter`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: KoreVault — `BridgeAttestation` and `CorridorWhitelist`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreVault — `BridgeAttestation` and `CorridorWhitelist` | Handbook §4.2 |
| Lab | 5h | L-06 — `BridgeAttestation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.11–12 (`BridgeAttestation`, `CorridorWhitelist`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `SwapRefundPath` and `WitnessCommittee`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain — `SwapRefundPath` and `WitnessCommittee` | Handbook §4.3 |
| Lab | 5h | L-07 — `SwapRefundPath` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.13–14 (`SwapRefundPath`, `WitnessCommittee`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC` | Handbook §4.4 |
| Lab | 5h | L-08 — `BridgeIncidentDossier` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.15–1 (`BridgeIncidentDossier`, `HTLC`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: KoreBridge — `SwapProposal` and `BridgeCustodyKey`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreBridge — `SwapProposal` and `BridgeCustodyKey` | Handbook §4.1 |
| Lab | 5h | L-09 — `SwapProposal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.2–3 (`SwapProposal`, `BridgeCustodyKey`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: Assessment Preparation & Mock Examination

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Assessment Preparation & Mock Examination | Handbook §4.2 |
| Lab | 5h | L-14 — `CorridorWhitelist` | Exercise evidence bundle |
| Case/Seminar | 5h | C-14 case defence preparation | Casebook entry |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Debrief and feedback. Viva practice with C-08 through C-10. No new material.



## 5. Pedagogical Notes — Module by Module

### 5.1 KoreBridge

The teaching emphasis for `KoreBridge` is on `HTLC` and `SwapProposal`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'HTLC construction and sovereign time-bounds.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `HTLC` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `HTLC` with `SwapProposal` because both appear in `KoreBridge`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `HTLC` is: *Hashed time-locked contract governing an atomic swap.*  `SwapProposal` is: *Originator proposal describing both legs and expiry.*

**Lab integration.** Exercise L-01 directly tests `HTLC` in `KoreBridge`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreVault

The teaching emphasis for `KoreVault` is on `SwapProposal` and `BridgeCustodyKey`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge custody keys under threshold cryptography.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `SwapProposal` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `SwapProposal` with `BridgeCustodyKey` because both appear in `KoreVault`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `SwapProposal` is: *Originator proposal describing both legs and expiry.*  `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*

**Lab integration.** Exercise L-02 directly tests `SwapProposal` in `KoreVault`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 KoreChain

The teaching emphasis for `KoreChain` is on `BridgeCustodyKey` and `ClaimProofWindow`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `BridgeCustodyKey` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `BridgeCustodyKey` with `ClaimProofWindow` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*  `ClaimProofWindow` is: *Window within which claim proofs must be presented.*

**Lab integration.** Exercise L-03 directly tests `BridgeCustodyKey` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.4 KoreNation (corridor plane)

The teaching emphasis for `KoreNation (corridor plane)` is on `ClaimProofWindow` and `ReentrancyGuard`. Candidates at the Engineer tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge observability — flows, inventory, drift.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ClaimProofWindow` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ClaimProofWindow` with `ReentrancyGuard` because both appear in `KoreNation (corridor plane)`. A side-by-side comparison using the data model from handbook §4.4.3 resolves this. `ClaimProofWindow` is: *Window within which claim proofs must be presented.*  `ReentrancyGuard` is: *Defence preventing re-entrant claim or refund attempts.*

**Lab integration.** Exercise L-04 directly tests `ClaimProofWindow` in `KoreNation (corridor plane)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.5 KoreBridge — `PartialFillBuffer` and `FeeRouter` (Second Module Pass)

The teaching emphasis for the second `KoreBridge` module pass is on `PartialFillBuffer` and `FeeRouter`.  Candidates at the Engineer tier must leave this module able to:

1. Explain how a `PartialFillBuffer` interacts with the `ReentrancyGuard` to prevent double-fill exploits.
2. State the conditions under which the `FeeRouter` produces a REJECTED outcome and explain the sovereign evidence obligation for rejected records.
3. Demonstrate in the lab that a cancelled `PartialFillBuffer` record is anchored on KoreChain with `state_code=3` (CANCELLED) and `anchor_tx_id` populated.
4. Produce a `BridgeAuditBundle` for a void event during the lab exercise.

**Recommended discussion prompt.**  *"A `PartialFillBuffer` record is voided after partial settlement.  What evidence must the corridor retain, and for how long?"*  A strong answer names the `BridgeAuditBundle`, states the void event requirements (original fill record, void timestamp, reason code, `anchor_tx_id`), and cites the seven-year retention obligation under sovereign doctrine.

**Common confusion.**  Candidates conflate a `PartialFillBuffer` void with a `SwapRefundPath` trigger.  A void is a unilateral corridor-side action; a refund path trigger is driven by the `htlc_timelock_expiry`.  The evidence obligations differ: a void requires a `BridgeAuditBundle`; a refund trigger requires the HTLC terminal record with `state_code=3` (REFUNDED).  Use a side-by-side evidence comparison to resolve this confusion.

**Lab integration.**  Exercise L-05 tests `PartialFillBuffer` in `KoreBridge`.  Faculty must verify that the candidate's evidence bundle includes the `BridgeAuditBundle` for any void event generated during the exercise.  Evidence bundles missing the audit bundle are inadmissible and constitute a Bond of Honour matter.


### 5.6 KoreVault — `BridgeAttestation` and `CorridorWhitelist` (Second Module Pass)

The teaching emphasis for the second `KoreVault` module pass is on `BridgeAttestation` and `CorridorWhitelist`.  Candidates at the Engineer tier must leave this module able to:

1. Explain the attestation cycle frequency and the consequence of a missed attestation cycle.
2. State the gate logic for `CorridorWhitelist` rejection: fail-closed, with `state_code=0` (REJECTED) and a Sentinel `CASE_OPEN`.
3. Demonstrate in the lab that a whitelist rejection produces an anchored rejection record — not merely a gateway log entry.
4. Explain why a `BridgeAttestation` absence triggers the same escalation path as an anchor failure.

**Recommended discussion prompt.**  *"The `BridgeAttestation` cycle has been missed for three consecutive windows.  What sovereign actions are required?"*  A strong answer cites: (1) Sentinel `CASE_ELEVATED` at the first missed cycle; (2) Sovereign Auditor engagement at the second missed cycle; (3) corridor suspension at the third unless the Corridor Chamber grants an explicit documented exception.

**Common confusion.**  Candidates treat `CorridorWhitelist` as a configuration file.  It is a sovereign-governed access control list with its own state machine; whitelist additions and removals are versioned operations with KoreChain anchors.  Faculty must correct candidates who describe whitelist management as an administrative task without sovereign evidence obligations.

**Lab integration.**  Exercise L-06 tests `BridgeAttestation` in `KoreVault`.  Faculty should pre-stage a missed attestation cycle scenario so candidates practise the escalation path, not merely the happy path.  A candidate who only completes the happy path has not demonstrated Engineer-tier competence.


### 5.7 KoreChain — `SwapRefundPath` and `WitnessCommittee` (Second Module Pass)

The teaching emphasis for the second `KoreChain` module pass is on `SwapRefundPath` and `WitnessCommittee`.  Candidates at the Engineer tier must leave this module able to:

1. Trace the `SwapRefundPath` trigger from `htlc_timelock_expiry` through the watcher process to the terminal HTLC record.
2. State the minimum quorum for `WitnessCommittee` attestation (3-of-5) and the consequence of a quorum gap during a live operation.
3. Explain why the `WitnessCommittee` must not be conflated with the `BridgeCustodyKey` threshold signatories, even though both require 3-of-5 agreement.
4. Demonstrate the watcher diagnostic query in the lab and identify any HTLC records in a watcher-missed state.

**Recommended discussion prompt.**  *"Two of the five `WitnessCommittee` members are simultaneously unreachable.  A `SovereignIntervention` requires their attestation.  What is the correct sovereign response?"*  A strong answer: (1) states the quorum gap; (2) suspends the intervention pending quorum; (3) invokes the emergency witness designation procedure via the Sovereign Auditor; (4) documents the suspension and the emergency designation in the dossier with a KoreChain anchor.

**Common confusion.**  Candidates describe the `SwapRefundPath` as a manual operator action.  It is an automated watcher process; the operator's role is to monitor the watcher and intervene only when the watcher fails.  Manual execution of the refund path is a last resort, not a standard procedure.  Faculty who observe candidates treating it as a primary path must correct this before the viva.

**Lab integration.**  Exercise L-07 tests `SwapRefundPath` in `KoreChain`.  Faculty should include a watcher failure scenario so candidates practise the diagnostic and recovery procedure documented in the casebook §8.1 deep-dive.


### 5.8 KoreNation (corridor plane) — `BridgeIncidentDossier` and Full Incident Lifecycle

The teaching emphasis for the final `KoreNation (corridor plane)` module pass is on `BridgeIncidentDossier` and the complete incident evidence lifecycle.  Candidates at the Engineer tier must leave this module able to:

1. Open a `BridgeIncidentDossier` from first principles: identifying the triggering event, assigning a named owner, and anchoring the opening record on KoreChain.
2. Populate the dossier incrementally as events occur, maintaining the unbroken chain of custody throughout the incident lifecycle.
3. Close the dossier correctly: Sovereign Auditor sign-off, resolution narrative, and KoreChain anchor of the closed record.
4. Explain the retention obligation for a permanently-stuck dossier that enters Bond Court proceedings.

**Recommended discussion prompt.**  *"A `BridgeIncidentDossier` opened 36 hours ago has not been closed.  What actions are required under sovereign doctrine?"*  A strong answer: (1) confirms the 48-hour escalation threshold; (2) opens a `CASE_ELEVATED`; (3) notifies the Board of Examiners; (4) provides a projected resolution timeline; (5) confirms that the dossier cannot be closed or deleted without Sovereign Auditor authorisation.

**Common confusion.**  Candidates treat the `BridgeIncidentDossier` as equivalent to a helpdesk ticket.  It is a sovereign evidence instrument; once opened, it cannot be deleted or modified without Sovereign Auditor authorisation.  Its records are anchored on KoreChain and visible to the Board of Examiners, the Sovereign Auditor, and regulators.  Faculty must emphasise that an incomplete dossier is a Bond of Honour matter.

**Lab integration.**  Exercise L-08 tests `BridgeIncidentDossier` in `KoreNation (corridor plane)`.  Faculty must require candidates to close the dossier as part of the exercise, not just open it.  The closing step — Sovereign Auditor sign-off and final anchor — is where most errors occur and is the most important step to assess.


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

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=1` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 10) is the primary calibration tool before the live sitting.  Faculty must:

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

#### Calibration example 1: `HTLC`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HTLC`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `HTLC`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `HTLC` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `HTLC` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ReentrancyGuard`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ReentrancyGuard`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `ReentrancyGuard`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `ReentrancyGuard` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `ReentrancyGuard` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `PartialFillBuffer`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `PartialFillBuffer`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥85%) | All sovereign elements present |
| Names `PartialFillBuffer`, states definition, cites one anchor or pillar | Pass (≥70%) | Core understanding present; one element missing |
| Names `PartialFillBuffer` but conflates with another concept | Marginal (55–69%) | Partial understanding; fails on precision |
| Does not name `PartialFillBuffer` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


### 7.4 Guest Practitioner Policy

Guest Practitioners may deliver a single module under a countersigned guest entitlement (`entitlement:bridge-atomic-swap:faculty:guest`).  The following conditions apply:

1. The Guest Practitioner must hold a current sovereign credential at Practitioner level or above in the Bridge & Atomic Swap track, or a recognised equivalent credential reviewed and approved by the Lead Faculty in writing before the session.
2. The Lead Faculty must countersign the guest entitlement in writing before the session.  Countersignature cannot be delegated to an Associate Faculty member.
3. The Guest Practitioner delivers module content only; they do not assess, mark, or moderate any artefact.  Assessment authority remains with credentialed faculty at all times.
4. The guest session is recorded as a faculty event in the Academy Registry, with the guest's name, credential reference, and the countersigning Lead Faculty's name and entitlement handle.
5. A Guest Practitioner who is found to have delivered outside the scope of their countersigned module is in breach of Bond of Honour.  The breach is escalated to the Academy Registrar immediately and unconditionally.
6. Guest Practitioner entitlements expire at the end of the session for which they were issued.  A new countersignature is required for each separate engagement, even within the same course cohort.

The Guest Practitioner policy exists to allow the Academy to draw on specialist industry knowledge without compromising the sovereign integrity of the assessment process.  Faculty are expected to brief guest practitioners on the Bond of Honour and on the scope restrictions of their entitlement before each session.  A guest practitioner who delivers examination-adjacent content (e.g., discussing examination scenarios or model answers with candidates outside a structured session) is in breach regardless of intent.


### 7.5 Bond of Honour — Faculty Obligations

Faculty members who deliver this course are themselves under Bond of Honour in the following specific respects:

1. **Accuracy of instruction.**  Faculty must not knowingly deliver incorrect doctrine.  Any uncertainty about a doctrinal point must be escalated to the Lead Faculty before the relevant session — not deferred, and not resolved through improvisation during delivery.
2. **Evidence integrity.**  Faculty must not fabricate, manipulate, or withhold examination evidence.  Lab exercise evidence bundles are machine-verifiable from the sandbox KoreChain; any evidence that cannot be so verified is inadmissible and constitutes a Bond of Honour matter.
3. **Rubric fidelity.**  Faculty must mark against the published rubric in `04-mock-exam.md` without deviation.  Any rubric exception must be documented and countersigned by the Lead Faculty before the mark is released to the candidate.  A unilateral deviation from the rubric is a marking irregularity.
4. **Candidate confidentiality.**  Faculty must not share examination questions, model answers, or candidate-specific performance data with other candidates or with any third party outside the Academy structure.  This obligation persists after the course concludes.
5. **Academic integrity reporting.**  Any suspected academic misconduct — including candidate impersonation, evidence fabrication, or external assistance during assessment — must be reported to the Academy Registrar immediately and unconditionally.  Faculty who fail to report known misconduct are in breach of Bond of Honour, regardless of their relationship with the candidate.
6. **Continuous and absolute.**  The Bond of Honour is continuous and absolute.  It does not pause between sessions, is not suspended by the end of a module, and is not conditional on the candidate's performance or conduct.  The Bond applies in all contexts where faculty knowledge acquired through course delivery is relevant.

Faculty who have questions about their Bond of Honour obligations in a specific situation must raise them with the Lead Faculty or the Academy Registrar before acting.  A question raised in good faith before the fact is not a breach.  A question raised after the fact as a defence may be treated as a mitigation, but does not extinguish the breach.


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

The Bridge & Atomic Swap Engineer credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.


## 10. Faculty Briefing Checklist

The following checklist is completed by the Lead Faculty before each course cohort commences and before each assessment event.  It is retained in the Academy Registry alongside the cohort record.

### 10.1 Pre-Cohort Checklist

| Item | Responsible | Done |
|---|---|---|
| All faculty entitlements confirmed current with Academy Registrar | Lead Faculty | |
| Guest Practitioner countersignatures issued for all planned guest sessions | Lead Faculty | |
| Lab sandbox environment verified operational for all 10 weeks | Lab Invigilator | |
| Handbook `02-handbook.md` distributed to all candidates | Lead Faculty | |
| Casebook `05-case-scenarios.md` distributed to all candidates | Lead Faculty | |
| Mock examination `04-mock-exam.md` held back until week 10 | Lead Faculty | |
| Bond of Honour recitation script confirmed for session openings | Lead Faculty | |
| External Examiner engagement confirmed for mock and live examination | Lead Faculty | |
| Academy Registrar notified of cohort dates, candidate count, and room allocation | Lead Faculty | |
| Sovereign Auditor contact details confirmed current for escalation use | Lead Faculty | |

### 10.2 Pre-Assessment Checklist

| Item | Responsible | Done |
|---|---|---|
| Examination papers printed and sealed (closed-book sitting) | Lead Faculty | |
| Invigilation roster confirmed; no faculty member invigilating their own cohort | Lab Invigilator | |
| Bond of Honour recited by all candidates before papers distributed | Lead Faculty | |
| Mark scheme confirmed against `04-mock-exam.md` model answers | External Examiner | |
| Feedback template prepared for post-examination distribution | Associate Faculty | |
| Viva panel roster confirmed; Lead Faculty or External Examiner as chair | Lead Faculty | |
| Candidacy record template prepared in Academy Registry | Academy Registrar | |

### 10.3 Post-Assessment Checklist

| Item | Responsible | Done |
|---|---|---|
| All scripts marked within five working days | Associate Faculty | |
| Marking review completed by External Examiner (sample 10% or all borderlines) | External Examiner | |
| Written feedback issued to each candidate within five working days | Lead Faculty | |
| Candidacy records sealed and submitted to Academy Registrar | Lead Faculty | |
| Any Bond of Honour matter arising during assessment reported to Registrar | Lead Faculty | |
| Pass list submitted to Academy Registrar for credential issuance | Lead Faculty | |
| Post-cohort debrief conducted and notes retained in Academy Registry | Lead Faculty | |

### 10.4 Quality Assurance Obligations

The Lead Faculty is responsible for the following quality assurance activities after each cohort:

1. **Pass rate review.**  If the cohort pass rate falls below 60%, the Lead Faculty convenes a review with the External Examiner and the Board of Examiners to determine whether the curriculum, delivery, or assessment requires adjustment.
2. **Distinction rate review.**  A distinction rate above 40% triggers a rubric review to confirm the passing threshold has not been inadvertently lowered.
3. **Feedback analysis.**  The Lead Faculty reviews all candidate feedback reports for systematic gaps (e.g., a majority of candidates failing Section D).  Systematic gaps are addressed in the next delivery cycle.
4. **Anti-pattern update.**  The anti-patterns documented in §6 are reviewed and updated after each cohort.  New failure modes observed in the examination are added to the list for faculty briefing.
5. **Casebook maintenance.**  The casebook `05-case-scenarios.md` is reviewed for currency against the live sovereign doctrine after each cohort.  Any primitive or regulatory anchor that has changed in the doctrine is updated in the casebook before the next cohort.

### 10.5 Cross-Cohort Knowledge Transfer

Faculty are expected to share teaching insights across cohorts so that delivery quality improves over time.  The following practices are required:

1. **Post-cohort debrief notes.**  The Lead Faculty produces a structured debrief note within ten working days of each cohort closing.  The debrief note records: the cohort pass rate, the distinction rate, the most common failure modes observed, new anti-patterns identified, and recommended changes to delivery.  The note is filed in the Academy Registry and distributed to all faculty who delivered the cohort.

2. **Anti-pattern log.**  The anti-patterns in §6 are a living document.  Associate Faculty are expected to flag candidate errors that are not captured in the existing ten patterns.  Flagged errors are reviewed by the Lead Faculty and added to the log if they represent a systemic rather than idiosyncratic failure mode.

3. **Case scenario refresh.**  Every second cohort cycle, the Lead Faculty reviews cases C-01 to C-10 against the current production environment to confirm that the scenarios remain production-faithful.  Cases that have become anachronistic — because the underlying primitive or regulatory anchor has changed — are updated or retired.  New cases are introduced only after review by the External Examiner.

4. **Faculty calibration sessions.**  Before each cohort, the Lead Faculty convenes a calibration session with all marking faculty.  The session uses the calibration examples in §7.3 as the baseline.  Any faculty member who marks more than one full band higher or lower than the calibration target on three or more sample answers is not eligible to mark the live examination without Lead Faculty supervision.

5. **Sovereign Auditor liaison.**  The Lead Faculty maintains an annual liaison with the Sovereign Auditor to confirm that the Bond of Honour obligations described in §7.5 remain current with the broader sovereign doctrine.  Any change to the Bond of Honour that affects faculty obligations is incorporated into this guide within 30 days of notification from the Sovereign Auditor.

### 10.6 Regulatory Update Protocol

The Bridge & Atomic Swap Engineer curriculum is anchored to five regulatory instruments (ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG).  When any of these instruments is amended, the following protocol applies:

1. **Detection.**  The Lead Faculty monitors regulatory update publications from the relevant authorities.  Updates to MiCAR and MAS PS-N02 in particular have direct implications for the `BridgeCustodyKey` and `CorridorWhitelist` curriculum content.

2. **Impact assessment.**  On detecting a relevant update, the Lead Faculty produces a written impact assessment within ten working days.  The assessment identifies which handbook sections, casebook cases, mock examination questions, and instructor guide notes are affected.

3. **Curriculum update.**  Affected documents are updated before the next cohort commences.  If an update occurs mid-cohort, candidates are notified in writing and provided with an addendum.  The addendum is assessed at the same standard as the main curriculum.

4. **External Examiner notification.**  The External Examiner is notified of all regulatory updates before the next assessment event.  The External Examiner reviews the impact on mark schemes and confirms whether the updated anchor changes any model answer in `04-mock-exam.md`.

5. **Registry record.**  All regulatory updates and their curriculum impact assessments are filed in the Academy Registry and retained for seven years.  The record is available to the Sovereign Auditor on request.

The regulatory update protocol is not an administrative formality — it is a sovereign obligation.  Faculty who knowingly deliver curriculum content anchored to a superseded regulatory instrument are in breach of Bond of Honour, regardless of whether the change materially affects assessment outcomes.  When in doubt, the Lead Faculty consults the Sovereign Auditor before the relevant delivery session rather than retrospectively.

Faculty are reminded that the Bond of Honour is continuous: the obligation to maintain doctrinal accuracy does not pause between cohorts.

---

*End of instructor facilitator guide.*
