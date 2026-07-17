# KoreBridge — Cross-chain and Bitcoin–Fiat sovereign bridge

**Publication.** KN-WP-011 · Adjacent · Cross-Chain Fabric
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreBridge — sovereign hero plate](assets/heroes/korebridge.png)

> *Cross-chain and Bitcoin–Fiat sovereign bridge.*

## 1. Abstract

KoreBridge is the sovereign cross-chain and Bitcoin–Fiat bridge of the
Kore Nation. It is the module that atomically couples fiat-rail
settlements (RTGS, SWIFT, ISO 20022, ACH) with on-chain settlements
(Bitcoin mainnet, Ethereum mainnet, TRON mainnet) and with the
institutional stablecoin liquidity pools (USDT ERC-20 via OKX/Binance,
USDT TRC-20 via Kraken via the Bank of China CBDC bridge, USDC via
the KoreChain validator network). It is how the Kore Nation performs
settlements that span the fiat world and the crypto world without
introducing a trust boundary between them.

Doctrinally KoreBridge is *atomic or abort*. Every bridge operation is
authored as a hash-time-locked contract (HTLC) pair, one leg on the
fiat side (a KoreVault encumbrance or a GBCC dispatch) and one leg on
the crypto side (an on-chain escrow, swap or multi-sig release). Both
legs commit together, or neither leg commits. Partial completions are
rolled back in both directions by the KoreOrchestrator compensating
saga before the bridge transaction is considered terminal.

KoreBridge runs the *liquidity corridor register* — the catalogue of
which assets may bridge against which fiat corridors at which rate
band, with which counterparty, through which venue, under which risk
budget. The register is evaluated on every bridge request, and a
request that exceeds the corridor's risk budget is referred to the
KoreTreasury position-keeping desk for quorum-approval before
execution. No bridge transaction executes without a valid corridor
register entry and a non-zero remaining risk budget.

Finally, KoreBridge emits a *composite evidence pack* on every bridge
transaction: the fiat leg's ISO 20022 / SWIFT evidence (pacs.008,
pacs.002, MT103, MT900/910), the crypto leg's on-chain inclusion proof
(Bitcoin txid with N confirmations, Ethereum tx receipt, TRON tx
record), the HTLC preimage, the pair-commit attestation, and the
KoreChain double-anchor. This pack is the canonical artefact that
closes the corridor for the transaction and releases the KoreVault
encumbrance.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreBridge inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Between chains there is a sovereign seam. The bridge does not carry value; it carries attested proof.*

---

## 2. Sovereign Pillars

KoreBridge carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Bitcoin–Fiat Relay | Atomic FX settlement |
| Cross-Chain Swap | BTC · ETH · TRON · stablecoin |
| Liquidity Bridge | KoreNet internal liquidity |
| Atomic Commit | HTLC · swap receipts |
| Risk Corridor | Per-asset limits |
| Evidence Pack | Chain receipts + fiat ACK |

## 3. Scope & Positioning

**KoreBridge is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Bitcoin–Fiat Relay, Cross-Chain Swap, Liquidity Bridge, Atomic Commit, Risk Corridor, Evidence Pack |
| Primary flow | Quote → Lock → Swap → Settle → Release |
| Upstream dependencies (authoritative sources) | KoreOrchestrator, KoreTreasury, LICK, KoreID, KoreNation, Sentinel |
| Downstream consumers (authoritative sinks) | KoreVault, KoreSettlement, KoreChain, OmniView, KorePulse |
| Regulatory classification | MiCA (EU), FATF Travel Rule, OFAC Virtual Currency Guidance |

**KoreBridge is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreBridge is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CorridorRegister

**Role.** Signed register of bridge-eligible asset × fiat × rate band × venue.

Canonical catalogue of which assets may bridge against which fiat corridors at which rate band through which venue. Every entry names the risk budget, the exposure cap, the counterparty set, and the corridor-specific controls. Signed by the KoreTreasury quorum.

### 4.2 HtlcPairOrchestrator

**Role.** Pairs fiat-leg and crypto-leg HTLC contracts.

Authors the fiat-leg contract (KoreVault encumbrance or GBCC dispatch) and the crypto-leg contract (Bitcoin P2SH HTLC, Ethereum HTLC contract, TRON equivalent) with matching preimages and time locks. Both legs commit atomically or both abort.

### 4.3 PreimageCustodian

**Role.** LICK-held preimage with quorum release.

The HTLC preimage is held in LICK under the PayLockX-grade quorum discipline. Release of the preimage requires both legs' signed ready state and the KoreTreasury exposure clearance. Release is atomic — once disclosed, the preimage unlocks both legs simultaneously.

### 4.4 ChainObservers (BTC / ETH / TRON)

**Role.** Per-chain inclusion watchers.

