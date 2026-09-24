# GSSC — Global Systemic Stability Controller — KoreNet + Kore Nation meta-orchestrator

**Publication.** KN-WP-102 · Core Platform · Systemic Stability
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

GSSC — the Global Systemic Stability Controller — is the Kore Nation's
meta-orchestrator for systemic posture. It is the single module authorised
to observe every sovereign surface of the platform, compose a
stability directive against that observation, dispatch the directive
across every arm of KoreNet, capture the evidence of execution, and
crystallise the evidence packet on KoreChain. No other module in the
platform may compose a sovereign stability directive. Every tick of the
GSSC stability loop is evidence-backed, quorum-gated and replayable.

GSSC observes through the canonical sovereign lenses — Sentinel incident
backlog, KorePulse signal stream, OmniView visibility badges, Payment
Finality backlog, Money Supply aggregates, Corridor Management posture,
Visibility Engine drift scores — and composes its decision through a
Decision Engine that admits only signed inputs. A decision that cannot
be evidence-backed is not emitted; instead, a stability `HOLD` directive
is dispatched with the specific gap surfaced to the operator quorum.
When the decision is emitted, the Directive Dispatcher fans it out to
every target arm under a deterministic UETR, the target arms
acknowledge, and the resulting evidence packet is retained under a
retention class mandated by Regulatory Gateway and anchored on
KoreChain.

GSSC is paired with KorePulse (signal bus), Sentinel (incident fabric),
KoreOrchestrator (workflow arm), KORS.GoLive (activation pipeline),
Kore Nation (sovereign lens), OmniView (visibility badges), Visibility
Engine (drift surface) and Payment Finality (crystallisation surface).
It operates under the Kore Society Sovereign DAO Cooperative's
stability mandate, with the Sovereign Operator accountable for
stability-loop integrity, directive discipline and evidence retention.

Mode-override is a first-class surface of GSSC. The sovereign operator
quorum may override the autonomous posture of the platform with a
quorum-signed envelope; the override is anchored on KoreChain, surfaced
on OmniView, and remains in force until explicitly lifted by the same
quorum. At no point does GSSC tolerate a silent override.

This white paper defines, in sovereign institutional terms, the constitutional role of GSSC inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *GSSC operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

GSSC carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Systemic Stability Posture | Continuous closed-loop stability over every live corridor |
| Decision Engine | Evidence-backed directive selection with quorum override |
| Directive Dispatch | Fan-out of sovereign directives to every arm of the platform |
| Evidence Packet | Every directive carries a replayable evidence envelope |
| Mode Override Protocol | Quorum-signed override of autonomous posture |
| Omnivision Coupling | Stability dashboard surfaced across every sovereign lens |
| KoreChain Anchoring | Every stability tick anchored on the triple ledger |

## 3. Scope & Positioning

**GSSC is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Systemic Stability Posture, Decision Engine, Directive Dispatch, Evidence Packet, Mode Override Protocol, Omnivision Coupling, KoreChain Anchoring |
| Primary flow | Observe → Decide → Dispatch → Evidence → Anchor |
| Upstream dependencies (authoritative sources) | KorePulse, Sentinel, OmniView, MoneySupply, visibilityengine, PaymentFinality |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, kors, Sentinel, PaymentFinality, KoreChain, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, BIS Principles for Financial Market Infrastructures, ISO 22301 |

**GSSC is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

GSSC is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 GSSCOrchestratorService

**Role.** Authoritative stability loop orchestrator.

Runs the canonical observe/decide/dispatch loop of the Global Systemic Stability Controller. Lives in `GSSC.Module/Services/GSSCOrchestratorService.cs` and exposes its gRPC surface through `GSSCGrpcService`.

### 4.2 DecisionEngineService

**Role.** Evidence-backed directive selection.

Composes a sovereign stability directive from the live Sentinel, KorePulse, OmniView, Money Supply and Visibility Engine inputs; refuses to emit a directive on any unresolved input gap.

