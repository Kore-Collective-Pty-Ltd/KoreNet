# AtomicSettlement — Sovereign atomic swap and multi-leg atomic settlement primitive of the Kore Nation

**Publication.** KN-WP-053 · Core Platform · Settlement Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

AtomicSettlement is the sovereign all-or-nothing settlement
primitive of the Kore Nation. It is the module that guarantees
that a multi-leg settlement — whether a two-chain atomic swap
between KoreChain and Bitcoin or Ethereum, or a multi-leg
sovereign multi-rail settlement across the platform's
nostro / vostro estate — either crystallises in full or does
not crystallise at all. Partial-leg finality is not a
permissible state; the primitive fails closed the moment a
single leg's crystallisation is uncertain, and recomposes only
after remediation.

The primitive is implemented through `AtomicSettlement.Module`
services. `AtomicSettlementService` initiates hash-timelock
atomic swaps by generating a 32-byte secret inside
`RandomNumberGenerator`, hashing it with SHA-256 to produce the
secret hash, locking the counterparty value against that hash
on KoreChain, and driving the HTLC lifecycle — initiate,
complete (secret reveal), refund (timelock expiry). For multi-
leg sovereign settlements the same service composes an
`AtomicSettlementRequest` from a list of `SettlementLeg`
records, binds every leg to a LICK signature, and posts the
settlement envelope to KoreChain; `FinalizeSettlementAsync`
crystallises every leg together against the anchored envelope.
UETR-indexed lookups are exposed through the service's
`GetSwapAsync` / `GetActiveSwapsAsync` surface.

AtomicSettlement is paired with KoreChain (on-chain anchor of
every swap and settlement), KoreLedger (off-chain posting
substrate), KoreID (initiator / participant identity), LICK
(operation sealing), SovereignEscrow (contingent-release
binding), PaymentFinality (crystallisation gate), FX (cross-
currency leg coupling), Stablecoin (digital-leg tokens),
Sentinel (partial-leg escalation) and KoreQuantum (PQ envelope
over every high-value swap). It operates under the Kore Society
Sovereign DAO Cooperative's atomic-settlement mandate, with the
Sovereign Operator accountable for HTLC discipline, multi-leg
integrity and triple-anchor completion.

This white paper defines, in sovereign institutional terms, the constitutional role of AtomicSettlement inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *AtomicSettlement operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

AtomicSettlement carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| All-or-Nothing Finality | Every leg of the settlement crystallises, or none does |
| HTLC Discipline | Hash-timelock-contract primitive with 32-byte secret + SHA-256 hash |
| Multi-Leg Orchestration | Sovereign multi-leg settlements across rails and chains |
| LICK-Sealed Operations | Every initiate / complete / refund is LICK-sealed |
| KoreChain Triple-Anchor | KoreChain + BTC + ETH anchors on the settlement envelope |
| Deterministic Replay | Swap and settlement lifecycle replayable from evidence |
| Fail-Closed on Partial | Partial-leg failure is never silently rolled back |

## 3. Scope & Positioning

**AtomicSettlement is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | All-or-Nothing Finality, HTLC Discipline, Multi-Leg Orchestration, LICK-Sealed Operations, KoreChain Triple-Anchor, Deterministic Replay, Fail-Closed on Partial |
| Primary flow | Initiate → Lock → Reveal → Finalise → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, LICK, KoreVault, koreconfigsa, KoreQuantum, fabricdata |
| Downstream consumers (authoritative sinks) | KoreChain, KoreLedger, SovereignEscrow, PaymentFinality, FX, Stablecoin |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8 / 9, CPMI-IOSCO PFMI Principle 10, BIS Annex D — Cross-border payment interoperability |

**AtomicSettlement is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

AtomicSettlement is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 AtomicSettlementService

**Role.** Authoritative atomic-settlement orchestrator.

Implemented in `AtomicSettlement.Module/Services/AtomicSettlementService.cs`. Owns the atomic-swap and multi-leg atomic-settlement lifecycles; composes the `AtomicSwapRequest` → `SettlementResult` surface, enforces LICK authorisation headers on every outbound call to KoreChain, and persists the swap / settlement record through Fabric.Data.

### 4.2 SecretComposer

**Role.** 32-byte secret generator.

Generates the per-swap 32-byte secret using `RandomNumberGenerator.Create()` into a stack-allocated byte array, hex-encodes the secret, computes the SHA-256 hash and publishes `secret_hash` as the counterparty-visible locking primitive while the raw secret is held under KoreVault custody.

### 4.3 HtlcLockEngine

