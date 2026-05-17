# KoreOrch — Sovereign workflow orchestrator for cross-module payment and settlement sagas

**Publication.** KN-WP-070 · Core Platform · Orchestration
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreOrch is the sovereign workflow orchestrator of the Kore
Nation. It is the authoritative module for composing, advancing
and crystallising the cross-module payment and settlement sagas
that knit together KoreLedger, PaymentFinality, RTGSConnector,
SettlementClearing, KoreNow and the rail estate. Every saga is
admitted through KoreOrch with a deterministic UETR, staged
against a quorum-signed saga plan, dispatched to the participating
modules under that plan, observed for drift, compensated when a
leg fails, and closed to PaymentFinality for crystallisation.

A KoreOrch saga is not a loose chain of callbacks. Every forward
step carries a defined inverse compensating action, and the saga
tape — a hash-linked record of every transition — is anchored on
KoreChain at each state change. Replay of a saga from the tape
produces byte-identical state at every step; if the replay diverges
from the anchored state the divergence is a Sentinel incident and
the saga is held. Sentinel posture is consulted on every transition
so that a saga that trips against a sovereign incident (sanctions
hit, corridor close, rail stop) halts with its evidence envelope
intact and does not advance silently.

KoreOrch is paired with KoreLedger (posting), PaymentFinality
(crystallisation), Sentinel (incident escalation), KorePulse
(signal bus), RailSync (UV plane handover), RTGSConnector
(central-bank rail), SettlementClearing (clearing cycle) and
KoreNow (real-time front door). It operates under the Kore
Society Sovereign DAO Cooperative's orchestration mandate, with
the Sovereign Operator accountable for saga integrity, replay
determinism and Sentinel concurrence on every terminal state.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreOrch inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreOrch operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreOrch carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Saga Choreography | Every cross-module workflow advances as a quorum-anchored saga |
| UETR Continuity | A single UETR threads every leg of the saga |
| Deterministic Replay | Every saga is re-derivable from its anchored tape |
| Compensating Discipline | Every forward step carries a compensating inverse |
| Sentinel Concurrence | Sentinel dual-review on every state transition |
| Finality Handover | Terminal states handed to PaymentFinality for crystallisation |

## 3. Scope & Positioning

**KoreOrch is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Saga Choreography, UETR Continuity, Deterministic Replay, Compensating Discipline, Sentinel Concurrence, Finality Handover |
| Primary flow | Admit → Stage → Dispatch → Observe → Compensate → Close |
| Upstream dependencies (authoritative sources) | KoreID, LICK, Sentinel, CorridorManagement, KoreOracle |
| Downstream consumers (authoritative sinks) | KoreLedger, PaymentFinality, RailSync, RTGSConnector, SettlementClearing, KoreAudit |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, ISO 27001 Annex A.12, POPIA / GDPR Art. 5 |

**KoreOrch is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreOrch is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreOrchService

**Role.** Authoritative saga admission and advance surface.

Admits every cross-module saga, allocates the saga UETR, stages the saga plan, and advances the saga through its state machine. Lives in `KoreOrch.Module/Services/KoreOrchService.cs`.

### 4.2 OrchestrationService

**Role.** Per-saga state-machine engine.

Advances a saga through its plan steps, captures each step's signer, parameters and outcome digest, and writes the transition to the saga tape before dispatch. Lives in `KoreOrch.Module/Services/OrchestrationService.cs`.

### 4.3 SagaTape

**Role.** Hash-linked saga transition log.

Hashes every transition into a Merkle tape keyed by the saga UETR; the tape is anchored on KoreChain at window boundaries and is the authoritative replay source.

### 4.4 CompensationRegistry

**Role.** Inverse-action binder.

Maintains the mapping from every admitted forward step to its compensating inverse action; a forward step with no registered inverse is refused at plan admission.

### 4.5 DispatchFabric

**Role.** Cross-module call fabric.

Routes each advance to the participating module's gRPC surface over mutual-TLS 1.3 with KoreID-bound channel credentials; dispatch is retry-bounded and idempotency-keyed on the saga UETR plus step index.

### 4.6 SentinelGate

**Role.** Dual-review posture check.

Consults Sentinel's posture on every transition; a saga trips against a sovereign incident (sanctions hit, corridor close, rail stop) is held with evidence intact and does not advance.

### 4.7 FinalityHandoff

**Role.** PaymentFinality crystallisation bridge.

Hands the saga's terminal state to PaymentFinality with the saga UETR, the terminal posting hash and the Sentinel concurrence envelope; no saga closes without the handoff.

### 4.8 DriftObserver

**Role.** Replay-divergence monitor.