### 4.3 DirectiveDispatcherService

**Role.** Fan-out to every sovereign arm.

Dispatches the composed directive to the registered target arms (KoreOrchestrator, KORS, Sentinel, Payment Finality, Visibility Engine); collects per-arm acknowledgement within the dispatch window.

### 4.4 EvidencePacketService

**Role.** Replayable evidence envelope composer.

Packages each stability tick into a canonical evidence packet (inputs, decision, dispatch set, acknowledgements, anchor block) and retains it under the GSSC retention class.

### 4.5 StabilityLoopWorker

**Role.** Continuous loop driver.

Background worker that drives the stability loop at the declared cadence; back-pressures the decision engine on congested downstream arms and escalates on loop stall.

### 4.6 DashboardService

**Role.** Sovereign stability pane.

Exposes the live stability dashboard consumed by OmniView and the sovereign operator quorum; every data point is sourced from an anchored evidence packet.

### 4.7 ModeOverrideHandler

**Role.** Quorum-signed autonomy override.

Admits an operator-quorum-signed override of the autonomous posture; anchors the override envelope on KoreChain and surfaces it on OmniView until explicitly lifted.

### 4.8 GSSCGrpcService

**Role.** External gRPC surface.

Publishes the canonical stability directive, dashboard and mode-override interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.9 GSSCUetrSearchService

**Role.** UETR-indexed directive lookup.

Exposes authoritative UETR-indexed search over historical stability directives, drawn from the retained evidence packets and the KoreChain anchor index.

### 4.10 GSSCHub

**Role.** SignalR event bus.

Streams stability ticks, directive dispatches and mode-override events to dashboard clients; every payload carries the anchor block and evidence-packet hash.

### 4.99 Operational Flow

The canonical operational flow of GSSC is:

**Observe → Decide → Dispatch → Evidence → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

GSSC exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Emit a stability directive (gRPC)

```proto
rpc EmitDirective(DirectiveRequest) returns (DirectiveReceipt);

message DirectiveRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string cycle_id = 2;             // stability-loop cycle identifier
  DirectiveKind kind = 3;          // HOLD | NORMALISE | COMPRESS | EXPAND | OVERRIDE
  string evidence_packet = 4;      // hash of the composed evidence packet
  repeated string target_arms = 5; // KoreOrchestrator, KORS, Sentinel, PaymentFinality, VisibilityEngine
  google.protobuf.Timestamp issued_at = 6;
}

message DirectiveReceipt {
  string uetr = 1;
  DirectiveState state = 2;        // DISPATCHED | ACKNOWLEDGED | ANCHORED | HELD
  string anchor_block = 3;
  google.protobuf.Timestamp anchored_at = 4;
}
```

### 5.2 Mode-override envelope (JSON)

```json
POST /v1/gssc/mode-override
Authorization: Bearer <koreid-governance-token>

{
  "override_id": "gssc_ovr_2026q2_4e9a1b7c3d82",
  "cycle_id": "gssc_cycle_2026-04-19T14:00Z",
  "new_mode": "COMPRESS",
  "justification": "liquidity envelope drift > 12% on kn-usd-us corridor",
  "quorum": [
    {"signer_kid": "kid:ops_a", "sig": "bls:0x7f2a91..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0xa18c4d..."},
    {"signer_kid": "kid:kore_nation_1", "sig": "bls:0x5b30c2..."}
  ],
  "retention_class": "GOVERNANCE_10Y"
}
```

### 5.3 Replay a directive (CLI)

```bash
gssc replay-directive \
    --uetr 7a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f \
    --include-evidence-packet \
    --report /var/evidence/gssc/directive-replay.json
```

## 6. Security & Compliance