**Role.** HTLC lock dispatcher.

Posts the initiate envelope to `POST {korechain}/atomicswap/initiate` with the swap id, source / destination chain, initiator / participant address, amounts, currencies, `secret_hash`, `timelock_hours` and `lick_signature`; receives the counterparty-observable lock transaction hash.

### 4.4 HtlcRevealEngine

**Role.** Secret-reveal completer.

Implements `CompleteAtomicSwapAsync`: the participant reveals the pre-image by posting the secret plus a fresh `lick_signature`; the engine relays the reveal to KoreChain, observes the counterparty claim on the destination chain, and composes the `SettlementResult` with the crystallisation transaction hash.

### 4.5 HtlcRefundEngine

**Role.** Timelock-refund executor.

Implements `RefundAtomicSwapAsync`: on timelock expiry without a secret reveal, the initiator posts a refund envelope, the engine unwinds the lock on the source chain and the SettlementResult records the refund crystallisation hash.

### 4.6 MultiLegComposer

**Role.** Sovereign multi-leg envelope builder.

Implements `InitiateAtomicSettlementAsync`: composes the atomic multi-leg envelope from the list of `SettlementLeg` records (from-address, to-address, amount, currency, chain), binds every leg to the same `lick_signature` and posts the envelope to KoreChain under one finality anchor.

### 4.7 MultiLegFinaliser

**Role.** All-or-nothing crystalliser.

Implements `FinalizeSettlementAsync`: drives the per-leg crystallisation watcher; if every leg clears against the anchored envelope, the settlement is crystallised; if any leg fails to crystallise before the envelope deadline, the entire settlement is reversed against the envelope anchor.

### 4.8 LickAuthInjector

**Role.** Sovereign LICK authorisation bootstrap.

Implements `AddLickAuthHeaders`: reads the module's LICK HMAC key through Azure Key Vault, derives the per-request LICK signature over the canonical method + path + payload hash + nonce, and injects it as the `X-LICK-Signature` header on every outbound KoreChain and Fabric.Data call.

### 4.9 TripleAnchorDispatcher

**Role.** KoreChain + BTC + ETH anchor fan-out.

Publishes the settlement envelope hash to KoreChain, Bitcoin (via the KoreChain relay) and Ethereum (via the KoreChain relay) so the envelope carries the sovereign triple anchor mandated for high-value atomic operations.

### 4.10 SwapQueryService

**Role.** Lifecycle read surface.

Implements `GetSwapAsync` / `GetActiveSwapsAsync`: returns the `SwapInfo` record — swap id, chains, addresses, amounts, secret hash, status, created / expires timestamps — and the active-swap roster for operator and counterparty review.

### 4.11 AuditTrailBinder

**Role.** IAuditTrail integration.

Emits an `AtomicSwap.Initiated` / `Completed` / `Refunded` / `Settled` audit event on every lifecycle transition through `IAuditTrail.LogAsync`, carrying the swap id, chains, `secret_hash`, transaction hash and the LICK-signed payload.

### 4.12 EscrowCoupler

**Role.** SovereignEscrow binding.

On contingent-release settlements, binds the atomic envelope to a SovereignEscrow quorum-release envelope so the atomic crystallisation and the escrow release crystallise together or neither does; partial states are refused by the coupler.

### 4.99 Operational Flow

The canonical operational flow of AtomicSettlement is:

**Initiate → Lock → Reveal → Finalise → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

AtomicSettlement exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Initiate an atomic swap (gRPC)

```proto
rpc InitiateAtomicSwap(AtomicSwapRequest) returns (SettlementResult);
rpc CompleteAtomicSwap(CompleteRequest) returns (SettlementResult);
rpc RefundAtomicSwap(RefundRequest) returns (SettlementResult);
rpc InitiateAtomicSettlement(AtomicSettlementRequest) returns (SettlementResult);
rpc FinalizeSettlement(FinalizeRequest) returns (SettlementResult);

message AtomicSwapRequest {
  string source_chain = 1;             // korechain | bitcoin | ethereum
  string destination_chain = 2;
  string initiator_address = 3;
  string participant_address = 4;
  string source_amount = 5;            // decimal string
  string source_currency = 6;          // ZAR | USD | EUR | BTC | ETH | koreUSD
  string destination_amount = 7;
  string destination_currency = 8;
  int32 timelock_hours = 9;
  string lick_signature = 10;
  string uetr = 11;
}

message SettlementResult {
  bool success = 1;
  string operation_id = 2;             // ASWP-<32-char-hex> | ASET-<32-char-hex>
  string status = 3;                   // Initiated | Completed | Refunded | Finalised | Reversed
  string secret_hash = 4;              // SHA-256 hex of 32-byte secret
  string transaction_hash = 5;
  google.protobuf.Timestamp timestamp = 6;
  string error_message = 7;
}

message AtomicSettlementRequest {
  string source_chain = 1;
  string destination_chain = 2;
  repeated SettlementLeg legs = 3;
  string lick_signature = 4;
  string uetr = 5;
}

message SettlementLeg {
  string from_address = 1;
  string to_address = 2;
  string amount = 3;
  string currency = 4;
  string chain = 5;
}
```