Node-client observers (Bitcoin Core, Ethereum execution client, TRON full node) subscribed to the chain's inclusion stream. Each observer emits a confirmation event on target depth (6 BTC confirmations, 15 ETH blocks, 19 TRON blocks), and feeds it into the pair orchestrator.

### 4.5 LiquidityPoolManager

**Role.** Internal crypto-fiat liquidity pool coordination.

Manages the institutional stablecoin pools (USDT ERC-20 / TRC-20, USDC ERC-20), balances positions across venues (OKX, Binance, Kraken, Bank of China CBDC bridge), and coordinates rebalancing with KoreTreasury's position-keeping desk.

### 4.6 SwapVenue Integrations

**Role.** OKX, Binance, Kraken, CBDC bridge adapter ports.

Per-venue adapter ports normalising the venue's order lifecycle into the canonical KoreBridge model. Production flags (`FORCE_OKX_PRODUCTION`, `FORCE_KRAKEN_PRODUCTION`, `BLOCKCHAIN_MODE`) govern whether the adapter routes to the live venue or to the bench environment.

### 4.7 EvidenceAssembler

**Role.** Composite bridge evidence pack.

Assembles the fiat leg evidence (pacs.008/pacs.002/MT103/MT900/MT910), the crypto leg evidence (txid + confirmations), the HTLC preimage disclosure, the pair-commit attestation, and the KoreChain double-anchor into the canonical bridge evidence pack.

### 4.99 Operational Flow

The canonical operational flow of KoreBridge is:

**Quote → Lock → Swap → Settle → Release**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreBridge exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Corridor-register entry

```json
{
  "pair": "BTC->USD",
  "eligible_venues": ["okx", "kraken", "bank-of-china-cbdc"],
  "rate_band": { "floor_bps": 8, "cap_bps": 42 },
  "exposure_cap_usd": "20000000.00",
  "counterparty_class_whitelist": ["allied-sovereign", "tier-1-bank"],
  "signed_by": "koretreasury-quorum-2026-03",
  "signature": "MEUCIQC..."
}
```

### 5.2 HTLC pair envelope

