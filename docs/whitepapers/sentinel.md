# Sentinel — Evidence-driven transaction monitoring and enforcement spine

**Publication.** KN-WP-006 · Core Platform · Risk Enforcement
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![Sentinel — sovereign hero plate](assets/heroes/sentinel.png)

> *Evidence-driven transaction monitoring and enforcement spine.*

## 1. Abstract

Sentinel is the sovereign risk-enforcement spine of the Kore Nation. It
is the module that has the authority — and the obligation — to *halt*
the platform. Where every other module optimises throughput, Sentinel
optimises *evidence*: the property that no financially material action is
permitted to complete unless the platform can, at that moment, produce
the cryptographic evidence that the action is safe, authorised, and
consistent with the sovereign policy. Sentinel is the enforcement layer
whose refusal must be honoured by every other module.

The module implements the canonical thirteen-state transaction machine
defined in `Sentinel.Module/Enums/SentinelEnums.cs` (`TransactionState`):
`CREATED (0) → SUBMITTED (1) → BANK_ACCEPTED (2) → IN_CLEARING (3) → CREDITED (4) → FINAL (5)`,
with off-path states `REJECTED (6)`, `RETURNED (7)`, `FAILED (8)`,
`CANCELLED (9)`, `PENDING_REVIEW (10)`, `ESCALATED (11)` and
`FROZEN (12)` for compliance holds. Every transition is
guarded by a Kore Risk Prevention Tripwire (KRPT) rule. A tripwire
that fires blocks the transition, emits a `sentinel.blocked` KorePulse
signal, opens a supervisor incident, and writes a forward-chained audit
record to KoreChain.

Sentinel's doctrinal posture is *shadow before fire*. Every new KRPT
rule, every changed risk model, every updated enforcement playbook is
first deployed into a 24-72h shadow-mode (dry-run) window where it
evaluates live traffic but emits only *observe* events rather than
*enforce* events. Operators review the shadow outcomes on the
`sentinelapi.korenet.cloud` dashboard; only after the shadow-mode delta
is signed off by the operator quorum does the rule transition to
live-fire. This discipline is enforced by the Sentinel deployment
pipeline — a live-fire rule without a preceding shadow-mode window is
rejected at the arming gate.

Finally, Sentinel is the *evidence archivist*. Every transaction that
advances through the canonical state machine accumulates a Sentinel
evidence dossier: the inbound instruction (ISO 20022 pacs.008 / SWIFT
MT103 / internal canonical), the KoreNet.API ingress attestation, the
KoreID entitlement decision, the LICK signature chain, the KoreVault
APO transitions, the rail-connector dispatch proof, the counterparty
ACK (MT199/900/910 or pacs.002), the KoreChain inclusion proof, the
PayLockX trace pack if the value band triggered it, and the OmniView
drift attestation. This dossier is the canonical audit artefact that
the Kore Nation produces for regulators.

This white paper defines, in sovereign institutional terms, the constitutional role of Sentinel inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Sentinel does not ask permission to halt. If evidence is silent, the corridor is silent.*

---

## 2. Sovereign Pillars

Sentinel carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| 13-State Machine | CREATED → FINAL (+ frozen path) |
| Evidence Proofs | MT · ISO 20022 · bank ACK |
| KRPT Triggers | Kore Risk Prevention Tripwires |
| Dry-Run → Live-Fire | Shadow-mode validation |
| Escalation Graph | Review · freeze · legal hold |
| Fail-Closed Default | Halts on evidence gap |

## 3. Scope & Positioning

**Sentinel is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | 13-State Machine, Evidence Proofs, KRPT Triggers, Dry-Run → Live-Fire, Escalation Graph, Fail-Closed Default |
| Primary flow | Observe → Classify → Evidence → Enforce → Anchor |
| Upstream dependencies (authoritative sources) | KoreNet.API, LICK, KoreVault, KoreOrchestrator, KoreChain, Hummingbird |
| Downstream consumers (authoritative sinks) | KoreVault, KoreID, GBCC, QU.E.S.T., KoreChain |
| Regulatory classification | FATF Recommendations 10-16, EU AMLD6, OFAC 31 CFR |

**Sentinel is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Sentinel is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CanonicalStateMachine

**Role.** 13 `TransactionState` values — `CREATED` (0) through `FINAL` (5) on the happy path, plus `REJECTED`, `RETURNED`, `FAILED`, `CANCELLED`, `PENDING_REVIEW`, `ESCALATED`, and `FROZEN` (12) for exception and freeze paths.

