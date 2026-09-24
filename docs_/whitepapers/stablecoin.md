# Stablecoin — Sovereign stablecoin issuance, redemption and reserves attestation

**Publication.** KN-WP-030 · Core Platform · Tokenised Liquidity
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

The Stablecoin module is the Kore Nation's sovereign-grade tokenised
liquidity instrument. It issues, redeems and attests a fiat-reserved
digital unit that circulates across KoreChain-native, Ethereum, TRON
and (by contract) further sovereign chains, with a strict 1:1 reserve
attestation cadence and a quorum-signed mint/burn discipline enforced
in `Stablecoin.Module/Services/StablecoinService.cs`. Every mint
requires an authorising KoreVault reserve posting and a LICK-signed
operator quorum; every burn requires a redemption instruction validated
by Sentinel and a corresponding compensating posting on the reserve
account. Unilateral mint, uncollateralised circulation, and
off-ledger supply are architectural impossibilities.

Doctrinally the Stablecoin is governed as a *bearer instrument of the
sovereign*, not as a corporate product. Its reserves are held in
KoreVault accounts that sit under Kore Collective's regulated
balance-sheet discipline; reserve attestations are emitted every epoch
as signed, KoreChain-anchored reports; and its supply is audited
against KoreLedger postings by KoreReconcile on a rolling basis.
Redemption paths are exposed through KoreNet.API and arbitrated through
KoreOrchestrator; no counterparty can obtain redemption outside this
signed channel, and no operator can obstruct a lawful redemption inside
it.

Cross-chain movement of the Stablecoin is mediated by KoreBridge with
KoreChain as the authoritative source of truth for the token's
canonical ledger; a unit of Stablecoin on Ethereum exists because, and
only because, its minting was anchored on KoreChain and its reserve
counterpart is held at KoreVault. Sanctions screening is performed at
every hand — before the mint, before each transfer into a new
counterparty wallet, and before redemption — via the Sentinel pre-flight
policy gate. The Stablecoin's posture is *fail-closed on any sanctions
uncertainty*: if Sentinel cannot positively clear a counterparty, the
transfer is deferred rather than risked.

This white paper defines, in sovereign institutional terms, the constitutional role of Stablecoin inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Stablecoin operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

Stablecoin carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Reserves-Anchored | 1:1 reserve attestation every epoch |
| Multi-Chain Mint | Ethereum · TRON · KoreChain native |
| Quorum-Signed Mint/Burn | No unilateral supply change |
| Redemption Corridor | Fiat redemption through KoreVault |
| Sanctions Gate | Pre-transfer screening on every event |
| Omnivision Anchored | Supply and float visible on UV plane |

## 3. Scope & Positioning

**Stablecoin is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Reserves-Anchored, Multi-Chain Mint, Quorum-Signed Mint/Burn, Redemption Corridor, Sanctions Gate, Omnivision Anchored |
| Primary flow | Authorise → Mint → Circulate → Redeem → Attest |
| Upstream dependencies (authoritative sources) | KoreVault, KoreID, Sentinel, LICK, KoreNet.API |
| Downstream consumers (authoritative sinks) | KoreBridge, KoreChain, BlockchainMonitor, OmniView, RegulatoryGateway, KoreAudit |
| Regulatory classification | MiCA (EU), FATF Rec. 15, OFAC 31 CFR |

**Stablecoin is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Stablecoin is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 StablecoinService

**Role.** Authoritative mint / burn / transfer surface.

Sole entry point for every state change affecting Stablecoin supply. Validates the LICK quorum envelope, the reserve precondition (KoreVault posting present and cleared), and the sanctions posture before dispatching the on-chain action through KoreBridge.

### 4.2 ReserveLedger

**Role.** KoreVault-backed reserve book.

Maintains the 1:1 reserve posture — every mint is paired with a reserve deposit posting, every burn with a compensating release. The reserve book is reconciled to KoreLedger by KoreReconcile on a continuous cadence.

### 4.3 QuorumAuthoriser

**Role.** Operator-quorum gate for supply changes.

