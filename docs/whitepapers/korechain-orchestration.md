# KoreChainOrchestration — Sovereign cross-chain anchoring orchestrator with triple-chain dispatch (KoreChain + Bitcoin + Ethereum), batched quorum-sealing and verifiable inclusion proofs

**Publication.** KN-WP-116 · Core Platform · Chain Orchestration
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreChainOrchestration is the sovereign anchoring orchestrator of
the Kore Nation. It takes the continuous stream of evidence
envelopes emitted by every module across the platform — LICK
seals, KoreID attestations, UETR-keyed receipts, policy
bindings, finality crystallisations, corridor scopes, reconcile
tapes — and anchors every one of them on the sovereign triple:
KoreChain (internal sovereign L1), Bitcoin (public anchor) and
Ethereum (public anchor). An envelope is not considered
sovereign-evidenced until it appears on all three chains with a
valid inclusion proof.

Envelopes are batched into Merkle trees on a bounded cadence;
the Merkle root is signed by the validator quorum using a BLS
threshold signature; the root plus each envelope's inclusion
proof are then dispatched to each of the three chains. Lost or
reorg'd anchors are re-submitted with a stable Merkle root so
the inclusion proof does not change. A batch whose anchor fails
on any of the three chains halts the orchestration pipeline at
the last-known-good batch and escalates through Sentinel rather
than silently dropping the envelope off the triple.

KoreChainOrchestration is paired with KoreChain (sovereign L1
node operators), KoreLedger (evidence source), KoreAudit
(retention), Sentinel (escalation), LICK (envelope sealing),
PaymentFinality, SovereignEscrow, SettlementClearing,
KoreOracle and EnterpriseOrchestration. It operates under the
Kore Society Sovereign DAO Cooperative's anchoring-governance
mandate.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreChainOrchestration inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreChainOrchestration operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreChainOrchestration carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Triple-Chain Anchoring | Every envelope anchored on KoreChain + Bitcoin + Ethereum |
| Batch Merkle Roots | Sovereign Merkle root per anchor batch, signed by validator quorum |
| Inclusion Proofs | Verifiable inclusion proof per envelope on every chain |
| Deterministic Re-Anchor | Lost anchors re-submitted with stable Merkle root |
| BLS Validator Quorum | BLS-threshold signature over every batch |
| Fail-Closed on Drift | Anchor missed on any chain halts the batch pipeline |

## 3. Scope & Positioning

**KoreChainOrchestration is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Triple-Chain Anchoring, Batch Merkle Roots, Inclusion Proofs, Deterministic Re-Anchor, BLS Validator Quorum, Fail-Closed on Drift |
| Primary flow | Queue → Batch → Seal → Anchor → Verify |
| Upstream dependencies (authoritative sources) | KoreLedger, PaymentFinality, SovereignEscrow, SettlementClearing, KoreOracle, LICK |
| Downstream consumers (authoritative sinks) | KoreChain, KoreAudit, Sentinel, RegulatoryGateway, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, SOC 2 Type II, ISO 27001 Annex A.10 / A.12 |

**KoreChainOrchestration is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreChainOrchestration is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 EnvelopeQueue

**Role.** Continuous envelope ingress

Ingests the continuous stream of evidence envelopes emitted by every module across the platform, canonicalises each envelope into the anchoring schema and holds it in a durable queue until batched.

### 4.2 BatchBuilder

**Role.** Bounded-cadence batcher

Builds anchor batches on a bounded cadence (by envelope count or time-bound, whichever reaches the bound first), computes the Merkle root over the batch and emits the batch-ready signal.

### 4.3 ValidatorQuorum

**Role.** BLS-threshold signer set

Signs the Merkle root of every batch under a BLS-threshold signature; a root without a complete threshold never leaves the orchestrator.

### 4.4 KoreChainDispatcher

**Role.** Sovereign L1 anchor dispatcher

Submits the signed root to the KoreChain sovereign L1 node operators, monitors inclusion and surfaces an inclusion-proof envelope per anchored envelope.

### 4.5 BitcoinDispatcher

**Role.** Public Bitcoin anchor

Anchors the signed root on the Bitcoin chain via a dedicated anchoring account, monitors confirmations to the sovereign confirmation depth and surfaces a Bitcoin-inclusion-proof envelope.

### 4.6 EthereumDispatcher

**Role.** Public Ethereum anchor

Anchors the signed root on the Ethereum chain via a dedicated anchoring account, monitors confirmations to the sovereign confirmation depth and surfaces an Ethereum-inclusion-proof envelope.