Implemented in `Sentinel.Module/Enums/SentinelEnums.cs` as a discriminated enum; transitions are guarded by KRPT tripwires defined in `Sentinel.Module/Policies`. Every transition emits a `sentinel.state.changed` signal carrying the before/after states, the triggering evidence, and the KRPT outcome.

### 4.2 KrptEngine (Kore Risk Prevention Tripwire)

**Role.** Rule-driven evaluator for every state transition.

Each KRPT rule declares its trigger scope (state, event, corridor, rail, persona), its evaluation predicate (policy expression), and its enforcement outcome (observe | warn | freeze | enforce). Rules are loaded from the signed governance registry and are cryptographically versioned.

### 4.3 EvidenceCollector

**Role.** Assembles the canonical evidence dossier per transaction.

Collects the ingress attestation (KoreNet.API), the entitlement decision (KoreID), the signature chain (LICK), the APO transitions (KoreVault), the rail dispatch proof (GBCC / KoreSettlement / KoreBridge / KoreCard), the counterparty ACK, the KoreChain inclusion proof, the PayLockX trace pack if applicable, and the OmniView drift attestation.

### 4.4 ShadowModeHarness

**Role.** 24-72h dry-run environment for new KRPT rules.

Every proposed KRPT rule is first deployed into the shadow environment where it evaluates live traffic and emits only observe events. Operators review the shadow delta on the `sentinelapi.korenet.cloud` dashboard; only after operator quorum sign-off does the rule promote to live-fire.

### 4.5 FreezeCoordinator

**Role.** Operates the FROZEN state: capital hold, rail block, escalation.

When a transaction enters FROZEN, the coordinator (i) places a KoreVault hold on the affected capital, (ii) blocks outbound rail dispatch on the affected corridor, (iii) escalates to the supervisor quorum through QU.E.S.T., (iv) writes a Sentinel CRIT event to KoreChain, and (v) pauses further state transitions until the freeze is lifted.

### 4.6 LegalHoldCoordinator

**Role.** Externally imposed holds (court order, regulator demand).

Operates the `FROZEN`-with-external-authority lift pattern — a freeze that cannot be cleared by the operator quorum alone and requires the Governor signatory plus the presenting external authority's attestation to lift. Holds are governed by the KoreNation jurisdictional policy and the bilateral MLATs recorded there.

### 4.7 EscalationGraph

**Role.** Review → freeze → legal hold ladder.

Every Sentinel exception type maps to a ladder position (review at the first rung; freeze at the middle; legal hold at the top). Time in state on the ladder has declared escalation SLAs; breaches of the SLA escalate automatically to the next rung.

### 4.8 EvidenceAnchorer

**Role.** Writes the dossier to KoreChain at `FINAL` or `FROZEN` terminal states.

On every terminal state, the complete evidence dossier is serialised, hashed, signed by the sentinel-service key, and written to KoreChain as the canonical closure record for the transaction. This is the artefact delivered to regulators and auditors.

### 4.99 Operational Flow

The canonical operational flow of Sentinel is:

**Observe → Classify → Evidence → Enforce → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Sentinel exposes the following contracts. Enum blocks (§5.1, §5.2) are reproduced directly from the referenced production source files; JSON envelopes and event schemas (§5.3, §5.4) are representative canonical shapes authored against the production codebase and sovereign operating doctrine. All shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 TransactionState enum (transaction lifecycle)

```csharp
// Sentinel.Module/Enums/SentinelEnums.cs
// LOCKED - DO NOT MODIFY VALUES.
public enum TransactionState
{
    CREATED = 0,
    SUBMITTED = 1,
    BANK_ACCEPTED = 2,
    IN_CLEARING = 3,
    CREDITED = 4,
    FINAL = 5,
    REJECTED = 6,
    RETURNED = 7,
    FAILED = 8,
    CANCELLED = 9,
    PENDING_REVIEW = 10,
    ESCALATED = 11,
    FROZEN = 12
}
```

### 5.2 SentinelState enum (supervisor case escalation)

