# KoreLedger — Sovereign authoritative ledger with dual-entry discipline and forward-chained postings

**Publication.** KN-WP-027 · Core Platform · Ledger Stack
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreLedger is the sovereign authoritative ledger of the Kore Nation. It
holds the balance-of-record for every movement of value that the platform
is prepared to call final, and it is the ledger against which every other
view in the ecosystem — KoreVault account slices, KoreChain anchor
records, PayLockX trace packs, OmniView Universal Visibility tallies,
regulator handover packs — is expected to reconcile. Every posting it
accepts carries a canonical UETR, a PID / KoreID pair identifying the
originating parties, a corridor classification and a LICK-signed envelope;
postings that arrive without that minimum attestation surface are rejected
at the gateway by `KoreLedgerService` before ever reaching the write path.

The doctrinal discipline of KoreLedger is triple: *dual-entry*, so every
posting pairs a debit and a credit across accounts that together must sum
to zero in the corridor's settlement currency; *forward-chained*, so each
accepted posting carries a SHA-256 hash linking it to its predecessor in
the same account slice, forming an append-only cryptographic chain that
can be replayed from genesis; and *externally anchored*, so every
committed batch is mirrored onto KoreChain inside the sovereign quorum
finality window and further attested onto Bitcoin and Ethereum at the
public-anchor cadence. A posting that cannot be proven through all three
mechanisms is not considered material by the rest of the platform.

KoreLedger does not adjudicate business intent — that is the role of
KoreOrchestrator, KoreVault and the rail-specific modules — but it is the
single source of truth against which intent is measured once value has
moved. Its read surface is a gRPC façade (`KoreLedgerGrpcService`) plus
a UETR search index (`KoreLedgerUetrSearchService`) that lets any
authorised module, auditor or regulator resolve a posting by UETR, PID,
KoreID, corridor or time-window; its write surface is quorum-gated and
LICK-enforced, with no administrative bypass path. In operational terms
KoreLedger is the first module to accept a posting during a settlement
cycle and the last to hand off finality evidence; its uptime is
functionally equivalent to the platform's settlement uptime.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreLedger inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreLedger operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreLedger carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Kore-Authoritative | Balance of record for every posting |
| Dual-Entry Discipline | Debit and credit paired by transfer |
| Forward-Chained | SHA-256 hash-link across every posting |
| KoreChain-Anchored | Every leaf anchored within finality window |
| UETR-Indexed | Deterministic lookup by UETR / PID / KoreID |
| Deterministic Replay | Replay from genesis on demand |

## 3. Scope & Positioning

**KoreLedger is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Kore-Authoritative, Dual-Entry Discipline, Forward-Chained, KoreChain-Anchored, UETR-Indexed, Deterministic Replay |
| Primary flow | Accept → Post → Hash-Link → Anchor → Attest |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreOrchestrator, KoreVault, LICK, RailSync |
| Downstream consumers (authoritative sinks) | KoreChain, KoreReconcile, OmniView, KoreAudit, Sentinel |
| Regulatory classification | Basel III, IFRS 9, ISO 20022 camt.053 |

**KoreLedger is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreLedger is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreLedgerService

**Role.** Authoritative posting-acceptance surface.

