# ULL — Sovereign universal liquidity ledger with cross-asset aggregation and gyro-rebalanced corridor posture

**Publication.** KN-WP-094 · Core Platform · Liquidity Substrate
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

ULL is the universal liquidity substrate of the Kore Nation. It is
the single module authorised to state, on any given tick, what the
sovereign liquidity position is in a given corridor and asset
class. No other module on the platform is allowed to publish an
independent view of that position — every consumer, from
OmniView dashboards to PaymentFinality crystallisation checks, is
required to read the ULL surface. A sovereign position that is not
on the ULL is, by definition, not a sovereign position.

ULL aggregates under a single ledger the fiat pools (Investec-ZAR,
Investec-USD, Bank ABC Zimbabwe nostro, Wise holding), the
sovereign vault floor (KORE-KCSA-EUR500B and paired KCSA pools),
the card float (KoreCard), the bridge obligation (KoreBridge) and
the treasury book (KoreTreasury). The aggregation is continuous,
deterministic and replayable — the ULL tick produced for any
`(corridor, asset_class, as_of)` tuple is the same whoever asks.
Drift between the ULL, KoreLedger, KoreChain anchor and
NostroManagement layers is measured on every tick and treated as
a sovereign incident.

ULL is paired with KoreLedger (posting substrate), KoreTreasury
(sovereign book), NostroManagement (correspondent position),
KoreOracle (rate envelope for cross-asset collapse),
CorridorManagement (corridor quota), KoreID (consumer identity),
Sentinel (drift escalation), RegulatoryGateway (compliance
broadcast) and OmniView (posture surface). It operates under the
Kore Society Sovereign DAO Cooperative's liquidity mandate, with
the Sovereign Operator accountable for aggregation integrity,
broadcast completeness, layer parity and corridor-posture
discipline.

This white paper defines, in sovereign institutional terms, the constitutional role of ULL inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *ULL operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

ULL carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Universal Aggregation | Every fiat, digital and card float surfaces under one ledger |
| Cross-Asset Posture | Assets, rails and pools reconciled as one sovereign position |
| Gyro-Rebalanced | Continuous rebalancer keeps corridor posture inside envelope |
| Broadcast Integrity | ULL broadcast targets acknowledge before forward motion |
| Layer Parity | Four ledger layers compared continuously — zero drift accepted |
| Sovereign Observability | Corridor liquidity surfaced to governance continuously |

## 3. Scope & Positioning

**ULL is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Universal Aggregation, Cross-Asset Posture, Gyro-Rebalanced, Broadcast Integrity, Layer Parity, Sovereign Observability |
| Primary flow | Ingest → Aggregate → Rebalance → Broadcast → Attest |
| Upstream dependencies (authoritative sources) | KoreLedger, KoreTreasury, NostroManagement, KoreOracle, CorridorManagement, KoreID |
| Downstream consumers (authoritative sinks) | OmniView, KorePulse, Sentinel, RegulatoryGateway, PaymentFinality, KoreAudit |
| Regulatory classification | CPMI-IOSCO PFMI Principle 9, Basel III LCR / NSFR, IFRS 9 |

**ULL is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

ULL is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UniversalLiquidityLedgerService

**Role.** Authoritative ULL orchestrator.

Maintains the canonical posting stream, aggregates per corridor, asset class, pool and counterparty; lives in `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs` and is wired into KoreNet.API via `builder.Services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>()`.

### 4.2 ULLLiquidityService

**Role.** Per-pool liquidity surface.

Surfaces the live liquidity floor and ceiling for every sovereign pool (KORE-KCSA-EUR500B, Investec-ZAR, Investec-USD, Bank ABC Zimbabwe nostro, Wise holding, KoreCard float, KoreBridge bridge, KoreTreasury book) through `KoreNet.API.Services.ULLLiquidityService`.

### 4.3 CrossAssetAggregationService

**Role.** Multi-asset aggregator.

Walks the sovereign asset graph (fiat, digital, card float, bridge obligation) and produces the cross-asset posture that drives corridor routing decisions; exposed via `ICrossAssetAggregationService`.

### 4.4 GyroRebalancer

**Role.** Continuous corridor rebalancer.

Applies the sovereign rebalance policy on every aggregation tick; produces signed rebalance envelopes consumed by KoreTreasury and NostroManagement via the ULL broadcast plane.

