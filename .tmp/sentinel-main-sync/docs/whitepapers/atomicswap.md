# AtomicSwap — Sovereign cross-chain atomic swap engine — hash time-locked contracts with KoreChain anchoring and KoreID-bound counterparties

**Publication.** KN-WP-054 · Core Platform · Cross-Chain Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

AtomicSwap is the sovereign cross-chain primitive of the Kore
Nation. It is the single module inside the platform authorised
to bind value across heterogeneous ledgers under a hash time-
locked contract (HTLC), and it is the only surface through
which a counterparty on one chain may exchange obligations
with a counterparty on another without either side holding a
trust relationship to the other. Every swap admitted to the
module carries a sovereign swap identifier, a secret-hash
envelope, a declared timelock and two KoreID-bound
counterparties; a swap whose envelope is incomplete is held,
never advanced.

The mechanics are strict. On initiation, AtomicSwapModuleService
generates a secret and the corresponding SHA-256 secret-hash,
creates the source-chain HTLC on a KoreChain-anchored binder,
and emits a swap_initiation evidence envelope alongside a
source_chain and target_chain attestation. On participation,
the participant locks the mirror HTLC on the target chain
against the same secret-hash. On redemption, the redeemer
reveals the pre-image of the secret-hash to claim the source
leg, and the initiator observes that revelation to claim the
target leg. On timelock expiry before redemption, refund is
the sole sovereign path; the module will never permit a stalled
swap to become a silent write-down of either counterparty's
position.

AtomicSwap is paired with KoreChain (anchoring), KoreID
(counterparty persona bind), KoreVault (secret custody for
initiator-side pre-images), Sentinel (timelock-breach
escalation), KoreAudit (lifecycle retention), PaymentFinality
(settlement coupling on the fiat-adjacent leg where the swap
terminates into a ramp) and SovereignEscrow (where the swap is
composed with an escrow primitive). It operates under the Kore
Society Sovereign DAO Cooperative's cross-chain mandate, with
the Sovereign Operator accountable for secret-hash integrity,
timelock discipline and dual-anchor completeness.

AtomicSwap is chain-agnostic by constitutional mandate. The
production whitelist names Ethereum, Polygon, BSC, Avalanche,
Arbitrum, Optimism, Base, Bitcoin, Tron and Solana as first-
class legs, and the module refuses admission to any chain
outside the quorum-signed support set. This is not a
convenience; it is a sovereign guarantee to counterparties that
a swap admitted against a declared pair will be anchored on
both legs within the Kore Nation's sovereign cadence.

This white paper defines, in sovereign institutional terms, the constitutional role of AtomicSwap inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *AtomicSwap operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

AtomicSwap carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| HTLC Discipline | Every swap anchored by a secret-hash and a timelock envelope |
| Cross-Chain Symmetry | Source and target legs constructed under one sovereign binder |
| Sovereign Counterparty Bind | Initiator and participant addresses bound to KoreID personas |
| Evidence-Backed Redemption | Redemption releases the secret and anchors a redemption envelope |
| Deterministic Refund | On timelock expiry, refund is the sole sovereign path |
| KoreChain Anchoring | Every HTLC lifecycle event is anchored on KoreChain |
| Chain-Agnostic Mandate | Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, Bitcoin, Tron and Solana operated as first-class legs |

## 3. Scope & Positioning

**AtomicSwap is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | HTLC Discipline, Cross-Chain Symmetry, Sovereign Counterparty Bind, Evidence-Backed Redemption, Deterministic Refund, KoreChain Anchoring, Chain-Agnostic Mandate |
| Primary flow | Initiate → Participate → Witness → Redeem → Anchor → Refund-or-Finalise |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOracle, KoreNet.API, LICK |
| Downstream consumers (authoritative sinks) | KoreChain, KoreAudit, Sentinel, SovereignEscrow, PaymentFinality, KorePulse |
| Regulatory classification | FATF Recommendation 15, FATF Recommendation 16 (Travel Rule), CPMI-IOSCO PFMI Principle 8 |

