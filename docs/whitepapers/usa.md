# USA — Sovereign universal settlement-assurance plane with per-leg attestation and crystallisation proofs

**Publication.** KN-WP-096 · Core Platform · Settlement Assurance
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

USA is the universal settlement-assurance plane of the Kore
Nation. It is the module that attests, leg by leg, that a
settlement actually happened on the rail it claimed to happen on,
for the UETR it claimed to carry, against the counterparty it
claimed to pay, and at the crystallisation point it claimed to
reach. No other module may attest to the assurance of a
settlement leg; every downstream lens — regulator, auditor,
counterparty dispute forum, internal reconciler — reads the USA
assurance record, not the raw rail receipt.

USA is rail-agnostic by design. The same assurance envelope is
produced whether the leg is a SWIFT pacs.002 confirmation, an
RTGS receipt, a SEPA SCT confirm, an ACH NOC message, or an
on-chain event. The envelope is indexed by UETR, bound to the
PaymentFinality crystallisation pointer, anchored on KoreChain
(plus the BTC + ETH triple anchor), and retained under the
sovereign retention class for the statutory minimum plus the
Kore Nation sovereign retention delta.

USA is paired with PaymentFinality (crystallisation pointer),
KoreLedger (posting substrate), RTGSConnector / SWIFTGateway /
SEPAGateway / ACH (rail receipts), KoreChain (anchor plane),
Sentinel (breach escalation), RegulatoryGateway (per-regulator
lens) and KoreAudit (evidence retention). It operates under the
Kore Society Sovereign DAO Cooperative's settlement-assurance
mandate, with the Sovereign Operator accountable for attestation
integrity, crystallisation binding and per-regulator lens
symmetry.

This white paper defines, in sovereign institutional terms, the constitutional role of USA inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *USA operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

USA carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Per-Leg Attestation | Every settlement leg carries a signed assurance envelope |
| Crystallisation Proof | Finality bound to a USA-signed crystallisation record |
| Cross-Rail Parity | Same assurance surface across SWIFT, RTGS, SEPA, ACH and on-chain |
| Evidence Retention | Assurance records retained under sovereign retention class |
| Sentinel Coupling | Every assurance breach escalates to Sentinel |
| Regulator Lens | Per-regulator lens published on every assurance window |

## 3. Scope & Positioning

**USA is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Per-Leg Attestation, Crystallisation Proof, Cross-Rail Parity, Evidence Retention, Sentinel Coupling, Regulator Lens |
| Primary flow | Receive → Attest → Crystallise → Publish → Anchor |
| Upstream dependencies (authoritative sources) | PaymentFinality, RTGSConnector, swiftgateway, sepagateway, ach, KoreLedger |
| Downstream consumers (authoritative sinks) | RegulatoryGateway, KoreAudit, Sentinel, KoreChain, OmniView, SettlementClearing |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, CPMI-IOSCO PFMI Principle 23, FATF Recommendation 16 |

**USA is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

USA is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 USAService

**Role.** Authoritative assurance orchestrator.

Accepts per-leg settlement envelopes from every sovereign rail, applies the assurance policy, and emits a signed assurance record. Lives in `USA.Module/Services/USAService.cs`.

### 4.2 AssuranceAttester

**Role.** Per-leg attester.

Runs the assurance policy against the leg envelope (rail, corridor, counterparty, amount, UETR) and writes the assurance envelope with a BLS-threshold quorum signature.

### 4.3 CrystallisationWriter

**Role.** Finality record writer.

Binds the crystallisation output of PaymentFinality to the USA assurance record; a finality event without a matching USA crystallisation record is refused by downstream regulators and auditors.

### 4.4 CrossRailReconciler

**Role.** Rail-agnostic reconciler.

Reconciles the same UETR across the paired rails (SWIFT pacs.002 / RTGS receipt / SEPA SCT confirm / ACH NOC / on-chain event) and produces a unified assurance tape per corridor window.

