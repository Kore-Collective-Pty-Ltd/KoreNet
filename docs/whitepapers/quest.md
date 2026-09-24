# QU.E.S.T. — Strategic operations and General Benjii command centre

**Publication.** KN-WP-016 · Adjacent · Command & Control
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![QU.E.S.T. — sovereign hero plate](assets/heroes/quest.png)

> *Strategic operations and General Benjii command centre.*

## 1. Abstract

QU.E.S.T. — Quantum Unified Engagement Strategic Theatre — is the
sovereign strategic command centre of the Kore Nation. It is the
operator console, the campaign engine, the playbook library, and the
after-action archive that General Benjii and the sovereign operator
quorum use to plan, authorise, execute, observe and post-mortem the
Kore Nation's strategic operational campaigns. It is the module
through which the platform's *intent* is made visible to the operators
who carry it.

Doctrinally QU.E.S.T. is *intent-anchored*. Every operator decision
— arm a corridor, freeze a counterparty, rehearse a playbook,
authorise a sovereign-tier campaign — is recorded as a signed intent
envelope in the decision log, committed to KoreChain alongside the
Sentinel evidence dossier for the resulting transactions. The
canonical audit record of a KoreNet operation is therefore composed
of two cryptographically-linked streams: the *what happened* stream
(Sentinel, KoreVault, KoreChain) and the *what was intended* stream
(QU.E.S.T. decision log).

QU.E.S.T. operates the campaign engine. A campaign is a multi-step,
multi-persona, multi-rail, multi-corridor strategic operation
(typical example: a cross-border institutional liquidity movement
involving a KoreVault extraction, a GBCC correspondent dispatch, a
KoreSettlement ISO 20022 finality, a KoreTreasury position rebalance
and a Sentinel evidence attestation). Campaigns are authored in the
QU.E.S.T. playbook library, reviewed in shadow-mode drills, signed
off by the sovereign operator quorum, and executed through the
KoreOrchestrator saga engine.

Finally, QU.E.S.T. runs the *drill-and-rehearsal* programme. Every
live-fire campaign is preceded by a shadow-mode rehearsal where the
full operator quorum executes the campaign against the shadow
environment, observes the resulting Sentinel evidence, and signs off
the rehearsal attestation. The rehearsal attestation is part of the
live-fire arming gate; a live-fire campaign without a signed
rehearsal attestation is rejected by the KORS.GoLive arming
authority.

This white paper defines, in sovereign institutional terms, the constitutional role of QU.E.S.T. inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *The Quest console does not launch; it arms. Arming is a sovereign act.*

---

## 2. Sovereign Pillars

QU.E.S.T. carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Command Centre | General Benjii console |
| Campaign Engine | Multi-step operational plays |
| Playbook Library | Pre-vetted responses |
| Readiness Score | Operational health |
| Drills & Rehearsals | Shadow-mode campaigns |
| Decision Log | Audit-anchored intents |

## 3. Scope & Positioning

**QU.E.S.T. is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Command Centre, Campaign Engine, Playbook Library, Readiness Score, Drills & Rehearsals, Decision Log |
| Primary flow | Plan → Authorise → Execute → Observe → After-Action |
| Upstream dependencies (authoritative sources) | KorePulse, Sentinel, KoreTreasury, KoreNation, LICK, KoreID |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KORS.GoLive, Sentinel, KoreChain, KorePulse |
| Regulatory classification | NIST SP 800-61, ISO 22301, FFIEC Cybersecurity Assessment Tool |

**QU.E.S.T. is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

QU.E.S.T. is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CommandConsole

**Role.** Operator-facing web console for General Benjii and the quorum.

The primary operator UI — real-time corridor status, campaign library, decision log, shadow-mode drill environment, arming authority panel. Access governed by KoreID with behavioural binding.

### 4.2 CampaignEngine

**Role.** Multi-step strategic campaign orchestrator.

Authors and drives campaigns (cross-border institutional liquidity movements, sanctioned-corridor settlements, sovereign-bilateral exchanges, KORS.GoLive rehearsals). Campaigns are executed through the KoreOrchestrator saga engine.

### 4.3 PlaybookLibrary

**Role.** Signed, versioned library of pre-vetted response playbooks.

Every playbook is a named, signed, versioned artefact. Playbooks cover incident response (rail outage, sanctions escalation, HSM failure), campaign execution (sovereign liquidity movement, strategic escrow release), and drill rehearsal.

### 4.4 ReadinessScoreboard

**Role.** Operational health score per corridor and per module.

Composite readiness score combining KorePulse golden signals, Sentinel enforcement state, OmniView drift score, KoreTreasury envelope posture, and arming-authority state. Dashboarded for supervisor review.

