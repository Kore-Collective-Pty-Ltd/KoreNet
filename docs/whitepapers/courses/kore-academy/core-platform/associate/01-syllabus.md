# Kore Academy — Core Platform — Associate (KN-A-CP) — Syllabus

## 1. Abstract

This syllabus defines the sovereign institutional course of study for the
Kore Academy Core Platform Associate credential (`KN-CM-KA-CP-A-001`,
candidate notation `KN-A-CP`). The credential certifies that its holder
possesses doctrinal grounding and applied literacy in the Kore Nation
sovereign gateway, the KoreOrchestrator command surface, the KoreVault
custody envelope, the RailSync settlement plane, and the LICK signing
fabric. It is the first formal entry point into the Core Platform track
of the Kore Academy ladder and the prerequisite credential for the Core
Platform Practitioner programme.

The Associate credential is positioned as the sovereign equivalent of an
institutional graduate diploma in payments engineering. It is not a
familiarisation course, it is not a vendor certification, and it is not
an HR competency badge. The candidate emerges able to read a
LICK-signed envelope by hand, narrate the four states of the APO
spendability pipeline (`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`)
without prompt, identify which Sentinel `TransactionState` value any
transaction is in from its envelope, recognise a malformed ISO 20022
PACS.008 fragment by inspection, and describe the active-active AKS
posture of the production deployment without consulting notes.

The course is authored from the production codebase and the sovereign
operating doctrine ratified by the Kore Collective (Pty) Ltd
(Reg. 2020/118214/07). It is taught against the live `akskoreneet` AKS
cluster topology, the `Sentinel.Module/Enums/SentinelEnums.cs`
`TransactionState` enum, the `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`
`SentinelState` enum, the `RailSync.Module/Services/UniversalVisibilityService.cs`
`ApoState` enum, the LICK HMAC-SHA256 signing envelope contract, and the
ISO 20022 CBPR+ messaging usage guideline that governs every cross-border
hop of the Kore Nation rails.

The artefact pack for this credential consists of six instruments — this
syllabus, the Student Handbook, the Laboratory Corridor Runbook, the
Mock Examination Bank, the Case Defence Scenarios, and the Instructor
Facilitator Guide. Together they constitute the full sovereign teaching
record. The candidate is required to deposit evidence against every
assessment instrument; a credential is awarded only when the Board of
Examiners is satisfied that the evidence envelope satisfies all rubric
dimensions defined in this document and the assessment instruments.

## 2. Sovereign Pillars

1. Fail-closed ingress — no instruction enters the Kore Nation without
   a LICK-signed envelope, a KoreID persona certificate, and a
   corridor-valid entitlement triple resolved by the gateway policy
   engine.
2. APO state machine literacy — every Associate articulates the four
   states `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` and the
   evidence required for each promotion, citing
   `RailSync.Module/Services/UniversalVisibilityService.cs` as canon.
3. Rail-aware orchestration — every settlement intent is dispatched
   onto the correct sovereign rail (SWIFT, RTGS, CBDC, Bitcoin–Fiat
   relay) by the `RailDispatcher`, with corridor manifests gating
   asset-class and jurisdiction.
4. Evidence brokerage — every rail receipt (PACS.008, MT103, GPI gCCT)
   is normalised, signed, and double-anchored to KoreChain through the
   `EvidenceBroker` before any APO promotion is attempted.
5. Active-active sovereign posture — the candidate operates with the
   knowledge that the gateway and orchestrator are deployed across
   regional AKS clusters under a Traffic Manager sovereign health
   probe, and that no individual region is permitted to be a single
   point of sovereign failure.
6. Bond of Honour discipline — every action taken inside the corridor
   is bound to the candidate's Kore Nation Bond of Honour and the
   accompanying Honour Ledger; reckless or dishonest manoeuvres are
   adjudicated by the Bond Court.
7. Codebase fidelity — concepts are taught from the production codebase
   and sovereign operating doctrine, not from analogies. Where a class,
   enum, endpoint, or middleware exists in the repository, it is named
   in full.

