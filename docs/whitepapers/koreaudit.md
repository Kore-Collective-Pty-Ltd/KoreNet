# KoreAudit — Sovereign audit subsystem — hash-forward evidence, regulator handover

**Publication.** KN-WP-036 · Core Platform · Audit Core
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreAudit is the sovereign audit subsystem of the Kore Nation. Its
mandate is to collect every audit-material event produced anywhere in
the platform — ingress authentications, APO advances, KoreVault
postings, KoreChain anchors, Sentinel decisions, KORS.GoLive
transitions, PayLockX forced-credit ceremonies, DeadManSwitch tiers,
regulator handovers — forward-chain them with SHA-256 links,
retain them under sovereign retention schedules, anchor their digest
on KoreChain, and render them to regulators through a signed,
hash-matched handover pack on demand. It is implemented against the
evidence envelopes emitted by every other core module.

The module's doctrinal posture is *evidence is a first-class deliverable,
not a by-product*. Every event KoreAudit accepts is persisted
immediately to an append-only hash-linked store; no subsequent write
can alter a past record, and every record's predecessor hash is
verified on ingest. Retention is classed by event type (financial
postings, identity events, sovereign actions, incident records) and
applied strictly — regulator handover packs include the retention
metadata so the receiving authority can independently verify the
pack's completeness against its retention schedule.

KoreAudit is paired with KorePulse (signal fan-in), KoreChain (digest
anchoring), KoreID (signer attestation for handover packs), Sentinel
(incident record handoff), and RegulatoryGateway (external delivery
surface). Its availability requirement is absolute: a platform event
that cannot be recorded by KoreAudit is, by policy, an event that must
be rolled back or held. No module is permitted to proceed past an
audit-write failure.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreAudit inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreAudit operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreAudit carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Forward-Chained Records | SHA-256 hash-link across every event |
| Regulator Handover | Signed, sealed, timestamped packs |
| Query Interface | UETR · KoreID · corridor · time-window |
| Retention Policy | Sovereign retention schedules per class |
| Evidence Envelope | ISO 27037-aligned chain-of-custody |
| Anchor Verification | Every record provable on KoreChain |

## 3. Scope & Positioning

**KoreAudit is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Forward-Chained Records, Regulator Handover, Query Interface, Retention Policy, Evidence Envelope, Anchor Verification |
| Primary flow | Collect → Hash-Link → Retain → Anchor → Deliver |
| Upstream dependencies (authoritative sources) | all modules, KorePulse, KoreChain, LICK, KoreID |
| Downstream consumers (authoritative sinks) | RegulatoryGateway, Sentinel, OmniView, QU.E.S.T. |
| Regulatory classification | ISO 27037, SOC 2 Type II, GDPR / POPIA Art. 5 |

**KoreAudit is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreAudit is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 AuditCollectorService

**Role.** Event fan-in surface.

Receives audit-material events from every core module through KorePulse subscriptions and direct evidence envelopes. Validates the LICK envelope on every event before accepting; rejects unsigned events.

### 4.2 HashLinkStore

**Role.** Append-only forward-chained evidence store.

Persists every accepted event as a hash-linked record keyed by event type, actor, UETR and timestamp. The predecessor hash is verified on ingest; the store does not support update or delete.

### 4.3 RetentionEngine

**Role.** Sovereign retention schedule enforcer.

Classifies every event by regulatory class — financial posting, identity event, sovereign action, incident record — and enforces the retention schedule per class. Retention metadata accompanies every handover pack.

### 4.4 AnchorDigestPublisher

**Role.** KoreChain digest-anchoring.

Rolls up every accepted event window into a Merkle digest and anchors the root on KoreChain. Every individual record can be independently proven against the anchored root by path proof.

### 4.5 HandoverPackComposer

**Role.** Regulator-grade signed pack builder.

Composes handover packs on regulator request: the selected event window, the hash-chain proof, the anchor root, the retention metadata, and a canonical summary. Signed with a sovereign operator quorum and delivered through RegulatoryGateway.

### 4.6 AuditQueryService

**Role.** Multi-dimensional query surface.

Answers authorised queries over UETR, KoreID, actor, corridor and time-window. All queries are LICK-enforced and entitlement-gated; query surfaces are themselves audit-material and recorded.

### 4.7 ChainOfCustodyVerifier

**Role.** ISO 27037-aligned integrity check.

On every query and every handover, independently verifies the hash chain from the first returned event to the anchoring digest and back to the KoreChain anchor, reproducing the integrity guarantee for the consuming regulator.

### 4.8 SentinelIncidentMirror

**Role.** Incident-record capture.

Captures Sentinel incident records — tier transitions, CRIT raisings, resolutions — with the full evidence envelope so that regulator packs can reproduce the platform's incident response without requiring live Sentinel access.

