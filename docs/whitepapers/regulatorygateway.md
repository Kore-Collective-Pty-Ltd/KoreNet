# RegulatoryGateway — Regulator handover — signed, sealed, timestamped packs on entitled channels

**Publication.** KN-WP-041 · Core Platform · Regulator Interface
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

RegulatoryGateway is the sovereign regulator-interface module of the
Kore Nation. It is the single channel through which the platform
delivers regulator-requested evidence packs, sanctions attestations,
corridor posture disclosures, supply attestations and incident
records. Every regulator — national central bank, prudential
supervisor, financial-intelligence unit, cross-border
memorandum-of-understanding counterpart — operates on an entitled
channel that is quorum-provisioned, that is scoped to the exact
evidence classes the regulator is authorised to receive, and that
carries a per-regulator watermark the pack will render under.

No evidence leaves the platform except through a RegulatoryGateway
pack. A pack is composed by the Pack Composer from the underlying
source modules (KoreAudit for event records, KoreReconcile for
break-resolution attestations, KoreLedger for posting evidence,
Stablecoin for supply attestations, CorridorManagement for posture
disclosures), it is sealed by a sovereign quorum envelope, its hash
is anchored on KoreChain and its delivery record — including the
regulator-acknowledgement receipt when one is returned — is retained
by KoreAudit under the regulatory-class retention schedule. A pack
that cannot be delivered within its SLA window escalates
automatically, with the platform's position surfaced to governance
before the window lapses.

RegulatoryGateway is paired with KoreAudit (primary source),
KoreReconcile (reconciliation evidence), KoreLedger (posting
evidence), KoreChain (anchor proof), KoreID (quorum-signer identity),
Sentinel (incident escalation) and LICK (envelope sealing). It is
operated under the Kore Society Sovereign DAO Cooperative's
regulator-relations mandate, with the Sovereign Operator accountable
for pack integrity and delivery SLAs.

This white paper defines, in sovereign institutional terms, the constitutional role of RegulatoryGateway inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *RegulatoryGateway operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

RegulatoryGateway carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Entitled Channels | Regulator-scoped, quorum-provisioned |
| Pack Composer | Canonical ISO 27037 evidence envelope |
| LICK Seal | Every pack signed by sovereign quorum |
| KoreChain Proof | Every handover anchored on-chain |
| Watermarked Delivery | Per-regulator watermark overlay |
| Receipt of Record | Regulator-acknowledgement receipt |

## 3. Scope & Positioning

**RegulatoryGateway is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Entitled Channels, Pack Composer, LICK Seal, KoreChain Proof, Watermarked Delivery, Receipt of Record |
| Primary flow | Request → Compose → Seal → Deliver → Receipt |
| Upstream dependencies (authoritative sources) | KoreAudit, KoreReconcile, KoreLedger, Stablecoin, CorridorManagement, KoreID |
| Downstream consumers (authoritative sinks) | Sentinel, OmniView, KoreAudit, KoreChain |
| Regulatory classification | FATF R.9-11, GDPR / POPIA Art. 6(1)(c), CPMI-IOSCO PFMI Principle 23 |

**RegulatoryGateway is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

RegulatoryGateway is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ChannelRegistry

**Role.** Entitled-channel catalogue.

The authoritative catalogue of regulator channels: regulator identity, evidence classes authorised, delivery endpoint, watermark scheme, retention class and the quorum signers who provisioned the channel. Every channel is anchored on KoreChain at provisioning.

### 4.2 PackComposer

**Role.** Canonical evidence-pack composer.

Composes evidence packs from KoreAudit (events), KoreReconcile (break-resolution), KoreLedger (posting evidence), Stablecoin (supply attestations) and CorridorManagement (posture disclosure). The pack is deterministic — the same inputs produce the same canonical hash.

### 4.3 LickSealer

**Role.** Quorum-envelope sealer.