## 3. Credential Identification

| Field | Value |
|-------|-------|
| Credential code | `KN-A-CP` |
| Reference | `KN-CM-KA-CP-A-001` |
| Programme | Kore Academy |
| Track | Core Platform (`CP`) |
| Track slug | `core-platform` |
| Level | Associate |
| Granting body | Kore Collective (Pty) Ltd, Reg. 2020/118214/07, acting as the constitutional registrar of the Kore Nation Academy |
| Issuing seal | Kore Nation Academy Seal, countersigned by the Board of Examiners (Core Platform chamber) |
| Validity window | 24 months from date of issue |
| Re-attestation cadence | Bi-annual (every 12 months) abbreviated re-attestation; full re-issue at month 24 |
| Bloom ceiling | Understand / Apply |
| Contact hours | 90 |
| Self-study hours | 120 |
| Duration | 6 weeks (intensive) or 12 weeks (extended evening) |
| Credential publication path | `docs/whitepapers/courses/kore-academy/core-platform/associate/` |

The credential code follows the canonical Kore Academy pattern of
`KN-<level-code>-<track-code>`, where the level code `A` is drawn from
`LEVELS["associate"]["code"]` in `docs/whitepapers/build/courses/curriculum.py`
and the track code `CP` is drawn from `Track.code` for the Core Platform
track in the same file. The reference identifier `KN-CM-KA-CP-A-001`
encodes Kore Nation (`KN`), Course Material (`CM`), Kore Academy (`KA`),
Core Platform (`CP`), Associate (`A`), revision 001.

## 4. Positioning & Prerequisites

### 4.1 Positioning

The Associate credential is the sovereign-grade entry credential for the
Core Platform track. It establishes the literacy floor required to
participate in any production-adjacent corridor work for KoreNet.API,
KoreOrchestrator, KoreVault, RailSync, or LICK. It is not a substitute
for, and does not bestow, any operating entitlement on the production
gateway; the credential is a prerequisite for entitlement requests, not
the entitlement itself.

The credential cross-walks to the following adjacent tracks for shared
foundational coverage:

- Identity, Signing & Access (`IAS`) — the LICK envelope module is
  shared; an Associate Core Platform candidate has a 35% credit toward
  the IAS Associate written paper.
- Settlement & Treasury (`ST`) — the APO pipeline module is shared; a
  35% credit applies in the same direction.
- Vault & Custody (`VC`) — the KoreVault deep-dive in the Core Platform
  handbook covers approximately 40% of the VC Associate handbook.
- Operations & Reliability (`OR`) — the active-active topology module is
  shared; a 30% credit applies.

A KN-A-CP holder also satisfies the *role-family literacy* requirement
for the Operator and Reconciler role families in
`docs/whitepapers/korenet-certification-roles.md`.

### 4.2 Prerequisites

| # | Prerequisite | Source of truth |
|---|--------------|-----------------|
| 1 | KoreID enrolment at `CitizenOnly` tier or higher, with active KorePassport | `docs/whitepapers/koreid.md` §4 (KorePassport tiers) |
| 2 | Numeracy and written English at institutional tertiary level (NQF 6 / EQF 5 equivalent) | Board of Examiners admission policy |
| 3 | A serviceable laptop or workstation capable of running the Kore Nation sandbox client (~8 GB RAM, x86_64 or arm64, modern browser) | Lab Corridor Runbook §3 |
| 4 | A signed Bond of Honour fragment recognising Kore Nation Academy jurisdiction and the Honour Ledger | `docs/whitepapers/koreacademy.md` §3 |
| 5 | Acceptance of the Kore Nation Code of Conduct for the Academy corridor | `docs/whitepapers/koreacademy.md` §11 |
| 6 | No active sanction on the Honour Ledger | Sentinel sovereign attestation event `Honour.SanctionAbsent` |
| 7 | Evidence of two contact-hour orientation sessions completed (`KN-O-OR`) — waivable on Board of Examiners discretion for candidates with prior payments engineering experience | Kore Academy admissions chamber |