### 4.5 ULLComplianceBroadcastService

**Role.** Compliance broadcast plane.

Fans out compliance-classified posting envelopes to the authoritative compliance targets (RegulatoryGateway, KoreAudit, Sentinel escalation, corridor-specific disclosure sinks).

### 4.6 LayerParityMonitor

**Role.** Four-layer parity guard.

Compares ULL, KoreLedger, KoreChain anchor, and NostroManagement views of the same corridor on every tick; any delta above the envelope is emitted as a KorePulse `ull.parity.drift` incident.

### 4.7 BroadcastTargetRegistry

**Role.** Quorum-signed target catalogue.

Holds the 12-to-15 broadcast targets the ULL fans out on every sovereign posting; targets are registered only under a quorum-signed provisioning envelope anchored on KoreChain.

### 4.8 PostingIngestor

**Role.** Durable posting intake.

Consumes the sovereign posting stream with idempotent delivery semantics; a posting that fails ingestion is parked in the replay buffer and retried under exponential backoff within the ingest SLO.

### 4.9 ULLGrpcService

**Role.** gRPC surface.

Publishes the canonical ULL surface (`GetPosture`, `Subscribe`, `ReplayTick`) under mutual-TLS 1.3 with LICK-signed request envelopes and KoreID-bound consumer identities.

### 4.99 Operational Flow

The canonical operational flow of ULL is:

**Ingest → Aggregate → Rebalance → Broadcast → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

ULL exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Fetch current corridor posture (gRPC)

```proto
rpc GetPosture(PostureRequest) returns (PostureResponse);

message PostureRequest {
  string corridor = 1;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string asset_class = 2;        // FIAT | DIGITAL | CARD_FLOAT | BRIDGE
  string consumer_kid = 3;
  string lens = 4;               // FULL | POSTURE_ONLY | REGULATOR_LENS
}

message PostureResponse {
  string corridor = 1;
  string asset_class = 2;
  Money aggregate_position = 3;
  Money envelope_floor = 4;
  Money envelope_ceiling = 5;
  string parity_hash = 6;        // SHA-256 of the four-layer parity tape
  google.protobuf.Timestamp as_of = 7;
}
```

### 5.2 Register a broadcast target (JSON)

```json
POST /v1/ull/broadcast/target
Authorization: Bearer <koreid-governance-token>

{
  "target_id": "regulatory-gateway-sarb",
  "endpoint": "https://rg.koreconfigsa.korenet/v1/ull/intake",
  "classification": "regulator",
  "certificate_fingerprint": "sha256:d14c5f9e8a7b3c2d1e0f6a5b4c3d2e1f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d",
  "ack_timeout_ms": 1500,
  "quorum_signers": ["kid:ull_gov_a", "kid:ull_gov_b", "kid:ull_gov_c"]
}
```

### 5.3 Replay an aggregation tick (CLI)

```bash
ull replay-tick \
    --corridor kn-zar-za \
    --asset-class FIAT \
    --tick 2026-04-19T13:45:00.123Z \
    --include-layer-parity \
    --report /var/evidence/ull/replay.json
```

## 6. Security & Compliance

Security in ULL is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised ULL client | Every caller is bound to a KoreID persona certificate; Universal Liquidity Ledger refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The Common.Fabric.ULL gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a ULL envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a ULL envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a ULL surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The Common.Fabric.ULL service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate ULL outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the ULL ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 9 | Money settlements |
| Basel III LCR / NSFR | Liquidity coverage and stable funding |
| IFRS 9 | Financial instruments — recognition and measurement |
| SOC 2 Type II | Aggregation integrity |
| ISO 27001 Annex A.12 / A.14 | Operations and secure development |

### 6.4 Fail-Closed Posture

ULL is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