```csharp
// KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs
public enum SentinelState
{
    CASE_OPEN,
    TIER_0_OBSERVATION,
    TIER_1_TECH_NUDGE,
    TIER_2_OPS_ESCALATION,
    TIER_3_COMPLIANCE_NOTICE,
    TIER_4_EXEC_NOTICE,
    TIER_5_REGULATORY_READY_DRAFT,
    READY_FOR_SUBMISSION,
    CLOSED_ACK_RECEIVED,
    CLOSED_WRITTEN_POSITION,
    CLOSED_REMEDIATED,
    ABORTED_ROLLBACK,
    ERROR_REQUIRES_HUMAN
}
```

### 5.3 State transition event

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "from": "SUBMITTED",
  "to":   "BANK_ACCEPTED",
  "krpt_outcomes": [
    { "krpt_id": "KRPT-LC-003", "outcome": "observe" },
    { "krpt_id": "KRPT-FR-011", "outcome": "observe" }
  ],
  "evidence": {
    "entitlement_decision_ref": "koreid-ed-01HW9DQR...",
    "ingress_attestation_ref": "korenet-api-ia-01HW9DQR..."
  },
  "transitioned_at": "2026-04-19T18:12:45.203Z",
  "signature": "MEUCIQC..."
}
```

### 5.4 FROZEN state record

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "state": "FROZEN",
  "krpt_trigger": "KRPT-SA-021",
  "reason_detail": "Counterparty BIC matched OFAC SDN list revision 2026-04-19T00:00Z.",
  "capital_hold_ref": "korevault-hold-01HW9DQR...",
  "escalation_target": "supervisor_quorum",
  "frozen_at": "2026-04-19T18:12:46.091Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in Sentinel is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Rule-engine bypass to permit a blocked transition | KRPT rules are loaded from the signed governance registry and cryptographically versioned; every decision produces an audit leaf. |
| Repudiation | Operator denies having lifted a freeze | FreezeCoordinator requires a signed lift envelope; `FROZEN`-with-external-authority lifts require the Governor + external authority attestation. |
| Information Disclosure | Dossier leakage via debug channels | Evidence dossiers carry mandatory persona-scope masking; debug channels do not carry PII, amount, or counterparty details. |
| Denial of Service | Rule-engine overload on high-volume corridors | KRPT rules are pre-compiled; rule evaluation is bounded and budgeted per corridor; engine back-pressure escalates to KoreDoctor. |
| Elevation of Privilege | Shadow-mode promotion without sign-off | ShadowModeHarness blocks promotion without the signed operator-quorum attestation; attempts are logged as CRIT events. |
| Shadow Drift | Shadow vs live divergence undetected | Shadow-vs-live delta is continuously computed; divergence beyond the declared band blocks further shadow-to-live promotions. |

### 6.2 Cryptographic Primitives

- Signed KRPT rule governance registry
- Forward-chained Sentinel audit leaves on KoreChain
- LICK-signed enforcement decisions
- Dossier-level Merkle roots for dossier integrity
- Shadow/live run separation with cryptographic namespace

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendations 10-16 | AML monitoring and enforcement |
| EU AMLD6 | Criminal-sanctions-aligned monitoring |
| OFAC 31 CFR | Sanctions enforcement perimeter |
| UK MLR 2017 | Monitoring controls and evidence retention |
| ISO 37301 | Compliance management system alignment |

### 6.4 Fail-Closed Posture

Sentinel is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Sentinel is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| State-transition evaluation p95 | ≤ 80 ms | KRPT engine |
| Dossier assembly p95 | ≤ 1.5 s | terminal state |
| Shadow-mode latency | ≤ 2× live-fire | dry-run environment |
| Shadow-vs-live delta | ≤ 0.5% per KRPT | rolling 24h |
| FROZEN clearance SLA | ≤ 4 h | supervisor quorum |

### 7.2 Runbook Triggers

- **KRPT regression.** Halt rule, revert to prior signed version, engage governance quorum, open Sentinel CRIT.
- **Shadow delta breach.** Block rule promotion, extend shadow-mode to ≥72h, engage operator review.
- **FROZEN state overload.** Engage supervisor quorum, triage by corridor risk, escalate legal-hold candidates.
- **External-authority freeze request.** Verify bilateral MLAT, engage Governor, preserve evidence, coordinate with external authority; record as `FROZEN` with external-authority witness.

### 7.3 Observability Surface

- Prometheus scrape (krpt_eval_latency, dossier_assembly_ms, shadow_live_delta, frozen_count).
- OTLP spans on every state transition.
- Grafana dashboard `sentinel/<corridor>` + `sentinel/shadow`.
- KorePulse signal stream `sentinel.state.changed`.
- Daily dossier-summary export to KoreChain.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| State transition | Signed KRPT evaluation + KoreChain leaf |
| Terminal dossier | Signed composite dossier committed to KoreChain |
| Shadow-mode promotion | Signed promotion attestation |
| FROZEN clearance | Signed supervisor-quorum envelope |
| External-authority `FROZEN` lift | Governor-signed + external-authority envelope |

## 8. Deployment Footprint

The production footprint of Sentinel is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — sentinel namespace |
| Namespace | sentinel-prod |
| Runtime | .NET 10 (`Sentinel.Module.csproj`) |
| Container image | kmsacr.azurecr.io/sentinel:<sha> |
| Replica topology | 8–24 live + 4 shadow |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; persistent evidence store |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Sentinel holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Ingress accepted/rejected signals |
| LICK | Signed binding + quorum receipts |
| KoreVault | APO transitions |
| KoreOrchestrator | Saga step outcomes |
| KoreChain | Inclusion proofs |
| Hummingbird | Sniff-trace inputs |
| OmniView | Drift feed |
| KoreNation | Jurisdictional policy |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | FreezeCoordinator holds |
| KoreID | Revocation dispatch |
| GBCC | Dispatch halts |
| QU.E.S.T. | Escalations |
| KoreChain | Terminal dossiers as leaves |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Sentinel. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| 13-State Machine | A standing sovereign commitment of Sentinel — created → final (+ frozen path). Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Proofs | A standing sovereign commitment of Sentinel — mt · iso 20022 · bank ack. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KRPT Triggers | A standing sovereign commitment of Sentinel — kore risk prevention tripwires. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dry-Run → Live-Fire | A standing sovereign commitment of Sentinel — shadow-mode validation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Escalation Graph | A standing sovereign commitment of Sentinel — review · freeze · legal hold. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Default | A standing sovereign commitment of Sentinel — halts on evidence gap. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of Sentinel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of Sentinel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of Sentinel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Enforce | A declared step in the canonical operational flow of Sentinel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of Sentinel. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Sentinel. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KorePulse | A versioned, signed, policy-bound interface with KorePulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Hummingbird | A versioned, signed, policy-bound interface with Hummingbird. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Sentinel falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Sentinel is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Sentinel is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Sentinel operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Sentinel produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'sentinel' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Sentinel in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Rule-engine bypass to permit a blocked transition

**Adversary intent.** An actor attempts the following against Sentinel: rule-engine bypass to permit a blocked transition. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KRPT rules are loaded from the signed governance registry and cryptographically versioned; every decision produces an audit leaf.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Operator denies having lifted a freeze

**Adversary intent.** An actor attempts the following against Sentinel: operator denies having lifted a freeze. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** FreezeCoordinator requires a signed lift envelope; `FROZEN`-with-external-authority lifts require the Governor + external authority attestation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Dossier leakage via debug channels

**Adversary intent.** An actor attempts the following against Sentinel: dossier leakage via debug channels. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Evidence dossiers carry mandatory persona-scope masking; debug channels do not carry PII, amount, or counterparty details.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Sentinel from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Sentinel. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Sentinel over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

Sentinel performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

Sentinel performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Evidence.**

Sentinel performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Enforce.**

Sentinel performs the `enforce` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

Sentinel performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Sentinel are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SENT-01 | KRPT regression causing false permits | High | Shadow-mode + signed governance rollback; residual Low. |
| RR-SENT-02 | FROZEN lift without quorum | High | Signed lift envelope + OCSP freshness; residual Low. |
| RR-SENT-03 | Dossier fragmentation | Medium | Composite dossier Merkle-root invariant; residual Low. |
| RR-SENT-04 | Shadow-live divergence unnoticed | High | Delta monitor + promotion-block threshold; residual Medium. |
| RR-SENT-05 | External-authority freeze overreach | High | Governor + external authority attestation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Canonical States | 13 | CREATED … FROZEN |
| Shadow Window | 24–72 h | phase-A validation |
| Runtime | .NET 10 | Sentinel.Module |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 10–16 — AML/CFT monitoring
- EU AMLD6 — Directive (EU) 2018/1673
- OFAC 31 CFR — Sanctions enforcement
- ISO 37301 — Compliance management systems
- KoreNet internal: `Sentinel.Module/Enums/SentinelEnums.cs`, `Sentinel.Module/Policies/*`, `KrptEngine/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-006.*
