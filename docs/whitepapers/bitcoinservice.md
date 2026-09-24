# BitcoinService — Sovereign Bitcoin-network bridge with compliance gating and atomic cross-asset swaps

**Publication.** KN-WP-084 · Core Platform · External Rail Bridge
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

BitcoinService is the sovereign Bitcoin-network bridge of the
Kore Nation. It is the single module authorised to originate a
Bitcoin transaction against a Kore custody position, the single
module authorised to credit a Kore ledger account from an
inbound Bitcoin confirmation, and the single module authorised
to couple a Bitcoin leg to a KoreChain + ETH triple anchor.
Every spend is hybrid-custodied — the primary path is the
sovereign full-node running alongside the module, the failover
path is BitGo-backed — and every spend is gated by Chainalysis
and Elliptic compliance screens before signatures are
constructed.

Bridge discipline is atomic. BTC ↔ ETH, BTC ↔ Gold and BTC ↔ Fiat
swaps are composed against the sovereign atomic-settlement
primitive: both legs move together or neither does. Confirmation
policy is sovereign: six confirmations are treated as finality on
inbound credits at current corridor posture, and the confirmation
threshold lifts when Sentinel publishes heightened posture. Every
spend carries the originating KoreNet UETR in an OP_RETURN
payload so the Bitcoin leg can be reconciled against KoreLedger
by UETR alone.

BitcoinService is paired with KoreLedger (posting), KoreVault
(xpriv custody + session keys), Sentinel (posture gating),
RegulatoryGateway (suspicious-activity disclosure), KoreChain
(anchor), PaymentFinality (crystallisation), KoreOracle (fee /
rate feed) and KorePaymentMirror (onward tranche routing). It
operates under the Kore Society Sovereign DAO Cooperative's
external-rail-bridge mandate, with the Sovereign Operator
accountable for custody integrity, compliance-gate adherence and
triple-anchor timeliness.

This white paper defines, in sovereign institutional terms, the constitutional role of BitcoinService inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *BitcoinService operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

BitcoinService carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Hybrid-Node Custody | Primary full-node plus BitGo-backed failover for every spend |
| Compliance-First Spend | Every spend gated by Chainalysis + Elliptic screening |
| Atomic BTC Bridges | BTC ↔ ETH, BTC ↔ Gold, BTC ↔ Fiat swaps settle together or not at all |
| UETR-Keyed Anchor | Every Bitcoin leg anchored against the originating KoreNet UETR |
| Sovereign Fee Policy | Fees and confirmations follow a sovereign fee-envelope schedule |
| Chain-Anchored Posting | Bitcoin confirmations sealed back into KoreChain + ETH for triple-anchor discipline |

## 3. Scope & Positioning

**BitcoinService is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Hybrid-Node Custody, Compliance-First Spend, Atomic BTC Bridges, UETR-Keyed Anchor, Sovereign Fee Policy, Chain-Anchored Posting |
| Primary flow | Price → Screen → Sign → Broadcast → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOracle, Sentinel, RegulatoryGateway |
| Downstream consumers (authoritative sinks) | KoreLedger, PaymentFinality, KoreChain, KorePaymentMirror, OmniView |
| Regulatory classification | FATF R.10, R.16, POPIA / GDPR Art. 5 / Art. 6(1)(c), CPMI-IOSCO PFMI Principle 8 |

**BitcoinService is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

BitcoinService is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 FeeEnvelopeReader

**Role.** Sovereign fee-envelope consumer.

Reads the corridor's fee envelope from KoreOracle and refuses spends whose implied fee is outside the envelope.

### 4.2 ComplianceScreener

**Role.** AML + sanctions screen.

Runs every outbound address through Chainalysis and Elliptic; a hit halts the spend and opens a RegulatoryGateway disclosure.

### 4.3 NodeSpendPath

**Role.** Primary full-node signer.

Signs the transaction against the sovereign Bitcoin full-node (bitcoin-node:8332) under a KoreVault-custodied xpriv.

### 4.4 BitGoFailoverPath

**Role.** Secondary managed-custody signer.

Falls back to BitGo-backed custody when the primary full-node is unhealthy; failover is posture-controlled and anchored.

