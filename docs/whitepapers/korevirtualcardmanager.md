# KoreVirtualCardManager — Sovereign virtual-card lifecycle manager with KoreID-bound issuance, tokenised PAN custody and spend-envelope governance

**Publication.** KN-WP-110 · Core Platform · Card Issuance
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreVirtualCardManager is the sovereign issuer of virtual-card
instruments inside the Kore Nation. Every card it mints is bound
to a KoreID persona or service identity at the moment of issuance
— there is no such thing as an un-bound virtual card in the
platform — and every PAN it custodians is held inside the
CardTokenVault, with all downstream surfaces (CardProcessor,
CardSettlementAdapter, merchant acquirers) trafficking in tokens
rather than raw PANs. The boundary between PAN and token is a
cryptographic boundary, not a policy boundary, and crossing it in
the wrong direction is a fail-closed event.

Every card carries a sovereign spend envelope — per-transaction,
per-day, per-month, per-merchant-category — that is evaluated at
authorisation time by the module and enforced before any card
network is contacted. The envelope is itself a LICK-sealed object
anchored on KoreChain, and a breach does not produce a decline on
the edge alone; it produces a KorePulse `card.envelope.breach`
signal, a Sentinel incident against the corridor, and an evidence
envelope written to the sovereign retention class.

KoreVirtualCardManager is paired with KoreID (persona binding),
CardTokenVault (PAN custody), KoreCardOrchestrator (network
routing), KoreCardGateway (acquirer interface), CardProcessor
(authorisation clearing) and Sentinel (escalation). It operates
under the Kore Society Sovereign DAO Cooperative's card-issuance
mandate, with the Sovereign Operator accountable for envelope
integrity, persona-binding discipline and token-boundary
enforcement.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreVirtualCardManager inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreVirtualCardManager operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreVirtualCardManager carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| KoreID-Bound Issuance | Every virtual card bound to a KoreID persona or service identity |
| Tokenised PAN Custody | PAN never leaves the CardTokenVault; all downstream surfaces see tokens |
| Spend Envelope | Per-card daily / monthly / merchant-category spend ceiling |
| Lifecycle Attestation | Issue / activate / suspend / reissue / retire anchored on KoreChain |
| Network-Agnostic | Visa / Mastercard / UPI / Discover acceptance from a single token mint |
| Fail-Closed Authorisation | Auth denied on any envelope breach, Sentinel freeze, or token drift |

## 3. Scope & Positioning

**KoreVirtualCardManager is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | KoreID-Bound Issuance, Tokenised PAN Custody, Spend Envelope, Lifecycle Attestation, Network-Agnostic, Fail-Closed Authorisation |
| Primary flow | Provision → Issue → Activate → Authorise → Retire |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, cardtokenvault, CorridorManagement, Sentinel |
| Downstream consumers (authoritative sinks) | korecardorchestrator, korecardgateway, cardprocessor, KoreLedger, PaymentFinality, KoreAudit |
| Regulatory classification | PCI DSS v4.0, EMVCo Payment Tokenisation, POPIA / GDPR Article 5 |

**KoreVirtualCardManager is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreVirtualCardManager is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CardProvisioner

**Role.** Persona-bound provisioning entrypoint

Admits an issuance request, binds the card-to-be to a KoreID persona or service identity, checks the issuance quota for the corridor and writes a provisioning envelope on KoreChain before a token is minted.

### 4.2 TokenMinter

**Role.** Token-vault interface

Mints a card token inside the CardTokenVault, never seeing the underlying PAN in memory outside the vault, and returns the token handle plus a hash commitment that downstream surfaces can reference.

### 4.3 EnvelopeAuthoriser

**Role.** Authorisation-time gate

Evaluates the card's sovereign spend envelope at every authorisation request — per-transaction, per-day, per-month, per-merchant-category — and refuses the authorisation before a card network is contacted if any bound is breached.

### 4.4 NetworkRouter

**Role.** Card-network dispatcher

Routes the authorisation to Visa, Mastercard, UPI or Discover via KoreCardOrchestrator, applies the per-network token translation and carries the UETR forward to the acquirer.

### 4.5 LifecycleConductor

**Role.** State-machine driver

Drives the card's lifecycle state machine — `PROVISIONED`, `ACTIVE`, `SUSPENDED`, `REISSUED`, `RETIRED` — with every transition signed, anchored and KoreID-attested by the operator making the change.

### 4.6 FreezeHandler

**Role.** Sentinel-freeze ingress

