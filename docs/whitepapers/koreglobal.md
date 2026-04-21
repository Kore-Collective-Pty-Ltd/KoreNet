# KoreGlobal — Sovereign cross-corridor global-reach orchestrator and regulator-visible atlas

**Publication.** KN-WP-071 · Core Platform · Global Reach
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreGlobal is the sovereign cross-corridor orchestrator of the
Kore Nation. It is the single module that reasons over the
full corridor lattice, composing cross-corridor routing plans
between any admitted pair of sovereign corridors — ZAR–USD,
USD–EUR, EUR–GBP, GBP–JPY, ZAR–AED, AED–SGD, SGD–CNY and every
other pair under a live KoreNation treaty. KoreGlobal does not
itself move value; it composes the plan that FX, RTGSConnector,
SettlementClearing and the clearing rails then execute against
a single threaded UETR.

Every routing plan is governed by the sovereign posture of the
originating and receiving jurisdictions. KoreGlobal consumes
posture feeds from RegulatoryGateway and CorridorManagement,
the sovereign rate envelope from KoreOracle and FX, and the
reachability posture from RailSync. A plan that would bridge
into an unreachable corridor, outside the sovereign rate envelope,
or into a jurisdiction under a quorum-signed freeze is rejected
at compose time — it does not reach the rails. Every admitted
plan is hash-linked into the KoreGlobal atlas and anchored on
KoreChain, BTC and ETH before dispatch, so that any regulator
asking how a cross-corridor leg was composed receives a
reproducible, anchor-backed answer.

KoreGlobal is paired with CorridorManagement (corridor definition),
FX (currency bridging), KoreOracle (rate envelope and list feed),
RTGSConnector (central-bank rails), RegulatoryGateway (jurisdiction
posture), Sentinel (incident escalation on corridor events),
KoreLedger (plan posting) and PaymentFinality (crystallisation).
It operates under the Kore Society Sovereign DAO Cooperative's
international-reach mandate, with the Sovereign Operator
accountable for route discipline, envelope adherence and
anchor-backed disclosure.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreGlobal inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreGlobal operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreGlobal carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Cross-Corridor Mesh | Every corridor pair routed through a quorum-attested plan |
| Sovereign Posture | Per-jurisdiction posture surfaced live to governance |
| Currency Bridging | FX bridging within the sovereign rate envelope only |
| Regulator Atlas | Corridor-by-corridor regulator lens exposed to disclosure |
| UETR Atlas | Every cross-corridor leg carries the originator UETR end-to-end |
| Anchor Portability | Every cross-corridor leg anchored on the triple-chain |

## 3. Scope & Positioning

**KoreGlobal is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Cross-Corridor Mesh, Sovereign Posture, Currency Bridging, Regulator Atlas, UETR Atlas, Anchor Portability |
| Primary flow | Register → Resolve → Route → Bridge → Attest |
| Upstream dependencies (authoritative sources) | KoreID, CorridorManagement, KoreOracle, RegulatoryGateway, Sentinel |
| Downstream consumers (authoritative sinks) | FX, RTGSConnector, SettlementClearing, KoreLedger, PaymentFinality, OmniView |
| Regulatory classification | FATF R.14 / R.16, CPMI-IOSCO PFMI Principle 9, BIS Principles for Cross-Border Payments |

**KoreGlobal is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreGlobal is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreGlobalService

**Role.** Authoritative cross-corridor plan composer.

Admits a cross-corridor request, resolves the corridor pair, composes a routing plan, seals it with the sovereign quorum and dispatches it to FX / RTGSConnector / SettlementClearing. Lives in `KoreGlobal.Module/Services/KoreGlobalService.cs`.

### 4.2 GlobalService

**Role.** Jurisdictional posture engine.

Ingests posture feeds from RegulatoryGateway and CorridorManagement, composes the per-jurisdiction posture matrix and refuses plans that would bridge into a frozen jurisdiction. Lives in `KoreGlobal.Module/Services/GlobalService.cs`.

### 4.3 CorridorAtlas

**Role.** Cross-corridor routing atlas.

Maintains the authoritative corridor-pair graph with live reachability, liquidity and envelope posture; hash-linked and anchored on KoreChain at governance change.

### 4.4 PlanQuorumSeal

**Role.** Plan envelope quorum seal.

Applies the sovereign quorum seal to every admitted routing plan; plans without a quorum seal are refused at dispatch.

### 4.5 BridgeComposer

**Role.** Currency-bridging plan composer.

Composes the FX bridge legs inside the sovereign rate envelope published by KoreOracle; a plan with any bridge outside the envelope is refused at compose time.

### 4.6 RegulatorLens

**Role.** Per-jurisdiction regulator surface.

Exposes the regulator lens for each corridor pair so that RegulatoryGateway can stream posture, plan history and exception envelopes on demand.

### 4.7 AnchorPortability

**Role.** Triple-chain plan anchoring.

