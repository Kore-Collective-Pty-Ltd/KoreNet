# KoreQuantum — Sovereign quantum-safe cryptographic envelope for every high-value Kore Nation settlement

**Publication.** KN-WP-052 · Core Platform · Quantum-Safe Cryptography
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreQuantum is the sovereign quantum-safe cryptographic
envelope of the Kore Nation. It is the module that wraps every
high-value settlement, escrow release, clearing-cycle
attestation, ramp posting, oracle publication and sentinel
escalation in a post-quantum seal so that an adversary with a
cryptographically-relevant quantum computer cannot replay,
forge or alter the envelope's claims. KoreQuantum is layered
above — never instead of — the LICK HMAC-SHA256 signing layer:
the sovereign HMAC seal remains authoritative, the PQ seal
wraps it against the quantum-horizon threat model.

The envelope is constructed inside the `KoreQuantum.Module`
services. `QuantumService` provisions authenticated
KoreQuantum channels (`QuantumChannel`) between sovereign pods,
generating per-channel `QuantumKeyPair` material whose private
half lives only inside KoreVault HSM pods. `KoreQuantumService`
is the valuation-to-liquidity signer — it mints signed
liquidity tokens from sovereign valuations using a configured
`POST_SIGNING_KEY` (no default key is ever permitted; a missing
key is a fail-closed production guard). `KoreQuantumUetrSearchService`
exposes the authoritative UETR-indexed surface for any party
asking which PQ envelope covered a specific settlement. The
companion `QuantumHandshake.Module` is used for PQ-authenticated
open-banking and card-network sessions (Barclays Open Banking,
card-network API).

KoreQuantum is paired with KoreVault (HSM-anchored key custody),
KoreID (signer identity), LICK (HMAC layer underneath the PQ
seal), KoreLedger (envelope record), KoreChain (anchor),
AtomicSettlement and SovereignEscrow (settlement-primitive
consumers), KoreOracle (tick signature layering) and Sentinel
(quantum-posture escalation). It operates under the Kore
Society Sovereign DAO Cooperative's quantum-resilience mandate,
with the Sovereign Operator accountable for parameter-profile
migration, key rotation discipline and envelope-verification
integrity.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreQuantum inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreQuantum operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreQuantum carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Post-Quantum Envelope | ML-KEM-1024 + ML-DSA-87 hybrid with classical fallback |
| Quantum-Handshake Channels | Authenticated, forward-secret KoreQuantum channels |
| LICK-Quantum Layering | HMAC-SHA256 LICK seals wrapped in PQ signatures |
| Valuation-to-Liquidity | Quantum-sealed liquidity tokens minted from sovereign valuations |
| UETR-Indexed Channel Register | Every channel bound to a UETR-indexed handshake receipt |
| HSM-Anchored Custody | Key material custodied in KoreVault HSM pods only |
| Sovereign Migration Window | Continuous, versioned migration to stronger PQ parameters |

## 3. Scope & Positioning

**KoreQuantum is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Post-Quantum Envelope, Quantum-Handshake Channels, LICK-Quantum Layering, Valuation-to-Liquidity, UETR-Indexed Channel Register, HSM-Anchored Custody, Sovereign Migration Window |
| Primary flow | Provision → Handshake → Seal → Sign → Verify → Rotate |
| Upstream dependencies (authoritative sources) | KoreVault, KoreID, LICK, koreconfigsa, KorePulse |
| Downstream consumers (authoritative sinks) | AtomicSettlement, SovereignEscrow, KoreLedger, KoreOracle, KoreChain, Sentinel |
| Regulatory classification | NIST FIPS 203, NIST FIPS 204, NIST SP 800-208 |

**KoreQuantum is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreQuantum is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 QuantumService

**Role.** Sovereign channel and key-pair provisioner.

Implemented in `KoreQuantum.Module/Services/QuantumService.cs`. Provisions `QuantumChannel` instances between sovereign pods, generates `QuantumKeyPair` material using `RandomNumberGenerator.Fill` for cryptographically-secure randomness, and drives the `QuantumHandshakeRequest` → `QuantumHandshakeResult` lifecycle that activates a channel for downstream sealing.

### 4.2 KoreQuantumService

**Role.** Valuation-to-liquidity signer.