**AtomicSwap is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

AtomicSwap is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 AtomicSwapModuleService

**Role.** Authoritative swap orchestrator.

Lives in `AtomicSwap.Module/Services/AtomicSwapModuleService.cs` and owns every state transition of a cross-chain swap — initiate, participate, redeem, refund, status, history, active-swaps, cross-chain create, cross-chain complete. Each action composes a KoreChain AnchorRequest with typed artefacts (swap_initiation, swap_participation, secret_hash, source_chain, target_chain) and only returns a success envelope after the anchor receipt is verified.

### 4.2 AtomicSwapGrpcService

**Role.** gRPC surface for service-identity callers.

Exposes the `AtomicSwap` gRPC contract in `AtomicSwap.Module/Services/AtomicSwapGrpcService.cs`. Every RPC is LICK-entitlement-gated through KoreID, schema-validated on the wire, and idempotent on a deterministic swap_id derived from the initiator/participant/timelock tuple.

### 4.3 SecretHashGenerator

**Role.** Pre-image + SHA-256 secret-hash pair generator.

Constructs a cryptographically random 32-byte pre-image, computes the SHA-256 secret-hash (RFC 6234), and escrows the pre-image inside KoreVault under the initiator's persona scope. Only the initiator can retrieve the pre-image to redeem the target leg on reveal.

### 4.4 HTLCBuilder

**Role.** Per-chain HTLC payload constructor.

Builds chain-specific hash time-locked contract payloads for each whitelisted chain (Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, Bitcoin, Tron, Solana). Parameterises secret-hash, timelock_expiry, participant_address and amount / currency per chain semantics; refuses to build against a chain outside the quorum-provisioned support set.

### 4.5 TimelockEnforcer

**Role.** Sovereign timelock discipline.

Holds every swap's timelock_expiry and watches the wall-clock against it. On expiry before redemption, the enforcer routes the swap to the refund path; on redemption before expiry, the enforcer releases the secret to the counterparty leg. A swap never advances silently past its timelock.

### 4.6 RedemptionRouter

**Role.** Secret-reveal redemption surface.

Accepts a secret against a swap_id, verifies the secret-hash, composes the RedemptionReceipt, and emits a redemption evidence pack. The reveal is observed cross-chain: the participant's leg is claimed against the same secret, and both redemption envelopes are anchored.

### 4.7 RefundRouter

**Role.** Expired-swap refund surface.

On a swap whose timelock has expired without redemption, constructs a refund envelope against the refund_address, settles the source-chain HTLC back to the initiator, and the target-chain HTLC back to the participant. Produces a RefundReceipt and a refund evidence pack.

### 4.8 CrossChainBinder

**Role.** Composite source-target envelope.

Implements CreateCrossChainSwapAsync and CompleteCrossChainSwapAsync. Binds the source leg and the target leg under one sovereign binder so the pair can be anchored, observed and attested as one object; a successful completion emits an atomic cross-chain attestation to KoreChain.

### 4.9 KoreChainAnchorClient

**Role.** Anchoring surface for HTLC lifecycle events.

Uses `IKoreChainClient` to post every lifecycle event (initiate, participate, redeem, refund, cross-chain complete) as an AnchorTamperLockAsync envelope. The anchor receipt is verified against the sovereign anchor-finality window before the module returns success to the caller.

### 4.10 AuditTrailEmitter

**Role.** Sovereign audit retention.

Writes every HTLC lifecycle event into `IAuditTrail` with structured fields — swapId, initiator, participant, chains, amounts, secret-hash, timelock_expiry and the KoreChain tx_id. Audit envelopes are retained for the sovereign cross-chain retention class and are exportable under entitlement.

### 4.99 Operational Flow

The canonical operational flow of AtomicSwap is:

**Initiate → Participate → Witness → Redeem → Anchor → Refund-or-Finalise**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

AtomicSwap exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 5.1 gRPC — InitiateSwap

```proto
// AtomicSwap.Module/Protos/atomicswap.proto
service AtomicSwap {
  rpc InitiateSwap (SwapInitiationRequest) returns (SwapInitiationResult);
  rpc ParticipateSwap (SwapParticipationRequest) returns (SwapParticipationResult);
  rpc RedeemSwap (SwapRedemptionRequest) returns (SwapRedemptionResult);
  rpc RefundSwap (SwapRefundRequest) returns (SwapRefundResult);
  rpc CreateCrossChainSwap (CrossChainSwapRequest) returns (CrossChainSwapResult);
  rpc CompleteCrossChainSwap (CrossChainCompletionRequest) returns (CrossChainCompletionResult);
}

message SwapInitiationRequest {
  string initiator_address = 1;
  string participant_address = 2;
  string source_chain = 3;        // ethereum | polygon | bsc | avalanche | arbitrum | optimism | base | bitcoin | tron | solana
  string target_chain = 4;
  string source_amount = 5;       // decimal as string for wire precision
  string source_currency = 6;
  string target_amount = 7;
  string target_currency = 8;
  int64  timelock_seconds = 9;    // default 86400
  string lick_signature = 10;     // HMAC-SHA256 LICK envelope
}
```

### 5.2 5.2 REST — Redeem a swap with the revealed pre-image

```bash
curl -sS -X POST "https://korenet.api/atomicswap/swaps/KORE20260421SW4PRED33M12/redeem" \
  -H "Authorization: Bearer $KOREID_TOKEN" \
  -H "X-LICK-Signature: $(kore-lick sign --key prod/atomicswap/2026 --body '{}')" \
  -H "Content-Type: application/json" \
  -d '{
        "swap_id": "KORE20260421SW4PRED33M12",
        "secret":  "5f4dcc3b5aa765d61d8327deb882cf99b2c1a7e3",
        "redeemer_address": "0xA1b2C3d4E5f6A7b8C9d0E1f2A3b4C5d6E7f8A9b0",
        "uetr":    "9c4b1a2d3e5f6071829384a5b6c7d8e9f012"
      }'
```

### 5.3 5.3 Redemption receipt — signed envelope

```json
{
  "swap_id": "KORE20260421SW4PRED33M12",
  "redemption_receipt": {
    "redeemer_address": "0xA1b2C3d4E5f6A7b8C9d0E1f2A3b4C5d6E7f8A9b0",
    "secret_hash": "d1f4a5e6b7c8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192",
    "source_chain": "ethereum",
    "target_chain": "polygon",
    "amount": "1.250000000000000000",
    "currency": "ETH",
    "transaction_hash": "0x9e3c1d2a4b5c6d7e8f901a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f",
    "redeemed_at": "2026-04-21T20:14:07Z"
  },
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-RED33M12X7A9",
    "pid": "PID-REDEEM-20260421201407-RED33M12",
    "tx_id": "kore-chain://anchor/0x7c2b1a9d3e5f4c6b8a0d2e4f6080a2c4e6f8091a2b3c4d5e6f708192a3b4c5d6"
  },
  "uetr": "9c4b1a2d3e5f6071829384a5b6c7d8e9f012",
  "lick_envelope": {
    "key_id": "lick://prod/atomicswap/2026",
    "algorithm": "HMAC-SHA256",
    "signature_hex": "4e7a1c2b3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c"
  }
}
```

## 6. Security & Compliance

