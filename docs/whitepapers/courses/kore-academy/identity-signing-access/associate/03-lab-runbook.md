# Kore Academy — Identity, Signing and Access — Associate (KN-A-IAS) — Laboratory Runbook

## 1. Abstract

This runbook governs introductory laboratories for Identity, Signing and Access Associates. Exercises focus on inspection, explanation, and correct classification rather than system redesign.

## 2. Sovereign Pillars

1. Confirm identity before action.
2. Confirm policy before routing.
3. Confirm bounded validity before approval.
4. Deny duplicates deterministically.
5. Record every outcome clearly.

## 3. Laboratory Objective

The Associate laboratory tests whether the candidate can inspect admission
artefacts, classify them correctly, and explain the right outcome without
guessing. Success at this tier means clear recognition, not redesign.

## 4. Pre-Flight Checklist

1. Confirm candidate packet.
2. Confirm identity fixtures load.
3. Confirm signing fixtures load.
4. Confirm entitlement fixtures match scenario.
5. Confirm replay store state.
6. Confirm evaluator rubric issued.
7. Confirm audit logs are visible.
8. Confirm time source is correct.
9. Confirm sandbox persona identifier.
10. Confirm signing-envelope sample pack.

### 4.1 Baseline discipline

Candidates should read the case exactly as presented. They are not expected to
invent extra facts or rescue a weak request by assumption.

## 5. Exercises

### 5.1 IAS-A-L01 — Inspect a Persona Record

Objective: identify named actor, credential status, and scope.

Evidence required: persona identifier, validity status, scope summary.

### 5.2 IAS-A-L02 — Inspect a Signing Envelope

Objective: identify actor, counterparty, validity window, and signing posture.

Evidence required: envelope header, policy reference, validity window, actor and counterparty fields.

### 5.3 IAS-A-L03 — Explain a Policy Denial

Objective: classify why a valid identity still failed admission.

Evidence required: denial reason, policy scope note, audit log reference.

### 5.4 IAS-A-L04 — Review a Duplicate UETR Refusal

Objective: explain replay refusal and required evidence.

Evidence required: original request reference, duplicate UETR, replay denial record.

### 5.5 IAS-A-L05 — Compare Valid and Invalid Admission Cases

Objective: distinguish correct admission from correct refusal.

Evidence required: one valid case packet, one refused case packet, short comparison note.

### 5.6 IAS-A-L06 — Identify the Minimum Denial Record

Objective: state what evidence must survive when the platform refuses a request.

Evidence required: actor reference, refusal reason, control-surface note, audit
record reference.

### 5.7 Exercise completion standard

Each exercise should end with:

1. The named actor.
2. The decisive control surface.
3. The correct admission or refusal result.
4. The minimum evidence retained.

Candidates should not receive completion credit for answers that reach the right
result using invented facts or undefined system behaviour.

## 6. Laboratory Invariants

1. Signing does not replace policy.
2. Identity does not replace entitlement.
3. Duplicate UETR values must not be reprocessed.
4. Denial evidence must remain legible.
5. Bounded validity always matters.

Associates must not be rewarded for speculation. If the packet does not prove a
claim, the candidate should say so plainly.

## 7. Rubric

| Dimension | Weight |
|---|---|
| Terminology accuracy | 25% |
| Evidence identification | 25% |
| Doctrinal correctness | 20% |
| Report clarity | 15% |
| Refusal literacy | 15% |

Strong performance at Associate tier is calm and exact. The evaluator should be
able to see that the candidate can classify the packet without adding narrative.

### 7.1 Automatic fail conditions

Automatic failure should be considered where the candidate:

1. Treats identity as sufficient permission.
2. Treats signature validity as unlimited authority.
3. Ignores stale validity.
4. Allows duplicate processing.
5. Treats denial logging as optional.

## 8. Incident Doctrine

If the sandbox behaves unexpectedly, candidates must pause, preserve all current
artefacts, and notify the evaluator before re-running or mutating the exercise.

Candidates should also pause if the packet itself is incomplete or internally
contradictory; the correct action is to identify the evidentiary gap rather than
guess through it.

## 9. References

1. IAS Associate handbook.
2. KoreID orientation notes.
3. LICK basics note.
4. Gateway admissibility note.
5. Replay and idempotency primer.

## 10. Closing Statement

Associate laboratories test whether the candidate can recognise correct controls and explain correct refusal without guessing.
