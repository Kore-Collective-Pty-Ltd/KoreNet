# LiquidityCard — Liquidity-backed card issuance, funding and pool integration with sovereign spending controls

**Publication.** KN-WP-108 · Core Platform · Card Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

LiquidityCard is the Kore Nation's liquidity-backed card primitive. It
is the single module authorised to issue a card that draws value from a
sovereign liquidity pool, to fund or auto-fund that card against the
pool posture, to authorise a card-present or card-not-present
transaction under a LICK-signed authorisation envelope, and to retire
the card under a sovereign close path. Every card is bound to a KoreID
cardholder, to a registered liquidity pool, to a corridor envelope, and
to a spending-controls record that names the per-MCC, per-country,
per-day and per-month envelopes that gate every authorisation. A card
without all of these envelopes is not admitted for issuance.

Auto-fund discipline is central to the module. A card in auto-fund
mode draws liquidity from its backing pool only when the pool posture
admits the draw; the posture is composed from the pool's available
liquidity, the pool's quota envelope, the cardholder's cumulative
utilisation and the corridor posture at the moment of draw. An
auto-fund draw that fails any posture gate is refused at the pool
boundary; the cardholder is notified, the auto-fund is retried against
the next posture cycle, and the failure is surfaced to OmniView so the
operator quorum can reason about pool health.

LiquidityCard is paired with the KoreCard Stack (orchestrator / gateway
/ processor), KoreVault (key custody), KoreID (cardholder identity),
KoreLedger (posting), ExchangeLiquidity (pool-side coupling), Sentinel
(incident escalation), OmniView (card lifecycle badges) and Payment
Finality (authorisation crystallisation). It operates under the Kore
Society Sovereign DAO Cooperative's card-primitive mandate, with the
Sovereign Operator accountable for issuance integrity, authorisation
discipline and spending-envelope fidelity.

Suspend and close are sovereign authorities, not routine operations.
A suspend action halts all draws against the card and holds the pool
backing until the suspend is explicitly lifted; a close action retires
the card, unwinds any open authorisations, flushes the pool backing and
anchors the closure envelope on KoreChain. Both actions carry a reason
record and a quorum-signed envelope; a suspend or close without a
reason record is not admitted.

This white paper defines, in sovereign institutional terms, the constitutional role of LiquidityCard inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *LiquidityCard operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

LiquidityCard carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Liquidity-Pool Backing | Every card linked to a sovereign liquidity pool |
| Authorisation Envelope | Spending scoped to a LICK-signed envelope |
| Auto-Fund Discipline | Auto-fund gated by pool posture and quota |
| Cardholder KoreID Bind | Every card bound to a KoreID cardholder |
| Suspend / Close Authority | Sovereign suspend / close authority with reason |
| Withdraw Attestation | Every withdraw carries a signed ledger attestation |
| Per-MCC Controls | Spending ring-fenced per merchant category code |

## 3. Scope & Positioning

**LiquidityCard is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Liquidity-Pool Backing, Authorisation Envelope, Auto-Fund Discipline, Cardholder KoreID Bind, Suspend / Close Authority, Withdraw Attestation, Per-MCC Controls |
| Primary flow | Issue → Fund → Authorise → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreCard Stack, KoreVault, KoreID, ExchangeLiquidity, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, Sentinel, OmniView, PaymentFinality, RegulatoryGateway |
| Regulatory classification | PCI DSS v4.0, FATF R.16, SARB Directive NPS 3 |

**LiquidityCard is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

LiquidityCard is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 LiquidityCardService

**Role.** Authoritative card orchestrator.

Admits issuance / funding / authorisation / close operations. Lives in `LiquidityCard.Module/Services/LiquidityCardService.cs`.

### 4.2 CardIssuanceEngine

**Role.** Card-creation gate.

Composes the card envelope (cardholder KoreID, backing pool, corridor, spending controls) and refuses issuance on any missing envelope component.

### 4.3 FundingAuthority

**Role.** Manual and auto-fund composer.

Admits fund / auto-fund requests against the backing pool posture; refuses over-envelope draws; composes each draw as a UETR-indexed movement.

### 4.4 AuthorisationEngine

**Role.** Spend decision engine.

Decides on card authorisations against the spending-controls record, the corridor posture, the MCC ring-fence and the cardholder utilisation envelope.

### 4.5 PoolLinker

**Role.** Liquidity-pool bridge.

Links and unlinks cards to ExchangeLiquidity-managed pools; verifies pool posture at link time and at every auto-fund cycle.

### 4.6 SpendingControlsService

**Role.** Per-card ring-fencing.

Maintains spending-controls records per card (MCC, country, per-day, per-month, per-txn) and enforces them at authorisation.

### 4.7 SuspendCloseAuthority

**Role.** Sovereign suspend / close surface.

Admits suspend / close operations only under a reason record and a quorum-signed envelope; unwinds open authorisations; flushes pool backing on close.

### 4.8 WithdrawalEngine

**Role.** Cardholder withdrawal composer.

Composes withdrawals from the card back to the source account under a signed envelope; refuses withdrawals that would breach the cardholder utilisation envelope.

