# ExchangeLiquidity — Sovereign exchange-side liquidity orchestrator — provisioning, withdrawal and rebalance across venue set

**Publication.** KN-WP-107 · Core Platform · Market Liquidity
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

ExchangeLiquidity is the Kore Nation's sovereign exchange-side
liquidity orchestrator. It is the single module authorised to
provision liquidity at a registered exchange venue, to withdraw
liquidity under a quorum-signed envelope, to rebalance liquidity
across venues under a sovereign envelope cap, and to surface the
aggregate exposure across the entire venue set. Every liquidity
movement carries a deterministic UETR that indexes the move against
the source treasury account, the destination venue account, the
corridor under which the move was authorised and the evidence packet
that backs the move. No exchange-side liquidity movement may occur
outside ExchangeLiquidity; venues refuse off-orchestrator movements at
the provisioning boundary.

Venue-health coupling is a first-class doctrine. ExchangeLiquidity
subscribes to venue-health telemetry — venue posture, order-book depth,
settlement-engine health, custody-surface health — and re-prices its
liquidity envelope against the composite health signal. When a venue's
health degrades beyond the sovereign envelope, ExchangeLiquidity
compresses its provisioning against that venue, withdraws excess
liquidity under a quorum-signed envelope, and rebalances the freed
liquidity to healthier venues under the sovereign exposure cap. The
rebalance path is reproducible; the same health input set produces the
same rebalance output.

ExchangeLiquidity is paired with KoreExchange (venue interface),
KoreTreasury (funding source), FX (cross-currency leg), KoreOrchestrator
(workflow arm), KoreOracle (mid / envelope feeds), Sentinel (incident
escalation), OmniView (posture badges) and PaymentFinality
(crystallisation surface). It operates under the Kore Society Sovereign
DAO Cooperative's market-liquidity mandate, with the Sovereign Operator
accountable for provisioning integrity, envelope discipline and
exposure fidelity.

Aggregate-exposure governance holds the module to an explicit cap on
net liquidity across the venue set. Exposure is computed on every
movement; movements that would breach the cap are held, the operator
quorum is paged, and the cap is either lifted under a governance-review
queue or the movement is cancelled with a signed refusal packet. The
exposure surface is the canonical input to the broader
SettlementClearing defaulter-pays model.

This white paper defines, in sovereign institutional terms, the constitutional role of ExchangeLiquidity inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *ExchangeLiquidity operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

ExchangeLiquidity carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Venue-Scoped Provisioning | Liquidity sized per venue and per corridor |
| Quorum-Signed Withdrawal | Every withdrawal m-of-n signed |
| Envelope-Bounded Rebalance | Rebalance confined to the sovereign envelope |
| UETR-Indexed Movements | Every liquidity movement carries a UETR |
| Venue-Health Coupling | Posture tied to venue-health telemetry |
| Sovereign Exposure Ceiling | Aggregate exposure capped across venues |
| Finality Before Surface | Liquidity visible only after rail finality |

## 3. Scope & Positioning

**ExchangeLiquidity is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Venue-Scoped Provisioning, Quorum-Signed Withdrawal, Envelope-Bounded Rebalance, UETR-Indexed Movements, Venue-Health Coupling, Sovereign Exposure Ceiling, Finality Before Surface |
| Primary flow | Provision → Observe → Rebalance → Withdraw → Attest |
| Upstream dependencies (authoritative sources) | KoreTreasury, KoreExchange, KoreOracle, KoreID, LICK |
| Downstream consumers (authoritative sinks) | FX, KoreOrchestrator, Sentinel, OmniView, PaymentFinality, KoreChain |
| Regulatory classification | CPMI-IOSCO PFMI Principle 7, MiFID II / MiFIR, Basel III LCR |

**ExchangeLiquidity is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

ExchangeLiquidity is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ExchangeLiquidityService

**Role.** Authoritative venue-liquidity orchestrator.

Admits provision / withdraw / rebalance operations against the registered venue set. Lives in `ExchangeLiquidity.Module/Services/ExchangeLiquidityService.cs`.

### 4.2 VenueRegistry

**Role.** Venue-scope anchor.