```json
{
  "pair_id": "kb-pair-01HW9DQR...",
  "fiat_leg": {
    "module": "korevault",
    "pool": "KORE-INVESTEC-USD",
    "amount": { "value": "1000000.00", "currency": "USD" },
    "timelock": "2026-04-19T20:00:00Z"
  },
  "crypto_leg": {
    "chain": "bitcoin",
    "contract": "P2SH-HTLC",
    "amount_satoshi": 3214567890,
    "timelock_block": 914002
  },
  "preimage_custodian": "lick-hsm",
  "composed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreBridge is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | HTLC preimage extraction outside release | Preimage held in LICK HSM; release requires both legs' signed ready state; exfiltration path architecturally absent. |
| Repudiation | Swap-venue denies having executed the crypto leg | Venue adapter records order lifecycle signed attestations; chain observers confirm inclusion independently. |
| Information Disclosure | Position leak via public-chain observation | On-chain HTLC contracts use CoinJoin-compatible patterns where permitted; internal hedging smooths public-visible position. |
| Denial of Service | Venue liquidity exhaustion on one side | Multi-venue adapter pool; failover to alternate venue; KoreTreasury position-keeping arms the alternate pool. |
| Elevation of Privilege | Unauthorised corridor-register mutation | Register mutations require KoreTreasury quorum signature; governance-anchored. |
| Atomic-Swap Timing | Preimage disclosed before both legs ready | PreimageCustodian blocks disclosure until both-legs-ready signed attestation is held; no alternative path exists. |

### 6.2 Cryptographic Primitives

- Hash-Time-Locked Contracts (HTLC) on Bitcoin and Ethereum
- SHA-256 preimage commitment
- LICK-held preimage with quorum release
- Chain-observer confirmation at target depth
- BIP-340 Schnorr signatures where applicable

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA (EU) | Crypto-asset service provider governance |
| FATF Travel Rule | Originator/beneficiary data on crypto transfers |
| OFAC Virtual Currency Guidance | Sanctions-screened on-chain counterparties |
| SEC Custody Rule | Sovereign custody of bridged assets |
| Basel Cryptoasset Framework | Prudential treatment |

### 6.4 Fail-Closed Posture

KoreBridge is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreBridge is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Corridor-register lookup p95 | ≤ 50 ms | per pair |
| HTLC pair establish p95 | ≤ 4 s | fiat + crypto leg |
| Chain confirmation wait | 6 BTC blocks / 15 ETH / 19 TRON | per asset |
| Preimage release atomicity | 100% | both legs or neither |
| Venue-swap success rate | ≥ 99.8% | rolling 7-day |

### 7.2 Runbook Triggers

- **Venue outage.** Failover to alternate venue, engage bridge supervisor, open KorePulse P1 if sustained.
- **Chain confirmation stall.** Verify chain observer, engage bridge supervisor, extend timeout per KoreTreasury risk envelope.
- **HTLC pair abort.** Release preimage only to return-path, preserve evidence, engage Sentinel for forensic review.
- **Corridor-register mutation required.** Convene KoreTreasury quorum, sign new register version, commit to KoreChain.

### 7.3 Observability Surface

- Prometheus scrape (corridor_lookup_latency, htlc_establish_latency, chain_confirmation_wait, venue_success_rate).
- OTLP spans on every swap event.
- Grafana dashboard `korebridge/<corridor>`.
- Per-venue health probes every 30s.
- KorePulse signal stream `korebridge.*`.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| HTLC pair | Signed pair-commit envelope |
| Chain confirmation | Signed confirmation record |
| Preimage release | LICK-released preimage with both-legs-ready evidence |
| Swap execution | Signed venue-execution record + chain txid |
| Daily bridge attestation | Signed daily summary |

## 8. Deployment Footprint

The production footprint of KoreBridge is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korebridge namespace |
| Namespace | korebridge-prod |
| Runtime | .NET 10 + venue adapters + chain clients |
| Container image | kmsacr.azurecr.io/korebridge:v1.0.0-g4e90b42d15bf |
| Replica topology | 4 per corridor (primary + secondary + observer pair) |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; persistent venue-order cache |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreBridge holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Pair arming instructions |
| KoreTreasury | Corridor register + exposure cap |
| LICK | Preimage custody + pair signing |
| KoreID | Persona entitlement |
| KoreNation | Corridor policy |
| Sentinel | Enforcement state |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | Fiat-leg encumbrance + release |
| KoreSettlement | Fiat-leg dispatch |
| KoreChain | Pair and preimage evidence |
| OmniView | Bridge tier feed |
| KorePulse | Swap signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreBridge. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Bitcoin–Fiat Relay | A standing sovereign commitment of KoreBridge — atomic fx settlement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Chain Swap | A standing sovereign commitment of KoreBridge — btc · eth · tron · stablecoin. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Liquidity Bridge | A standing sovereign commitment of KoreBridge — korenet internal liquidity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Commit | A standing sovereign commitment of KoreBridge — htlc · swap receipts. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Risk Corridor | A standing sovereign commitment of KoreBridge — per-asset limits. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Pack | A standing sovereign commitment of KoreBridge — chain receipts + fiat ack. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Quote | A declared step in the canonical operational flow of KoreBridge. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Lock | A declared step in the canonical operational flow of KoreBridge. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Swap | A declared step in the canonical operational flow of KoreBridge. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreBridge. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KoreBridge. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreBridge. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreChain | A versioned, signed, policy-bound interface with KoreChain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreSettlement | A versioned, signed, policy-bound interface with KoreSettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreBridge falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreBridge is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreBridge is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreBridge operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreBridge produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korebridge' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreBridge in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: HTLC preimage extraction outside release

**Adversary intent.** An actor attempts the following against KoreBridge: htlc preimage extraction outside release. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Preimage held in LICK HSM; release requires both legs' signed ready state; exfiltration path architecturally absent.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korebridge.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Swap-venue denies having executed the crypto leg

**Adversary intent.** An actor attempts the following against KoreBridge: swap-venue denies having executed the crypto leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Venue adapter records order lifecycle signed attestations; chain observers confirm inclusion independently.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korebridge.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Position leak via public-chain observation

**Adversary intent.** An actor attempts the following against KoreBridge: position leak via public-chain observation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** On-chain HTLC contracts use CoinJoin-compatible patterns where permitted; internal hedging smooths public-visible position.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korebridge.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreBridge from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreBridge. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreBridge over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Quote.**

KoreBridge performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Lock.**

KoreBridge performs the `lock` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Swap.**

KoreBridge performs the `swap` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

KoreBridge performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Release.**

KoreBridge performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreBridge are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-BRIDGE-01 | Atomic swap timing violation | Catastrophic | PreimageCustodian release only on both-legs-ready; residual Low. |
| RR-BRIDGE-02 | Venue outage | High | Multi-venue adapter + failover + supervisor alert; residual Medium. |
| RR-BRIDGE-03 | Chain reorg | Medium | Target depth confirmation; residual Low. |
| RR-BRIDGE-04 | Rate-band breach | Medium | Corridor register + refused swap; residual Low. |
| RR-BRIDGE-05 | Exposure-cap breach | High | Treasury envelope + refused arming; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Assets | BTC · ETH · TRON | + stablecoins |
| Swap Mode | Atomic | HTLC / locked |
| Liquidity | Internal | KoreNet bridge |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA (EU) — Markets in Crypto-Assets Regulation
- FATF Travel Rule (Recommendation 16)
- BIS Basel Cryptoasset Framework
- BIP-199 — HTLC
- KoreNet internal: `KoreBridge.Module/CorridorRegister/*`, `HtlcPairOrchestrator/*`, `PreimageCustodian/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-011.*
