# Escrow — Smart-contract escrow with sovereign release authority

**Publication.** KN-WP-021 · Adjacent · Conditional Settlement
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![Escrow — sovereign hero plate](assets/heroes/escrow.png)

> *Smart-contract escrow with sovereign release authority.*

## 1. Abstract

Escrow is the sovereign conditional-settlement module of the Kore
Nation. It owns the platform's smart-contract-grade escrow primitives
— the arming of conditional holds, the evaluation of release
conditions (time, event, evidence, oracle, arbitration), the atomic
release of escrowed capital on condition satisfaction, and the
dispute-resolution playbook when a condition is contested.

Doctrinally Escrow is the *conditional authority*. When a transaction
is too complex, too large, too multi-party, or too contingent on
future state for immediate execution, it is lawfully held in Escrow
with its release conditions declared at arming time. The conditions
may be time-based (T+N settlement windows, maturity dates), event-
based (counterparty readiness signal, regulatory approval, physical
delivery), evidence-based (KoreChain inclusion proof, counterparty
signed receipt), oracle-based (external price feed, external status
feed), or arbitration-based (dispute-resolution ruling from the
sovereign arbitration panel).

Escrow is *quorum-released*. The release authority for a given escrow
is declared at arming time and may be automated (the evaluation
engine itself releases when all conditions are proven), quorum-signed
(a named operator quorum must co-sign the release), arbitrator-
released (the sovereign arbitration panel issues the release ruling),
or sovereign-released (a KoreNation constitutional-authority ruling
releases the escrow independently of the above). Every release path
produces a signed release attestation committed to KoreChain with
the associated release codes (ESC-ADDR, Settlement Transaction ID in
KESF-{date}-{guid} format, Compliance Certificate Number in CC-
{date}-{uuid} format, Verification Hash).

