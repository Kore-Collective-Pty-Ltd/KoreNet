# KoreOrchestrator — Multi-level orchestration across personas, rails and escrow

**Publication.** KN-WP-008 · Core Platform · Orchestration Layer
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreOrchestrator — sovereign hero plate](assets/heroes/koreorchestrator.png)

> *Multi-level orchestration across personas, rails and escrow.*

## 1. Abstract

KoreOrchestrator is the sovereign decisioning and composition engine of
the Kore Nation. It is the module that takes a single abstract business
intent — *"execute a £2.5M GBP payment from the Sovereign KCSA vault to
counterparty X under corridor Y, honouring the applicable regulatory
regime and the per-persona entitlement envelope"* — and decomposes it
into the deterministic sequence of concrete actions that the lower
layers (KoreVault, GBCC, KoreSettlement, PayLockX, Sentinel, LICK)
must execute to realise it. It is the saga orchestrator; the persona
router; the rail selector; the escrow choreographer; the human-in-loop
ladder climber.

Doctrinally KoreOrchestrator operates on the principle of *compensating
sagas*. Every composed plan declares, at composition time, the inverse
action that must be executed if the plan fails at any downstream step.
A failed KoreSettlement dispatch must be compensated by a KoreVault
un-encumbrance; a failed PayLockX execute must be compensated by a
LICK revoke; a failed KoreChain commit must be compensated by a
Sentinel rollback intent. The platform's consistency guarantee is
built on the invariant that every committed saga has either reached
its terminal success state *or* has fully compensated — never a
half-state.

KoreOrchestrator is the home of *Persona Routing*. Every sovereign
transaction involves multiple personas — the originator (KCSA vault
operator), the signer quorum (typically General Benjii and BW Maiden,
with the Governor and Kore Society Sovereign DAO Cooperative for
release-note notarisation), the correspondent-bank counterparty, the
beneficiary, the compliance officer, the auditor-of-record. The
orchestrator binds each persona to its entitlement envelope and
routes the appropriate sub-instruction to the appropriate persona
at the appropriate moment in the saga.

Finally, KoreOrchestrator is the *AI-enhanced decisioning layer*.
For corridor selection, rail selection, counterparty routing, timing
decisions and escalation triggers, the module queries the QU.E.S.T.
command centre's LLM-assisted advisory plane, blends the advisory
with the hard policy engine output, and records both as part of the
Sentinel evidence dossier. The AI advisory is *advisory only*: a
policy-engine deny always prevails over an AI-advisory approve. This
is the doctrinal *policy over AI* rule of the Kore Nation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreOrchestrator inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Composition is sovereign only when every step is individually attested and the whole is anchored.*

---

## 2. Sovereign Pillars

KoreOrchestrator carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Persona Routing | Issuer · beneficiary · custodian |
| Rail Selection | Corridor-aware · cost-aware |
| Escrow Choreography | Release conditions · quorum |
| AI Enhancement | LLM-assisted decisioning |
| Saga Orchestration | Compensating transactions |
| Human-in-Loop | Approval ladders |

## 3. Scope & Positioning

**KoreOrchestrator is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Persona Routing, Rail Selection, Escrow Choreography, AI Enhancement, Saga Orchestration, Human-in-Loop |
| Primary flow | Intake → Decompose → Route → Execute → Settle |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreNation, Sentinel, KoreTreasury, QU.E.S.T., Hummingbird |
| Downstream consumers (authoritative sinks) | KoreVault, GBCC, KoreSettlement, KoreBridge, KoreCard, Escrow |
| Regulatory classification | ISO 20022 CBPR+, BCBS 239 Principle 3, EU AI Act (high-risk) |

**KoreOrchestrator is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreOrchestrator is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SagaCoordinator

**Role.** Compensating-saga orchestration engine.