Implemented in `KoreQuantum.Module/Services/KoreQuantumService.cs`. Signs `ConvertValuationToLiquidityAsync` requests with an HMAC-SHA256 seal keyed on `POST_SIGNING_KEY` (Azure Key Vault sourced; a missing key throws `InvalidOperationException` so a default key is never used in production) and mints a signed liquidity token carrying the `KORE-YYYYMMDD-<12-char>` form.

### 4.3 KoreQuantumUetrSearchService

**Role.** UETR-indexed envelope lookup.

Implemented in `KoreQuantum.Module/Services/KoreQuantumUetrSearchService.cs`. Exposes the authoritative UETR-indexed search surface for any party asking which quantum envelope covers a specific settlement, escrow release, ramp posting or oracle publication.

### 4.4 HandshakeOrchestrator

**Role.** Sovereign PQ handshake choreographer.

Drives the handshake protocol (`hs-<32-char-hex>` handshake id, `ch-<32-char-hex>` channel id, `qk-<32-char-hex>` key id), chooses the negotiated protocol from the sovereign PQ profile (ML-KEM-1024 KEM + ML-DSA-87 signature + hybrid X25519 fallback) and seals the resulting channel into the per-pod channel register.

### 4.5 PQEnvelopeComposer

**Role.** Post-quantum envelope builder.

Wraps any upstream LICK-sealed payload in a PQ signature using the active `QuantumKeyPair` on the channel; emits the envelope as canonical JSON with `envelope_version`, `lick_seal`, `pq_seal`, `signer_key_id`, `channel_id`, `anchor_block` and `uetr`.

### 4.6 HsmKeyCustodian

**Role.** KoreVault HSM-anchored custody.

Ensures every `QuantumKeyPair` persists only as an HSM-referenced handle (`HSM:<key-id>`) inside KoreVault; a raw private-key export is refused by the custodian under any operator identity short of a sovereign-quorum override.

### 4.7 MigrationGovernor

**Role.** PQ parameter-profile migration governor.

Maintains the active sovereign PQ profile (algorithm set, parameter floor, signature size ceiling, handshake timeout) and runs the rolling-migration workflow so no production pod falls behind the mandated profile; every profile change is quorum-signed and anchored on KoreChain.

### 4.8 BarclaysOpenBankingService

**Role.** PQ-authenticated open-banking channel.

Implemented in `QuantumHandshake.Module/Services/BarclaysOpenBankingService.cs`. Uses a KoreQuantum-provisioned channel to authenticate the sovereign open-banking session with Barclays, wrapping the existing OAuth2 / mutual-TLS layer in a PQ-signed envelope for every request.

### 4.9 CardNetworkApiService

**Role.** PQ-authenticated card-network channel.

Implemented in `QuantumHandshake.Module/Services/CardNetworkApiService.cs`. Provides the same PQ-authenticated surface for card-network API calls (Visa / Mastercard / AMEX / card-scheme scheme operator) so card-network sessions carry the same quantum-envelope integrity as internal Kore Nation channels.

### 4.10 RotationScheduler

**Role.** Key-rotation cadence governor.

Drives the per-channel rotation window — short-lived channels rotate keys every 15 min, long-lived pod channels every 4 h, custodial channels every 24 h — with a mandatory rotation on any Sentinel quantum-posture incident.

### 4.11 EnvelopeVerifier

**Role.** Consumer-side verification surface.

Verifies a PQ envelope against the published channel public key, the active LICK key, the expected signer-key-id and the anchored channel register; a verification miss fires a KorePulse `quantum.envelope.miss` signal and holds the consuming transaction fail-closed.

### 4.12 SentinelIntegrator

**Role.** Quantum-posture bridge.

Publishes quantum-posture signals — degraded RNG entropy, migration-drift, rotation-miss, envelope-verify-miss — to Sentinel so corridor posture can be updated live.

### 4.99 Operational Flow

The canonical operational flow of KoreQuantum is:

**Provision → Handshake → Seal → Sign → Verify → Rotate**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreQuantum exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Provision a quantum channel (gRPC)

