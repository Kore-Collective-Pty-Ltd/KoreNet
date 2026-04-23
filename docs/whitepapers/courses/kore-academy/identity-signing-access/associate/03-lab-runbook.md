# Kore Academy — Identity, Signing and Access — Associate (KN-A-IAS) — Laboratory Runbook

## 1. Abstract

This runbook governs introductory laboratories for Identity, Signing and Access Associates. Exercises focus on inspection, explanation, and correct classification rather than system redesign.

## 2. Sovereign Pillars

1. Confirm identity before action.
2. Confirm policy before routing.
3. Confirm bounded validity before approval.
4. Deny duplicates deterministically.
5. Record every outcome clearly.

## 3. Pre-Flight Checklist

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

## 4. Exercises

### 4.1 IAS-A-L01 — Inspect a Persona Record

Objective: identify named actor, credential status, and scope.

Evidence required: persona identifier, validity status, scope summary.

### 4.2 IAS-A-L02 — Inspect a Signing Envelope

Objective: identify actor, counterparty, validity window, and signing posture.

Evidence required: envelope header, policy reference, validity window, actor and counterparty fields.

### 4.3 IAS-A-L03 — Explain a Policy Denial

Objective: classify why a valid identity still failed admission.

Evidence required: denial reason, policy scope note, audit log reference.

### 4.4 IAS-A-L04 — Review a Duplicate UETR Refusal

Objective: explain replay refusal and required evidence.

Evidence required: original request reference, duplicate UETR, replay denial record.

### 4.5 IAS-A-L05 — Compare Valid and Invalid Admission Cases

Objective: distinguish correct admission from correct refusal.

Evidence required: one valid case packet, one refused case packet, short comparison note.

## 5. Laboratory Invariants

1. Signing does not replace policy.
2. Identity does not replace entitlement.
3. Duplicate UETR values must not be reprocessed.
4. Denial evidence must remain legible.
5. Bounded validity always matters.

## 6. Rubric

| Dimension | Weight |
|---|---|
| Terminology accuracy | 25% |
| Evidence identification | 25% |
| Doctrinal correctness | 20% |
| Report clarity | 15% |
| Refusal literacy | 15% |

## 7. Incident Doctrine

If the sandbox behaves unexpectedly, candidates must pause, preserve all current
artefacts, and notify the evaluator before re-running or mutating the exercise.

## 8. Closing Statement

Associate laboratories test whether the candidate can recognise correct controls and explain correct refusal without guessing.