Each composed plan declares forward actions and their compensating inverses. The coordinator drives forward actions sequentially, recording each commit; on a downstream failure it walks the compensation chain backward to fully unwind the partial state. Persistence is durable in Fabric.Data so that coordinator restarts resume in-flight sagas correctly.

### 4.2 PersonaRouter

**Role.** Routes sub-instructions to the right persona at the right moment.

Every composed plan names the personas involved (originator, signer quorum, counterparty, beneficiary, compliance officer, auditor-of-record). Sub-instructions carrying persona-specific actions are routed through the appropriate KoreID-bound channel at the appropriate saga step.

### 4.3 RailSelector

**Role.** Corridor-aware, cost-aware, risk-aware rail selection.

Evaluates the candidate rails for a given instruction against the corridor cost model (GBCC fees, KoreSettlement finality speed, KoreBridge swap rate, KoreCard authorisation friction) and the risk budget (KoreTreasury exposure, Sentinel enforcement band, Hummingbird behavioural envelope). Emits a signed rail decision that is binding on the saga.

### 4.4 EscrowChoreographer

**Role.** Arms, observes, evaluates and releases escrow legs.

Wraps the Escrow module for multi-leg transactions: arms the escrow leg with declared conditions, subscribes to the condition-satisfaction feed, triggers the release on satisfaction, and handles dispute paths through the sovereign arbitration panel.

### 4.5 HumanInLoopLadder

**Role.** Approval ladders for high-value or high-risk transactions.

When a plan's value or risk envelope triggers human review, the ladder suspends saga progress, raises the approval request on QU.E.S.T. with the full context pack, waits for the required quorum sign-off, and resumes the saga on approval (or walks the compensation chain on denial).

### 4.6 AiAdvisoryInterface

**Role.** LLM-assisted decisioning at composition time.

Queries the QU.E.S.T. LLM advisory plane with the plan context (amount, corridor, counterparty, historical pattern) and receives a recommendation (rail, timing, escalation trigger). The recommendation is stored in the evidence dossier but is *advisory only* — policy-engine decisions prevail.

### 4.7 PolicyEngine

**Role.** Hard policy evaluation — KoreNation, Sentinel, KoreTreasury.

Every composed plan is evaluated against the sovereign jurisdiction policy (KoreNation), the current Sentinel enforcement state, and the KoreTreasury exposure envelope. A hard deny from any of these three halts composition; there is no AI-advisory path that can override a policy deny.

### 4.8 EvidenceBundler

**Role.** Aggregates saga-wide evidence into the Sentinel dossier.

Every forward action and every compensation produces an evidence artefact. The bundler aggregates them into the composite saga dossier, attaches the policy-engine decisions and the AI-advisory records, and hands the complete pack to Sentinel at saga terminal.

### 4.99 Operational Flow

The canonical operational flow of KoreOrchestrator is:

**Intake → Decompose → Route → Execute → Settle**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreOrchestrator exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Composed plan envelope

```json
{
  "plan_id": "orch-plan-01HW9DQR...",
  "originator_persona": "bw-maiden",
  "rail_decision": {
    "primary":   { "module": "koresettlement", "rail": "swift-mt" },
    "fallback":  { "module": "gbcc",           "rail": "rtgs" }
  },
  "forward_actions": [
    { "step": 1, "module": "korevault",      "action": "reserve_capacity" },
    { "step": 2, "module": "gbcc",           "action": "dispatch_swift" },
    { "step": 3, "module": "koresettlement", "action": "declare_final" }
  ],
  "compensations": [
    { "for_step": 1, "action": "release_capacity" },
    { "for_step": 2, "action": "recall_swift" }
  ],
  "policy_decision": { "korenation_allowed": true, "sentinel_state": "BANK_ACCEPTED",
                        "treasury_envelope_pass": true },
  "ai_advisory": { "rail_recommendation": "swift-mt", "confidence": 0.92 },
  "composed_at": "2026-04-19T18:12:44.027Z",
  "signature": "MEUCIQC..."
}
```

