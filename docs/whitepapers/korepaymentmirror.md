# KorePaymentMirror — Sovereign payment-mirror router with tranche custody, sweep disciplines and cross-venue reconciliation

**Publication.** KN-WP-078 · Core Platform · Payment Routing
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KorePaymentMirror is the sovereign payment-mirror router of the
Kore Nation. It is the single module authorised to mirror an
outbound payment tranche on KoreLedger before the rail leg
leaves the platform, and the single module authorised to release
a custodied tranche into its chosen downstream venue. No rail,
no treasury, no orchestrator is permitted to dispatch a tranche
whose mirror envelope has not been sealed on KoreChain — the
mirror is the sovereign fact of record and the rail leg is a
derived event against it.

Routing is posture-aware. KorePaymentMirror maintains a live
posture map across Citibank Infinity Credit, OVEX, the crypto-
host venue fleet and the FlashLoan primitive; it selects the
ordering of legs against the corridor's sovereign policy, the
tranche's retention class and the counterparty's entitlement
lens. Each envelope is signed by the KmaSigningHandler against
the tranche's KmaResolverClient identity, so any downstream
consumer that cannot resolve the envelope against the KMA plane
fails closed. Tranches held in escrow are drained by
BenjiipProceedsSweeper only after the release envelope has been
countersigned by the sovereign operator quorum.

KorePaymentMirror is paired with KoreLedger (posting),
KoreOrchestrator (leg choreography), FlashLoan (intra-block
liquidity for short tranches), CryptoHostService (evidence
retention on .cef / .fin / .dll companions), Sentinel (posture
gating), KoreVault (key custody), KoreChain (triple anchor) and
RailSync (UV plane across the downstream rails). It operates
under the Kore Society Sovereign DAO Cooperative's payment-
mirror mandate, with the Sovereign Operator accountable for
mirror integrity, tranche custody discipline and venue-routing
fairness.

This white paper defines, in sovereign institutional terms, the constitutional role of KorePaymentMirror inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KorePaymentMirror operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KorePaymentMirror carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Mirror-First Posting | Every outbound payment mirrored on KoreLedger before the rail leg |
| Tranche Custody | Payment tranches escrow-custodied through the tranche repository until release |
| Multi-Venue Routing | Routes through Citibank Infinity, crypto-host venues, FlashLoan and OVEX with posture-aware ordering |
| KMA-Signed Envelopes | Every envelope carries a KmaSigningHandler seal bound to the KmaResolverClient identity |
| Sweep Discipline | BenjiipProceedsSweeper drains completed tranches into nominated sovereign accounts |
| Chain-Anchored | Each mirror posting anchored through KorePaymentMirrorChainClient on KoreChain + BTC + ETH |

## 3. Scope & Positioning

**KorePaymentMirror is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Mirror-First Posting, Tranche Custody, Multi-Venue Routing, KMA-Signed Envelopes, Sweep Discipline, Chain-Anchored |
| Primary flow | Mirror → Custody → Route → Release → Sweep |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOrchestrator, Sentinel, FlashLoan, CryptoHostService |
| Downstream consumers (authoritative sinks) | KoreLedger, RailSync, KoreChain, PaymentFinality, RegulatoryGateway |
| Regulatory classification | FATF R.10, R.16, POPIA / GDPR Art. 5 / Art. 6(1)(c), CPMI-IOSCO PFMI Principle 8 |

**KorePaymentMirror is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KorePaymentMirror is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 MirrorAdmissionGate

**Role.** Tranche admission + schema validation.

Admits outbound tranches against the corridor schema and the sovereign mirror policy; refuses envelopes whose KMA resolution is silent.

### 4.2 TrancheRepository

**Role.** Per-tranche custody ledger.

Holds every admitted tranche against an in-memory + durable custody pair (InMemoryTrancheRepository + KoreVault-backed shadow) so releases are deterministic.

### 4.3 KmaResolverClient

**Role.** KMA identity resolution.

Resolves every counterparty KoreID against the KMA plane and fails closed on any resolution gap.

