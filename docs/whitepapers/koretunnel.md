# KoreTunnel — Sovereign signaling tunnel fabric for perpetual cross-corridor settlement and encrypted counterparty channels

**Publication.** KN-WP-063 · Core Platform · Transport
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreTunnel is the sovereign signaling tunnel fabric of the Kore Nation. It is the module that establishes and maintains encrypted, KoreID-bound, perpetual channels between counterparty endpoints so that settlement messaging, price streaming, quorum signatures and incident signals travel over a medium the Kore Nation itself has arranged, not over a best-effort public path. The fabric is operated under the doctrine that transport is a sovereign act — the line the value-signal travels on must be attested end-to-end.

A KoreTunnel tunnel is a triple of `Tunnel`, `Connection` and `Endpoint`, all KoreID-bound and all LICK-sealed at handshake. The handshake establishes TLS 1.3 with mutual authentication, derives the per-frame deterministic nonce key and registers the pair with KorePulse so that every frame carried is individually observable. The tunnel is paired with a PerpetualSettlementService channel when the counterparty pair has declared a continuous-settlement mandate, so that settlement messaging does not pay the handshake cost on every payment leg.

Heartbeat discipline is strict. The KoreTunnel service emits a cryptographic heartbeat at a declared cadence and demotes any tunnel whose heartbeat misses three consecutive intervals. A demoted tunnel is not usable — any traffic submitted on it is rejected at the edge, the demotion is anchored on KoreChain, and the re-establishment path is either a fresh handshake or a quorum-signed tunnel-reinstatement envelope.

KoreTunnel fails closed on any integrity anomaly. A frame whose MAC is invalid is dropped and the tunnel is demoted. A tunnel whose endpoint certificate is revoked by KoreID is torn down inside the finality window. A heartbeat that arrives from an unexpected IP or with an unexpected deterministic nonce triggers an immediate Sentinel escalation. Under sovereign doctrine a tunnel whose integrity is in doubt is a tunnel that does not carry value-signal.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreTunnel inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreTunnel operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreTunnel carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Perpetual Settlement | Always-on settlement channel between bound counterparties |
| End-to-End Encryption | Tunnel-level TLS 1.3 with mutual auth plus payload LICK seal |
| Counterparty Bind | KoreID-bound endpoint pairs — no anonymous tunnels |
| Heartbeat Enforcement | Idle tunnels cryptographically demoted; stale tunnels refused on re-use |
| Replay Immunity | Deterministic-nonce every frame; duplicate frames rejected at the edge |
| Sovereign Observability | KorePulse visibility at tunnel, connection and endpoint level |
| Quorum Teardown | Unilateral teardown on one side only; governed teardown requires quorum |

## 3. Scope & Positioning

**KoreTunnel is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Perpetual Settlement, End-to-End Encryption, Counterparty Bind, Heartbeat Enforcement, Replay Immunity, Sovereign Observability, Quorum Teardown |
| Primary flow | Provision → Handshake → Transport → Heartbeat → Teardown |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, LICK, KoreNet.API, KoreMesh |
| Downstream consumers (authoritative sinks) | KorePulse, KoreChain, Sentinel, OmniView, KoreOrchestrator |
| Regulatory classification | ISO 27001 Annex A.10 / A.13, NIST SP 800-52 Rev. 2, CPMI-IOSCO PFMI Principle 17 |

**KoreTunnel is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KoreTunnel is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreTunnelModuleService

**Role.** Authoritative tunnel orchestrator.

Admits `OpenTunnel` requests, composes the tunnel / connection / endpoint triple, drives the handshake and coordinates lifecycle state. Lives in `KoreTunnel.Module/Services/KoreTunnelService.cs` and is surfaced via `KoreTunnel.Module/Services/KoreTunnelGrpcService.cs`.

### 4.2 PerpetualSettlementService

**Role.** Continuous settlement channel.

Maintains the perpetual-settlement variant of a bound tunnel — a long-lived channel over which settlement messages flow without per-leg handshake cost. Lives in `KoreTunnel.Module/Services/PerpetualSettlementService.cs`.

### 4.3 HandshakeComposer

**Role.** TLS 1.3 mutual-auth driver.

Drives the TLS 1.3 handshake with KoreID-bound endpoint certificates, derives the per-tunnel KDF transcript, records the handshake LICK seal and registers the active tunnel with KorePulse.