Anchors every admitted plan on KoreChain, BTC and ETH before dispatch; the anchor triple is retained on the plan record.

### 4.8 SentinelGate

**Role.** Incident-aware admission gate.

Consults Sentinel posture for each corridor; a plan that would cross into a corridor under incident is refused at admission.

### 4.9 KoreGlobalUetrSearchService

**Role.** UETR-indexed cross-corridor lookup.

Exposes the authoritative UETR-indexed cross-corridor search; the primary handle for OmniView, RegulatoryGateway and KoreAudit when reviewing a global leg. Lives in `KoreGlobal.Module/Services/KoreGlobalUetrSearchService.cs`.

### 4.10 EvidenceVault

**Role.** Per-plan evidence envelope.

Retains the plan, the quorum seal, the posture snapshot, the anchor triple and the dispatch receipts under the regulatory retention class; LICK-sealed before close.

### 4.99 Operational Flow

The canonical operational flow of KoreGlobal is:

**Register → Resolve → Route → Bridge → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreGlobal exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Compose a cross-corridor plan (gRPC)

```proto
rpc ComposePlan(PlanRequest) returns (PlanReceipt);

message PlanRequest {
  string uetr = 1;
  string originator_corridor = 2;        // kn-zar-za
  string receiver_corridor = 3;          // kn-usd-us
  Money amount = 4;
  string instruction_kind = 5;           // CUSTOMER | INSTITUTION | TRADE
  string originator_kid = 6;
  string beneficiary_kid = 7;
}

message PlanReceipt {
  string uetr = 1;
  string plan_id = 2;
  repeated string bridge_legs = 3;       // ordered FX bridge legs
  string envelope_rate = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp admitted_at = 6;
}
```

### 5.2 Regulator-lens query (JSON)

```json
POST /v1/koreglobal/regulator-lens
Authorization: Bearer <regulatory-token>

{
  "corridor_pair": "kn-zar-za:kn-usd-us",
  "window": {"from": "2026-04-01", "to": "2026-04-19"},
  "include_posture": true,
  "include_plans": true,
  "include_breaks": true
}
```

### 5.3 Corridor-atlas snapshot (CLI)

```bash
koreglobal atlas-snapshot \
    --corridors all \
    --include-liquidity \
    --include-envelope \
    --anchor-block 0x4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a \
    --report /var/evidence/koreglobal/atlas-snapshot.json
```

## 6. Security & Compliance

Security in KoreGlobal is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the cross-corridor surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreGlobal admission gate and logged with the attempted identity. |
| Tampering | Altered route plan payload in flight | Every route plan carries a canonical SHA-256 hash; the KoreGlobal gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed route plan | Every route plan is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of route plan evidence | KoreGlobal envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the cross-corridor surface | The KoreGlobal admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised cross-jurisdiction corridor lattice scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreGlobal gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every route plan envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF R.14 / R.16 | Money or value transfer services and wire transfers |
| CPMI-IOSCO PFMI Principle 9 | Money settlements |
| BIS Principles for Cross-Border Payments | Interoperability and jurisdictional posture |
| ISO 27001 Annex A.13 | Communications security |
| SOC 2 Type II | Jurisdictional segregation controls |

### 6.4 Fail-Closed Posture