### 4.4 KmaSigningHandler

**Role.** Tranche envelope signer.

Seals every mirror envelope with a KMA-bound signature and a LICK HMAC-SHA256 outer wrap.

### 4.5 CitibankInfinityCreditClient

**Role.** Institutional credit venue adapter.

Dispatches USD and multi-currency tranches through the Citibank Infinity Credit rail under the sovereign nostro posture.

### 4.6 CryptoHostVenueRouter

**Role.** Crypto-host venue arbiter.

Selects between authorised crypto-host venues using live posture, spread and corridor preference.

### 4.7 FlashLoanClient

**Role.** Intra-block liquidity bridge.

Borrows a single-block tranche from FlashLoan when a mirror leg needs intra-block bridge liquidity.

### 4.8 BenjiipProceedsSweeper

**Role.** Sovereign sweep executor.

Drains matured tranches into the nominated sovereign account after quorum release and reconciles the sweep against the tranche ledger.

### 4.9 KorePaymentMirrorChainClient

**Role.** KoreChain anchor dispatcher.

Anchors every mirror, release and sweep envelope on KoreChain within the declared anchor window under triple-anchor discipline.

### 4.10 KorePaymentMirrorService

**Role.** Module façade.

Exposes the REST + gRPC surfaces, coordinates the subsystems above and publishes KorePulse signals on every state transition.

### 4.99 Operational Flow

The canonical operational flow of KorePaymentMirror is:

**Mirror → Custody → Route → Release → Sweep**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KorePaymentMirror exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Primary mirror tranche RPC (gRPC)

```proto
rpc SubmitMirrorTranche(MirrorTrancheRequest) returns (MirrorTrancheReceipt);

message MirrorTrancheRequest {
  string uetr = 1;                  // 36-char alphanumeric, RFC 9562 UUIDv4 derivative
  string corridor = 2;              // e.g. kn-usd-us
  string counterparty_kid = 3;      // KoreID of the counterparty
  Money amount = 4;                 // e.g. 1000000.00 USD
  string evidence_ref = 5;          // KoreVault-retained evidence handle
  string operator_kid = 6;          // KoreID of the admitting operator
}

message MirrorTrancheReceipt {
  string uetr = 1;
  string state = 2;                 // ADMITTED | CUSTODIED | ROUTED | RELEASED | SWEPT
  string anchor_block = 3;          // KoreChain anchor reference
  google.protobuf.Timestamp terminal_at = 4;
}
```

### 5.2 Evidence envelope (JSON)

```json
POST /v1/korepaymentmirror/envelope
Authorization: Bearer <koreid-operator-token>
Content-Type: application/json

{
  "uetr": "ffc1f279323fc62bc29a8e639b3310e2e006",
  "counterparty_kid": "kid:us_citi_infinity_corp_1",
  "corridor": "kn-usd-us",
  "amount": "1000000.00 USD",
  "evidence_class": "SOURCE_OF_FUNDS+BENEFICIARY_ATTESTATION",
  "vault_handle": "kv://korevault/korepaymentmirror/2026q2/ffc1f279323f",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y",
  "lick_envelope_hash": "sha256:6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f"
}
```

### 5.3 UETR search (CLI)

```bash
kpmirror search-uetr \
    --uetr ffc1f279323fc62bc29a8e639b3310e2e006 \
    --include-evidence \
    --include-anchors \
    --report /var/evidence/korepaymentmirror/search-ffc1f279323f.json
```

## 6. Security & Compliance

