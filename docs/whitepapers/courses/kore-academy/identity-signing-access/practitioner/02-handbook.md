# Kore Academy — Identity, Signing and Access — Practitioner (KN-P-IAS) — Student Handbook

## 1. Abstract

This handbook is the institutional text for practitioners operating the Kore
sovereign identity plane. It explains how `KoreID`, `LICK`, the auth plane of
`KoreNet.API`, and the KoreChain signing anchor combine to admit or deny action
with reviewable precision. The practitioner is expected to operate these
controls under live corridor pressure and leave an evidence trail that survives
faculty review, regulator inspection, and Bond Court challenge.

## 2. Sovereign Pillars

1. Named identity outranks implied session trust.
2. Signing authority is bounded by context, policy, and time.
3. Revocation must move faster than convenience.
4. Device proof is part of authority, not an optional add-on.
5. Denial and suspension are protected constitutional outcomes.
6. Honour state changes must be linked to concrete evidence.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation built a sovereign identity plane

The Kore Nation cannot base corridor authority on weak notions of login state or
ambient trust. Cross-rail value movement, regulated settlement, and sovereign
audit require named actors, governed devices, explicit entitlements, and a
signature frame that can be replayed and reviewed long after the event.

### 3.2 Sovereign posture

The posture of the identity plane is fail-closed, reviewable, and corridor
bound. `KoreID` supplies named persona facts, `LICK` proves bounded authorship,
the auth plane of `KoreNet.API` resolves authority through policy, and
KoreChain supplies immutable anchoring for critical evidence. This means the
identity plane is not an accessory to runtime; it is the constitutional gate of
runtime.

### 3.3 Failure modes this track exists to guard against

The most important failure modes are identity drift, stale signing handles,
cross-corridor privilege bleed, revocation lag, and operator attempts to use a
technically valid signature to bypass a policy denial. The practitioner must
recognise all five quickly and must never substitute intuition for evidence.

## 4. Module Deep-Dive

### 4.1 KoreID

#### 4.1.1 Purpose and charter

`KoreID` establishes named sovereign identity, persona lineage, and credential
validity. Its charter is to prove who is acting, under what credential, on what
device, and within what corridor constraints.

#### 4.1.2 Named components

1. `KorePassport`
2. `PersonaBinding`
3. `RoleClaimSchema`
4. `ResolveContext`
5. `SovereignReattestation`
6. `HonourLedger`

#### 4.1.3 Data model and retention

Core fields include persona identifier, KorePassport serial, corridor scope,
role claim set, device fingerprint, issuance time, expiry time, re-attestation
status, and honour state. Issuance and denial records are retained for seven
years; breach-linked records follow the Bond Court retention standard.

#### 4.1.4 Public interfaces

Practitioners typically work with the persona review API, entitlement resolution
endpoints, and re-attestation submission workflow exposed through the auth plane
and faculty operations surfaces.

#### 4.1.5 State handling

KoreID state must align with the wider sovereign runtime. When identity actions
intersect Sentinel review, practitioners must interpret `TransactionState`
including `FROZEN = 12`, and must remember there is no `LEGAL_HOLD` state.
Where value movement is implicated, APO remains the only lawful spendability
ladder: `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`.

#### 4.1.6 Security posture

KoreID depends on verifiable credential discipline, strict claim schemas,
Key Vault backed custody for higher-assurance handles, and bounded issuance.
Threats include spoofed devices, stale claim material, privilege escalation, and
re-attestation bypass.

#### 4.1.7 Operational posture

Practitioners are expected to review identity drift daily, process queued
re-attestation events on schedule, and escalate any unresolved lineage gap
before corridor service begins.

### 4.2 LICK

#### 4.2.1 Purpose and charter

`LICK` provides the ingress signing envelope. Its charter is to prove that a
request body, policy hash, and caller facts were bound together deliberately and
within a valid time window.

#### 4.2.2 Named components

1. `LICK Signing Envelope`
2. `HSMBindingCertificate`
3. `SovereignHeader`
4. Canonical body hash
5. Policy hash binding
6. Validity window metadata

#### 4.2.3 Data model and retention

Essential fields include envelope identifier, request hash, signer handle,
counterparty name, validity start, validity end, policy hash, replay nonce, and
verification result. Failed verification events are retained as long as the
associated denial dossier remains active.

#### 4.2.4 Public interfaces

Practitioners verify LICK through the gateway admission path and the associated
operations tools that surface envelope verification output and replay refusal.

