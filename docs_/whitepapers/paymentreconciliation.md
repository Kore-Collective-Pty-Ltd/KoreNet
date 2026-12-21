# PaymentReconciliation — Sovereign multi-layer reconciliation with hash-chained obligation tapes, break workflow and UETR search surface

**Publication.** KN-WP-113 · Core Platform · Reconciliation
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

PaymentReconciliation is the sovereign reconciliation engine of
the Kore Nation. It maintains five authoritative layers for
every payment — the posting layer on KoreLedger, the rail layer
on RailSync, the nostro layer on NostroManagement, the
counterparty layer held by the corresponding bank or clearing
house, and the statement layer delivered by the upstream
central-bank or rail operator. The module's job is to prove, per
window, that the five layers agree, and to open a first-class
break workflow the moment they do not.

The per-layer obligation tape is hash-chained at ingest; the
per-window close crystallises a Merkle root over all five
layers; both the tape and the root are LICK-sealed and anchored
on KoreChain. PaymentFinality consumes the crystallised root and
will not crystallise a payment whose five-layer agreement is not
reached; a break therefore does not merely produce an
operational alert but directly blocks finality until the break
is closed. UETR is the canonical search key across every layer,
every tape, every break and every disclosure pack.

PaymentReconciliation is paired with KoreLedger, RailSync,
NostroManagement, SettlementClearing, PaymentFinality, Sentinel,
KoreAudit, RegulatoryGateway, OmniView and KoreReconcile. It
operates under the Kore Society Sovereign DAO Cooperative's
reconciliation mandate.

This white paper defines, in sovereign institutional terms, the constitutional role of PaymentReconciliation inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *PaymentReconciliation operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

PaymentReconciliation carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Five-Layer Reconciliation | Posting · rail · nostro · counterparty · statement |
| Hash-Chained Tape | Per-layer obligation tape hash-chained and anchored |
| Break Workflow | Every break a first-class workflow with owner and SLO |
| UETR Search | Any reconciliation state lookup by UETR |
| Sovereign Disclosure | Per-window disclosure pack for regulator and counterparty |
| Fail-Closed Crystallisation | Finality blocked until layers agree |

## 3. Scope & Positioning

**PaymentReconciliation is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Five-Layer Reconciliation, Hash-Chained Tape, Break Workflow, UETR Search, Sovereign Disclosure, Fail-Closed Crystallisation |
| Primary flow | Ingest → Align → Compare → Break → Close |
| Upstream dependencies (authoritative sources) | KoreLedger, RailSync, NostroManagement, SettlementClearing, KoreID, LICK |
| Downstream consumers (authoritative sinks) | PaymentFinality, KoreReconcile, KoreAudit, KoreChain, RegulatoryGateway, Sentinel |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8 / 9, Basel III LCR / NSFR, SOC 2 Type II |

**PaymentReconciliation is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

PaymentReconciliation is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 LayerIngestor

**Role.** Five-layer ingest fabric

Ingests per-window obligations from the five authoritative layers (posting · rail · nostro · counterparty · statement), canonicalises each obligation into the sovereign schema and writes the hash-chained tape.

### 4.2 TapeHasher

**Role.** Hash-chained obligation recorder

Hashes each obligation into the per-layer tape so that the tape hash at window close depends on every prior obligation in order; any re-ordering is structurally detectable.

### 4.3 WindowAligner

**Role.** Per-window alignment engine

Aligns the five tapes on the window key (corridor, window-id, cycle-id) so the compare phase sees a consistent slice across layers.

### 4.4 LayerComparator

**Role.** Five-way obligation comparator

Compares the aligned tapes obligation-by-obligation and produces a per-obligation match or break record with typed divergence codes.

### 4.5 BreakWorkflow

**Role.** First-class break lifecycle

Opens a workflow for every break with a designated owner, SLO clock, evidence chain and close gate; a reconciliation window does not close until every break in that window is closed or quarantined.

### 4.6 UetrSearchService

**Role.** Reconciliation lookup by UETR

Exposes a UETR-keyed search across every layer's tape and every break so the current reconciliation state of any payment is obtainable in O(1) time.

### 4.7 DisclosureComposer

**Role.** Per-window disclosure pack builder

