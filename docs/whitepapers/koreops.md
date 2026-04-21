# KoreOps — Sovereign operations control plane — runbook engine, incident crystallisation and evidence retention

**Publication.** KN-WP-074 · Core Platform · Operations
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreOps is the sovereign operations control plane of the Kore
Nation. It is the authoritative surface for runbook execution,
incident crystallisation and operator-evidence retention across
every module in the platform. Every operator action that
affects a live corridor, rail, module or customer transits
KoreOps — a runbook is not executable until it is quorum-signed,
an incident is not closable until it is classified and evidence-
sealed, and an operator action is not attested until Sentinel
has registered its concurrence. KoreOps does not hold customer
value; it holds the operational integrity of the platform.

A KoreOps incident is a durable construct. It is admitted with
a severity, a classification, a corridor and module scope and
a responder identity; it accumulates KorePulse signals, operator
notes, runbook invocations and Sentinel postures across its
life; and it closes only when its evidence envelope is LICK-
sealed and anchored on KoreChain. Runbooks are published by
governance with per-runbook quorum policy — a runbook that
moves value, lifts a quota, rotates a key or admits a corridor
requires a higher-quorum signer set than one that emits a
diagnostic snapshot. Every runbook invocation is recorded with
the invoker's KoreID, the parameters, the concurrence posture
and the outcome digest.

KoreOps is paired with Sentinel (incident escalation + dual
review), KorePulse (signal bus), KoreAudit (evidence retention),
RegulatoryGateway (regulator disclosure), PaymentFinality
(finality incident coupling), KoreOrch (saga incident coupling),
OmniView (operator dashboards) and LICK (envelope sealing).
It operates under the Kore Society Sovereign DAO Cooperative's
operations mandate, with the Sovereign Operator accountable for
incident discipline, evidence integrity and Sentinel concurrence.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreOps inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreOps operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreOps carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Runbook Sovereignty | Every runbook quorum-signed before it is callable |
| Incident Crystallisation | Every incident captured, classified and evidence-sealed |
| Observability Mandate | KorePulse signals and traces on every operator action |
| Escalation Discipline | Sentinel escalation path for every severity class |
| Evidence Retention | Per-incident evidence retained under the regulatory class |
| Sentinel Concurrence | Operator actions dual-reviewed by Sentinel postures |

## 3. Scope & Positioning

**KoreOps is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Runbook Sovereignty, Incident Crystallisation, Observability Mandate, Escalation Discipline, Evidence Retention, Sentinel Concurrence |
| Primary flow | Observe → Classify → Respond → Remediate → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KorePulse, LICK, Sentinel, CorridorManagement |
| Downstream consumers (authoritative sinks) | KoreAudit, RegulatoryGateway, PaymentFinality, KoreOrch, OmniView, KoreChain |
| Regulatory classification | ISO 22301, ISO 27001 Annex A.16, NIST SP 800-61 |

**KoreOps is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreOps is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreOpsService

**Role.** Operator-action admission surface.

Admits every operator action — runbook invocation, runbook override, diagnostic snapshot, evidence request — binds it to the operator KoreID and drives it through the evidence pipeline.

### 4.2 RunbookRegistry

**Role.** Quorum-signed runbook catalogue.

Holds every callable runbook with its quorum policy, target module scope and evidence class; a runbook that is not registered or not quorum-signed is not callable.

### 4.3 RunbookExecutor

**Role.** Runbook execution engine.

Executes an admitted runbook step-by-step under its quorum policy, captures each step's invoker, parameters and outcome, and composes the runbook-invocation evidence envelope.

### 4.4 IncidentRegistry

**Role.** Incident admit / classify / close engine.

Admits every incident with a severity, classification, corridor and module scope; accumulates KorePulse signals and operator notes over the incident life; closes the incident only on evidence seal.

### 4.5 EvidenceSealer

**Role.** LICK-sealed evidence composer.

Composes the incident or runbook evidence envelope, LICK-seals it with HMAC-SHA256 and anchors the seal on KoreChain before close.

### 4.6 SentinelGate

**Role.** Dual-review posture check.

Consults Sentinel posture for the operator action; actions with incident posture require explicit Sentinel concurrence before they execute.

### 4.7 DisclosureRouter

**Role.** Regulator-disclosure composer.

Composes the breach-notification envelope under POPIA / GDPR Art. 33 / 34 when an incident crosses the disclosure threshold; dispatches through RegulatoryGateway.

