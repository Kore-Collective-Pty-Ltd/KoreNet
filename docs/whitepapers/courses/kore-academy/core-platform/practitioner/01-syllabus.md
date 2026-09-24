# Kore Academy — Core Platform — Practitioner (KN-P-CP) — Syllabus

## 1. Abstract

This syllabus fixes the institutional boundary of the Kore Academy Core
Platform Practitioner credential (reference `KN-CM-KA-CP-P-001`, cover code
`KN-P-CP`). It names the sovereign doctrines the candidate must operationalise,
the subsystems they must be able to pilot unassisted inside a live Kore Nation
corridor, and the evidentiary envelope they must deposit into the Bond of
Honour ledger before their credential is issued by the Kore Collective
(Pty) Ltd (Reg. 2020/118214/07).

The Practitioner level of the Core Platform track sits between the Associate
(doctrinal grounding) and the Engineer (subsystem design and hardening). A
Practitioner is expected to run the sovereign gateway — `KoreNet.API`, the
`KoreOrchestrator` saga engine, the `KoreVault` custody surface, `RailSync`
with its four-state APO spendability pipeline, and the `LICK` signing layer —
under live corridor pressure, without instructor supervision, for ten
consecutive contact weeks. They are not yet authorised to re-architect any
of these subsystems, but they are authorised to dispatch, arbitrate, escalate,
and close corridor transactions end-to-end, including the LICK-signed ingress,
the PACS.008 submission envelope, the `IdempotencyTicket` de-duplication
handle, the double-anchored KoreChain receipt, and the OmniView drift
reconciliation.

The credential is regulatory-grade. Successful candidates are entered on the
Kore Nation operator roster, are counter-signed into the Bond of Honour as
`BoH-CP-P-<cohort>-<ordinal>`, are assigned a sovereign corridor quota, and
are expected to hold their LICK operator key for twenty-four months before
mandatory re-attestation. The credential may be revoked by the Bond Court on
receipt of a substantiated Honour breach dossier.

## 2. Sovereign Pillars

1. **Fail-closed ingress.** No instruction enters the Kore Nation without a
   LICK-signed envelope, a KoreID persona certificate, and a corridor-valid
   entitlement token. The `FailClosedInterceptor` middleware in
   `KoreNet.API` halts any request that cannot satisfy all three, emits a
   `policy.denied` event on KorePulse, and deposits a rejection anchor on
   KoreChain.
2. **APO spendability ladder.** The four canonical APO states
   `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` defined in
   `RailSync.Module/Services/UniversalVisibilityService.cs` are not
   aspirational. They are the only lawful progression of institutional
   liquidity across a sovereign corridor; no balance is permitted to skip a
   state, and no balance is permitted to regress without a signed
   `SentinelIntervention`.
3. **Rail dispatcher supremacy.** Rail selection across SWIFT, RTGS, CBDC and
   the Bitcoin–Fiat relay is the sole prerogative of the `RailDispatcher`
   engine; a Practitioner may propose a rail but may not mutate the
   `CorridorManifest` that governs which rails are permitted per
   jurisdiction, asset class and counterparty.
4. **Entitlement-aware gateway.** The `GatewayPolicyScope` triple
   `(entitlement, rail, corridor)` must be evaluated on every ingress; a
   mismatch between the KoreID persona's entitlement set and the rail
   requested on the envelope is a fail-closed condition, not a warning.
5. **Evidence brokerage discipline.** Every cleared corridor transaction
   yields an `EvidenceBroker` artefact — a chained ISO 20022 PACS.008
   originator message, the correspondent PACS.002 acknowledgement, the
   MT103 mirror when required, the KoreChain inclusion proof, and the
   OmniView drift vector — and that pack is the only lawful artefact that
   closes a corridor instruction.
6. **Active-active sovereignty.** The Core Platform runs on the
   `ActiveActiveTopology` managed by Azure Traffic Manager health probes
   across the `akskoreneet` and sovereign-region clusters. A Practitioner
   must be capable of performing a controlled regional handover without
   loss of UETR continuity or APO state.