Maintains the canonical registry of exchange venues, their custody surfaces, their health telemetry endpoints and their sovereign envelope caps.

### 4.3 ProvisioningEngine

**Role.** Provision-leg composer.

Composes the provision envelope against the KoreTreasury source account and the venue's custody surface; emits a deterministic UETR indexing both legs.

### 4.4 WithdrawalAuthority

**Role.** Quorum-signed withdrawal surface.

Admits withdrawals only under an m-of-n sovereign seal; composes the withdraw envelope; emits the reversal path when venue-side settlement fails.

### 4.5 RebalanceEngine

**Role.** Envelope-bounded rebalancer.

Computes a reproducible rebalance across the venue set against the sovereign envelope cap; refuses to emit a rebalance whose sum exceeds the cap.

### 4.6 VenueHealthMonitor

**Role.** Health-tick subscriber.

Subscribes to per-venue health telemetry; composes a composite health score per venue; triggers posture-revision workflows when the score drifts.

### 4.7 ExposureLedger

**Role.** Aggregate-exposure surface.

Maintains the aggregate exposure across every venue and every corridor; blocks movements that would breach the sovereign exposure cap.

### 4.8 FinalitySentinel

**Role.** Venue-side finality verifier.

Awaits venue-side finality on every movement; refuses to surface liquidity until the venue acknowledges final posting.

### 4.9 ExchangeLiquidityGrpcService

**Role.** External gRPC surface.

Publishes the canonical liquidity interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.10 ExchangeLiquidityUetrSearchService

**Role.** UETR-indexed movement lookup.

Exposes UETR-indexed search across historical provisions / withdrawals / rebalances for OmniView and the operator-quorum surface.

### 4.99 Operational Flow

The canonical operational flow of ExchangeLiquidity is:

**Provision → Observe → Rebalance → Withdraw → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

ExchangeLiquidity exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Provision liquidity (gRPC)

```proto
rpc ProvisionLiquidity(ProvisioningRequest) returns (ProvisioningReceipt);

message ProvisioningRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string venue_id = 2;             // registered venue identifier
  string corridor = 3;             // kn-usd-us | kn-eur-eu | kn-zar-za | kn-gbp-uk | kn-sgd-sg | kn-jpy-jp
  string source_account_id = 4;
  Money amount = 5;
  string operator_kid = 6;
  string lick_signature = 7;
}

message ProvisioningReceipt {
  string uetr = 1;
  ProvisioningState state = 2;     // ADMITTED | POSTED | CONFIRMED | ANCHORED | REVERSED
  string anchor_block = 3;
  google.protobuf.Timestamp confirmed_at = 4;
}
```

### 5.2 Withdraw liquidity (JSON)

```json
POST /v1/xliq/withdraw
Authorization: Bearer <governance-quorum-token>

{
  "withdraw_id": "xlw_2026q2_4c8a1b9e2f56",
  "venue_id": "venue:kmsbkx:primary",
  "amount": {"currency": "USD", "value": 150000000},
  "destination_account_id": "korenettreasury:usd:reserve_a",
  "justification": "venue health score < 0.65 for 10m",
  "quorum": [
    {"signer_kid": "kid:xliq_ops_a", "sig": "bls:0x91a5c..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0x27fd0..."}
  ]
}
```

### 5.3 Rebalance venues (CLI)

```bash
xliq rebalance \
    --venues venue:kmsbkx:primary,venue:kmsbkx:sg,venue:kmsbkx:eu \
    --target-weights '{"primary":0.55,"sg":0.25,"eu":0.20}' \
    --envelope-cap-usd 500000000 \
    --report /var/evidence/xliq/rebalance.json
```

## 6. Security & Compliance