Requires a governance-defined quorum of LICK-signed operator envelopes for every mint above the de-minimis threshold and for every burn that releases reserve. Unilateral supply change is impossible.

### 4.4 MultiChainDispatcher

**Role.** Chain-native mint/burn transport.

Dispatches on-chain mint, burn and transfer actions through KoreBridge to KoreChain, Ethereum, TRON (and any further sovereign chain admitted by governance). Each dispatch carries a per-chain inclusion proof envelope on return.

### 4.5 SanctionsScreener

**Role.** Pre-transfer OFAC / EU / UN screening.

Screens counterparties at every mint, redemption and inter-chain transfer through Sentinel's live sanctions feed. A non-clear screen halts the action rather than risks a prohibited transfer; operators cannot override.

### 4.6 RedemptionCorridor

**Role.** Fiat-redemption dispatch.

Exposes a redemption path to counterparties through KoreNet.API. Validates redemption entitlement, reserve availability and corridor posture; drives the burn and the compensating KoreVault outbound posting through KoreOrchestrator.

### 4.7 ReserveAttestor

**Role.** Per-epoch attested reserve report.

Emits a signed, KoreChain-anchored reserve attestation every epoch: total circulating supply, total reserve balance, per-chain circulating breakdown, corridor exposures. The attestation is the canonical artefact for regulator reporting.

### 4.8 SupplyReconciler

**Role.** Circulating-supply independence check.

Reconciles on-chain circulating supply against the authorised mint / burn record. Any divergence — unauthorised mint, unaccounted burn — raises a Sentinel CRIT-2 posture and halts further supply changes.

### 4.9 StablecoinUetrSearchService

**Role.** UETR-keyed supply-event lookup.

Deterministic lookup across every mint / burn / transfer by UETR or KoreID counterparty. Used for regulator queries, for counterparty statements and for KoreReconcile's layer compare.

### 4.99 Operational Flow

The canonical operational flow of Stablecoin is:

**Authorise → Mint → Circulate → Redeem → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Stablecoin exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Mint (gRPC, quorum)

```proto
rpc MintStablecoin(MintRequest) returns (MintReceipt);

message MintRequest {
  string instrument_id = 1;             // e.g. "KCS-USD"
  string target_chain = 2;              // "ethereum" | "tron" | "korechain"
  string target_address = 3;
  string amount_minor = 4;
  string reserve_posting_id = 5;        // KoreLedger posting evidencing reserve
  repeated LickEnvelope quorum = 6;     // governance-quorum signatures
  string sentinel_clearance_id = 7;
}
```

### 5.2 Reserve attestation (JSON)

```json
{
  "instrument_id": "KCS-USD",
  "epoch_start": "2026-04-19T00:00:00Z",
  "epoch_end": "2026-04-19T01:00:00Z",
  "circulating_supply_minor": "218400000000000",
  "reserve_balance_minor":   "218410000000000",
  "reserve_ratio": "1.00005",
  "per_chain": {
    "korechain": "120000000000000",
    "ethereum":  "72400000000000",
    "tron":      "26000000000000"
  },
  "quorum_signers": ["kid:treasury_a", "kid:treasury_b", "kid:compliance_a"],
  "anchor_id": "kcn_0x8c12...11"
}
```

### 5.3 Redemption (JSON)

```json
POST /v1/stablecoin/redemptions
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "instrument_id": "KCS-USD",
  "counterparty_koreid": "kid:ctp_acme_capital_za",
  "amount_minor": "5000000000",
  "redemption_currency": "USD",
  "redemption_account": "ZA-USD-CTP-ACME-01",
  "memo": "Q2 2026 redemption tranche"
}
```

## 6. Security & Compliance