Builds the regulator / counterparty disclosure pack at each window close, containing the per-layer tape hashes, the Merkle root of the five-layer agreement and the break-closure evidence.

### 4.8 FinalityCoupler

**Role.** PaymentFinality gate

Publishes the five-layer-agreement Merkle root to PaymentFinality; finality crystallisation refuses to run on an un-reconciled window.

### 4.9 PostureBroadcaster

**Role.** Reconciliation-health publisher

Publishes per-corridor reconciliation posture — break count, open-break age, layer latencies, hash-tape integrity — to OmniView and KorePulse continuously.

### 4.10 ChainAnchorRelay

**Role.** Tape-and-root anchor dispatcher

Anchors every per-layer tape hash, every window Merkle root and every break-closure envelope on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.

### 4.99 Operational Flow

The canonical operational flow of PaymentReconciliation is:

**Ingest → Align → Compare → Break → Close**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

PaymentReconciliation exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Ingest a per-layer obligation tape (gRPC)

```proto
rpc IngestLayer(LayerTape) returns (IngestReceipt);
rpc CloseWindow(WindowRequest) returns (WindowCloseReceipt);

message LayerTape {
  string layer = 1;                 // POSTING | RAIL | NOSTRO | COUNTERPARTY | STATEMENT
  string corridor = 2;
  string window_id = 3;             // e.g. kn-zar-za.2026-04-21.rtgs
  repeated Obligation obligations = 4;
  string tape_hash = 5;             // chained from the previous tape hash
}

message WindowCloseReceipt {
  string window_id = 1;
  string merkle_root = 2;           // five-layer agreement root
  repeated BreakSummary breaks = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp closed_at = 5;
}

message BreakSummary {
  string break_id = 1;
  string divergence_code = 2;       // e.g. RAIL_MINUS_POSTING | NOSTRO_DRIFT
  string owner_kid = 3;
  string status = 4;                // OPEN | HELD | CLOSED | QUARANTINED
}
```

### 5.2 Break force-close (JSON, quorum-signed)

```json
POST /v1/prc/break/force-close
Authorization: Bearer <governance-quorum-token>

{
  "break_id": "brk_01HTAB9C2D3E4F5G6H7J8K9L0M",
  "window_id": "kn-zar-za.2026-04-21.rtgs",
  "uetr": "9c3a7e1b4d5f80a2c6b9d4e8f1c3a7b9d5e7",
  "rationale": "Counterparty confirmed late; divergence resolved via statement feed",
  "evidence_ref": "koreaudit://kn/prc/brk_01HTAB9C2D3E4F5G6H7J8K9L0M",
  "quorum_signatures": [
    {"signer_kid": "kid:prc_gov_a", "sig": "bls:0x4c8d2a7e"},
    {"signer_kid": "kid:prc_gov_b", "sig": "bls:0x7f1c9b3d"},
    {"signer_kid": "kid:prc_gov_c", "sig": "bls:0x2a5e8f4b"}
  ]
}
```

### 5.3 Reconciliation UETR lookup (CLI)

```bash
paymentreconciliation search-uetr \
    --uetr 9c3a7e1b4d5f80a2c6b9d4e8f1c3a7b9d5e7 \
    --include-layer-tapes \
    --include-break-history \
    --report /var/evidence/prc/recon-trace.json
```

## 6. Security & Compliance

Security in PaymentReconciliation is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Obligation re-ordering in a tape | TapeHasher binds every obligation's hash to the prior; re-ordering produces a tape-hash mismatch that fails the compare phase closed. |
| Spoofing | Forged counterparty layer input | Counterparty ingress is KoreID-bound and mutual-TLS-authenticated; un-authenticated layers rejected pre-ingest. |
| Elevation of Privilege | Un-quorum'd break force-close | Force-close consumes a quorum-signed envelope; the envelope itself is anchored; single-operator path structurally absent. |
| Repudiation | Operator denies closing a break | Break-close envelopes carry the operator KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three. |
| Information Disclosure | Leak of intra-window tape fragments | Tape fragments are lens-scoped and encrypted at rest; cross-corridor read requires a quorum-signed lens. |
| Denial of Service | Layer-flood at ingest | LayerIngestor back-pressured from upstream; excess shifts onto durable stream storage without tape loss. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seals on per-layer tapes, window roots and break-close envelopes
- BLS threshold signatures on per-window Merkle roots and anchor batches
- SHA-256 canonical hash on every obligation record, chained into the per-layer tape
- TLS 1.3 mutual authentication on every counterparty and statement ingress channel
- Merkle tree (SHA-256) over the five-layer agreement per window

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 / 9 | Settlement finality and money settlements |
| Basel III LCR / NSFR | Liquidity and funding against reconciled balances |
| SOC 2 Type II | Reconciliation-pipeline integrity controls |
| ISO 27001 Annex A.12 / A.18 | Operations and compliance |
| POPIA / GDPR Article 5 | Minimisation in counterparty obligation payloads |
| NIST SP 800-57 | Key management for tape-signing keys |

