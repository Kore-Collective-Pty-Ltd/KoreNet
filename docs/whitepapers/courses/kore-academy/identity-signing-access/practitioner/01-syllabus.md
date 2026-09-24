# Kore Academy — Identity, Signing and Access — Practitioner (KN-P-IAS) — Syllabus

## 1. Abstract

This syllabus fixes the institutional boundary of the Kore Academy Identity,
Signing and Access Practitioner credential (reference `KN-CM-KA-IAS-P-001`,
cover code `KN-P-IAS`). It names the sovereign controls that a practitioner
must operate without supervision: KoreID persona resolution, LICK admission
signing, entitlement composition, revocation handling, device attestation,
and the audit chain that proves why a request was admitted or denied.

The Practitioner tier sits between Associate literacy and Engineer design
authority. A successful candidate is expected to work inside a live corridor,
operate the `KoreID` trust plane, verify `LICK` HMAC-SHA256 envelopes,
interpret the `EntitlementGraph`, mount sovereign re-attestation cycles, and
compose refusal dossiers that can survive regulator and Bond Court scrutiny.
The practitioner is not yet authorised to redefine doctrine or introduce new
trust primitives, but is authorised to execute governed identity controls under
production pressure.

## 2. Sovereign Pillars

1. Identity is valid only when persona, device, and entitlement agree.
2. A signature proves authorship only within a bounded policy frame.
3. Revocation must propagate before convenience, throughput, or habit.
4. Admission and denial are both sovereign events requiring evidence.
5. Re-attestation is continuous discipline, not a clerical afterthought.
6. Honour breach handling must be tied to explicit credential facts.
7. Counterparty naming and corridor naming must remain deterministic.

## 3. Credential Identification

| Field | Value |
|---|---|
| Credential code | `KN-P-IAS` |
| Reference | `KN-CM-KA-IAS-P-001` |
| Programme | Kore Academy |
| Track | Identity, Signing and Access |
| Level | Practitioner |
| Granting body | Kore Collective (Pty) Ltd, Reg. 2020/118214/07 |
| Issuing faculty | Kore Academy Identity, Signing and Access Faculty |
| Validity window | 24 months from Bond of Honour counter-signature |
| Re-attestation cadence | Annual supervised re-attestation plus event-triggered review |
| Contact hours | 150 |
| Self-study hours | 210 |
| Written weight | 45% |
| Lab weight | 40% |
| Viva weight | 15% |
| Pass threshold | 65% |
| Distinction threshold | 82% |

## 4. Positioning and Prerequisites

The Practitioner credential positions the holder as an operational authority on
the sovereign identity plane. Practitioners may admit, deny, suspend,
re-attest, and evidence identity actions inside a corridor provided that they
stay within approved doctrine and escalation paths.

### 4.1 Canonical prerequisites

1. Associate credential in the same track, or an approved cross-walk.
2. Twelve months supervised logged corridor time.
3. Active KoreID persona with a valid Bond of Honour on record.
4. A registered signing handle governed through Azure Key Vault HSM custody.
5. No unresolved Honour breach referral in the twelve months before enrolment.

### 4.2 Cross-walk examples

| Source credential | Additional requirement |
|---|---|
| Core Platform Associate | Pass the IAS bridge paper on entitlement and revocation doctrine. |
| Custody and Treasury Associate | Pass the KoreID and LICK handling labs. |
| Role-family operative orientation | Provide twelve months admissibility evidence signed by supervising officer. |

## 5. Learning Outcomes

### LO-IAS-P-01 — Resolve KoreID persona state. *(Apply)*

The candidate resolves a live KoreID persona, confirms persona-device binding,
reviews its credential lineage, and records the evidence required to justify
admission or refusal.

### LO-IAS-P-02 — Verify a LICK signing envelope. *(Apply)*

The candidate validates the canonical request body, HMAC-SHA256 envelope,
bounded validity window, and signed policy hash before a call is permitted to
cross the ingress plane.

### LO-IAS-P-03 — Interpret the EntitlementGraph. *(Analyse)*

The candidate traces a request through the `EntitlementGraph`, showing how role,
scope, rail, corridor, and rail-segment restrictions shape the final decision.

### LO-IAS-P-04 — Compose a ResolveContext. *(Apply)*

The candidate composes the runtime `ResolveContext` from persona, track, level,
corridor, and device facts, then defends the result against contradictory input.

### LO-IAS-P-05 — Operate device attestation discipline. *(Apply)*

The candidate confirms `DeviceAttestation` facts, identifies drift in the
registered device fingerprint, and correctly escalates an attestation failure.

### LO-IAS-P-06 — Enforce revocation priority. *(Analyse)*

The candidate interprets a `RevocationManifest` containing CRL, OCSP, and live
sovereign revocation events, and applies fail-closed doctrine ahead of service
convenience.

### LO-IAS-P-07 — Distinguish signing from permission. *(Understand)*

The candidate demonstrates why a valid `HSMBindingCertificate` or correct LICK
frame does not override missing entitlement, expired policy, or corridor
prohibition.

### LO-IAS-P-08 — Run SovereignReattestation. *(Apply)*

The candidate executes a `SovereignReattestation` cycle, collects fresh persona
and device evidence, signs the outcome, and records any conditions or limits.

