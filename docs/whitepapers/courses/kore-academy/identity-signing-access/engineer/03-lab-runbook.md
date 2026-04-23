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

## 3. Corridor Topology

The engineer corridor includes a sandbox persona set, rotating device profiles,
simulated cache lag, replay probes, policy-hash rollovers, and an isolated proof
anchor view. Candidates also receive a controlled degradation switch for one
dependency at a time.

## 4. Pre-Flight Checklist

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

## 5. Lab Exercises

1. Rebuild safe LICK verification during cache lag.
2. Trace an entitlement resolution defect to its failure domain.
3. Recover from device compromise without over-restoration.
4. Test revocation propagation under partial outage.
5. Reconstruct replay refusal with proof retention.
6. Harden policy-hash rollover.
7. Link a conduct incident to Honour state and evidence.
8. Surface auth-plane telemetry suppression.
9. Design and test a re-attestation guardrail.
10. Produce a signed engineering postmortem.

## 6. Advanced Exercises

1. Simulate simultaneous revocation and behavioural anomaly events.
2. Reconcile contradictory directory and sovereign identity data.
3. Design a safe rollback after flawed authority expansion.

## 7. Laboratory Invariants

1. No exercise may widen authority without explicit evidence.
2. Denial traces must remain retrievable.
3. Chain-anchored proof hashes must verify.
4. Recovery changes must be reversible.
5. Sentinel references must use real enums only.

## 8. Incident Doctrine

Stop the lab and escalate when a degraded dependency causes silent admission,
when revocation does not reach the decision surface, or when proof anchoring
fails for a terminal exercise.

## 9. Submission and Evaluation Rubric

Evidence quality 25%, control design 25%, doctrinal correctness 20%, failure
analysis 15%, record quality 15%.

## 10. References

1. IAS Engineer syllabus.
2. KoreID engineering notes.
3. LICK engineering notes.
4. Revocation propagation playbook.
5. Proof anchoring guide.

## 11. Closing Statement

The engineer corridor exists to prove that the candidate can repair and harden
identity controls without weakening the sovereign boundary.