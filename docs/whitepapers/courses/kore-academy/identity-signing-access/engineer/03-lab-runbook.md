# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Laboratory Corridor Runbook

## 1. Abstract

This engineer runbook tests design-level control handling across the IAS track.
Candidates operate degraded dependencies, redesign safe recovery paths, and
prove that their corrective changes preserve evidence and fail-closed behaviour.

## 2. Sovereign Pillars

1. Every redesign must be observable.
2. Recovery must remain narrower than failure.
3. Revocation propagation must be tested, not assumed.
4. Lab fixes must leave an audit trail.
5. Chain anchoring is part of completion.

## 3. Laboratory Objective

The laboratory objective is to prove that the candidate can harden identity
controls under degraded conditions without widening authority, weakening denial,
or erasing evidence continuity. The lab should reward bounded redesign rather
than clever local patching.

## 4. Corridor Topology

The engineer corridor includes a sandbox persona set, rotating device profiles,
simulated cache lag, replay probes, policy-hash rollovers, and an isolated proof
anchor view. Candidates also receive a controlled degradation switch for one
dependency at a time.

## 5. Pre-Flight Checklist

1. Record assigned personas.
2. Confirm simulated degradation schedule.
3. Verify proof retrieval access.
4. Open auth-plane telemetry.
5. Confirm policy version baseline.
6. Verify revocation source timestamps.
7. Confirm device profile inventory.
8. Check replay nonce seed.
9. Open restoration workflow.
10. Confirm Honour state baseline.
11. Confirm evidence export path.
12. Identify the rollback procedure.
13. Confirm faculty escalation channel.
14. Record current chain anchor health.
15. Confirm incident notebook path.

### 5.1 Baseline discipline

Before beginning, the candidate should state:

1. The failure domain under test.
2. The authority boundary the redesign must preserve.
3. The evidence and retention outputs expected.
4. The rollback condition if the hardening fails.

## 6. Lab Exercises

### 6.1 IAS-E-L01 — Rebuild safe LICK verification during cache lag

Objective: preserve fail-closed ingress behaviour while one dependency is stale
or delayed.

Evidence required: defect trace, hardening note, proof of bounded refusal.

### 6.2 IAS-E-L02 — Trace an entitlement resolution defect to its failure domain

Objective: identify the single disqualifying defect without diffusing blame
across the whole stack.

Evidence required: failure analysis, domain map, conclusion.

### 6.3 IAS-E-L03 — Recover from device compromise without over-restoration

Objective: design a recovery path that restores lawful scope without widening
authority.

Evidence required: recovery design, boundary test, rollback note.

### 6.4 IAS-E-L04 — Test revocation propagation under partial outage

Objective: prove that revocation remains authoritative across split or delayed
surfaces.

Evidence required: propagation trace, proving test, defect conclusion.

### 6.5 IAS-E-L05 — Reconstruct replay refusal with proof retention

Objective: preserve denial evidence strongly enough for later review.

Evidence required: replay sample, retention path, evidence note.

### 6.6 IAS-E-L06 — Harden policy-hash rollover and re-attestation guardrails

Objective: keep policy changes and re-attestation from silently widening
authority.

Evidence required: rollover test, guardrail design, residual-risk note.

### 6.7 Exercise completion standard

Each completed exercise should end with:

1. The defect under test.
2. The hardening principle.
3. The proving evidence.
4. The rollback or bounded recovery path.

## 7. Advanced Exercises

### 7.1 Simulate simultaneous revocation and behavioural anomaly events

Candidates should show how behavioural signals remain subordinate to sovereign
authority withdrawal during compound failure.

### 7.2 Reconcile contradictory directory and sovereign identity data

Candidates should demonstrate how external directory disagreement is contained
without letting foreign identity become de facto authority.

### 7.3 Design a safe rollback after flawed authority expansion

Candidates should explain how rollback restores lawful bounds without destroying
the evidence of the failed expansion.

## 8. Laboratory Invariants

1. No exercise may widen authority without explicit evidence.
2. Denial traces must remain retrievable.
3. Chain-anchored proof hashes must verify.
4. Recovery changes must be reversible.
5. Sentinel references must use real enums only.

No exercise may widen authority, suppress denial evidence, or call a redesign
complete before its degraded-path behaviour is tested explicitly.

## 9. Submission and Evaluation Rubric

Evidence quality 25%, control design 25%, doctrinal correctness 20%, failure
analysis 15%, record quality 15%.

### 9.1 Automatic fail conditions

Automatic failure applies where a candidate:

1. Widens authority during recovery.
2. Leaves revocation propagation unproven.
3. Suppresses denial or proof-retention evidence.
4. Omits rollback for a risky redesign.
5. Produces a postmortem without doctrinal consequence.

## 10. Incident Doctrine

Stop the lab and escalate when a degraded dependency causes silent admission,
when revocation does not reach the decision surface, or when proof anchoring
fails for a terminal exercise.

## 11. References

1. IAS Engineer syllabus.
2. KoreID engineering notes.
3. LICK engineering notes.
4. Revocation propagation playbook.
5. Proof anchoring guide.

## 12. Closing Statement

The engineer corridor exists to prove that the candidate can repair and harden
identity controls without weakening the sovereign boundary.