Security in ExchangeLiquidity is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated venue-health telemetry | Every telemetry source is a signed service identity; unsigned ticks are refused by VenueHealthMonitor. |
| Tampering | Altered provisioning leg in flight | Envelope hash is anchored on admission and re-verified at venue-side confirmation. |
| Repudiation | Venue denies a confirmed movement | Every movement carries a UETR and a venue-side acknowledgement receipt anchored on KoreChain; repudiation cannot stand against the anchor. |
| Information Disclosure | Leak of venue envelope | Envelope material scoped per venue lens; cross-lens reads denied by ULL entitlement. |
| Denial of Service | Flood of rebalance requests | Rebalance admission rate-limited per operator and per envelope; excess shed before engine invocation. |
| Elevation of Privilege | Attempt to breach the sovereign exposure cap | ExposureLedger fail-closed on cap breach; refused-packet retained; Sentinel escalation. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every liquidity movement
- BLS threshold signatures on sovereign withdrawal envelopes
- SHA-256 canonical hash on every movement anchored on KoreChain
- TLS 1.3 mutual authentication on every venue channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 7 | Liquidity risk |
| MiFID II / MiFIR | Venue transparency and best execution |
| Basel III LCR | Liquidity coverage |
| ISO 27001 Annex A.13 | Communications security |
| SOC 2 Type II | Venue-channel integrity and availability |

### 6.4 Fail-Closed Posture

ExchangeLiquidity is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

ExchangeLiquidity is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Provisioning latency p95 | ≤ 4 s | request → venue-side confirmation |
| Rebalance envelope adherence | 100% | no rebalance outside envelope |
| Venue-health propagation | ≤ 2 s | health tick → posture update |
| Withdrawal quorum success | ≥ 99.97% | first-pass quorum on withdrawal |
| Exposure-cap breach rate | 0 | no movement outside cap |

### 7.2 Runbook Triggers

- **Venue health degraded.** Venue health score drops below the envelope; ProvisioningEngine compresses provisioning; WithdrawalAuthority opens a sovereign-quorum withdrawal; rebalance fires against healthier venues.
- **Rebalance divergence.** RebalanceEngine computes a rebalance that diverges from inputs; rebalance refused; operator quorum paged; reconciliation queue opened.
- **Exposure near cap.** Aggregate exposure hits 95% of the sovereign cap; KorePulse alert fires; governance review opens to decide cap lift or corridor compression.
- **Venue-side settlement failure.** Venue fails to confirm a movement; FinalitySentinel refuses to surface liquidity; reversal path engaged; Sentinel incident opened against the venue.

### 7.3 Observability Surface

- KorePulse signals: `xliq.provisioned`, `xliq.rebalanced`, `xliq.withdrawn`, `xliq.cap_breached`, `xliq.health_drifted`, `xliq.finalised`.
- Metrics: `provisioning_latency_ms`, `rebalance_deviation`, `venue_health_score`, `exposure_utilisation_pct`, `withdraw_quorum_rate`.
- Traces: request → exposure-check → venue-post → confirm → anchor.
- Dashboards: Venue Health, Exposure Ledger, Rebalance History, Withdrawal Register.
- Per-liquidity UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-movement envelope | KoreVault retention + KoreChain anchor |
| Per-rebalance derivation record | Reproducibility artefact |
| Per-withdrawal quorum envelope | Sovereign seal |
| Per-venue health snapshot | Signed telemetry envelope |

## 8. Deployment Footprint