### 6.4 Fail-Closed Posture

PaymentReconciliation is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

PaymentReconciliation is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Per-window close p99 | ≤ 3 s | layer-ready to tape-close |
| Break MTTR p95 | ≤ 20 min | break open to close |
| False-break rate | ≤ 0.3% | breaks later reclassified as clean |
| Hash-tape determinism | 100% | same tape same hash |
| UETR search p95 | ≤ 150 ms | search request to response |

### 7.2 Runbook Triggers

- **Late layer.** One of the five layers fails to present at window-aligner cut-off; WindowAligner holds the window; Sentinel alert opens; layer-owner paged; window extension by quorum envelope only.
- **Tape-hash mismatch.** TapeHasher detects a hash mismatch against the anchored prior-tape hash; ingest for the affected layer halts; sovereign incident opens; root-cause required before resume.
- **Break owner non-response.** Break SLO clock crosses the warn threshold; secondary owner paged; escalation to Sentinel at breach.
- **Force-close requested.** Operator requests break force-close; quorum envelope required; force-close anchored and visible in the per-window disclosure pack.
- **Counterparty layer drift.** Counterparty-layer divergence rate crosses the warn threshold; liaison paged; corridor posture surfaced; admission of new obligations from that counterparty held pending review.

### 7.3 Observability Surface

- KorePulse signals: `recon.layer.ingested`, `recon.window.aligned`, `recon.compared`, `recon.break.opened`, `recon.break.closed`, `recon.window.closed`, `recon.anchor.missed`.
- Metrics: `window_close_ms`, `break_open_count`, `break_mttr_min`, `false_break_rate_pct`, `tape_hash_mismatch_count` (must be 0), `uetr_search_ms`.
- Traces: ingest → hash → align → compare → (break?) → close → finality-couple → anchor.
- Dashboards: Reconciliation Health, Break Queue, Layer Latency, Tape-Hash Integrity.
- Per-window corridor-id + window-id + per-UETR + break-id in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-layer tape hash | Hash-chained per-layer obligation record |
| Per-window Merkle root | Five-layer agreement anchor |
| Per-break close envelope | Owner attestation + evidence |
| Per-window disclosure pack | Regulator / counterparty-scoped pack |

## 8. Deployment Footprint

