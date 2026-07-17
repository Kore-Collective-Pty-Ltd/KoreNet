# KoreSafe — Sovereign institutional digital-asset safe with multi-chain validator-backed custody (Bitcoin · Ethereum · TRON · BSC)

**Publication.** KN-WP-064 · Core Platform · Custody
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreSafe is the sovereign institutional digital-asset safe of the Kore Nation. It is the custody module that holds Bitcoin, Ethereum, TRON and Binance Smart Chain value on behalf of institutional counterparties and sovereign-operator desks under a quorum-governed, validator-witnessed, double-anchored custody regime. The safe is operated on the principle that custody is a cryptographic demonstration, not an operational assertion — a safe that cannot prove its state on both the external chain and on KoreChain cannot move value.

Every movement out of KoreSafe is gated by an m-of-n quorum of sovereign signers registered by KoreID and by a validator witness drawn from the KoreChain validator set — BitcoinCoreValidatorService for BTC, EthereumValidatorService for ETH, TronValidatorService for TRON, and BscValidatorService for BSC. The destination address must be on the quorum-provisioned address book; off-book destinations are refused. Release is anchored on both KoreChain and on the originating external chain inside the declared anchor window, and the anchored record is the authoritative statement of the safe's position.

Chain reorganisation is treated as a first-class operational risk. Every chain declares a minimum confirmation envelope — Bitcoin six blocks, Ethereum epoch-final, TRON solidified, BSC fifteen blocks — and KoreSafe refuses to release against any on-chain claim inside the envelope. Reorg detection emits a KorePulse signal and, if the reorg retracts a previously-honoured inbound, demotes the safe to an investigation state until the quorum ratifies the position.

Under sovereign doctrine KoreSafe does not operate on a single-signer basis, does not retain keys outside KoreVault-backed HSM sealing, does not accept withdrawal instructions that cannot be validated by the corresponding KoreChain validator, and does not process movement whose quorum or anchor is incomplete. The safe's sovereign posture is fail-closed at every layer.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreSafe inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreSafe operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreSafe carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Multi-Chain Custody | Bitcoin, Ethereum, TRON and Binance Smart Chain first-class — no bridged proxies, no synthetic wrappers |
| Validator-Backed Witness | Every on-chain claim witnessed by a KoreChain validator stake with slashing accountability |
| Quorum Withdrawal | m-of-n sovereign signer release — no single-signer movement, no break-glass override |
| Address-Book Sovereignty | Every destination quorum-provisioned; off-book addresses refused at proposal with a signed refusal envelope |
| Chain-Reorg Tolerance | Per-chain confirmation envelopes; no release inside the reorg window, regardless of business pressure |
| Double-Anchoring | Every movement anchored on KoreChain and on the originating external chain, producing a two-chain cryptographic proof |
| Fee-Envelope Governance | Chain fees bounded by a signed oracle envelope; out-of-envelope fees trigger quorum review before broadcast |
| HSM-Sealed Signer Set | Sovereign signer keys custodied in FIPS 140-3 Level 3 HSMs via KoreVault; signers never leave the secure boundary |
| Fail-Closed Safekeeping | A safe that cannot cryptographically prove its state cannot move value — the system halts rather than guess |

## 3. Scope & Positioning

**KoreSafe is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Multi-Chain Custody, Validator-Backed Witness, Quorum Withdrawal, Address-Book Sovereignty, Chain-Reorg Tolerance, Double-Anchoring, Fee-Envelope Governance, HSM-Sealed Signer Set, Fail-Closed Safekeeping |
| Primary flow | Seed → Lock → Witness → Release → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOracle, LICK, Sentinel |
| Downstream consumers (authoritative sinks) | KoreChain, KoreLedger, bitcoinservice, cryptohostservice, OnOffRamp, OmniView |
| Regulatory classification | MiCA Title IV (CASP custody), NYDFS Part 500, ISO 27001 Annex A.10 / A.18 |

**KoreSafe is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KoreSafe is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreSafeService

**Role.** Authoritative safe orchestrator.

