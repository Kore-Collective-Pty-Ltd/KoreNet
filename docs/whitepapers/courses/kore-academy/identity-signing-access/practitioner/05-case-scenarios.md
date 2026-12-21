# Kore Academy — Identity, Signing and Access — Practitioner (KN-P-IAS) — Case Defence Scenarios

## 1. Abstract

These case scenarios train the practitioner viva for the IAS track. Each case
tests whether the candidate can defend a difficult identity decision with named
subsystems, explicit evidence, and correct escalation discipline.

## 2. Sovereign Pillars

1. The candidate must identify the actual control surface involved.
2. Behavioural drift and revocation are first-class authority events.
3. Convenience arguments never outrank bounded evidence.
4. Honour consequences must be stated when conduct is implicated.
5. Escalation is a mark of discipline, not weakness.

## 3. Case Defence Format

Each viva lasts 35 minutes. The examiner presents the candidate brief, the
candidate requests any clarifications allowed by the format, and then defends a
decision path. Evidence expected includes subsystem naming, likely artefacts,
and a defensible escalation route.

## 4. Cases

### C-IAS-P-01 — Revoked but still signed

Scenario: a senior operator presents a perfectly formed LICK envelope with a
recently revoked persona certificate. The corridor is under time pressure and a
commercial counterparty is demanding release.

Candidate brief: decide whether the request may proceed.

Panel brief: test whether the candidate gives revocation priority and whether
they can explain why signature integrity does not restore authority.

Model defence path: cite `RevocationManifest`, deny the request, record the
event, and escalate only if contradictory authority data appears.

Failure modes and pitfalls: treating seniority as authority, trusting cached
claims, omitting denial evidence.

Rubric: evidence quality 20, doctrinal correctness 20, subsystem naming 15,
escalation discipline 15, composure under pressure 15, Honour reasoning 15.

Escalation path to Sovereign Auditor: required only if revocation sources are
contradictory or if the denial is overridden by a superior.

### C-IAS-P-02 — Device drift during active session

Scenario: a valid persona and entitlement are present, but the device profile
changes mid-session and `VelocityGuard` flags impossible travel.

Candidate brief: decide whether to pause, deny, or continue.

Panel brief: test whether the candidate separates technical validity from trust
sufficiency and uses re-attestation correctly.

Model defence path: pause the session, trigger `SovereignReattestation`, and
record behavioural evidence before any restoration.

Failure modes and pitfalls: silent continuation, deleting anomaly evidence,
restoring scope before proof is refreshed.

Rubric: evidence 20, control choice 20, re-attestation logic 20, language 15,
escalation 10, retention awareness 15.

Escalation path to Sovereign Auditor: required if evidence suggests deliberate
credential sharing or systematic telemetry suppression.

### C-IAS-P-03 — Corridor bleed through role inflation

Scenario: a policy administrator accidentally broadens a role claim template and
operators in one corridor begin receiving effective scope in another.

Candidate brief: stabilise the identity plane and preserve evidence.

Panel brief: test for use of `RoleClaimSchema`, `EntitlementGraph`, and proof
preservation.

Model defence path: suspend the inflated path, narrow claims, review affected
personas, and preserve a full chain of the misconfiguration.

Failure modes and pitfalls: blanket deletion of claims without evidence capture,
overlooking already-admitted actions, failing to notify governance.

Rubric: containment 20, evidence continuity 20, subsystem use 15, doctrine 15,
communication 15, restoration plan 15.

Escalation path to Sovereign Auditor: mandatory if already-admitted high-value
actions crossed into the unauthorised corridor.

## 5. Composite Defence Drill

The examiner may combine device drift and corridor bleed into a single defence,
requiring the candidate to distinguish operator compromise from policy error and
sequence the two responses without losing evidence.

## 6. Evidentiary Recording and Retention

Every viva outcome must be minuted, scored, and linked to the evidence references
named by the candidate. Material cases are retained with the cohort archive and
their assessment hash may be anchored where faculty policy requires.

## 7. Closing Statement

The IAS practitioner viva rewards disciplined reasoning under pressure. The gold
standard is not speed but evidence-bound judgement.