### 5.2 Saga step event

```json
{
  "plan_id": "orch-plan-01HW9DQR...",
  "step": 2,
  "module": "gbcc",
  "action": "dispatch_swift",
  "outcome": "success",
  "evidence_ref": "gbcc-dispatch-01HW9DQR...",
  "duration_ms": 812,
  "signed_at": "2026-04-19T18:12:45.112Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreOrchestrator is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Saga plan mutation in-flight | Plans are immutable once composed; any mutation creates a new plan with a new evidence envelope; old plan is marked superseded. |
| Repudiation | Operator denies approval on a human-in-loop step | Approval is a signed envelope with KoreID binding; timestamped and anchored on KoreChain. |
| Information Disclosure | AI advisory leakage to unentitled persona | Advisory records are persona-scoped; only the composition persona and supervisor quorum see the full advisory record. |
| Denial of Service | Compensation-chain starvation | Compensations are persisted and resumed on coordinator restart; long-running compensations escalate to the supervisor quorum. |
| Elevation of Privilege | Policy override via AI advisory | Policy-engine deny always prevails over AI-advisory approve; the override is architecturally impossible, not merely disallowed. |
| Saga Half-state | Forward commit without compensation on failure | Every forward action declares its compensation at composition; saga invariant is enforced by the SagaCoordinator. |

### 6.2 Cryptographic Primitives

- Signed composition envelope per plan
- LICK-signed approval envelopes
- KoreChain anchor on saga terminal states
- Persona-scoped advisory record encryption
- Forward-chained saga audit trail

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 CBPR+ | Instruction decomposition fidelity |
| BCBS 239 Principle 3 | Consistent data across the orchestration |
| EU AI Act (high-risk) | AI advisory governance and logging |
| FINRA Regulatory Notice 11-11 | Supervision of algorithmic execution |
| IOSCO PMI Principles | Payments-market-infrastructure obligations |

### 6.4 Fail-Closed Posture

KoreOrchestrator is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreOrchestrator is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Plan composition p95 | ≤ 250 ms | single-rail plan |
| Saga step latency p95 | ≤ 1.2 s | non-human step |
| Compensation unwind p95 | ≤ 3 s | 3-step saga |
| Approval-ladder SLA | Variable by plan class | human-in-loop |
| AI-advisory latency p95 | ≤ 800 ms | advisory only |

### 7.2 Runbook Triggers

- **Saga hang.** Resume from durable state, engage orchestrator supervisor, open KorePulse P2, consider compensation.
- **Policy deny.** Halt composition, return denial with reason, record advisory, preserve evidence for review.
- **Approval-ladder breach.** Escalate to next rung, notify supervisor quorum, preserve plan context.
- **Compensation failure.** Halt further forward action, engage supervisor quorum, preserve evidence, open Sentinel CRIT.

### 7.3 Observability Surface

- Prometheus scrape (compose_latency, saga_step_latency, compensation_unwind_latency, approval_ladder_wait).
- OTLP spans on every saga step and compensation.
- Grafana dashboard `koreorchestrator/sagas`.
- KorePulse signal stream `orchestrator.saga.*`.
- Advisory-log export to Sentinel evidence pack.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Composed plan | Signed composition envelope |
| Saga step | Signed per-step evidence artefact |
| Approval | LICK-signed approval envelope |
| Compensation | Signed compensation envelope |
| Terminal dossier | Aggregated signed saga dossier |

## 8. Deployment Footprint

The production footprint of KoreOrchestrator is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — orchestrator namespace |
| Namespace | orchestrator-prod |
| Runtime | .NET 10 + Fabric.Data persistence + Azure Service Bus |
| Container image | kmsacr.azurecr.io/koreorchestrator:v1.0.0-g752125fd6775 |
| Replica topology | 12 coordinators + 6 saga workers |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreOrchestrator holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Accepted instructions |
| KoreNation | Policy decisions |
| Sentinel | Enforcement state |
| KoreTreasury | Exposure envelope |
| QU.E.S.T. | Human-in-loop approvals |
| Hummingbird | AI advisory scores |
| LICK | Plan and approval signing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | Reserve capacity |
| GBCC | Dispatch SWIFT/RTGS |
| KoreSettlement | Declare final |
| KoreBridge | Arm HTLC pair |
| KoreCard | Authorise card leg |
| Escrow | Arm conditional release |
| KorePulse | Emit step signals |
| Sentinel | Saga dossier |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreOrchestrator. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Persona Routing | A standing sovereign commitment of KoreOrchestrator — issuer · beneficiary · custodian. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Rail Selection | A standing sovereign commitment of KoreOrchestrator — corridor-aware · cost-aware. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Escrow Choreography | A standing sovereign commitment of KoreOrchestrator — release conditions · quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| AI Enhancement | A standing sovereign commitment of KoreOrchestrator — llm-assisted decisioning. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Saga Orchestration | A standing sovereign commitment of KoreOrchestrator — compensating transactions. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Human-in-Loop | A standing sovereign commitment of KoreOrchestrator — approval ladders. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Intake | A declared step in the canonical operational flow of KoreOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Decompose | A declared step in the canonical operational flow of KoreOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of KoreOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of KoreOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreOrchestrator. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreOrchestrator. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Escrow | A versioned, signed, policy-bound interface with Escrow. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreOrchestrator falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreOrchestrator is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreOrchestrator is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreOrchestrator operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreOrchestrator produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreorchestrator' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreOrchestrator in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Saga plan mutation in-flight

**Adversary intent.** An actor attempts the following against KoreOrchestrator: saga plan mutation in-flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Plans are immutable once composed; any mutation creates a new plan with a new evidence envelope; old plan is marked superseded.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorchestrator.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Operator denies approval on a human-in-loop step

**Adversary intent.** An actor attempts the following against KoreOrchestrator: operator denies approval on a human-in-loop step. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Approval is a signed envelope with KoreID binding; timestamped and anchored on KoreChain.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorchestrator.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: AI advisory leakage to unentitled persona

**Adversary intent.** An actor attempts the following against KoreOrchestrator: ai advisory leakage to unentitled persona. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Advisory records are persona-scoped; only the composition persona and supervisor quorum see the full advisory record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreorchestrator.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreOrchestrator from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreOrchestrator. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreOrchestrator over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Intake.**

KoreOrchestrator performs the `intake` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Decompose.**

KoreOrchestrator performs the `decompose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Route.**

KoreOrchestrator performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Execute.**

KoreOrchestrator performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Settle.**

KoreOrchestrator performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreOrchestrator are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ORCH-01 | Saga half-state | High | Declared compensations + durable persistence; residual Low. |
| RR-ORCH-02 | Policy override via AI-advisory | High | Policy-deny prevails architecturally; residual Low. |
| RR-ORCH-03 | Approval-ladder deadlock | Medium | Escalation ladder + SLA timeouts; residual Low. |
| RR-ORCH-04 | Compensation failure | High | Halt + supervisor quorum + forensic pack; residual Medium. |
| RR-ORCH-05 | AI-advisory leakage | Medium | Persona-scoped encryption + KoreID entitlement; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Persona Types | Multi-party | issuer · recipient · cust. |
| Rail Coverage | Global | domestic + cross-border |
| Saga Model | Compensating | deterministic rollback |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 CBPR+ — Instruction decomposition
- BCBS 239 Principle 3 — Data consistency
- EU AI Act (2024/1689) — High-risk AI governance
- IOSCO PFMI — Principles for Financial Market Infrastructures
- KoreNet internal: `KoreOrchestrator.Module/SagaCoordinator/*`, `PersonaRouter/*`, `RailSelector/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-008.*