Security in GSSC is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated sovereign directive input | Every upstream input is signed by the source module under a LICK-signed service identity; unsigned inputs are refused at admission. |
| Tampering | Altered directive payload in flight | Directive envelope carries a canonical hash; the hash is anchored before dispatch and re-verified by each target arm on receipt. |
| Repudiation | Operator denies an emergency override | Override envelope is m-of-n signed, LICK-sealed and KoreChain-anchored; repudiation requires producing a conflicting anchored record, which cannot exist. |
| Information Disclosure | Leak of stability-decision evidence | Evidence packets are scoped to the GSSC retention lens and encrypted at rest; cross-lens reads are denied by KoreVault scope. |
| Denial of Service | Flood of override requests | Override admission is rate-limited per operator persona and guarded by Sentinel; excess traffic is shed before envelope verification. |
| Elevation of Privilege | Attempt to dispatch a directive outside the registered arm set | Target arm set is quorum-provisioned; out-of-set targets fail dispatch pre-flight with a refused packet retained for audit. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every stability directive and evidence packet
- BLS threshold signatures on sovereign mode-override envelopes
- SHA-256 canonical hash on every directive anchored on KoreChain
- TLS 1.3 with mutual authentication on every GSSC gRPC channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk and systemic continuity |
| BIS Principles for Financial Market Infrastructures | Systemic oversight |
| ISO 22301 | Business continuity management |
| ISO 27001 Annex A.17 | Information security aspects of business continuity |
| SOC 2 Type II | Availability and integrity of control surfaces |

### 6.4 Fail-Closed Posture

GSSC is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

GSSC is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Stability loop cadence | ≤ 5 s | observe → decide → dispatch round-trip |
| Directive dispatch success | ≥ 99.98% | first-pass acknowledgement by target arm |
| Mode-override quorum success | 100% | every override m-of-n signed |
| Evidence packet completeness | 100% | every tick carries a complete packet |
| Anchor backlog | 0 | no unanchored directive at the close of cycle |

### 7.2 Runbook Triggers

- **Decision input gap.** Sentinel or KorePulse fails to emit a signal within the loop window; DecisionEngine emits a `HOLD` directive; operator quorum paged; loop extends until inputs recover.
- **Arm dispatch refused.** A target arm refuses dispatch; directive re-composed against a reduced arm set; operator quorum paged; Sentinel incident opened against the refusing arm.
- **Override quorum incomplete.** Mode-override request carries an incomplete signer set; ModeOverrideHandler holds open until quorum met or window expires; explicit refusal packet retained on expiry.
- **Anchor backlog drift.** Anchor latency drifts beyond the declared envelope; KorePulse alert fires; anchor worker scaled; operator quorum paged; loop cadence compressed until backlog clears.

### 7.3 Observability Surface

- KorePulse signals: `gssc.observed`, `gssc.decided`, `gssc.dispatched`, `gssc.acknowledged`, `gssc.anchored`, `gssc.overridden`.
- Metrics: `loop_latency_ms`, `decision_latency_ms`, `dispatch_ack_rate`, `override_quorum_rate`, `anchor_backlog`.
- Traces: observe → decide → dispatch → acknowledge → evidence → anchor.
- Dashboards: Stability Loop, Directive Dispatch Health, Override History, Anchor Backlog.
- Per-stability UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-tick evidence packet | GSSC retention lens + KoreChain anchor |
| Per-directive dispatch record | Canonical dispatch envelope |
| Per-override envelope | m-of-n sovereign signer seal |
| Per-tick dashboard snapshot | OmniView badge record |

## 8. Deployment Footprint

The production footprint of GSSC is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — gssc namespace |
| Namespace | gssc-prod |
| Runtime | .NET 10 (`GSSC.Module.csproj`) + gRPC + SignalR |
| Container image | kmsacr.azurecr.io/gssc:v1.0.0-g4ea9e1023254 |
| Replica topology | 4 observe / 4 decide / 4 dispatch / 2 evidence / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for decision engine and loop worker |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