### 4.9 LiquidityCardGrpcService

**Role.** External gRPC surface.

Publishes the canonical card interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.10 LiquidityCardAuthSearchService

**Role.** UETR-indexed authorisation lookup.

Exposes UETR-indexed search across historical authorisations for OmniView, Regulatory Gateway and the cardholder-facing surface.

### 4.99 Operational Flow

The canonical operational flow of LiquidityCard is:

**Issue → Fund → Authorise → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

LiquidityCard exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Issue a card (gRPC)

```proto
rpc IssueCard(IssuanceRequest) returns (IssuanceReceipt);

message IssuanceRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string cardholder_kid = 2;
  string backing_pool_id = 3;
  string corridor = 4;             // kn-usd-us | kn-eur-eu | kn-zar-za | kn-gbp-uk | kn-sgd-sg | kn-jpy-jp
  SpendingControls controls = 5;
  string issuer_kid = 6;
}

message IssuanceReceipt {
  string uetr = 1;
  string card_id = 2;
  CardState state = 3;             // ISSUED | ACTIVE | SUSPENDED | CLOSED
  string anchor_block = 4;
}
```

### 5.2 Authorise a transaction (JSON)

```json
POST /v1/liquiditycard/authorise
Authorization: Bearer <card-scheme-token>

{
  "card_id": "lc_2026q2_6d0e4a3b8c71",
  "auth_id": "la_2026-04-19T14-03-19Z",
  "amount": {"currency": "USD", "value": 3425},
  "merchant_mcc": "5411",
  "merchant_country": "US",
  "envelope_hash": "0x7b2a9c8f4e1d3b5a6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b"
}
```

### 5.3 Suspend a card (CLI)

```bash
liquiditycard suspend \
    --card lc_2026q2_6d0e4a3b8c71 \
    --reason 'cardholder-requested precautionary suspend 2026-04-19' \
    --lick-signer kid:card_ops_a \
    --report /var/evidence/liquiditycard/suspend.json
```

## 6. Security & Compliance

Security in LiquidityCard is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated cardholder identity | Every card is bound to a KoreID cardholder; unbound issuance requests are refused by CardIssuanceEngine. |
| Tampering | Altered authorisation envelope in flight | Envelope hash is LICK-signed and re-verified at the authorisation gateway. |
| Repudiation | Cardholder denies an authorisation | Every authorisation carries a UETR and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor. |
| Information Disclosure | Leak of spending-controls record | Spending-controls are scoped per cardholder lens; cross-lens reads denied by ULL entitlement. |
| Denial of Service | Authorisation flood | Authorisation admission rate-limited per card and per MCC; excess shed before envelope decision. |
| Elevation of Privilege | Attempt to draw beyond pool posture | FundingAuthority fail-closed on posture gap; refused-packet retained and surfaced to Sentinel. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on issuance / funding / authorisation / close
- PCI-DSS-aligned key custody under KoreVault
- SHA-256 canonical hash on every authorisation anchored on KoreChain
- TLS 1.3 mutual authentication on every card-stack channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| PCI DSS v4.0 | Cardholder-data environment |
| FATF R.16 | Wire-transfer transparency on cross-border card legs |
| SARB Directive NPS 3 | Card-payment scheme conduct |
| ISO 27001 Annex A.9 / A.13 | Access control and communications |
| SOC 2 Type II | Control objectives for payment surfaces |

### 6.4 Fail-Closed Posture

LiquidityCard is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

LiquidityCard is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Authorisation decision p99 | ≤ 250 ms | auth request → decision |
| Auto-fund success | ≥ 99.9% | auto-fund against pool posture |
| Spending-envelope breach-rate | 0 | no spending outside envelope |
| Pool-posture propagation | ≤ 2 s | pool tick → card posture |
| Suspend/close propagation | ≤ 5 s | operator action → network propagation |

### 7.2 Runbook Triggers

- **Auto-fund pool dry.** Backing pool drops below auto-fund floor; auto-fund refused; cardholder notified; retry scheduled against the next posture cycle; governance review opened.
- **Spending-envelope breach attempt.** Card transaction exceeds envelope; authorisation refused; cardholder notified; Sentinel pattern-check engaged for repeat attempts.
- **Suspend request.** Operator issues suspend with reason; SuspendCloseAuthority quiesces the card; KorePulse alert fires; Sentinel concurrence recorded.
- **Close request.** Operator issues close with reason; SuspendCloseAuthority unwinds open authorisations, flushes pool backing, anchors closure envelope; cardholder notified.

### 7.3 Observability Surface

- KorePulse signals: `lcard.issued`, `lcard.funded`, `lcard.authorised`, `lcard.declined`, `lcard.suspended`, `lcard.closed`.
- Metrics: `auth_decision_latency_ms`, `auto_fund_success_rate`, `envelope_breach_count`, `pool_posture_propagation_ms`, `close_latency_ms`.
- Traces: issue → fund → authorise → post → anchor → close.
- Dashboards: Card Lifecycle, Pool Health, Envelope Utilisation, Suspend/Close Register.
- Per-card UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-issuance envelope | KoreVault retention + KoreChain anchor |
| Per-authorisation envelope | LICK-sealed artefact |
| Per-suspend/close envelope | Sovereign reason record |
| Per-auto-fund cycle snapshot | Pool-posture anchored tick |

