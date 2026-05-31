# Kore Academy — Identity, Signing and Access — Practitioner (KN-P-IAS) — Laboratory Corridor Runbook

## 1. Abstract

This runbook governs the practitioner laboratory corridor for the Identity,
Signing and Access track. It issues sandbox persona authority, a sandbox LICK
handle, a device attestation profile, and a controlled denial surface so the
candidate can prove identity discipline under pressure without improvisation.

## 2. Sovereign Pillars

1. Lab identity must be named, bounded, and resettable.
2. No exercise may bypass LICK, entitlement, or revocation checks.
3. Every pass and every denial must leave retrievable evidence.
4. Device drift must be handled as a real control event.
5. Corridor resets must preserve the audit trail.

## 3. Corridor Topology

Each candidate receives one sandbox KoreID persona, one sandbox LICK handle,
one attested device profile, one limited corridor scope, and access to the
training evidence viewer. The corridor exposes the auth plane, persona review,
re-attestation workflow, and proof lookup surface.

| Surface | Example allocation |
|---|---|
| KoreID persona | `lab-ias-p-<candidate>` |
| LICK handle | HMAC-SHA256 lab handle under governed custody |
| Device profile | Pre-registered device fingerprint with one drift variant |
| Corridor scope | One allowed corridor and one denied corridor |
| Evidence anchor | KoreChain training proof lookup |

Credentials may not be shared between candidates. Reset discipline requires the
candidate to record all terminal states before faculty restores the sandbox.

## 4. Pre-Flight Checklist

1. Confirm your sandbox persona identifier.
2. Confirm the assigned corridor scope.
3. Verify the LICK handle label.
4. Check current validity window.
5. Confirm local clock sync.
6. Confirm device fingerprint record.
7. Open the evidence viewer.
8. Confirm denial log access.
9. Confirm re-attestation workflow access.
10. Confirm revocation manifest view.
11. Confirm behavioural telemetry view.
12. Confirm proof lookup access.
13. Record your starting Honour state.
14. Verify the reset contact officer.
15. Confirm the exercise evidence folder path.

## 5. Lab Exercises

### L-01 Persona resolution

Outcome mapping: LO-IAS-P-01. Preconditions: valid sandbox persona and active
session. Commands/endpoints: persona review and scope inspection surfaces.
Expected state: persona valid, corridor scope present, no denial. Pass criteria:
candidate records all required persona facts. Failure branch: missing lineage
reference, corrected by reopening the persona dossier. Evidence: persona review
export. Time budget: 20 minutes.

### L-02 LICK verification

Outcome mapping: LO-IAS-P-02. Preconditions: candidate receives a valid signed
request and one tampered variant. Expected state: one admitted, one denied.
Pass criteria: candidate proves why the tampered request fails. Evidence:
verification trace and denial log. Time budget: 25 minutes.

### L-03 Entitlement graph tracing

Outcome mapping: LO-IAS-P-03 and LO-IAS-P-04. Preconditions: multiple claims are
present. Expected state: one corridor allowed, one denied. Pass criteria:
candidate reproduces the `ResolveContext` path. Evidence: entitlement trace
export. Time budget: 25 minutes.

### L-04 Device drift pause

Outcome mapping: LO-IAS-P-05. Preconditions: device fingerprint mismatch is
injected. Expected state: request paused pending re-attestation. Pass criteria:
candidate opens the correct pause record. Evidence: attestation diff and pause
record. Time budget: 20 minutes.

### L-05 Revocation enforcement

Outcome mapping: LO-IAS-P-06. Preconditions: revocation manifest updated during
the exercise. Expected state: fail-closed denial. Pass criteria: no cached claim
is treated as valid after the event. Evidence: revocation view and denial pack.
Time budget: 25 minutes.

### L-06 Replay refusal

Outcome mapping: LO-IAS-P-12. Preconditions: resend an already processed
request. Expected state: denial due to exhausted validity or replay record.
Pass criteria: candidate identifies the prior envelope. Evidence: replay trace.
Time budget: 20 minutes.

### L-07 Behavioural anomaly review

Outcome mapping: LO-IAS-P-14. Preconditions: `VelocityGuard` flags an improbable
geography change. Expected state: suspension pending review. Pass criteria:
candidate avoids silent override. Evidence: telemetry snapshot and review note.
Time budget: 20 minutes.

### L-08 Honour ledger update

Outcome mapping: LO-IAS-P-09 and LO-IAS-P-10. Preconditions: candidate receives
an operator conduct scenario. Expected state: Honour record updated with the
right severity. Pass criteria: scoring rationale matches the rubric. Evidence:
Honour update entry. Time budget: 25 minutes.

### L-09 Re-attestation restoration

Outcome mapping: LO-IAS-P-08. Preconditions: suspended persona with recoverable
conditions. Expected state: restored or narrowed authority after new proof.
Pass criteria: restoration terms are explicit and signed. Evidence:
re-attestation completion pack. Time budget: 30 minutes.

### L-10 Evidence anchoring

Outcome mapping: LO-IAS-P-15. Preconditions: one major denial dossier complete.
Expected state: evidence anchored and retrievable on the training chain.
Pass criteria: candidate produces the inclusion proof. Evidence: proof hash and
retrieval output. Time budget: 20 minutes.

## 6. Advanced Exercises

1. Investigate an attempted cross-corridor authority bleed involving three claim sources.
2. Reconstruct a silent denial suppression attempt from logs and chain evidence.
3. Restore service after a device fleet re-attestation event without widening scope.

## 7. Laboratory Invariants

1. No LICK envelope may be reused after terminal decision.
2. No candidate may operate outside assigned corridor scope.
3. Every denial must preserve its evidence pointer.
4. Re-attestation must never erase prior suspension evidence.
5. Anchored proof hashes must match exported evidence packs.

## 8. Incident Doctrine

Pause immediately if the sandbox grants authority that contradicts the visible
policy facts, if revocation does not propagate, or if proof lookup fails after a
terminal exercise. Capture screenshots, exported traces, and the last successful
request identifier before escalation to faculty.

## 9. Submission and Evaluation Rubric

| Dimension | Weight |
|---|---|
| Evidence accuracy | 30% |
| Correct doctrinal decision | 25% |
| Use of named subsystem vocabulary | 15% |
| Failure handling | 15% |
| Record quality and completeness | 15% |

Rounding is to the nearest whole mark. A failed invariant in §7 caps the
exercise at 49% regardless of technical completion.

## 10. References

1. IAS Practitioner syllabus.
2. KoreID operations note.
3. LICK verification runbook.
4. Device attestation guide.
5. Honour ledger procedure.

## 11. Closing Statement

The practitioner lab corridor exists to prove that identity discipline can be
executed precisely under operational pressure. Correct refusal is a successful
lab outcome whenever the evidence demands it.