Re-derives the saga state from the tape at configured checkpoints and compares it to the live state; divergence opens a Sentinel incident and freezes the saga.

### 4.9 KoreOrchUetrSearchService

**Role.** UETR-indexed saga lookup.

Exposes the authoritative UETR-indexed saga search, implemented in `KoreOrch.Module/Services/KoreOrchUetrSearchService.cs`; the primary handle for OmniView, KoreOps and RegulatoryGateway when reviewing a saga.

### 4.10 EvidenceVault

**Role.** Per-saga evidence envelope.

Retains the saga plan, the transition tape, the Sentinel concurrence envelope and the terminal handoff receipt under the regulatory retention class; LICK-sealed before close.

### 4.99 Operational Flow

The canonical operational flow of KoreOrch is:

**Admit → Stage → Dispatch → Observe → Compensate → Close**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreOrch exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Open a cross-module saga (gRPC)

```proto
rpc OpenSaga(SagaRequest) returns (SagaReceipt);

message SagaRequest {
  string uetr = 1;                       // 36-char alphanumeric
  string plan_id = 2;                    // quorum-signed saga plan
  repeated Participant modules = 3;      // module + gRPC endpoint + channel cred
  string originator_kid = 4;             // KoreID of initiator
  google.protobuf.Timestamp deadline = 5;
  map<string, string> step_params = 6;
}

message SagaReceipt {
  string uetr = 1;
  string saga_id = 2;
  string plan_hash = 3;
  string anchor_block = 4;
  SagaState state = 5;                   // ADMITTED | STAGED | DISPATCHING | OBSERVED | COMPENSATING | CLOSED
  google.protobuf.Timestamp admitted_at = 6;
}
```

### 5.2 Advance a saga step (JSON)

```json
POST /v1/koreorch/advance
Authorization: Bearer <koreorch-dispatcher-token>

{
  "uetr": "a71cfd0b9c4e5f31d8a2b4c6e7f91234a5b6",
  "saga_id": "kso_2026q2_7a0c1e8b2f34",
  "step_index": 3,
  "step_name": "RailSync.AdvanceToAvailable",
  "step_digest": "sha256:2c4b0e6a7f19c82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c",
  "sentinel_concurrence": "ok",
  "anchor_block": "0x82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5"
}
```

### 5.3 Replay a saga from its tape (CLI)

```bash
koreorch replay \
    --saga kso_2026q2_7a0c1e8b2f34 \
    --from-anchor 0x82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5 \
    --expect-hash sha256:2c4b0e6a7f19c82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c \
    --report /var/evidence/koreorch/replay.json
```

## 6. Security & Compliance

Security in KoreOrch is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the cross-module surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreOrch admission gate and logged with the attempted identity. |
| Tampering | Altered saga payload in flight | Every saga carries a canonical SHA-256 hash; the KoreOrch gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed saga | Every saga is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of saga evidence | KoreOrch envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the cross-module surface | The KoreOrch admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised cross-corridor saga scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreOrch gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every saga envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk framework |
| ISO 27001 Annex A.12 | Operations security |
| POPIA / GDPR Art. 5 | Lawfulness, fairness and minimisation |
| SOC 2 Type II | Operational controls for service organisations |
| NIST SP 800-53 AC-4 | Information flow enforcement |

### 6.4 Fail-Closed Posture