## 8. Deployment Footprint

The production footprint of LiquidityCard is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — liquiditycard namespace |
| Namespace | liquiditycard-prod |
| Runtime | .NET 10 (`LiquidityCard.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/liquiditycard:v1.0.0-g13634a3f5e28 |
| Replica topology | 4 issue / 6 fund / 12 authorise / 2 suspend-close / 2 withdraw / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per authorise replica; HPA on authorisation depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

LiquidityCard holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreCard Stack | Orchestrator / gateway / processor |
| KoreVault | Key custody + PAN vaulting |
| KoreID | Cardholder persona identity |
| ExchangeLiquidity | Pool-side coupling |
| LICK | Envelope sealer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Authorisation posting |
| KoreChain | Lifecycle anchor |
| Sentinel | Fraud + incident escalation |
| OmniView | Card lifecycle badges |
| PaymentFinality | Authorisation crystallisation |
| RegulatoryGateway | PCI / card-scheme disclosure lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of LiquidityCard. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Liquidity-Pool Backing | A standing sovereign commitment of LiquidityCard — every card linked to a sovereign liquidity pool. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Authorisation Envelope | A standing sovereign commitment of LiquidityCard — spending scoped to a lick-signed envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Auto-Fund Discipline | A standing sovereign commitment of LiquidityCard — auto-fund gated by pool posture and quota. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cardholder KoreID Bind | A standing sovereign commitment of LiquidityCard — every card bound to a koreid cardholder. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Suspend / Close Authority | A standing sovereign commitment of LiquidityCard — sovereign suspend / close authority with reason. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Withdraw Attestation | A standing sovereign commitment of LiquidityCard — every withdraw carries a signed ledger attestation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Per-MCC Controls | A standing sovereign commitment of LiquidityCard — spending ring-fenced per merchant category code. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Issue | A declared step in the canonical operational flow of LiquidityCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Fund | A declared step in the canonical operational flow of LiquidityCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of LiquidityCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of LiquidityCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of LiquidityCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within LiquidityCard. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korecard-stack | A versioned, signed, policy-bound interface with korecard-stack. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by LiquidityCard falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in LiquidityCard is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

LiquidityCard is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

LiquidityCard operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by LiquidityCard produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'liquiditycard' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by LiquidityCard in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated cardholder identity

**Adversary intent.** An actor attempts the following against LiquidityCard: fabricated cardholder identity. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every card is bound to a KoreID cardholder; unbound issuance requests are refused by CardIssuanceEngine.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.liquiditycard.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered authorisation envelope in flight

**Adversary intent.** An actor attempts the following against LiquidityCard: altered authorisation envelope in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope hash is LICK-signed and re-verified at the authorisation gateway.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.liquiditycard.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Cardholder denies an authorisation

**Adversary intent.** An actor attempts the following against LiquidityCard: cardholder denies an authorisation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every authorisation carries a UETR and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.liquiditycard.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing LiquidityCard from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in LiquidityCard. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to LiquidityCard over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Issue.**

LiquidityCard performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Fund.**

LiquidityCard performs the `fund` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Authorise.**

LiquidityCard performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

LiquidityCard performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

LiquidityCard performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for LiquidityCard are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-LCARD-01 | Unbacked authorisation | Catastrophic | FundingAuthority posture gate + refusal packet + Sentinel escalation; residual Low. |
| RR-LCARD-02 | Envelope-breach attempt | High | SpendingControlsService hard-stop + cardholder notification + Sentinel pattern check; residual Low. |
| RR-LCARD-03 | Auto-fund dry pool | Medium | Retry schedule + governance review + alternate-pool link path; residual Low. |
| RR-LCARD-04 | Unauthorised suspend / close | High | Quorum policy + reason record + KoreChain anchor + cardholder notification; residual Low. |
| RR-LCARD-05 | PAN-environment drift | Catastrophic | PCI-DSS-scoped KoreVault custody + periodic attestation + regulator disclosure on any drift; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Authorisation decision p99 | ≤ 250 ms | auth request → decision |
| Auto-fund success | ≥ 99.9% | auto-fund against pool posture |
| Spending-envelope breach-rate | 0 | no spending outside envelope |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- PCI DSS v4.0 — Cardholder-data environment
- FATF R.16 — Wire-transfer transparency on cross-border card legs
- SARB Directive NPS 3 — Card-payment scheme conduct
- ISO 27001 Annex A.9 / A.13 — Access control and communications
- SOC 2 Type II — Control objectives for payment surfaces
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `LiquidityCard.Module/Services/LiquidityCardService.cs`
- KoreNet internal: `LiquidityCard.Module/Protos/*`
- KoreNet internal: `KoreCardOrchestrator.Module` (parent card stack)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-108.*