#### 4.2.5 State handling

A LICK envelope is either admissible or inadmissible, but its consequence may
extend into Sentinel or corridor suspension workflows. Practitioners must
therefore map verification failures to the right downstream evidentiary path.

#### 4.2.6 Security posture

The service floor is HMAC-SHA256. Higher-assurance sovereign signatures may rely
on RSA-4096 under HSM custody. Threats include nonce reuse, policy hash drift,
header-body mismatch, and expired validity windows.

#### 4.2.7 Operational posture

Operators must verify time sync, handle freshness, and denial trace capture on
every live corridor day. LICK reuse or silent bypass is always a major incident.

### 4.3 KoreNet.API auth plane

#### 4.3.1 Purpose and charter

The auth plane of `KoreNet.API` turns identity and signature evidence into a
policy decision before business execution begins.

#### 4.3.2 Named components

1. Auth middleware pipeline
2. Entitlement resolver
3. Corridor policy gate
4. Replay refusal path
5. Denial logger
6. Evidence export hook

#### 4.3.3 Data model and retention

Practitioners care about request identity, resolved scope, corridor name,
rail-segment binding, policy version, denial reason, and evidence pointer.
Admission and denial metadata are retained as part of the corridor audit trail.

#### 4.3.4 Public interfaces

The main interface is the authenticated gateway request path, accompanied by
operator views showing decision traces and replay refusal outcomes.

#### 4.3.5 State handling

Every request reaches a decision state: admitted, denied, suspended pending
review, or escalated. Suspensions that touch movement of value must still align
with Sentinel and APO doctrine.

#### 4.3.6 Security posture

The auth plane must resist forged headers, claim inflation, stale policy caches,
and denial suppression. Reviewability is a core security property here.

#### 4.3.7 Operational posture

Operators monitor denial ratios, replay rates, attestation drift, and policy
cache freshness. When these indicators drift, corridor operation must pause.

### 4.4 KoreChain signing anchor

#### 4.4.1 Purpose and charter

KoreChain anchors critical identity evidence so that operators cannot silently
erase or rewrite high-value admission and denial events.

#### 4.4.2 Named components

1. Evidence anchor transaction
2. Inclusion proof
3. Hash manifest
4. Audit retrieval path
5. Counter-signature record
6. Retention pointer

#### 4.4.3 Data model and retention

Anchored evidence includes document hash, actor identifier, corridor reference,
decision code, timestamp, and storage pointer. Anchors are retained according to
institutional chain retention and archive standards.

#### 4.4.4 Public interfaces

Practitioners use proof lookup and anchor verification surfaces during appeals,
disciplinary review, and case defence preparation.

#### 4.4.5 State handling

The important state question is whether the evidence was anchored, confirmed,
and retrievable. Unanchored terminal evidence is an institutional defect.

#### 4.4.6 Security posture

Anchoring protects against repudiation, silent dossier edits, and loss of
evidentiary continuity between gateway action and review.

#### 4.4.7 Operational posture

Practitioners verify anchor completion for terminal assessments and serious
denials, and open an incident if the chain proof is delayed or absent.

## 5. Cross-Module Flows

### 5.1 Persona review to admission decision

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreID | Resolve persona and corridor scope | Persona record |
| 2 | DeviceAttestation | Verify attested device | Device fingerprint |
| 3 | LICK | Validate envelope and policy hash | Verification output |
| 4 | KoreNet.API auth plane | Resolve entitlement and corridor | Decision trace |
| 5 | KoreChain | Anchor terminal decision pack | Inclusion proof |

Failure modes include stale device data, contradictory corridor scope, and an
expired validity window after signature but before admission.

### 5.2 Revocation propagation flow

| Step | Module | Action | Failure risk |
|---|---|---|---|
| 1 | RevocationManifest | New CRL/OCSP event received | Delay in propagation |
| 2 | KoreID | Persona state updated | Partial lineage update |
| 3 | Auth plane | Admission requests fail-closed | Cached policy bypass |
| 4 | HonourLedger | Operator event recorded | Missing cross-reference |
| 5 | KoreChain | Revocation dossier anchored | Proof missing |

### 5.3 Re-attestation restoration flow

| Step | Module | Action | Expected outcome |
|---|---|---|---|
| 1 | KoreID | Issue re-attestation task | Candidate paused if overdue |
| 2 | DeviceAttestation | Collect fresh binding proof | New fingerprint or confirmation |
| 3 | LICK | Rebind signing handle | Fresh signed envelope |
| 4 | Auth plane | Recompute effective authority | Corridor scope restored or reduced |
| 5 | HonourLedger | Record restoration terms | Reviewable restoration entry |