A candidate who does not yet hold KoreID enrolment may be conditionally
admitted under a 14-day grace window, but must complete enrolment before
sitting any lab exercise that touches the sandbox corridor.

### 4.3 Cross-walks for credit transfer

| Inbound credential | Bridges to KN-A-CP coverage of … | Credit ceiling |
|--------------------|----------------------------------|----------------|
| ISO 20022 / SWIFT CBPR+ practitioner credential (vendor or institutional) | Topic 7 (ISO 20022 messaging) | 25% |
| FATF Travel Rule certificate (vendor or institutional) | Topic 9 (Compliance interlock) | 15% |
| Cloud Native Computing Foundation Certified Kubernetes Administrator (CKA) | Topic 11 (Active-active topology) | 15% |
| Prior signed sovereign incident postmortem ratified by the Sentinel chamber | Lab L-09 (Incident response) | Direct evidence credit |

All credit transfers require Board of Examiners ratification and are
recorded against the candidate's Honour Ledger so the chain of credit
remains auditable.

## 5. Learning Outcomes

The candidate, on award of the credential, is certified as able to do
the following. Each outcome is identified, Bloom-tagged, and anchored to
a real KoreNet subsystem.

| ID | Bloom | Outcome |
|----|-------|---------|
| LO-CP-A-01 | Remember | Recall the four canonical states of the APO spendability pipeline (`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`) and the source file `RailSync.Module/Services/UniversalVisibilityService.cs` from which the `ApoState` enum is published. |
| LO-CP-A-02 | Understand | Explain in sovereign institutional language why KoreNet.API enforces a fail-closed posture at the edge, and how the `FailClosedInterceptor` ASP.NET middleware participates in that enforcement on every ingress. |
| LO-CP-A-03 | Understand | Describe the LICK HMAC-SHA256 signing envelope contract, including the canonical request body, the `X-LICK-Signature` header, and the role of Azure Key Vault HSM-backed key families. |
| LO-CP-A-04 | Apply | Construct, by hand or with a sovereign client, a valid LICK-signed gateway request including a `SovereignHeader`, a `UETR` UUIDv4, and an `IdempotencyTicket`. |
| LO-CP-A-05 | Apply | Issue an entitlement-aware request through the gateway and read the resulting `GatewayPolicyScope` resolution from the gateway telemetry. |
| LO-CP-A-06 | Understand | Identify, from a Sentinel envelope, which `TransactionState` (0..12, `CREATED..FROZEN`) value a transaction is in, and which `SentinelState` tier-escalation value applies. |
| LO-CP-A-07 | Apply | Read a signed `SubmissionEnvelope` (ISO 20022 PACS.008 framing) and identify the originator, beneficiary, intermediary chain, charge-bearer, and UETR. |
| LO-CP-A-08 | Apply | Operate the `RailDispatcher` from a sovereign client to dispatch a settlement intent onto the correct rail (SWIFT, RTGS, CBDC, Bitcoin–Fiat relay) given a corridor manifest. |
| LO-CP-A-09 | Understand | Describe the `EvidenceBroker` lifecycle for receipt persistence and KoreChain double-anchoring, including the role of the receipt hash and the anchor transaction reference. |
| LO-CP-A-10 | Understand | Describe the active-active AKS topology of the production deployment, including the role of the Traffic Manager sovereign health probe and the regional KoreNet.API ingress hosts. |
| LO-CP-A-11 | Apply | Execute an idempotent retry of a rail submission and demonstrate that the `IdempotencyTicket` defends against double-spend at the rail boundary. |
| LO-CP-A-12 | Understand | Articulate the role of the `CorridorManifest` in gating jurisdiction, rail, and asset-class resolution at the gateway. |
| LO-CP-A-13 | Understand | Describe the `BreakGlassProcedure` quorum-gated override sequence, the role of Sentinel as the registrar, and the sovereign cost of invocation. |
| LO-CP-A-14 | Apply | Inspect a `ReplayLedger` entry and explain why a particular envelope was re-played, what witness signed the replay, and how it is reconciled. |
| LO-CP-A-15 | Apply | Render a `GatewayTelemetry` OpenTelemetry trace for a failed request and identify the exact stage at which the failure occurred. |
| LO-CP-A-16 | Understand | Map each sovereign pillar in §2 to one or more regulatory anchors in §6 of this syllabus and describe the sovereign interpretation. |
| LO-CP-A-17 | Apply | Demonstrate a clean end-of-day evidence submission to the Board of Examiners, including a properly framed evidence envelope, runbook excerpt, and Honour Ledger affirmation. |