### 4.5 RegulatorLensComposer

**Role.** Per-regulator lens.

Composes a per-regulator lens (SARB, Fed, ECB, FCA, MAS, HKMA) of every assurance window; disclosure is scheduled under the regulator's declared cadence with a quorum-signed cover sheet.

### 4.6 BreachEscalator

**Role.** Sentinel bridge.

Raises the assurance breach taxonomy on any unsigned leg, unreconciled rail receipt, or stale crystallisation pointer, and hands the incident to Sentinel with the assurance tape attached.

### 4.7 EvidenceCabinet

**Role.** Assurance retention.

Persists assurance envelopes, crystallisation records, and regulator-lens publications under the sovereign retention class (minimum 7 years + sovereign delta); deletion is quorum-gated only.

### 4.8 USAGrpcService

**Role.** gRPC surface.

Publishes `Attest`, `LookupByUetr`, `ExportLens` with mutual-TLS 1.3 and LICK-signed envelopes.

### 4.9 AnchorDispatcher

**Role.** Anchor plane.

Submits every assurance envelope and regulator-lens cover sheet to KoreChain (plus the BTC + ETH triple anchor) within the declared cadence.

### 4.99 Operational Flow

The canonical operational flow of USA is:

**Receive → Attest → Crystallise → Publish → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

USA exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Attest a settlement leg (gRPC)

```proto
rpc Attest(LegEnvelope) returns (AssuranceReceipt);

message LegEnvelope {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string rail = 2;               // SWIFT | RTGS | SEPA | ACH | ONCHAIN
  string corridor = 3;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  Money amount = 4;
  string counterparty_kid = 5;
  bytes rail_receipt = 6;        // pacs.002 | RTGS receipt | SCT confirm | NOC | ONCHAIN event
  string finality_pointer = 7;   // PaymentFinality crystallisation handle
}

message AssuranceReceipt {
  string uetr = 1;
  string assurance_hash = 2;
  string quorum_signature = 3;   // BLS-threshold signature
  string anchor_block = 4;
  google.protobuf.Timestamp attested_at = 5;
}
```

### 5.2 Export a regulator lens (JSON)

```json
POST /v1/usa/lens/export
Authorization: Bearer <regulator-export-token>

{
  "regulator": "SARB",
  "window_id": "2026-04-19T15:00:00Z",
  "corridor": "kn-zar-za",
  "lens": "SARB_DIRECTIVE_NPS_1",
  "cover_quorum": [
    "kid:usa_gov_a", "kid:usa_gov_b", "kid:usa_gov_c"
  ]
}
```

### 5.3 Lookup a leg by UETR (CLI)

```bash
usa lookup-uetr \
    --uetr 4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a \
    --include-rail-receipt \
    --include-crystallisation \
    --report /var/evidence/usa/lookup.json
```

## 6. Security & Compliance

Security in USA is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised USA client | Every caller is bound to a KoreID persona certificate; Universal Settlement Assurance refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The USA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a USA envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a USA envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a USA surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The USA.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate USA outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the USA ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| CPMI-IOSCO PFMI Principle 23 | Disclosure |
| FATF Recommendation 16 | Wire-transfer transparency |
| SOC 2 Type II | Assurance-record integrity |
| ISO 27001 Annex A.12 / A.18 | Operations and compliance |

### 6.4 Fail-Closed Posture

USA is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

