# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Syllabus

## 1. Abstract

This syllabus defines the Kore Academy Identity, Signing and Access Engineer
credential. The engineer tier authorises subsystem design, hardening, and
failure analysis across `KoreID`, `LICK`, the `KoreNet.API` auth plane, and the
KoreChain evidence anchor. Candidates are expected to move beyond operating
existing doctrine and into shaping secure implementation patterns that preserve
bounded authority, reviewable denial, and sovereign recovery.

## 2. Sovereign Pillars

1. Engineers may redesign controls only where evidence preservation improves.
2. Cryptographic strength is necessary but still subordinate to bounded policy.
3. The auth plane must fail closed under latency, drift, and partial outage.
4. Restoration workflows must be narrower and better evidenced than the failure.
5. Identity engineering is constitutional infrastructure, not convenience tooling.
6. Replay, revocation, and recovery paths must all be deterministic.

## 3. Credential Identification

| Field | Value |
|---|---|
| Credential code | `KN-E-IAS` |
| Reference | `KN-CM-KA-IAS-E-001` |
| Programme | Kore Academy |
| Track | Identity, Signing and Access |
| Level | Engineer |
| Granting body | Kore Collective (Pty) Ltd, Reg. 2020/118214/07 |
| Validity window | 24 months |
| Re-attestation cadence | Annual plus incident-triggered redesign review |
| Contact hours | 210 |
| Self-study hours | 300 |
| Written weight | 35% |
| Lab weight | 45% |
| Viva weight | 20% |
| Pass threshold | 70% |
| Distinction threshold | 85% |

## 4. Positioning and Prerequisites

The engineer tier positions the holder as the design authority for operational
identity controls and their recovery paths.

1. Practitioner credential in the same track.
2. Twenty-four months combined Associate and Practitioner tenure.
3. Two signed production incident postmortems on identity or signing controls.
4. Active sovereign handle under governed custody.
5. No unresolved Bond Court censure.

## 5. Learning Outcomes

### LO-IAS-E-01 — Design a hardened persona lifecycle. *(Create)*

The candidate designs issuance, suspension, restoration, and expiry handling for
`KorePassport` and linked persona records without losing historical evidence.

### LO-IAS-E-02 — Engineer a resilient LICK verification path. *(Create)*

The candidate improves envelope validation under latency and partial dependency
failure while preserving fail-closed behaviour.

### LO-IAS-E-03 — Model entitlement resolution failure domains. *(Evaluate)*

The candidate maps how `EntitlementGraph` and `ResolveContext` can fail and
proposes safe compensating controls.

### LO-IAS-E-04 — Design device binding recovery. *(Create)*

The candidate designs a recovery workflow for compromised or rotated devices that
restores authority only after new attestation evidence is complete.

### LO-IAS-E-05 — Engineer revocation propagation. *(Create)*

The candidate designs revocation flows ensuring CRL, OCSP, and sovereign events
reach every decision surface before stale authority can be exercised.

### LO-IAS-E-06 — Build replay-safe identity admission. *(Create)*

The candidate engineers nonce, validity, and envelope reuse protections that are
observable and testable under load.

### LO-IAS-E-07 — Design Honour-linked control outcomes. *(Evaluate)*

The candidate links operational control outcomes to `HonourLedger` transitions in
a way that preserves proportionality and auditability.

### LO-IAS-E-08 — Produce regulator-grade denial packs. *(Create)*

The candidate designs evidence packaging that survives technical, legal, and
sovereign review.

### LO-IAS-E-09 — Integrate KoreChain proof retention. *(Apply)*

The candidate integrates critical identity evidence with chain anchoring and
archive retrieval rules.

### LO-IAS-E-10 — Analyse Sentinel interaction. *(Analyse)*

The candidate explains how identity incidents intersect `TransactionState`,
`SentinelState`, and value-holding actions without inventing nonexistent states.

### LO-IAS-E-11 — Secure auth-plane telemetry. *(Create)*

The candidate engineers telemetry that exposes drift, suppression attempts, and
recovery lag without leaking privileged material.

### LO-IAS-E-12 — Design re-attestation automation boundaries. *(Evaluate)*

The candidate determines what may be automated and what must remain human-gated
in `SovereignReattestation`.

### LO-IAS-E-13 — Engineer policy-hash change safety. *(Create)*

The candidate designs a change path preventing valid old envelopes from being
misapplied to new policy reality.

### LO-IAS-E-14 — Harden PersonaBinding with external directory linkage. *(Create)*

The candidate protects `PersonaBinding` to Azure AD persona objects from drift,
duplication, and ambiguous ownership.

### LO-IAS-E-15 — Author an identity incident postmortem. *(Create)*

The candidate authors a root-cause analysis that ties subsystem failure to
evidence gaps, doctrinal impact, and corrective engineering changes.

## 6. Topic Canon

1. Persona lifecycle engineering.
2. LICK verification architecture.
3. Entitlement and ResolveContext internals.
4. Device attestation recovery design.
5. Revocation propagation architecture.
6. Replay and nonce hardening.
7. Honour-linked operational controls.
8. KoreChain evidence anchoring.
9. Sentinel interaction patterns.
10. Telemetry, observability, and suppression resistance.

## 7. Assessment Architecture

Written 35%, lab 45%, viva 20%. Minimum pass is 70% overall, distinction 85%.
Appeals require the submitted design artefacts and marking references.

## 8. Evidence Envelope

Candidates submit a design dossier, incident postmortem, lab artefacts, proof
anchors, and one defended remediation plan with retention metadata.

## 9. Re-attestation Cadence

Engineers re-attest annually and after any major redesign of issuance, recovery,
or revocation logic that changes sovereign risk posture.

## 10. References

1. FIPS 140-3.
2. RFC 5280.
3. NIST SP 800-63-3.
4. ISO/IEC 29115.
5. eIDAS v2 trust-service materials.
6. KoreID doctrine.
7. LICK doctrine.
8. Bond of Honour operating code.
9. KoreChain anchoring guidance.
10. Sentinel enum references.

## 11. Closing Statement

The engineer credential is awarded only where the candidate can design identity
controls that remain bounded, observable, and sovereign under stress.