### 4.9 DrMirror

**Role.** Cross-region replica with independent anchor feed.

A geographically separate replica of the store keeps its own independent anchor feed on KoreChain so that a primary-region incident cannot erase or delay audit-material evidence.

### 4.99 Operational Flow

The canonical operational flow of KoreAudit is:

**Collect → Hash-Link → Retain → Anchor → Deliver**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreAudit exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Event ingest (gRPC)

```proto
rpc AcceptEvent(AuditEvent) returns (AuditReceipt);

message AuditEvent {
  string event_id = 1;
  string event_class = 2;        // "posting" | "apo" | "anchor" | "sentinel" | ...
  string actor_koreid = 3;
  string uetr = 4;                // optional
  string corridor_id = 5;         // optional
  bytes  canonical_body = 6;      // CBOR-encoded canonical form
  LickEnvelope lick = 7;
  int64  observed_at_utc_ms = 8;
}

message AuditReceipt {
  string record_id = 1;
  string predecessor_hash = 2;
  string this_hash = 3;
  string anchor_digest_id = 4;    // KoreChain anchor digest id
}
```

### 5.2 Handover pack composition (JSON)

```json
POST /v1/audit/handover
Authorization: Bearer <koreid-governance-token>

{
  "handover_id": "han_01HQY7K2...",
  "requested_by": "regulator:SARB",
  "window": {"from": "2026-04-01T00:00:00Z", "to": "2026-04-19T00:00:00Z"},
  "scope": {"event_classes": ["posting", "apo", "anchor", "sentinel"]},
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"],
  "delivery_channel": "regulatorygateway:SARB"
}
```

### 5.3 Chain-of-custody verification (CLI)

```bash
koreaudit verify-chain \
    --handover han_01HQY7K2... \
    --anchor-source korechain \
    --report /var/evidence/audit/han_01HQY7K2.report.json

# Verifies every record in the handover window forward-links to its
# predecessor and that the window's root digest matches the anchored
# digest on KoreChain.
```

## 6. Security & Compliance

Security in KoreAudit is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Post-hoc record alteration | Append-only store + forward hash-chain + KoreChain digest anchor; alteration breaks the chain and fails verification. |
| Repudiation | Denial of an audit-material event | Collection is signature-validated at ingest; unsigned events are refused and refusal itself is audit-material. |
| Elevation of Privilege | Unauthorised query of restricted record class | AuditQueryService enforces KoreID entitlement on every query; queries are themselves audit-material. |
| Information Disclosure | Sensitive content leakage through handover | Handover packs are entitlement-gated, watermarked and delivered only through RegulatoryGateway channels. |
| Denial of Service | Event-ingress saturation blocking audit writes | Fail-closed posture — platform events hold when AuditCollectorService cannot accept; no event is permitted to proceed past a failed audit write. |
| Tampering | Retention metadata mutation | RetentionEngine class assignments are governance-signed; changes require quorum and are themselves hash-chained. |

### 6.2 Cryptographic Primitives

- SHA-256 forward hash chain on the append-only store
- BLS threshold signatures on KoreChain digest anchors
- HMAC-SHA256 LICK envelopes on every accepted event
- SHA-256 path proofs for individual record verification

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 27037 | Identification, collection, acquisition and preservation of digital evidence |
| SOC 2 Type II | Logging, monitoring, retention discipline |
| GDPR / POPIA Art. 5 | Retention and erasure obligations |
| FATF Rec. 11 | Record keeping (five-year minimum) |
| SOX Section 404 | Internal control evidence |

### 6.4 Fail-Closed Posture

KoreAudit is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreAudit is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Event ingest p99 | ≤ 100 ms | per event |
| Hash-chain verification p99 | ≤ 200 ms | on query |
| Anchor digest cadence | ≤ 5 min | per event window |
| Handover SLA | ≤ 72 h | per regulator request |
| Record-link integrity | 100% | no broken link tolerated |

### 7.2 Runbook Triggers

- **Event-ingest saturation.** Scale collector; fail-closed on failure — platform events hold; compose incident pack.
- **Hash-chain verification failure.** Sentinel CRIT-1; halt query responses for affected record class; replay from anchor.
- **Handover request.** Compose pack with retention metadata + integrity proof; governance-quorum-sign; deliver through RegulatoryGateway.
- **Retention schedule update.** Governance-quorum LICK envelope + anchor; apply forward; legacy retention unchanged.
- **DR mirror lag.** Alert if lag exceeds envelope; pause primary anchor emission until lag recovers.

### 7.3 Observability Surface