### 4.5 BroadcastDispatcher

**Role.** Mempool broadcast relay.

Broadcasts the signed transaction through multiple independent relays and tracks confirmation depth against the sovereign finality threshold.

### 4.6 ConfirmationWatcher

**Role.** Confirmation depth monitor.

Treats six confirmations as finality at baseline posture; escalates the threshold when Sentinel publishes heightened posture.

### 4.7 BridgeAtomicityCoupler

**Role.** BTC ↔ ETH / Gold / Fiat coupler.

Couples the Bitcoin leg to the atomic-settlement primitive so the bridge leg and the counter-leg settle together.

### 4.8 BitcoinServiceUetrBinder

**Role.** UETR / OP_RETURN binder.

Stamps the originating KoreNet UETR into the OP_RETURN payload so the Bitcoin leg is reconcilable by UETR alone.

### 4.9 TripleAnchorRelay

**Role.** KoreChain + BTC + ETH anchor.

Anchors each confirmed leg on KoreChain + BTC + ETH per the sovereign triple-anchor discipline.

### 4.10 BitcoinServiceService

**Role.** Module façade.

Exposes the REST + gRPC surface and coordinates the subsystems above, with continuous KorePulse signalling.

### 4.99 Operational Flow

The canonical operational flow of BitcoinService is:

**Price → Screen → Sign → Broadcast → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

BitcoinService exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Primary Bitcoin leg RPC (gRPC)

```proto
rpc SubmitBitcoinLeg(BtcLegRequest) returns (BtcLegReceipt);

message BtcLegRequest {
  string uetr = 1;                  // 36-char alphanumeric, RFC 9562 UUIDv4 derivative
  string corridor = 2;              // e.g. kn-btc-onchain
  string counterparty_kid = 3;      // KoreID of the counterparty
  Money amount = 4;                 // e.g. 100.00000000 BTC
  string evidence_ref = 5;          // KoreVault-retained evidence handle
  string operator_kid = 6;          // KoreID of the admitting operator
}

message BtcLegReceipt {
  string uetr = 1;
  string state = 2;                 // PRICED | SCREENED | SIGNED | BROADCAST | CONFIRMED | FINAL
  string anchor_block = 3;          // KoreChain anchor reference
  google.protobuf.Timestamp terminal_at = 4;
}
```

### 5.2 Evidence envelope (JSON)

```json
POST /v1/bitcoinservice/envelope
Authorization: Bearer <koreid-operator-token>
Content-Type: application/json

{
  "uetr": "565c75f61c551b980e50d9377ed8d14f18bf",
  "counterparty_kid": "kid:bridge_btc_ovex_sov_1",
  "corridor": "kn-btc-onchain",
  "amount": "100.00000000 BTC",
  "evidence_class": "SOURCE_OF_FUNDS+BENEFICIARY_ATTESTATION",
  "vault_handle": "kv://korevault/bitcoinservice/2026q2/565c75f61c55",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y",
  "lick_envelope_hash": "sha256:6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f"
}
```

### 5.3 UETR search (CLI)

```bash
korebtc search-uetr \
    --uetr 565c75f61c551b980e50d9377ed8d14f18bf \
    --include-evidence \
    --include-anchors \
    --report /var/evidence/bitcoinservice/search-565c75f61c55.json
```

## 6. Security & Compliance

Security in BitcoinService is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated counterparty identity on a Bitcoin leg admission | Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the Bitcoin-bridge surface. |
| Tampering | Altered Bitcoin leg envelope after admission | Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor. |
| Repudiation | Counterparty denies an executed Bitcoin leg | Every Bitcoin leg carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of Bitcoin leg evidence to an unentitled lens | Evidence is sealed by LICK HMAC-SHA256, scoped by KoreID entitlement lens and retained inside KoreVault; cross-lens reads are denied by scope enforcement. |
| Denial of Service | Flood of Bitcoin leg admissions | BitcoinService is auto-scaled by KEDA on request depth and the corridor rate limiter holds admissions over the per-participant per-second ceiling. |
| Elevation of Privilege | Attempt to route Bitcoin legs outside a registered corridor | Corridor set is quorum-provisioned through CorridorManagement; out-of-corridor admissions fail pre-flight and are escalated through Sentinel. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every Bitcoin leg envelope
- KoreID-bound operator and counterparty signatures on every Bitcoin leg
- SHA-256 canonical hash on every Bitcoin leg anchored on KoreChain + BTC + ETH
- TLS 1.3 with mutual authentication between the module and every external counterparty
- BLS-threshold signatures on sovereign quorum envelopes

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF R.10, R.16 | Customer due diligence and wire-transfer transparency |
| POPIA / GDPR Art. 5 / Art. 6(1)(c) | Lawfulness, fairness and minimisation of processing |
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| ISO 27001 Annex A.9 / A.10 / A.13 | Access control, cryptography and communications security |
| SOC 2 Type II | Operational controls and integrity |