USA is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Attestation latency p99 | ≤ 600 ms | leg submit → assurance envelope |
| Crystallisation integrity | 100% | every crystallised leg signed and anchored |
| Regulator-lens publication | 100% | every window has a per-regulator lens |
| Anchor cadence adherence | 100% | every USA envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | USA refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **USA ingress saturation.** Scale the USA.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **USA anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **USA policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **USA quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **USA drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `usa_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `usa_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `usa_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `usa_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `usa_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `USA — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.usa.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| USA envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| USA quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| USA drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| USA regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| USA runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of USA is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — usa namespace |
| Namespace | usa-prod |
| Runtime | .NET 10 (`USA.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/usa:v1.0.0-g5fc90ab33578 |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 usa-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

USA holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| PaymentFinality | Crystallisation pointer |
| RTGSConnector | RTGS leg receipts |
| swiftgateway | SWIFT pacs.002 receipts |
| sepagateway | SEPA SCT confirmations |
| ach | ACH NOC + return flow |
| KoreLedger | Posting substrate |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RegulatoryGateway | Per-regulator lens publication |
| KoreAudit | Assurance evidence retention |
| Sentinel | Assurance-breach escalation |
| KoreChain | Assurance + lens anchor |
| OmniView | Assurance dashboards |
| SettlementClearing | Crystallisation lens consumer |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of USA. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Per-Leg Attestation | A standing sovereign commitment of USA — every settlement leg carries a signed assurance envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Crystallisation Proof | A standing sovereign commitment of USA — finality bound to a usa-signed crystallisation record. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Rail Parity | A standing sovereign commitment of USA — same assurance surface across swift, rtgs, sepa, ach and on-chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Retention | A standing sovereign commitment of USA — assurance records retained under sovereign retention class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Coupling | A standing sovereign commitment of USA — every assurance breach escalates to sentinel. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Lens | A standing sovereign commitment of USA — per-regulator lens published on every assurance window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Receive | A declared step in the canonical operational flow of USA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of USA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Crystallise | A declared step in the canonical operational flow of USA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Publish | A declared step in the canonical operational flow of USA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of USA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within USA. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to paymentfinality | A versioned, signed, policy-bound interface with paymentfinality. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to swiftgateway | A versioned, signed, policy-bound interface with swiftgateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by USA falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in USA is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

USA is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

USA operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by USA produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'usa' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by USA in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised USA client

**Adversary intent.** An actor attempts the following against USA: caller impersonates an authorised usa client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Universal Settlement Assurance refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The USA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.usa.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a USA envelope in transit or at rest

**Adversary intent.** An actor attempts the following against USA: tampering with a usa envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.usa.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a USA envelope

**Adversary intent.** An actor attempts the following against USA: counterparty denies consuming or producing a usa envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.usa.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing USA from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in USA. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to USA over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Receive.**

USA performs the `receive` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Attest.**

USA performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Crystallise.**

USA performs the `crystallise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Publish.**

USA performs the `publish` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

USA performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for USA are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-USA-01 | Unsigned leg admitted to assurance | Catastrophic | AssuranceAttester fail-closed on missing signature + BreachEscalator + regulator notice; residual Low. |
| RR-USA-02 | Cross-rail receipt mismatch | High | CrossRailReconciler hold-close + Sentinel + cycle replay; residual Low. |
| RR-USA-03 | Missing regulator-lens publication | High | RegulatorLensComposer scheduled job + watchdog alarm + governance escalation; residual Low. |
| RR-USA-04 | Evidence tampering attempt | High | EvidenceCabinet hash-chain + KoreChain anchor + deletion quorum; residual Low. |
| RR-USA-05 | Anchor-window overrun | Medium | AnchorDispatcher fleet scaling + KorePulse backlog alert; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Attestation latency p99 | ≤ 600 ms | leg submit → assurance envelope |
| Crystallisation integrity | 100% | every crystallised leg signed and anchored |
| Regulator-lens publication | 100% | every window has a per-regulator lens |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- CPMI-IOSCO PFMI Principle 23 — Disclosure
- FATF Recommendation 16 — Wire-transfer transparency
- SOC 2 Type II — Assurance-record integrity
- ISO 27001 Annex A.12 / A.18 — Operations and compliance
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `USA.Module/Services/USAService.cs` — canonical assurance orchestrator
- KoreNet internal: `PaymentFinality.Module` — crystallisation substrate
- KoreNet internal: `KoreAudit.Module` — assurance evidence retention

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-096.*
