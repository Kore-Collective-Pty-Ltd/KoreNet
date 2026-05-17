# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Student Handbook

## 1. Abstract

This handbook addresses the engineering layer of the Kore sovereign identity
plane. It treats `KoreID`, `LICK`, the auth plane, and the KoreChain anchor as a
single design surface whose purpose is to prevent ambiguous authority from ever
becoming executable authority.

## 2. Sovereign Pillars

1. Design must preserve replayable evidence.
2. Fail-closed behaviour must survive degraded dependencies.
3. Recovery paths must be explicit, bounded, and testable.
4. Identity engineering must expose its own blind spots.
5. No control redesign is complete without a retention model.

## 3. Historical and Doctrinal Context

Engineers inherit a runtime where weak identity handling can affect every
downstream rail and every corridor. Kore doctrine therefore treats identity
control engineering as infrastructure engineering. The correct design question is
never only whether a request can be authenticated, but whether the resulting
authority can be replayed, defended, and lawfully withdrawn.

At Engineer tier the work is no longer limited to operating within doctrine. The
candidate must preserve doctrine when systems drift, caches split, devices fail,
or operator pressure pushes recovery paths wider than the original authority.
The question is whether the design remains bounded under failure, not whether it
looks elegant during normal flow.

This tier therefore exists to stop convenience engineering from becoming hidden
constitutional change. A narrow denial path, explicit rollback, traceable
revocation, and retrievable evidence trail are design requirements, not optional
hardening after the fact.

## 4. Module Deep-Dive

### 4.1 KoreID

Purpose: named sovereign identity and lifecycle control.

Named components: `KorePassport`, `PersonaBinding`, `RoleClaimSchema`,
`ResolveContext`, `SovereignReattestation`, `HonourLedger`.

Data model: persona ID, claim set hash, corridor bindings, device bindings,
attestation state, honour state, issuance and expiry dates, and restoration
conditions. Retention follows seven-year minimum for assessment and operational
terminal events, longer where Bond Court matters apply.

Interfaces: persona review, entitlement resolution, re-attestation workflows,
and honour-state updates.

State posture: engineers must preserve lineage through suspension and
restoration. When linked to sanctions, freezing, or value-holding events, they
must read `TransactionState` and `SentinelState` correctly, noting `FROZEN = 12`
and the absence of `LEGAL_HOLD`.

Security posture: primary threats are ambiguous ownership, claim inflation,
drifted binding, and silent restoration.

Operational posture: every lifecycle transition needs telemetry, compensating
path review, and recovery drills.

### 4.2 LICK

Purpose: sign bounded authorship and policy state at ingress.

Named components: `LICK Signing Envelope`, `HSMBindingCertificate`,
`SovereignHeader`, request hash, policy hash, replay nonce.

Data model: signer handle, validity window, hash set, counterparty, device
reference, corridor, verification output. Retention must preserve both failed
and successful terminal verification events.

Interfaces: ingress verification, operator diagnostics, and replay refusal logs.

Security posture: nonce reuse, policy drift, stale timestamps, and partial log
suppression are key risks. HMAC-SHA256 remains the service floor; RSA-4096 HSM
custody is the sovereign high-assurance ceiling.

### 4.3 KoreNet.API auth plane

Purpose: convert evidence into a bounded decision before execution.

Named components: auth middleware, entitlement resolver, corridor policy gate,
replay refusal path, denial logger, evidence export hook.

Data model: request actor, policy version, corridor, segment, behavioural score,
decision code, escalation flag.

Security posture: auth-plane suppression is a direct constitutional risk because
it erases reviewability.

### 4.4 KoreChain evidence anchor

Purpose: immutable anchoring for material identity evidence.

Named components: anchor transaction, proof retrieval, hash manifest, storage
pointer, faculty verification path, archive link.

Operational posture: anchoring must complete for major denials, restoration
events, assessment artefacts, and any incident used in a defended postmortem.

## 5. Cross-Module Flows

1. New persona issuance with device attestation and first corridor scope.
2. Revocation propagation through auth-plane caches and denial packs.
3. Device compromise, suspension, re-attestation, and partial restoration.

### 5.1 Engineering Review Method

For each redesign or defect analysis, candidates should record:

1. The disqualifying defect.
2. The hardening principle.
3. The proving test.
4. The evidence and retention consequence.
5. The rollback or bounded recovery path.

This keeps the engineering answer doctrinal rather than cosmetic.

### 5.2 Bounded Recovery Rule

Recovery may restore lawful capability, but it must never widen authority beyond
the original grant or obscure how later review reconstructs the decision.

## 6. Regulatory and Standards Anchors

FIPS 140-3 anchors custody assurance. RFC 5280 governs certificate and
revocation reasoning. NIST SP 800-63-3 and ISO/IEC 29115 shape assurance levels.
eIDAS v2 informs the sovereignty interpretation of trusted signature handling.

### 6.1 Revocation as Propagation Discipline

Revocation matters because sovereignty fails the moment one decision surface
continues admitting a capability another surface has already withdrawn.

### 6.2 Retention as Engineering Requirement

Retention matters because redesigns are incomplete when failure cannot later be
replayed, defended, and reviewed from the artefacts alone.

### 6.3 Telemetry as Constitutional Visibility

Telemetry matters because silent suppression is not an observability bug alone;
it is a direct erosion of reviewable authority.

## 7. Concept Catalogue

`VelocityGuard` is the behavioural anomaly detector shaping trust review.
`RevocationManifest` is the unified revocation surface. `BreachRubric` is the
severity grammar linking conduct to operational consequence. `ZeroTrustIssuance`
is the principle that no new credential may be created without bounded review.

### 7.1 Working Vocabulary Candidates Must Defend

Candidates should use terms such as `fail-closed`, `split-brain revocation`,
`bounded recovery`, `policy-hash rollover`, `retention consequence`, and
`rollback path` precisely. Fuzzy terms usually predict weak redesign.

## 8. Worked Exemplars

1. Designing safe policy-hash rollover without misusing old envelopes.
2. Recovering from device compromise with preserved evidence.
3. Narrowing corridor scope during restoration after re-attestation.
4. Reconstructing a replay attempt from logs and proof anchors.
5. Engineering a denial pack that survives regulator review.

### 8.1 Exemplar Review Pattern

Each exemplar should be read in this order:

1. The decisive defect.
2. The hardening principle.
3. The proving test.
4. The evidence consequence.
5. The rollback or residual risk.

## 9. Common Pitfalls and Corrective Doctrine

1. Engineering for uptime while weakening fail-closed behaviour.
2. Treating cache invalidation as operational detail instead of authority logic.
3. Designing restoration paths broader than the original grant.
4. Logging too little to prove why a denial occurred.
5. Mixing external directory identity with sovereign authority.
6. Forgetting retention fields in design reviews.
7. Assuming chain anchoring can be deferred indefinitely.
8. Ignoring Sentinel implications during identity incidents.
9. Automating high-risk re-attestation decisions.
10. Measuring latency but not propagation safety.

The corrective doctrine is consistent: preserve fail-closed behaviour, bind
recovery to explicit authority limits, keep denial and revocation evidence
replayable, and prove the redesign under degraded conditions before calling it
safe.

## 10. Reporting Standard

Engineer reports should explain the decisive defect, the hardening principle,
how the fix is proven, and what evidence the redesign preserves. Strong reports
are exact, test-backed, rollback-aware, and explicit about residual risk.

Minimum report structure:

1. Defect and failure domain.
2. Hardening principle.
3. Proving test and expected evidence.
4. Recovery or rollback boundary.
5. Residual risk and verification trigger.

## 11. Exam Preparation Map

Prepare each learning outcome with one design explanation, one failure mode, and
one evidentiary consequence. The exam favours candidates who can describe the
entire recovery path, not just the control trigger.

Candidates should also expect pressure on why a redesign is bounded, how it
fails safely, and what proof would show that the fix remains constitutionally
trustworthy under load or partial outage.

## 12. Reading List

1. IAS Engineer syllabus.
2. KoreID doctrine.
3. LICK doctrine.
4. Auth-plane design notes.
5. Bond of Honour code.
6. KoreChain proof guidance.
7. NIST SP 800-63-3.
8. RFC 5280.
9. FIPS 140-3.
10. ISO/IEC 29115.

## 13. Closing Statement

Identity engineering on Kore is the craft of building trustworthy boundaries
that remain reviewable when pressure, drift, and failure arrive together.