7. **Honour over throughput.** Bond of Honour discipline takes precedence
   over queue pressure. A Practitioner who suppresses a fail-closed event
   to meet an SLA is not a Practitioner; they are a Bond Court defendant.
8. **Replay is a right, not a burden.** Every sovereign hop emits a
   `GatewayTelemetry` span, every envelope is retained in the
   `ReplayLedger`, and every Practitioner must be able to reconstruct a
   closed corridor transaction bit-identically on demand.

## 3. Credential Identification

| Field | Value |
|---|---|
| Credential code | `KN-P-CP` |
| Long reference | `KN-CM-KA-CP-P-001` |
| Programme | Kore Academy (`kore-academy`) |
| Track | Core Platform (`core-platform`, code `CP`) |
| Level | Practitioner (`practitioner`, code `P`) |
| Granting body | Kore Collective (Pty) Ltd, Reg. 2020/118214/07 |
| Issuing faculty | Kore Academy Core Platform Faculty, under the Sovereign Examinations Board |
| Validity window | Twenty-four months from the date of counter-signature into the Bond of Honour |
| Re-attestation cadence | Annual sovereign corridor refresh (see §9) |
| Honour instrument | Bond of Honour `BoH-CP-P-<cohort>-<ordinal>` |
| Credential format | PDF/A-3 certificate with embedded KoreChain inclusion proof (NIST FIPS 180-4, ISO 19005-3) |
| Registered venue | Kore Academy Sovereign Corridor, `akskoreneet` cluster, `kore-academy-corridor-practitioner-cp` namespace |
| Programme tagline | *Sovereign gateway, orchestration, and APO spendability pipeline.* |

## 4. Positioning & Prerequisites

The Core Platform Practitioner credential is positioned as the operational
authority credential for the sovereign gateway plane. It licenses the holder
to pilot LICK-signed corridors, orchestrate the transfer saga lifecycle,
arbitrate APO state transitions, and close corridor transactions with
evidentiary integrity.

### 4.1 Prerequisites

1. **Associate credential in the Core Platform track** (`KN-A-CP`) — or an
   approved cross-walk from the Role Family programme (e.g. `KN-R-TO-A` —
   Transfer Operator Associate — when the role holder has Core Platform
   surface exposure of at least eighteen months).
2. **Twelve months of supervised logged corridor time** evidenced by
   cosigned KoreID entitlement scopes and Sentinel `CASE_OPEN` dossiers.
3. **Active LICK operator handle** under the candidate's KoreID, registered
   in Azure Key Vault `koreconfigsa` with a validated HMAC-SHA256 envelope
   fingerprint.
4. **Clean Honour record** — no unresolved `BondCourtDossier` referral in
   the preceding twenty-four months.
5. **Pre-enrolment briefing by the Sovereign Corridor Convenor**, recorded
   into the candidate's enrolment jacket with a signed PACS.008 briefing
   receipt.

### 4.2 Cross-walks

| Source credential | Accepted subject to |
|---|---|
| `KN-A-CP` — Core Platform Associate | No additional bridging. |
| `KN-A-DLT` — KoreChain-DLT Associate | Must complete the Core Platform Associate bridging handbook (two-week assignment, `KN-CM-KA-CP-BRIDGE-A-001`). |
| `KN-R-TO-A` — Transfer Operator Associate | Must provide eighteen months' Core Platform surface exposure and pass the APO pipeline bridging exam. |
| `KN-R-CO-A` — Custody Officer Associate | Must pass the RailSync and RailDispatcher bridging labs. |
| External regulator secondment | Must present a ratified cross-walk memorandum from the Sovereign Examinations Board. |

### 4.3 Post-credential progression

- `KN-E-CP` — Core Platform Engineer — subsystem design authority.
- `KN-X-CP` — Core Platform Architect — track doctrine authority.
- `KN-SA-CP` — Core Platform Sovereign Auditor — audit supremacy.

