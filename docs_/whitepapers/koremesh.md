# KoreMesh — Quantum-resistant satellite mesh transport

**Publication.** KN-WP-010 · Adjacent · Sovereign Transport
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreMesh — sovereign hero plate](assets/heroes/koremesh.png)

> *Quantum-resistant satellite mesh transport.*

## 1. Abstract

KoreMesh is the sovereign out-of-band transport layer of the Kore Nation.
It is the communication fabric that operates *independently of terrestrial
internet* and is used for the missions where terrestrial connectivity
cannot be relied on: sanctioned-corridor settlements where the public
SWIFT network may be denied, jurisdictional-recovery operations after
adverse infrastructure events, and the periodic sovereign attestation
exchanges between allied nation-states that require a quantum-resistant
cryptographic channel not routable over the public internet.

The module is built around the QuantumSatelliteMesh — a constellation
of LEO, MEO and GEO uplinks with post-quantum cryptographic (PQC)
channels using lattice-based key exchange (the current deployment uses
CRYSTALS-Kyber-1024 for KEM and CRYSTALS-Dilithium-5 for signatures in
the NIST PQC suite). The mesh operates a store-and-forward discipline:
instructions are encapsulated, encrypted, queued into the next
available jurisdictional-aware uplink, relayed hop by hop with per-hop
signed envelopes, and finally delivered to the destination gateway
where they re-enter the canonical KoreNet.API ingress.

KoreMesh is doctrinally *jurisdiction-aware*. The routing layer selects
uplinks based on the sovereign jurisdiction policy emitted by the
KoreNation module — traffic destined for a sanctioned counterparty is
routed through the designated neutral corridor; traffic bound for an
allied sovereign is routed through the bilateral channel; traffic for
operator-console tactical use is routed through the fast path. Every
routing decision is logged, signed, and attested to the Sentinel
evidence dossier for the associated transaction.

Finally, KoreMesh provides the *tamper-evidence* layer for every hop.
Each satellite relay signs the envelope with its station-specific
Dilithium-5 key; the receiver verifies the cumulative hop chain on
delivery. A missing or invalid hop signature causes the envelope to
be quarantined and the affected corridor to be automatically rerouted
through a different uplink set. The hop-chain attestation is part of
the canonical evidence dossier produced for every KoreMesh-delivered
instruction.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreMesh inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *The Kore Nation carries its own signal. Transport is sovereign.*

---

## 2. Sovereign Pillars

KoreMesh carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Out-of-Band Relay | Terrestrial-independent |
| PQC Channels | Lattice-based key exchange |
| Jurisdictional Routing | Sovereign corridor selection |
| Store-and-Forward | Latency-tolerant queues |
| Satellite Links | LEO · MEO · GEO uplinks |
| Tamper Evidence | Per-hop signed envelopes |

## 3. Scope & Positioning

**KoreMesh is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Out-of-Band Relay, PQC Channels, Jurisdictional Routing, Store-and-Forward, Satellite Links, Tamper Evidence |
| Primary flow | Encapsulate → Encrypt → Relay → Attest → Deliver |
| Upstream dependencies (authoritative sources) | KoreSettlement, KoreNation, LICK, KoreID |
| Downstream consumers (authoritative sinks) | KoreNet.API, Sentinel, KoreChain, OmniView |
| Regulatory classification | NIST PQC FIPS 203 (ML-KEM), NIST PQC FIPS 204 (ML-DSA), ITU-R Radio Regulations |

**KoreMesh is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreMesh is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 MeshUplinkManager

**Role.** LEO / MEO / GEO satellite uplink pool manager.

Maintains connectivity to the KoreMesh QuantumSatelliteMesh constellation. Tracks per-uplink availability, latency, bandwidth, and per-hop signed attestation capability. Selects uplinks based on destination jurisdiction and operator quorum preference.

### 4.2 PqcChannelEstablisher

**Role.** CRYSTALS-Kyber-1024 / Dilithium-5 channel establishment.

Establishes a post-quantum key-exchange session per uplink pair. KEM uses Kyber-1024 (NIST PQC Level 5); signatures use Dilithium-5. Every session is fresh; session keys rotate on a 15-minute cadence or on volumetric threshold.

### 4.3 StoreAndForwardQueue

**Role.** Latency-tolerant, jurisdictional-aware message queue.

Envelopes are persisted in the per-jurisdiction forward queue, encrypted at rest with the destination-jurisdiction's sovereign public key, and dequeued when the next authorised uplink to the destination is available. Persistence is durable for at least 7 days.

### 4.4 PerHopAttestor

**Role.** Signs every hop envelope with the station-specific PQC key.

Each satellite relay carries its own station-specific Dilithium-5 key. Every envelope is signed on transit, producing a cumulative hop chain that the receiver verifies on delivery. A broken hop chain quarantines the envelope and fails over the corridor to an alternate uplink set.

### 4.5 JurisdictionRouter

**Role.** Sovereign-policy-aware routing decisions.