KoreGlobal is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreGlobal is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Corridor-plan latency p95 | ≤ 180 ms | request-admit to plan-dispatch |
| Envelope-rate adherence | 100% | no bridging outside sovereign rate envelope |
| Regulator-lens freshness | ≤ 60 s | corridor posture → regulator lens |
| Cross-corridor anchor rate | 100% | every leg triple-chain anchored |
| KoreGlobal evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreGlobal anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreGlobal bridge leg stall.** A bridge leg fails to advance within its SLO; the KoreGlobal gate holds the route plan, emits a `global.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreGlobal sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreGlobal gate holds admission, the route plan is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreGlobal triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreGlobal anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreGlobal evidence-seal failure.** The LICK sealer fails to seal a route plan at close; the route plan is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `global.admitted`, `global.advanced`, `global.held`, `global.released`, `global.anchored`, `global.closed`.
- Metrics: `global_admit_latency_ms`, `global_advance_latency_ms`, `global_anchor_latency_ms`, `global_hold_count`, `global_close_count`.
- Traces: admit → classify → advance → anchor → close, with the route plan UETR as the span key.
- Dashboards: KoreGlobal Funnel, KoreGlobal Corridor Posture, KoreGlobal Anchor Health, KoreGlobal Evidence Integrity.
- Per-route plan UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-route plan envelope hash | Canonical SHA-256 retained on close |
| Per-route plan LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-route plan anchor triple | KoreChain + BTC + ETH block heights |
| Per-route plan Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreGlobal is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreglobal namespace |
| Namespace | koreglobal-prod |
| Runtime | .NET 10 (`KoreGlobal.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koreglobal:v1.0.0-g74f10945f1a8 |
| Replica topology | 6 resolver / 6 router / 4 bridger / 2 atlas / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; NVMe-backed PV for corridor atlas |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreGlobal holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Participant + signer identity |
| CorridorManagement | Corridor pair definitions |
| KoreOracle | Sovereign rate envelope feed |
| RegulatoryGateway | Jurisdictional posture feed |
| Sentinel | Corridor-incident posture |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| FX | Currency bridging execution |
| RTGSConnector | Central-bank rail dispatch |
| SettlementClearing | Cross-corridor cycle coupling |
| KoreLedger | Plan posting |
| PaymentFinality | Crystallisation handoff |
| OmniView | Corridor atlas dashboards |
| RegulatoryGateway | Cross-jurisdiction disclosure lens |
| KoreAudit | Plan evidence retention |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreGlobal. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Cross-Corridor Mesh | A standing sovereign commitment of KoreGlobal — every corridor pair routed through a quorum-attested plan. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Posture | A standing sovereign commitment of KoreGlobal — per-jurisdiction posture surfaced live to governance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Currency Bridging | A standing sovereign commitment of KoreGlobal — fx bridging within the sovereign rate envelope only. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Atlas | A standing sovereign commitment of KoreGlobal — corridor-by-corridor regulator lens exposed to disclosure. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Atlas | A standing sovereign commitment of KoreGlobal — every cross-corridor leg carries the originator uetr end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchor Portability | A standing sovereign commitment of KoreGlobal — every cross-corridor leg anchored on the triple-chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Register | A declared step in the canonical operational flow of KoreGlobal. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Resolve | A declared step in the canonical operational flow of KoreGlobal. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of KoreGlobal. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Bridge | A declared step in the canonical operational flow of KoreGlobal. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreGlobal. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreGlobal. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to corridormanagement | A versioned, signed, policy-bound interface with corridormanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to fx | A versioned, signed, policy-bound interface with fx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreGlobal falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreGlobal is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreGlobal is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreGlobal operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreGlobal produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreglobal' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreGlobal in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the cross-corridor surface

**Adversary intent.** An actor attempts the following against KoreGlobal: fabricated caller identity on the cross-corridor surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreGlobal admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreglobal.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered route plan payload in flight

**Adversary intent.** An actor attempts the following against KoreGlobal: altered route plan payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every route plan carries a canonical SHA-256 hash; the KoreGlobal gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreglobal.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed route plan

**Adversary intent.** An actor attempts the following against KoreGlobal: counterparty denies a completed route plan. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every route plan is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreglobal.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreGlobal from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreGlobal. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreGlobal over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Register.**

KoreGlobal performs the `register` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Resolve.**

KoreGlobal performs the `resolve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Route.**

KoreGlobal performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Bridge.**

KoreGlobal performs the `bridge` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KoreGlobal performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreGlobal are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KGL-01 | Plan composed outside sovereign rate envelope | Catastrophic | BridgeComposer validates every bridge leg against the KoreOracle envelope; out-of-envelope plans refused pre-seal; residual Low. |
| RR-KGL-02 | Cross-jurisdiction freeze not honoured | Catastrophic | GlobalService ingests posture on a 60-second cadence; frozen jurisdictions refused at compose; Sentinel escalation on any admission attempt; residual Low. |
| RR-KGL-03 | Corridor atlas staleness | High | CorridorAtlas anchored on each governance change and re-synced every 5 minutes; stale atlas fails the admission heartbeat; residual Low. |
| RR-KGL-04 | Regulator lens data-leak across jurisdictions | High | RegulatorLens is jurisdiction-scoped with KoreVault-sealed access; cross-lens reads denied at source; residual Low. |
| RR-KGL-05 | Plan quorum under-seal | High | PlanQuorumSeal enforces m-of-n threshold before dispatch; under-sealed plans refused; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Corridor-plan latency p95 | ≤ 180 ms | request-admit to plan-dispatch |
| Envelope-rate adherence | 100% | no bridging outside sovereign rate envelope |
| Regulator-lens freshness | ≤ 60 s | corridor posture → regulator lens |
| Cross-corridor anchor rate | 100% | every leg triple-chain anchored |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 14, 16 — Money/value transfer services and wire transfers
- CPMI-IOSCO PFMI Principle 9 — Money settlements
- BIS Principles for Cross-Border Payments — Interoperability
- IMF Balance of Payments Manual — Cross-border transaction classification
- ISO 27001 Annex A.13 — Communications security
- SOC 2 Type II — Cross-jurisdiction segregation
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreGlobal.Module/Services/KoreGlobalService.cs`
- KoreNet internal: `KoreGlobal.Module/Services/GlobalService.cs`
- KoreNet internal: `KoreGlobal.Module/Services/KoreGlobalUetrSearchService.cs`
- KoreNet internal: `CorridorManagement.Module` — corridor definitions and posture
- KoreNet internal: `RegulatoryGateway.Module` — jurisdictional disclosure lens

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-071.*