## 5. Learning Outcomes

Each outcome is identified as `LO-CP-P-<nn>`, carries a Bloom-level tag, and
is anchored to a concrete KoreNet subsystem. The fifteen-outcome floor
required by AUTHORING_BRIEF §4.1 is exceeded; this syllabus fixes eighteen
outcomes.

### LO-CP-P-01 — Pilot LICK-signed ingress end-to-end. *(Apply)*

On completion the candidate produces, signs, submits and verifies a
PACS.008 envelope through `KoreNet.API` using the `LICK` HMAC-SHA256
operator handle, observes the `FailClosedInterceptor` pipeline passing all
five validation stages (`SovereignHeader`, `GatewayPolicyScope`,
`EntitlementBinding`, `CorridorManifest`, `ReplayLedger` de-dup), and
deposits the resulting `EvidenceBroker` pack to the Bond of Honour jacket.

### LO-CP-P-02 — Arbitrate APO state transitions. *(Analyse)*

The candidate arbitrates the four APO transitions on a live corridor
balance — `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` — using
`RailSync.Module.Services.UniversalVisibilityService`, records the
attesting LICK signature at each hop, and can name the rail-rail evidence
(PACS.002, MT900, KoreChain inclusion, PASA node-desk crossing) that
promotes each state.

### LO-CP-P-03 — Compose a sovereign corridor manifest fragment. *(Apply)*

The candidate authors a `CorridorManifest` YAML fragment declaring a
jurisdiction × rail × asset-class triple, submits it through the manifest
review workflow, and receives a counter-signature from the Sovereign
Corridor Convenor before the fragment is merged into the live manifest.

### LO-CP-P-04 — Operate the RailDispatcher deterministically. *(Apply)*

The candidate invokes `RailDispatcher` with a corridor-bound request,
observes the deterministic rail selection, interprets the
`CorridorManifest` filters that shaped the decision, and records the
`IdempotencyTicket` emitted for the dispatch.

### LO-CP-P-05 — Compose and verify the SubmissionEnvelope. *(Apply)*

The candidate constructs a valid `SubmissionEnvelope` carrying the ISO
20022 PACS.008 framing for a supported corridor, verifies its LICK
signature, its SovereignHeader, and its EntitlementBinding, and submits
it through the sovereign gateway without compensating saga.

### LO-CP-P-06 — Drive the KoreOrchestrator saga lifecycle. *(Apply)*

The candidate dispatches a canonical transfer saga through
`KoreOrchestrator`, observes each compensating step, interprets the
`OrchestratorCompensationLog`, and closes the saga by reconciling the
APO state at `SPENDABLE` with the posted KoreVault balance.

### LO-CP-P-07 — Mount a controlled regional handover. *(Analyse)*

The candidate executes a controlled handover between `akskoreneet`
regional clusters using `ActiveActiveTopology`, maintains UETR
continuity, preserves `IdempotencyTicket` uniqueness across the
handover, and verifies the drift vector in OmniView.

### LO-CP-P-08 — Inspect the ReplayLedger. *(Analyse)*

The candidate extracts a `ReplayLedger` slice for a closed corridor
instruction and demonstrates bit-identical replay against the
`Fabric.Data` persistence dump, satisfying the deterministic-replay
covenant enforced by KoreChain.

### LO-CP-P-09 — Read Sentinel dual-enum state. *(Understand)*