The production footprint of PaymentReconciliation is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — paymentreconciliation namespace |
| Namespace | paymentreconciliation-prod |
| Runtime | .NET 10 (`PaymentReconciliation.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/paymentreconciliation:v1.0.0-g6bcc4f83857b |
| Replica topology | 5 ingestor / 3 aligner / 4 comparator / 4 break / 2 search / 2 disclosure |
| Resource footprint (per replica) | 4 vCPU / 8Gi per comparator replica; NVMe-backed PV for obligation tapes |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

PaymentReconciliation holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Posting layer feed |
| RailSync | Rail layer feed |
| NostroManagement | Nostro layer feed |
| SettlementClearing | Clearing cycle feed |
| KoreID | Layer-signer identity |
| LICK | Tape / root sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| PaymentFinality | Finality crystallisation coupling |
| KoreReconcile | Break workflow support |
| KoreAudit | Disclosure-pack retention |
| KoreChain | Tape + root + break anchor |
| RegulatoryGateway | Window-close disclosure |
| Sentinel | Break escalation |
| OmniView | Reconciliation dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of PaymentReconciliation. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Five-Layer Reconciliation | A standing sovereign commitment of PaymentReconciliation — posting · rail · nostro · counterparty · statement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Hash-Chained Tape | A standing sovereign commitment of PaymentReconciliation — per-layer obligation tape hash-chained and anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Break Workflow | A standing sovereign commitment of PaymentReconciliation — every break a first-class workflow with owner and slo. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Search | A standing sovereign commitment of PaymentReconciliation — any reconciliation state lookup by uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Disclosure | A standing sovereign commitment of PaymentReconciliation — per-window disclosure pack for regulator and counterparty. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Crystallisation | A standing sovereign commitment of PaymentReconciliation — finality blocked until layers agree. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Ingest | A declared step in the canonical operational flow of PaymentReconciliation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Align | A declared step in the canonical operational flow of PaymentReconciliation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Compare | A declared step in the canonical operational flow of PaymentReconciliation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Break | A declared step in the canonical operational flow of PaymentReconciliation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Close | A declared step in the canonical operational flow of PaymentReconciliation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within PaymentReconciliation. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to nostromanagement | A versioned, signed, policy-bound interface with nostromanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to settlementclearing | A versioned, signed, policy-bound interface with settlementclearing. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by PaymentReconciliation falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in PaymentReconciliation is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

PaymentReconciliation is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

PaymentReconciliation operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by PaymentReconciliation produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'paymentreconciliation' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by PaymentReconciliation in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Obligation re-ordering in a tape

**Adversary intent.** An actor attempts the following against PaymentReconciliation: obligation re-ordering in a tape. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** TapeHasher binds every obligation's hash to the prior; re-ordering produces a tape-hash mismatch that fails the compare phase closed.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentreconciliation.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged counterparty layer input

**Adversary intent.** An actor attempts the following against PaymentReconciliation: forged counterparty layer input. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Counterparty ingress is KoreID-bound and mutual-TLS-authenticated; un-authenticated layers rejected pre-ingest.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentreconciliation.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Elevation of Privilege: Un-quorum'd break force-close

**Adversary intent.** An actor attempts the following against PaymentReconciliation: un-quorum'd break force-close. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Force-close consumes a quorum-signed envelope; the envelope itself is anchored; single-operator path structurally absent.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentreconciliation.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing PaymentReconciliation from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in PaymentReconciliation. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to PaymentReconciliation over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Ingest.**

PaymentReconciliation performs the `ingest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Align.**

PaymentReconciliation performs the `align` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Compare.**

PaymentReconciliation performs the `compare` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Break.**

PaymentReconciliation performs the `break` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Close.**

PaymentReconciliation performs the `close` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for PaymentReconciliation are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PRC-01 | Un-reconciled window crystallised by finality | Catastrophic | FinalityCoupler hard-refuses without Merkle root; structural absence of bypass path; residual Low. |
| RR-PRC-02 | Counterparty-layer forgery | High | KoreID-bound mutual-TLS ingress + schema validation; residual Low. |
| RR-PRC-03 | Tape-hash mismatch from storage corruption | High | Hash-chained tape + per-chunk verification + quorum-signed restore; residual Low. |
| RR-PRC-04 | Break force-close abuse | High | Quorum envelope + disclosure-pack visibility + audit retention; residual Low. |
| RR-PRC-05 | Classification drift of divergence codes across refreshes | Medium | Versioned taxonomy + shadow evaluation + quorum promotion; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Per-window close p99 | ≤ 3 s | layer-ready to tape-close |
| Break MTTR p95 | ≤ 20 min | break open to close |
| False-break rate | ≤ 0.3% | breaks later reclassified as clean |
| Hash-tape determinism | 100% | same tape same hash |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements
- Basel III LCR / NSFR — Liquidity coverage and net stable funding
- SOC 2 Type II — Reconciliation controls and evidence retention
- ISO 27001 Annex A.12 / A.18 — Operations and compliance
- POPIA / GDPR Article 5 — Minimisation and purpose limitation
- NIST SP 800-57 — Key management
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `PaymentReconciliation.Module/Services/*` (PaymentReconciliationService, PaymentReconciliationUetrSearchService)
- KoreNet internal: `KoreReconcile.Module` — layer-break workflow support

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-113.*