Security in AtomicSwap is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Adversary substitutes a different HTLC payload between initiation and anchoring. | Every swap artefact is SHA-256 hashed at construction and the hash is re-verified against the KoreChain anchor receipt before the module returns success. |
| Information Disclosure | Pre-image of the secret leaks to an adversary who then races the redemption. | Pre-images are escrowed inside KoreVault under the initiator's persona scope; retrieval is LICK-gated, access-logged and bound to the swap_id. |
| Denial of Service | Adversary floods the module with swap initiations to consume anchor bandwidth. | Per-persona and per-corridor admission quotas enforced at the gRPC surface; SentinelPersona-bound rate limits. |
| Repudiation | Counterparty denies that a participation occurred. | Every ParticipateSwapAsync call produces a signed participation envelope retained by IAuditTrail and anchored on KoreChain. |
| Elevation of Privilege | Caller attempts to redeem a swap they did not originate. | Redemption requires the pre-image; the pre-image is KoreVault-escrowed and scoped to the initiator persona. |
| Spoofing | Adversary claims a chain in the whitelist they do not control the HTLC on. | Chain identity is verified through KoreChain binders; an unverified chain produces no anchor receipt and the swap is not admitted. |

### 6.2 Cryptographic Primitives

- SHA-256 secret-hash (RFC 6234) for HTLC pre-image commitment.
- HMAC-SHA256 (LICK) on every inbound gRPC call.
- ECDSA-secp256k1 signatures on Ethereum-family HTLC payloads.
- Ed25519 signatures on Solana HTLC payloads.
- ECDSA-secp256k1 on Bitcoin HTLC payloads with P2SH scripts.
- AES-256-GCM on KoreVault-escrowed pre-images at rest.
- TLS 1.3 with mutual authentication on every service-mesh hop.

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendation 15 | Virtual-asset service provider discipline on cross-chain activity. |
| FATF Recommendation 16 (Travel Rule) | Originator and beneficiary data on cross-chain value transfers. |
| CPMI-IOSCO PFMI Principle 8 | Settlement finality discipline on cross-chain obligations. |
| Basel BCBS 239 | Risk-data aggregation and reporting for cross-chain exposures. |
| POPIA / GDPR Article 5 | Lawfulness and minimisation of persona data carried with the swap envelope. |

### 6.4 Fail-Closed Posture

AtomicSwap is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

AtomicSwap is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Initiation latency p95 | ≤ 1.2 s | gRPC request to HTLC-created receipt |
| Redemption latency p95 | ≤ 900 ms | secret reveal to secondary anchor |
| Cross-chain finality | ≤ 2 anchor windows | source leg anchor to target leg anchor |
| Refund correctness | 100% | every expired HTLC either redeemed or refunded |
| Anchor finality | ≤ 8 s p95 | KoreChain anchor receipt verified |
| Chain support parity | 10 chains | Ethereum / Polygon / BSC / Avalanche / Arbitrum / Optimism / Base / Bitcoin / Tron / Solana |

### 7.2 Runbook Triggers

- **Timelock approaching expiry without redemption.** SentinelTimerService emits a timelock-approaching event to KorePulse; the operator is paged to verify counterparty-side readiness before the refund path triggers.
- **Anchor receipt missing after HTLC creation.** AtomicSwapModuleService fails closed; the swap is held, the event is escalated via Sentinel, and the module does not return success until KoreChain confirms the anchor.
- **Secret-hash mismatch on redemption.** RedemptionRouter refuses the redemption, emits a mismatch event, and escalates via Sentinel; the swap remains in Participated state until the pre-image is presented correctly or the timelock expires.
- **Chain outside the quorum-provisioned support set.** HTLCBuilder refuses admission, the swap is rejected at initiation, and the operator is notified to request a governance-quorum expansion of the support set.
- **KoreVault pre-image retrieval failure at redemption time.** Redemption is held, the case is escalated via Sentinel, and the initiator persona is notified to present the pre-image via a sovereign re-entry path.

### 7.3 Observability Surface

