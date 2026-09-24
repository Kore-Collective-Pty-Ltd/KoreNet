# Sentinel Extensions — Sovereign Sentinel extension surface — escalation workflow, inbound signal arming and persona-bound automation operating beyond the Sentinel base module

**Publication.** KN-WP-057 · Core Platform · Monitoring & Risk
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

Sentinel Extensions is the sovereign extension surface of the
Sentinel module. It carries three named production modules —
Sentinel.Escalation.Module, Sentinel.Inbound.Module and
Sentinel.Persona.Module — that together implement case
management, inbound-signal arming and persona-bound automation
beyond what the Sentinel base service provides. Where the base
Sentinel module publishes the enforcement posture, Sentinel
Extensions publishes the operational surface on which that
posture is run: the case state machine that transitions an
incident from observation through to regulatory-readiness, the
inbound signal processor that decides whether a settlement
message has met the sovereign arming rule, and the persona
engine that binds automated Sentinel actions to a named
sovereign persona.

The escalation workflow is strict. Every case action is
idempotent: request-id keyed, LICK-signed where the actor is a
service identity, and replay-safe against the SentinelDbContext.
SentinelWorkflowService validates the request against
SentinelCaseActionRequestDto, runs the SentinelStateMachine,
resolves the applicable SLA through SlaResolutionService, and
composes the outbound evidence pack through
SentinelDocumentService (with AzureBlobStorageService as the
retention target). The state machine carries six tiers:
Observation, Technical-Nudge, Operations, Compliance,
Executive and Regulatory-Readiness; the first five are
automatic on SLA breach, the sixth is human-gated and requires
an explicit sovereign actor acknowledgement. SentinelTimerService
drives the SLA clocks and emits per-tier deadline events into
KorePulse.

The inbound surface is equally strict. InboundSignalProcessor
admits a settlement signal only when four arming conditions hold
together: settlementConfirmed is true, beneficiary.account or
beneficiary.iban is present, the amount matches the correlated
KoreID envelope, and rejectReturned is false. A signal that
satisfies the rule arms the case; a signal that does not is
held and evidenced as a non-arming event. EvidencePackGenerator
composes an immutable evidence bundle on every arming
transition, SlaEngine stamps the per-tier deadlines,
NarrativeChangeDetector flags semantic drift in the case
narrative, ViolationDetector gates downstream actions, and
BankEscalationRouter handles the outbound escalation path to
the upstream bank or correspondent.

Sentinel Extensions is paired with Sentinel base (enforcement
posture), KoreID (actor identity), KorePulse (signal bus),
KoreAudit (evidence retention), KoreLedger (finality
correlation), KoreChain (immutable anchor of tier transitions),
PaymentFinality (crystallisation feedback) and RegulatoryGateway
(regulator disclosure at Tier-5). The Persona service
(Sentinel.Persona.Module) trains and invokes named personas
under ProcessAsync and TrainPersonaAsync, so automated Sentinel
actions are always bound to a sovereign persona and never
issued from an anonymous automation context. Sentinel Extensions
operates under the Kore Society Sovereign DAO Cooperative's
monitoring mandate, with the Sovereign Operator accountable for
arming-rule correctness, tier discipline, SLA adherence and
evidence-pack completeness.

This white paper defines, in sovereign institutional terms, the constitutional role of Sentinel Extensions inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Sentinel Extensions operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

Sentinel Extensions carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Escalation Workflow | Case state machine, SLA resolution, evidence document service |
| Inbound Arming Rule | settlementConfirmed AND beneficiary identity AND amount match AND no reject-returned |
| Persona-Bound Automation | Persona service trains and invokes sovereign Sentinel personas |
| Idempotent Case Actions | Every case action is request-id-keyed and replay-safe |
| Evidence Pack Discipline | Every arming, transition and closure emits an immutable evidence pack |
| Tiered Escalation | Observation, Technical-Nudge, Operations, Compliance, Executive and Regulatory-Readiness tiers |
| Fail-Closed SLA | SLA breach escalates; it never silently extends |