### LO-IAS-P-09 — Record Honour state transitions. *(Apply)*

The candidate enters, updates, and reviews a candidate record in the
`HonourLedger`, linking identity control outcomes to the Bond of Honour state.

### LO-IAS-P-10 — Score a breach rubric. *(Analyse)*

The candidate uses the `BreachRubric` to distinguish recoverable operator error
from conduct requiring Bond Court escalation.

### LO-IAS-P-11 — Operate persona binding with Azure AD linkage. *(Apply)*

The candidate explains and verifies the `PersonaBinding` relation between a
KoreID principal and the related Azure AD persona object without confusing the
two authorities.

### LO-IAS-P-12 — Refuse replayed admission attempts. *(Apply)*

The candidate identifies a replayed request, proves that the previous envelope
already exhausted its validity, and records a reviewable denial.

### LO-IAS-P-13 — Handle corridor-specific authority. *(Analyse)*

The candidate proves that the same actor may hold authority in one corridor and
be correctly denied in another due to corridor naming and rail constraints.

### LO-IAS-P-14 — Evaluate behavioural binding. *(Analyse)*

The candidate interprets geography, device, cadence, and `VelocityGuard` output
to decide whether an otherwise valid identity action must be paused.

### LO-IAS-P-15 — Build an evidentiary denial pack. *(Apply)*

The candidate assembles the logs, signed headers, revocation facts, and policy
references needed for a denial to survive internal review and regulator scrutiny.

## 6. Topic Canon

1. KoreID persona lifecycle.
   1. Persona issuance binds a named actor to a governed sovereign identity.
   2. Persona review must show lineage, validity, and corridor relevance.
   3. Persona restoration after suspension requires a new evidentiary event.
2. LICK envelope handling.
   1. The LICK signing envelope covers the canonical request body and policy hash.
   2. HMAC-SHA256 is the minimum admissible signing floor for service ingress.
   3. Envelope freshness must be checked before any permission decision.
3. Entitlement composition.
   1. `EntitlementGraph` resolution combines role, scope, rail, corridor, and segment.
   2. `ResolveContext` is the runtime proof of how a decision was assembled.
   3. Conflicting claims require denial until clarified through governed review.
4. Device and behavioural binding.
   1. `DeviceAttestation` keeps signing authority tied to an attested device.
   2. `VelocityGuard` identifies suspicious shifts in cadence and geography.
   3. Behavioural anomalies must become evidence, not silent overrides.
5. Revocation handling.
   1. `RevocationManifest` unifies CRL, OCSP, and sovereign revocation events.
   2. Revocation applies before convenience or queue pressure.
   3. Revocation restoration requires new positive evidence, not operator opinion.
6. Honour and breach recording.
   1. `HonourLedger` ties identity discipline to constitutional conduct.
   2. `BreachRubric` defines how severity is scored and escalated.
   3. Remediation must never erase the original evidentiary trail.
7. Corridor-specific authority.
   1. Authority is always contextual to named corridors and rails.
   2. Counterparty binding must match the corridor and persona facts.
   3. Cross-corridor bleed is a denial condition.
8. Re-attestation operations.
   1. `SovereignReattestation` is the periodic re-proof of identity sufficiency.
   2. Triggered re-attestation follows device drift, policy change, or suspected breach.
   3. Re-attestation outcomes must be signed and retained.

## 7. Assessment Architecture

| Component | Weight | Standard |
|---|---|---|
| Written paper | 45% | Precision on doctrine, evidence, and named subsystems |
| Laboratory corridor runbook | 40% | Correct identity handling under bounded pressure |
| Viva / case defence | 15% | Coherent defence of refusal, suspension, and restoration |

The candidate must achieve at least 65% overall, with no component below 50%.
Distinction requires 82% overall with a pass in all components. Appeals must be
lodged within ten business days with the signed evidence pack attached.

## 8. Evidence Envelope

The practitioner deposits a signed evidence envelope containing runbook outputs,
KoreID persona reviews, LICK verification records, revocation traces, device
attestation results, and one signed postmortem of a denial or suspension event.
Retention is seven years in the institutional evidence archive with KoreChain
hash anchoring for all terminal assessment artefacts.

## 9. Re-attestation Cadence

Practitioners re-attest annually and immediately after any major device change,
Honour breach investigation, corridor privilege expansion, or material policy
rewrite. Failed re-attestation pauses corridor authority until restoration is
approved by the faculty convenor and countersigned into the HonourLedger.

## 10. References

1. FIPS 140-3, Security Requirements for Cryptographic Modules.
2. RFC 5280, Internet X.509 Public Key Infrastructure Certificate and CRL Profile.
3. NIST SP 800-63-3, Digital Identity Guidelines.
4. ISO/IEC 29115, Entity Authentication Assurance Framework.
5. eIDAS v2 materials on qualified signatures and trust services.
6. Kore Academy Identity, Signing and Access Associate syllabus.
7. KoreID whitepaper and enrolment doctrine.
8. LICK ingress signing doctrine.
9. Bond of Honour operating code.
10. KoreChain evidence anchoring guidance.

## 11. Closing Statement

The Identity, Signing and Access Practitioner credential is awarded only where
the candidate can defend every admission, denial, suspension, and restoration as
an evidence-bound sovereign act. Precision outranks convenience throughout.