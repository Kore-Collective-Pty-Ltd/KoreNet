# PayBlockX — Block-level payment executor with UETR search, batch finality and sovereign sentinel coupling

**Publication.** KN-WP-079 · Core Platform · Payment Execution
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

PayBlockX is the sovereign block-level payment executor of the
Kore Nation. It admits a group of individually-signed payment
envelopes as a single atomic block, validates the block against
the sovereign posting rules, drives every member to finality
together and exposes the block — and each member — through the
UETR search surface. A block is a sovereign unit of commitment;
a member admitted into a block either reaches SPENDABLE with
the block or does not leave PayBlockX at all.

Block admission is a three-gate discipline. The first gate is
schema: every member carries a canonical envelope with its UETR,
counterparty KoreIDs, corridor label and signed amount. The
second gate is sovereign policy: Sentinel must return a
dual-review clear, the corridor posture must be healthy and the
block's aggregate exposure must sit inside the participant's
running envelope. The third gate is KoreChain: the block
admission record is sealed and anchored before any member is
released to its downstream rail. Partial-fail rollback is a
first-class operation — a block that loses a member in flight is
rewound deterministically from the admission record and the
per-member release receipts.

PayBlockX is paired with KoreLedger (member posting), KoreVault
(member evidence custody), Sentinel (dual-review concurrence),
PaymentFinality (crystallisation coupling), RailSync (UV plane
handover), KoreAudit (block envelope retention), KoreChain
(admission + closure anchor) and CorridorManagement (corridor
envelope scoping). The PayBlockXUetrSearchService is the
canonical read surface — every member UETR, every block hash,
every anchor reference is retrievable from a single sovereign
query. It operates under the Kore Society Sovereign DAO
Cooperative's block-execution mandate, with the Sovereign
Operator accountable for admission integrity, rollback discipline
and UETR-search completeness.

This white paper defines, in sovereign institutional terms, the constitutional role of PayBlockX inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *PayBlockX operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

PayBlockX carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Block-Scoped Execution | Payments admitted, validated and posted as a single sovereign block |
| UETR Indexed | Every block member addressable through PayBlockXUetrSearchService |
| All-or-None Finality | Block commits atomically; any member failure rolls the entire block |
| Sentinel Concurrence | Sentinel dual-review mandatory for every block admission |
| KoreChain Anchoring | Each block anchored before members are released to their rails |
| Deterministic Replay | A block is re-derivable from its admission envelope and member hashes |

## 3. Scope & Positioning

**PayBlockX is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Block-Scoped Execution, UETR Indexed, All-or-None Finality, Sentinel Concurrence, KoreChain Anchoring, Deterministic Replay |
| Primary flow | Admit → Validate → Commit → Release → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, CorridorManagement, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | KoreLedger, PaymentFinality, RailSync, KoreAudit, KoreChain, RegulatoryGateway |
| Regulatory classification | FATF R.10, R.16, POPIA / GDPR Art. 5 / Art. 6(1)(c), CPMI-IOSCO PFMI Principle 8 |

**PayBlockX is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

PayBlockX is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 BlockAdmissionGate

**Role.** Block-level admission schema.

Validates every member envelope, checks aggregate exposure against the corridor envelope and refuses any block whose member set fails schema.

### 4.2 MemberValidator

**Role.** Per-member envelope validator.

Re-verifies each member's signature chain, KoreID bind and corridor label before the block is placed under KoreChain anchor.

### 4.3 SentinelConcurrenceGate

**Role.** Dual-review enforcement.

Holds a block until Sentinel returns a dual-review clear envelope; a Sentinel hold is a blocking condition for the block's finality path.

### 4.4 BlockCommitEngine

**Role.** Sovereign commit coordinator.

Drives every member to SPENDABLE together; orchestrates atomic rollback on any member failure using the per-member release receipts.

### 4.5 PayBlockXUetrSearchService

**Role.** UETR search surface.

Indexes every block by admission hash and every member by UETR; powers regulator replay and cross-block reconciliation.

### 4.6 KoreLedgerPostingClient

**Role.** Posting bridge.

Dispatches block admission and member finality postings to KoreLedger with idempotent, UETR-keyed envelopes.

### 4.7 PaymentFinalityCoupler

**Role.** Crystallisation coupler.

Couples the block's finality attestation to PaymentFinality so the block reaches SPENDABLE only when every member has crystallised.

### 4.8 RailSyncHandoff

**Role.** UV plane bridge.

Publishes per-member UV state (VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE) on RailSync as the block progresses.

### 4.9 ChainAnchorRelay

**Role.** KoreChain anchor dispatcher.

Anchors admission, commit, release and rollback envelopes on KoreChain with BLS-threshold quorum signing.

### 4.10 BlockPostureBroadcaster

**Role.** Block posture publisher.