Queries KoreNation's jurisdictional policy for the destination, the traversal set, and any sanctioned intermediate hops. Routes are chosen to satisfy the policy (e.g. sanctioned-corridor messages route through the designated neutral uplink; allied-sovereign messages through the bilateral channel).

### 4.6 DestinationGateway

**Role.** Re-entry into the canonical KoreNet.API ingress.

On arrival at the destination gateway, envelopes re-enter the platform through the normal KoreNet.API ingress path — same LICK verification, same entitlement evaluation, same evidence-dossier assembly. The KoreMesh transport is transparent to the downstream processing.

### 4.7 TamperEvidenceAuditor

**Role.** Reviews hop chains post-delivery for integrity.

Runs on a batch cadence, reviews delivered envelopes' hop chains, cross-references against the station attestation logs, and raises Sentinel events on any detected anomaly. The auditor's outcomes are part of the KoreMesh evidence record for every transaction.

### 4.99 Operational Flow

The canonical operational flow of KoreMesh is:

**Encapsulate → Encrypt → Relay → Attest → Deliver**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreMesh exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Envelope with hop chain

```json
{
  "envelope_id": "km-env-01HW9DQR...",
  "destination_jurisdiction": "S2S-SGP",
  "payload_hash": "a1b2c3...",
  "uplink_chain": [
    { "station": "KM-ST-LEO-017", "signed_at": "2026-04-19T18:12:45.014Z",
      "pqc_signature": "Dilithium-5:AQID..." },
    { "station": "KM-ST-GEO-004", "signed_at": "2026-04-19T18:12:45.812Z",
      "pqc_signature": "Dilithium-5:BAUG..." },
    { "station": "KM-ST-LEO-042", "signed_at": "2026-04-19T18:12:46.117Z",
      "pqc_signature": "Dilithium-5:CDEF..." }
  ],
  "delivery_proof": {
    "received_at": "2026-04-19T18:12:46.203Z",
    "verifier_signature": "Dilithium-5:DEFA..."
  }
}
```

### 5.2 PQC handshake session descriptor

```json
{
  "session_id": "km-pqc-01HW9DQR...",
  "peer_stations": ["KM-ST-LEO-017", "KM-ST-GEO-004"],
  "kem": "CRYSTALS-Kyber-1024",
  "signature_suite": "CRYSTALS-Dilithium-5",
  "session_established_at": "2026-04-19T18:00:00Z",
  "rotation_at": "2026-04-19T18:15:00Z",
  "signature": "Dilithium-5:..."
}
```

## 6. Security & Compliance

Security in KoreMesh is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Hop envelope alteration in relay | Per-hop Dilithium-5 signatures; cumulative hop chain verified on delivery; broken chain quarantines the envelope. |
| Information Disclosure | Uplink session key harvesting | PQC channels with Kyber-1024 KEM; session keys rotate every 15 minutes or on volumetric threshold. |
| Denial of Service | Single-uplink saturation | Multi-uplink pool with automatic failover; uplink selection considers health and latency budgets. |
| Repudiation | Relay denies having forwarded an envelope | Per-hop attestation binds the relay's station identity to the forwarded envelope; KoreChain-anchored audit of hop chains. |
| Elevation of Privilege | Rogue uplink station join | Station membership attested by the sovereign operator quorum; new-station joins blocked without ceremonial attestation. |
| Jurisdictional Leak | Envelope routed through sanctioned hop | JurisdictionRouter queries KoreNation policy on every route decision; sanctioned hops excluded. |

### 6.2 Cryptographic Primitives

- CRYSTALS-Kyber-1024 KEM (NIST PQC Level 5)
- CRYSTALS-Dilithium-5 signatures (NIST PQC Level 5)
- Per-hop station-bound signing
- Sovereign-public-key encryption on store-and-forward queue
- Session-key rotation 15-minute or volumetric

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| NIST PQC FIPS 203 (ML-KEM) | Kyber standardisation alignment |
| NIST PQC FIPS 204 (ML-DSA) | Dilithium standardisation alignment |
| ITU-R Radio Regulations | Satellite uplink compliance |
| UN COPUOS | Space-based communication governance |
| KoreNation bilateral treaties | Per-corridor satellite rights |

### 6.4 Fail-Closed Posture

KoreMesh is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreMesh is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Uplink selection p95 | ≤ 400 ms | pool evaluation |
| PQC session establishment p95 | ≤ 1.2 s | Kyber-1024 handshake |
| Store-and-forward delivery p95 | ≤ 90 s | authorised corridor |
| Hop-chain verification p95 | ≤ 60 ms | per delivery |
| Availability | 99.9% per quarter | authorised corridors |

### 7.2 Runbook Triggers

- **Uplink pool degraded.** Engage mesh supervisor, prioritise allied-sovereign traffic, open KorePulse P2.
- **PQC handshake failure spike.** Rotate session keys, verify station keys, engage LICK PQC path.
- **Hop chain broken.** Quarantine envelope, engage mesh supervisor, open Sentinel CRIT.
- **Sanctioned-hop alert.** Halt corridor, engage KoreNation supervisor, preserve routing evidence.