Collects the sovereign quorum envelope over the pack's canonical hash. An unsealed pack cannot be delivered; a pack whose seal fails quorum replay is not eligible for delivery.

### 4.4 WatermarkRenderer

**Role.** Per-regulator watermark overlay.

Applies the regulator channel's watermark scheme to the human-readable render of the pack. Watermarks are channel-bound — a pack rendered for one regulator cannot be structurally mistaken for a pack rendered for another.

### 4.5 DeliveryOrchestrator

**Role.** Channel-specific delivery dispatcher.

Dispatches the sealed pack through the regulator's channel (TLS endpoint, SFTP drop, sovereign mail-pouch), retries under channel-specific policy and captures the regulator-acknowledgement receipt when one is returned.

### 4.6 ReceiptRegistry

**Role.** Delivery and acknowledgement ledger.

Retains the delivery record — pack hash, channel, dispatch time, receipt if any — under the regulatory retention class managed by KoreAudit. The registry is the authoritative surface for internal compliance review and for downstream regulator queries.

### 4.99 Operational Flow

The canonical operational flow of RegulatoryGateway is:

**Request → Compose → Seal → Deliver → Receipt**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

RegulatoryGateway exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Evidence pack compose (gRPC)

```proto
rpc ComposeEvidencePack(PackRequest) returns (PackReceipt);

message PackRequest {
  string channel_id = 1;
  string regulator_id = 2;
  string pack_class = 3;        // POSTING | SANCTIONS | SUPPLY | POSTURE | INCIDENT
  google.protobuf.Timestamp window_from = 4;
  google.protobuf.Timestamp window_to = 5;
  repeated string scope = 6;    // corridor / slice / module filters
  repeated Signer quorum = 7;
}

message PackReceipt {
  string pack_hash = 1;
  string sealed_at = 2;
  string anchor_block = 3;      // KoreChain block carrying the pack anchor
}
```

### 5.2 Channel provisioning (JSON)

```json
POST /v1/regulator/channel
Authorization: Bearer <koreid-governance-token>

{
  "regulator_id": "SARB",
  "channel_kind": "TLS-MUTUAL-AUTH",
  "endpoint": "https://reg.sarb.gov.za/intake",
  "evidence_classes": ["POSTING", "SANCTIONS", "POSTURE"],
  "watermark_scheme": "SARB-FSCA-2026",
  "retention_class": "REGULATORY_7Y",
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"]
}
```

### 5.3 Pack delivery (CLI)

```bash
reggateway deliver-pack \
    --pack-hash 0x4c9b... \
    --channel SARB.SupervisoryReporting \
    --await-ack 24h \
    --report /var/evidence/reggateway/delivery.json
```

## 6. Security & Compliance

Security in RegulatoryGateway is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Pack alteration in transit | Packs are canonical-hashed, LICK-sealed and KoreChain-anchored; a hash mismatch at the receiving end is immediately verifiable. |
| Spoofing | Forged regulator-acknowledgement receipt | Receipts are bound to the channel's quorum-provisioned keying material and validated against the ChannelRegistry before ingestion. |
| Information Disclosure | Evidence delivered to the wrong regulator channel | ChannelRegistry scopes every pack to its authorised evidence classes; per-channel watermark prevents cross-channel confusion even if a pack leaks. |
| Repudiation | Regulator denies receipt of a pack | Delivery record carries dispatch hash, channel, timestamp and, where returned, the regulator-acknowledgement receipt; all anchored on KoreChain. |
| Elevation of Privilege | Out-of-channel delivery attempt | Delivery orchestrator accepts only channels present in the registry with valid quorum provisioning; out-of-registry channels fail pre-flight. |
| Denial of Service | Pack composer saturation during an incident surge | Composer is scaled by KEDA on pack-queue depth, packs are prioritised by regulatory SLA and escalation fires before the SLA window lapses. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every pack seal
- BLS threshold signatures on sovereign-quorum channel provisioning
- SHA-256 canonical hash on the composed pack anchored on KoreChain
- TLS 1.3 with mutual authentication on every regulator channel endpoint

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF R.9-11 | Record keeping and information sharing with competent authorities |
| GDPR / POPIA Art. 6(1)(c) | Processing for compliance with legal obligations |
| CPMI-IOSCO PFMI Principle 23 | Disclosure of rules, key procedures and market data |
| SOC 2 Type II | Reporting-channel integrity |
| ISO 27001 A.18 | Compliance with legal and contractual requirements |