Security in KorePaymentMirror is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated counterparty identity on a mirror tranche admission | Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the payment-mirror surface. |
| Tampering | Altered mirror tranche envelope after admission | Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor. |
| Repudiation | Counterparty denies an executed mirror tranche | Every mirror tranche carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of mirror tranche evidence to an unentitled lens | Evidence is sealed by LICK HMAC-SHA256, scoped by KoreID entitlement lens and retained inside KoreVault; cross-lens reads are denied by scope enforcement. |
| Denial of Service | Flood of mirror tranche admissions | KorePaymentMirror is auto-scaled by KEDA on request depth and the corridor rate limiter holds admissions over the per-participant per-second ceiling. |
| Elevation of Privilege | Attempt to route mirror tranches outside a registered corridor | Corridor set is quorum-provisioned through CorridorManagement; out-of-corridor admissions fail pre-flight and are escalated through Sentinel. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every mirror tranche envelope
- KoreID-bound operator and counterparty signatures on every mirror tranche
- SHA-256 canonical hash on every mirror tranche anchored on KoreChain + BTC + ETH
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

KorePaymentMirror is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KorePaymentMirror is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| KorePaymentMirror admission p95 | ≤ 500 ms | intake → admitted envelope |
| KorePaymentMirror finality p99 | ≤ 2 s | admitted → attested |
| Rollback correctness | 100% | partial-fail mirror tranches fully unwound |
| KorePulse signal coverage | 100% | every state transition emits a signal |
| UETR search p95 | ≤ 180 ms | any-mirror tranche lookup across module history |

### 7.2 Runbook Triggers

- **Sentinel hold.** Sentinel returns a hold posture for the corridor; open mirror tranches are paused; counterparty notified; hold is cleared only by governance quorum decision and the held mirror tranches are resumed against the next admission window.
- **Anchor backlog.** KoreChain anchor window falls behind the declared cadence; `mirror.tranche.anchor.backlog` KorePulse alert fires; ChainAnchorRelay is scaled; admissions are held when the backlog crosses the sovereign ceiling.
- **Partial-fail.** A mirror tranche fails to reach KorePaymentMirror's terminal state; deterministic rollback is triggered from the admission record; the originator is notified; Sentinel opens an incident and RegulatoryGateway composes the disclosure if required.
- **Corridor posture change.** CorridorManagement publishes a posture change; the admission gate is re-parameterised against the new envelope and KorePulse emits `mirror.tranche.corridor.posture.change` for OmniView and regulator lenses.

### 7.3 Observability Surface

- KorePulse signals: `mirror.tranche.admitted`, `mirror.tranche.progressed`, `mirror.tranche.terminal`, `mirror.tranche.rolled_back`, `mirror.tranche.anchored`.
- Metrics: `admission_latency_ms`, `terminal_latency_ms`, `rollback_count`, `anchor_backlog`, `uetr_search_latency_ms`.
- Traces: admit → validate → progress → terminal → anchor for every mirror tranche.
- Dashboards: KorePaymentMirror Admission Funnel, Corridor Posture, Anchor Backlog, UETR Search Health.
- Structured logs: UETR, counterparty KoreID, corridor, admission hash and terminal hash on every log line.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-mirror tranche admission envelope | Immutable admission record sealed on KoreVault |
| Per-mirror tranche signed evidence chain | LICK HMAC-SHA256 sealed evidence pack |
| Per-mirror tranche terminal hash | KoreChain + BTC + ETH triple anchor |
| Per-corridor posture envelope | Sentinel posture record retained on KoreAudit |

## 8. Deployment Footprint