The production footprint of ExchangeLiquidity is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — exchangeliquidity namespace |
| Namespace | exchangeliquidity-prod |
| Runtime | .NET 10 (`ExchangeLiquidity.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/exchangeliquidity:v1.0.0-g97b88b4f5596 |
| Replica topology | 6 provision / 4 rebalance / 4 withdraw / 4 health-monitor / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per venue |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

ExchangeLiquidity holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreTreasury | Source account funding |
| KoreExchange | Venue interface |
| KoreOracle | Mid / envelope feed |
| KoreID | Operator persona identity |
| LICK | Envelope sealer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| FX | Cross-currency leg |
| KoreOrchestrator | Workflow arm |
| Sentinel | Escalation on venue-side failure |
| OmniView | Venue posture badges |
| PaymentFinality | Movement crystallisation |
| KoreChain | Movement anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of ExchangeLiquidity. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Venue-Scoped Provisioning | A standing sovereign commitment of ExchangeLiquidity — liquidity sized per venue and per corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum-Signed Withdrawal | A standing sovereign commitment of ExchangeLiquidity — every withdrawal m-of-n signed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Envelope-Bounded Rebalance | A standing sovereign commitment of ExchangeLiquidity — rebalance confined to the sovereign envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Indexed Movements | A standing sovereign commitment of ExchangeLiquidity — every liquidity movement carries a uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Venue-Health Coupling | A standing sovereign commitment of ExchangeLiquidity — posture tied to venue-health telemetry. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Exposure Ceiling | A standing sovereign commitment of ExchangeLiquidity — aggregate exposure capped across venues. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Finality Before Surface | A standing sovereign commitment of ExchangeLiquidity — liquidity visible only after rail finality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Provision | A declared step in the canonical operational flow of ExchangeLiquidity. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Observe | A declared step in the canonical operational flow of ExchangeLiquidity. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Rebalance | A declared step in the canonical operational flow of ExchangeLiquidity. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Withdraw | A declared step in the canonical operational flow of ExchangeLiquidity. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of ExchangeLiquidity. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within ExchangeLiquidity. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreexchange | A versioned, signed, policy-bound interface with koreexchange. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koretreasury | A versioned, signed, policy-bound interface with koretreasury. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to fx | A versioned, signed, policy-bound interface with fx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by ExchangeLiquidity falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in ExchangeLiquidity is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

ExchangeLiquidity is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

ExchangeLiquidity operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by ExchangeLiquidity produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'exchangeliquidity' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by ExchangeLiquidity in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated venue-health telemetry

**Adversary intent.** An actor attempts the following against ExchangeLiquidity: fabricated venue-health telemetry. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every telemetry source is a signed service identity; unsigned ticks are refused by VenueHealthMonitor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.exchangeliquidity.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered provisioning leg in flight

**Adversary intent.** An actor attempts the following against ExchangeLiquidity: altered provisioning leg in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope hash is anchored on admission and re-verified at venue-side confirmation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.exchangeliquidity.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Venue denies a confirmed movement

**Adversary intent.** An actor attempts the following against ExchangeLiquidity: venue denies a confirmed movement. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every movement carries a UETR and a venue-side acknowledgement receipt anchored on KoreChain; repudiation cannot stand against the anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.exchangeliquidity.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing ExchangeLiquidity from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in ExchangeLiquidity. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to ExchangeLiquidity over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Provision.**

ExchangeLiquidity performs the `provision` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Observe.**

ExchangeLiquidity performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Rebalance.**

ExchangeLiquidity performs the `rebalance` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Withdraw.**

ExchangeLiquidity performs the `withdraw` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

ExchangeLiquidity performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for ExchangeLiquidity are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-XLIQ-01 | Exposure-cap breach attempt | Catastrophic | ExposureLedger hard-stop + refused-packet retention + Sentinel escalation; residual Low. |
| RR-XLIQ-02 | Venue health misreport | High | Signed telemetry + cross-source venue-health score + Sentinel escalation on divergence; residual Medium. |
| RR-XLIQ-03 | Non-reproducible rebalance | High | RebalanceEngine deterministic derivation + divergence refusal; residual Low. |
| RR-XLIQ-04 | Withdrawal quorum fatigue | Medium | Standing alternate-quorum policy + WithdrawalAuthority hold-and-page; residual Low. |
| RR-XLIQ-05 | Venue-side settlement failure | High | FinalitySentinel refuses surface + reversal path + Sentinel incident on venue; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Provisioning latency p95 | ≤ 4 s | request → venue-side confirmation |
| Rebalance envelope adherence | 100% | no rebalance outside envelope |
| Venue-health propagation | ≤ 2 s | health tick → posture update |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 7 — Liquidity risk
- MiFID II / MiFIR — Venue transparency and best execution
- Basel III LCR — Liquidity coverage
- ISO 27001 Annex A.13 — Communications security
- SOC 2 Type II — Venue-channel integrity and availability
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `ExchangeLiquidity.Module/Services/ExchangeLiquidityService.cs`
- KoreNet internal: `ExchangeLiquidity.Module/Protos/*`
- KoreNet internal: `KoreExchange.Module` — venue interface

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-107.*