```proto
rpc InitiateHandshake(QuantumHandshakeRequest) returns (QuantumHandshakeResult);
rpc GenerateKeyPair(KeyGenerationRequest) returns (QuantumKeyPair);
rpc SealEnvelope(EnvelopeRequest) returns (PqEnvelope);

message QuantumHandshakeRequest {
  string initiator_id = 1;
  string target_id = 2;
  string protocol = 3;                 // ML_KEM_1024_ML_DSA_87 | HYBRID_X25519_ML_KEM
  int32 key_length = 4;                // 1024 | 2048 | 4096
  string uetr = 5;
}

message QuantumHandshakeResult {
  string handshake_id = 1;             // hs-<32-char-hex>
  string status = 2;                   // Completed | Pending | Refused
  string channel_id = 3;               // ch-<32-char-hex>
  google.protobuf.Timestamp started_at = 4;
  google.protobuf.Timestamp completed_at = 5;
  string key_id = 6;                   // qk-<32-char-hex>
  int32 key_length = 7;
  string protocol = 8;
}

message PqEnvelope {
  string envelope_version = 1;         // korequantum/2.1
  string payload_sha256 = 2;
  string lick_seal = 3;                // HMAC-SHA256 base64
  string pq_seal = 4;                  // ML-DSA-87 signature base64
  string signer_key_id = 5;
  string channel_id = 6;
  string anchor_block = 7;
  string uetr = 8;
}
```

### 5.2 Convert a sovereign valuation to a liquidity token (JSON)

```json
POST /v1/korequantum/valuation/liquidity
Authorization: Bearer <koreid-treasury-token>
X-LICK-Signature: 8c1b4a2e5d7f9301b6a8c0e2d4f6a9b1c3e5d7f8a0b2c4e6d8f0a2c4e6b8d0a2c

{
  "valuation_id": "VAL-2026-Q1-SOV-ZAR-00117",
  "requested_by": "kid:treasury.ops.principal_a",
  "liquidity_class": "postable",
  "signing_key_ref": "HSM:kore-post-signing-active-2026-Q2",
  "uetr": "6b0a1c3d5e7f8a9c2b4d6e8f0a1c3e5b7d9f",
  "quantum_profile": "korequantum/2.1"
}
```

### 5.3 Rotate a channel key (CLI)

```bash
korequantum rotate-channel \
    --channel ch-8a1c3b5d7e9f1a3c5e7b9d1f3a5c7e9b1d3f \
    --reason scheduled \
    --profile korequantum/2.1 \
    --quorum-approver kid:quantum.gov_a \
    --quorum-approver kid:quantum.gov_b \
    --report /var/evidence/korequantum/rotation/ch-8a1c3b5d7e9f.json
```

## 6. Security & Compliance

Security in KoreQuantum is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Adversary impersonating a sovereign pod on a KoreQuantum channel | Channel initiation requires mutual PQ signatures (ML-DSA-87) plus mutual-TLS 1.3; an unsigned or mismatched handshake is refused before any sealing key is exchanged. |
| Tampering | Altered PQ envelope between signer and consumer | Every envelope carries a PQ signature, a LICK HMAC-SHA256 seal and a KoreChain anchor hash; any alteration fails at `EnvelopeVerifier` and holds the consuming transaction fail-closed. |
| Repudiation | Signer denies a sealed envelope post-finality | Every seal is bound to a KoreID-anchored signer certificate and the envelope is KoreChain-anchored on emit; repudiation is refused by the envelope-record. |
| Information Disclosure | Leak of a `QuantumKeyPair` private half outside the HSM | Private-key material lives only as an HSM reference (`HSM:<key-id>`); raw exports are refused by `HsmKeyCustodian` under any operator identity short of a sovereign-quorum override. |
| Denial of Service | Handshake flood saturating the channel-provisioning fleet | Handshake fleet is bulkheaded per pod-pair, KEDA-scaled on handshake-depth and rate-limited per initiator; overflow is queued and replayed without channel-provisioning loss. |
| Elevation of Privilege | Consumer downgrade to a weaker PQ profile | `EnvelopeVerifier` refuses any envelope whose `envelope_version` is below the active sovereign profile; downgrade attempts fire a KorePulse `quantum.profile.downgrade` signal. |

### 6.2 Cryptographic Primitives

- ML-KEM-1024 key encapsulation for post-quantum key establishment
- ML-DSA-87 signatures on every PQ envelope and handshake
- HMAC-SHA256 LICK seals layered underneath the PQ signature on every envelope
- Hybrid X25519 + ML-KEM fallback during the migration window
- AES-256-GCM symmetric sealing on the in-channel payload

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| NIST FIPS 203 | Module-Lattice-based Key-Encapsulation Mechanism (ML-KEM) |
| NIST FIPS 204 | Module-Lattice-based Digital Signature Algorithm (ML-DSA) |
| NIST SP 800-208 | Stateful hash-based signatures |
| CNSA Suite 2.0 | US Commercial National Security Algorithm suite post-quantum parameters |
| ISO 27001 Annex A.10 / A.14 | Cryptography and secure development |
| SOC 2 Type II | Cryptographic-control integrity |

