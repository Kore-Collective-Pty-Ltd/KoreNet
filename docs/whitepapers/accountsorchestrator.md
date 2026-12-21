# AccountsOrchestrator — Sovereign parallel account-orchestration engine — synchronises the Kore Nation chart of accounts across every connected bank under fail-closed delta governance

**Publication.** KN-WP-060 · Core Platform · Account Orchestration
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

AccountsOrchestrator is the sovereign parallel account-orchestration
engine of the Kore Nation. It is the single module authorised to
reconcile, post and anchor the ledger deltas that arrive from every
connected bank — domestic, correspondent and cross-border — under the
Kore Nation's sovereign chart of accounts. No bank-side movement
reaches the sovereign ledger without traversing this module, and no
delta is posted that has not first been reconciled against the
bank-side statement, the KoreLedger balance, the KoreChain anchor and
the Sentinel incident surface. The module is the single fail-closed
frontier between the bank-side view of the world and the sovereign
view of the world.

The orchestrator's architecture is built around a bulkheaded parallel
worker pool. Each connected bank is served by a dedicated worker
cohort; a worker cohort that slows, fails or posts unreconciled
deltas does not block the other cohorts, and the pool's saturation
is surfaced continuously to KorePulse. Each worker cohort pulls
deltas through the BankConnectorService, composes a per-delta
reconciliation envelope against the bank-side statement and the
KoreLedger state, stamps the envelope with a LICK HMAC-SHA256 seal,
anchors the envelope on KoreChain and only then releases the posting
to the sovereign ledger. A delta that cannot be reconciled is held;
the hold is opened as a Sentinel incident and escalated through the
sovereign operator quorum — it is not silently retried, it is not
silently skipped, it is not silently papered over.

AccountsOrchestrator is paired with KoreLedger (posting surface),
KoreReconcile (reconciliation envelope), KoreChain (delta anchor),
Sentinel (incident escalation), CorridorManagement (corridor posture)
and NostroManagement (correspondent coverage). It operates under the
Kore Society Sovereign DAO Cooperative's account-orchestration
mandate, with the Sovereign Operator accountable for reconciliation
integrity, posting discipline and KoreChain anchor continuity. Every
posted delta carries its originating bank, its connector, its
reconciliation hash and its worker cohort — the delta is fully
traceable across the sovereign ledger and across the bank-side view.

This white paper defines, in sovereign institutional terms, the constitutional role of AccountsOrchestrator inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *AccountsOrchestrator operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

AccountsOrchestrator carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Parallel Worker Pool | Bulkheaded workers per connector, no cross-tenant blocking |
| Delta-Only Posting | Only reconciled deltas reach the ledger |
| Fail-Closed Reconciliation | Unreconciled deltas halt, never drift silently |
| Bank-Side Connectors | Uniform surface across every registered bank |
| Evidence Retention | Per-delta evidence envelope retained for audit |
| APO Progression | Every account posting progresses VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE |
| KoreChain Anchor | Every reconciled delta anchored on KoreChain |

## 3. Scope & Positioning

**AccountsOrchestrator is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Parallel Worker Pool, Delta-Only Posting, Fail-Closed Reconciliation, Bank-Side Connectors, Evidence Retention, APO Progression, KoreChain Anchor |
| Primary flow | Poll → Delta → Reconcile → Post → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOrchestrator, KoreOracle, LICK, CorridorManagement |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreReconcile, KoreChain, KoreAudit, Sentinel, NostroManagement |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, BCBS 239, SARB Directive NPS 1 / 2 |

**AccountsOrchestrator is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

AccountsOrchestrator is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 AccountsOrchestrator

**Role.** Authoritative parallel orchestrator.

Coordinates the parallel worker pool, tracks per-connector cohort health and dispatches deltas through the reconcile-then-post pipeline. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/AccountsOrchestrator.cs`.

### 4.2 ParallelWorkerPool

**Role.** Bulkheaded worker cohorts.

Holds a dedicated cohort of workers per connected bank — ingest, reconcile, post, anchor, verify — and bulkheads any cohort that slows, fails or posts unreconciled deltas. Saturation is surfaced to KorePulse continuously. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/ParallelWorkerPool.cs`.