Outcomes LO-CP-A-01, LO-CP-A-02, LO-CP-A-03, LO-CP-A-06, LO-CP-A-07, and
LO-CP-A-16 are mandatory pass conditions — failure on any of these
outcomes is sufficient to fail the credential regardless of total mark.

## 6. Topic Canon

The course is structured into eleven institutional topics. Every topic
cites a concrete KoreNet module, class, enum, or workflow. Sub-topics
are numbered and each carries a one-sentence minimum description.

### 6.1 Topic 1 — KoreNet.API as Sovereign Gateway

1. Constitutional role of the gateway as the sole authorised ingress
   plane defined in `docs/whitepapers/korenet-api.md` §1.
2. ASP.NET Core middleware pipeline including the `FailClosedInterceptor`
   and the `LickHmacVerifier`.
3. Public hostnames `api.korenet.cloud`, `hooks.korenet.cloud`, and the
   internal-mesh `api.internal.korenet.cloud`.
4. Active-active deployment on AKS cluster `akskoreneet` in the
   `korenetprod` resource group.
5. Sovereign quiescence sequence — the gateway is first-on, last-off
   during a KORS.GoLive ignition or staged deactivation.

### 6.2 Topic 2 — LICK Signing Envelope

1. HMAC-SHA256 envelope contract and the `X-LICK-Signature` header.
2. Azure Key Vault HSM-backed key families and the rotation cadence.
3. Canonical request body — JSON canonicalisation, character encoding,
   and the requirement that no whitespace alteration changes the
   signature.
4. Replay defence — the role of the nonce, the timestamp window, and
   the `ReplayLedger`.
5. Failure envelope — the deterministic structure of a `policy.denied`
   response when the signature does not verify.

### 6.3 Topic 3 — KoreID, KorePassport, and the Sovereign Header

1. KorePassport as a sovereign verifiable credential authored against
   `docs/whitepapers/koreid.md` §3.
2. The `SovereignHeader` request header and its constituent fields —
   persona, device, geographic origin, policy hash.
3. Persona binding — how a KoreID persona is bound to a request and
   how the binding is verified.
4. Honour status check — how the `Honour.SanctionAbsent` Sentinel event
   gates ingress.
5. Persona escalation — how a persona is temporarily upgraded under a
   `BreakGlassProcedure`.

### 6.4 Topic 4 — Entitlements, Scopes, and the GatewayPolicyScope

1. The `GatewayPolicyScope` triple of (entitlement, rail, corridor) and
   how it is resolved on every ingress.
2. The entitlement graph — role, scope, rail, corridor, rail-segment,
   and the role of the KoreID entitlement registry.
3. Corridor resolution — how the `CorridorManifest` shapes the resolved
   scope.
4. Decision logging — how every scope resolution is recorded for
   sovereign audit.
5. Denial pathway — what a candidate sees when scope resolution fails.

### 6.5 Topic 5 — APO Spendability Pipeline

1. The four-state machine `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`
   and its source enum `ApoState` in
   `RailSync.Module/Services/UniversalVisibilityService.cs`.
2. Promotion evidence required for each state transition and the role
   of `EvidenceBroker`.
3. The PASA rail node-desk crossing requirement — funds may not be
   marked AVAILABLE until PASA rail settlement has crossed the node
   desk.