Accepts a Sentinel-originated freeze, transitions the card to `SUSPENDED` within the declared freeze SLO, and refuses all subsequent authorisations until the freeze is lifted by quorum.

### 4.7 SpendLedger

**Role.** Per-card evidence ledger

Maintains a per-card ledger of authorised, cleared and reversed amounts, hash-chained and anchored, so an envelope check at authorisation time is deterministic and replayable.

### 4.8 CustomerDisclosure

**Role.** KoreID-scoped statement surface

Publishes a KoreID-scoped statement surface (monthly, on-demand) with token identifiers only, preserving the PAN-vault boundary end-to-end.

### 4.9 NetworkReconciler

**Role.** Network-statement matcher

Matches inbound network statements to the SpendLedger, opens a break for any divergence, and flags corridor-level pattern drift to Sentinel.

### 4.10 SovereignAuditor

**Role.** Replayable lifecycle inspector

Exposes a non-mutative inspection surface that reconstructs any card's lifecycle from the envelope chain; output is itself hashable and anchorable for regulator review.

### 4.99 Operational Flow

The canonical operational flow of KoreVirtualCardManager is:

**Provision → Issue → Activate → Authorise → Retire**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreVirtualCardManager exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Issue a virtual card (gRPC)

```proto
rpc IssueCard(IssueCardRequest) returns (IssueCardReceipt);
rpc AuthoriseTransaction(AuthoriseRequest) returns (AuthoriseReceipt);

message IssueCardRequest {
  string persona_kid = 1;          // KoreID subject for the cardholder
  string corridor = 2;             // e.g. kn-zar-za | kn-usd-us | kn-eur-eu
  SpendEnvelope envelope = 3;      // per-tx / daily / monthly / mcc limits
  string service_binding = 4;      // optional service-identity binding
}

message IssueCardReceipt {
  string card_id = 1;
  string token_handle = 2;         // PAN never leaves CardTokenVault
  string envelope_hash = 3;
  google.protobuf.Timestamp issued_at = 4;
  string anchor_block = 5;
}

message AuthoriseRequest {
  string card_id = 1;
  string uetr = 2;                 // 36-char alphanumeric, no hyphens
  Money amount = 3;
  string merchant_category = 4;
  string acquirer_id = 5;
}

message AuthoriseReceipt {
  string decision = 1;             // APPROVED | DECLINED | ENVELOPE_BREACH
  string envelope_snapshot_hash = 2;
  string anchor_block = 3;
}
```

### 5.2 Quorum-signed spend-envelope raise (JSON)

```json
POST /v1/kvcm/envelope/raise
Authorization: Bearer <governance-quorum-token>

{
  "card_id": "card_01HT5R7JK9C8Y3D2X8Q6E9F7A4",
  "corridor": "kn-zar-za",
  "envelope_before": {
    "per_tx_zar": 50000,
    "daily_zar": 250000,
    "monthly_zar": 5000000
  },
  "envelope_after": {
    "per_tx_zar": 100000,
    "daily_zar": 500000,
    "monthly_zar": 10000000
  },
  "effective_from": "2026-04-21T12:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:kvcm_gov_a", "sig": "bls:0x9f3c7a2e"},
    {"signer_kid": "kid:kvcm_gov_b", "sig": "bls:0x4d8b12a6"},
    {"signer_kid": "kid:kvcm_gov_c", "sig": "bls:0x6e09f41b"}
  ]
}
```

### 5.3 Per-card lifecycle lookup (CLI)

```bash
korevirtualcardmanager search-uetr \
    --uetr a3f2c8b1d4e70a9c6b5d2e8f1c3a7b9d4e6f \
    --include-lifecycle \
    --include-envelope-snapshots \
    --report /var/evidence/kvcm/card-trace.json
```

## 6. Security & Compliance