Entry point for every dual-entry posting flowing into the ledger. Validates the LICK envelope, the UETR binding, the dual-entry invariant (debit + credit = 0 in the corridor's settlement currency) and the account slice's policy posture before invoking the write path. Rejects with a structured diagnostic on any failure and emits `ledger.posting.denied` on KorePulse.

### 4.2 KoreLedgerGrpcService

**Role.** gRPC façade for downstream modules and operator tooling.

Exposes `Accept`, `Query`, `Prove`, and `Replay` RPCs over mTLS. All queries are KoreID-entitlement gated; replay is quorum-signed and Sentinel-cleared. The façade is the canonical read surface for KoreReconcile, OmniView, PayLockX trace-pack composition and regulator handover packs.

### 4.3 KoreLedgerUetrSearchService

**Role.** Deterministic UETR / PID / KoreID index.

Indexes every posting by UETR, PID, KoreID and corridor timestamp so that any authorised query can resolve a posting in sub-50ms across the full platform history. The index is rebuildable from the hash-linked posting store without external state — a design requirement for disaster-recovery replay.

### 4.4 HashLinkWriter

**Role.** Forward-chain cryptographic writer.

Computes the SHA-256 link between each incoming posting and its predecessor in the same account slice and persists the combined record to the ledger store. Rejects any write that would break the chain (missing predecessor, duplicate sequence, clock skew outside tolerance).

### 4.5 QuorumAnchorDispatcher

**Role.** KoreChain batch-anchor emitter.

Accumulates committed postings into finality-window batches and hands them to KoreChain's validator-mesh anchor pipeline. Every batch is signed by a LICK quorum and assigned a `ChainAnchorId` that KoreLedger retains against each posting for independent proof.

### 4.6 ReplayEngine

**Role.** Genesis-to-epoch deterministic replay.

Rebuilds the ledger state from genesis by re-executing the hash-linked posting log. Used for disaster recovery, for regulator independent-verification exercises and for provenance attestations. Replay invariant: every intermediate hash must reproduce exactly.

### 4.7 AccountSlicePolicyGuard

**Role.** Per-slice posture enforcement.

Consults KoreVault for the target slice's ApoState, restriction posture and Sentinel clearance before the posting is committed. A slice that is not in a posting-eligible state causes the write to be held and surfaced to KoreReconcile as a structured break.

### 4.8 EvidenceEnvelopeRenderer

**Role.** Posting-evidence pack composer.

For every committed posting produces a signed evidence envelope — canonical CBOR body plus LICK signature plus ChainAnchorId plus human-readable PDF companion — for use by PayLockX trace packs, KoreAudit handovers and counterparty statements.

### 4.9 InvisibleForceValidator Hook

**Role.** Cross-module sovereign override gate.

Blocks any posting that would violate an active sovereign override (DeadManSwitch Seize, Sentinel CRIT-1 freeze, KORS.GoLive quiescence). The hook is architectural, not optional; bypass is impossible from inside the posting path.

### 4.10 DriftEmitter

**Role.** OmniView drift-score feeder.

Publishes per-slice balance and hash-chain state to the Universal Visibility plane on a sub-second cadence. Enables OmniView to compute the cross-layer drift score between Core, Kore, Chain, Mirror and UV without polling KoreLedger directly.

### 4.99 Operational Flow

The canonical operational flow of KoreLedger is:

**Accept → Post → Hash-Link → Anchor → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreLedger exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Posting acceptance (gRPC)

```proto
rpc AcceptPosting(PostingEnvelope) returns (PostingReceipt);

message PostingEnvelope {
  string uetr = 1;                 // canonical UETR
  string corridor_id = 2;
  repeated PostingLeg legs = 3;    // debit + credit, must sum to zero
  string settlement_currency = 4;
  LickEnvelope lick = 5;           // signer KoreID + signature
  int64  observed_at_utc_ms = 6;
}

message PostingLeg {
  string account_slice_id = 1;
  string side = 2;                 // "DEBIT" | "CREDIT"
  string amount = 3;               // minor units, fixed-point
  string purpose_code = 4;         // ISO 20022 purpose code
}

message PostingReceipt {
  string posting_id = 1;
  string predecessor_hash = 2;     // SHA-256 forward-chain link
  string this_hash = 3;
  string anchor_id = 4;            // KoreChain anchor batch id
  int64  committed_at_utc_ms = 5;
}
```

### 5.2 UETR search (JSON)

```json
GET /v1/ledger/search?uetr=97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "corridor_id": "ZA-USD-CBPR",
  "postings": [
    {
      "posting_id": "pst_01HQY4X2Z0N6JQ4ZR0M9YX6V8K",
      "committed_at": "2026-04-19T09:12:41.223Z",
      "anchor_id": "kcn_0x4f9a...c1",
      "legs": [
        {"slice": "acct_za_nostro_usd", "side": "DEBIT",  "amount": "5000000000"},
        {"slice": "acct_za_corridor_usd_outbound", "side": "CREDIT", "amount": "5000000000"}
      ]
    }
  ]
}
```

### 5.3 Hash-chain integrity check

```bash
# Verify the forward-chain integrity of a slice from genesis to head.
koreledger verify-slice \
    --slice acct_za_nostro_usd \
    --from genesis \
    --to head \
    --signer-manifest /etc/koreid/signers.yaml

# On success: '0 broken links across N postings; head hash: 0x...'
# On failure: exit 1 with break at posting_id and prior/expected hashes.
```

### 5.4 Replay (admin, quorum-signed)

```bash
koreledger replay \
    --from anchor kcn_0x4f9a...c1 \
    --to head \
    --output /var/evidence/replay/$(date +%s).ndjson \
    --sentinel-clearance $(sentinel clearance --scope replay) \
    --quorum-envelope @/tmp/quorum.jws
```

## 6. Security & Compliance

Security in KoreLedger is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Post-commit alteration of a posting | Forward-chained SHA-256 links + KoreChain anchor + external BTC/ETH attestation; any alteration breaks the chain and the next query fails verification. |
| Tampering | Dual-entry invariant violation | Write path enforces debit + credit = 0 in the corridor settlement currency; violation rejected pre-commit with structured diagnostic. |
| Repudiation | Signer denies authorising a posting | LICK envelope preserves signer KoreID, cert hash and canonical body hash on every accepted posting; forward-chained record prevents later denial. |
| Elevation of Privilege | Administrative bypass to insert an unsigned posting | No administrative write path exists; writes are only possible through KoreLedgerService, which enforces LICK and entitlement unconditionally. |
| Information Disclosure | Leakage of posting details through search index | KoreLedgerUetrSearchService enforces KoreID entitlement on every query; counterparty redaction applied at serialisation per corridor policy. |
| Denial of Service | Posting surge saturating the write pipeline | Per-corridor token-bucket + KEDA scale on queue depth + graceful degradation to held-state break workflow rather than rejection. |
| Spoofing | Forged posting from a compromised downstream module | mTLS + module-identity entitlement + LICK envelope binding; a compromised module still cannot present a valid envelope without the real signer's material. |
| Information Disclosure | Replay exposing historical posting stream | Replay is quorum-signed and Sentinel-cleared; replay output is delivered only to the authorised destination with a time-bound envelope. |

### 6.2 Cryptographic Primitives

- SHA-256 forward-chain on every posting
- BLS threshold signatures for KoreChain anchor batches
- HMAC-SHA256 LICK envelopes on every acceptance
- X.509 signer certificates from KoreID PKI, 15-minute validity
- mTLS TLS 1.3 between modules (ECDHE-ECDSA-AES128-GCM-SHA256)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| Basel III | Regulatory capital postings and reporting |
| IFRS 9 | Expected credit loss postings |
| ISO 20022 camt.053 | Account statement composition from postings |
| SOC 2 Type II | Controls around ledger integrity |
| FIPS 140-3 L3 | HSM-backed key material for LICK and anchor signatures |

### 6.4 Fail-Closed Posture

KoreLedger is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreLedger is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Posting acceptance latency p99 | ≤ 250 ms | accept-to-commit |
| KoreChain anchor commit p99 | ≤ 60 s | commit-to-anchor |
| UETR search latency p99 | ≤ 50 ms | search index |
| Hash-chain integrity | 100% | no broken link tolerated |
| Replay correctness | 100% | genesis-to-epoch determinism |
| Write-path availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Hash-chain break detected.** Halt write path for affected slice; dispatch Sentinel CRIT-2; replay from last valid anchor; quorum-sign repair envelope; resume after two clean cycles.
- **Anchor commit delay > 60s.** Check KoreChain validator mesh health; scale anchor dispatcher if queue-bound; escalate to KORS operations if validator quorum degraded.
- **Posting-rate surge.** Confirm KEDA scale-out on the write pool; if pipeline saturated, engage per-corridor backpressure; inform Sovereign Operator Kore Society Sovereign DAO Cooperative.
- **Slice ApoState mismatch on posting.** Hold posting; surface to KoreReconcile as structured break; drive resolution through KoreOrchestrator compensating saga.
- **Replay divergence from anchored digest.** Invoke CRIT-1 posture; freeze ledger writes; regulator-grade incident pack composed within 2h; governance quorum convened.

### 7.3 Observability Surface

- KorePulse signals: `ledger.posting.accepted`, `ledger.posting.denied`, `ledger.hashchain.break`, `ledger.anchor.committed`.
- Prometheus metrics: `posting_latency_seconds`, `anchor_queue_depth`, `hashchain_verifications_total`, `replay_duration_seconds`.
- Structured JSON logs with UETR, slice id, LICK signer hash, anchor id; debug-level disabled in production.
- OpenTelemetry spans from ingress through commit and anchor; federated in Azure Monitor + Grafana.
- Dashboards: Ledger Health, Anchor Lag, Drift Summary (OmniView feed).

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-posting signed envelope | LICK envelope + anchor id; persisted to append-only store |
| Per-batch KoreChain anchor record | Validator-mesh quorum signature + batch id |
| Per-slice daily state attestation | KoreChain-anchored digest of slice head |
| Replay logs | Per-epoch NDJSON with predecessor-hash chain |
| Regulator handover pack | Composed via KoreAudit on request |

## 8. Deployment Footprint

The production footprint of KoreLedger is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreledger namespace |
| Namespace | koreledger-prod |
| Runtime | .NET 10 (`KoreLedger.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koreledger:v1.0.0-g732e2ae82f1e |
| Replica topology | 12 write / 8 search / 4 anchor-dispatch / 2 replay |
| Resource footprint (per replica) | 4 vCPU / 8Gi per write replica; persistent volume for hash store |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreLedger holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Posting instructions from sovereign ingress |
| KoreOrchestrator | Saga-driven posting dispatch |
| KoreVault | APO advance pre-conditions |
| LICK | LICK envelope verification on every posting |
| RailSync | Canonical APO state authority for slice eligibility |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | Batched anchor commits per finality window |
| KoreReconcile | Five-layer compare input |
| OmniView | UV drift plane feed |
| KoreAudit | Audit-material event ingest |
| Sentinel | Posting-decision signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreLedger. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Kore-Authoritative | A standing sovereign commitment of KoreLedger — balance of record for every posting. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dual-Entry Discipline | A standing sovereign commitment of KoreLedger — debit and credit paired by transfer. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Forward-Chained | A standing sovereign commitment of KoreLedger — sha-256 hash-link across every posting. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain-Anchored | A standing sovereign commitment of KoreLedger — every leaf anchored within finality window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Indexed | A standing sovereign commitment of KoreLedger — deterministic lookup by uetr / pid / koreid. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Replay | A standing sovereign commitment of KoreLedger — replay from genesis on demand. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Accept | A declared step in the canonical operational flow of KoreLedger. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of KoreLedger. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Hash-Link | A declared step in the canonical operational flow of KoreLedger. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreLedger. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreLedger. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreLedger. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korenet-api | A versioned, signed, policy-bound interface with korenet-api. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreLedger falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreLedger is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreLedger is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreLedger operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreLedger produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreledger' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreLedger in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Post-commit alteration of a posting

**Adversary intent.** An actor attempts the following against KoreLedger: post-commit alteration of a posting. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Forward-chained SHA-256 links + KoreChain anchor + external BTC/ETH attestation; any alteration breaks the chain and the next query fails verification.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreledger.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Dual-entry invariant violation

**Adversary intent.** An actor attempts the following against KoreLedger: dual-entry invariant violation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Write path enforces debit + credit = 0 in the corridor settlement currency; violation rejected pre-commit with structured diagnostic.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreledger.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies authorising a posting

**Adversary intent.** An actor attempts the following against KoreLedger: signer denies authorising a posting. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LICK envelope preserves signer KoreID, cert hash and canonical body hash on every accepted posting; forward-chained record prevents later denial.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreledger.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreLedger from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreLedger. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreLedger over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Accept.**

KoreLedger performs the `accept` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Post.**

KoreLedger performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Hash-Link.**

KoreLedger performs the `hash-link` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Anchor.**

KoreLedger performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KoreLedger performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreLedger are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-LDG-01 | Silent hash-chain break | Catastrophic | Forward-chain verification on every write + KoreChain anchor proof; residual Low. |
| RR-LDG-02 | Dual-entry invariant breach | Catastrophic | Acceptance-time validator + write-path contract; residual Low. |
| RR-LDG-03 | Anchor-dispatch lag | High | HPA + DR sibling + manual escalation envelope; residual Medium. |
| RR-LDG-04 | Replay determinism drift | High | Deterministic contracts + replay regression suite pre-release; residual Low. |
| RR-LDG-05 | UETR-index inconsistency | Medium | Index rebuildable from hash store; periodic cross-check; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Posting latency | ≤ 250 ms p99 | accept-to-anchor |
| Hash-chain integrity | 100% | every leaf forward-linked |
| Replay time | ≤ 4 h | from genesis to current epoch |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- IFRS 9 — Financial Instruments (ECL measurement)
- Basel III — Regulatory capital framework
- BCBS 239 — Principles for effective risk data aggregation
- SOC 2 Type II — Controls over ledger integrity
- ISO 20022 camt.053.001.10 — Account statement composition
- NIST FIPS 180-4 — SHA-256
- IETF RFC 9380 — BLS signatures
- ISO 27037 — Digital evidence chain of custody
- KoreNet internal: `KoreLedger.Module/Services/KoreLedgerService.cs`, `KoreLedgerGrpcService.cs`, `KoreLedgerUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-027.*
