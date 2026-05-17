# IFICH — Sovereign international financial integration clearing house with violation detection and cross-border clearing discipline

**Publication.** KN-WP-101 · Core Platform · International Clearing
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

IFICH is the international financial integration clearing house
of the Kore Nation. It is the module that clears cross-border
cycles across the sovereign jurisdictions (ZA, US, EU, UK, AE,
SG, HK, JP), screens every cycle against the sovereign violation
taxonomy (sanctions, corridor breach, quota overrun, counterparty
restriction, jurisdictional embargo), and publishes the
per-jurisdiction disclosure lens to the paired regulator on every
cycle close.

IFICH is ceremony-closed on disputes. No inter-participant
dispute is resolved by ad-hoc reconciliation; every dispute is
filed through the DisputeCeremonyBroker, assembled under a
ceremony-specific quorum (drawn from the jurisdictions party to
the dispute), and published as a signed resolution envelope
anchored on KoreChain. The violation engine operates in
two phases: a screen against the named violation taxonomy at
accumulation time, and a second screen against the LICK-sealed
netting rule envelope at cycle close. A cycle with a
rule-envelope drift above the configured bound is held and
replayed before close.

IFICH is paired with SettlementClearing (clearing substrate),
GBCC (correspondent governance), KoreOracle (sanctions list
feed), KoreLedger (posting substrate), CorridorManagement
(corridor scope), LICK (rule-envelope sealing),
RegulatoryGateway (per-jurisdiction lens), PaymentFinality
(cycle-close crystallisation), Sentinel (violation escalation),
KoreAudit (cycle + dispute retention) and KoreChain (anchor
plane). It operates under the Kore Society Sovereign DAO
Cooperative's international-clearing mandate, with the
Sovereign Operator accountable for violation detection, cycle
integrity and dispute ceremony.

This white paper defines, in sovereign institutional terms, the constitutional role of IFICH inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *IFICH operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

IFICH carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| International Integration | Single clearing surface across international corridors |
| Violation Detection | Every cycle screened against the sovereign violation taxonomy |
| Cross-Border Clearing | Multi-jurisdiction netting with per-jurisdiction quorum |
| Dispute Ceremony | Disputes resolved under a sovereign ceremony, not ad-hoc |
| Sovereign Disclosure | Per-jurisdiction regulator lens on every cycle |
| Anchored Cycles | Every cycle close anchored on KoreChain |

## 3. Scope & Positioning

**IFICH is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | International Integration, Violation Detection, Cross-Border Clearing, Dispute Ceremony, Sovereign Disclosure, Anchored Cycles |
| Primary flow | Admit → Accumulate → Screen → Clear → Disclose |
| Upstream dependencies (authoritative sources) | SettlementClearing, GBCC, KoreOracle, KoreLedger, CorridorManagement, LICK |
| Downstream consumers (authoritative sinks) | RegulatoryGateway, PaymentFinality, Sentinel, KoreAudit, OmniView, KoreChain |
| Regulatory classification | CPMI-IOSCO PFMI Principle 13, CPMI-IOSCO PFMI Principle 18, FATF Recommendation 16 |

**IFICH is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

IFICH is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 IFICHService

**Role.** Authoritative clearing orchestrator.

Admits participants, accumulates obligations, runs the violation screen, clears the cycle, and publishes the per-jurisdiction disclosure lens. Lives in `IFICH.Module/Services/IFICHService.cs`.

### 4.2 ViolationEngine

**Role.** Violation taxonomy screen.

Screens each cycle against the sovereign violation taxonomy (sanctions, corridor breach, quota overrun, counterparty restriction, jurisdictional embargo); implemented in `IFICH.Module/Services/ViolationEngine.cs`.

### 4.3 ParticipantAdmissionBroker

**Role.** Participant admission.

Admits international participants under a per-jurisdiction quorum envelope (SARB, Fed, ECB, FCA, MAS, HKMA) anchored on KoreChain.

### 4.4 ObligationAccumulator

**Role.** Cycle accumulator.

Collects multilateral obligations keyed by `(jurisdiction, corridor, counterparty)`, maintains a hash-chained obligation tape, and surfaces per-participant running exposure.

### 4.5 CrossBorderNettingEngine

**Role.** Multi-jurisdiction netter.

Applies the per-corridor netting policy to the accumulated tape; per-jurisdiction netting rules are LICK-sealed and anchored; a mismatch between the rule envelope and the observed netting output holds the cycle.

### 4.6 DisputeCeremonyBroker

**Role.** Dispute ceremony.

Receives dispute filings, assembles the sovereign dispute ceremony quorum, and publishes the resolution envelope; no dispute resolves outside a ceremony.

### 4.7 PerJurisdictionLens

**Role.** Disclosure composer.