## 3. Scope & Positioning

**Sentinel Extensions is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Escalation Workflow, Inbound Arming Rule, Persona-Bound Automation, Idempotent Case Actions, Evidence Pack Discipline, Tiered Escalation, Fail-Closed SLA |
| Primary flow | Observe → Arm → Escalate → Evidence → Remediate → Close |
| Upstream dependencies (authoritative sources) | Sentinel, KoreID, KoreNet.API, LICK, KoreVault |
| Downstream consumers (authoritative sinks) | KorePulse, KoreAudit, KoreLedger, KoreChain, RegulatoryGateway, PaymentFinality |
| Regulatory classification | FATF Recommendation 20 (Suspicious Transaction Reports), Basel BCBS 239, CPMI-IOSCO PFMI Principles 15 + 17 |

**Sentinel Extensions is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Sentinel Extensions is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SentinelWorkflowService

**Role.** Core case-action workflow.

Lives in `Sentinel.Escalation.Module/Services/SentinelWorkflowService.cs`. Owns ProcessActionAsync which validates SentinelCaseActionRequestDto against the fluent validator, runs SentinelStateMachine, resolves the SLA through SlaResolutionService, composes the outbound event list and persists the case transition to SentinelDbContext.

### 4.2 SentinelStateMachine

**Role.** Six-tier case state engine.

Lives in `Sentinel.Escalation.Module/StateMachine/SentinelStateMachine.cs`. Implements the Observation, Technical-Nudge, Operations, Compliance, Executive and Regulatory-Readiness tiers, gating every transition against the current tier's exit criteria. Regulatory-Readiness is human-gated and requires an explicit sovereign actor ack.

### 4.3 SlaResolutionService

**Role.** Tier-aware SLA resolver.

Lives in `Sentinel.Escalation.Module/Services/SlaResolutionService.cs`. Resolves the per-tier SLA window (24h / 48h / 72h / 120h / 168h) against the case's current tier and emits deadline events to KorePulse. SLA miss triggers the next tier; there is no silent extension.

### 4.4 SentinelDocumentService

**Role.** Evidence-pack composer.

Lives in `Sentinel.Escalation.Module/Services/SentinelDocumentService.cs` and composes the per-tier evidence pack (technical inquiry, ops evidence, compliance notice, executive brief, regulatory pack). Every document is immutable, SHA-256 hashed and retained via AzureBlobStorageService.

### 4.5 SentinelTimerService

**Role.** SLA-clock driver.

Lives in `Sentinel.Escalation.Module/Services/SentinelTimerService.cs`. Drives the per-case SLA clocks, emits deadline-approaching and deadline-breached events to KorePulse, and writes breach transitions back into the state machine.

### 4.6 InboundSignalProcessor

**Role.** Arming-rule decider.

Lives in `Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` and implements ProcessSignalAsync + EvaluateArmingCondition. Admits a case only when settlementConfirmed is true, beneficiary.account or beneficiary.iban is present, amount matches the KoreID correlation and rejectReturned is false.

### 4.7 EvidencePackGenerator

**Role.** Immutable evidence composer.

Lives in `Sentinel.Inbound.Module/Services/EvidencePackGenerator.cs`. Emits an evidence pack on every arming transition — correlation ids, ledger-hash, posting-timestamp, absence-of-ack proof and the inbound signal envelope — retained in KoreAudit under the sovereign evidence retention class.

### 4.8 SlaEngine

**Role.** Per-tier deadline enforcer.

Lives in `Sentinel.Inbound.Module/Services/SlaEngine.cs` and stamps every arming transition with the next-tier deadline. Couples with NarrativeChangeDetector to short-circuit tier progression when the inbound narrative is materially refreshed.

### 4.9 BankEscalationRouter

**Role.** Outbound escalation dispatcher.

Lives in `Sentinel.Inbound.Module/Services/BankEscalationRouter.cs` and dispatches per-tier escalations to the upstream bank / correspondent. Tier content is composed by RegulatorBriefingGenerator for Tier-4+; Tier-5 requires the human gate before egress.