### 7.3 Observability Surface

- Prometheus scrape (uplink_health, pqc_handshake_latency, forward_queue_depth, hop_chain_failure_rate).
- OTLP spans on every uplink event and envelope delivery.
- Grafana dashboard `koremesh/<corridor>`.
- Per-station tamper-evidence audit feed.
- KorePulse signal stream `koremesh.*`.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| PQC session establishment | Signed handshake record |
| Envelope delivery | Signed hop chain + delivery receipt |
| Tamper detection | Signed anomaly record to Sentinel |
| Daily mesh attestation | Signed daily summary |
| Station membership change | Sovereign-quorum-signed envelope |

## 8. Deployment Footprint

The production footprint of KoreMesh is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` + ground-station co-located nodes |
| Namespace | koremesh-prod |
| Runtime | .NET 10 + PQC primitives (liboqs) + uplink driver |
| Container image | kmsacr.azurecr.io/koremesh:v1.0.0-g0c8d2c0be166 |
| Replica topology | per-station pairs + 6 router replicas |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreMesh holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreSettlement | S2S IBAN outbound envelopes |
| KoreNation | Jurisdictional routing policy |
| LICK | PQC-hybrid signing |
| KoreID | Station identity PKI |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreNet.API | Destination gateway re-entry |
| Sentinel | Tamper-evidence events |
| KoreChain | Hop-chain audit leaves |
| OmniView | Mesh tier feed |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreMesh. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Out-of-Band Relay | A standing sovereign commitment of KoreMesh — terrestrial-independent. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| PQC Channels | A standing sovereign commitment of KoreMesh — lattice-based key exchange. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Jurisdictional Routing | A standing sovereign commitment of KoreMesh — sovereign corridor selection. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Store-and-Forward | A standing sovereign commitment of KoreMesh — latency-tolerant queues. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Satellite Links | A standing sovereign commitment of KoreMesh — leo · meo · geo uplinks. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tamper Evidence | A standing sovereign commitment of KoreMesh — per-hop signed envelopes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Encapsulate | A declared step in the canonical operational flow of KoreMesh. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Encrypt | A declared step in the canonical operational flow of KoreMesh. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Relay | A declared step in the canonical operational flow of KoreMesh. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreMesh. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Deliver | A declared step in the canonical operational flow of KoreMesh. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreMesh. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreBridge | A versioned, signed, policy-bound interface with KoreBridge. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreSettlement | A versioned, signed, policy-bound interface with KoreSettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to LICK | A versioned, signed, policy-bound interface with LICK. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreMesh falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreMesh is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreMesh is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreMesh operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreMesh produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koremesh' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreMesh in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Hop envelope alteration in relay

**Adversary intent.** An actor attempts the following against KoreMesh: hop envelope alteration in relay. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Per-hop Dilithium-5 signatures; cumulative hop chain verified on delivery; broken chain quarantines the envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koremesh.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Uplink session key harvesting

**Adversary intent.** An actor attempts the following against KoreMesh: uplink session key harvesting. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** PQC channels with Kyber-1024 KEM; session keys rotate every 15 minutes or on volumetric threshold.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koremesh.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Single-uplink saturation

**Adversary intent.** An actor attempts the following against KoreMesh: single-uplink saturation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Multi-uplink pool with automatic failover; uplink selection considers health and latency budgets.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koremesh.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreMesh from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreMesh. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreMesh over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Encapsulate.**

KoreMesh performs the `encapsulate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Encrypt.**

KoreMesh performs the `encrypt` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Relay.**

KoreMesh performs the `relay` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

KoreMesh performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Deliver.**

KoreMesh performs the `deliver` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreMesh are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-MESH-01 | Uplink pool degraded | High | Multi-uplink with failover + priority routing; residual Medium. |
| RR-MESH-02 | PQC session compromise | High | 15-minute rotation + Kyber-1024/Dilithium-5; residual Low. |
| RR-MESH-03 | Hop chain broken | High | Quarantine + Sentinel CRIT + forensic pack; residual Low. |
| RR-MESH-04 | Sanctioned hop routing | High | JurisdictionRouter policy + KoreNation sanction; residual Low. |
| RR-MESH-05 | Rogue station join | High | Sovereign-quorum attestation required; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Crypto | PQC | post-quantum channels |
| Availability | OOB | terrestrial-independent |
| Mode | Store-and-forward | jurisdiction-aware |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- NIST FIPS 203 (ML-KEM) — Kyber alignment
- NIST FIPS 204 (ML-DSA) — Dilithium alignment
- ITU-R Radio Regulations
- UN COPUOS — Space communication governance
- KoreNet internal: `KoreMesh.Module/MeshUplinkManager/*`, `PqcChannelEstablisher/*`, `PerHopAttestor/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-010.*