### 6.4 Fail-Closed Posture

BitcoinService is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

BitcoinService is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| BitcoinService admission p95 | ≤ 500 ms | intake → admitted envelope |
| BitcoinService finality p99 | ≤ 2 s | admitted → attested |
| Rollback correctness | 100% | partial-fail Bitcoin legs fully unwound |
| KorePulse signal coverage | 100% | every state transition emits a signal |
| UETR search p95 | ≤ 180 ms | any-Bitcoin leg lookup across module history |

### 7.2 Runbook Triggers

- **Sentinel hold.** Sentinel returns a hold posture for the corridor; open Bitcoin legs are paused; counterparty notified; hold is cleared only by governance quorum decision and the held Bitcoin legs are resumed against the next admission window.
- **Anchor backlog.** KoreChain anchor window falls behind the declared cadence; `bitcoin.leg.anchor.backlog` KorePulse alert fires; ChainAnchorRelay is scaled; admissions are held when the backlog crosses the sovereign ceiling.
- **Partial-fail.** A Bitcoin leg fails to reach BitcoinService's terminal state; deterministic rollback is triggered from the admission record; the originator is notified; Sentinel opens an incident and RegulatoryGateway composes the disclosure if required.
- **Corridor posture change.** CorridorManagement publishes a posture change; the admission gate is re-parameterised against the new envelope and KorePulse emits `bitcoin.leg.corridor.posture.change` for OmniView and regulator lenses.

### 7.3 Observability Surface

- KorePulse signals: `bitcoin.leg.admitted`, `bitcoin.leg.progressed`, `bitcoin.leg.terminal`, `bitcoin.leg.rolled_back`, `bitcoin.leg.anchored`.
- Metrics: `admission_latency_ms`, `terminal_latency_ms`, `rollback_count`, `anchor_backlog`, `uetr_search_latency_ms`.
- Traces: admit → validate → progress → terminal → anchor for every Bitcoin leg.
- Dashboards: BitcoinService Admission Funnel, Corridor Posture, Anchor Backlog, UETR Search Health.
- Structured logs: UETR, counterparty KoreID, corridor, admission hash and terminal hash on every log line.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-Bitcoin leg admission envelope | Immutable admission record sealed on KoreVault |
| Per-Bitcoin leg signed evidence chain | LICK HMAC-SHA256 sealed evidence pack |
| Per-Bitcoin leg terminal hash | KoreChain + BTC + ETH triple anchor |
| Per-corridor posture envelope | Sentinel posture record retained on KoreAudit |

## 8. Deployment Footprint

The production footprint of BitcoinService is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — BitcoinService namespace |
| Namespace | bitcoinservice-prod |
| Runtime | .NET 10 (`BitcoinService.Module.csproj`) + gRPC + REST |
| Container image | kmsacr.azurecr.io/bitcoinservice:v1.0.0-g04daaa42d9dc |
| Replica topology | 4 admission / 4 validator / 4 executor / 2 uetr-search / 2 anchor |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica (executor replicas scaled to 4 vCPU / 8Gi under surge posture) |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

