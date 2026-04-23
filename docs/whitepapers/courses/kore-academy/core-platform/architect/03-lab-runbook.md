# Kore Academy — Core Platform — Architect (KN-X-CP) — Laboratory Corridor Runbook

## 1. Abstract

This runbook governs architect-tier laboratories concerned with system-shape decisions, resilience boundaries, design-for-evidence, and release governance. The candidate is assessed on the quality of the design decision and the quality of the reasoning used to defend it.

## 2. Sovereign Pillars

1. Structure must preserve doctrine.
2. Scale must preserve evidence.
3. Recovery paths must be explicit.
4. Authority boundaries must remain narrow.
5. Readiness remains constitutional.

## 3. Topology Scope

Architect labs use controlled variants of the core runtime to test multi-region ingress, idempotency distribution, evidence lag, custody control, and release gating.

The lab corridor provides a comparison topology, a candidate-proposed topology,
and an evaluator baseline so that design judgements can be made against real
trade-offs instead of abstract preference.

## 4. Pre-Flight Checklist

1. Confirm topology variant selected for the lab.
2. Confirm replay and idempotency stores are initialised.
3. Confirm corridor manifests for the scenario.
4. Confirm chain proof source availability.
5. Confirm observability packs are enabled.
6. Confirm rollback path exists.
7. Confirm evaluator packet issued.
8. Confirm design brief version.
9. Confirm candidate authority scope.
10. Confirm comparison baseline.
11. Confirm trace and denial telemetry coverage.
12. Confirm go-live packet template availability.

## 5. Core Exercises

### 5.1 A-L01 — Redesign Ingress for Region Failover

Candidates propose an ingress design preserving deterministic denial and idempotency during failover.

Evidence required: regional traffic model, replay strategy, refusal-path
telemetry model, escalation note.

### 5.2 A-L02 — Rework Compensation Boundaries

Candidates adjust an orchestration plan to improve legibility of compensation without creating hidden side effects.

Evidence required: revised plan graph, compensation visibility note, failure
classification table.

### 5.3 A-L03 — Tighten Vault Release Control

Candidates redesign release review for a high-risk corridor while preserving throughput for ordinary authorised cases.

Evidence required: release authority model, lawful exception path, operational
impact summary.

### 5.4 A-L04 — Adjust APO Promotion Timing

Candidates propose a safer evidence threshold and justify the operational trade-off.

Evidence required: old threshold, proposed threshold, false-confidence analysis,
rollback impact note.

### 5.5 A-L05 — Extend Go-Live Readiness Gates

Candidates design an additional observability proof and decide where it belongs in the 19-section KORS.GoLive structure.

Evidence required: section placement rationale, required signals, release block
criteria.

## 6. Advanced Exercises

1. Model a partition event affecting replay integrity.
2. Design a chain-evidence fallback without reducing assurance.
3. Evaluate a proposal to widen service trust for performance reasons.

Advanced exercises must be defended as approval, rejection, or redesign, never
as informal commentary.

## 7. Incident Doctrine

If the design corridor becomes unstable, the candidate must freeze the current
proposal state, preserve all comparison artefacts, and switch from design mode
to evidence-preservation mode until the evaluator restores the environment.

## 8. Evaluation Rubric

| Dimension | Weight |
|---|---|
| Doctrinal soundness | 25% |
| Architectural coherence | 25% |
| Evidentiary preservation | 20% |
| Failure handling | 15% |
| Clarity of defence | 15% |

## 9. References

1. Core Platform Architect handbook.
2. KORS.GoLive section matrix.
3. Replay and idempotency doctrine.
4. Vault authority notes.
5. RailSync promotion doctrine.

## 10. Closing Statement

Architect laboratories prove whether the candidate can improve the system while keeping it sovereignly safe.