### 4.10 SentinelPersonaService

**Role.** Persona-bound automation.

Lives in `Sentinel.Persona.Module/Services/SentinelPersonaService.cs`. Implements ProcessAsync and TrainPersonaAsync so every automated Sentinel action is bound to a sovereign persona. Exposes a gRPC contract through Sentinel.PersonaGrpcService for service-identity callers.

### 4.99 Operational Flow

The canonical operational flow of Sentinel Extensions is:

**Observe → Arm → Escalate → Evidence → Remediate → Close**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Sentinel Extensions exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 5.1 Contract — SentinelCaseActionRequestDto

```json
{
  "request_id": "req_KORE_1a2b3c4d5e6f708192a3b4c5d6e7f809",
  "case_id": "case_KORE_7f8091a2b3c4d5e6",
  "tier_from": "OPERATIONS_ESCALATION",
  "tier_to":   "COMPLIANCE_NOTICE",
  "actor": {
    "kore_id":       "koreid://prod/sovereign-operator/2026",
    "persona":       "sentinel.operator.sovereign",
    "entitlement":   "sentinel.escalation.tier.advance",
    "lick_signature":"cd3e4f506172a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c"
  },
  "reason": "UNEXPLAINED_NON_RESPONSE",
  "evidence_refs": [
    "evidence://pack/sentinel/case_KORE_7f8091a2b3c4d5e6/technical-inquiry",
    "evidence://pack/sentinel/case_KORE_7f8091a2b3c4d5e6/ops-evidence"
  ],
  "sla_ref": "sla://prod/sentinel/tier-3/120h",
  "uetr": "3e4f506172a3b4c5d6e7f8091a2b3c4d5e6f"
}
```

### 5.2 5.2 REST — Evaluate an inbound signal against the arming rule

```bash
curl -sS -X POST "https://korenet.api/sentinel/inbound/evaluate" \
  -H "Authorization: Bearer $KOREID_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
        "signal_id": "sig_KORE_9a8b7c6d5e4f3021",
        "settlement_confirmed": true,
        "beneficiary": {
          "kore_id": "koreid://prod/institutional-beneficiary/2026",
          "account": "ZA-ZAR-5020-1437-6691",
          "iban":    "GB82WEST12345698765432"
        },
        "amount":    "2500000.00",
        "currency":  "USD",
        "kore_id":   "koreid://prod/institutional-originator/2026",
        "reject_returned": false,
        "uetr": "4f506172a3b4c5d6e7f8091a2b3c4d5e6f70"
      }'
```

### 5.3 5.3 Arming verdict envelope

```json
{
  "signal_id": "sig_KORE_9a8b7c6d5e4f3021",
  "armed": true,
  "arming_predicates": {
    "settlement_confirmed": true,
    "beneficiary_identified": true,
    "amount_correlated": true,
    "reject_returned": false
  },
  "case_id": "case_KORE_b3c4d5e6f708192a",
  "tier_initial": "OBSERVATION",
  "sla_deadline": "2026-04-22T20:21:18Z",
  "evidence_pack_ref": "evidence://pack/sentinel/case_KORE_b3c4d5e6f708192a/arming",
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-ARMB3C4D5E6",
    "tx_id": "kore-chain://anchor/0xc5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4"
  },
  "uetr": "4f506172a3b4c5d6e7f8091a2b3c4d5e6f70"
}
```

## 6. Security & Compliance