### 5.2 Post a multi-leg atomic settlement (JSON)

```json
POST /v1/atomicsettlement/initiate
Authorization: Bearer <koreid-treasury-token>
X-LICK-Signature: b7a3d61f9c2a8e40e95f2b6d1c3a5e7b9d0f2a4c6b8d0f2a4c6e8b0d2f4a6c8e0b

{
  "source_chain": "korechain",
  "destination_chain": "ethereum",
  "legs": [
    {
      "from_address": "kc1qtreasurypooly8d2hs8v9m3a0x7c5b1a2e",
      "to_address": "kc1qsettlementbufferj4k9s7r2t8v0n6m3b1c",
      "amount": "12500000.00",
      "currency": "koreUSD",
      "chain": "korechain"
    },
    {
      "from_address": "0x9c4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a",
      "to_address": "0xe1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0",
      "amount": "12500000.00",
      "currency": "USDC",
      "chain": "ethereum"
    }
  ],
  "lick_signature": "3c5e7a9b1d3f5a7c9e1b3d5f7a9c1e3b5d7f9a1c",
  "uetr": "3b5d7f9a1c3e5b7d9f1a3c5e7b9d1f3a5c7e"
}
```

### 5.3 Query an active swap (CLI)

```bash
atomicsettlement get-swap \
    --swap-id ASWP-7a9c1b3d5e7f9a1c3b5d7e9f1a3c5b7d9f1a \
    --include-triple-anchor \
    --include-lick-signature \
    --report /var/evidence/atomicsettlement/swap.json
```

## 6. Security & Compliance

Security in AtomicSettlement is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Counterparty impersonation on swap initiation | Every `AtomicSwapRequest` is bound to a KoreID-authenticated initiator and a published participant address; mutual-TLS 1.3 plus LICK seal on the initiate envelope rejects spoofed requests at the KoreChain edge. |
| Tampering | Altered secret hash between initiate and complete | The `secret_hash` is SHA-256 over a 32-byte `RandomNumberGenerator`-generated secret; any alteration fails the KoreChain lock-record verification and the reveal is refused. |
| Repudiation | Participant denies having revealed the secret | Reveal is posted with a fresh `lick_signature` over the swap id plus secret, persisted on KoreChain and mirrored on BTC / ETH; repudiation is refused by the on-chain record. |
| Information Disclosure | Leak of pre-reveal secret material | The raw secret lives only in KoreVault custody until the participant reveal window opens; pre-reveal reads are refused by the vault at the policy gate. |
| Denial of Service | Timelock-forcing attack by flooding the reveal surface | Reveal surface is KEDA-scaled, rate-limited per swap, and the `HtlcRefundEngine` is pre-scheduled against the timelock so genuine refunds crystallise on expiry regardless of reveal-flood. |
| Elevation of Privilege | Unauthorised multi-leg initiation | `InitiateAtomicSettlementAsync` requires a quorum-signed LICK envelope on the list of `SettlementLeg` records; an unsigned or under-quorum envelope is refused before the KoreChain post. |

### 6.2 Cryptographic Primitives

- SHA-256 hash-timelock primitive on every atomic swap
- HMAC-SHA256 LICK seals on initiate / complete / refund / settle envelopes
- Mutual-TLS 1.3 on every KoreChain and Fabric.Data outbound call
- BLS threshold signatures on multi-leg settlement envelopes
- Ed25519 / ECDSA counterparty-address signatures per source / destination chain

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 / 9 | Settlement finality and money settlements |
| CPMI-IOSCO PFMI Principle 10 | Physical settlement integrity |
| BIS Annex D — Cross-border payment interoperability | Atomic cross-border settlement principles |
| FATF Recommendation 16 | Wire-transfer transparency |
| ISO 27001 Annex A.12 / A.13 | Operations and communications security |
| SOC 2 Type II | Settlement-surface integrity |

### 6.4 Fail-Closed Posture