Composes per-jurisdiction regulator lenses on every cycle close; publication is scheduled under each regulator's declared cadence and anchored on publication.

### 4.8 IFICHGrpcService

**Role.** gRPC surface.

Exposes `AdmitParticipant`, `AccumulateObligation`, `CloseCycle`, `FileDispute`, `ExportLens` with mutual-TLS 1.3 and LICK-signed envelopes.

### 4.9 CycleAnchor

**Role.** Anchor plane.

Submits every cycle-close envelope and dispute-resolution envelope to KoreChain (plus the BTC + ETH triple anchor) within the declared cadence.

### 4.99 Operational Flow

The canonical operational flow of IFICH is:

**Admit → Accumulate → Screen → Clear → Disclose**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

IFICH exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Close a clearing cycle (gRPC)

```proto
rpc CloseCycle(CycleCloseRequest) returns (CycleReceipt);

message CycleCloseRequest {
  string cycle_id = 1;           // ifich-2026q2-eur-us-za
  string window_id = 2;          // 2026-04-19T15:00:00Z
  repeated string jurisdictions = 3;  // ZA | US | EU | UK | AE | SG | HK | JP
  string netting_rule_binding = 4;    // LICK-sealed rule envelope handle
  string operator_kid = 5;
}

message CycleReceipt {
  string cycle_id = 1;
  string window_id = 2;
  string clear_hash = 3;
  string violation_report_hash = 4;
  repeated string per_jurisdiction_lens_hashes = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp closed_at = 7;
}
```

### 5.2 File a dispute (JSON)

```json
POST /v1/ifich/dispute/file
Authorization: Bearer <ifich-participant-token>

{
  "dispute_id": "disp-20260419-3a1b2c4d5e6f7a8b9c0d1e2f3a4b5c6d",
  "cycle_id": "ifich-2026q2-eur-us-za",
  "filing_participant_kid": "kid:participant_eurobank_de",
  "counterparty_kid": "kid:participant_southafrica_za",
  "grounds": "Observed netting output differs from LICK-sealed rule envelope by 0.08% on the ZAR leg.",
  "evidence_pack": "ref://koreaudit/pack/disp-20260419-3a1b2c4d",
  "ceremony_quorum": ["kid:ifich_gov_za", "kid:ifich_gov_de", "kid:ifich_gov_us"]
}
```

### 5.3 Per-jurisdiction lens export (CLI)

```bash
ifich export-lens \
    --cycle ifich-2026q2-eur-us-za \
    --window 2026-04-19T15:00:00Z \
    --jurisdiction EU \
    --report /var/evidence/ifich/lens-eu.json
```

## 6. Security & Compliance

Security in IFICH is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised IFICH client | Every caller is bound to a KoreID persona certificate; International Financial Integration Clearing House refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The IFICH.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a IFICH envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a IFICH envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a IFICH surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The IFICH.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate IFICH outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the IFICH ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 13 | Participant-default rules and procedures |
| CPMI-IOSCO PFMI Principle 18 | Access and participation requirements |
| FATF Recommendation 16 | Wire-transfer transparency |
| SOC 2 Type II | Clearing-cycle integrity |
| ISO 27001 Annex A.13 / A.18 | Communications and compliance |

### 6.4 Fail-Closed Posture

IFICH is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