Security in Sentinel Extensions is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Adversary modifies an evidence pack between generation and regulator disclosure. | EvidencePackGenerator emits SHA-256 hashed evidence retained immutably in AzureBlobStorageService; the hash is anchored on KoreChain. |
| Repudiation | Counterparty denies receipt of a tier escalation. | BankEscalationRouter retains per-tier egress envelopes and the NarrativeChangeDetector event stream; every egress is KoreAudit-retained. |
| Denial of Service | Adversary floods the inbound signal surface to force false armings. | InboundSignalProcessor admits signals only on the ARMING rule (four-part conjunction). Per-source quotas at the ingress; Sentinel base-module posture escalates a ingress breach. |
| Information Disclosure | Regulator-bound evidence pack leaks internal counterparty identities. | RegulatorBriefingGenerator composes tier-5 material under a redaction envelope scoped to the jurisdiction; regulator-bound exports are entitlement-gated. |
| Elevation of Privilege | Caller attempts to advance a case to Tier-5 without the human gate. | SentinelStateMachine refuses Tier-5 transitions without an explicit sovereign actor ack; the human gate is mode=SINGLE_STEP, required_actor-bound and non-delegable. |
| Spoofing | Caller forges a SentinelCaseActionRequestDto under a service identity they do not hold. | Workflow validator rejects unsigned requests; service-identity callers carry a LICK envelope bound to the persona. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK on every service-identity case-action.
- SHA-256 on every evidence artefact; hash anchored on KoreChain.
- AES-256-GCM on AzureBlobStorageService-retained evidence.
- TLS 1.3 with mutual authentication on every gRPC hop.
- Deterministic event ordering under KorePulse sequence.

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendation 20 (Suspicious Transaction Reports) | Sentinel escalation feeds regulator-bound STR composition. |
| Basel BCBS 239 | Risk-data aggregation and escalation discipline. |
| CPMI-IOSCO PFMI Principles 15 + 17 | General business risk and operational risk on monitoring. |
| POPIA / GDPR Article 5 + 32 | Minimisation and security of persona data in evidence packs. |
| ISO/IEC 27001:2022 Annex A.16 | Information-security incident management. |

### 6.4 Fail-Closed Posture

Sentinel Extensions is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Sentinel Extensions is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Case action latency p95 | ≤ 350 ms | submit to state-machine decision |
| Arming decision latency p95 | ≤ 700 ms | inbound signal to arming verdict |
| Evidence-pack completeness | 100% | every tier transition produces a full evidence pack |
| SLA miss rate | ≤ 0.5% | tier SLA windows honoured |
| Idempotency collision | 0 | duplicate request-id short-circuits to prior response |
| Human gate latency | ≤ 15 min | Tier-5 readiness to human ack |

### 7.2 Runbook Triggers

- **SLA deadline approaching without operator action.** SentinelTimerService emits a deadline-approaching event to KorePulse; the operator on duty is paged; if the SLA breaches, the state machine advances to the next tier automatically.
- **Arming-rule conjunction short by one predicate.** InboundSignalProcessor emits a non-arming evidence event; the signal is not admitted; the upstream bank is asked to re-present the missing predicate before arming.
- **Evidence-pack hash mismatch.** SentinelDocumentService refuses retention; the case is held pending recomposition; any outbound tier material is withheld until the evidence pack is re-signed and re-anchored.
- **Tier-5 human gate not acknowledged within the declared window.** BankEscalationRouter withholds the regulator-bound egress; the human gate is re-notified through the operator backup channel; the case remains in Tier-5 readiness.
- **SentinelPersona drift.** SentinelPersonaService TrainPersonaAsync is withheld; the existing persona is frozen; any automated action under the drifting persona is suspended until retraining is signed off.

### 7.3 Observability Surface

- Prometheus: sentinel_extensions_case_action_latency_seconds histogram per tier.
- Prometheus: sentinel_extensions_arming_decision_latency_seconds histogram per source.
- Prometheus: sentinel_extensions_sla_breach_total counter per tier.
- Prometheus: sentinel_extensions_tier_transition_total counter (from → to).
- Grafana: Sentinel Extensions Sovereign Overview dashboard (tier, persona, corridor).
- KorePulse: sentinel.armed / escalated / tier-advanced / evidenced / closed events.
- KoreAudit: per-case immutable trail retained for the sovereign monitoring retention class.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Arming evidence pack | InboundSignalProcessor-emitted bundle with settlementConfirmed + beneficiary + amount + rejectReturned predicates |
| Tier transition envelope | SentinelStateMachine-emitted envelope with from-tier, to-tier and reason |
| Per-tier outbound material | RegulatorBriefingGenerator / SentinelDocumentService composed document |
| Evidence-pack hash anchor | KoreChain anchor with SHA-256 evidence-pack hash |
| Human-gate ack envelope | Sovereign actor LICK-signed ack retained in KoreAudit |