AtomicSettlement is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

AtomicSettlement is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Swap initiation p99 | ≤ 350 ms | request accepted → locked on chain |
| Reveal-to-finalise p99 | ≤ 900 ms | secret reveal → all-legs crystallised |
| Atomic-coupling integrity | 100% | no silently-partial settlements |
| Refund-window adherence | 100% | every timelock refund honoured |
| Triple-anchor completion rate | ≥ 99.99% | KoreChain + BTC + ETH anchors landed |

### 7.2 Runbook Triggers

- **Counterparty no-show at reveal.** Participant does not reveal the secret inside the timelock; `HtlcRefundEngine` auto-posts the refund at timelock expiry; funds return to the initiator under the original LICK signature and the swap is closed as REFUNDED.
- **Destination-chain confirmation lag.** Destination-chain confirmation lags the sovereign deadline; `MultiLegFinaliser` holds the settlement in `FINALISING`; if the deadline lapses, the entire multi-leg settlement is reversed against the KoreChain anchor; a sovereign incident opens.
- **Triple-anchor partial.** KoreChain + BTC + ETH anchor fan-out completes on two of three anchors; `TripleAnchorDispatcher` retries the missing anchor with exponential back-off; if the anchor still fails to land, Sentinel escalates and the envelope is flagged `ANCHOR_DEGRADED` until completion.
- **LICK authorisation miss.** `AddLickAuthHeaders` fails to inject the signature (Key Vault outage or missing secret); every outbound call is refused fail-closed; operator is paged; no swap / settlement proceeds without a valid LICK header.

### 7.3 Observability Surface

- KorePulse signals: `atomic.swap.initiated`, `atomic.swap.revealed`, `atomic.swap.completed`, `atomic.swap.refunded`, `atomic.settlement.initiated`, `atomic.settlement.finalised`, `atomic.settlement.reversed`, `atomic.anchor.landed`.
- Metrics: `swap_initiation_latency_ms`, `reveal_to_finalise_latency_ms`, `refund_rate`, `triple_anchor_completion_pct`, `multi_leg_finality_rate`, `lick_auth_miss_count`.
- Traces: initiate → lock → reveal → finalise → anchor.
- Dashboards: Atomic Swap Lifecycle, Multi-Leg Finality, Triple-Anchor Health, Refund Volume, LICK-Auth Health.
- Per-swap id + UETR + secret hash + anchor block in structured logs on every transition.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-swap lock record | KoreChain-anchored initiate envelope |
| Per-swap reveal / refund record | LICK-sealed completion envelope |
| Per-settlement multi-leg envelope | LICK-sealed, anchored settlement record |
| Per-settlement triple-anchor receipt | KoreChain + BTC + ETH anchor chain |

## 8. Deployment Footprint

The production footprint of AtomicSettlement is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — atomicsettlement namespace |
| Namespace | atomicsettlement-prod |
| Runtime | .NET 10 (`AtomicSettlement.Module.csproj`) + gRPC client to Fabric.Data |
| Container image | kmsacr.azurecr.io/atomicsettlement:v1.0.0-g4616d8125a4f |
| Replica topology | 4 initiate / 4 reveal / 2 refund / 4 multi-leg / 2 finaliser / 2 anchor / 2 query |
| Resource footprint (per replica) | 4 vCPU / 8Gi per replica; dedicated mutual-TLS egress to KoreChain, Bitcoin relay and Ethereum relay endpoints; active-active across two sovereign regions |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

AtomicSettlement holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Initiator + participant identity |
| LICK | Operation sealing key |
| KoreVault | Pre-reveal secret custody |
| koreconfigsa | Azure Key Vault sourcing of LICK_HMAC_SECRET |
| KoreQuantum | PQ envelope over high-value swaps |
| fabricdata | Swap / settlement record persistence |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | On-chain anchor of every swap and settlement |
| KoreLedger | Off-chain posting substrate |
| SovereignEscrow | Contingent-release binding |
| PaymentFinality | Crystallisation gate |
| FX | Cross-currency leg coupling |
| Stablecoin | Digital-leg tokens |
| Sentinel | Partial-leg escalation |
| RegulatoryGateway | Cross-border settlement disclosure lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of AtomicSettlement. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| All-or-Nothing Finality | A standing sovereign commitment of AtomicSettlement — every leg of the settlement crystallises, or none does. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| HTLC Discipline | A standing sovereign commitment of AtomicSettlement — hash-timelock-contract primitive with 32-byte secret + sha-256 hash. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Multi-Leg Orchestration | A standing sovereign commitment of AtomicSettlement — sovereign multi-leg settlements across rails and chains. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Sealed Operations | A standing sovereign commitment of AtomicSettlement — every initiate / complete / refund is lick-sealed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Triple-Anchor | A standing sovereign commitment of AtomicSettlement — korechain + btc + eth anchors on the settlement envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Replay | A standing sovereign commitment of AtomicSettlement — swap and settlement lifecycle replayable from evidence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed on Partial | A standing sovereign commitment of AtomicSettlement — partial-leg failure is never silently rolled back. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Initiate | A declared step in the canonical operational flow of AtomicSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Lock | A declared step in the canonical operational flow of AtomicSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reveal | A declared step in the canonical operational flow of AtomicSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Finalise | A declared step in the canonical operational flow of AtomicSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of AtomicSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within AtomicSettlement. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by AtomicSettlement falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in AtomicSettlement is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