4. State retention — the rule that no APO state is retired until its
   evidence has been double-anchored to KoreChain.
5. Failure semantics — what happens if a PACS.002 negative
   acknowledgement arrives after a forward APO promotion attempt.

### 6.6 Topic 6 — Rail Dispatcher

1. The `RailDispatcher` deterministic rail selection engine.
2. Supported rails — SWIFT (CBPR+ MT and MX), RTGS (domestic real-time
   gross settlement systems), CBDC (central bank digital currency
   gateway), and Bitcoin–Fiat relay.
3. Corridor filters — how the `CorridorManifest` constrains rail
   eligibility per jurisdiction and asset class.
4. Fallback policy — what happens when a primary rail is unavailable
   and how a sovereign fallback is recorded.
5. Hub node connectivity — the requirement that gateway communication
   is connected to hub nodes for UETR approval visibility.

### 6.7 Topic 7 — ISO 20022 and Receipt Chaining

1. ISO 20022 PACS.008 framing emitted as a `SubmissionEnvelope`.
2. PACS.002 negative-acknowledgement and the response handling
   contract.
3. MT103 / GPI gCCT receipt contracts and the conversion to canonical
   evidence.
4. The role of the UETR (UUIDv4, 36 characters with hyphens in
   reference framing, 32 hex characters in operational framing) as the
   end-to-end propagated reference.
5. The `EvidenceBroker` chain — receipt → signed envelope → KoreChain
   anchor → reconciler stream.

### 6.8 Topic 8 — Idempotency and Replay Discipline

1. The `IdempotencyTicket` deterministic de-dup handle for retransmit.
2. Replay ledger — append-only record of every replay of an envelope.
3. Witness signatures — the cryptographic record of who replayed.
4. Idempotent retry semantics on the rail boundary.
5. Recovery from a hung rail submission — the bounded retry window and
   the role of `Sentinel.TransactionState` `IN_PROGRESS` (4) and
   `STALLED` (10).

### 6.9 Topic 9 — Compliance Interlock

1. FATF Recommendation 16 (Wire Transfer Rule) — sovereign
   interpretation in the Kore Nation gateway.
2. SWIFT CSP (Customer Security Programme) — alignment of the gateway
   posture with CSCF controls.
3. PSD2 / PSD3 strong-customer-authentication and how the LICK
   envelope satisfies it.
4. Sanctions interlock — how a sanctions-list hit triggers `policy.denied`
   at the gateway.
5. KRPT tripwire — how an unresolved Kore Risk Posture Telemetry
   tripwire halts ingress.

### 6.10 Topic 10 — Sentinel Interlock and Tier Escalation

1. The `TransactionState` enum (0..12, `CREATED..FROZEN`) in
   `Sentinel.Module/Enums/SentinelEnums.cs`.
2. The `SentinelState` tier-escalation enum
   (`CASE_OPEN..ERROR_REQUIRES_HUMAN`) in
   `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`.
3. The `FROZEN` terminal state and the FROZEN-with-external-authority
   lift pattern — there is no `LEGAL_HOLD` member.
4. The `BreakGlassProcedure` — quorum-gated override registered with
   Sentinel and recorded in the Honour Ledger.
5. The `policy.denied` KorePulse signal lifecycle and the resulting
   audit chain.

### 6.11 Topic 11 — Active-Active Topology and Reliability

1. The `ActiveActiveTopology` of regional AKS clusters under a Traffic
   Manager sovereign health probe.
2. The first-on / last-off discipline of the gateway during a
   KORS.GoLive ignition.
3. Region failover semantics — how a sovereign region is declared
   degraded.
4. The `GatewayTelemetry` OpenTelemetry span set and the reconciliation
   reporting it enables.
5. The relationship between the gateway and KoreSettlement for
   end-of-day reconciliation.

## 7. Assessment Architecture

### 7.1 Weighting