### 4.5 DrillHarness

**Role.** Shadow-mode rehearsal environment for campaigns.

Every live-fire campaign is preceded by a drill in the shadow environment. The drill runs the full campaign against the shadow platform, produces the full Sentinel evidence pack, and requires operator quorum sign-off before the live-fire arming gate opens.

### 4.6 DecisionLog

**Role.** Cryptographically-anchored intent log.

Every operator decision is recorded as a signed intent envelope with the full context. Committed to KoreChain alongside the Sentinel dossier for the resulting transactions. The log is the *what was intended* stream in the sovereign audit record.

### 4.7 AfterActionArchiver

**Role.** Post-campaign evidence archive and lessons-learned pack.

After every campaign, assembles the full evidence pack (campaign plan, execution trace, Sentinel dossier, operator decisions, outcome), runs the after-action review with the operator quorum, and archives the signed lessons-learned pack to KoreChain.

### 4.99 Operational Flow

The canonical operational flow of QU.E.S.T. is:

**Plan → Authorise → Execute → Observe → After-Action**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

QU.E.S.T. exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Decision-log entry

```json
{
  "decision_id": "quest-dec-01HW9DQR...",
  "intent": "Arm sovereign liquidity campaign GBCC-SWIFT-EU-2026-Q2.",
  "persona": "gen-benjii",
  "context_pack_ref": "quest-ctx-01HW9DQR...",
  "outcome": "approved",
  "decided_at": "2026-04-19T18:12:44Z",
  "korechain_epoch": 1812488,
  "signature": "MEUCIQC..."
}
```

### 5.2 Campaign envelope