Security in Stablecoin is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Elevation of Privilege | Unauthorised mint bypassing quorum | QuorumAuthoriser refuses any mint without a governance-quorum LICK envelope; de-minimis threshold is explicit per corridor. |
| Tampering | Reserve book divergence from circulating supply | SupplyReconciler halts further supply changes on divergence and raises Sentinel CRIT-2 posture; attestation is emitted every epoch. |
| Spoofing | Redemption request from a spoofed counterparty | Redemption accepts only KoreID-attested envelopes through KoreNet.API; counterparty identity is re-verified at every redemption. |
| Information Disclosure | Reserve composition leakage | Per-epoch attestations expose aggregate totals only; detailed reserve allocations are disclosed only to governance quorum and regulator on request. |
| Denial of Service | Redemption-queue saturation | Queue-depth + per-counterparty cap + fail-closed on breach; redemptions held rather than dispatched on degraded evidence. |
| Tampering | Sanctions bypass on mint or transfer | SanctionsScreener gate is architectural; the dispatcher has no path past a non-clear screen. |
| Repudiation | Operator denies authorising a burn | Every burn carries a LICK quorum envelope with signer KoreIDs; the record is KoreChain-anchored within the finality window. |

### 6.2 Cryptographic Primitives

- LICK quorum signatures on every mint and burn
- On-chain signatures native to the target chain (BTC / ETH / TRON / KoreChain)
- BLS threshold signatures on reserve attestations
- SHA-256 forward-chain on supply-event evidence

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA (EU) | Asset-referenced / e-money token issuance discipline |
| FATF Rec. 15 | Virtual asset service provider controls |
| OFAC 31 CFR | Sanctions screening at issuance, transfer and redemption |
| FATF Travel Rule | Counterparty data accompanying virtual-asset transfers |
| IFRS 9 | Reserve accounting discipline |

### 6.4 Fail-Closed Posture

Stablecoin is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Stablecoin is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Mint latency p99 | ≤ 60 s | quorum-to-chain confirm |
| Burn latency p99 | ≤ 60 s | instruction-to-chain confirm |
| Reserve attestation cadence | ≤ 1 h | every epoch |
| Reserve ratio | ≥ 100.00% | at every attestation |
| Sanctions pre-transfer pass-rate | ≥ 99.9% | per cycle |
| Availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Reserve ratio drift.** Halt further mint; alert Sovereign Operator quorum; reconcile via KoreReconcile five-layer compare; reserve top-up through KoreVault.
- **Mint quorum failure.** Refuse mint; log incident; escalate to governance; no retry without fresh quorum envelope.
- **On-chain mint confirmation miss.** ReorgGuard holds advance; re-dispatch at next confirmation window; escalate after 3× SLA.
- **Sanctions screen degraded.** Fail-closed on transfers; hold redemptions; alert Sentinel; restore from DR feed.
- **Supply divergence from authorised record.** SupplyReconciler halts supply changes; Sentinel CRIT-2; governance-quorum investigation pack composed.

### 7.3 Observability Surface

- KorePulse signals: `stablecoin.mint.authorised`, `stablecoin.burn.authorised`, `stablecoin.redemption.started`, `stablecoin.reserve.attested`.
- Metrics: `reserve_ratio`, `mint_latency_seconds`, `burn_latency_seconds`, `sanctions_pass_rate`.
- Per-event LICK quorum signature set + anchor id in structured logs.
- Traces: mint / burn sagas end-to-end across chains.
- Dashboards: Reserve Posture, Supply Delta, Redemption Queue.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-mint / per-burn LICK quorum envelope | Chain inclusion proof + anchor id |
| Per-epoch reserve attestation | KoreChain-anchored; regulator-facing |
| Per-redemption saga evidence | Via KoreOrchestrator |
| Regulator reserve-attestation handover pack | Governance-quorum signed |

## 8. Deployment Footprint