### 4.4 FrameTransport

**Role.** Encrypted frame transport.

Carries LICK-sealed payload envelopes over the established channel; applies per-frame deterministic-nonce MAC and rejects any frame whose MAC does not verify.

### 4.5 HeartbeatService

**Role.** Cryptographic heartbeat driver.

Emits the sovereign heartbeat on a declared cadence, tracks misses, demotes tunnels at the three-miss threshold and publishes the demoted set to the denial-set service.

### 4.6 DemotionController

**Role.** Demoted-tunnel denial set.

Maintains the signed denial set so that any frame submitted on a demoted tunnel is rejected at the edge; demotions are anchored on KoreChain and distributed to peer transports.

### 4.7 EndpointRegistry

**Role.** KoreID-bound endpoint catalogue.

Registers endpoints with their KoreID-bound certificates and revocation path; endpoint revocation triggers immediate tunnel teardown for the affected pairs.

### 4.8 TeardownController

**Role.** Quorum-gated teardown driver.

Handles unilateral teardown requests, governance-grade teardowns and quorum-signed reinstatements; records teardown envelopes for audit.

### 4.9 KoreTunnelUetrSearchService

**Role.** UETR-indexed tunnel-lifecycle search.

Authoritative lookup implemented in `KoreTunnel.Module/Services/KoreTunnelUetrSearchService.cs`; reconstructs lifecycle state including handshake, heartbeat ledger, MAC events and teardown.

### 4.10 TransportEvidenceArchiver

**Role.** Transport-evidence retention.

Retains handshake seals, heartbeat chains, MAC incident records and teardown envelopes under the sovereign transport retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreTunnel is:

**Provision → Handshake → Transport → Heartbeat → Teardown**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KoreTunnel exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Open a sovereign tunnel (gRPC)

```proto
rpc OpenTunnel(OpenTunnelRequest) returns (TunnelReceipt);

message OpenTunnelRequest {
  string tunnel_id = 1;
  string originator_endpoint_kid = 2;     // KoreID-bound endpoint
  string beneficiary_endpoint_kid = 3;
  string channel_class = 4;               // inst.eu.rtp | inst.za.rtgs | settlement.global.perpetual
  int32 heartbeat_interval_seconds = 5;
  bool perpetual_settlement = 6;
}

message TunnelReceipt {
  string tunnel_id = 1;
  string connection_id = 2;
  TunnelState state = 3;                  // PROVISIONED | HANDSHAKING | ACTIVE | DEMOTED | TORN_DOWN
  string kdf_fingerprint = 4;             // SHA-256 of the handshake KDF transcript
  google.protobuf.Timestamp active_at = 5;
}
```

### 5.2 Heartbeat envelope (JSON)

```json
POST /v1/koretunnel/heartbeat
Authorization: Bearer <koreid-endpoint-token>

{
  "tunnel_id": "kt_2026q2_8b4f1e7a2c9d",
  "sequence": 482117,
  "nonce": "a3f1c9d78e4b6c2d5f0a1e7b8c9d0e2f",
  "mac": "hmac-sha256:0x9ef30c1a4d8b5f2a6c7e0b1d3f5a7c9e1b3d5f7a9c0e1b3d5f7a9c0e1b3d5f7a",
  "endpoint_health": "OK"
}
```

### 5.3 Tunnel-lifecycle replay (CLI)