### 6.4 Fail-Closed Posture

RegulatoryGateway is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

RegulatoryGateway is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Pack compose p99 | ≤ 10 min | trigger-to-seal |
| Delivery-success rate | ≥ 99.9% | sealed packs delivered |
| Regulator acknowledgement latency p95 | ≤ 24 h | dispatch-to-receipt |
| Receipt-registry integrity | 100% | no lost receipt |
| Channel availability | 99.99% | entitled channel uptime |

### 7.2 Runbook Triggers

- **SLA-window escalation.** A pack that cannot be delivered within its SLA escalates to governance; the regulator is notified of the delay; remediation proceeds under the channel's exception protocol.
- **Sealing failure.** LickSealer fails closed; pack is held; signing-quorum refresh is paged; delivery is only resumed once a clean seal lands.
- **Channel provisioning / rotation.** ChannelRegistry admits a quorum-signed channel envelope, rotates keying material without break, anchors the new channel on KoreChain.
- **Rejected acknowledgement.** A regulator-rejected acknowledgement opens an incident; the pack is recomposed from source modules and re-delivered; the rejection envelope is preserved in the registry.

### 7.3 Observability Surface

- KorePulse signals: `reg.pack.composed`, `reg.pack.sealed`, `reg.pack.delivered`, `reg.pack.acknowledged`, `reg.pack.rejected`.
- Metrics: `compose_latency_ms`, `seal_latency_ms`, `delivery_latency_ms`, `ack_latency_s`, `ack_success_rate`.
- Per-pack channel id + pack hash + regulator id in structured logs.
- Traces: source-modules → compose → seal → render → dispatch → ack.
- Dashboards: Regulator SLA Window, Delivery Health, Channel Posture, Receipt Registry.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-pack canonical hash | Deterministic composition record |
| Per-pack LICK seal | Sovereign-quorum envelope |
| Per-channel provisioning envelope | Regulator identity + key material anchor |
| Per-delivery receipt | Dispatch hash + regulator acknowledgement |

## 8. Deployment Footprint

The production footprint of RegulatoryGateway is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — regulatorygateway namespace |
| Namespace | reggateway-prod |
| Runtime | .NET 10 (`KoreNet.RegulatoryGateway.Module.csproj`) |
| Container image | kmsacr.azurecr.io/regulatorygateway:v1.0.0-g7cb9ba0a2097 |
| Replica topology | 4 composer / 4 sealer / 4 delivery / 2 receipt / 2 channel-registry |
| Resource footprint (per replica) | 4 vCPU / 8Gi per composer; dedicated HSM-backed pod for sealer |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

