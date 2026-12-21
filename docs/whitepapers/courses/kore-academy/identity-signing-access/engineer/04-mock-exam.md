# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Mock Examination Bank

## 1. Abstract

This mock bank prepares the engineer assessment for design, recovery, and
failure analysis questions across the IAS control plane.

## 2. Sovereign Pillars

1. Every answer must connect design choice to evidence consequence.
2. Engineers are examined on failure, not only success.
3. Bounded recovery matters as much as detection.
4. Real subsystem vocabulary is mandatory.
5. Appeals rely on the submitted design artefacts.

## 3. Examination Instructions

Three-hour written paper, closed book except approved standards appendix.
Candidates must cite named Kore subsystems and may be asked to sketch recovery
paths in prose or tables.

Candidates must answer as engineers rather than operators. Marks are lost where
responses patch symptoms without a hardening principle, widen recovery scope, or
omit the proving test and rollback path.

## 4. Section A — Short-Answer Questions

1. Why must policy-hash rollover be coordinated with LICK validity windows?
2. What is the engineering risk of delayed revocation propagation?
3. Why can restoration not be broader than the original grant?
4. How does `ResolveContext` help forensic replay?
5. Why must auth-plane telemetry resist suppression?

### 4.1 Oral follow-up prompts

Panels may ask oral follow-up questions where a written answer identifies the
right defect but does not name the decisive design principle, proving evidence,
or rollback boundary precisely.

## 5. Section B — Scenario Questions

1. Design a response to a device compromise discovered during live corridor use.
2. Analyse a replay incident where proof anchoring completed but denial logging did not.
3. Stabilise authority after a role-claim schema inflation bug.

### 5.1 Extended scenario additions

Higher-mark scenario answers should:

1. Name the disqualifying design defect first.
2. State the hardening principle explicitly.
3. Explain the evidence consequence and proving test.
4. Clarify the rollback or bounded recovery path.

## 6. Section C — Artefact Inspection

1. Inspect a denial pack missing policy version metadata.
2. Inspect a re-attestation flow that restores all prior scopes automatically.
3. Inspect an evidence manifest with a chain hash but no retrievable archive pointer.

## 7. Section D — Doctrinal Essay

1. Explain why identity engineering is infrastructure engineering on Kore.
2. Defend fail-closed design under commercial pressure.
3. Explain why incident postmortems must name doctrinal cost, not only root cause.

## 8. Marking Matrix

Section A 20%, Section B 35%, Section C 20%, Section D 25%.

## 9. Marking Guidance

Strong answers read like usable engineering memos. They define the defect,
justify the redesign, prove how it will be tested, and explain how the fix stays
bounded under degraded conditions.

## 10. Appeals Doctrine

Appeals must cite a marking inconsistency against the submitted script or design
artefact. New designs are not admissible on appeal.

## 11. Closing Statement

The engineer exam rewards candidates who can design safe authority boundaries
and defend their behaviour during failure.