Surfaces per-corridor block posture — admission rate, commit latency, rollback count — to OmniView continuously.

### 4.99 Operational Flow

The canonical operational flow of PayBlockX is:

**Admit → Validate → Commit → Release → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

PayBlockX exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Primary payment block RPC (gRPC)

```proto
rpc AdmitPaymentBlock(BlockAdmitRequest) returns (BlockAdmitReceipt);

message BlockAdmitRequest {
  string uetr = 1;                  // 36-char alphanumeric, RFC 9562 UUIDv4 derivative
  string corridor = 2;              // e.g. kn-zar-za
  string counterparty_kid = 3;      // KoreID of the counterparty
  Money amount = 4;                 // e.g. 7500000.00 ZAR
  string evidence_ref = 5;          // KoreVault-retained evidence handle
  string operator_kid = 6;          // KoreID of the admitting operator
}

message BlockAdmitReceipt {
  string uetr = 1;
  string state = 2;                 // ADMITTED | VALIDATED | COMMITTED | RELEASED | ATTESTED | ROLLED_BACK
  string anchor_block = 3;          // KoreChain anchor reference
  google.protobuf.Timestamp terminal_at = 4;
}
```

### 5.2 Evidence envelope (JSON)

```json
POST /v1/payblockx/envelope
Authorization: Bearer <koreid-operator-token>
Content-Type: application/json

{
  "uetr": "ce8ccc88b9ea4431d0879e460c32ddfb62c9",
  "counterparty_kid": "kid:za_inv_sov_treasury_1",
  "corridor": "kn-zar-za",
  "amount": "7500000.00 ZAR",
  "evidence_class": "SOURCE_OF_FUNDS+BENEFICIARY_ATTESTATION",
  "vault_handle": "kv://korevault/payblockx/2026q2/ce8ccc88b9ea",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y",
  "lick_envelope_hash": "sha256:6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f"
}
```

### 5.3 UETR search (CLI)

```bash
payblockx search-uetr \
    --uetr ce8ccc88b9ea4431d0879e460c32ddfb62c9 \
    --include-evidence \
    --include-anchors \
    --report /var/evidence/payblockx/search-ce8ccc88b9ea.json
```

## 6. Security & Compliance

Security in PayBlockX is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated counterparty identity on a payment block admission | Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the block-admission surface. |
| Tampering | Altered payment block envelope after admission | Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor. |
| Repudiation | Counterparty denies an executed payment block | Every payment block carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of payment block evidence to an unentitled lens | Evidence is sealed by LICK HMAC-SHA256, scoped by KoreID entitlement lens and retained inside KoreVault; cross-lens reads are denied by scope enforcement. |
| Denial of Service | Flood of payment block admissions | PayBlockX is auto-scaled by KEDA on request depth and the corridor rate limiter holds admissions over the per-participant per-second ceiling. |
| Elevation of Privilege | Attempt to route payment blocks outside a registered corridor | Corridor set is quorum-provisioned through CorridorManagement; out-of-corridor admissions fail pre-flight and are escalated through Sentinel. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every payment block envelope
- KoreID-bound operator and counterparty signatures on every payment block
- SHA-256 canonical hash on every payment block anchored on KoreChain + BTC + ETH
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

PayBlockX is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

PayBlockX is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| PayBlockX admission p95 | ≤ 500 ms | intake → admitted envelope |
| PayBlockX finality p99 | ≤ 2 s | admitted → attested |
| Rollback correctness | 100% | partial-fail payment blocks fully unwound |
| KorePulse signal coverage | 100% | every state transition emits a signal |
| UETR search p95 | ≤ 180 ms | any-payment block lookup across module history |

### 7.2 Runbook Triggers

- **Sentinel hold.** Sentinel returns a hold posture for the corridor; open payment blocks are paused; counterparty notified; hold is cleared only by governance quorum decision and the held payment blocks are resumed against the next admission window.
- **Anchor backlog.** KoreChain anchor window falls behind the declared cadence; `payment.block.anchor.backlog` KorePulse alert fires; ChainAnchorRelay is scaled; admissions are held when the backlog crosses the sovereign ceiling.
- **Partial-fail.** A payment block fails to reach PayBlockX's terminal state; deterministic rollback is triggered from the admission record; the originator is notified; Sentinel opens an incident and RegulatoryGateway composes the disclosure if required.
- **Corridor posture change.** CorridorManagement publishes a posture change; the admission gate is re-parameterised against the new envelope and KorePulse emits `payment.block.corridor.posture.change` for OmniView and regulator lenses.

### 7.3 Observability Surface