RegulatoryGateway holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreAudit | Primary evidence source |
| KoreReconcile | Reconciliation attestation |
| KoreLedger | Posting evidence |
| Stablecoin | Supply attestations |
| CorridorManagement | Posture disclosure |
| KoreID | Quorum-signer attestation |
| LICK | Pack seal |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Incident escalation when SLA windows lapse |
| OmniView | Regulator-pack disclosure badges |
| KoreAudit | Delivery and receipt record retention |
| KoreChain | Pack-hash anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of RegulatoryGateway. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Entitled Channels | A standing sovereign commitment of RegulatoryGateway — regulator-scoped, quorum-provisioned. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Pack Composer | A standing sovereign commitment of RegulatoryGateway — canonical iso 27037 evidence envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK Seal | A standing sovereign commitment of RegulatoryGateway — every pack signed by sovereign quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Proof | A standing sovereign commitment of RegulatoryGateway — every handover anchored on-chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Watermarked Delivery | A standing sovereign commitment of RegulatoryGateway — per-regulator watermark overlay. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Receipt of Record | A standing sovereign commitment of RegulatoryGateway — regulator-acknowledgement receipt. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Request | A declared step in the canonical operational flow of RegulatoryGateway. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Compose | A declared step in the canonical operational flow of RegulatoryGateway. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Seal | A declared step in the canonical operational flow of RegulatoryGateway. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Deliver | A declared step in the canonical operational flow of RegulatoryGateway. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Receipt | A declared step in the canonical operational flow of RegulatoryGateway. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within RegulatoryGateway. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korereconcile | A versioned, signed, policy-bound interface with korereconcile. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by RegulatoryGateway falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in RegulatoryGateway is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

RegulatoryGateway is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

RegulatoryGateway operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by RegulatoryGateway produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'regulatorygateway' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by RegulatoryGateway in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Pack alteration in transit

**Adversary intent.** An actor attempts the following against RegulatoryGateway: pack alteration in transit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Packs are canonical-hashed, LICK-sealed and KoreChain-anchored; a hash mismatch at the receiving end is immediately verifiable.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.regulatorygateway.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged regulator-acknowledgement receipt

**Adversary intent.** An actor attempts the following against RegulatoryGateway: forged regulator-acknowledgement receipt. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Receipts are bound to the channel's quorum-provisioned keying material and validated against the ChannelRegistry before ingestion.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.regulatorygateway.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Evidence delivered to the wrong regulator channel

**Adversary intent.** An actor attempts the following against RegulatoryGateway: evidence delivered to the wrong regulator channel. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** ChannelRegistry scopes every pack to its authorised evidence classes; per-channel watermark prevents cross-channel confusion even if a pack leaks.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.regulatorygateway.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing RegulatoryGateway from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in RegulatoryGateway. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to RegulatoryGateway over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Request.**

RegulatoryGateway performs the `request` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Compose.**

RegulatoryGateway performs the `compose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Seal.**

RegulatoryGateway performs the `seal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Deliver.**

RegulatoryGateway performs the `deliver` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Receipt.**

RegulatoryGateway performs the `receipt` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for RegulatoryGateway are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-RGW-01 | Evidence delivered on wrong channel | Catastrophic | ChannelRegistry per-channel evidence-class scope + watermark; residual Low. |
| RR-RGW-02 | SLA-window lapse on regulator pack | High | SLA-bound escalation before window close + governance notification; residual Medium. |
| RR-RGW-03 | Seal failure on composed pack | High | LickSealer fail-closed + signing-quorum refresh path; residual Low. |
| RR-RGW-04 | Regulator acknowledgement rejection | High | Automatic pack recomposition + regulator liaison workflow; residual Medium. |
| RR-RGW-05 | Channel-key rotation error | Medium | Quorum-signed rotation envelope + KoreChain anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Handover SLA p95 | ≤ 72 h | from request to delivery |
| Pack integrity | 100% | canonical hash reproducible |
| Receipt collection | ≥ 99.5% | within 30 days |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 9-11 — Record keeping and information sharing
- GDPR Article 6(1)(c) — Processing for compliance with legal obligations
- CPMI-IOSCO PFMI Principle 23 — Disclosure of rules, key procedures and market data
- SOC 2 Type II — Reporting-channel integrity
- ISO 27001 Annex A.18 — Compliance with legal and contractual requirements
- SWIFT FIN Security Guidelines — Regulator channel provisioning
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNet.RegulatoryGateway.Module/*` (channel-registry, pack-composer, lick-sealer, watermark-renderer, delivery-orchestrator, receipt-registry)
- KoreNet internal: `KoreAudit.Module/*` — primary evidence source for pack composition

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-041.*