Admits safe-proposals, drives the quorum envelope, coordinates chain-specific broadcast and double-anchor. Lives in `KoreSafe.Module/Services/KoreSafeService.cs` with the gRPC surface in `KoreSafe.Module/Services/KoreSafeGrpcService.cs`. Every transition is LICK-sealed before it leaves the service boundary; every outbound receipt carries the originating UETR, the m-of-n quorum witnesses, and the double-anchor tuple.

### 4.2 AddressBookRegistry

**Role.** Quorum-provisioned destination register.

Maintains the per-safe address book — each entry quorum-provisioned and signed; off-book destinations refuse at proposal with a signed refusal envelope. Labels bind the address to a lens, a regulatory envelope (for example `NYDFS+FATF`), and a travel-rule disclosure posture. Address-book mutations themselves require quorum and are anchored on KoreChain alongside the governance record that authorised them.

### 4.3 QuorumEnvelope

**Role.** m-of-n sovereign signer envelope.

Collects signatures from the sovereign signer set held in KoreVault under FIPS 140-3 Level 3 HSM sealing; BLS threshold is used across the signer set so that the on-wire envelope is a single aggregate signature. The envelope binds the UETR, the destination address, the amount, the fee envelope and the chain to a single cryptographic object — any tampering after the quorum closes invalidates the aggregate and the envelope is refused by every validator downstream.

### 4.4 BitcoinCoreValidator

**Role.** Bitcoin chain validator.

`KoreChain.Validators.Services.BitcoinCoreValidatorService` — verifies UTXO state, broadcast receipt and confirmation depth; enforces the six-block reorg envelope before any release is marked `CONFIRMED`. The validator is horizontally replicated with independent Bitcoin Core nodes on disjoint networks; a release is only marked confirmed when every replica agrees on the same block-hash and height.

### 4.5 EthereumValidator

**Role.** Ethereum chain validator.

`KoreChain.Validators.Services.EthereumValidatorService` — verifies account state, nonce discipline and post-merge finality; enforces epoch-final confirmation and re-validates against an independent execution client to guard against client-specific consensus bugs. Fee-bump envelopes for stuck transactions must be quorum-signed and recorded on KoreChain before re-broadcast.

### 4.6 TronValidator

**Role.** TRON chain validator.

`KoreChain.Validators.Services.TronValidatorService` — verifies TRC-native transfer state and solidification; enforces the solidified-block envelope (typically 19 blocks) before marking a release confirmed. The validator also enforces the resource-bandwidth envelope so that a release cannot be stranded by exhausted energy.

### 4.7 BscValidator

**Role.** Binance Smart Chain validator.

`KoreChain.Validators.Services.BscValidatorService` — verifies BEP-20 / native transfers and confirmation depth; enforces the fifteen-block reorg envelope. The validator cross-checks against an independent full node and refuses to confirm if the block-hash sequence diverges between replicas.

### 4.8 ReorgWatcher

**Role.** Chain-reorganisation detector.

Subscribes to each validator's reorg stream; invalidates releases inside the reorg window; demotes the affected safe to `INVESTIGATION` on deep reorgs and opens a Sentinel incident with the anchored evidence bundle. The watcher publishes a dashboard of reorg depth and frequency per chain so that corridor-level risk can be reviewed by the operator quorum in real time.

### 4.9 DoubleAnchorComposer

**Role.** KoreChain + external-chain anchor composer.

Composes the double-anchor tuple (KoreChain anchor block, external-chain tx-hash) for every confirmed movement and publishes the tuple to OmniView, KoreLedger and — where applicable — to RegulatoryGateway for disclosure. The tuple is the authoritative reference for any dispute: if a counterparty claims a movement did not happen, the double-anchor tuple is presented as dispositive evidence.

### 4.10 FeeEnvelopeGuard

**Role.** Oracle-bounded fee enforcement.

Consumes the signed fee envelope from KoreOracle and refuses any broadcast whose fee exceeds the envelope without a quorum-signed fee-bump envelope. This protects the sovereign against fee-spike exploitation and against opportunistic fee exhaustion attempts on congested chains.

### 4.11 KoreSafeUetrSearchService