- KorePulse signals: `payment.block.admitted`, `payment.block.progressed`, `payment.block.terminal`, `payment.block.rolled_back`, `payment.block.anchored`.
- Metrics: `admission_latency_ms`, `terminal_latency_ms`, `rollback_count`, `anchor_backlog`, `uetr_search_latency_ms`.
- Traces: admit → validate → progress → terminal → anchor for every payment block.
- Dashboards: PayBlockX Admission Funnel, Corridor Posture, Anchor Backlog, UETR Search Health.
- Structured logs: UETR, counterparty KoreID, corridor, admission hash and terminal hash on every log line.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-payment block admission envelope | Immutable admission record sealed on KoreVault |
| Per-payment block signed evidence chain | LICK HMAC-SHA256 sealed evidence pack |
| Per-payment block terminal hash | KoreChain + BTC + ETH triple anchor |
| Per-corridor posture envelope | Sentinel posture record retained on KoreAudit |

## 8. Deployment Footprint

The production footprint of PayBlockX is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — PayBlockX namespace |
| Namespace | payblockx-prod |
| Runtime | .NET 10 (`PayBlockX.Module.csproj`) + gRPC + REST |
| Container image | kmsacr.azurecr.io/payblockx:v1.0.0-g43ed0ee1a01a |
| Replica topology | 4 admission / 4 validator / 4 executor / 2 uetr-search / 2 anchor |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica (executor replicas scaled to 4 vCPU / 8Gi under surge posture) |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

PayBlockX holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Member + operator identity |
| KoreVault | Block + member evidence custody |
| Sentinel | Dual-review concurrence |
| CorridorManagement | Corridor envelope scope |
| KoreOrchestrator | Block choreography |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Member posting |
| PaymentFinality | Block-level crystallisation |
| RailSync | UV plane handover |
| KoreAudit | Block envelope retention |
| KoreChain | Admission + closure anchor |
| RegulatoryGateway | Block disclosure lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of PayBlockX. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Block-Scoped Execution | A standing sovereign commitment of PayBlockX — payments admitted, validated and posted as a single sovereign block. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Indexed | A standing sovereign commitment of PayBlockX — every block member addressable through payblockxuetrsearchservice. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| All-or-None Finality | A standing sovereign commitment of PayBlockX — block commits atomically; any member failure rolls the entire block. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Concurrence | A standing sovereign commitment of PayBlockX — sentinel dual-review mandatory for every block admission. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchoring | A standing sovereign commitment of PayBlockX — each block anchored before members are released to their rails. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Replay | A standing sovereign commitment of PayBlockX — a block is re-derivable from its admission envelope and member hashes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of PayBlockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Validate | A declared step in the canonical operational flow of PayBlockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Commit | A declared step in the canonical operational flow of PayBlockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of PayBlockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of PayBlockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within PayBlockX. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paymentfinality | A versioned, signed, policy-bound interface with paymentfinality. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by PayBlockX falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in PayBlockX is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

PayBlockX is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

PayBlockX operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by PayBlockX produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'payblockx' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by PayBlockX in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated counterparty identity on a payment block admission

**Adversary intent.** An actor attempts the following against PayBlockX: fabricated counterparty identity on a payment block admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the block-admission surface.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.payblockx.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered payment block envelope after admission

**Adversary intent.** An actor attempts the following against PayBlockX: altered payment block envelope after admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.payblockx.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an executed payment block

**Adversary intent.** An actor attempts the following against PayBlockX: counterparty denies an executed payment block. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every payment block carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.payblockx.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing PayBlockX from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in PayBlockX. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to PayBlockX over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

PayBlockX performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Validate.**

PayBlockX performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Commit.**

PayBlockX performs the `commit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

PayBlockX performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

PayBlockX performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for PayBlockX are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PBX-01 | Counterparty sanctions breach on a payment block admission | Catastrophic | KoreID identity + Sentinel screening + RegulatoryGateway disclosure path; residual Low. |
| RR-PBX-02 | Evidence fabrication on a payment block | High | KoreVault-backed evidence + attestor KoreID bind + deterministic audit replay; residual Low. |
| RR-PBX-03 | Anchor backlog against the declared cadence | High | ChainAnchorRelay auto-scales under KorePulse alert; admissions are held when the backlog crosses the sovereign ceiling; residual Low. |
| RR-PBX-04 | Partial-fail of a payment block without clean rollback | High | PayBlockX uses the admission record + per-member release receipts to drive deterministic rollback; replay test is part of the sovereign CI gate; residual Low. |
| RR-PBX-05 | Operator-identity compromise inside the payment blocks surface | High | KoreID HSM-rooted certificates + scoped entitlement + Sentinel behavioural-anomaly monitor; compromise quenches the operator's admission ability within one minute; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Block finality p99 | ≤ 2 s | admit → attested |
| Rollback correctness | 100% | partial-fail blocks fully unwound |
| UETR search p95 | ≤ 180 ms | any-member lookup across block history |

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
- KoreNet internal: `PayBlockX.Module` — sovereign PayBlockX source of record

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-079.*