## 8. Deployment Footprint

The production footprint of Sentinel Extensions is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — sentinel-extensions namespace (sub-namespaces per module) |
| Namespace | sentinel-escalation-prod / sentinel-inbound-prod / sentinel-persona-prod |
| Runtime | .NET 10 (`Sentinel.Escalation.Module.csproj` + `Sentinel.Inbound.Module.csproj` + `Sentinel.Persona.Module.csproj`) + Azure Logic Apps + Azure Service Bus |
| Container image | kmsacr.azurecr.io/sentinel-extensions:v1.0.0-g04c07820fdbd (per-module tags cut from the stack manifest) |
| Replica topology | escalation 6 workflow / 4 state-machine / 4 sla / 4 document / 2 timer · inbound 8 signal-processor / 4 evidence-pack / 4 sla-engine / 4 bank-router / 2 narrative-detector · persona 4 process / 2 train |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; NVMe-backed persistent volume for SentinelDbContext and evidence retention; dedicated Service Bus namespace for tier events |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Sentinel Extensions holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| Sentinel | Enforcement posture and base-module signal bus consumed by the extensions surface. |
| KoreID | Sovereign actor identity on every case action; persona binding on human-gate ack. |
| KoreNet.API | Inbound signal admission surface from upstream banks and correspondents. |
| LICK | HMAC-SHA256 LICK envelopes on service-identity case actions. |
| KoreVault | Key custody for evidence-pack signing and regulator-bound egress. |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KorePulse | Tiered event bus for armed / escalated / tier-advanced / evidenced / closed signals. |
| KoreAudit | Immutable per-case trail retained under the monitoring retention class. |
| KoreLedger | Finality correlation on Tier-0 / Tier-1 cases that touch posted transactions. |
| KoreChain | Anchoring of every tier transition and evidence-pack hash. |
| RegulatoryGateway | Regulator-bound egress at Tier-5 readiness under human gate. |
| PaymentFinality | Crystallisation feedback on cases whose evidence touches finality discipline. |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Sentinel Extensions. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Escalation Workflow | A standing sovereign commitment of Sentinel Extensions — case state machine, sla resolution, evidence document service. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Inbound Arming Rule | A standing sovereign commitment of Sentinel Extensions — settlementconfirmed and beneficiary identity and amount match and no reject-returned. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Persona-Bound Automation | A standing sovereign commitment of Sentinel Extensions — persona service trains and invokes sovereign sentinel personas. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Idempotent Case Actions | A standing sovereign commitment of Sentinel Extensions — every case action is request-id-keyed and replay-safe. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Pack Discipline | A standing sovereign commitment of Sentinel Extensions — every arming, transition and closure emits an immutable evidence pack. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tiered Escalation | A standing sovereign commitment of Sentinel Extensions — observation, technical-nudge, operations, compliance, executive and regulatory-readiness tiers. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed SLA | A standing sovereign commitment of Sentinel Extensions — sla breach escalates; it never silently extends. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Arm | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Escalate | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Remediate | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Close | A declared step in the canonical operational flow of Sentinel Extensions. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Sentinel Extensions. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Sentinel Extensions falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Sentinel Extensions is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Sentinel Extensions is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Sentinel Extensions operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Sentinel Extensions produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'sentinel-extensions' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Sentinel Extensions in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Adversary modifies an evidence pack between generation and regulator disclosure.

**Adversary intent.** An actor attempts the following against Sentinel Extensions: adversary modifies an evidence pack between generation and regulator disclosure.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** EvidencePackGenerator emits SHA-256 hashed evidence retained immutably in AzureBlobStorageService; the hash is anchored on KoreChain.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel-extensions.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Counterparty denies receipt of a tier escalation.