AtomicSettlement is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

AtomicSettlement operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by AtomicSettlement produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'atomicsettlement' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by AtomicSettlement in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Counterparty impersonation on swap initiation

**Adversary intent.** An actor attempts the following against AtomicSettlement: counterparty impersonation on swap initiation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every `AtomicSwapRequest` is bound to a KoreID-authenticated initiator and a published participant address; mutual-TLS 1.3 plus LICK seal on the initiate envelope rejects spoofed requests at the KoreChain edge.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicsettlement.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered secret hash between initiate and complete

**Adversary intent.** An actor attempts the following against AtomicSettlement: altered secret hash between initiate and complete. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** The `secret_hash` is SHA-256 over a 32-byte `RandomNumberGenerator`-generated secret; any alteration fails the KoreChain lock-record verification and the reveal is refused.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicsettlement.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Participant denies having revealed the secret

**Adversary intent.** An actor attempts the following against AtomicSettlement: participant denies having revealed the secret. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Reveal is posted with a fresh `lick_signature` over the swap id plus secret, persisted on KoreChain and mirrored on BTC / ETH; repudiation is refused by the on-chain record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicsettlement.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing AtomicSettlement from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in AtomicSettlement. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to AtomicSettlement over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Initiate.**

AtomicSettlement performs the `initiate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Lock.**

AtomicSettlement performs the `lock` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Reveal.**

AtomicSettlement performs the `reveal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Finalise.**

AtomicSettlement performs the `finalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

AtomicSettlement performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for AtomicSettlement are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ATS-01 | Silently-partial multi-leg settlement | Catastrophic | All-or-nothing envelope contract + MultiLegFinaliser per-leg confirmation + reversal-against-anchor on deadline; residual Low. |
| RR-ATS-02 | Secret leakage before reveal window | Catastrophic | KoreVault pre-reveal custody + policy-gate on vault read + timelock envelope discipline; residual Low. |
| RR-ATS-03 | Triple-anchor failure on KoreChain + BTC + ETH | High | TripleAnchorDispatcher exponential retry + Sentinel ANCHOR_DEGRADED flag + manual re-anchor path; residual Medium. |
| RR-ATS-04 | LICK authorisation miss on an outbound call | High | Fail-closed refusal on missing LICK header + Key Vault drift alert + operator page; residual Low. |
| RR-ATS-05 | Counterparty no-show at reveal | Medium | HtlcRefundEngine auto-refund at timelock expiry + initiator notification + swap closed as REFUNDED; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Swap initiation p99 | ≤ 350 ms | request accepted → locked on chain |
| Reveal-to-finalise p99 | ≤ 900 ms | secret reveal → all-legs crystallised |
| Atomic-coupling integrity | 100% | no silently-partial settlements in production |
| Refund-window adherence | 100% | every timelock refund honoured |
| Triple-anchor completion rate | ≥ 99.99% | KoreChain + BTC + ETH anchors landed |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- CPMI-IOSCO PFMI Principle 9 — Money settlements
- CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity
- BIS Annex D — Cross-border payment interoperability
- FATF Recommendation 16 — Wire-transfer transparency
- ISO 27001 Annex A.12 / A.13 — Operations and communications security
- SOC 2 Type II — Settlement-surface integrity
- NIST FIPS 180-4 — SHA-256
- IETF RFC 9380 — BLS signatures
- KoreNet internal: `AtomicSettlement.Module/Services/AtomicSettlementService.cs`
- KoreNet internal: `AtomicSettlement.Module/Services/IAtomicSettlementService.cs`
- KoreNet internal: `KoreChain.Module` — on-chain anchor relay

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-053.*
