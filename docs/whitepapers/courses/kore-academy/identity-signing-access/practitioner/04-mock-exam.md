# Kore Academy — Identity, Signing and Access — Practitioner (KN-P-IAS) — Mock Examination Bank

## 1. Abstract

This mock examination bank prepares the candidate for the written and viva
demands of the IAS Practitioner credential. Questions focus on real operator
decisions involving KoreID persona evidence, LICK verification, entitlement
resolution, revocation, behavioural binding, and Honour-linked escalation.

## 2. Sovereign Pillars

1. Candidates must answer with named subsystems, not generic theory.
2. Evidence quality is as important as the final decision.
3. Denial, pause, and restoration are all examinable outcomes.
4. Revocation and behavioural drift outrank convenience.
5. Bond of Honour consequences must be stated precisely.

## 3. Examination Instructions

The sitting time is three hours. Closed-book conditions apply except for the
approved standards appendix. Candidates must present KoreID enrolment proof.
Marks are allocated across short answers, scenarios, artefact inspection, and a
doctrinal essay. Institutional language is required throughout.

## 4. Section A — Short-Answer Questions

1. What does `ResolveContext` prove in an admission decision?
   Model answer: It proves how the runtime composed persona, corridor, scope,
   level, and device facts into a final decision. It is the reproducible record
   of why a request was admitted or denied.
2. Why is a valid LICK envelope insufficient on its own?
   Model answer: Because the envelope proves bounded authorship, not unlimited
   permission. The auth plane must still confirm entitlement, corridor scope,
   validity timing, and revocation state.
3. What is the operational purpose of `DeviceAttestation`?
   Model answer: It binds authority to an attested device so that a stolen or
   drifted environment cannot silently exercise identity powers.
4. What does `RevocationManifest` unify?
   Model answer: It combines CRL facts, OCSP results, and sovereign revocation
   events into one operational surface for fail-closed decisions.
5. Why is `HonourLedger` relevant to identity operations?
   Model answer: Because identity authority and constitutional conduct are linked.
   Suspension, breach, and restoration must remain reviewable together.

## 5. Section B — Scenario Questions

### Scenario 1

An operator presents a valid KoreID persona, a correct LICK envelope, and a
known device fingerprint, but attempts to act in a corridor removed from their
entitlement set the previous night. The client system still holds yesterday's
cached claims and argues that the action should proceed.

Questions:
1. Which subsystem should decide the outcome?
2. What evidence defeats the cached-claims argument?
3. What should the operator record after the refusal?

Model answer: The auth plane resolves the effective authority using current
policy and `ResolveContext`. Cached claims lose to current entitlement and
revocation facts. The operator records the denial trace, relevant policy version,
and evidence pointer, then anchors the final pack if the event is material.

### Scenario 2

During a high-value session, `VelocityGuard` flags a geography jump between two
requests signed minutes apart by the same persona. The request body and LICK
frame otherwise appear correct.

Questions:
1. Why is silent admission incorrect?
2. What intermediate action is doctrinally correct?
3. When can service be restored?

Model answer: Silent admission ignores behavioural binding and undermines the
authority model. The correct action is pause or suspension pending review and
re-attestation. Service can return only after new evidence restores trust.

## 6. Section C — Artefact Inspection

1. Inspect a LICK header where the policy hash does not match the request body.
   Model answer: The request must be denied because the signed policy frame does
   not cover the actual act presented.
2. Inspect a revocation dossier missing the retrieval timestamp.
   Model answer: The dossier is incomplete because temporal proof matters to the
   validity of the denial decision.
3. Inspect a persona record with corridor scope but no device fingerprint.
   Model answer: Authority is incomplete; device binding is a required part of
   operational sufficiency.

## 7. Section D — Doctrinal Essay

1. Explain why the Kore Nation treats denial as a constitutional success state.
2. Defend the claim that signing without bounded entitlement is dangerous.
3. Explain why restoration after suspension must remain narrower than memory and habit.

Model outlines must name KoreID, LICK, `ResolveContext`, `HonourLedger`, and
KoreChain evidence anchoring where relevant.

## 8. Marking Matrix

| Section | Weight |
|---|---|
| Section A | 25% |
| Section B | 35% |
| Section C | 20% |
| Section D | 20% |

## 9. Marking Guidance

Strong answers identify the decisive identity control, state the correct
pause, denial, or restoration outcome, and explain what evidence survives
review or appeal.

Top scripts also make the restoration threshold explicit. Weak scripts often
reach the right result but never name which ResolveContext, revocation, device,
or Honour record would justify it.

## 10. Appeals Doctrine

Appeals must identify a specific marking error, cite the submitted evidence, and
be lodged within ten business days. Disagreement with doctrine is not grounds
for appeal; failure to consider correctly submitted evidence may be.

## 11. Closing Statement

The mock exam prepares the practitioner to defend decisions in exact sovereign
language. Marks are awarded for precision, evidence, and control fidelity.