Security in KoreVirtualCardManager is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered spend envelope | Envelopes are LICK-sealed and anchored on KoreChain; any diff between the live envelope and the anchored hash is a fail-closed event for every subsequent authorisation. |
| Information Disclosure | PAN leakage via logs or traces | PAN never crosses the CardTokenVault boundary; all surfaces receive tokens only; log / trace redaction is applied at the sink and attested. |
| Spoofing | Forged issuance-request originator | Issuance is bound to a KoreID persona or service identity with a live attestation; unsigned or unattested requests are refused before any provisioning occurs. |
| Elevation of Privilege | Unauthorised envelope raise | Envelope raises consume a quorum-signed governance envelope; a one-operator raise is structurally impossible. |
| Repudiation | Cardholder denies an authorisation | Per-authorisation evidence envelope carries the KoreID-bound authentication assertion (or service-identity attestation), anchored on KoreChain and retained under the sovereign retention class. |
| Denial of Service | Flood of authorisation requests | NetworkRouter rate-limits per card and per corridor; excess shifts onto durable stream storage; EnvelopeAuthoriser back-pressure refuses beyond posture limits. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on issuance, activation, suspension, reissuance and retirement envelopes
- AES-256-GCM wrapping of PAN inside the CardTokenVault (HSM-bound KEK)
- SHA-256 canonical hash on per-card SpendLedger records anchored on KoreChain
- TLS 1.3 mutual authentication on every card-network egress path
- BLS threshold signatures on envelope raises and issuance-quota updates

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| PCI DSS v4.0 | Payment-card industry data security |
| EMVCo Payment Tokenisation | Token provisioning and lifecycle |
| POPIA / GDPR Article 5 | Lawfulness and minimisation of processing |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| SOC 2 Type II | Operational controls on card issuance and custody |
| ISO 27001 Annex A.10 / A.13 | Cryptography and communications security |

### 6.4 Fail-Closed Posture

KoreVirtualCardManager is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreVirtualCardManager is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Issuance latency p99 | ≤ 900 ms | request to token mint |
| Authorisation decision p99 | ≤ 120 ms | auth request to decision |
| Envelope-breach hit-rate | 100% | every breach caught at the edge |
| Network reconciliation break MTTR p95 | ≤ 30 min | break open to close |
| Freeze SLO | ≤ 3 s | Sentinel freeze to card SUSPENDED |

### 7.2 Runbook Triggers

- **Envelope near breach.** Per-card envelope utilisation crosses the warning threshold; KorePulse signal published; cardholder notified via the disclosure surface; no authorisation impact until breach.
- **Token-vault degraded.** CardTokenVault latency / availability degraded; TokenMinter enters queued-issuance mode; Sentinel alert opens; existing authorisations unaffected.
- **Network reconciliation break.** NetworkReconciler surfaces a statement-vs-ledger diff; break workflow opens with the card-network liaison as owner; hold on reissuance for the card until closed.
- **Sentinel-originated freeze.** Sentinel publishes a freeze signal for the card; FreezeHandler transitions the card to SUSPENDED; cardholder notified; un-freeze requires quorum approval.
- **Network-routing degradation.** NetworkRouter observes elevated decline rates for a specific network; KoreCardOrchestrator re-routes admissible authorisations to the alternate network; liaison engaged.

### 7.3 Observability Surface

- KorePulse signals: `card.provisioned`, `card.issued`, `card.activated`, `card.authorised`, `card.declined`, `card.envelope.breach`, `card.frozen`, `card.retired`.
- Metrics: `issuance_latency_ms`, `auth_decision_ms`, `envelope_utilisation_pct`, `freeze_to_suspend_ms`, `network_break_count`, `token_boundary_violations` (must be 0).
- Traces: provision → mint → activate → authorise → settle → reconcile → retire.
- Dashboards: Virtual-Card Lifecycle, Envelope Utilisation, Network Decline Posture, Token-Boundary Integrity.
- Per-card token handle (never PAN) + KoreID subject + corridor in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-card provisioning envelope | KoreID-bound issuance anchor |
| Per-authorisation evidence envelope | Decision + envelope snapshot |
| Per-window network reconciliation pack | Ledger-vs-statement match |
| Per-transition lifecycle anchor | State-machine KoreChain anchor |

## 8. Deployment Footprint