```json
{
  "campaign_id": "quest-camp-01HW9DQR...",
  "title": "Sovereign Liquidity Campaign GBCC-SWIFT-EU-2026-Q2",
  "drill_attestation_ref": "quest-drill-01HW9DQR...",
  "live_fire_arming_at": "2026-04-20T08:00:00Z",
  "plan_refs": ["orch-plan-01HW9DQR...", "orch-plan-01HW9DQR02..."],
  "signatories": ["bw-maiden", "governor", "kss-dao", "gen-benjii"],
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in QU.E.S.T. is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Campaign plan mutation post-sign-off | Plans are immutable once signed; new sign-off required for any change; version chain persisted. |
| Repudiation | Operator denies having authorised a campaign | Every decision is a LICK-signed intent envelope; KoreChain-anchored. |
| Information Disclosure | Campaign plan leakage to adversary | Plans are persona-scoped; supervisor review is behind KoreID AAL3. |
| Denial of Service | Console unavailable during campaign | Console is active-active across regions; fallback to CLI path; degraded mode raises KorePulse alert. |
| Elevation of Privilege | Unauthorised live-fire arming | Live-fire requires the signed shadow-mode rehearsal attestation; bypass architecturally impossible. |
| Playbook Drift | Library mutated outside governance | Library entries signed by governance quorum; mutations outside the signing ceremony rejected. |

### 6.2 Cryptographic Primitives

- LICK-signed intent envelopes
- Governance-signed playbook library
- Signed rehearsal attestations
- KoreChain-anchored after-action packs
- mTLS with AAL3 binding to the console

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| NIST SP 800-61 | Incident handling guidance for response playbooks |
| ISO 22301 | Business continuity command and control |
| FFIEC Cybersecurity Assessment Tool | Supervisor-level readiness |
| SOC 2 Type II | Strategic-ops change management |
| COBIT 2019 | Governance of strategic operations |

### 6.4 Fail-Closed Posture

QU.E.S.T. is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

QU.E.S.T. is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Console availability | 99.95% per quarter | active-active |
| Campaign composition p95 | ≤ 5 s | single-rail plan |
| Decision-log append p95 | ≤ 40 ms | per decision |
| Drill-to-live-fire SLA | ≥ 24 h shadow window | per campaign |
| Readiness scoreboard update cadence | 1 Hz | composite |

### 7.2 Runbook Triggers

- **Console outage.** Failover to CLI path, engage QU.E.S.T. supervisor, open KorePulse P1.
- **Campaign composition fail.** Engage campaign supervisor, preserve context, review advisory.
- **Drill aborted.** Preserve evidence, engage after-action review, block live-fire until re-drilled.
- **Playbook mutation required.** Convene governance quorum, sign new version, commit to KoreChain.

### 7.3 Observability Surface

- Prometheus scrape (console_availability, compose_latency, decision_append_latency, scoreboard_update_cadence).
- OTLP spans on every console event and decision append.
- Grafana dashboard `quest/console` + `quest/campaigns`.
- Decision-log stream federated to KoreChain.
- After-action pack archive.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Decision | LICK-signed intent envelope |
| Campaign plan | Signed campaign envelope |
| Drill outcome | Signed drill attestation |
| Live-fire arming | Signed arming envelope (following drill) |
| After-action pack | Signed after-action envelope |

## 8. Deployment Footprint

The production footprint of QU.E.S.T. is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — quest namespace |
| Namespace | quest-prod |
| Runtime | .NET 10 + Next.js console |
| Container image | kmsacr.azurecr.io/quest:v1.0.0-gac1a1c7143cb |
| Replica topology | 4 web / 2 campaign engine / 2 decision log |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

QU.E.S.T. holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KorePulse | Readiness inputs |
| Sentinel | Enforcement state inputs |
| KoreTreasury | Envelope inputs |
| KoreNation | Policy inputs |
| LICK | Intent envelope signing |
| KoreID | Operator persona binding |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Campaign saga composition |
| KORS.GoLive | Arming-authority commands |
| Sentinel | Operator decisions |
| KoreChain | Decision-log anchor |
| KorePulse | Console stream |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of QU.E.S.T.. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Command Centre | A standing sovereign commitment of QU.E.S.T. — general benjii console. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Campaign Engine | A standing sovereign commitment of QU.E.S.T. — multi-step operational plays. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Playbook Library | A standing sovereign commitment of QU.E.S.T. — pre-vetted responses. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Readiness Score | A standing sovereign commitment of QU.E.S.T. — operational health. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drills & Rehearsals | A standing sovereign commitment of QU.E.S.T. — shadow-mode campaigns. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Decision Log | A standing sovereign commitment of QU.E.S.T. — audit-anchored intents. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Plan | A declared step in the canonical operational flow of QU.E.S.T.. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of QU.E.S.T.. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of QU.E.S.T.. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Observe | A declared step in the canonical operational flow of QU.E.S.T.. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: After-Action | A declared step in the canonical operational flow of QU.E.S.T.. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within QU.E.S.T.. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreOrchestrator | A versioned, signed, policy-bound interface with KoreOrchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KORS.GoLive | A versioned, signed, policy-bound interface with KORS.GoLive. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to OmniView | A versioned, signed, policy-bound interface with OmniView. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by QU.E.S.T. falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in QU.E.S.T. is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

QU.E.S.T. is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

QU.E.S.T. operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by QU.E.S.T. produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'quest' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by QU.E.S.T. in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Campaign plan mutation post-sign-off

**Adversary intent.** An actor attempts the following against QU.E.S.T.: campaign plan mutation post-sign-off. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Plans are immutable once signed; new sign-off required for any change; version chain persisted.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.quest.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Operator denies having authorised a campaign

**Adversary intent.** An actor attempts the following against QU.E.S.T.: operator denies having authorised a campaign. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every decision is a LICK-signed intent envelope; KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.quest.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Campaign plan leakage to adversary

**Adversary intent.** An actor attempts the following against QU.E.S.T.: campaign plan leakage to adversary. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Plans are persona-scoped; supervisor review is behind KoreID AAL3.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.quest.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing QU.E.S.T. from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in QU.E.S.T.. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to QU.E.S.T. over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Plan.**

QU.E.S.T. performs the `plan` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Authorise.**

QU.E.S.T. performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Execute.**

QU.E.S.T. performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Observe.**

QU.E.S.T. performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. After-Action.**

QU.E.S.T. performs the `after-action` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for QU.E.S.T. are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-QUEST-01 | Console outage | High | Active-active + CLI failover; residual Medium. |
| RR-QUEST-02 | Campaign mutation post-sign-off | High | Immutable plans + signed re-approval; residual Low. |
| RR-QUEST-03 | Drill not executed before live-fire | Catastrophic | Arming requires signed drill attestation; residual Low. |
| RR-QUEST-04 | Decision-log append gap | High | Self-monitoring + KorePulse CRIT; residual Low. |
| RR-QUEST-05 | Playbook library drift | Medium | Governance-signed + KoreChain anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Role | Command layer | strategic operations |
| Mode | Drill + live | shadow rehearsals |
| Audit | Intent-anchored | every decision logged |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- NIST SP 800-61 Rev. 2 — Computer Security Incident Handling
- ISO 22301 — Business continuity
- FFIEC Cybersecurity Assessment Tool
- SOC 2 Type II
- KoreNet internal: `QUEST.Module/CommandConsole/*`, `CampaignEngine/*`, `PlaybookLibrary/*`, `DecisionLog/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-016.*
