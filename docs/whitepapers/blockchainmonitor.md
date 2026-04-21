# BlockchainMonitor — Sovereign multi-chain watcher with credit-processor and inclusion proofs

**Publication.** KN-WP-034 · Core Platform · Chain Observation
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

BlockchainMonitor is the Kore Nation's sovereign multi-chain observer.
It watches the public chains that carry Stablecoin, KoreBridge-settled
swaps, inbound crypto ramps and external anchor attestations — Bitcoin,
Ethereum, TRON and KoreChain itself — and translates chain-native
events into canonical KoreNet facts: inbound credits to be advanced
through APO, confirmations for in-flight outbound dispatches,
inclusion proofs for anchored records, and anomalies to be surfaced to
Sentinel. The module is implemented in
`BlockchainMonitor.Module/Services/BlockchainScannerService.cs`,
`CreditProcessorService.cs` and the `BlockchainMonitoringService.cs`
worker.

Doctrinally the module is *reorg-safe by default*. A credit observed on
an inbound transaction does not advance to `DEPENDABLE` until the
chain-specific confirmation depth has been met (six blocks on Bitcoin,
twelve on Ethereum, twenty on TRON, two on KoreChain under sovereign
quorum). An anchor attestation written by KoreChain is not considered
externally notarised until its inclusion proof on the target public
chain has matched the same confirmation envelope. The module never
advances an APO state on behalf of a chain; it emits a signed
observation and RailSync advances.

BlockchainMonitor is operationally paired with KoreChain (source of
the anchor attestation stream), KoreVault (receiver of credits
observed on Stablecoin-bearing chains), Sentinel (receiver of
anomaly signals — mempool poisoning, double-spend attempts, unexpected
reorg depth), and OmniView (receiver of chain-state drift for cross-
layer reconciliation). Its posture under a chain-side incident
(mempool flood, 51% attack warning, client consensus split) is to
freeze advancement rather than dispatch degraded evidence.

This white paper defines, in sovereign institutional terms, the constitutional role of BlockchainMonitor inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *BlockchainMonitor operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

BlockchainMonitor carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Multi-Chain Scanner | BTC · ETH · TRON · KoreChain native |
| Credit Processor | Inbound confirmations credited through APO |
| Inclusion Proofs | Merkle proof emitted per credit |
| Reorg Guard | Confirmation depth policy per chain |
| Mempool Watchdog | Pre-confirm surveillance |
| Sentinel Feed | Anomalies raised in real time |

## 3. Scope & Positioning

**BlockchainMonitor is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Multi-Chain Scanner, Credit Processor, Inclusion Proofs, Reorg Guard, Mempool Watchdog, Sentinel Feed |
| Primary flow | Scan → Classify → Prove → Credit → Anchor |
| Upstream dependencies (authoritative sources) | KoreChain, Stablecoin, KoreBridge, Sentinel |
| Downstream consumers (authoritative sinks) | RailSync, KoreVault, Sentinel, OmniView, KoreAudit |
| Regulatory classification | FATF Rec. 15, FATF Travel Rule, OFAC 31 CFR |

**BlockchainMonitor is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

BlockchainMonitor is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 BlockchainMonitoringService

**Role.** Multi-chain monitor orchestrator.

Coordinates scanners across BTC, ETH, TRON and KoreChain native chains. Holds per-chain depth and reorg policy, dispatches scanners on schedule and on notification, and aggregates the canonical observation stream.

### 4.2 BlockchainScannerService

**Role.** Per-chain scanner runtime.

Implements the per-chain scanner contract — node client, depth tracking, mempool observation, confirmation counting, inclusion-proof construction. Backed by redundant node clients per chain to survive a single-client incident.

### 4.3 CreditProcessorService

**Role.** Inbound-credit dispatcher.

Translates observed inbound transactions meeting the chain's confirmation envelope into `credit.observed` signals carried to RailSync for APO advancement. Does not write ledger state; signals observations.

### 4.4 BlockchainMonitorService

**Role.** Canonical observation surface.

Exposes the canonical observation stream, the per-UETR history and the anchor-proof retrieval API. Consumers: RailSync, KoreVault, KoreAudit, Sentinel, OmniView.

### 4.5 BlockchainMonitorGrpcService

**Role.** gRPC façade.

mTLS-authenticated RPC surface for authorised consumer modules. Provides `Observe`, `Prove`, `Replay` RPCs and streaming subscriptions for low-latency consumers such as Sentinel.

### 4.6 ReorgGuard

**Role.** Depth-and-reorg policy enforcer.

Enforces the chain-specific confirmation depth before advancing an observation. Holds the rolling reorg tolerance envelope; on reorg past tolerance it retracts prior observations through RailSync's controlled reversal path.

### 4.7 MempoolWatchdog

**Role.** Pre-confirmation surveillance.

Observes the mempool for high-value inbound transactions targeting platform addresses and raises early signals so operators can prepare for the post-confirmation advance. Mempool signals are never accepted as finality evidence.

### 4.8 AnchorProofVerifier