**Role.** UETR-indexed safe-lifecycle search.

Authoritative lookup implemented in `KoreSafe.Module/Services/KoreSafeUetrSearchService.cs`; reconstructs proposal → quorum → broadcast → confirmation → anchor for every UETR. The service returns the full chain-of-custody — every signature, every validator witness, every reorg event, every anchor tuple — so that auditors and counterparties can independently verify the movement end-to-end.

### 4.99 Operational Flow

The canonical operational flow of KoreSafe is:

**Seed → Lock → Witness → Release → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KoreSafe exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Initiate a sovereign safe withdrawal (gRPC)

```proto
rpc InitiateWithdrawal(SafeWithdrawalRequest) returns (SafeWithdrawalReceipt);

message SafeWithdrawalRequest {
  string uetr = 1;
  string safe_id = 2;                     // sovereign safe identifier
  string chain = 3;                       // BTC | ETH | TRON | BSC
  string destination_address = 4;         // must be on the quorum-provisioned address book
  Money amount = 5;
  QuorumPolicy release_quorum = 6;        // m-of-n sovereign signer set
  string fee_envelope_ref = 7;            // KoreOracle fee-envelope reference
}

message SafeWithdrawalReceipt {
  string uetr = 1;
  SafeMovementState state = 2;            // PROPOSED | QUORUM_SIGNING | BROADCAST | CONFIRMED | ANCHORED
  string external_tx_hash = 3;            // chain-native tx hash
  string korechain_anchor = 4;            // KoreChain anchor block
  google.protobuf.Timestamp anchored_at = 5;
}
```

### 5.2 Address-book provisioning (JSON)

```json
POST /v1/koresafe/addressbook
Authorization: Bearer <koreid-governance-token>

{
  "safe_id": "ks_2026q2_eth_treasury",
  "chain": "ETH",
  "address": "0x4a8b2c1d9e3f56a7b8c9d0e1f2a3b4c5d6e7f8a9",
  "label": "treasury.hot.eth.2026",
  "quorum_signers": [
    "kid:treasury_chair",
    "kid:treasury_cfo",
    "kid:treasury_custody_a",
    "kid:treasury_custody_b"
  ],
  "regulatory_lens": "NYDFS+FATF"
}
```

### 5.3 Reorg investigation replay (CLI)