### 4.8 OmniViewBridge

**Role.** Operator-dashboard surface.

Publishes live incident, runbook and posture state to OmniView so that operators and governance see the same crystallised view.

### 4.9 KoreOpsUetrSearchService

**Role.** UETR-indexed incident lookup.

Exposes the authoritative UETR-indexed search over incidents and runbook invocations, implemented in `KoreOps.Module/Services/KoreOpsUetrSearchService.cs`.

### 4.10 EvidenceVault

**Role.** Per-incident evidence archive.

Retains the incident record, the Sentinel posture trail, the runbook invocations, the LICK seal and the anchor record under the regulatory retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreOps is:

**Observe → Classify → Respond → Remediate → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreOps exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Invoke a quorum-signed runbook (gRPC)

```proto
rpc InvokeRunbook(RunbookRequest) returns (RunbookReceipt);

message RunbookRequest {
  string runbook_id = 1;
  string operator_kid = 2;
  map<string, string> parameters = 3;
  repeated string quorum_signatures = 4; // m-of-n signer set
  string sentinel_ticket = 5;
}

message RunbookReceipt {
  string runbook_id = 1;
  string invocation_id = 2;
  RunbookOutcome outcome = 3;            // OK | HELD | BLOCKED | FAILED
  string evidence_hash = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp invoked_at = 6;
}
```

### 5.2 Admit an incident (JSON)

```json
POST /v1/koreops/incident
Authorization: Bearer <koreops-operator-token>

{
  "incident_id": "koi_2026_04_19_007",
  "severity": "HIGH",
  "classification": "CORRIDOR_BREAK",
  "corridors": ["kn-zar-za", "kn-usd-us"],
  "modules": ["rtgsconnector", "korenow"],
  "responder_kid": "kid:ops_incident_commander_a",
  "initial_signals": [
    {"kind": "KorePulse", "name": "rail.break", "at": "2026-04-19T14:22:03Z"}
  ]
}
```

### 5.3 Close an incident with evidence (CLI)

```bash
koreops incident-close \
    --incident koi_2026_04_19_007 \
    --evidence-bundle /var/evidence/koreops/koi_2026_04_19_007/bundle.tar \
    --lick-seal \
    --anchor-triple \
    --report /var/evidence/koreops/koi_2026_04_19_007/close.json
```

## 6. Security & Compliance

Security in KoreOps is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the operator-action surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreOps admission gate and logged with the attempted identity. |
| Tampering | Altered incident payload in flight | Every incident carries a canonical SHA-256 hash; the KoreOps gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed incident | Every incident is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of incident evidence | KoreOps envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the operator-action surface | The KoreOps admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised platform-wide operator surface scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreOps gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every incident envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 22301 | Business continuity management |
| ISO 27001 Annex A.16 | Incident management |
| NIST SP 800-61 | Computer security incident handling |
| SOC 2 Type II | Incident response controls |
| POPIA / GDPR Art. 33 / 34 | Breach notification |

### 6.4 Fail-Closed Posture