**Role.** KoreChain-anchor inclusion proof verifier.

For every KoreChain anchor attestation that targets a public chain, verifies the inclusion proof on that public chain within the attestation envelope. A verification failure halts further anchor reliance for the affected batch.

### 4.9 SentinelAnomalyFeed

**Role.** Anomaly signal surface.

Raises signals for mempool poisoning, suspected double-spends, unexpected reorg depths and client consensus splits. Sentinel acts on posture; BlockchainMonitor itself does not write state.

### 4.99 Operational Flow

The canonical operational flow of BlockchainMonitor is:

**Scan → Classify → Prove → Credit → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

BlockchainMonitor exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Credit observation (gRPC)

```proto
rpc StreamCredits(StreamCreditsRequest) returns (stream CreditObservation);

message CreditObservation {
  string chain = 1;                    // "btc" | "eth" | "tron" | "korechain"
  string txid = 2;
  uint32 confirmation_depth = 3;
  string target_address = 4;
  string amount_minor = 5;
  string detected_uetr = 6;            // if UETR recoverable from on-chain memo
  bytes  inclusion_proof = 7;          // Merkle path + header set
  LickEnvelope observer_lick = 8;
  int64  observed_at_utc_ms = 9;
}
```

### 5.2 Reorg retraction (event)

```yaml
event: chain.reorg.detected
emitted_at: 2026-04-19T09:30:22Z
chain: ethereum
prior_head: 0xabcd...1234
new_head:   0xdead...beef
reorg_depth: 14
policy_tolerance: 12
retracted_observations: 8
railsync_reversal_batch_id: rsv_01HQY7F2...
```

### 5.3 Anchor-proof verification (JSON)

```json
{
  "anchor_id": "kcn_0x4f9a...c1",
  "target_chain": "bitcoin",
  "target_txid": "0x7b12e4...",
  "confirmation_depth": 7,
  "merkle_path_hashes": ["0x...", "0x...", "0x..."],
  "verified_at": "2026-04-19T09:32:11Z",
  "result": "verified"
}
```

## 6. Security & Compliance

Security in BlockchainMonitor is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | False inbound credit observation | ReorgGuard holds advance until confirmation depth; evidence is hashed against the canonical chain header set. |
| Denial of Service | Node-client outage | Redundant node clients per chain; observations require majority agreement before advance. |
| Spoofing | Mempool poisoning masquerading as confirmed | Mempool signals are never accepted as finality; MempoolWatchdog emits advisory only. |
| Tampering | Anchor-proof forgery | AnchorProofVerifier verifies inclusion on the target public chain independently of the attestation source. |
| Elevation of Privilege | Credit write without RailSync advance | BlockchainMonitor holds no write authority — advances flow through RailSync's UniversalVisibilityService only. |
| Information Disclosure | Counterparty address leakage | Observation stream redacts counterparty addresses below the governance-defined materiality threshold. |
| Denial of Service | Reorg past tolerance | Retraction through RailSync controlled-reversal; posture escalates through Sentinel. |

### 6.2 Cryptographic Primitives

- SHA-256 for transaction and block header hashing (native to chains)
- BLS threshold signatures for KoreChain anchors referenced by the verifier
- HMAC-SHA256 LICK envelopes on observation packets
- Merkle inclusion proofs for every anchored record

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Rec. 15 | Virtual asset service provider observation |
| FATF Travel Rule | Counterparty data continuity through chain events |
| OFAC 31 CFR | Sanctioned-address screening at observation |
| ISO 27037 | Evidence chain of custody for on-chain observations |

### 6.4 Fail-Closed Posture

BlockchainMonitor is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

BlockchainMonitor is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Observation-to-advance | ≤ chain envelope | per-chain confirmation policy |
| Anchor-proof verification p99 | ≤ 30 s | per anchor batch |
| Reorg tolerance | ≥ 6 BTC / 12 ETH / 20 TRON / 2 KoreChain | governance policy |
| Mempool watch latency p95 | ≤ 3 s | per target address |
| Availability | ≥ 99.95% | per chain |

### 7.2 Runbook Triggers

- **Reorg past tolerance.** Retract prior observations through RailSync controlled-reversal; raise Sentinel posture; compose incident pack.
- **Node-client outage.** Redirect to redundant client; if majority lost, pause chain observations until restored.
- **Anchor-proof verification fail.** Halt anchor reliance for affected batch; escalate to KoreChain operations; re-verify after re-anchoring.
- **Mempool poisoning pattern.** Sentinel raises TIER_2; tighten pre-confirmation thresholds; compose advisory pack.
- **Credit-processor backlog.** Scale credit processor; evaluate per-chain policy for depth adjustment.

### 7.3 Observability Surface

- KorePulse signals: `chain.observation`, `chain.credit.observed`, `chain.reorg.detected`, `chain.anchor.verified`.
- Metrics: `observation_latency_seconds`, `credit_queue_depth`, `reorg_depth`, `anchor_verify_latency_ms`.
- Per-observation txid, depth, client, LICK envelope in structured logs.
- Traces: observe → classify → prove → signal.
- Dashboards: Per-Chain Depth, Credit Queue, Anchor Verification.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-observation signed envelope | Observer KoreID + LICK |
| Per-credit inclusion proof envelope | Merkle path + header set |
| Per-anchor verification record | KoreChain + public-chain inclusion |
| Per-reorg retraction trail | Via RailSync controlled-reversal |

