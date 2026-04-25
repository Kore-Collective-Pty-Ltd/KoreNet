# Kore Academy — Core Platform — Architect (KN-X-CP) — Mock Examination Bank

## 1. Abstract

This examination bank tests design judgement at architect tier.

## 2. Sovereign Pillars

1. Design choices must be reviewable.
2. Scale must not dilute authority.
3. Failure paths must be explicit.
4. Evidence must survive topology change.
5. Readiness gates remain binding.

## 3. Instructions

Every answer must show design rationale, doctrinal constraint, and the
principal risk accepted or refused. Candidates have 180 minutes, may use the
issued standards packet only, and must answer using module names and evidence
concepts rather than generic architecture language.

Candidates must answer as approving or refusing architects rather than neutral
commentators. Marks are lost where responses describe trade-offs vaguely,
ignore readiness implications, or fail to state the decisive structural defect
or acceptance condition.

## 4. Section A — Short Answer

1. Why is fail-closed behaviour an architectural property rather than a middleware detail?
2. Why must idempotency remain singular across regions?
3. Why is a valid signature insufficient in architecture review?
4. Why is go-live gating part of architecture?
5. Why is compensation evidence an architectural concern?
6. Why does APO timing belong to design review?
7. Why is narrow trust preferable to broad service trust?
8. Why must vault release authority remain explicit?
9. Why can replication not substitute for evidentiary closure?
10. Why must travel-rule obligations be visible in system shape?

### 4.1 Oral follow-up prompts

Panels may ask oral follow-up questions when a candidate reaches the right
conclusion but has not yet named the governing doctrine, the decisive defect,
or the artefact needed to justify approval.

## 5. Section B — Scenario Questions

1. Evaluate a design that permits asynchronous policy evaluation after ingress acceptance.
2. Evaluate a proposal to shard idempotency by region without global correlation.
3. Evaluate a design that marks AVAILABLE before chain evidence lands.
4. Evaluate an emergency bypass for KORS.GoLive observability failure.
5. Evaluate a shared-signing model that obscures actor accountability.

### 5.1 Extended scenario additions

Higher-mark scenario answers should:

1. State approve, reject, or redesign explicitly.
2. Name the governing doctrine.
3. Explain the authority, evidence, or readiness consequence.
4. Define the proving artefact or redesign path.

## 6. Section C — Artefact Inspection

1. Inspect a topology diagram and identify where authority is blurred.
2. Inspect a go-live packet and identify why the change is not deployable.
3. Inspect a replay design note and identify duplicate-processing risk.
4. Inspect a custody release flow and identify missing external authority.
5. Inspect a promotion policy and identify premature-confidence defects.

Model-answer guidance: each artefact inspection answer must identify the exact
authority or evidence boundary that is missing, explain the risk, and state
whether the proposal should be rejected or redesigned.

## 7. Section D — Essay Prompts

1. Defend the claim that architecture is governance encoded.
2. Explain why design for evidence is more important than design for elegance.
3. Explain why a sovereign runtime must privilege reviewability over convenience.

Distinction-grade essays explicitly connect design choices to replay integrity,
authority clarity, and future audit sufficiency.

## 8. Marking Matrix

| Area | Weight |
|---|---|
| Short answer | 25% |
| Scenario analysis | 35% |
| Artefact inspection | 20% |
| Essays | 20% |

## 9. Marking Guidance

Strong scripts read like constitutional design reviews. They make a ruling,
support it with doctrine, and explain how the runtime would behave if the design
were accepted unchanged.

## 10. Appeals Doctrine

Appeals must identify a contradiction between the model answer and canonical
doctrine, or a material misread of the candidate's reasoning. Preference for a
different design is not a valid appeal ground.

## 11. Closing Statement

Architect-tier assessment rewards designs that preserve truth under scale, failure, and pressure.