```bash
koresafe replay \
    --safe ks_2026q2_btc_cold \
    --from-block 834721 \
    --include-validator-witness \
    --include-anchor-tuple \
    --report /var/evidence/koresafe/btc-reorg-replay.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KoreSafe is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged on-chain proof on a withdrawal claim | Claim verified against the chain-specific validator (Bitcoin Core, Ethereum node, TRON, BSC) running behind redundant full-node replicas; unverified claims fail closed and are recorded as a Sentinel incident against the requesting persona. |
| Tampering | Altered destination address post-quorum | Destination is sealed in the quorum envelope as part of the BLS-aggregated signature; any post-quorum alteration invalidates the envelope signature and every validator downstream refuses the broadcast. |
| Repudiation | Counterparty denies an anchored withdrawal | Double-anchor on KoreChain and the originating external chain; the on-chain record — together with the LICK-sealed envelope — is authoritative in any dispute and is replayable by an auditor without reference to KoreSafe itself. |
| Information Disclosure | Leak of safe balances through telemetry | Balances lens-scoped to custodian by KoreID entitlement; KorePulse redacts counterparty identifiers at the pulse boundary; OmniView aggregates are published at corridor granularity so individual positions are never inferable from external dashboards. |
| Denial of Service | Flood of withdrawal proposals | Per-safe proposal envelope rate-limit enforced at the ingress; horizontal pod autoscaler on the orchestrator; Sentinel escalation on envelope breach; proposals over envelope queue under governance with a signed deferred-acceptance receipt. |
| Elevation of Privilege | Attempted withdrawal to off-book address | Address-book check on every proposal before the quorum is opened; off-book destinations rejected pre-quorum with a signed refusal envelope and an automatic Sentinel escalation against the proposing persona. |
| Fee Exhaustion | Adversary forces fee spike to strand a pending release | FeeEnvelopeGuard refuses broadcasts outside the oracle envelope; fee-bump requires a quorum-signed envelope; corridor-level disclosure opens automatically if a fee-bump is required during an active incident window. |
| Replay | Replay of a previously-quorum-sealed envelope | Envelopes carry a chain-specific nonce and a UETR; replay is detected at the validator and at KoreChain, and replayed envelopes are refused with a signed replay-refusal receipt published to the audit plane. |

### 6.2 Cryptographic Primitives

- Multi-chain signature sets (Bitcoin ECDSA, Ethereum secp256k1, TRON TRC-native, BSC secp256k1) verified by the respective KoreChain.Validators services
- HMAC-SHA256 LICK seal on every quorum-release envelope
- SHA-256 canonical hash on every withdrawal anchored on KoreChain (plus the external chain's own transaction hash)
- FIPS 140-3 Level 3 HSM key custody for the sovereign signer set via KoreVault

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA Title IV (CASP custody) | Crypto-asset service provider custody posture |
| NYDFS Part 500 | Financial-services cybersecurity |
| ISO 27001 Annex A.10 / A.18 | Cryptography and compliance |
| FATF Recommendation 15 / 16 | Virtual-asset travel-rule transparency |
| SOC 2 Type II | Controls over custody operations |

### 6.4 Fail-Closed Posture

KoreSafe is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KoreSafe is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Quorum-seal p99 | ≤ 8 s | quorum complete → broadcast to chain |
| Reorg-window honouring | 100% | no release inside the declared envelope |
| Off-book refusal | 100% | only address-book destinations |
| Validator-witness coverage | 100% | every move witnessed |
| Double-anchor p95 | ≤ 10 minutes | ledger print → external + KoreChain anchor |

### 7.2 Runbook Triggers

- **Chain reorg retracts inbound.** Reorg detection invalidates a previously-honoured inbound; safe demoted to `INVESTIGATION`; quorum reviews anchored evidence and either ratifies the original position or rolls it back with a compensating envelope. The full replay — reorg depth, invalidated blocks, anchored evidence bundle — is retained under the sovereign audit class and is exportable under entitlement.
- **Off-book address submitted.** Withdrawal to an off-book destination refused at proposal with a signed refusal envelope; address-book governance review opened automatically; address-addition requires m-of-n quorum sign-off and is anchored on KoreChain. A Sentinel incident is opened against the proposing persona if the off-book pattern is repeated within the rolling incident window.
- **Validator outage.** Chain-specific validator unavailable; withdrawals on that chain held pending; orchestrator fails closed until a quorum of independent replicas is restored; Sentinel incident opened with corridor-level impact posture. Inbound confirmations continue to accrue on the chain itself but are not marked `CONFIRMED` in KoreSafe until validator quorum is restored.
- **Large-value proposal.** Proposal above the corridor large-value envelope triggers extended quorum (m+1 of n), RegulatoryGateway pre-disclosure, and an elongated quorum-review SLA before broadcast. The proposal remains visible in the operator quorum dashboard throughout the review so that counterparties can observe progress without needing a separate channel.
- **Fee-bump required.** Broadcast fee out of oracle envelope; FeeEnvelopeGuard holds the release; quorum opens a fee-bump envelope; if the fee-bump is approved the release broadcasts with the new envelope, otherwise the release is deferred and the counterparty is notified via a signed deferral receipt.
- **HSM rotation.** Scheduled or incident-driven rotation of a sovereign signer key in KoreVault; KoreSafe marks affected safes into a bounded `ROTATION` posture; outbound proposals pause; inbound continues; once rotation is confirmed and the new signer published, outbound resumes with no loss of history.

### 7.3 Observability Surface

- KorePulse signals: `safe.proposed`, `safe.quorum_signed`, `safe.broadcast`, `safe.confirmed`, `safe.anchored`, `safe.reorg_detected`.
- Metrics: `quorum_seal_latency_ms`, `reorg_detections`, `off_book_refusals`, `validator_availability_pct`, `double_anchor_latency_s`.
- Traces: proposal → address-book check → quorum → broadcast → validator witness → anchor.
- Dashboards: Safe Positions, Reorg Watch, Validator Availability, Double-Anchor SLA.
- Per-withdrawal UETR in structured logs across orchestrator and validators.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Proposal envelope | Quorum-visible proposal, hash-anchored, bound to the requesting persona and the originating corridor |
| Address-book check receipt | Signed pass / refusal receipt for every proposal, retained under the sovereign audit class |
| Quorum-release envelope | m-of-n BLS-aggregated signed envelope with LICK seal, binding UETR, destination, amount, fee envelope and chain |
| Fee-envelope receipt | Signed oracle fee envelope used for the broadcast, with any fee-bump envelopes recorded alongside |
| External-chain broadcast receipt | Chain tx-hash retained by the validator service, with the raw signed transaction |
| Validator-witness receipt | KoreChain validator attestation across independent replicas, with block-hash / height agreement record |
| Reorg-event receipt | Signed record of any reorg that affected the release, including depth and replayed anchor evidence |
| Double-anchor receipt | KoreChain anchor + external anchor tuple, dispositive for dispute resolution |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KoreSafe is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — safe surface |
| Namespace | koresafe-prod |
| Runtime | .NET 10 (`KoreSafe.Module.csproj`) + KoreChain.Validators integration (Bitcoin / Ethereum / TRON / BSC) |
| Container image | kmsacr.azurecr.io/koresafe:v1.0.0-g9f2eafc85544 |
| Replica topology | 6 orchestrator / 4 btc-validator / 4 eth-validator / 4 tron-validator / 4 bsc-validator / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per orchestrator replica; NVMe-backed PV for chain state cache |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KoreSafe holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Signer-set identity + address-book signer bind |
| KoreVault | HSM-sealed signer key material |
| KoreOracle | Fee / reorg envelope and gas reference |
| LICK | Quorum-envelope seal |
| Sentinel | Safe-posture and reorg-incident escalation |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | Anchored safe-lifecycle record |
| KoreLedger | Posting of safe movements |
| bitcoinservice | Bitcoin rail and UTXO management |
| cryptohostservice | Hosted-wallet surface for non-institutional lenses |
| OnOffRamp | Ramp leg on digital-asset side |
| OmniView | Live safe-position lens |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreSafe. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Multi-Chain Custody | A standing sovereign commitment of KoreSafe — bitcoin, ethereum, tron and binance smart chain first-class — no bridged proxies, no synthetic wrappers. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Validator-Backed Witness | A standing sovereign commitment of KoreSafe — every on-chain claim witnessed by a korechain validator stake with slashing accountability. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Withdrawal | A standing sovereign commitment of KoreSafe — m-of-n sovereign signer release — no single-signer movement, no break-glass override. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Address-Book Sovereignty | A standing sovereign commitment of KoreSafe — every destination quorum-provisioned; off-book addresses refused at proposal with a signed refusal envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Chain-Reorg Tolerance | A standing sovereign commitment of KoreSafe — per-chain confirmation envelopes; no release inside the reorg window, regardless of business pressure. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Double-Anchoring | A standing sovereign commitment of KoreSafe — every movement anchored on korechain and on the originating external chain, producing a two-chain cryptographic proof. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fee-Envelope Governance | A standing sovereign commitment of KoreSafe — chain fees bounded by a signed oracle envelope; out-of-envelope fees trigger quorum review before broadcast. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| HSM-Sealed Signer Set | A standing sovereign commitment of KoreSafe — sovereign signer keys custodied in fips 140-3 level 3 hsms via korevault; signers never leave the secure boundary. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Safekeeping | A standing sovereign commitment of KoreSafe — a safe that cannot cryptographically prove its state cannot move value — the system halts rather than guess. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Seed | A declared step in the canonical operational flow of KoreSafe. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Lock | A declared step in the canonical operational flow of KoreSafe. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Witness | A declared step in the canonical operational flow of KoreSafe. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KoreSafe. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreSafe. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreSafe. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KoreSafe falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreSafe is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KoreSafe is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreSafe operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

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

Every externally-observable transition performed by KoreSafe produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koresafe' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreSafe in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged on-chain proof on a withdrawal claim

**Adversary intent.** An actor attempts the following against KoreSafe: forged on-chain proof on a withdrawal claim. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Claim verified against the chain-specific validator (Bitcoin Core, Ethereum node, TRON, BSC) running behind redundant full-node replicas; unverified claims fail closed and are recorded as a Sentinel incident against the requesting persona.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresafe.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered destination address post-quorum

**Adversary intent.** An actor attempts the following against KoreSafe: altered destination address post-quorum. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Destination is sealed in the quorum envelope as part of the BLS-aggregated signature; any post-quorum alteration invalidates the envelope signature and every validator downstream refuses the broadcast.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresafe.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an anchored withdrawal

**Adversary intent.** An actor attempts the following against KoreSafe: counterparty denies an anchored withdrawal. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Double-anchor on KoreChain and the originating external chain; the on-chain record — together with the LICK-sealed envelope — is authoritative in any dispute and is replayable by an auditor without reference to KoreSafe itself.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresafe.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreSafe from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreSafe. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreSafe over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Seed.**

KoreSafe performs the `seed` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Lock.**

KoreSafe performs the `lock` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Witness.**

KoreSafe performs the `witness` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

KoreSafe performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreSafe performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KoreSafe are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KS-01 | Quorum compromise on signer set | Catastrophic | BLS threshold + KoreVault HSM sealing + rotation + Sentinel posture; residual Low. |
| RR-KS-02 | Reorg-window violation | High | Per-chain confirmation envelopes + reorg watcher + fail-closed release gate; residual Low. |
| RR-KS-03 | Off-book address slip | High | Address-book governance + proposal pre-flight refusal + signed refusal envelope; residual Low. |
| RR-KS-04 | Validator-service outage | Medium | Per-chain validator redundancy + corridor demotion on outage + Sentinel incident; residual Low. |
| RR-KS-05 | External-chain fee spike | Medium | Fee envelope + quorum-signed fee-bump envelope + corridor disclosure; residual Medium. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Withdrawal quorum-seal p99 | ≤ 8 s | quorum complete → on-chain broadcast |
| On-chain confirmation honouring | 100% | no release inside the declared reorg window |
| Unauthorised address-book mutation | 0 | every mutation quorum-provisioned |
| Validator-witness coverage | 100% | every move witnessed by a staked validator |
| Double-anchor latency p95 | ≤ 10 minutes | ledger print → external + KoreChain anchor |
| HSM signing availability | ≥ 99.99% | per-signer HSM availability over a 30-day window |
| Fee-envelope adherence | 100% | broadcasts within the signed oracle fee envelope |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA Title IV — Custody of crypto-assets (CASP)
- NYDFS Part 500 — Cybersecurity for financial services
- FATF Recommendation 15 / 16 — Virtual-asset travel-rule transparency
- ISO 27001 Annex A.10 / A.18 — Cryptography and compliance
- ISO 20022 — Institutional messaging context for crypto settlement legs
- NIST FIPS 140-3 — HSM key management
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key-management recommendations
- BIP 340 / 341 / 342 — Bitcoin Taproot (schnorr signatures, script, semantics)
- BIP 32 / 44 — Hierarchical deterministic wallets (institutional derivation)
- EIP-1559 / EIP-4844 — Ethereum fee mechanics / blob data availability
- EIP-7702 — Account abstraction (roadmap posture)
- TIP-474 / TRC-20 — TRON resource and token standards
- BEP-20 — Binance Smart Chain token standard
- CPMI-IOSCO PFMI — Principles for financial market infrastructures (custody cohort)
- KoreNet internal: `KoreSafe.Module/Services/KoreSafeService.cs`
- KoreNet internal: `KoreSafe.Module/Services/KoreSafeGrpcService.cs`
- KoreNet internal: `KoreSafe.Module/Services/KoreSafeUetrSearchService.cs`
- KoreNet internal: `KoreChain.Validators.Services/{BitcoinCoreValidatorService,EthereumValidatorService,TronValidatorService,BscValidatorService}`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-064.*