The production footprint of KoreVirtualCardManager is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korevirtualcardmanager namespace |
| Namespace | korevirtualcardmanager-prod |
| Runtime | .NET 10 (`KoreVirtualCardManager.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/korevirtualcardmanager:v1.0.0-gc7e93e1873f9 |
| Replica topology | 6 provisioner / 8 authoriser / 4 lifecycle / 4 reconciler / 2 auditor |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-bound pods for TokenMinter |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreVirtualCardManager holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Cardholder / service-identity binding |
| KoreVault | HSM-bound key custody for TokenMinter |
| cardtokenvault | PAN custody boundary |
| CorridorManagement | Corridor quota + persona scope |
| Sentinel | Freeze signal ingress |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| korecardorchestrator | Card-network routing |
| korecardgateway | Acquirer-side gateway |
| cardprocessor | Authorisation clearing |
| KoreLedger | Per-card spend posting |
| PaymentFinality | Authorisation finality crystallisation |
| KoreAudit | Evidence retention |
| KoreChain | Lifecycle + envelope anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreVirtualCardManager. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| KoreID-Bound Issuance | A standing sovereign commitment of KoreVirtualCardManager — every virtual card bound to a koreid persona or service identity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tokenised PAN Custody | A standing sovereign commitment of KoreVirtualCardManager — pan never leaves the cardtokenvault; all downstream surfaces see tokens. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Spend Envelope | A standing sovereign commitment of KoreVirtualCardManager — per-card daily / monthly / merchant-category spend ceiling. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Lifecycle Attestation | A standing sovereign commitment of KoreVirtualCardManager — issue / activate / suspend / reissue / retire anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Network-Agnostic | A standing sovereign commitment of KoreVirtualCardManager — visa / mastercard / upi / discover acceptance from a single token mint. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Authorisation | A standing sovereign commitment of KoreVirtualCardManager — auth denied on any envelope breach, sentinel freeze, or token drift. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Provision | A declared step in the canonical operational flow of KoreVirtualCardManager. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Issue | A declared step in the canonical operational flow of KoreVirtualCardManager. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Activate | A declared step in the canonical operational flow of KoreVirtualCardManager. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of KoreVirtualCardManager. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Retire | A declared step in the canonical operational flow of KoreVirtualCardManager. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreVirtualCardManager. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to cardtokenvault | A versioned, signed, policy-bound interface with cardtokenvault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korecardorchestrator | A versioned, signed, policy-bound interface with korecardorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreVirtualCardManager falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreVirtualCardManager is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreVirtualCardManager is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreVirtualCardManager operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreVirtualCardManager produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korevirtualcardmanager' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreVirtualCardManager in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered spend envelope

**Adversary intent.** An actor attempts the following against KoreVirtualCardManager: altered spend envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelopes are LICK-sealed and anchored on KoreChain; any diff between the live envelope and the anchored hash is a fail-closed event for every subsequent authorisation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevirtualcardmanager.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: PAN leakage via logs or traces

**Adversary intent.** An actor attempts the following against KoreVirtualCardManager: pan leakage via logs or traces. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** PAN never crosses the CardTokenVault boundary; all surfaces receive tokens only; log / trace redaction is applied at the sink and attested.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevirtualcardmanager.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Forged issuance-request originator

**Adversary intent.** An actor attempts the following against KoreVirtualCardManager: forged issuance-request originator. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Issuance is bound to a KoreID persona or service identity with a live attestation; unsigned or unattested requests are refused before any provisioning occurs.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevirtualcardmanager.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreVirtualCardManager from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreVirtualCardManager. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreVirtualCardManager over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Provision.**

KoreVirtualCardManager performs the `provision` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Issue.**

KoreVirtualCardManager performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Activate.**

KoreVirtualCardManager performs the `activate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Authorise.**

KoreVirtualCardManager performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Retire.**

KoreVirtualCardManager performs the `retire` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreVirtualCardManager are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KVC-01 | PAN boundary violation via misconfigured surface | Catastrophic | Schema-enforced token-only contract + gateway redaction + boundary-integrity metric must be 0; residual Low. |
| RR-KVC-02 | Envelope raise by a single operator | High | Quorum-signed governance envelope on every raise; single-operator path structurally absent; residual Low. |
| RR-KVC-03 | Network-side dispute without matching evidence | High | Per-authorisation evidence envelope + KoreID attestation + KoreChain anchor; residual Low. |
| RR-KVC-04 | Delayed Sentinel-originated freeze propagation | Medium | Freeze SLO monitored; propagation path redundant; residual Low. |
| RR-KVC-05 | Issuance-quota misconfiguration for a new corridor | Medium | CorridorManagement quorum-signed quota + admission gate; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Issuance latency p99 | ≤ 900 ms | request to token mint |
| Authorisation decision p99 | ≤ 120 ms | auth request to decision |
| Envelope-breach hit-rate | 100% | every breach caught at the edge |
| Token leak incidents | 0 | PAN never crosses the vault boundary |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- PCI DSS v4.0 — Payment-card industry data security standard
- EMVCo Payment Tokenisation Specification
- POPIA / GDPR Article 5 — Principles relating to processing of personal data
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Card issuance and custody controls
- ISO 27001 Annex A.10 / A.13 — Cryptography and communications security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 140-3 Level 3 — HSM requirements for CardTokenVault
- KoreNet internal: `KoreVirtualCardManager.Module/Services/VirtualCardService.cs`
- KoreNet internal: `CardTokenVault.Module` — PAN custody boundary

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-110.*