| Component | Weight | Source |
|-----------|-------:|--------|
| Written examination (Mock Exam Bank §A–§D) | 60% | `LEVELS["associate"]` in `curriculum.py` |
| Laboratory corridor performance (Lab Runbook L-01..L-10) | 30% | `LEVELS["associate"]` in `curriculum.py` |
| Viva voce (Case Defence Scenarios) | 10% | `LEVELS["associate"]` in `curriculum.py` |
| **Total** | **100%** | — |

### 7.2 Pass thresholds

| Outcome | Threshold |
|---------|----------:|
| Pass | 60% aggregate, with no mandatory outcome failed |
| Distinction | 80% aggregate, with no mandatory outcome scoring below 70% |
| Sovereign Commendation | 90% aggregate, with two case scenarios receiving panel ratification |

### 7.3 Mandatory outcomes

LO-CP-A-01, LO-CP-A-02, LO-CP-A-03, LO-CP-A-06, LO-CP-A-07, and
LO-CP-A-16 are mandatory pass conditions. A candidate may not be
awarded the credential while any mandatory outcome stands at fail,
regardless of aggregate score. A re-sit is permitted on the failed
outcome only, within 60 days of the original sitting.

### 7.4 Sitting discipline

- All written sittings are conducted in a closed sovereign room with
  webcam-enabled examination invigilation by a member of the Board of
  Examiners or a delegated invigilator.
- Lab sittings are conducted on the sandbox corridor with a sandbox
  KoreID persona issued for the day. Sandbox personas are rotated at
  end of sitting and cannot be reused across cohorts.
- Viva sittings are conducted before a panel of two examiners drawn
  from the Core Platform chamber of the Board.

### 7.5 Appeal process

1. The candidate lodges an appeal within 21 calendar days of the
   credential decision.
2. The appeal is filed against a specific assessment instrument, with
   evidence and a sovereign argument.
3. A re-marking panel (two examiners not previously involved) is
   convened by the Registrar.
4. The decision of the re-marking panel is final unless the candidate
   alleges sovereign misconduct, in which case the matter is escalated
   to the Honour Court for review.
5. All appeals are recorded on the Honour Ledger; the candidate's
   credential record is annotated with the appeal outcome.

## 8. Evidence Envelope

The candidate must deposit the following evidence into the sovereign
evidence envelope before a credential decision is made.

| Artefact | Source | Retention |
|----------|--------|-----------|
| Signed Bond of Honour fragment | Pre-admission | Honour Ledger, indefinite |
| Lab pre-flight checklist completion attestation | Lab Runbook §4 | 7 years |
| Lab L-01..L-10 evidence packets (envelope, telemetry trace, KoreChain anchor reference) | Lab Runbook §5 | 7 years |
| Mock examination written response set | Mock Exam Bank §A–§D | 7 years |
| Case defence transcript and rubric | Case Scenarios §4 | 7 years |
| End-of-course Honour Ledger affirmation | Closing | Honour Ledger, indefinite |
| Two signed worked exemplars from the handbook §8 | Handbook §8 | 5 years |
| Reconciliation excerpt for one full sandbox corridor day | Lab L-09 | 5 years |
| `policy.denied` signal capture demonstrating successful fail-closed handling | Lab L-04 | 7 years |

Retention durations are sovereign minimum; the Board of Examiners may
extend retention for any candidate who is invited into the
Practitioner pathway.

## 9. Re-Attestation Cadence

| Cadence | What is required | Trigger |
|---------|------------------|---------|
| 12 months from issue | Abbreviated re-attestation — a 30-question written paper plus one lab exercise (the Board of Examiners selects which) | Calendar trigger |
| 24 months from issue | Full re-issue — the candidate must re-sit a re-attestation pack equivalent to the original assessment, abbreviated by 40% | Calendar trigger |
| Any time | Out-of-cycle re-attestation | A material change in a sovereign pillar (e.g. a new APO state introduced, a rail retired) |
| Any time | Honour breach re-attestation | Bond Court order following a sustained breach of the Bond of Honour |

