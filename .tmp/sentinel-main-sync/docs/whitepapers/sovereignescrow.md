# SovereignEscrow — Sovereign-grade quorum-release escrow for high-value and contingent settlement

**Publication.** KN-WP-043 · Core Platform · Settlement Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

SovereignEscrow is the sovereign-grade escrow primitive of the
Kore Nation. It is distinct from the lighter Escrow module — where
Escrow provides short-horizon, single-beneficiary custody for
routine payment workflows, SovereignEscrow is reserved for
high-value, contingent and multi-party settlements where release
must be gated by a sovereign quorum, where condition evidence
must be reproducible, and where tamper-evidence must survive
independent audit. Every lock, witness attestation, condition
evaluation and release transition is anchored on KoreChain.

A SovereignEscrow lock is a two-party (or n-party) custody
envelope with a structured condition predicate. Conditions are
expressed against signed evidence classes — regulator attestation,
oracle-price envelopes, external confirmation receipts, time
windows, corridor posture — never against opaque flags. When
conditions evaluate true, the release envelope is composed and
signed by a sovereign quorum (typically a subset of the Kore
Society's Treasury and Operations cohorts); when they evaluate
false for the hold window, a quorum-signed unwind returns value
to the originator. A release cannot be issued without a
reproducible evidence envelope.

SovereignEscrow is paired with KoreVault (key custody),
KoreLedger (posting), KoreChain (anchoring), KoreID (quorum-signer
identity), Sentinel (incident escalation), LICK (envelope
sealing) and PaymentFinality (settlement crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
treasury mandate, with the Sovereign Operator accountable for
escrow integrity, release discipline and evidence retention.

This white paper defines, in sovereign institutional terms, the constitutional role of SovereignEscrow inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *SovereignEscrow operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

SovereignEscrow carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Quorum Release | m-of-n sovereign signer envelope on release |
| Condition Evidence | Every release backed by signed evidence |
| Atomic Coupling | Release coupled to atomic settlement primitive |
| Tamper-Evident Custody | Vault-backed key material, hash-linked |
| Deterministic Replay | Full escrow lifecycle replayable |
| KoreChain-Anchored | Every state transition anchored |

## 3. Scope & Positioning

**SovereignEscrow is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Quorum Release, Condition Evidence, Atomic Coupling, Tamper-Evident Custody, Deterministic Replay, KoreChain-Anchored |
| Primary flow | Lock → Witness → Evaluate → Release → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOracle, Sentinel, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, PaymentFinality, RegulatoryGateway, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, UNCITRAL Model Law on Secured Transactions, SOC 2 Type II |

**SovereignEscrow is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

SovereignEscrow is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SovereignEscrowService

**Role.** Authoritative escrow orchestrator.

Admits lock requests, composes custody envelopes, holds value against conditions and drives the release or unwind flow. Lives in `SovereignEscrow.Module/Services/SovereignEscrowService.cs`.

### 4.2 LockComposer

**Role.** Custody envelope composer.

Composes the lock envelope — participants, value, condition predicate, hold window, quorum policy — as canonical JSON, hashes the envelope and persists it against the originator's custody lattice.

### 4.3 WitnessRegistry

**Role.** Signed-witness attestation registry.

Admits and verifies signed witness envelopes from external attesters — regulators, notaries, oracle feeds — each attestation bound to a KoreID signature and anchored on KoreChain on admission.

### 4.4 ConditionEvaluator

**Role.** Evidence-backed predicate evaluator.

Evaluates the lock's predicate against the current evidence envelope — oracle prints, witness attestations, time windows, corridor posture. Evaluation is deterministic and reproducible from the evidence chain.

### 4.5 QuorumReleaseEnvelope

**Role.** Sovereign-quorum release envelope.

Collects m-of-n signatures from the sovereign signer set when the condition predicate evaluates true, sealed by LICK HMAC-SHA256. A release cannot be issued without a complete quorum envelope.

### 4.6 UnwindController

**Role.** Hold-window expiry controller.

On condition-false evaluation at hold-window close, composes the unwind envelope under quorum signature and returns value to the originator; the unwind is posted to KoreLedger as a single atomic reversal.

### 4.7 AtomicSettlementBinder

**Role.** Atomic-settlement hook.

Binds release and unwind to the atomic-settlement primitive so both legs — the escrow value movement and the counterparty confirmation — crystallise together or neither does. Partial settlement is not a permissible state.

### 4.8 EscrowAuditor

**Role.** Deterministic replay surface.

Exposes a replay surface that reconstructs the lock's state machine from the lock envelope plus the signed evidence chain; the replay output is itself hashable and anchorable for regulator review.

### 4.9 ChainAnchorRelay

**Role.** KoreChain anchor dispatcher.

Anchors every state transition — lock, witness, release, unwind, reopen — to KoreChain within the configured anchor window, with BLS-threshold quorum over the anchor payload.

### 4.99 Operational Flow

The canonical operational flow of SovereignEscrow is:

**Lock → Witness → Evaluate → Release → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

SovereignEscrow exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Compose a sovereign lock (gRPC)

```proto
rpc OpenLock(LockRequest) returns (LockReceipt);

message LockRequest {
  string lock_id = 1;
  repeated Participant parties = 2;    // originator / beneficiary / guarantor
  Money value = 3;
  string condition_predicate = 4;      // canonical JSON
  google.protobuf.Timestamp hold_until = 5;
  QuorumPolicy release_quorum = 6;     // m-of-n sovereign signer set
}

message LockReceipt {
  string lock_id = 1;
  string envelope_hash = 2;
  string anchor_block = 3;
  google.protobuf.Timestamp locked_at = 4;
}
```

### 5.2 Release on condition-true (JSON)

```json
POST /v1/sovereignescrow/release
Authorization: Bearer <governance-quorum-token>

{
  "lock_id": "se_2026q2_7a0c1e8b2f34",
  "condition_evidence": [
    {"kind": "ORACLE_TICK", "handle": "oracle://FX/ZAR-USD/2026-04-19T13:45:00Z", "hash": "0x8f3c..."},
    {"kind": "WITNESS", "attestor_kid": "kid:za_notary_1", "hash": "0x22ab..."}
  ],
  "quorum_signatures": [
    {"signer_kid": "kid:treasury_a", "sig": "bls:0x4b8c..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0x90d4..."},
    {"signer_kid": "kid:operations_a", "sig": "bls:0xfe0a..."}
  ]
}
```

### 5.3 Replay lock lifecycle (CLI)

```bash
sovescrow replay \
    --lock se_2026q2_7a0c1e8b2f34 \
    --from-anchor 0x4c9b... \
    --report /var/evidence/sovescrow/replay.json
```

## 6. Security & Compliance

Security in SovereignEscrow is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Alteration of lock envelope after admission | Lock envelope is hashed and anchored on KoreChain at admission; any alteration produces a different hash and fails replay. |
| Spoofing | Forged witness attestation | Witness attestations are KoreID-bound with channel-scoped keying; unbound attestations fail the WitnessRegistry admission check. |
| Information Disclosure | Leak of condition predicate to counterparty | Predicate material is sealed per participant lens; cross-lens reads are denied by KoreVault scope. |
| Repudiation | Counterparty denies a quorum-signed release | Release envelope is m-of-n signed, LICK-sealed and KoreChain-anchored; repudiation requires breaking BLS threshold, which the quorum policy prevents. |
| Elevation of Privilege | Attempted release without quorum | QuorumReleaseEnvelope fails closed on any incomplete signer set; the underlying settlement primitive refuses a partial-quorum release. |
| Denial of Service | Spam of witness attestations | WitnessRegistry enforces per-witness rate limits and per-lock attestation caps; excess traffic is shed before signature verification. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on sovereign quorum release envelopes
- HMAC-SHA256 LICK envelopes on lock, release and unwind packs
- SHA-256 canonical hash on every state transition anchored on KoreChain
- Vault-backed key custody for participant signing material (KoreVault)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| UNCITRAL Model Law on Secured Transactions | Custody of intangible assets |
| SOC 2 Type II | Custody controls and evidence retention |
| ISO 27001 A.10 / A.18 | Cryptography and compliance |
| POPIA / GDPR Art. 6(1)(c) | Processing for compliance with legal obligations |

### 6.4 Fail-Closed Posture

SovereignEscrow is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

SovereignEscrow is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Release latency p99 | ≤ 12 s | quorum-seal to settlement |
| Quorum success | ≥ 99.97% | first-pass quorum collection |
| Escrow drift | 0 | no silent value change in lock |
| Unwind latency p95 | ≤ 30 s | hold-window close to return |
| Replay determinism | 100% | lock replay produces identical state |

### 7.2 Runbook Triggers

- **Quorum incomplete.** One or more quorum signers fail to submit; signer refresh paged; QuorumReleaseEnvelope holds open until threshold is met or the hold window expires.
- **Condition-evidence gap.** Oracle feed or witness attestation missing at evaluation; ConditionEvaluator returns `EVIDENCE_GAP`; evaluation re-runs on the next refresh; hold-window extends if policy permits.
- **Atomic-settlement partial.** One leg of an atomic release / unwind partially settles; sovereign incident opens; state rewound to the pre-release anchor; release recomposed after remediation.
- **Participant withdrawal.** Participant requests mid-lock withdrawal; quorum-signed unwind issued on condition-mutual; value returned; lock retired.

### 7.3 Observability Surface

- KorePulse signals: `escrow.locked`, `escrow.witness.admitted`, `escrow.condition.true`, `escrow.condition.false`, `escrow.released`, `escrow.unwound`.
- Metrics: `release_latency_ms`, `quorum_completion_rate`, `witness_attestation_count`, `hold_window_utilisation`.
- Traces: lock → witness → evaluate → seal → release (or unwind) → anchor.
- Dashboards: Escrow Lifecycle, Quorum Health, Condition Health, Anchor Backlog.
- Per-lock hash and participant KoreIDs in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-lock envelope hash | Immutable lock record |
| Per-witness attestation | KoreID-bound external evidence |
| Per-release quorum envelope | m-of-n sovereign-quorum seal |
| Per-transition KoreChain anchor | Anchored lifecycle chain |

## 8. Deployment Footprint

The production footprint of SovereignEscrow is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — sovereignescrow namespace |
| Namespace | sovereignescrow-prod |
| Runtime | .NET 10 (`SovereignEscrow.Module.csproj`) |
| Container image | kmsacr.azurecr.io/sovereignescrow:v1.0.0-g407942e17046 |
| Replica topology | 4 lock / 4 witness / 4 evaluator / 2 release / 2 unwind |
| Resource footprint (per replica) | 4 vCPU / 8Gi per replica; HSM-backed pod for quorum signing |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

SovereignEscrow holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Participant + quorum-signer identity |
| KoreVault | Key custody + evidence retention |
| KoreOracle | Condition-predicate evidence (price / rate / list) |
| Sentinel | Incident escalation on partial-settlement |
| LICK | Release / unwind envelope sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Lock / release / unwind posting |
| KoreChain | Lifecycle anchoring |
| PaymentFinality | Crystallisation coupling |
| RegulatoryGateway | Regulator disclosure on sovereign-escrow events |
| OmniView | Sovereign-escrow lifecycle badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of SovereignEscrow. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Quorum Release | A standing sovereign commitment of SovereignEscrow — m-of-n sovereign signer envelope on release. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Condition Evidence | A standing sovereign commitment of SovereignEscrow — every release backed by signed evidence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Coupling | A standing sovereign commitment of SovereignEscrow — release coupled to atomic settlement primitive. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tamper-Evident Custody | A standing sovereign commitment of SovereignEscrow — vault-backed key material, hash-linked. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Replay | A standing sovereign commitment of SovereignEscrow — full escrow lifecycle replayable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain-Anchored | A standing sovereign commitment of SovereignEscrow — every state transition anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Lock | A declared step in the canonical operational flow of SovereignEscrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Witness | A declared step in the canonical operational flow of SovereignEscrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evaluate | A declared step in the canonical operational flow of SovereignEscrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of SovereignEscrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of SovereignEscrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within SovereignEscrow. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by SovereignEscrow falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in SovereignEscrow is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

SovereignEscrow is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

SovereignEscrow operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by SovereignEscrow produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'sovereignescrow' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by SovereignEscrow in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Alteration of lock envelope after admission

**Adversary intent.** An actor attempts the following against SovereignEscrow: alteration of lock envelope after admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Lock envelope is hashed and anchored on KoreChain at admission; any alteration produces a different hash and fails replay.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereignescrow.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged witness attestation

**Adversary intent.** An actor attempts the following against SovereignEscrow: forged witness attestation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Witness attestations are KoreID-bound with channel-scoped keying; unbound attestations fail the WitnessRegistry admission check.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereignescrow.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of condition predicate to counterparty

**Adversary intent.** An actor attempts the following against SovereignEscrow: leak of condition predicate to counterparty. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Predicate material is sealed per participant lens; cross-lens reads are denied by KoreVault scope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereignescrow.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing SovereignEscrow from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in SovereignEscrow. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to SovereignEscrow over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Lock.**

SovereignEscrow performs the `lock` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Witness.**

SovereignEscrow performs the `witness` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Evaluate.**

SovereignEscrow performs the `evaluate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

SovereignEscrow performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

SovereignEscrow performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for SovereignEscrow are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SES-01 | Quorum compromise of signer set | Catastrophic | BLS threshold + signer-set rotation + KoreVault custody + Sentinel posture; residual Low. |
| RR-SES-02 | Condition-evidence forgery | High | WitnessRegistry KoreID bind + oracle anchor + deterministic replay; residual Low. |
| RR-SES-03 | Hold-window misconfiguration | High | Governance-approved hold-window policy + default-unwind envelope; residual Medium. |
| RR-SES-04 | Atomic-settlement partial on release | High | AtomicSettlementBinder + incident escalation + rollback anchor; residual Medium. |
| RR-SES-05 | Participant-withdrawal dispute | Medium | Condition-mutual unwind + audit replay + regulator disclosure; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Release latency p99 | ≤ 12 s | quorum-seal to settlement |
| Quorum success | ≥ 99.97% | first-pass quorum collection |
| Escrow drift | 0 | no silent value change in lock |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- UNCITRAL Model Law on Secured Transactions
- SOC 2 Type II — Custody controls and evidence retention
- ISO 27001 Annex A.10 / A.18 — Cryptography and compliance
- POPIA / GDPR Article 6(1)(c) — Processing for legal obligations
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- KoreNet internal: `SovereignEscrow.Module/Services/SovereignEscrowService.cs`
- KoreNet internal: `KoreVault.Module` — key custody + evidence retention

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-043.*