### 4.7 InclusionProofAssembler

**Role.** Triple-chain proof composer

Assembles the per-envelope inclusion proof across KoreChain + Bitcoin + Ethereum into a single sovereign inclusion proof; an envelope without a complete triple is held as `PENDING_TRIPLE`.

### 4.8 ReanchorController

**Role.** Reorg / loss recovery engine

Re-submits any anchor lost to a chain reorganisation or network regression with a stable Merkle root so inclusion proofs remain valid; escalates via Sentinel on sustained loss.

### 4.9 PostureBroadcaster

**Role.** Anchoring-health publisher

Publishes per-chain posture — lag, backlog, confirmation latency, reorg rate — to OmniView and KorePulse continuously.

### 4.10 SovereignAuditor

**Role.** Envelope-to-triple inspector

Exposes a non-mutative inspection surface that, given an envelope, returns its triple inclusion proof; regulator and auditor use this surface directly.

### 4.99 Operational Flow

The canonical operational flow of KoreChainOrchestration is:

**Queue → Batch → Seal → Anchor → Verify**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreChainOrchestration exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit an envelope to the anchor queue (gRPC)

```proto
rpc SubmitEnvelope(EvidenceEnvelope) returns (SubmitReceipt);
rpc GetInclusionProof(EnvelopeId) returns (TripleInclusionProof);

message EvidenceEnvelope {
  string envelope_id = 1;           // 36-char alphanumeric
  string source_module = 2;         // e.g. paymentfinality | sovereignescrow
  bytes payload_hash = 3;           // SHA-256 of the source envelope payload
  bytes lick_seal = 4;              // HMAC-SHA256 LICK seal
  string corridor = 5;
  google.protobuf.Timestamp emitted_at = 6;
}

message TripleInclusionProof {
  string envelope_id = 1;
  ChainInclusion korechain = 2;
  ChainInclusion bitcoin = 3;
  ChainInclusion ethereum = 4;
  string status = 5;                // COMPLETE | PENDING_TRIPLE | REANCHORING
}

message ChainInclusion {
  string chain = 1;                 // KORECHAIN | BITCOIN | ETHEREUM
  string block_hash = 2;
  uint64 block_height = 3;
  repeated bytes merkle_path = 4;
  string anchor_tx_id = 5;
}
```

### 5.2 Validator-set rotation (JSON, quorum-signed)

```json
POST /v1/kco/validators/rotate
Authorization: Bearer <governance-quorum-token>

{
  "cohort": "kco.validator.cohort.2026-Q2",
  "outgoing_validators": ["kid:kco_val_2025_a", "kid:kco_val_2025_b"],
  "incoming_validators": ["kid:kco_val_2026_a", "kid:kco_val_2026_b", "kid:kco_val_2026_c"],
  "threshold": 5,
  "total_validators": 7,
  "effective_from": "2026-04-22T00:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:kco_gov_a", "sig": "bls:0x7f2c8a4e"},
    {"signer_kid": "kid:kco_gov_b", "sig": "bls:0x4a9d3e7b"},
    {"signer_kid": "kid:kco_gov_c", "sig": "bls:0x1c6f8b2d"}
  ]
}
```

### 5.3 Envelope-to-triple inclusion-proof lookup (CLI)

```bash
korechain-orchestration inclusion-proof \
    --envelope-id f3c8a4e1b7d2090a5c6b3d8e1f4a7c9b2d5e \
    --chains KORECHAIN,BITCOIN,ETHEREUM \
    --verify-public-chains \
    --report /var/evidence/kco/inclusion-proof.json
```

## 6. Security & Compliance

Security in KoreChainOrchestration is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered envelope in the queue | EnvelopeQueue records each envelope's LICK seal + source-hash commitment; batch builder recomputes and rejects mismatches. |
| Spoofing | Forged validator-quorum signature | BLS threshold signatures require validator-set participation; partial-quorum signatures structurally insufficient; validator set rotated under quorum envelope. |
| Information Disclosure | Leak of pre-anchor envelope contents | Envelope contents are hash-committed rather than published; only the hash reaches the public chains; payload stays in the sovereign evidence store. |
| Elevation of Privilege | Un-quorum'd anchor emission | KoreChainDispatcher / BitcoinDispatcher / EthereumDispatcher refuse to dispatch a root without a complete threshold signature. |
| Repudiation | Operator denies having admitted an envelope | Admission is a LICK-sealed, KoreID-attested act; anchored on KoreChain; denial requires forging all three. |
| Denial of Service | Public-chain fee spike | Per-chain dispatchers consume a sovereign fee envelope; dispatch held if envelope breached; operator escalation after hold grace window. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on every batch Merkle root
- LICK HMAC-SHA256 seals on admission envelopes, batch-build envelopes and posture transitions
- SHA-256 canonical hash on every evidence envelope and every batch Merkle root
- TLS 1.3 mutual authentication on every sovereign-L1 node and public-chain anchoring account path
- Hardware-custodied keys (FIPS 140-3 Level 3) for the Bitcoin and Ethereum anchoring accounts

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| SOC 2 Type II | Anchoring-pipeline integrity controls |
| ISO 27001 Annex A.10 / A.12 | Cryptography and operations |
| NIST SP 800-57 | Key management for anchoring keys |
| FATF VASP Guidance | Anchoring on public chains from a regulated entity |
| EU MiCA | Crypto-asset custody and operational resilience |