### 4.3 DeltaProcessor

**Role.** Per-delta reconciliation composer.

Composes the reconciliation envelope — bank statement slice, KoreLedger balance slice, hash-linked to the prior reconciled delta — and drives the envelope through the sovereign reconciliation gate. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/DeltaProcessor.cs`.

### 4.4 BankConnectorService

**Role.** Bank-side connector surface.

Owns the uniform connector surface across every registered bank — MT940 / CAMT / API pulls, push endpoints, file drops. Lives in `KoreNet.AccountsOrchestrator.Module/Connectors/BankConnectorService.cs` and holds per-bank credentials under KoreVault.

### 4.5 LedgerSyncService

**Role.** KoreLedger posting binder.

Posts reconciled deltas to KoreLedger under the sovereign chart of accounts, keyed by UETR and by worker cohort. Holds a posting that does not balance and opens a Sentinel incident; the posting is never silently retried.

### 4.6 KoreChainAnchorService

**Role.** KoreChain delta anchor.

Anchors every reconciled delta on KoreChain within the sovereign anchor window; the anchor hash is the consumer-facing evidence handle. Couples to KoreChain's anchor surface and refuses the posting if the anchor cannot be written.

### 4.7 LickSigningService

**Role.** HMAC-SHA256 envelope sealer.

Applies the LICK HMAC-SHA256 seal to every reconciliation envelope and to every posting record. Seals use the sovereign master LICK key pulled from koreconfigsa and rotated under the sovereign key-rotation doctrine.

### 4.8 KycGatingService

**Role.** Counterparty KYC gate.

Holds a delta whose counterparty is not KoreID-bound under the corridor's KYC envelope; unbound deltas are escalated to Sentinel. Couples to KoreID's identity surface.

### 4.9 LiquidityPoolService

**Role.** Corridor liquidity-pool surface.

Surfaces per-corridor liquidity pool state to KorePulse continuously and holds a delta that would breach the corridor's liquidity envelope. Couples to CorridorManagement's corridor posture.

### 4.10 EvidenceIngestionService

**Role.** Per-delta evidence envelope composer.

Composes the per-delta evidence envelope — statement slice, reconcile envelope, posting hash, anchor hash, LICK seal — and hands it to KoreAudit under the sovereign retention class. Lives in `KoreNet.AccountsOrchestrator.Module/Services/EvidenceIngestionService.cs`.

### 4.11 FacilityRequestService

**Role.** Counterparty facility request binder.

Binds a counterparty's facility request against the sovereign facility matrix and holds the request under the corridor's facility envelope; facility requests that cross the envelope are escalated for sovereign operator review.

### 4.99 Operational Flow

The canonical operational flow of AccountsOrchestrator is:

**Poll → Delta → Reconcile → Post → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

AccountsOrchestrator exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Reconcile and post a bank delta (gRPC)

```proto
rpc IngestDelta(DeltaRequest) returns (DeltaReceipt);
rpc ReconcileDelta(ReconcileRequest) returns (ReconcileReceipt);
rpc PostDelta(PostRequest) returns (PostReceipt);

message DeltaRequest {
  string bank_kid = 1;                             // KoreID of the registered bank
  string connector_id = 2;                         // BankConnectorService registered connector
  string statement_slice_hash = 3;                 // SHA-256 of the statement slice
  bytes statement_payload = 4;                     // MT940 / CAMT / API delta envelope
}

message DeltaReceipt {
  string delta_id = 1;                             // UUIDv4 delta identifier
  string bank_kid = 2;
  string connector_id = 3;
  string ingest_hash = 4;
  google.protobuf.Timestamp ingested_at = 5;
}

message ReconcileRequest {
  string delta_id = 1;
  string ledger_balance_hash = 2;                 // KoreLedger balance slice
  string prior_anchor = 3;                        // hash-chain link to prior reconciled delta
}

message ReconcileReceipt {
  string delta_id = 1;
  string reconciliation_hash = 2;
  string lick_seal = 3;
  ReconcileOutcome outcome = 4;                    // RECONCILED | HELD | UNRECONCILED
  google.protobuf.Timestamp reconciled_at = 5;
}