KoreOrch is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreOrch is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Saga advance latency p95 | ≤ 250 ms | state transition accept-to-dispatch |
| Compensation coverage | 100% | every forward step has a compensating inverse |
| Replay determinism | 100% | replayed saga produces identical state digest |
| Terminal-state attestation | 100% | every terminal state quorum-signed |
| KoreOrch evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreOrch anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreOrch transition stall.** A transition fails to advance within its SLO; the KoreOrch gate holds the saga, emits a `saga.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreOrch sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreOrch gate holds admission, the saga is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreOrch triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreOrch anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreOrch evidence-seal failure.** The LICK sealer fails to seal a saga at close; the saga is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `saga.admitted`, `saga.advanced`, `saga.held`, `saga.released`, `saga.anchored`, `saga.closed`.
- Metrics: `saga_admit_latency_ms`, `saga_advance_latency_ms`, `saga_anchor_latency_ms`, `saga_hold_count`, `saga_close_count`.
- Traces: admit → classify → advance → anchor → close, with the saga UETR as the span key.
- Dashboards: KoreOrch Funnel, KoreOrch Corridor Posture, KoreOrch Anchor Health, KoreOrch Evidence Integrity.
- Per-saga UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-saga envelope hash | Canonical SHA-256 retained on close |
| Per-saga LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-saga anchor triple | KoreChain + BTC + ETH block heights |
| Per-saga Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreOrch is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreorch namespace |
| Namespace | koreorch-prod |
| Runtime | .NET 10 (`KoreOrch.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koreorch:v1.0.0-g988177ba94fd |
| Replica topology | 6 admit / 8 dispatcher / 4 observer / 4 compensator / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for saga-tape buffer |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreOrch holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Initiator + signer identity |
| LICK | Plan and terminal envelope sealing |
| Sentinel | Posture concurrence on every transition |
| CorridorManagement | Corridor-scope definitions |
| KoreOracle | Reference data for saga conditions |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Saga step posting |
| PaymentFinality | Terminal-state crystallisation |
| RailSync | UV plane handover on rail legs |
| RTGSConnector | Central-bank leg dispatch |
| SettlementClearing | Cycle coupling |
| KoreAudit | Saga evidence retention |
| OmniView | Saga-lifecycle dashboards |
| RegulatoryGateway | Regulator disclosure on terminal states |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreOrch. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Saga Choreography | A standing sovereign commitment of KoreOrch — every cross-module workflow advances as a quorum-anchored saga. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Continuity | A standing sovereign commitment of KoreOrch — a single uetr threads every leg of the saga. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Replay | A standing sovereign commitment of KoreOrch — every saga is re-derivable from its anchored tape. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Compensating Discipline | A standing sovereign commitment of KoreOrch — every forward step carries a compensating inverse. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Concurrence | A standing sovereign commitment of KoreOrch — sentinel dual-review on every state transition. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Finality Handover | A standing sovereign commitment of KoreOrch — terminal states handed to paymentfinality for crystallisation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Stage | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Observe | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Compensate | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Close | A declared step in the canonical operational flow of KoreOrch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreOrch. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paymentfinality | A versioned, signed, policy-bound interface with paymentfinality. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreOrch falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreOrch is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreOrch is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreOrch operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreOrch produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreorch' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreOrch in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the cross-module surface

**Adversary intent.** An actor attempts the following against KoreOrch: fabricated caller identity on the cross-module surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreOrch admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorch.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered saga payload in flight

**Adversary intent.** An actor attempts the following against KoreOrch: altered saga payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every saga carries a canonical SHA-256 hash; the KoreOrch gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorch.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed saga

**Adversary intent.** An actor attempts the following against KoreOrch: counterparty denies a completed saga. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every saga is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorch.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreOrch from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreOrch. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreOrch over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

KoreOrch performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Stage.**

KoreOrch performs the `stage` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

KoreOrch performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Observe.**

KoreOrch performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Compensate.**

KoreOrch performs the `compensate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Close.**

KoreOrch performs the `close` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreOrch are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KOO-01 | Saga replay divergence from tape | High | DriftObserver re-derives state at checkpoints; divergence freezes the saga and opens a Sentinel incident; residual Low. |
| RR-KOO-02 | Compensating inverse missing for an admitted step | High | CompensationRegistry refuses plans with any step lacking a registered inverse; plan admission is quorum-gated; residual Low. |
| RR-KOO-03 | Cross-module dispatch storm after backlog | Medium | DispatchFabric retry-bounded and KEDA-scaled on saga queue depth; Sentinel posture enforces corridor-level throttles; residual Low. |
| RR-KOO-04 | Sentinel concurrence bypass by runbook override | High | Runbook override requires a higher quorum and Sentinel ticket; override events are evidence-sealed and anchored; residual Low. |
| RR-KOO-05 | Terminal-state handoff to PaymentFinality dropped | High | FinalityHandoff is idempotency-keyed on saga UETR and retried under exponential backoff; unhanded terminal states page governance; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Saga advance latency p95 | ≤ 250 ms | state transition accept-to-dispatch |
| Compensation coverage | 100% | every forward step has a compensating inverse |
| Replay determinism | 100% | replayed saga produces identical state digest |
| Terminal-state attestation | 100% | every terminal state quorum-signed |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk framework
- ISO 27001 Annex A.12 — Operations security
- ISO 27001 Annex A.14 — System acquisition, development and maintenance
- POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation
- SOC 2 Type II — Service organisation controls
- NIST SP 800-53 AC-4 — Information flow enforcement
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreOrch.Module/Services/KoreOrchService.cs`
- KoreNet internal: `KoreOrch.Module/Services/OrchestrationService.cs`
- KoreNet internal: `KoreOrch.Module/Services/KoreOrchUetrSearchService.cs`
- KoreNet internal: `PaymentFinality.Module` — crystallisation handover
- KoreNet internal: `Sentinel.Module` — dual-review concurrence

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-070.*