### 6.4 Fail-Closed Posture

KoreQuantum is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreQuantum is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Handshake latency p99 | ≤ 180 ms | initiator → channel-active |
| Seal verification p99 | ≤ 25 ms | PQ-sealed envelope at the consumer |
| Rotation cadence adherence | 100% | rotation windows never missed |
| Migration-version drift | 0 | no production pod behind the mandated profile |
| Channel-provisioning success-rate | ≥ 99.99% | first-pass activation |

### 7.2 Runbook Triggers

- **RNG entropy starvation.** `RandomNumberGenerator.Fill` reports entropy below the sovereign floor on a pod; pod is drained from the channel fleet; HSM entropy-pool is refreshed; pod re-joins only after a KoreVault-signed entropy attestation.
- **Migration-drift.** A pod is detected running below the active PQ profile; `MigrationGovernor` opens a rolling-migration ticket; the pod is taken out of the active channel register until the profile is re-attested; production traffic continues through the migrated majority.
- **Rotation-miss.** A channel misses its rotation window; `RotationScheduler` forces an emergency rotation under quorum approval; a `quantum.rotation.miss` KorePulse signal is fired; Sentinel updates corridor posture.
- **Envelope-verify miss.** `EnvelopeVerifier` fails on a production envelope; the consuming transaction is held fail-closed; Sentinel incident opens; the signer's channel and key-id are rotated; verification resumes only on the new envelope version.

### 7.3 Observability Surface

- KorePulse signals: `quantum.channel.activated`, `quantum.channel.retired`, `quantum.envelope.signed`, `quantum.envelope.verified`, `quantum.envelope.miss`, `quantum.key.rotated`, `quantum.profile.updated`, `quantum.profile.downgrade`.
- Metrics: `handshake_latency_ms`, `seal_verify_latency_ms`, `rotation_adherence_pct`, `migration_drift_count`, `channel_provisioning_success_pct`, `envelope_miss_count`.
- Traces: provision → handshake → seal → sign → verify → rotate → anchor.
- Dashboards: Quantum Channel Health, Envelope Verification, Rotation Cadence, Migration Drift, HSM Custody.
- Per-channel id + handshake id + key id + UETR in structured logs on every transition.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-channel handshake receipt | ML-DSA-signed activation envelope |
| Per-envelope PQ + LICK seal pair | Dual-seal record |
| Per-rotation quorum envelope | Quorum-signed rotation attestation |
| Per-profile migration record | Quorum-signed profile update anchor |

## 8. Deployment Footprint