**Adversary intent.** An actor attempts the following against Sentinel Extensions: counterparty denies receipt of a tier escalation.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** BankEscalationRouter retains per-tier egress envelopes and the NarrativeChangeDetector event stream; every egress is KoreAudit-retained.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel-extensions.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Adversary floods the inbound signal surface to force false armings.

**Adversary intent.** An actor attempts the following against Sentinel Extensions: adversary floods the inbound signal surface to force false armings.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** InboundSignalProcessor admits signals only on the ARMING rule (four-part conjunction). Per-source quotas at the ingress; Sentinel base-module posture escalates a ingress breach.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sentinel-extensions.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Sentinel Extensions from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Sentinel Extensions. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Sentinel Extensions over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

Sentinel Extensions performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Arm.**

Sentinel Extensions performs the `arm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Escalate.**

Sentinel Extensions performs the `escalate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Evidence.**

Sentinel Extensions performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Remediate.**

Sentinel Extensions performs the `remediate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Close.**

Sentinel Extensions performs the `close` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Sentinel Extensions are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| SNE-R-01 | Inbound signal admitted without the full four-part arming conjunction. | High | InboundSignalProcessor.EvaluateArmingCondition enforces settlementConfirmed + beneficiary (account OR iban) + amount correlation + rejectReturned=false; a missing predicate produces a non-arming evidence event. |
| SNE-R-02 | Tier transition executed without a valid SLA breach or operator action. | High | SentinelStateMachine gates every transition against the SlaResolutionService verdict and the case's current tier; unauthorised transitions fail-closed and are evidenced. |
| SNE-R-03 | Evidence-pack hash mismatch between generation and regulator disclosure. | High | SentinelDocumentService SHA-256 hashes every evidence artefact, anchors the hash on KoreChain, and refuses retention on hash mismatch; regulator-bound egress verifies the hash against the anchor. |
| SNE-R-04 | Tier-5 escalation egressed without the human gate. | High | Tier-5 is human-gated in SentinelStateMachine; BankEscalationRouter withholds regulator-bound egress until the sovereign actor acknowledgement is retained; delegation is not permitted. |
| SNE-R-05 | Persona drift causes automated action under a misaligned identity. | Medium | SentinelPersonaService freezes the drifting persona, withholds TrainPersonaAsync until retraining is signed off, and suspends any automated action under the persona until reinstatement. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Case action latency p95 | ≤ 350 ms | submit to state-machine decision |
| Arming decision latency p95 | ≤ 700 ms | inbound signal to arming verdict |
| Evidence-pack completeness | 100% | every tier transition produces a full evidence pack |
| SLA miss rate | ≤ 0.5% | tier SLA windows honoured |
| Idempotency collision | 0 | duplicate request-id short-circuits to prior response |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendation 20, *Reporting of Suspicious Transactions*.
- Basel Committee on Banking Supervision, BCBS 239, *Principles for Effective Risk Data Aggregation and Risk Reporting*.
- CPMI-IOSCO, *Principles for Financial Market Infrastructures*, Principles 15 and 17 (General Business Risk, Operational Risk).
- Protection of Personal Information Act (South Africa) / GDPR (EU) Articles 5 and 32.
- ISO/IEC 27001:2022 Annex A.16 — Information-security incident management.
- ISO 20022 pacs.002 (Financial Institution to Financial Institution Payment Status Report) — inbound settlement confirmation reference.
- `Sentinel.Escalation.Module/Services/SentinelWorkflowService.cs` — internal implementation.
- `Sentinel.Escalation.Module/StateMachine/SentinelStateMachine.cs` — internal state engine.
- `Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` — internal arming rule.
- `Sentinel.Inbound.Module/Services/EvidencePackGenerator.cs` — internal evidence composer.
- `Sentinel.Persona.Module/Services/SentinelPersonaService.cs` — internal persona surface.
- KoreNet Whitepaper KN-WP-008, *Sentinel — Sovereign Monitoring and Enforcement*.
- KoreNet Whitepaper KN-WP-020, *KorePulse — Sovereign Signal Bus*.

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-057.*