- KorePulse signals: `audit.event.accepted`, `audit.event.denied`, `audit.anchor.committed`, `audit.handover.composed`.
- Metrics: `ingest_latency_ms`, `verification_latency_ms`, `anchor_cadence_seconds`, `handover_time_hours`.
- Per-event id + class + hash-link verification state in structured logs.
- Traces: ingest → hash-link → anchor.
- Dashboards: Audit Health, Anchor Cadence, Handover Activity.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-event signed record | Predecessor hash + LICK envelope |
| Per-window anchor digest | KoreChain Merkle root |
| Per-handover signed pack | Retention metadata + integrity proof |
| DR mirror integrity attestations | Cross-region independent anchor feed |

## 8. Deployment Footprint

The production footprint of KoreAudit is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreaudit namespace (+ DR in secondary region) |
| Namespace | koreaudit-prod |
| Runtime | .NET 10 + append-only hash store + Merkle anchoring |
| Container image | kmsacr.azurecr.io/koreaudit:v1.0.0-g436b8598e249 |
| Replica topology | 8 collector / 8 store / 4 anchor / 4 handover |
| Resource footprint (per replica) | 4 vCPU / 8Gi per store replica; persistent volume per shard |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreAudit holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| all modules | Audit-material event fan-in via KorePulse |
| KorePulse | Signal subscription surface |
| KoreChain | Digest-anchor commit |
| LICK | LICK envelope validation |
| KoreID | Signer identity for handover packs |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RegulatoryGateway | Handover pack delivery |
| Sentinel | Incident-record mirror |
| OmniView | Record-class counters |
| QU.E.S.T. | Operator audit-query surface |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreAudit. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Forward-Chained Records | A standing sovereign commitment of KoreAudit — sha-256 hash-link across every event. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Handover | A standing sovereign commitment of KoreAudit — signed, sealed, timestamped packs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Query Interface | A standing sovereign commitment of KoreAudit — uetr · koreid · corridor · time-window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Retention Policy | A standing sovereign commitment of KoreAudit — sovereign retention schedules per class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Envelope | A standing sovereign commitment of KoreAudit — iso 27037-aligned chain-of-custody. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchor Verification | A standing sovereign commitment of KoreAudit — every record provable on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Collect | A declared step in the canonical operational flow of KoreAudit. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Hash-Link | A declared step in the canonical operational flow of KoreAudit. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Retain | A declared step in the canonical operational flow of KoreAudit. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreAudit. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Deliver | A declared step in the canonical operational flow of KoreAudit. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreAudit. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreAudit falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreAudit is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreAudit is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreAudit operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreAudit produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreaudit' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreAudit in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Post-hoc record alteration

**Adversary intent.** An actor attempts the following against KoreAudit: post-hoc record alteration. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Append-only store + forward hash-chain + KoreChain digest anchor; alteration breaks the chain and fails verification.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreaudit.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Denial of an audit-material event

**Adversary intent.** An actor attempts the following against KoreAudit: denial of an audit-material event. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Collection is signature-validated at ingest; unsigned events are refused and refusal itself is audit-material.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreaudit.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Elevation of Privilege: Unauthorised query of restricted record class

**Adversary intent.** An actor attempts the following against KoreAudit: unauthorised query of restricted record class. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** AuditQueryService enforces KoreID entitlement on every query; queries are themselves audit-material.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreaudit.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreAudit from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreAudit. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreAudit over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Collect.**

KoreAudit performs the `collect` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Hash-Link.**

KoreAudit performs the `hash-link` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Retain.**

KoreAudit performs the `retain` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Anchor.**

KoreAudit performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Deliver.**

KoreAudit performs the `deliver` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreAudit are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-AUD-01 | Post-hoc record alteration | Catastrophic | Append-only + forward-chain + anchor; architectural; residual Low. |
| RR-AUD-02 | Event-ingest saturation | High | Fail-closed posture + scale-out + DR mirror; residual Medium. |
| RR-AUD-03 | Retention-schedule drift | High | Governance-signed manifests + anchor; residual Low. |
| RR-AUD-04 | Handover-pack tampering | Catastrophic | Quorum-sign + integrity-proof + delivery-channel audit; residual Low. |
| RR-AUD-05 | DR-mirror lag | Medium | Lag-envelope alert + primary pause on breach; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Record-link integrity | 100% | forward chain unbroken |
| Retention compliance | 100% | per regulatory class |
| Handover SLA | ≤ 72 h | regulator request |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 27037 — Identification, collection, acquisition, preservation of digital evidence
- SOC 2 Type II — Logging, monitoring, retention
- GDPR / POPIA Article 5 — Retention and erasure principles
- FATF Recommendation 11 — Record keeping
- SOX Section 404 — Internal control evidence
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreAudit.Module/*` (collector, hash-store, retention, anchor-publisher, handover composer)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-036.*