message PostReceipt {
  string delta_id = 1;
  string posting_hash = 2;
  string anchor_block = 3;
  google.protobuf.Timestamp posted_at = 4;
}
```

### 5.2 Per-bank connector provisioning (JSON)

```json
POST /v1/accounts/connector
Authorization: Bearer <sovereign-operator-quorum-token>

{
  "bank_kid": "kid:bank_za_standardbank_sbzaza",
  "connector_id": "conn_za_sb_mt940_prod",
  "connector_type": "MT940_FTPS",
  "endpoint": "ftps://sb.standardbank.co.za/kore/mt940",
  "certificate_fingerprint": "sha256:4b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e",
  "vault_credential_handle": "kv://korevault/za/sb/mt940_creds",
  "poll_interval_seconds": 60,
  "kyc_envelope_ref": "corridor://kn-zar-za/kyc/sb_retail",
  "quorum_signatures": [
    {"signer_kid": "kid:sa_ops_a", "sig": "bls:0x2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a8c0e2b4d6f0a2c4e6b8d0f3a5c7e"},
    {"signer_kid": "kid:sa_ops_b", "sig": "bls:0x9e0a2c4b6d8f1e3c5a7b9d0f2c4e6a8b0c2d4f6e8a0c2b4d6f8a0c2e4b6d8f0a"}
  ]
}
```

### 5.3 Delta lookup by bank and UETR (CLI)

```bash
accounts-orchestrator search-delta \
    --bank kid:bank_za_standardbank_sbzaza \
    --uetr 3c5f7a0b2d4e6a8c0b2d4f6e8a0c2b4d6f8a \
    --include-reconciliation \
    --include-anchor \
    --report /var/evidence/accounts/delta_lookup.json
