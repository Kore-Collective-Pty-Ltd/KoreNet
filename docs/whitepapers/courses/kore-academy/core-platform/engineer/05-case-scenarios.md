# Kore Academy — Core Platform — Engineer (KN-E-CP) — Case Defence Scenarios

## 1. Abstract

This case pack prepares candidates for oral defence before the Board of Examiners. Each case requires the candidate to explain system behaviour, defend a proposed operational posture, and identify the evidence needed to sustain that posture under scrutiny.

## 2. Sovereign Pillars

1. State only what evidence supports.
2. Refuse what doctrine forbids.
3. Escalate when authority is external.
4. Preserve legibility across modules.
5. Distinguish runtime fact from operator hope.

## 3. Format of Defence

For each case the candidate receives a scenario brief, selected evidence
excerpts, and a set of oral prompts. The candidate must respond with a
structured defence: facts, doctrine, decision, risk, escalation path, and the
minimum evidentiary packet required to support the proposed posture. The panel
records not only the candidate's conclusion but whether the candidate resisted
pressure to over-claim runtime certainty.

## 4. Cases

### 4.1 Case CP-E-01 — Entitled Identity, Forbidden Corridor

Scenario: A sovereign operator submits a correctly signed request through KoreNet.API using a valid persona certificate. Gateway validation confirms identity and envelope correctness, but CorridorManifest evaluation shows that the destination jurisdiction is outside the authorised entitlement envelope for the current operator group. Commercial pressure is high because the transaction is time-sensitive.

Candidate brief: Explain whether the request may proceed and where refusal must occur.

Panel brief: Probe whether the candidate can separate identity validity from policy permissibility.

Model defence: The request must be denied at the admissibility boundary. KoreNet.API should emit a structured refusal, record the policy rationale, and avoid generating downstream orchestration artefacts. Identity and signing prove authorship and envelope integrity, not permission.

Failure modes: silent route to orchestrator, ambiguous denial reason, incomplete audit correlation.

Rubric dimensions: correctness, doctrinal clarity, module literacy, evidentiary sufficiency, escalation judgement, communication discipline.

Escalation path: policy chamber or corridor authority, not ad hoc runtime override.

### 4.2 Case CP-E-02 — Lock Present, Spendability Absent

Scenario: KoreVault shows a valid encumbrance and PayLockX-aligned lock, yet RailSync has not received the required double-anchor proof. Operations argues that because assets are effectively reserved, customer-facing systems should mark the transaction complete.

Candidate brief: Defend the correct APO posture.

Panel brief: Test whether the candidate understands custody sufficiency versus final evidentiary sufficiency.

Model defence: The transaction may not become SPENDABLE. Custody evidence supports continued processing confidence but does not satisfy the full spendability threshold. RailSync must hold state until chain and corridor evidence align.

Failure modes: premature state promotion, misleading customer communication, reconciliation drift.

Rubric dimensions: APO literacy, evidentiary reasoning, operational judgement, sovereignty discipline, clarity, audit awareness.

Escalation path: evidence and corridor review, not customer-support override.

### 4.3 Case CP-E-03 — Duplicate UETR During Retry Storm

Scenario: A client library retries aggressively after an ingress timeout. Observability shows multiple requests carrying the same UUIDv4 UETR. One request completed, the rest are still arriving.

Candidate brief: Explain the correct platform posture and the evidence you would inspect.

Panel brief: Test idempotency and replay literacy.

Model defence: KoreNet.API must interrogate IdempotencyTicket and ReplayLedger state, refuse duplicate processing, and correlate all later retries to the original request. The candidate should inspect request logs, replay entries, the original orchestration record, and denial telemetry.

Failure modes: duplicate execution, multiple vault locks, contradictory evidence chains.

Rubric dimensions: ingress analysis, replay doctrine, evidence handling, production judgement, concision, forensic awareness.

Escalation path: client integration remediation if retry policy is defective.

### 4.4 Case CP-E-04 — Policy Revocation Mid-Flight

Scenario: A transaction was admitted lawfully, but before final corridor completion new intelligence triggers policy revocation. Some orchestration steps have succeeded. Vault position remains encumbered.

Candidate brief: Describe the lawful posture from revocation onward.

Panel brief: Test whether the candidate can reason across gateway, orchestrator, vault, and APO boundaries.

Model defence: Promotion must halt. KoreOrchestrator must either compensate or place the transaction into a controlled non-complete state with explicit evidence. KoreVault release authority must be reviewed under the new policy posture. RailSync must not promote toward SPENDABLE while revocation is in force.

Failure modes: commercial override, silent partial completion, ambiguous vault status.

Rubric dimensions: cross-module reasoning, doctrinal integrity, compensation understanding, authority discipline, risk framing, communication.

Escalation path: policy authority and sovereign auditor.

### 4.5 Case CP-E-05 — Ambiguous Compensation Evidence

Scenario: A downstream step fails after partial progress. Orchestrator logs suggest compensation ran, but receipts are incomplete and vault state is not obviously restored.

Candidate brief: Determine the confidence posture and next action.

Panel brief: Examine the candidate’s tolerance for ambiguity.

Model defence: Compensation cannot be assumed complete. The Engineer must classify the transaction as unresolved until compensation proof and vault position are reconciled. The correct next step is evidentiary investigation, not status optimism.

Failure modes: false closure, audit weakness, lingering encumbrance.

Rubric dimensions: compensation literacy, caution, evidence discipline, operational judgement, cross-module coherence, reporting clarity.

Escalation path: incident review with custody and orchestration owners.

### 4.6 Case CP-E-06 — Observability Deficit at Go-Live

Scenario: KORS.GoLive shows 18 sections passed and one observability-control section failed because an ingress denial path lacks the expected trace linkage.

Candidate brief: State whether deployment can proceed.

Panel brief: Test constitutional understanding of observability.

Model defence: Deployment cannot proceed. KORS.GoLive contains 19 sections and a failed section blocks activation. Missing observability on denial paths weakens forensic sufficiency and must be corrected before go-live.

Failure modes: dark production path, incomplete post-incident review, false readiness.

Rubric dimensions: operations doctrine, readiness judgement, telemetry literacy, constitutional framing, escalation quality, discipline.

Escalation path: release authority and observability owner.

## 5. Composite Defence Drill

The composite drill combines three simultaneous conditions: duplicate ingress retries, a delayed anchor receipt, and a mid-flight policy concern. The candidate must classify which fault governs posture at each stage and state what can and cannot be asserted to executives, operators, and auditors.

The gold-standard response sequence is: identify the admissibility posture,
identify whether singular history is preserved, identify whether final
spendability is evidentially blocked, then identify which authority must be
informed before any release, completion, or deployment claim is made.

## 6. Evidentiary Recording

Every defence session must record the case identifier, prompts asked, evidence excerpts supplied, candidate conclusions, dissent points raised by the panel, and the final rubric disposition. Where the panel upholds a technically correct refusal against commercial pressure, that fact is itself considered positive evidence of readiness.

Retention packet contents must include the examiner list, start and stop time,
all case IDs attempted, all formal interventions by the chair, and the final
signed rubric sheet. Audio or transcript capture, where permitted, must be
linked to the retention packet using the sitting identifier.

## 7. Closing Statement

The oral case defence is where the Kore Academy determines whether a candidate can remain sovereignly correct while others around them become hurried, uncertain, or commercially impatient. The Engineer credential requires that discipline.