GSSC holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KorePulse | Signal-bus tick ingest |
| Sentinel | Incident backlog signal |
| OmniView | Visibility-badge input |
| MoneySupply | Aggregate drift signal |
| visibilityengine | Multi-ledger drift score |
| PaymentFinality | Finality-backlog signal |
| KoreID | Operator persona identity |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Workflow directive target |
| kors | Activation pipeline target |
| Sentinel | Escalation target on held loop |
| PaymentFinality | Finality compression target |
| KoreChain | Directive anchor |
| OmniView | Dashboard publication |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of GSSC. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Systemic Stability Posture | A standing sovereign commitment of GSSC — continuous closed-loop stability over every live corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Decision Engine | A standing sovereign commitment of GSSC — evidence-backed directive selection with quorum override. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Directive Dispatch | A standing sovereign commitment of GSSC — fan-out of sovereign directives to every arm of the platform. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Packet | A standing sovereign commitment of GSSC — every directive carries a replayable evidence envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Mode Override Protocol | A standing sovereign commitment of GSSC — quorum-signed override of autonomous posture. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Omnivision Coupling | A standing sovereign commitment of GSSC — stability dashboard surfaced across every sovereign lens. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchoring | A standing sovereign commitment of GSSC — every stability tick anchored on the triple ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of GSSC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Decide | A declared step in the canonical operational flow of GSSC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of GSSC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of GSSC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of GSSC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within GSSC. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to kors | A versioned, signed, policy-bound interface with kors. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by GSSC falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in GSSC is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

GSSC is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

GSSC operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by GSSC produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'gssc' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by GSSC in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated sovereign directive input

**Adversary intent.** An actor attempts the following against GSSC: fabricated sovereign directive input. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every upstream input is signed by the source module under a LICK-signed service identity; unsigned inputs are refused at admission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gssc.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered directive payload in flight

**Adversary intent.** An actor attempts the following against GSSC: altered directive payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Directive envelope carries a canonical hash; the hash is anchored before dispatch and re-verified by each target arm on receipt.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gssc.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Operator denies an emergency override

**Adversary intent.** An actor attempts the following against GSSC: operator denies an emergency override. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Override envelope is m-of-n signed, LICK-sealed and KoreChain-anchored; repudiation requires producing a conflicting anchored record, which cannot exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gssc.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing GSSC from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in GSSC. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to GSSC over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

GSSC performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Decide.**

GSSC performs the `decide` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

GSSC performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Evidence.**

GSSC performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

GSSC performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for GSSC are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-GSSC-01 | Decision-engine input gap leading to silent HOLD | Catastrophic | Multi-source input discipline + HOLD evidence packet + operator quorum page; residual Medium. |
| RR-GSSC-02 | Directive fan-out refused by a target arm | High | Sentinel incident open + reduced-arm re-dispatch + Omnivision badge on refusing arm; residual Low. |
| RR-GSSC-03 | Mode-override fatigue | High | Override history retained; OmniView surfaced; sovereign-operator review on every override retained for 10 years; residual Medium. |
| RR-GSSC-04 | Anchor backlog drift during surge | Medium | Anchor worker HPA + backlog KorePulse alert + loop cadence compression; residual Low. |
| RR-GSSC-05 | Unauthorised override attempt | High | Quorum policy fail-closed + Sentinel escalation + refused-packet retention for forensic review; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Stability loop cadence | ≤ 5 s | observe → decide → dispatch round-trip |
| Directive dispatch success | ≥ 99.98% | first-pass acknowledgement by target arm |
| Mode-override quorum success | 100% | every override m-of-n signed |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk and systemic continuity
- BIS Principles for Financial Market Infrastructures — Systemic oversight
- ISO 22301 — Business continuity management
- ISO 27001 Annex A.17 — Information security aspects of business continuity
- SOC 2 Type II — Availability and integrity of control surfaces
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `GSSC.Module/Services/GSSCOrchestratorService.cs`
- KoreNet internal: `GSSC.Module/Services/DecisionEngineService.cs`
- KoreNet internal: `GSSC.Module/Services/DirectiveDispatcherService.cs`
- KoreNet internal: `GSSC.Module/Services/EvidencePacketService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-102.*