```

## 6. Security & Compliance

Security in AccountsOrchestrator is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered bank statement before reconciliation | Bank statements are canonical-hashed at ingest by the BankConnectorService and rehashed by DeltaProcessor; any alteration produces a different hash and fails the reconciliation envelope. |
| Spoofing | Forged bank connector response | Every connector uses mutual-TLS with a pinned certificate bound to the registered bank and authenticates with bank-scoped credentials retained in KoreVault; forged responses fail the handshake. |
| Repudiation | Bank denies a posted delta | The per-delta evidence envelope retains the bank-side statement slice, the canonical reconciliation hash, the LICK seal and the KoreChain anchor; repudiation requires producing an alternative anchored record. |
| Information Disclosure | Leak of bank-side balance state | Bank-side balance state is lens-scoped to the sovereign operator quorum and the bank's own KoreID-bound lens; cross-lens reads are denied by KoreVault and by the sovereign retention-class policy. |
| Elevation of Privilege | Attempt to post an unreconciled delta | DeltaProcessor fail-closes on any delta that cannot be reconciled against the bank statement and the KoreLedger balance; posting is mechanically impossible without the reconciliation envelope. |
| Denial of Service | Connector flood against a bank worker cohort | Worker cohorts are bulkheaded per bank with KEDA-driven scaling; a flooded cohort does not block other cohorts and is escalated through Sentinel for operator attention. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every reconciliation envelope
- SHA-256 canonical hash on every reconciled delta anchored on KoreChain
- TLS 1.3 mutual authentication on every bank connector endpoint
- KoreID signatures on every KYC-gated delta under the KycGatingService
- Envelope pinning on the bank-side connector certificate

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality for reconciled deltas |
| BCBS 239 | Risk-data aggregation for consolidated account state |
| SARB Directive NPS 1 / 2 | Domestic and cross-border account integrity |
| POPIA / GDPR Article 5 | Minimisation of processing on bank-side customer data |
| ISO 27001 Annex A.9 / A.13 | Access control and communications security |
| SOC 2 Type II | Account-orchestration controls |
| FATF Recommendation 16 | Originator / beneficiary wire information on cross-border deltas |

### 6.4 Fail-Closed Posture

AccountsOrchestrator is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

AccountsOrchestrator is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Delta reconciliation p95 | ≤ 1.2 s | bank statement → reconciled delta |
| Posting accuracy | 100% | no posted delta without reconciliation |
| Worker-pool saturation | ≤ 70% | peak parallel worker utilisation |
| Anchor continuity | 100% | every reconciled delta anchored |
| Evidence retention | 7 years | per-delta evidence retention class |

### 7.2 Runbook Triggers

- **Reconciliation break.** DeltaProcessor cannot reconcile a delta against the bank statement and the KoreLedger balance; the delta is held; a Sentinel incident opens; KoreReconcile runs a break-MTTR workflow; the sovereign operator quorum reviews; the delta is reconciled or unwound under a signed remediation envelope.
- **Connector failure.** BankConnectorService cannot reach a registered bank endpoint; the bank's worker cohort is quiesced; the failure is escalated through Sentinel; the cohort resumes once the connector is restored. Other cohorts are unaffected under the bulkhead.
- **Unknown counterparty on a delta.** KycGatingService cannot bind a delta's counterparty to a KoreID identity; the delta is held; Cases.SA opens a case; the counterparty is onboarded under the corridor's KYC envelope or the delta is unwound under a signed unwind envelope.
- **Worker-pool saturation.** ParallelWorkerPool crosses its saturation envelope; KEDA scales up additional workers; saturation is surfaced to KorePulse continuously; a persistent saturation opens a Sentinel incident for operator review.
- **Liquidity-pool breach.** LiquidityPoolService detects a corridor liquidity breach; incoming deltas against the corridor are held; CorridorManagement issues a liquidity replenishment under a quorum-signed envelope; deltas resume under the refreshed liquidity envelope.

### 7.3 Observability Surface

- KorePulse signals: `accounts.delta.ingested`, `accounts.delta.reconciled`, `accounts.delta.posted`, `accounts.delta.anchored`, `accounts.delta.held`, `accounts.cohort.saturated`.
- Metrics: `reconciliation_latency_ms`, `posting_accuracy_pct`, `worker_saturation_pct`, `anchor_continuity_pct`, `held_delta_count`.
- Traces: poll → delta → reconcile → post → anchor → attest.
- Dashboards: Bank Cohort Health, Reconciliation Funnel, Worker-Pool Saturation, Held-Delta Queue, Anchor Continuity.
- Per-delta UETR and bank-cohort identifier in structured logs across ingest, reconcile, post and anchor.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-delta reconciliation envelope | LICK-sealed reconciliation record |
| Bank statement slice | Bank-side statement retained for audit |
| Posting hash | KoreChain-anchored posting record |
| KoreChain anchor | Per-delta anchor record |

## 8. Deployment Footprint

The production footprint of AccountsOrchestrator is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — accountsorchestrator namespace |
| Namespace | accountsorchestrator-prod |
| Runtime | .NET 10 (`KoreNet.AccountsOrchestrator.Module.csproj`) |
| Container image | kmsacr.azurecr.io/accountsorchestrator:v1.0.0-g96db4457dc6c |
| Replica topology | 1 orchestrator (singleton) / 8 per-bank-ingest / 8 delta-processor / 6 ledger-sync / 4 korechain-anchor / 2 evidence-ingestion |
| Resource footprint (per replica) | 4 vCPU / 8Gi per worker cohort; NVMe-backed PV for the per-bank delta tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

AccountsOrchestrator holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | KYC gating for counterparty on each delta |
| KoreVault | Bank-connector credential custody and evidence retention |
| KoreOrchestrator | Connector registration surface |
| KoreOracle | Reference rates for cross-currency deltas |
| LICK | Reconciliation envelope sealing |
| CorridorManagement | Corridor posture + liquidity envelope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Posted delta sink |
| KoreReconcile | Reconciliation envelope retention |
| KoreChain | Per-delta anchor |
| KoreAudit | Per-delta evidence retention |
| Sentinel | Reconciliation-break incident |
| NostroManagement | Correspondent-coverage surface |
| PaymentFinality | Crystallisation on reconciled deltas |
| OmniView | Bank-cohort posture lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of AccountsOrchestrator. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Parallel Worker Pool | A standing sovereign commitment of AccountsOrchestrator — bulkheaded workers per connector, no cross-tenant blocking. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Delta-Only Posting | A standing sovereign commitment of AccountsOrchestrator — only reconciled deltas reach the ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Reconciliation | A standing sovereign commitment of AccountsOrchestrator — unreconciled deltas halt, never drift silently. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Bank-Side Connectors | A standing sovereign commitment of AccountsOrchestrator — uniform surface across every registered bank. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Retention | A standing sovereign commitment of AccountsOrchestrator — per-delta evidence envelope retained for audit. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| APO Progression | A standing sovereign commitment of AccountsOrchestrator — every account posting progresses visible → dependable → available → spendable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchor | A standing sovereign commitment of AccountsOrchestrator — every reconciled delta anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Poll | A declared step in the canonical operational flow of AccountsOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Delta | A declared step in the canonical operational flow of AccountsOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of AccountsOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of AccountsOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of AccountsOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within AccountsOrchestrator. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korereconcile | A versioned, signed, policy-bound interface with korereconcile. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by AccountsOrchestrator falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in AccountsOrchestrator is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

AccountsOrchestrator is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

AccountsOrchestrator operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by AccountsOrchestrator produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'accountsorchestrator' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by AccountsOrchestrator in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered bank statement before reconciliation

**Adversary intent.** An actor attempts the following against AccountsOrchestrator: altered bank statement before reconciliation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Bank statements are canonical-hashed at ingest by the BankConnectorService and rehashed by DeltaProcessor; any alteration produces a different hash and fails the reconciliation envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.accountsorchestrator.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged bank connector response

**Adversary intent.** An actor attempts the following against AccountsOrchestrator: forged bank connector response. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every connector uses mutual-TLS with a pinned certificate bound to the registered bank and authenticates with bank-scoped credentials retained in KoreVault; forged responses fail the handshake.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.accountsorchestrator.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Bank denies a posted delta

**Adversary intent.** An actor attempts the following against AccountsOrchestrator: bank denies a posted delta. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** The per-delta evidence envelope retains the bank-side statement slice, the canonical reconciliation hash, the LICK seal and the KoreChain anchor; repudiation requires producing an alternative anchored record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.accountsorchestrator.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing AccountsOrchestrator from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in AccountsOrchestrator. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to AccountsOrchestrator over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Poll.**

AccountsOrchestrator performs the `poll` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Delta.**

AccountsOrchestrator performs the `delta` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Reconcile.**

AccountsOrchestrator performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Post.**

AccountsOrchestrator performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

AccountsOrchestrator performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for AccountsOrchestrator are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-AO-01 | Unreconciled delta posted to KoreLedger | Catastrophic | DeltaProcessor fail-closes on any unreconciled delta; LedgerSyncService refuses posting without the reconciliation hash; residual Low. |
| RR-AO-02 | Bank-side connector compromise | High | Mutual-TLS + pinned-certificate + credentials held in KoreVault; compromise surfaces as a handshake failure and is escalated through Sentinel; residual Low. |
| RR-AO-03 | Worker-cohort flood across tenants | Medium | ParallelWorkerPool bulkheads cohorts per bank; KEDA-driven scaling; cross-tenant blocking is mechanically impossible; residual Low. |
| RR-AO-04 | KYC-gate bypass on a new counterparty | High | KycGatingService holds deltas whose counterparty is not KoreID-bound; bypass is mechanically impossible; residual Low. |
| RR-AO-05 | Liquidity-pool envelope breach | Medium | LiquidityPoolService surfaces per-corridor pool state continuously; breach holds further deltas and escalates through Sentinel; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Delta reconciliation p95 | ≤ 1.2 s | bank statement → reconciled delta |
| Posting accuracy | 100% | no posted delta without reconciliation |
| Worker-pool saturation | ≤ 70% | peak parallel worker utilisation |
| Evidence retention | 7 years | per-delta evidence retention class |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality for reconciled deltas
- BCBS 239 — Risk-data aggregation for consolidated account state
- SARB Directive NPS 1 / 2 — Domestic account integrity
- POPIA / GDPR Article 5 — Minimisation of processing on bank-side customer data
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- SOC 2 Type II — Account-orchestration controls
- FATF Recommendation 16 — Originator and beneficiary wire information
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/AccountsOrchestrator.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/ParallelWorkerPool.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/DeltaProcessor.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Connectors/BankConnectorService.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/LedgerSyncService.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/KoreChainAnchorService.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/LickSigningService.cs`
- KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/KycGatingService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-060.*