Finally, Escrow produces the *conditional evidence pack*. Every
escrow release is documented with the arming envelope (conditions
declared, release authority named, value held, rail target), the
condition-satisfaction trail (each condition's evaluation record),
the release decision (automated, quorum-signed, arbitrator-ruled, or
sovereign-ruled), the release dispatch evidence (the downstream
PayLockX, KoreSettlement or KoreBridge action), and the KoreChain
double-anchor. The pack is the canonical audit artefact for every
conditionally-settled transaction and is the legal record of the
condition's fulfilment.

This white paper defines, in sovereign institutional terms, the constitutional role of Escrow inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Escrow is the arming of a future sovereign act. It is signed, bound, observed and revocable only by quorum.*

---

## 2. Sovereign Pillars

Escrow carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Condition Engine | Time · event · evidence |
| Release Authority | Quorum · arbitrator · auto |
| Sovereign Escrow | Authority-backed holds |
| Dispute Path | Arbitration playbook |
| Evidence Binding | Receipts · oracles · attest. |
| Atomic Release | Single-shot disbursement |

## 3. Scope & Positioning

**Escrow is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Condition Engine, Release Authority, Sovereign Escrow, Dispute Path, Evidence Binding, Atomic Release |
| Primary flow | Arm → Observe → Evaluate → Release → Evidence |
| Upstream dependencies (authoritative sources) | KoreOrchestrator, KoreID, LICK, KoreNation, Sentinel |
| Downstream consumers (authoritative sinks) | KoreVault, KoreSettlement, KoreBridge, PayLockX, KoreChain, KorePulse |
| Regulatory classification | UCC Article 8 / 9, UNCITRAL Model Law on Electronic Transferable Records, ICC Uniform Rules for Demand Guarantees |

**Escrow is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Escrow is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 EscrowArmingGate

**Role.** Conditional-hold arming with declared release authority.

Accepts the escrow arming instruction with the declared conditions (time, event, evidence, oracle, arbitration), the declared release authority (automated, quorum, arbitrator, sovereign), the value to hold, and the rail target on release. Produces a signed arming envelope.

### 4.2 ConditionEngine

**Role.** Multi-source condition evaluator.

Evaluates every declared condition continuously. Time conditions against the corridor clock; event conditions against the KorePulse stream; evidence conditions against the KoreChain inclusion stream; oracle conditions against the declared external feed; arbitration conditions against the sovereign arbitration panel.

### 4.3 ReleaseAuthorityGate

**Role.** Release-path-specific enforcement.

Automated release: on proven satisfaction. Quorum release: on full declared quorum signature. Arbitrator release: on arbitration-panel ruling. Sovereign release: on KoreNation constitutional-authority ruling.

### 4.4 DisputePlaybook

**Role.** Sovereign arbitration panel integration.

When a condition is contested, opens a dispute case with the sovereign arbitration panel. The panel reviews the evidence, issues a signed ruling, and the ruling drives the release decision.

### 4.5 AtomicReleaser

**Role.** All-or-nothing release dispatch.

On release decision, dispatches the payment to the rail target (KoreSettlement, KoreBridge, PayLockX, or KoreVault transfer) in a single atomic operation. Partial releases are disallowed; if the rail dispatch fails, the escrow is held and Sentinel is raised.

### 4.6 ReleaseCodeGenerator

**Role.** Canonical release codes per release event.

Generates the canonical codes: Certificate Hash (for bond releases), KESF-{date}-{guid} Settlement Transaction ID, Release ID (timestamp format), CC-{date}-{uuid} Compliance Certificate Number, PID primary/secondary, Verification Hash. Embedded in the release evidence pack.

### 4.7 EvidenceAttestor

**Role.** Conditional evidence pack producer.

Produces the canonical conditional evidence pack: arming envelope, condition-satisfaction trail, release decision, release dispatch evidence, KoreChain double-anchor, release codes. Delivered as the legal record of the condition's fulfilment.

### 4.99 Operational Flow

The canonical operational flow of Escrow is:

**Arm → Observe → Evaluate → Release → Evidence**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Escrow exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Arming envelope

```json
{
  "escrow_id": "esc-01HW9DQR...",
  "originator": "bw-maiden",
  "counterparty": "allied-sovereign-treasury",
  "amount": { "value": "5000000.00", "currency": "USD" },
  "rail_target_on_release": "koresettlement-swift-mx",
  "release_authority": "quorum-2-of-3",
  "conditions": [
    { "type": "time", "not_before": "2026-04-20T00:00:00Z" },
    { "type": "event", "korepulse_event": "bond-maturity-2026-04-20" },
    { "type": "evidence", "korechain_inclusion_required": true }
  ],
  "armed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
```

### 5.2 Release decision

```json
{
  "escrow_id": "esc-01HW9DQR...",
  "conditions_satisfied": true,
  "release_authority_signed_by": ["bw-maiden", "governor"],
  "released_at": "2026-04-20T00:00:05Z",
  "rail_dispatch_ref": "ks-canon-01HW9DQR...",
  "release_code_pack": {
    "certificate_hash": "a1b2c3...",
    "settlement_transaction_id": "KESF-20260420-01HW9DQR...",
    "compliance_certificate_number": "CC-20260420-01HW9DQR-UUID"
  },
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in Escrow is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Arming-envelope mutation | Arming envelopes are signed and versioned; mutations rejected. |
| Repudiation | Release authority denies ruling | All rulings are LICK-signed envelopes; KoreChain-anchored. |
| Information Disclosure | Held-value leakage during escrow term | Escrow balances are persona-scoped; counterparty sees only their entitled view. |
| Denial of Service | Oracle feed unavailability | Multi-source oracle redundancy; fail-closed on sustained gap; Sentinel CRIT. |
| Elevation of Privilege | Unauthorised release path invocation | ReleaseAuthorityGate enforces the arming-declared authority; bypass architecturally impossible. |
| Condition Spoofing | Fabricated condition satisfaction | Every satisfaction carries its source attestation (KorePulse, KoreChain, oracle, arbitration ruling); signature mandatory. |

### 6.2 Cryptographic Primitives

- LICK-signed arming and release envelopes
- Signed condition-satisfaction attestations
- Signed oracle feed outputs
- KoreChain double-anchor on release
- Release-code triplet (Cert Hash, KESF id, CC number)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| UCC Article 8 / 9 | Escrow custody in US corridors |
| UNCITRAL Model Law on Electronic Transferable Records | E-escrow |
| ICC Uniform Rules for Demand Guarantees | Guarantee patterns |
| LCIA / ICC Arbitration Rules | Dispute resolution framework |
| Hague Principles | Choice of law for cross-border escrow |

### 6.4 Fail-Closed Posture

Escrow is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Escrow is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Arming p95 | ≤ 400 ms | per envelope |
| Condition eval cadence | Corridor-specific (sec-min-hr) | per source |
| Release dispatch p95 | ≤ 1.2 s | atomic dispatch |
| Dispute open-to-ruling SLA | Variable by panel | per case |
| Release-code emission p95 | ≤ 200 ms | per triplet |

### 7.2 Runbook Triggers

- **Oracle feed gap.** Fail closed, engage oracle supervisor, open Sentinel CRIT.
- **Dispute escalation.** Engage sovereign arbitration panel, assemble evidence, preserve timer.
- **Release dispatch fail.** Preserve escrow state, engage rail operator, open Sentinel CRIT-2.
- **Arming mutation request.** Require counterparty + originator co-signature; preserve prior envelope.

### 7.3 Observability Surface

- Prometheus scrape (arm_latency, condition_eval_cadence, release_dispatch_latency, release_code_emission_latency).
- OTLP spans on every lifecycle event.
- Grafana dashboard `escrow/<corridor>`.
- Per-oracle health probe.
- Dispute-case timeline feed.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Arming | Signed arming envelope |
| Condition satisfaction | Per-source signed attestation |
| Release ruling | Signed release-authority envelope |
| Release dispatch | Signed dispatch + rail receipt |
| Release-code triplet | Cert Hash + KESF id + CC number |

## 8. Deployment Footprint

The production footprint of Escrow is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — escrow namespace |
| Namespace | escrow-prod |
| Runtime | .NET 10 + condition engine + Fabric.Data |
| Container image | kmsacr.azurecr.io/escrow:v1.0.0-ga8437843cad2 |
| Replica topology | 6 arming / 4 condition / 4 release |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Escrow holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Arming instruction |
| KoreID | Persona entitlement |
| LICK | Arming + release signing |
| KoreNation | Corridor policy |
| Sentinel | Enforcement state |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | Encumbrance hold |
| KoreSettlement | Release dispatch |
| KoreBridge | Crypto-leg release |
| PayLockX | Payout quorum |
| KoreChain | Condition + release anchor |
| KorePulse | Escrow signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Escrow. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Condition Engine | A standing sovereign commitment of Escrow — time · event · evidence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Release Authority | A standing sovereign commitment of Escrow — quorum · arbitrator · auto. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Escrow | A standing sovereign commitment of Escrow — authority-backed holds. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dispute Path | A standing sovereign commitment of Escrow — arbitration playbook. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Binding | A standing sovereign commitment of Escrow — receipts · oracles · attest.. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Release | A standing sovereign commitment of Escrow — single-shot disbursement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Arm | A declared step in the canonical operational flow of Escrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Observe | A declared step in the canonical operational flow of Escrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evaluate | A declared step in the canonical operational flow of Escrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of Escrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of Escrow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Escrow. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreOrchestrator | A versioned, signed, policy-bound interface with KoreOrchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreChain | A versioned, signed, policy-bound interface with KoreChain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Escrow falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Escrow is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Escrow is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Escrow operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Escrow produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'escrow' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Escrow in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Arming-envelope mutation

**Adversary intent.** An actor attempts the following against Escrow: arming-envelope mutation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Arming envelopes are signed and versioned; mutations rejected.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.escrow.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Release authority denies ruling

**Adversary intent.** An actor attempts the following against Escrow: release authority denies ruling. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** All rulings are LICK-signed envelopes; KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.escrow.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Held-value leakage during escrow term

**Adversary intent.** An actor attempts the following against Escrow: held-value leakage during escrow term. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Escrow balances are persona-scoped; counterparty sees only their entitled view.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.escrow.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Escrow from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Escrow. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Escrow over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Arm.**

Escrow performs the `arm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Observe.**

Escrow performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Evaluate.**

Escrow performs the `evaluate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

Escrow performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Evidence.**

Escrow performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Escrow are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ESC-01 | Oracle feed outage | High | Multi-source + fail-closed; residual Medium. |
| RR-ESC-02 | Dispute timeline miss | Medium | Panel SLA + counterparty notification; residual Low. |
| RR-ESC-03 | Release path bypass | Catastrophic | ReleaseAuthorityGate architectural enforcement; residual Low. |
| RR-ESC-04 | Condition spoofing | High | Per-source signed attestation; residual Low. |
| RR-ESC-05 | Release-code reuse | Medium | Triplet includes time-bound Cert Hash + KESF id + CC; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Conditions | Time · event · oracle | multi-source |
| Release | Atomic | single-shot |
| Authority | Sovereign-backed | quorum or arbitrator |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- UCC Article 8 / 9
- UNCITRAL Model Law on Electronic Transferable Records (MLETR)
- ICC Uniform Rules for Demand Guarantees (URDG 758)
- LCIA / ICC Arbitration Rules
- Hague Principles on Choice of Law in International Commercial Contracts
- KoreNet internal: `Escrow.Module/EscrowArmingGate/*`, `ConditionEngine/*`, `ReleaseAuthorityGate/*`, `AtomicReleaser/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-021.*