The production footprint of KorePaymentMirror is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — KorePaymentMirror namespace |
| Namespace | korepaymentmirror-prod |
| Runtime | .NET 10 (`KorePaymentMirror.Module.csproj`) + gRPC + REST |
| Container image | kmsacr.azurecr.io/korepaymentmirror:v1.0.0-ge9047f8358fe |
| Replica topology | 4 admission / 4 validator / 4 executor / 2 uetr-search / 2 anchor |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica (executor replicas scaled to 4 vCPU / 8Gi under surge posture) |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KorePaymentMirror holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty + operator identity |
| KoreVault | Tranche custody + key material |
| KoreOrchestrator | Leg choreography |
| Sentinel | Posture + incident gating |
| FlashLoan | Intra-block bridge liquidity |
| CryptoHostService | Evidence companion retention |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Mirror posting |
| RailSync | UV plane handover |
| KoreChain | Mirror + release anchor |
| PaymentFinality | Crystallisation coupling |
| RegulatoryGateway | Tranche disclosure lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KorePaymentMirror. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Mirror-First Posting | A standing sovereign commitment of KorePaymentMirror — every outbound payment mirrored on koreledger before the rail leg. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tranche Custody | A standing sovereign commitment of KorePaymentMirror — payment tranches escrow-custodied through the tranche repository until release. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Multi-Venue Routing | A standing sovereign commitment of KorePaymentMirror — routes through citibank infinity, crypto-host venues, flashloan and ovex with posture-aware ordering. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KMA-Signed Envelopes | A standing sovereign commitment of KorePaymentMirror — every envelope carries a kmasigninghandler seal bound to the kmaresolverclient identity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sweep Discipline | A standing sovereign commitment of KorePaymentMirror — benjiipproceedssweeper drains completed tranches into nominated sovereign accounts. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Chain-Anchored | A standing sovereign commitment of KorePaymentMirror — each mirror posting anchored through korepaymentmirrorchainclient on korechain + btc + eth. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Mirror | A declared step in the canonical operational flow of KorePaymentMirror. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Custody | A declared step in the canonical operational flow of KorePaymentMirror. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of KorePaymentMirror. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KorePaymentMirror. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sweep | A declared step in the canonical operational flow of KorePaymentMirror. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KorePaymentMirror. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to flashloan | A versioned, signed, policy-bound interface with flashloan. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to cryptohostservice | A versioned, signed, policy-bound interface with cryptohostservice. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KorePaymentMirror falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KorePaymentMirror is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KorePaymentMirror is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KorePaymentMirror operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KorePaymentMirror produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korepaymentmirror' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KorePaymentMirror in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated counterparty identity on a mirror tranche admission

**Adversary intent.** An actor attempts the following against KorePaymentMirror: fabricated counterparty identity on a mirror tranche admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the payment-mirror surface.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepaymentmirror.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered mirror tranche envelope after admission

**Adversary intent.** An actor attempts the following against KorePaymentMirror: altered mirror tranche envelope after admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepaymentmirror.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an executed mirror tranche

**Adversary intent.** An actor attempts the following against KorePaymentMirror: counterparty denies an executed mirror tranche. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every mirror tranche carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepaymentmirror.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KorePaymentMirror from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KorePaymentMirror. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KorePaymentMirror over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Mirror.**

KorePaymentMirror performs the `mirror` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Custody.**

KorePaymentMirror performs the `custody` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Route.**

KorePaymentMirror performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

KorePaymentMirror performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Sweep.**

KorePaymentMirror performs the `sweep` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KorePaymentMirror are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KPM-01 | Counterparty sanctions breach on a mirror tranche admission | Catastrophic | KoreID identity + Sentinel screening + RegulatoryGateway disclosure path; residual Low. |
| RR-KPM-02 | Evidence fabrication on a mirror tranche | High | KoreVault-backed evidence + attestor KoreID bind + deterministic audit replay; residual Low. |
| RR-KPM-03 | Anchor backlog against the declared cadence | High | ChainAnchorRelay auto-scales under KorePulse alert; admissions are held when the backlog crosses the sovereign ceiling; residual Low. |
| RR-KPM-04 | Partial-fail of a mirror tranche without clean rollback | High | KorePaymentMirror uses the admission record + per-member release receipts to drive deterministic rollback; replay test is part of the sovereign CI gate; residual Low. |
| RR-KPM-05 | Operator-identity compromise inside the mirror tranches surface | High | KoreID HSM-rooted certificates + scoped entitlement + Sentinel behavioural-anomaly monitor; compromise quenches the operator's admission ability within one minute; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Mirror latency p95 | ≤ 750 ms | mirror intake → posted envelope |
| Tranche release accuracy | 100% | release matches custody ledger |
| Sweep completion p99 | ≤ 180 s | release-confirm → sweep-complete |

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
- KoreNet internal: `KorePaymentMirror.Module` — sovereign KorePaymentMirror source of record

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-078.*