- Prometheus: atomicswap_initiation_latency_seconds histogram per chain pair.
- Prometheus: atomicswap_redemption_latency_seconds histogram per chain pair.
- Prometheus: atomicswap_timelock_approaching_total counter per chain pair.
- Grafana: AtomicSwap Sovereign Overview dashboard (corridor, chain pair, state).
- KorePulse: atomicswap.initiated / participated / redeemed / refunded / cross-chain-complete events.
- KoreAudit: per-swap lifecycle trail retained for the sovereign cross-chain retention class.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Swap initiation envelope | KoreChain anchor with swap_initiation + secret_hash + source_chain + target_chain artefacts |
| Participation envelope | KoreChain anchor with swap_participation + participant address hash |
| Redemption envelope | KoreChain anchor with redemption receipt + revealed secret |
| Refund envelope | KoreChain anchor with refund receipt + refund_address |
| Cross-chain completion attestation | KoreChain anchor with dual-leg completion binder |

## 8. Deployment Footprint

The production footprint of AtomicSwap is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — atomicswap namespace |
| Namespace | atomicswap-prod |
| Runtime | .NET 10 (`AtomicSwap.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/atomicswap:v1.0.0-g94f6caf91e45 |
| Replica topology | 6 initiate / 6 participate / 4 redeem / 4 refund / 4 cross-chain-binder / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for pre-image escrow retrieval |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

AtomicSwap holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty persona binding for initiator and participant; entitlement tokens on every inbound call. |
| KoreVault | HSM-backed escrow of initiator pre-images; signed retrieval on redemption. |
| KoreOracle | Per-chain price feeds consumed to validate source/target amount symmetry. |
| KoreNet.API | Sovereign admission surface for external counterparties. |
| LICK | HMAC-SHA256 LICK envelopes on every service-mesh hop. |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | AnchorTamperLockAsync on every HTLC lifecycle event. |
| KoreAudit | Per-swap lifecycle trail retained under the cross-chain retention class. |
| Sentinel | Timelock-breach, secret-hash-mismatch and chain-outside-support escalations. |
| SovereignEscrow | Composition with escrow primitives on swap-into-escrow flows. |
| PaymentFinality | Coupling on ramp-terminated swaps where the final leg crystallises a fiat obligation. |
| KorePulse | Event bus for initiated / participated / redeemed / refunded / cross-chain-complete signals. |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of AtomicSwap. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| HTLC Discipline | A standing sovereign commitment of AtomicSwap — every swap anchored by a secret-hash and a timelock envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Chain Symmetry | A standing sovereign commitment of AtomicSwap — source and target legs constructed under one sovereign binder. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Counterparty Bind | A standing sovereign commitment of AtomicSwap — initiator and participant addresses bound to koreid personas. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence-Backed Redemption | A standing sovereign commitment of AtomicSwap — redemption releases the secret and anchors a redemption envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Refund | A standing sovereign commitment of AtomicSwap — on timelock expiry, refund is the sole sovereign path. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchoring | A standing sovereign commitment of AtomicSwap — every htlc lifecycle event is anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Chain-Agnostic Mandate | A standing sovereign commitment of AtomicSwap — ethereum, polygon, bsc, avalanche, arbitrum, optimism, base, bitcoin, tron and solana operated as first-class legs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Initiate | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Participate | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Witness | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Redeem | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Refund-or-Finalise | A declared step in the canonical operational flow of AtomicSwap. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within AtomicSwap. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by AtomicSwap falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in AtomicSwap is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

AtomicSwap is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

AtomicSwap operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by AtomicSwap produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'atomicswap' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by AtomicSwap in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Adversary substitutes a different HTLC payload between initiation and anchoring.

**Adversary intent.** An actor attempts the following against AtomicSwap: adversary substitutes a different htlc payload between initiation and anchoring.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every swap artefact is SHA-256 hashed at construction and the hash is re-verified against the KoreChain anchor receipt before the module returns success.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicswap.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Pre-image of the secret leaks to an adversary who then races the redemption.

**Adversary intent.** An actor attempts the following against AtomicSwap: pre-image of the secret leaks to an adversary who then races the redemption.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Pre-images are escrowed inside KoreVault under the initiator's persona scope; retrieval is LICK-gated, access-logged and bound to the swap_id.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicswap.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Adversary floods the module with swap initiations to consume anchor bandwidth.

**Adversary intent.** An actor attempts the following against AtomicSwap: adversary floods the module with swap initiations to consume anchor bandwidth.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Per-persona and per-corridor admission quotas enforced at the gRPC surface; SentinelPersona-bound rate limits.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.atomicswap.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing AtomicSwap from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in AtomicSwap. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to AtomicSwap over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Initiate.**

AtomicSwap performs the `initiate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Participate.**

AtomicSwap performs the `participate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Witness.**

AtomicSwap performs the `witness` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Redeem.**

AtomicSwap performs the `redeem` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

AtomicSwap performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Refund-or-Finalise.**

AtomicSwap performs the `refund-or-finalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for AtomicSwap are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| ASW-R-01 | Pre-image of a secret-hash leaks from initiator-side custody before redemption. | High | Pre-images escrowed inside KoreVault under HSM-backed AES-256-GCM; retrieval LICK-gated and access-logged; SentinelPersona monitors access patterns and short-circuits on anomaly. |
| ASW-R-02 | Timelock expires without redemption on one leg while the other leg has been redeemed. | Medium | TimelockEnforcer watches wall-clock against expiry; on expiry the refund path is the sole sovereign route; cross-chain binder requires both legs to reconcile. |
| ASW-R-03 | Chain outside the quorum-provisioned support set is requested for a leg. | Low | HTLCBuilder enforces the SupportedChains whitelist (Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, Bitcoin, Tron, Solana); a request outside the set is rejected at initiation. |
| ASW-R-04 | KoreChain anchor receipt is missing after HTLC creation. | Medium | AtomicSwapModuleService fails closed; the swap is held and escalated via Sentinel; the module does not return success until the anchor is verified. |
| ASW-R-05 | Replay of a redemption call with the same swap_id. | Low | Swap_id is idempotency-keyed in the RedemptionRouter; duplicate submissions short-circuit to the prior attestation. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Initiation latency p95 | ≤ 1.2 s | request to HTLC-created receipt |
| Redemption latency p95 | ≤ 900 ms | secret reveal to secondary anchor |
| Refund correctness | 100% | every expired HTLC either redeemed or refunded |
| Cross-chain finality | ≤ 2 anchor windows | source leg anchor to target leg anchor |
| Timelock breach rate | 0 | no leg advances past its declared timelock |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF, *International Standards on Combating Money Laundering and the Financing of Terrorism & Proliferation*, Recommendations 15 and 16 (Travel Rule).
- CPMI-IOSCO, *Principles for Financial Market Infrastructures*, Principle 8 (Settlement Finality).
- Basel Committee on Banking Supervision, BCBS 239, *Principles for Effective Risk Data Aggregation and Risk Reporting*.
- RFC 6234, *US Secure Hash Algorithms (SHA and SHA-based HMAC and HKDF)*.
- RFC 8446, *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 9562, *Universally Unique IDentifiers (UUIDs)* — UETR derivation.
- BIP-199 / Hash Time-Locked Contracts (Bitcoin HTLC reference).
- ERC-20 / ERC-721 / ERC-1155 Ethereum Token Standards.
- `AtomicSwap.Module/Services/IAtomicSwapModuleService.cs` — internal contract.
- `AtomicSwap.Module/Services/AtomicSwapModuleService.cs` — internal implementation.
- KoreChain Anchoring Reference, `Common.Fabric/KoreChain/IKoreChainClient.cs`.
- KoreNet Whitepaper KN-WP-007, *KoreChain — Sovereign Double-Anchored Ledger*.
- KoreNet Whitepaper KN-WP-015, *KoreVault — Sovereign Key Custody*.

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-054.*