```bash
koretunnel replay \
    --tunnel kt_2026q2_8b4f1e7a2c9d \
    --include-heartbeats \
    --include-mac-events \
    --report /var/evidence/koretunnel/lifecycle.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KoreTunnel is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Counterparty endpoint impersonation on handshake | Endpoint certificates are KoreID-bound; mutual-TLS with KoreID chain validation; unbound certificates refuse at handshake. |
| Tampering | Mid-frame payload alteration | Payload LICK seal plus per-frame MAC; any MAC mismatch drops the frame and demotes the tunnel. |
| Repudiation | Counterparty denies a frame carried on the tunnel | Every frame is MAC-logged with deterministic nonce; KoreTunnelUetrSearchService reconstructs the frame ledger. |
| Information Disclosure | Side-channel observation of tunnel metadata | Metadata-minimised envelopes; telemetry redacts endpoint counterparties at the pulse boundary. |
| Denial of Service | Handshake-flood on a high-value endpoint | Per-endpoint provisioning envelope + rate-limited handshake queue + Sentinel escalation on sustained flood. |
| Elevation of Privilege | Re-use of a demoted tunnel | Demoted tunnels are in a signed denial set; frames submitted on a demoted tunnel are rejected at the edge and anchored as a refusal. |

### 6.2 Cryptographic Primitives

- TLS 1.3 with mutual authentication on every tunnel handshake
- HMAC-SHA256 LICK seal on every payload envelope
- Deterministic nonce per frame derived from handshake KDF (HKDF-SHA256)
- SHA-256 canonical hash of tunnel-lifecycle envelope anchored on KoreChain

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 27001 Annex A.10 / A.13 | Cryptography and communications security |
| NIST SP 800-52 Rev. 2 | TLS configuration guidance |
| CPMI-IOSCO PFMI Principle 17 | Operational risk on transport |
| SOC 2 Type II | Controls on secure transport |
| DORA Article 9 | ICT security and resilience |

### 6.4 Fail-Closed Posture

KoreTunnel is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KoreTunnel is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Tunnel establishment p99 | ≤ 250 ms | provision → active |
| Heartbeat miss-to-demotion | ≤ 3 misses | consecutive-miss threshold |
| Frame integrity | 100% | MAC-verified |
| Perpetual uptime | ≥ 99.995% | 30d rolling, per bound pair |
| Demoted-tunnel refusal | 100% | edge refuses demoted-tunnel frames |

### 7.2 Runbook Triggers

- **Heartbeat loss.** Three consecutive heartbeat misses demote the tunnel; counterparty is notified; re-handshake path engaged or quorum-signed reinstatement envelope requested.
- **MAC failure burst.** A burst of MAC failures triggers immediate demotion and a Sentinel `tunnel.integrity.breach` signal; KoreVault rotates the tunnel KDF material.
- **Endpoint certificate revocation.** KoreID revocation propagates within the finality window; active tunnels bound to the revoked cert are torn down; counterparty notified; re-provision requires a new KoreID cert.
- **Handshake flood.** Rate-limit envelope engages; Sentinel escalates sustained flood to corridor-level posture; non-admitted handshakes receive signed refusals.

### 7.3 Observability Surface

- KorePulse signals: `tunnel.provisioned`, `tunnel.active`, `tunnel.heartbeat`, `tunnel.demoted`, `tunnel.tornDown`, `tunnel.integrity.breach`.
- Metrics: `establishment_latency_ms`, `heartbeat_miss_count`, `mac_failure_rate`, `perpetual_uptime_pct`, `demoted_refusal_count`.
- Traces: provision → handshake → KDF derivation → transport → heartbeat → teardown.
- Dashboards: Tunnel Health, Heartbeat Discipline, MAC Integrity, Handshake Flood Monitor.
- Per-tunnel UETR in structured logs across the full lifecycle.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Tunnel-lifecycle envelope | KoreChain anchor + KoreVault retained |
| Handshake LICK seal | Signed handshake envelope |
| Heartbeat ledger | Cryptographic heartbeat chain, anchored per cycle |
| MAC-failure incident record | Signed incident envelope |
| Demotion record | Quorum-visible demotion anchored on KoreChain |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KoreTunnel is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — tunnel surface |
| Namespace | koretunnel-prod |
| Runtime | .NET 10 (`KoreTunnel.Module.csproj`) + gRPC + hardened TLS 1.3 channel |
| Container image | kmsacr.azurecr.io/koretunnel:v1.0.0-gdde744305c02 |
| Replica topology | 8 provisioner / 6 handshake / 12 transport / 4 heartbeat / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per transport replica; HPA on live-connection depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KoreTunnel holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Endpoint certificate + persona bind |
| KoreVault | KDF material custody |
| LICK | Handshake and payload seal |
| KoreNet.API | Tunnel open / teardown admission surface |
| KoreMesh | Mesh-level transport substrate |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KorePulse | Lifecycle signal stream |
| KoreChain | Lifecycle anchoring |
| Sentinel | Integrity-breach escalation |
| OmniView | Tunnel-health badges |
| KoreOrchestrator | Payload composition over active tunnels |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreTunnel. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Perpetual Settlement | A standing sovereign commitment of KoreTunnel — always-on settlement channel between bound counterparties. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| End-to-End Encryption | A standing sovereign commitment of KoreTunnel — tunnel-level tls 1.3 with mutual auth plus payload lick seal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Counterparty Bind | A standing sovereign commitment of KoreTunnel — koreid-bound endpoint pairs — no anonymous tunnels. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Heartbeat Enforcement | A standing sovereign commitment of KoreTunnel — idle tunnels cryptographically demoted; stale tunnels refused on re-use. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Replay Immunity | A standing sovereign commitment of KoreTunnel — deterministic-nonce every frame; duplicate frames rejected at the edge. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Observability | A standing sovereign commitment of KoreTunnel — korepulse visibility at tunnel, connection and endpoint level. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Teardown | A standing sovereign commitment of KoreTunnel — unilateral teardown on one side only; governed teardown requires quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Provision | A declared step in the canonical operational flow of KoreTunnel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Handshake | A declared step in the canonical operational flow of KoreTunnel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Transport | A declared step in the canonical operational flow of KoreTunnel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Heartbeat | A declared step in the canonical operational flow of KoreTunnel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Teardown | A declared step in the canonical operational flow of KoreTunnel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreTunnel. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KoreTunnel falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreTunnel is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KoreTunnel is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

<div class="page-break"></div>

## 9d. Jurisdictional Reach

KoreTunnel operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

<div class="page-break"></div>

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreTunnel produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koretunnel' — originating module identifier |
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

<div class="page-break"></div>

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by KoreTunnel in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Counterparty endpoint impersonation on handshake

**Adversary intent.** An actor attempts the following against KoreTunnel: counterparty endpoint impersonation on handshake. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Endpoint certificates are KoreID-bound; mutual-TLS with KoreID chain validation; unbound certificates refuse at handshake.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretunnel.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Mid-frame payload alteration

**Adversary intent.** An actor attempts the following against KoreTunnel: mid-frame payload alteration. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Payload LICK seal plus per-frame MAC; any MAC mismatch drops the frame and demotes the tunnel.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretunnel.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a frame carried on the tunnel

**Adversary intent.** An actor attempts the following against KoreTunnel: counterparty denies a frame carried on the tunnel. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every frame is MAC-logged with deterministic nonce; KoreTunnelUetrSearchService reconstructs the frame ledger.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretunnel.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreTunnel from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreTunnel. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreTunnel over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Provision.**

KoreTunnel performs the `provision` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Handshake.**

KoreTunnel performs the `handshake` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Transport.**

KoreTunnel performs the `transport` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Heartbeat.**

KoreTunnel performs the `heartbeat` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Teardown.**

KoreTunnel performs the `teardown` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KoreTunnel are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KT-01 | Endpoint impersonation at handshake | Catastrophic | KoreID-bound mTLS + chain validation + handshake refusal envelope; residual Low. |
| RR-KT-02 | Heartbeat-failure silent propagation | High | Three-miss demotion + Sentinel escalation + denial-set enforcement; residual Low. |
| RR-KT-03 | KDF-material compromise | Catastrophic | KoreVault-retained KDF material + automated rotation on MAC burst + quorum-signed reinstatement; residual Low. |
| RR-KT-04 | Demoted-tunnel reuse attempt | High | Edge denial set + Sentinel `tunnel.replay.attempt` signal + anchored refusal; residual Low. |
| RR-KT-05 | Handshake-flood saturation | Medium | Rate-limit envelope + HPA on handshake pool + corridor posture demotion; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Tunnel establishment p99 | ≤ 250 ms | request → encrypted frames ready |
| Heartbeat loss-tolerance | ≤ 3 consecutive misses | before demotion and re-handshake |
| Frame integrity | 100% | MAC-verified on every frame |
| Perpetual-settlement uptime | ≥ 99.995% | per bound counterparty pair, rolling 30d |
| Stale-tunnel re-use refusal | 100% | no traffic accepted on demoted tunnel |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- IETF RFC 8446 — TLS 1.3
- IETF RFC 5869 — HKDF
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-52 Rev. 2 — TLS configuration guidance
- ISO 27001 Annex A.10 / A.13 — Cryptography and communications security
- DORA Article 9 — ICT security and resilience
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- KoreNet internal: `KoreTunnel.Module/Services/KoreTunnelService.cs` (`KoreTunnelModuleService`)
- KoreNet internal: `KoreTunnel.Module/Services/PerpetualSettlementService.cs`
- KoreNet internal: `KoreTunnel.Module/Services/KoreTunnelUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-063.*