The production footprint of Stablecoin is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — stablecoin namespace |
| Namespace | stablecoin-prod |
| Runtime | .NET 10 (`Stablecoin.Module.csproj`) + chain clients |
| Container image | kmsacr.azurecr.io/stablecoin:v1.0.0-gbd4969fd3b1d |
| Replica topology | 4 issuer / 4 redeemer / 2 attestor / 2 reconciler |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM session affinity for quorum signing |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Stablecoin holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | Reserve account posture |
| KoreID | Counterparty identity attestation |
| Sentinel | Sanctions clearance on every event |
| LICK | Governance quorum signatures |
| KoreNet.API | Redemption ingress |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreBridge | On-chain mint / burn dispatch |
| KoreChain | Supply-event anchor feed |
| BlockchainMonitor | Circulating-supply observations |
| OmniView | Supply drift publication |
| RegulatoryGateway | Reserve attestation delivery |
| KoreAudit | Supply-event evidence ingest |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Stablecoin. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Reserves-Anchored | A standing sovereign commitment of Stablecoin — 1:1 reserve attestation every epoch. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Multi-Chain Mint | A standing sovereign commitment of Stablecoin — ethereum · tron · korechain native. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum-Signed Mint/Burn | A standing sovereign commitment of Stablecoin — no unilateral supply change. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Redemption Corridor | A standing sovereign commitment of Stablecoin — fiat redemption through korevault. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sanctions Gate | A standing sovereign commitment of Stablecoin — pre-transfer screening on every event. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Omnivision Anchored | A standing sovereign commitment of Stablecoin — supply and float visible on uv plane. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Authorise | A declared step in the canonical operational flow of Stablecoin. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Mint | A declared step in the canonical operational flow of Stablecoin. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Circulate | A declared step in the canonical operational flow of Stablecoin. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Redeem | A declared step in the canonical operational flow of Stablecoin. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of Stablecoin. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Stablecoin. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korebridge | A versioned, signed, policy-bound interface with korebridge. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Stablecoin falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Stablecoin is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Stablecoin is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Stablecoin operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Stablecoin produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'stablecoin' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Stablecoin in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Elevation of Privilege: Unauthorised mint bypassing quorum

**Adversary intent.** An actor attempts the following against Stablecoin: unauthorised mint bypassing quorum. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** QuorumAuthoriser refuses any mint without a governance-quorum LICK envelope; de-minimis threshold is explicit per corridor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.stablecoin.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Reserve book divergence from circulating supply

**Adversary intent.** An actor attempts the following against Stablecoin: reserve book divergence from circulating supply. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** SupplyReconciler halts further supply changes on divergence and raises Sentinel CRIT-2 posture; attestation is emitted every epoch.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.stablecoin.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Redemption request from a spoofed counterparty

**Adversary intent.** An actor attempts the following against Stablecoin: redemption request from a spoofed counterparty. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Redemption accepts only KoreID-attested envelopes through KoreNet.API; counterparty identity is re-verified at every redemption.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.stablecoin.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Stablecoin from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Stablecoin. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Stablecoin over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Authorise.**

Stablecoin performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Mint.**

Stablecoin performs the `mint` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Circulate.**

Stablecoin performs the `circulate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Redeem.**

Stablecoin performs the `redeem` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

Stablecoin performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Stablecoin are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-STC-01 | Unauthorised mint | Catastrophic | QuorumAuthoriser required; reserve precondition gated; residual Low. |
| RR-STC-02 | Reserve divergence | Catastrophic | SupplyReconciler halts supply changes; governance investigation; residual Low. |
| RR-STC-03 | Sanctioned-counterparty transfer | Catastrophic | Pre-transfer screen architectural; fail-closed; residual Low. |
| RR-STC-04 | On-chain mint reorg beyond tolerance | High | ReorgGuard + RailSync reversal; residual Medium. |
| RR-STC-05 | Redemption-queue abuse | Medium | Entitlement + counterparty cap + Sentinel anomaly; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Reserve ratio | ≥ 100.00% | attested every epoch |
| Mint/Burn latency | ≤ 60 s | quorum-to-chain confirm |
| Sanctions pass-rate | ≥ 99.9% | pre-transfer screening |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA (EU) — Markets in Crypto-Assets Regulation
- FATF Recommendation 15 — Virtual asset service providers
- FATF Travel Rule (Recommendation 16 guidance)
- OFAC 31 CFR — Sanctions screening
- IFRS 9 — Reserve accounting
- EIP-20 / TRC-20 — Token standards on Ethereum / TRON
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `Stablecoin.Module/Services/StablecoinService.cs`, `StablecoinGrpcService.cs`, `StablecoinUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-030.*