The candidate reads and interprets the two Sentinel enums — the
twelve-state `TransactionState` (`CREATED..FROZEN`) from
`Sentinel.Module/Enums/SentinelEnums.cs` and the tier-escalation
`SentinelState` (`CASE_OPEN..ERROR_REQUIRES_HUMAN`) from
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` — and can articulate
why there is no `LEGAL_HOLD` member and how the FROZEN-with-external-
authority lift pattern is used in lieu of one.

### LO-CP-P-10 — Execute the BreakGlassProcedure. *(Apply)*

The candidate invokes the quorum-gated `BreakGlassProcedure` against a
deliberately locked corridor balance, observes the Sentinel escalation
ladder, records the quorum receipt, and reverses the procedure when the
incident is closed.

### LO-CP-P-11 — Audit the EvidenceBroker. *(Analyse)*

The candidate audits a candidate `EvidenceBroker` pack, identifies
missing chained receipts, flags absent KoreChain inclusion proofs, and
composes a `BondCourtDossier` referral where warranted.

### LO-CP-P-12 — Sign into the OpenTelemetry span discipline. *(Apply)*

The candidate enriches `GatewayTelemetry` spans with the canonical
sovereign tags (`kore.unit.transfer`, `kore.rail`, `kore.corridor`,
`kore.koreid`, `kore.entitlement`), validates the emission pipeline into
the `kore-otel-collector` aggregator, and interprets the resulting
Prometheus traces.

### LO-CP-P-13 — Implement IdempotencyTicket discipline. *(Apply)*

The candidate retransmits a corridor instruction under simulated rail
flap and demonstrates that the `IdempotencyTicket` de-duplicates the
retransmission without double-movement of funds.

### LO-CP-P-14 — Operate the SovereignHeader lifecycle. *(Apply)*

The candidate constructs a `SovereignHeader`, binds the persona, device,
policy hash and replay nonce, signs the header with LICK, and verifies
its propagation across the gateway, orchestrator and settlement hops.

### LO-CP-P-15 — Reconcile five-layer drift. *(Analyse)*

The candidate reconciles the drift vector between the edge ledger
(KoreNet.API), the core ledger (Fabric.Data), the vault ledger
(KoreVault), the chain ledger (KoreChain) and the rail ledger
(RailSync/GBCC) using OmniView, and brings the drift score to zero
without unauthorised manual adjustment.

### LO-CP-P-16 — Defend against replay. *(Analyse)*

The candidate interprets a replay attempt in the `ReplayLedger`,
confirms the `FailClosedInterceptor` rejection, and composes the
replay-defence dossier for Sentinel.

### LO-CP-P-17 — Observe PSD2 / PSD3 strong-customer-authentication posture. *(Apply)*

The candidate demonstrates that the `GatewayPolicyScope` enforces
PSD2/PSD3 SCA on every consumer-facing corridor hop, identifies the
authentication elements accepted by the KoreID persona, and maps them
to the three SCA categories (knowledge, possession, inherence).

### LO-CP-P-18 — Defend the Bond of Honour. *(Evaluate)*

The candidate, under viva conditions, defends a credential-threatening
scenario — an SLA breach, a suppressed fail-closed event, a premature
promotion of APO state — and articulates the Bond Court escalation
pathway in sovereign prose.

## 6. Topic Canon

The track runs through twelve numbered topics. Each topic names the
anchor subsystem, the real classes or endpoints, and the sovereign
doctrine being drilled.

### 6.1 Sovereign gateway ingress
- 6.1.1 `KoreNet.API` ingress surface, the `api.korenet.cloud`,
  `hooks.korenet.cloud`, and `api.internal.korenet.cloud` hostnames, and
  the ASP.NET Core middleware order that enforces fail-closed ingress.
- 6.1.2 `LICK` HMAC-SHA256 signing envelope, envelope header shape, and
  the Azure Key Vault RSA-4096 key-family binding.
- 6.1.3 `KoreID` persona certificate verification, scope resolution, and
  the `CitizenOnly | Operator | SovereignAuthority` hierarchy.
- 6.1.4 `FailClosedInterceptor` pipeline ordering and the deny-emit-
  anchor sequence.
- 6.1.5 `SovereignHeader` composition, binding and verification.

### 6.2 Corridor routing
- 6.2.1 `CorridorManifest` YAML shape and the jurisdiction × rail ×
  asset-class triple.
- 6.2.2 `RailDispatcher` deterministic decision tree and the four
  supported rails: SWIFT, RTGS, CBDC relay, Bitcoin–Fiat relay.
- 6.2.3 `GatewayPolicyScope` triple evaluation and its interaction with
  KoreID entitlements.
- 6.2.4 Per-bank SLA bands for the active sovereign banks on the
  production manifest (FNB, ABSA, Capitec, Deutsche Bank, ABN AMRO,
  JPMorgan, Citibank, Investec, Bank ABC Zimbabwe).
- 6.2.5 Corridor downgrade and corridor exit pathways under GBCC
  authority.

### 6.3 Transfer orchestration
- 6.3.1 `KoreOrchestrator` saga model, compensating-step authoring,
  and the `OrchestratorCompensationLog`.
- 6.3.2 `SubmissionEnvelope` authoring and signature.
- 6.3.3 Saga supervision, heart-beating, and timeout escalation.
- 6.3.4 Corridor closure criteria and the terminal evidence pack.
- 6.3.5 Cross-saga arbitration for concurrent corridor instructions.

### 6.4 Custody and APO pipeline
- 6.4.1 `KoreVault` sovereign custody surface, double-anchored balance
  of record, and the encumbrance layer under `PayLockX` locks.
- 6.4.2 `ApoState` four-state transition authority under
  `UniversalVisibilityService`.
- 6.4.3 Evidence required to promote each APO state (PACS.002, MT900,
  KoreChain inclusion, PASA node-desk crossing).
- 6.4.4 APO regression, intervention authorship, and quorum authority.
- 6.4.5 KoreVault release authority and the multi-party release
  discipline.

### 6.5 RailSync and evidence
- 6.5.1 RailSync correspondent bridge, PASA node desk crossing, and the
  five-layer ledger.
- 6.5.2 `EvidenceBroker` pack composition and retention.
- 6.5.3 `ReplayLedger` authoring, retention window and audit surface.
- 6.5.4 `IdempotencyTicket` deduplication across rail flaps.
- 6.5.5 KoreChain double-anchor cadence and the external-anchor surface
  (Bitcoin `OP_RETURN`, Ethereum `AnchorContract`, TRON `AnchorTx`).

### 6.6 LICK operator discipline
- 6.6.1 LICK operator handle issuance, rotation, and revocation.
- 6.6.2 LICK signature fingerprinting and the HMAC-SHA256 envelope
  integrity check.
- 6.6.3 Azure Key Vault RSA-4096 + HMAC key-family binding and rotation
  policy.
- 6.6.4 LICK envelope replay defence under `FailClosedInterceptor`.
- 6.6.5 Operator break-glass key custody.

### 6.7 Observability plane
- 6.7.1 `GatewayTelemetry` OpenTelemetry spans, canonical tags, and
  pipeline emission to the `kore-otel-collector`.
- 6.7.2 OmniView drift plane, five-layer drift score, and reconciliation
  discipline.
- 6.7.3 SignalR push plane, the operator console, and the
  `TransferHub.cs` subscription model.
- 6.7.4 Prometheus / Grafana dashboards and the production alerting
  ladder.
- 6.7.5 KorePulse event envelope shape and subscription discipline.

### 6.8 Active-active sovereignty
- 6.8.1 `ActiveActiveTopology` across `akskoreneet` regional clusters.
- 6.8.2 Azure Traffic Manager sovereign health probes and the controlled
  handover pattern.
- 6.8.3 UETR continuity during handover.
- 6.8.4 Cross-region replay and the deterministic replay covenant.
- 6.8.5 Sovereign regional tolerance and the partition-recovery ladder.

### 6.9 Sentinel integration
- 6.9.1 `TransactionState` (`CREATED..FROZEN`) semantics.
- 6.9.2 `SentinelState` tier escalation semantics.
- 6.9.3 `SentinelIntervention` authoring and quorum review.
- 6.9.4 `BreakGlassProcedure` composition, quorum and reversal.
- 6.9.5 `BondCourtDossier` authoring.

### 6.10 Regulatory anchors
- 6.10.1 ISO 20022 CBPR+ usage guidelines and the PACS.008 framing
  enforced by `SubmissionEnvelope`.
- 6.10.2 SWIFT Customer Security Programme (CSP) operator obligations
  mapped to KoreNet.API.
- 6.10.3 FATF Recommendation 16 (Wire Transfer Rule) and its
  propagation through the corridor manifest.
- 6.10.4 PSD2 / PSD3 strong-customer-authentication and the KoreID
  persona elements.
- 6.10.5 BIS Principles for Financial Market Infrastructures and the
  active-active posture.

### 6.11 Sovereign defence
- 6.11.1 Replay defence: `ReplayLedger` discipline and
  `IdempotencyTicket` uniqueness.
- 6.11.2 Fail-closed defence: `FailClosedInterceptor` five-stage check.
- 6.11.3 Entitlement defence: `GatewayPolicyScope` triple enforcement.
- 6.11.4 Corridor defence: `CorridorManifest` counter-signature
  discipline.
- 6.11.5 Honour defence: Bond Court escalation.

### 6.12 Practitioner ethics
- 6.12.1 Bond of Honour framing and the counter-signature discipline.
- 6.12.2 Suppression of fail-closed events as a sovereign crime.
- 6.12.3 Premature APO promotion as a sovereign crime.
- 6.12.4 Unauthorised manifest mutation as a sovereign crime.
- 6.12.5 The Practitioner's duty of candour before Sentinel.

## 7. Assessment Architecture

| Component | Weight | Pass band | Distinction band | Sitting |
|---|---|---|---|---|
| Written paper (Mock-Exam canon) | 45% | 65% overall | 82% overall | Invigilated, three hours |
| Laboratory corridor | 40% | Per-exercise pass in every L-0N | Distinction on L-07, L-08, L-10 | Sovereign corridor, ten sessions |
| Viva case defence | 15% | Panel majority | Panel unanimity | Two hours, sovereign panel of three |
| **Overall** | **100%** | **65%** | **82%** | — |

A candidate must pass every band individually; a failure in any band is a
failure of the credential. A Practitioner is not permitted to carry a failed
band into credential issuance.

### 7.1 Appeal process

An appeal is lodged with the Sovereign Examinations Board within fifteen
sovereign business days of result notification. The appeal jacket must
include the original evidence envelope, a written statement, and the
counter-signature of the candidate's sponsoring instructor. The appeal is
heard by a panel of three sovereign examiners, none of whom sat on the
original panel. The appeal outcome is final.

### 7.2 Academic integrity

Suppression of fail-closed events in the lab corridor, fabrication of
KoreChain inclusion proofs, or impersonation of a KoreID persona during a
viva is treated as a Bond of Honour breach and is referred directly to the
Bond Court under `BondCourtDossier` `BCD-AI-<cohort>-<ordinal>`.

## 8. Evidence Envelope

The Practitioner deposits the following artefacts into their Bond of Honour
jacket. Each artefact is LICK-signed, KoreChain-anchored, and retained for
the statutory seven-year Kore Nation audit window.

1. **LICK signing audit** — every LICK signature issued by the candidate
   during the credential window, fingerprinted and chained.
2. **Runbook excerpts** — the ten lab exercises `L-01..L-10`, each with
   the full sovereign command output, `EvidenceBroker` pack, and
   `ReplayLedger` anchor.
3. **Signed postmortems** — any corridor incident the candidate was
   assigned during the window, with the signed Sentinel dossier.
4. **Corridor manifest fragments** — every `CorridorManifest` fragment the
   candidate authored, with the Convenor's counter-signature.
5. **Evidence packs** — a minimum of fifteen closed corridor transactions
   with complete `EvidenceBroker` packs.
6. **Chain anchors** — the `KoreChain` inclusion proofs for every
   evidence pack, with the Merkle path to the external Bitcoin /
   Ethereum anchor.
7. **Honour attestations** — the candidate's counter-signature into the
   Bond of Honour, and the Convenor's counter-counter-signature.

Retention: seven sovereign years (Kore Nation audit window). Destruction
requires a Sovereign Auditor release order.

## 9. Re-attestation Cadence

| Cadence | Content | Trigger |
|---|---|---|
| Annual sovereign corridor refresh | Twelve-hour sovereign corridor refresh drill, revalidating the candidate's LICK operator handle, RailDispatcher muscle memory, and APO arbitration. | Calendar — year-end plus sixty sovereign business days. |
| Biennial credential re-attestation | Full credential re-attestation against the live syllabus, including a fresh mock exam and a live viva case. | Credential expiry (twenty-four months). |
| Incident-triggered re-attestation | Targeted re-attestation on the subsystem involved in a sovereign incident. | Signed Sentinel dossier. |
| Honour-triggered re-attestation | Targeted re-attestation plus a Bond Court review. | Unresolved Honour breach referral. |

An Honour breach escalation path is `BondCourtDossier → Sovereign Examinations
Board → Kore Nation Operator Quorum → Kore Collective (Pty) Ltd`. The
credential may be suspended, qualified, or revoked at any point in the path.

## 10. References

1. `docs/whitepapers/koreacademy.md` — Kore Academy constitutional charter.
2. `docs/whitepapers/korechain-certification.md` — KoreChain-DLT credential
   framework and cross-walks.
3. `docs/whitepapers/korenet-certification-roles.md` — Role Family
   constitutional charter.
4. `docs/whitepapers/korenet-api.md` — KoreNet.API sovereign gateway
   whitepaper (KN-WP-001).
5. `docs/whitepapers/korevault.md` — KoreVault institutional custody
   whitepaper (KN-WP-004).
6. `docs/whitepapers/korechain.md` — KoreChain double-anchored ledger
   whitepaper (KN-WP-002).
7. `docs/whitepapers/sentinel.md` — Sentinel.Module enforcement posture.
8. `docs/whitepapers/lick.md` — LICK signing envelope whitepaper.
9. `docs/whitepapers/koreorchestrator.md` — KoreOrchestrator saga engine
   whitepaper.
10. `docs/whitepapers/omniview.md` — OmniView drift plane whitepaper.
11. ISO 20022 Payments Messaging (CBPR+ usage guidelines), SWIFT, 2023.
12. SWIFT Customer Security Programme (CSP) Customer Security Controls
    Framework, current version.
13. FATF Recommendation 16 (Wire Transfer Rule), including interpretive
    note, Financial Action Task Force.
14. Regulation (EU) 2015/2366 (PSD2) and the draft Regulation on Payment
    Services (PSD3) strong-customer-authentication provisions.
15. Bank for International Settlements, *Principles for Financial Market
    Infrastructures* (CPMI-IOSCO), 2012.
16. NIST FIPS 180-4, Secure Hash Standard.
17. NIST SP 800-52 Rev. 2, Guidelines for TLS configuration.
18. IETF RFC 9380, Hashing to Elliptic Curves.
19. ISO 19005-3 (PDF/A-3), long-term archiving for institutional
    certificates.
20. Microsoft Azure Key Vault reference documentation (RSA-4096 key
    family, HMAC key family, HSM-backed protection).

## 11. Closing Statement

The Core Platform Practitioner is not a title. It is a sovereign
commitment. The credential holder carries the gateway, the orchestrator,
the custody surface and the APO pipeline of the Kore Nation on their
shoulders for the duration of their watch. They are expected to fail
closed, to sign every envelope, to honour every Bond, and to defend every
corridor. When they do, the Kore Nation honours them in return, and their
name is entered on the sovereign operator roster until the credential
expires or the Honour Ledger decides otherwise.