KoreOps is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreOps is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Incident admit-to-classify p95 | ≤ 60 s | signal accept → severity set |
| Runbook execution attestation | 100% | every action attested under quorum |
| Evidence seal rate | 100% | incident evidence LICK-sealed before close |
| Sentinel dual-review | 100% | operator action concurred by Sentinel posture |
| KoreOps evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreOps anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreOps runbook invocation stall.** A runbook invocation fails to advance within its SLO; the KoreOps gate holds the incident, emits a `ops.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreOps sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreOps gate holds admission, the incident is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreOps triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreOps anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreOps evidence-seal failure.** The LICK sealer fails to seal a incident at close; the incident is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `ops.admitted`, `ops.advanced`, `ops.held`, `ops.released`, `ops.anchored`, `ops.closed`.
- Metrics: `ops_admit_latency_ms`, `ops_advance_latency_ms`, `ops_anchor_latency_ms`, `ops_hold_count`, `ops_close_count`.
- Traces: admit → classify → advance → anchor → close, with the incident UETR as the span key.
- Dashboards: KoreOps Funnel, KoreOps Corridor Posture, KoreOps Anchor Health, KoreOps Evidence Integrity.
- Per-incident UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-incident envelope hash | Canonical SHA-256 retained on close |
| Per-incident LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-incident anchor triple | KoreChain + BTC + ETH block heights |
| Per-incident Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreOps is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreops namespace |
| Namespace | koreops-prod |
| Runtime | .NET 10 (`KoreOps.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koreops:v1.0.0-gf9cb45101dc4 |
| Replica topology | 4 admit / 4 classifier / 6 runbook-executor / 4 evidence-sealer / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for runbook DAG |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreOps holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Operator + runbook signer identity |
| KorePulse | Signal ingest for incident admission |
| LICK | Runbook and incident envelope sealing |
| Sentinel | Dual-review concurrence on every action |
| CorridorManagement | Corridor scope on incidents |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreAudit | Incident-evidence retention |
| RegulatoryGateway | Breach-notification disclosure |
| PaymentFinality | Finality-incident coupling |
| KoreOrch | Saga-incident coupling |
| OmniView | Operator dashboards and incident surfaces |
| KoreChain | Incident-seal anchor |
| Sentinel | Post-action posture update |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreOps. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Runbook Sovereignty | A standing sovereign commitment of KoreOps — every runbook quorum-signed before it is callable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Incident Crystallisation | A standing sovereign commitment of KoreOps — every incident captured, classified and evidence-sealed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Observability Mandate | A standing sovereign commitment of KoreOps — korepulse signals and traces on every operator action. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Escalation Discipline | A standing sovereign commitment of KoreOps — sentinel escalation path for every severity class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Retention | A standing sovereign commitment of KoreOps — per-incident evidence retained under the regulatory class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Concurrence | A standing sovereign commitment of KoreOps — operator actions dual-reviewed by sentinel postures. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of KoreOps. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of KoreOps. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Respond | A declared step in the canonical operational flow of KoreOps. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Remediate | A declared step in the canonical operational flow of KoreOps. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreOps. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreOps. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to regulatorygateway | A versioned, signed, policy-bound interface with regulatorygateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreOps falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreOps is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreOps is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreOps operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreOps produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreops' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreOps in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the operator-action surface

**Adversary intent.** An actor attempts the following against KoreOps: fabricated caller identity on the operator-action surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreOps admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreops.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered incident payload in flight

**Adversary intent.** An actor attempts the following against KoreOps: altered incident payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every incident carries a canonical SHA-256 hash; the KoreOps gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreops.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed incident

**Adversary intent.** An actor attempts the following against KoreOps: counterparty denies a completed incident. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every incident is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreops.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreOps from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreOps. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreOps over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

KoreOps performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

KoreOps performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Respond.**

KoreOps performs the `respond` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Remediate.**

KoreOps performs the `remediate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KoreOps performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreOps are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KOP-01 | Runbook invoked without quorum signature set | Catastrophic | RunbookRegistry refuses invocation without a complete quorum envelope; invocation attempts anchored; residual Low. |
| RR-KOP-02 | Incident closed without evidence seal | High | IncidentRegistry refuses close without EvidenceSealer completion; audit replay flags any close-without-seal; residual Low. |
| RR-KOP-03 | Operator identity binding mismatch | High | Caller KoreID validated against the runbook's authorised signer set; mismatched invocations refused; residual Low. |
| RR-KOP-04 | Breach-notification deadline missed | High | DisclosureRouter enforces POPIA / GDPR Art. 33 72-hour clock; deadline approach pages governance; residual Low. |
| RR-KOP-05 | Sentinel concurrence stale at runbook invoke | Medium | SentinelGate refreshes posture on invoke and blocks stale posture beyond 30 seconds; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Incident admit-to-classify p95 | ≤ 60 s | signal accept → severity set |
| Runbook execution attestation | 100% | every action attested under quorum |
| Evidence seal rate | 100% | incident evidence LICK-sealed before close |
| Sentinel dual-review | 100% | operator action concurred by Sentinel posture |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 22301 — Business continuity management systems
- ISO 27001 Annex A.16 — Incident management
- NIST SP 800-61 — Computer security incident handling
- NIST SP 800-53 IR — Incident response control family
- SOC 2 Type II — Incident response controls
- POPIA / GDPR Article 33 / 34 — Breach notification
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreOps.Module/Services/KoreOpsUetrSearchService.cs`
- KoreNet internal: `Sentinel.Module` — dual-review concurrence + escalation
- KoreNet internal: `KoreAudit.Module` — incident-evidence retention
- KoreNet internal: `KorePulse.Module` — operator-action signal bus
- KoreNet internal: `RegulatoryGateway.Module` — breach-notification disclosure

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-074.*