### 6.4 Fail-Closed Posture

KoreChainOrchestration is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreChainOrchestration is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Batch seal p99 | ≤ 800 ms | queue-close to quorum-sealed |
| Triple-chain anchor p99 | ≤ 20 min | seal to last-chain inclusion |
| Anchor completeness | 100% | every envelope anchored all three chains |
| Inclusion-proof integrity | 100% | every proof verifies against public chain |
| Reanchor-on-reorg SLO | ≤ 30 min | detection to stable re-anchor |

### 7.2 Runbook Triggers

- **Public-chain reorg.** BitcoinDispatcher / EthereumDispatcher detect a reorg affecting an anchored root; ReanchorController re-submits with stable Merkle root; Sentinel alert opens; inclusion-proof updated.
- **Validator-quorum incomplete.** One or more validators fail to submit; validator-set refresh paged; BatchBuilder holds the batch until threshold is met or the hold window expires.
- **Public-chain fee spike.** Dispatcher observes fee envelope breach; dispatch held; operator escalation after hold grace window; sovereign fee envelope refreshed under quorum envelope.
- **Dispatcher-endpoint outage.** Sovereign-L1 or public-chain endpoint unreachable; PostureBroadcaster transitions chain to `DEGRADED`; Sentinel alert opens; batches held for affected chain only.
- **Pending-triple backlog.** InclusionProofAssembler accumulates `PENDING_TRIPLE` envelopes; posture surfaces backlog; root-cause per chain surfaced; escalate on sustained backlog.

### 7.3 Observability Surface

- KorePulse signals: `anchor.queued`, `anchor.batched`, `anchor.sealed`, `anchor.korechain`, `anchor.bitcoin`, `anchor.ethereum`, `anchor.triple`, `anchor.reorged`, `anchor.posture`.
- Metrics: `batch_seal_ms`, `korechain_anchor_lag_ms`, `bitcoin_anchor_lag_s`, `ethereum_anchor_lag_s`, `triple_completeness_pct`, `reorg_count_per_window`.
- Traces: queue → batch → seal → korechain-dispatch → bitcoin-dispatch → ethereum-dispatch → inclusion-proof → anchor-close.
- Dashboards: Anchoring Pipeline Health, Per-Chain Lag, Reorg Posture, Triple-Completeness.
- Per-batch id + envelope count + per-chain inclusion proof ref in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-batch Merkle-root envelope | BLS-quorum signed root |
| Per-envelope triple-inclusion proof | KoreChain + Bitcoin + Ethereum proof set |
| Per-reanchor envelope | Stable-root re-submission record |
| Per-validator-set rotation envelope | Quorum-signed validator rotation |

## 8. Deployment Footprint