A candidate who fails to re-attest by the deadline is moved to
*lapsed* status; the credential is suspended but not revoked. A lapsed
candidate may re-attest within 90 days; after 90 days the credential is
fully revoked and the candidate must re-enrol.

### 9.1 Honour breach escalation

If a candidate's Honour Ledger records a breach during the validity
window, the following escalation applies:

1. The Sentinel chamber issues a `Honour.BreachOpened` event.
2. The credential is automatically suspended.
3. The Bond Court convenes within 10 working days.
4. The Court rules either *no breach*, *breach minor* (re-attestation
   required), *breach material* (revocation), or *breach grave*
   (revocation with permanent bar from the Core Platform track).
5. The Court ruling is recorded on the Honour Ledger and the Academy
   credential register.

## 10. References

The following references constitute the sovereign reading floor for the
credential. Numbered references align with citations elsewhere in the
artefact pack.

1. `docs/whitepapers/koreacademy.md` — Kore Academy constitutional
   whitepaper.
2. `docs/whitepapers/korechain-certification.md` — KoreChain-DLT
   certification programme whitepaper.
3. `docs/whitepapers/korenet-certification-roles.md` — KoreNet role
   family certification.
4. `docs/whitepapers/korenet-api.md` — KoreNet.API sovereign gateway
   whitepaper.
5. `docs/whitepapers/koreorchestrator.md` — KoreOrchestrator command
   surface whitepaper.
6. `docs/whitepapers/korevault.md` — KoreVault custody envelope
   whitepaper.
7. `docs/whitepapers/sentinel.md` — Sentinel monitoring chamber
   whitepaper.
8. `docs/whitepapers/lick.md` — LICK signing envelope whitepaper.
9. `docs/whitepapers/koreid.md` — KoreID persona whitepaper.
10. `docs/whitepapers/kors-golive.md` — KORS.GoLive activation
    pipeline whitepaper.
11. ISO 20022 Universal Financial Industry Message Scheme — CBPR+
    Usage Guidelines, current edition.
12. SWIFT Customer Security Controls Framework (CSCF), current
    edition.
13. FATF Recommendation 16 — Wire Transfers, with interpretive notes.
14. PSD2 (Directive (EU) 2015/2366) and PSD3 draft, with EBA
    guidelines on strong customer authentication.
15. BIS CPMI-IOSCO Principles for Financial Market Infrastructures.
16. NIST SP 800-63-3 — Digital Identity Guidelines.
17. RFC 8422 — Elliptic Curve Cryptography (ECC) Cipher Suites for TLS
    Versions 1.2 and Earlier.
18. RFC 7515 — JSON Web Signature (JWS) — referenced for canonicalisation
    discipline.
19. Sentinel.Module/Enums/SentinelEnums.cs — `TransactionState` enum
    (`CREATED..FROZEN`).
20. KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs — `SentinelState`
    enum (`CASE_OPEN..ERROR_REQUIRES_HUMAN`).
21. RailSync.Module/Services/UniversalVisibilityService.cs — `ApoState`
    enum (4-state pipeline).
22. Sovereign Code of Conduct for Kore Academy candidates,
    `docs/whitepapers/koreacademy.md` §11.
23. Honour Ledger sovereign operating doctrine.
24. Bond of Honour template, `docs/whitepapers/koreacademy.md` §3.
25. Active-Active AKS topology design note (sovereign internal
    publication, references the `akskoreneet` cluster topology).

## 11. Closing Statement

The Kore Academy Core Platform Associate credential is the sovereign
floor of literacy on the Kore Nation gateway, orchestrator, custody, and
rail-dispatch surfaces. It is awarded by the Kore Collective (Pty) Ltd
under the constitutional registrar role granted by the Kore Nation
Academy charter. Its holders are bound to the Kore Nation Bond of
Honour and may not invoke the credential outside the sovereign domains
in which it is recognised. The award is the beginning of a multi-year
pathway through Practitioner, Engineer, Architect, and Sovereign Auditor
levels, and is the constitutional gateway to entitlement issuance on
production rails.