ULL is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Aggregate freshness p99 | ≤ 250 ms | posting print → ULL surface |
| Broadcast ack rate | 100% | every broadcast target acknowledges |
| Layer parity drift | 0 | no silent divergence across the four layers |
| Anchor cadence adherence | 100% | every ULL envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | ULL refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **ULL ingress saturation.** Scale the Common.Fabric.ULL ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **ULL anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **ULL policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **ULL quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **ULL drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `ull_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `ull_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `ull_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `ull_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `ull_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `ULL — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.ull.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| ULL envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| ULL quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| ULL drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| ULL regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| ULL runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of ULL is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — ull namespace |
| Namespace | ull-prod |
| Runtime | .NET 10 (`Common.Fabric.ULL.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/ull:v1.0.0-g7dd3a494aa6d |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 ull-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

ULL holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Posting stream ingest |
| KoreTreasury | Sovereign-reserve posture |
| NostroManagement | Correspondent-held positions |
| KoreOracle | Rate envelope for cross-asset collapse |
| CorridorManagement | Corridor quota + schedule |
| KoreID | Consumer identity + entitlement |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| OmniView | Corridor posture dashboards |
| KorePulse | Aggregation tick signal bus |
| Sentinel | Parity-drift escalation |
| RegulatoryGateway | Compliance broadcast target |
| PaymentFinality | Finality lens consumer |
| KoreAudit | Aggregation evidence retention |
| KoreChain | Per-tick anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of ULL. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Universal Aggregation | A standing sovereign commitment of ULL — every fiat, digital and card float surfaces under one ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Asset Posture | A standing sovereign commitment of ULL — assets, rails and pools reconciled as one sovereign position. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Gyro-Rebalanced | A standing sovereign commitment of ULL — continuous rebalancer keeps corridor posture inside envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Broadcast Integrity | A standing sovereign commitment of ULL — ull broadcast targets acknowledge before forward motion. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Layer Parity | A standing sovereign commitment of ULL — four ledger layers compared continuously — zero drift accepted. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Observability | A standing sovereign commitment of ULL — corridor liquidity surfaced to governance continuously. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Ingest | A declared step in the canonical operational flow of ULL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Aggregate | A declared step in the canonical operational flow of ULL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Rebalance | A declared step in the canonical operational flow of ULL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Broadcast | A declared step in the canonical operational flow of ULL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of ULL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within ULL. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koretreasury | A versioned, signed, policy-bound interface with koretreasury. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to nostromanagement | A versioned, signed, policy-bound interface with nostromanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by ULL falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in ULL is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

ULL is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

ULL operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by ULL produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'ull' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by ULL in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised ULL client

**Adversary intent.** An actor attempts the following against ULL: caller impersonates an authorised ull client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Universal Liquidity Ledger refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The Common.Fabric.ULL gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ull.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a ULL envelope in transit or at rest

**Adversary intent.** An actor attempts the following against ULL: tampering with a ull envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ull.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a ULL envelope

**Adversary intent.** An actor attempts the following against ULL: counterparty denies consuming or producing a ull envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ull.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing ULL from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in ULL. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to ULL over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Ingest.**

ULL performs the `ingest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Aggregate.**

ULL performs the `aggregate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Rebalance.**

ULL performs the `rebalance` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Broadcast.**

ULL performs the `broadcast` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

ULL performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for ULL are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ULL-01 | Layer parity drift between ULL and KoreLedger | Catastrophic | LayerParityMonitor + posting idempotence + cycle-hold until reconciled; residual Low. |
| RR-ULL-02 | Broadcast target silent drop | High | Target ack timeout + quorum-signed re-registration + Sentinel escalation; residual Low. |
| RR-ULL-03 | Unauthorised aggregation consumer | High | LensEntitlementService + KoreID bind on subscription + per-consumer lens audit; residual Low. |
| RR-ULL-04 | GyroRebalancer divergence from envelope | High | Rebalance envelope hard-stop + Treasury top-up workflow + KoreChain anchor; residual Low. |
| RR-ULL-05 | Posting ingest backpressure | Medium | Durable replay buffer + PostingIngestor exponential backoff + Sentinel escalation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Aggregate freshness p99 | ≤ 250 ms | posting print → ULL surface |
| Broadcast ack rate | 100% | every broadcast target acknowledges |
| Layer parity drift | 0 | no silent divergence across the four layers |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 9 — Money settlements
- Basel III LCR / NSFR — Liquidity coverage and stable funding
- IFRS 9 — Financial instruments — recognition and measurement
- SOC 2 Type II — Aggregation integrity
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs` — canonical ULL service
- KoreNet internal: `KoreNet.API/Services/ULLLiquidityService.cs` — pool liquidity surface
- KoreNet internal: `KoreNet.API/Services/CrossAssetAggregationService.cs` — multi-asset aggregator
- KoreNet internal: `KoreNet.API/Services/GyroRebalancer.cs` — continuous rebalancer

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-094.*