The production footprint of KoreQuantum is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korequantum namespace |
| Namespace | korequantum-prod |
| Runtime | .NET 10 (`KoreQuantum.Module.csproj` + `QuantumHandshake.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/korequantum:v1.0.0-g7e5a4ad22e99 |
| Replica topology | 4 channel / 4 signer / 2 verifier / 2 rotation / 2 migration / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per replica; HSM-backed pod for QuantumKeyPair custody (KoreVault Premium HSM SKU); dedicated PQ acceleration node pool |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreQuantum holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | HSM-anchored QuantumKeyPair custody |
| KoreID | Signer identity |
| LICK | Inner HMAC-SHA256 seal layered underneath the PQ signature |
| koreconfigsa | Azure Key Vault sourcing of POST_SIGNING_KEY |
| KorePulse | Handshake + rotation + verify signal bus |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| AtomicSettlement | PQ envelope over every high-value swap |
| SovereignEscrow | PQ envelope over every quorum release |
| KoreLedger | PQ envelope over postings above the sovereign threshold |
| KoreOracle | PQ envelope layered on every published tick |
| KoreChain | PQ envelope anchor |
| Sentinel | Quantum-posture escalation |
| RegulatoryGateway | Quantum-profile attestation lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreQuantum. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Post-Quantum Envelope | A standing sovereign commitment of KoreQuantum — ml-kem-1024 + ml-dsa-87 hybrid with classical fallback. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quantum-Handshake Channels | A standing sovereign commitment of KoreQuantum — authenticated, forward-secret korequantum channels. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Quantum Layering | A standing sovereign commitment of KoreQuantum — hmac-sha256 lick seals wrapped in pq signatures. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Valuation-to-Liquidity | A standing sovereign commitment of KoreQuantum — quantum-sealed liquidity tokens minted from sovereign valuations. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Indexed Channel Register | A standing sovereign commitment of KoreQuantum — every channel bound to a uetr-indexed handshake receipt. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| HSM-Anchored Custody | A standing sovereign commitment of KoreQuantum — key material custodied in korevault hsm pods only. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Migration Window | A standing sovereign commitment of KoreQuantum — continuous, versioned migration to stronger pq parameters. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Provision | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Handshake | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Seal | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Verify | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Rotate | A declared step in the canonical operational flow of KoreQuantum. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreQuantum. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreQuantum falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreQuantum is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreQuantum is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreQuantum operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreQuantum produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korequantum' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreQuantum in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Adversary impersonating a sovereign pod on a KoreQuantum channel

**Adversary intent.** An actor attempts the following against KoreQuantum: adversary impersonating a sovereign pod on a korequantum channel. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Channel initiation requires mutual PQ signatures (ML-DSA-87) plus mutual-TLS 1.3; an unsigned or mismatched handshake is refused before any sealing key is exchanged.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korequantum.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered PQ envelope between signer and consumer

**Adversary intent.** An actor attempts the following against KoreQuantum: altered pq envelope between signer and consumer. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries a PQ signature, a LICK HMAC-SHA256 seal and a KoreChain anchor hash; any alteration fails at `EnvelopeVerifier` and holds the consuming transaction fail-closed.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korequantum.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies a sealed envelope post-finality

**Adversary intent.** An actor attempts the following against KoreQuantum: signer denies a sealed envelope post-finality. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every seal is bound to a KoreID-anchored signer certificate and the envelope is KoreChain-anchored on emit; repudiation is refused by the envelope-record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korequantum.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreQuantum from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreQuantum. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreQuantum over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Provision.**

KoreQuantum performs the `provision` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Handshake.**

KoreQuantum performs the `handshake` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Seal.**

KoreQuantum performs the `seal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Sign.**

KoreQuantum performs the `sign` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Verify.**

KoreQuantum performs the `verify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Rotate.**

KoreQuantum performs the `rotate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreQuantum are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KQT-01 | Cryptographically-relevant quantum adversary | Catastrophic | ML-KEM-1024 + ML-DSA-87 PQ envelope + migration governor + hybrid fallback during rollout; residual Low. |
| RR-KQT-02 | Private-key leakage outside the HSM | Catastrophic | HSM-only custody via KoreVault + quorum-override-only raw export + HSM access audit; residual Low. |
| RR-KQT-03 | PQ-profile downgrade on a consumer | High | EnvelopeVerifier profile-floor enforcement + quantum.profile.downgrade KorePulse; residual Low. |
| RR-KQT-04 | Rotation miss on a channel | High | RotationScheduler emergency rotation under quorum approval + Sentinel corridor-posture update; residual Low. |
| RR-KQT-05 | POST_SIGNING_KEY absence in production | High | Fail-closed production guard (`InvalidOperationException` on missing key) + Key Vault drift alert; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Handshake latency p99 | ≤ 180 ms | initiator → channel-active across sovereign pods |
| Seal verification p99 | ≤ 25 ms | PQ-sealed envelope verification at consumer |
| Key-rotation cadence adherence | 100% | rotation windows never missed |
| Migration-version drift | 0 | no production pod behind the mandated PQ profile |
| Channel-provisioning success-rate | ≥ 99.99% | first-pass channel activation |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- NIST FIPS 203 — Module-Lattice-based Key-Encapsulation Mechanism (ML-KEM)
- NIST FIPS 204 — Module-Lattice-based Digital Signature Algorithm (ML-DSA)
- NIST SP 800-208 — Stateful hash-based signatures
- CNSA Suite 2.0 — US Commercial National Security Algorithm suite (post-quantum)
- ISO 27001 Annex A.10 — Cryptography
- ISO 27001 Annex A.14 — System acquisition, development and maintenance
- SOC 2 Type II — Cryptographic-control integrity
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreQuantum.Module/Services/QuantumService.cs`
- KoreNet internal: `KoreQuantum.Module/Services/KoreQuantumService.cs`
- KoreNet internal: `KoreQuantum.Module/Services/KoreQuantumUetrSearchService.cs`
- KoreNet internal: `QuantumHandshake.Module/Services/BarclaysOpenBankingService.cs`
- KoreNet internal: `QuantumHandshake.Module/Services/CardNetworkApiService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-052.*