## 8. Deployment Footprint

The production footprint of BlockchainMonitor is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — blockchainmonitor namespace |
| Namespace | blockchainmonitor-prod |
| Runtime | .NET 10 + per-chain node clients + Merkle verifiers |
| Container image | kmsacr.azurecr.io/blockchainmonitor:v1.0.0-ge47609166ab6 |
| Replica topology | redundant scanner pair per chain + 4 credit-processor + 2 mempool |
| Resource footprint (per replica) | 4 vCPU / 8Gi per scanner; persistent volume for header state |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

BlockchainMonitor holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreChain | Anchor attestations for proof verification |
| Stablecoin | Supply-event targets for observation |
| KoreBridge | Bridge-corridor addresses |
| Sentinel | Sanctioned-address feed |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RailSync | Credit observations for APO advance |
| KoreVault | Credit signal for slice update |
| Sentinel | Anomaly / mempool signal |
| OmniView | Chain-state drift publication |
| KoreAudit | Per-observation evidence |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of BlockchainMonitor. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Multi-Chain Scanner | A standing sovereign commitment of BlockchainMonitor — btc · eth · tron · korechain native. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Credit Processor | A standing sovereign commitment of BlockchainMonitor — inbound confirmations credited through apo. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Inclusion Proofs | A standing sovereign commitment of BlockchainMonitor — merkle proof emitted per credit. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reorg Guard | A standing sovereign commitment of BlockchainMonitor — confirmation depth policy per chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Mempool Watchdog | A standing sovereign commitment of BlockchainMonitor — pre-confirm surveillance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Feed | A standing sovereign commitment of BlockchainMonitor — anomalies raised in real time. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Scan | A declared step in the canonical operational flow of BlockchainMonitor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of BlockchainMonitor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Prove | A declared step in the canonical operational flow of BlockchainMonitor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Credit | A declared step in the canonical operational flow of BlockchainMonitor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of BlockchainMonitor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within BlockchainMonitor. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to stablecoin | A versioned, signed, policy-bound interface with stablecoin. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by BlockchainMonitor falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in BlockchainMonitor is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

BlockchainMonitor is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

BlockchainMonitor operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by BlockchainMonitor produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'blockchainmonitor' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by BlockchainMonitor in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: False inbound credit observation

**Adversary intent.** An actor attempts the following against BlockchainMonitor: false inbound credit observation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** ReorgGuard holds advance until confirmation depth; evidence is hashed against the canonical chain header set.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.blockchainmonitor.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Denial of Service: Node-client outage

**Adversary intent.** An actor attempts the following against BlockchainMonitor: node-client outage. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Redundant node clients per chain; observations require majority agreement before advance.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.blockchainmonitor.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Mempool poisoning masquerading as confirmed

**Adversary intent.** An actor attempts the following against BlockchainMonitor: mempool poisoning masquerading as confirmed. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Mempool signals are never accepted as finality; MempoolWatchdog emits advisory only.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.blockchainmonitor.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing BlockchainMonitor from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in BlockchainMonitor. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to BlockchainMonitor over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Scan.**

BlockchainMonitor performs the `scan` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

BlockchainMonitor performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Prove.**

BlockchainMonitor performs the `prove` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Credit.**

BlockchainMonitor performs the `credit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

BlockchainMonitor performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for BlockchainMonitor are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-BCM-01 | Reorg beyond tolerance | Catastrophic | RailSync-mediated retraction + Sentinel posture; residual Low. |
| RR-BCM-02 | Node-client outage | High | Redundant clients per chain + majority contract; residual Medium. |
| RR-BCM-03 | Mempool poisoning acted on as confirmed | Catastrophic | Mempool signals advisory only; architectural; residual Low. |
| RR-BCM-04 | Anchor-proof forgery | Catastrophic | Independent verification on target chain; residual Low. |
| RR-BCM-05 | Credit write without RailSync advance | Catastrophic | BlockchainMonitor has no write authority; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Chains observed | 4+ | BTC · ETH · TRON · KoreChain |
| Credit latency p95 | ≤ 6 blocks | per chain policy |
| Reorg tolerance | ≥ 6 BTC / 12 ETH | confirmation depth |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendation 15 — VASP controls
- FATF Travel Rule (Recommendation 16 guidance)
- OFAC 31 CFR — Sanctions screening
- ISO 27037 — Evidence chain of custody
- BIP-34 / BIP-66 — Bitcoin transaction format
- EIP-1559 — Ethereum fee market
- KoreNet internal: `BlockchainMonitor.Module/Services/BlockchainMonitoringService.cs`, `BlockchainScannerService.cs`, `CreditProcessorService.cs`, `BlockchainMonitorGrpcService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-034.*