BitcoinService holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Operator + signer identity |
| KoreVault | xpriv + session key custody |
| KoreOracle | Fee + rate envelope |
| Sentinel | Posture + compliance gating |
| RegulatoryGateway | Suspicious-activity disclosure |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Credit / debit posting |
| PaymentFinality | Crystallisation coupling |
| KoreChain | Triple-anchor dispatch |
| KorePaymentMirror | Onward tranche routing |
| OmniView | Bitcoin bridge posture badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of BitcoinService. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Hybrid-Node Custody | A standing sovereign commitment of BitcoinService — primary full-node plus bitgo-backed failover for every spend. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Compliance-First Spend | A standing sovereign commitment of BitcoinService — every spend gated by chainalysis + elliptic screening. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic BTC Bridges | A standing sovereign commitment of BitcoinService — btc ↔ eth, btc ↔ gold, btc ↔ fiat swaps settle together or not at all. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Keyed Anchor | A standing sovereign commitment of BitcoinService — every bitcoin leg anchored against the originating korenet uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Fee Policy | A standing sovereign commitment of BitcoinService — fees and confirmations follow a sovereign fee-envelope schedule. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Chain-Anchored Posting | A standing sovereign commitment of BitcoinService — bitcoin confirmations sealed back into korechain + eth for triple-anchor discipline. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Price | A declared step in the canonical operational flow of BitcoinService. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Screen | A declared step in the canonical operational flow of BitcoinService. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign | A declared step in the canonical operational flow of BitcoinService. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Broadcast | A declared step in the canonical operational flow of BitcoinService. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of BitcoinService. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within BitcoinService. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to regulatorygateway | A versioned, signed, policy-bound interface with regulatorygateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by BitcoinService falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in BitcoinService is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

BitcoinService is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

BitcoinService operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by BitcoinService produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'bitcoinservice' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by BitcoinService in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated counterparty identity on a Bitcoin leg admission

**Adversary intent.** An actor attempts the following against BitcoinService: fabricated counterparty identity on a bitcoin leg admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the Bitcoin-bridge surface.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.bitcoinservice.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered Bitcoin leg envelope after admission

**Adversary intent.** An actor attempts the following against BitcoinService: altered bitcoin leg envelope after admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.bitcoinservice.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an executed Bitcoin leg

**Adversary intent.** An actor attempts the following against BitcoinService: counterparty denies an executed bitcoin leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every Bitcoin leg carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.bitcoinservice.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing BitcoinService from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in BitcoinService. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to BitcoinService over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Price.**

BitcoinService performs the `price` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Screen.**

BitcoinService performs the `screen` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Sign.**

BitcoinService performs the `sign` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Broadcast.**

BitcoinService performs the `broadcast` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

BitcoinService performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for BitcoinService are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-BTC-01 | Counterparty sanctions breach on a Bitcoin leg admission | Catastrophic | KoreID identity + Sentinel screening + RegulatoryGateway disclosure path; residual Low. |
| RR-BTC-02 | Evidence fabrication on a Bitcoin leg | High | KoreVault-backed evidence + attestor KoreID bind + deterministic audit replay; residual Low. |
| RR-BTC-03 | Anchor backlog against the declared cadence | High | ChainAnchorRelay auto-scales under KorePulse alert; admissions are held when the backlog crosses the sovereign ceiling; residual Low. |
| RR-BTC-04 | Partial-fail of a Bitcoin leg without clean rollback | High | BitcoinService uses the admission record + per-member release receipts to drive deterministic rollback; replay test is part of the sovereign CI gate; residual Low. |
| RR-BTC-05 | Operator-identity compromise inside the Bitcoin legs surface | High | KoreID HSM-rooted certificates + scoped entitlement + Sentinel behavioural-anomaly monitor; compromise quenches the operator's admission ability within one minute; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Spend confirmation p95 | ≤ 18 min | broadcast → 6-conf finality (k=6) |
| Compliance block-rate | ≤ 0.05% | sanctioned spends stopped at screen |
| Bridge atomicity | 100% | swaps settle both legs or neither |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 10, 16 — Customer due diligence and wire-transfer transparency
- POPIA / GDPR Article 5 / 6(1)(c) — Lawfulness, fairness and minimisation
- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- ISO 27001 Annex A.9 / A.10 / A.13 — Access control, cryptography and communications security
- SOC 2 Type II — Operational controls and integrity
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `BitcoinService.Module` — sovereign BitcoinService source of record

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-084.*
