# Kore Academy — Ledger, Chain & Bridge — Engineer (KN-E-LCB) — Instructor Guide

## 1. Abstract

This guide supports delivery of the Engineer tier, emphasising failure analysis,
hardening design, and attributable postmortem work.

## 2. Sovereign Pillars

1. Faculty demand design coherence.
2. Labs must test real failure modes.
3. Postmortems must stay attributable.
4. Governance boundaries remain explicit.

## 3. Delivery Objective

Delivery should feel like disciplined evidence-plane design review. By the end
of the pack, candidates should be able to defend why a design is unsafe, what
structural hardening repairs it, how the repair is proven, and how it is rolled
back if it degrades replayability or custody clarity.

## 4. Faculty Roster

Architect-level cohort lead, Engineer+ examiners, Practitioner+ lab staff, and
Registrar remain mandatory.

## 5. Teaching Notes

Engineer candidates often over-focus on runtime success instead of reproducible
evidence. Faculty should consistently return the discussion to replay
determinism, route purity, custody continuity, and proving tests.

### 5.1 Classroom discipline

Instructors should stop the following patterns immediately:

1. Claiming resilience without a proving test.
2. Treating route tags as sufficient isolation.
3. Allowing custody linkage to remain inferential.
4. Discussing rollback as an afterthought.
5. Praising dashboards that outrank source evidence.

## 6. Delivery Cadence

Weeks 1-2: proof and checkpoint architecture. Weeks 3-4: replay and route
isolation. Weeks 5-6: bridge recovery and postmortem defence.

### 6.1 Weekly teaching flow

1. Week 1: proof lineage, checkpoint freshness, and index integrity.
2. Week 2: replay determinism and exclusion-proof boundaries.
3. Week 3: observer topology and route isolation.
4. Week 4: membership freshness and quorum governance.
5. Week 5: bridge recovery, custody continuity, and retry evidence.
6. Week 6: postmortem, mock, and viva defence.

## 7. Contact-Hour Agenda

Threat-model review, proof-service design clinic, and checkpoint-lag lab.

## 8. Pedagogical Notes

1. Push candidates to defend why their design remains replayable.
2. Require explicit rollback paths in labs.
3. Penalise cosmetic fixes.
4. Reward designs that remain legible under hostile review.
5. Treat custody continuity as an assessed design property, not an implementation footnote.

## 9. Calibration Notes

Top marks require designs that are threat-modeled, test-backed, and doctrinally
anchored.

Borderline candidates usually identify the right defect but fail to say how the
repair is proven or how replay remains deterministic after change. That gap
should keep them below the top band.

## 10. Escalation Paths

Technical issues to cohort lead; conduct or honour concerns to sovereign
observer; artefact custody issues to Registrar.

## 11. Remediation Guidance

Candidates who struggle at this tier should be pushed back toward four habits:

1. Name the design defect first.
2. State the hardening principle second.
3. Name the proving test third.
4. Preserve route and custody clarity throughout.

Short remediation drills should use failed replay packages and weak bridge
evidence paths rather than abstract lectures, because the weakness is normally
structural judgment rather than vocabulary.

## 12. Resource Pack

1. Engineer handbook sections 3 through 11.
2. Engineer lab exercises LCB-E-L01 through LCB-E-L06.
3. Engineer mock-exam sections A through D.
4. Engineer case IDs LCB-E-01 through LCB-E-06.

## 13. Closing Statement

Engineer delivery should feel like disciplined design review, not generic exam
prep.