## 6. Regulatory and Standards Anchors

1. FIPS 140-3 requires trustworthy cryptographic modules for signing custody.
2. eIDAS v2 informs the sovereign interpretation of qualified signature and
   trust-service discipline, even where Kore doctrine imposes stricter bounds.
3. ISO/IEC 29115 shapes assurance reasoning for identity sufficiency.
4. NIST SP 800-63-3 informs enrolment, binding, and authentication quality.
5. RFC 5280 governs certificate and revocation profile expectations.

## 7. Concept Catalogue

`KorePassport` is the sovereign verifiable credential that binds persona facts
to a named actor. `EntitlementGraph` is the directed rule surface that resolves
effective permission from multiple bounded claims. `ResolveContext` is the
runtime proof of how a decision was assembled. `VelocityGuard` is the behavioural
watcher that flags improbable cadence or geography. `RevocationManifest` unifies
CRL, OCSP, and live sovereign revocation input. `HonourLedger` is the permanent
record of honour state, breach, and restoration activity.

## 8. Worked Exemplars

### 8.1 Valid signature, denied corridor

Scenario: a correctly signed request arrives from a persona valid in Corridor A
but not Corridor B. The practitioner confirms the envelope, proves the corridor
mismatch in `ResolveContext`, denies the action, and anchors the denial pack.

### 8.2 Device drift with pending re-attestation

Scenario: the persona is valid and entitled, but the registered device
fingerprint changed. The practitioner pauses the action, initiates
`SovereignReattestation`, and records why convenience cannot override drift.

### 8.3 Revoked certificate still cached by a client

Scenario: a client presents a recently revoked credential. The practitioner
shows the `RevocationManifest`, denies the call, and proves cache lag does not
create authority.

### 8.4 Honour breach scoring

Scenario: an operator repeatedly retries requests after explicit denial. The
practitioner scores the behaviour through `BreachRubric`, escalates to Bond
Court review, and ties each retry to preserved evidence.

### 8.5 Restored authority after re-attestation

Scenario: a suspended persona completes re-attestation. The practitioner checks
fresh device proof, refreshes signing authority, narrows one corridor scope, and
records the restoration terms in `HonourLedger`.

## 9. Common Pitfalls and Corrective Doctrine

1. Confusing signature validity with policy sufficiency. Corrective doctrine: verify policy separately every time.
2. Treating device binding as optional. Corrective doctrine: no attested device, no authority.
3. Accepting cached claims after revocation. Corrective doctrine: revocation outranks cache.
4. Overlooking corridor-specific restrictions. Corrective doctrine: authority is corridor-bound.
5. Failing to capture denial evidence. Corrective doctrine: a denial without evidence is incomplete.
6. Restoring access without signed re-attestation. Corrective doctrine: restoration must be explicit.
7. Using operator memory instead of `ResolveContext`. Corrective doctrine: decisions must be reproducible.
8. Ignoring behavioural anomalies. Corrective doctrine: suspicious cadence requires review.
9. Treating Honour state as separate from access. Corrective doctrine: conduct and authority are linked.
10. Leaving critical events unanchored. Corrective doctrine: anchor terminal evidence on KoreChain.

## 10. Exam Preparation Map

LO-IAS-P-01 through LO-IAS-P-05 map heavily to mock-exam short answers and the
first half of the laboratory corridor. LO-IAS-P-06 through LO-IAS-P-10 dominate
scenario questions and viva cases. LO-IAS-P-11 through LO-IAS-P-15 should be
prepared through evidence inspection and structured oral defence.

## 11. Reading List

1. IAS Practitioner syllabus.
2. KoreID doctrine paper.
3. LICK ingress signing note.
4. Bond of Honour operating code.
5. KoreChain evidence anchoring note.
6. NIST SP 800-63-3.
7. RFC 5280.
8. FIPS 140-3.
9. ISO/IEC 29115.
10. eIDAS v2 trust-service material.
11. Device attestation runbook.
12. Revocation response playbook.
13. Entitlement graph schema note.
14. ResolveContext operator guide.
15. Faculty appeals doctrine memo.

## 12. Closing Statement

The Practitioner handbook teaches one constitutional lesson repeatedly: the
Kore Nation admits action only where identity, device, entitlement, signing, and
honour facts agree. Everything else must be denied, paused, or escalated.