IFICH is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Cycle close latency p99 | ≤ 2.5 s | window cut → clear-hash |
| Violation-detection recall | ≥ 99.5% | against sovereign violation taxonomy |
| Per-jurisdiction disclosure coverage | 100% | every cycle has per-jurisdiction lens |
| Anchor cadence adherence | 100% | every IFICH envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | IFICH refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **IFICH ingress saturation.** Scale the IFICH.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **IFICH anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **IFICH policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **IFICH quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **IFICH drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `ifich_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `ifich_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `ifich_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `ifich_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `ifich_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `IFICH — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.ifich.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| IFICH envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| IFICH quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| IFICH drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| IFICH regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| IFICH runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of IFICH is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — ifich namespace |
| Namespace | ifich-prod |
| Runtime | .NET 10 (`IFICH.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/ifich:v1.0.0-g5388ff1f4beb |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 ifich-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

IFICH holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| SettlementClearing | Clearing substrate |
| GBCC | Correspondent governance |
| KoreOracle | Sanctions list feed |
| KoreLedger | Posting substrate |
| CorridorManagement | Corridor scope |
| LICK | Rule-envelope sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RegulatoryGateway | Per-jurisdiction lens |
| PaymentFinality | Cycle-close crystallisation |
| Sentinel | Violation escalation |
| KoreAudit | Cycle + dispute retention |
| OmniView | Clearing dashboards |
| KoreChain | Cycle + dispute anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of IFICH. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| International Integration | A standing sovereign commitment of IFICH — single clearing surface across international corridors. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Violation Detection | A standing sovereign commitment of IFICH — every cycle screened against the sovereign violation taxonomy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Border Clearing | A standing sovereign commitment of IFICH — multi-jurisdiction netting with per-jurisdiction quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dispute Ceremony | A standing sovereign commitment of IFICH — disputes resolved under a sovereign ceremony, not ad-hoc. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Disclosure | A standing sovereign commitment of IFICH — per-jurisdiction regulator lens on every cycle. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchored Cycles | A standing sovereign commitment of IFICH — every cycle close anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of IFICH. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Accumulate | A declared step in the canonical operational flow of IFICH. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Screen | A declared step in the canonical operational flow of IFICH. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Clear | A declared step in the canonical operational flow of IFICH. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Disclose | A declared step in the canonical operational flow of IFICH. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within IFICH. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to settlementclearing | A versioned, signed, policy-bound interface with settlementclearing. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to gbcc | A versioned, signed, policy-bound interface with gbcc. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to regulatorygateway | A versioned, signed, policy-bound interface with regulatorygateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by IFICH falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in IFICH is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

IFICH is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

## 9d. Jurisdictional Reach

IFICH operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by IFICH produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'ifich' — originating module identifier |
| `transition` | Named flow stage (see §4.99) |
| `actor.korekoid` | KoreID signer certificate thumbprint |
| `actor.persona` | Persona class (institutional, sovereign, etc.) |
| `actor.entitlement` | Entitlement token reference |
| `payload.hash` | SHA-256 over canonical payload |
| `policy.binding` | Policy binding reference (LICK-signed) |
| `corridor` | Corridor slug (e.g. `swift.mt103`) |
| `timestamp.utc` | RFC 3339 UTC timestamp (±50ms of network) |
| `signature.lick` | HMAC-SHA256 over canonical envelope |
| `anchor.korechain.tx` | KoreChain transaction ID |
| `anchor.external` | Bitcoin / Ethereum / TRON anchor refs |

Auditors, regulators, and authorised counterparties receive envelopes through the OmniView export plane under entitlement. Exports are themselves LICK-signed, KoreID-bound, anchored on KoreChain, and *replayable* — an auditor cannot receive an envelope and then have its contents silently changed. If any field on an envelope is subsequently disputed, the on-chain anchor is the authoritative reference.

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by IFICH in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised IFICH client

**Adversary intent.** An actor attempts the following against IFICH: caller impersonates an authorised ifich client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; International Financial Integration Clearing House refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The IFICH.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ifich.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a IFICH envelope in transit or at rest

**Adversary intent.** An actor attempts the following against IFICH: tampering with a ifich envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ifich.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a IFICH envelope

**Adversary intent.** An actor attempts the following against IFICH: counterparty denies consuming or producing a ifich envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ifich.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing IFICH from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in IFICH. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to IFICH over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

IFICH performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Accumulate.**

IFICH performs the `accumulate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Screen.**

IFICH performs the `screen` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Clear.**

IFICH performs the `clear` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Disclose.**

IFICH performs the `disclose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for IFICH are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-IFI-01 | Missed violation in cycle screen | Catastrophic | Two-phase screen (ViolationEngine + CrossBorderNettingEngine) + regulator lens audit + Sentinel; residual Low. |
| RR-IFI-02 | Unauthorised participant admission | High | Per-jurisdiction quorum envelope + certificate pinning; residual Low. |
| RR-IFI-03 | Dispute resolved outside ceremony | High | DisputeCeremonyBroker hard-requirement + ceremony-quorum anchor; residual Low. |
| RR-IFI-04 | Rule envelope vs netting output drift | High | CrossBorderNettingEngine hold-on-drift + cycle replay; residual Low. |
| RR-IFI-05 | Per-jurisdiction lens publication miss | Medium | PerJurisdictionLens scheduler + watchdog + governance escalation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Cycle close latency p99 | ≤ 2.5 s | window cut → clear-hash |
| Violation-detection recall | ≥ 99.5% | against sovereign violation taxonomy |
| Per-jurisdiction disclosure coverage | 100% | every cycle has per-jurisdiction lens |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 13 — Participant-default rules and procedures
- CPMI-IOSCO PFMI Principle 18 — Access and participation requirements
- FATF Recommendation 16 — Wire-transfer transparency
- SOC 2 Type II — Clearing-cycle integrity
- ISO 27001 Annex A.13 / A.18 — Communications and compliance
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `IFICH.Module/Services/IFICHService.cs` — clearing orchestrator
- KoreNet internal: `IFICH.Module/Services/ViolationEngine.cs` — violation taxonomy screen
- KoreNet internal: `GBCC.Module` — correspondent governance
- KoreNet internal: `SettlementClearing.Module` — clearing substrate

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-101.*