The production footprint of KoreChainOrchestration is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korechain-orchestration namespace |
| Namespace | korechain-orchestration-prod |
| Runtime | .NET 10 (`KoreChain.Orchestration.Module.csproj`) + sovereign-L1 RPC + public-chain RPC |
| Container image | kmsacr.azurecr.io/korechain-orchestration:v1.0.0-gd07779fa575a |
| Replica topology | 4 queue / 4 batch / 4 validator / 3 korechain / 3 bitcoin / 3 ethereum / 2 assembler / 2 posture |
| Resource footprint (per replica) | 4 vCPU / 8Gi per replica; HSM-bound pods for public-chain anchoring keys |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreChainOrchestration holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Evidence envelopes |
| PaymentFinality | Crystallisation envelopes |
| SovereignEscrow | Lifecycle envelopes |
| SettlementClearing | Cycle envelopes |
| KoreOracle | Publication envelopes |
| LICK | Per-envelope sealing |
| KoreID | Source-module attestation |
| EnterpriseOrchestration | Workflow-tape envelopes |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | Sovereign-L1 anchoring |
| KoreAudit | Triple-inclusion-proof retention |
| Sentinel | Reorg / loss escalation |
| RegulatoryGateway | Auditor triple-proof surface |
| OmniView | Anchoring pipeline dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreChainOrchestration. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Triple-Chain Anchoring | A standing sovereign commitment of KoreChainOrchestration — every envelope anchored on korechain + bitcoin + ethereum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Batch Merkle Roots | A standing sovereign commitment of KoreChainOrchestration — sovereign merkle root per anchor batch, signed by validator quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Inclusion Proofs | A standing sovereign commitment of KoreChainOrchestration — verifiable inclusion proof per envelope on every chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Re-Anchor | A standing sovereign commitment of KoreChainOrchestration — lost anchors re-submitted with stable merkle root. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| BLS Validator Quorum | A standing sovereign commitment of KoreChainOrchestration — bls-threshold signature over every batch. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed on Drift | A standing sovereign commitment of KoreChainOrchestration — anchor missed on any chain halts the batch pipeline. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Queue | A declared step in the canonical operational flow of KoreChainOrchestration. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Batch | A declared step in the canonical operational flow of KoreChainOrchestration. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Seal | A declared step in the canonical operational flow of KoreChainOrchestration. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreChainOrchestration. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Verify | A declared step in the canonical operational flow of KoreChainOrchestration. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreChainOrchestration. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreChainOrchestration falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreChainOrchestration is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreChainOrchestration is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreChainOrchestration operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreChainOrchestration produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korechain-orchestration' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreChainOrchestration in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered envelope in the queue

**Adversary intent.** An actor attempts the following against KoreChainOrchestration: altered envelope in the queue. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** EnvelopeQueue records each envelope's LICK seal + source-hash commitment; batch builder recomputes and rejects mismatches.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain-orchestration.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged validator-quorum signature

**Adversary intent.** An actor attempts the following against KoreChainOrchestration: forged validator-quorum signature. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** BLS threshold signatures require validator-set participation; partial-quorum signatures structurally insufficient; validator set rotated under quorum envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain-orchestration.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of pre-anchor envelope contents

**Adversary intent.** An actor attempts the following against KoreChainOrchestration: leak of pre-anchor envelope contents. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope contents are hash-committed rather than published; only the hash reaches the public chains; payload stays in the sovereign evidence store.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain-orchestration.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreChainOrchestration from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreChainOrchestration. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreChainOrchestration over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Queue.**

KoreChainOrchestration performs the `queue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Batch.**

KoreChainOrchestration performs the `batch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Seal.**

KoreChainOrchestration performs the `seal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Anchor.**

KoreChainOrchestration performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Verify.**

KoreChainOrchestration performs the `verify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreChainOrchestration are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KCO-01 | Validator-set compromise | Catastrophic | BLS threshold + validator-set rotation under quorum + KoreVault custody + Sentinel posture; residual Low. |
| RR-KCO-02 | Sustained anchor loss on a public chain | Catastrophic | ReanchorController + dedicated anchoring account liquidity + cross-chain fallback posture + Sentinel escalation; residual Low. |
| RR-KCO-03 | Anchor-fee envelope exhausted | High | Sovereign fee envelope + KoreTreasury top-up workflow + hold-on-breach; residual Low. |
| RR-KCO-04 | Public-chain endpoint compromise | High | Mutual-TLS + per-endpoint certificate rotation + redundant endpoints per chain; residual Low. |
| RR-KCO-05 | Reorg-induced inclusion-proof invalidation | Medium | Stable Merkle root + ReanchorController + per-chain confirmation depth; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Batch seal p99 | ≤ 800 ms | queue-close to quorum-sealed |
| Triple-chain anchor p99 | ≤ 20 min | seal to last-chain inclusion |
| Anchor completeness | 100% | every envelope anchored all three chains |
| Inclusion-proof integrity | 100% | every proof verifies against public chain |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Anchoring-pipeline integrity controls
- ISO 27001 Annex A.10 / A.12 — Cryptography and operations security
- NIST SP 800-57 — Key management
- FATF VASP Guidance — Virtual-asset service providers
- EU MiCA — Markets in Crypto-Assets Regulation
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 140-3 Level 3 — HSM requirements for anchoring keys
- KoreNet internal: `KoreChain.Orchestration.Module/Services/*`
- KoreNet internal: `KoreChain.Validators` — sovereign-L1 validator operators

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-116.*
