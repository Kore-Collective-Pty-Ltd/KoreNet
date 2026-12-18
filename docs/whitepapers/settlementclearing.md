# SettlementClearing — Sovereign clearing-house pipeline with netting, exposure windows and defaulter-pays discipline

**Publication.** KN-WP-045 · Core Platform · Clearing
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

SettlementClearing is the sovereign clearing-house pipeline of
the Kore Nation. It governs bilateral and multilateral netting,
participant exposure windows, crystallised finality points at
window close and the defaulter-pays discipline that underwrites
every net settlement. The module is authoritative for every
clearing cycle run on the platform — a cycle that is not
admitted, accumulated, netted and finalised through
SettlementClearing does not exist as far as the Kore Nation is
concerned.

A clearing cycle begins when a participant is admitted into a
netting set, either bilaterally or multilaterally scoped. The
module accumulates participant obligations against the netting
set, maintains a running exposure envelope per participant, and
fires escalation when the envelope approaches the margin ceiling.
At window close the netting equation is computed, the gross-to-net
compression is attested and the net settlement legs are dispatched
to the appropriate rail — through RTGSConnector for central-bank
settlement, through SovereignEscrow for contingent settlement,
through KoreLedger for on-platform settlement. Defaulter-pays is
enforced at each window close: a participant whose net obligation
cannot be funded is closed out against its pre-funded margin, and
the residual — if any — is socialised through the clearing fund
according to the cycle's defaulter-pays table.

SettlementClearing is paired with KoreLedger (posting),
KoreReconcile (break-resolution on cycle close), KoreOrchestrator
(cycle choreography), KoreExchange (instrument-level netting
feed), CorridorManagement (corridor-scoped cycles), Sentinel
(exposure-breach escalation), RegulatoryGateway (window-close
disclosure) and PaymentFinality (finality crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
clearing mandate, with the Sovereign Operator accountable for
cycle integrity, exposure discipline and defaulter-pays coverage.

This white paper defines, in sovereign institutional terms, the constitutional role of SettlementClearing inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *SettlementClearing operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

SettlementClearing carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Bilateral / Multilateral Netting | Participant-by-participant netting sets |
| Exposure Windows | Per-participant running exposure envelope |
| Defaulter-Pays | Participant default pre-funded against margin |
| Finality Point | Crystallised finality at each window close |
| KMA / UMA Integration | Kore Mesh / Unified Mesh Account coupling |
| Sovereign Oversight | Every clearing cycle anchored and attested |

## 3. Scope & Positioning

**SettlementClearing is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Bilateral / Multilateral Netting, Exposure Windows, Defaulter-Pays, Finality Point, KMA / UMA Integration, Sovereign Oversight |
| Primary flow | Admit → Accumulate → Net → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreTreasury, KoreExchange, KoreOracle, CorridorManagement |
| Downstream consumers (authoritative sinks) | KoreLedger, RTGSConnector, SovereignEscrow, PaymentFinality, KoreReconcile, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 4 / 5 / 6 / 7, CPMI-IOSCO PFMI Principle 13, Basel III LCR / NSFR |

**SettlementClearing is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

SettlementClearing is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ClearingCycleAdmitter

**Role.** Netting-set admission gate.

Admits a participant into the relevant netting set — bilateral or multilateral — validates its margin posting and anchors the admission on KoreChain. A cycle without an admitted participant is never run.

### 4.2 ObligationAccumulator

**Role.** Participant-obligation ledger.

Accumulates participant obligations against the netting set window by window, maintains the running gross and net positions and fires KorePulse signals on material position changes.

### 4.3 ExposureEnvelope

**Role.** Running exposure governor.

Tracks running exposure per participant against the participant's margin envelope; fires Sentinel escalation at the utilisation threshold and hard-stops at the ceiling until margin is refreshed.

### 4.4 NettingEngine

**Role.** Bilateral / multilateral netting solver.

At each window close computes the net obligation matrix, attests gross-to-net compression and stamps a reproducible netting hash — the canonical finality record for the cycle.

### 4.5 SettlementDispatcher

**Role.** Rail-aware net-leg dispatcher.

Dispatches each net leg to its settlement rail — RTGSConnector for central-bank settlement, SovereignEscrow for contingent settlement, KoreLedger for on-platform settlement — under the cycle's settlement-priority policy.

### 4.6 DefaulterPaysEngine

**Role.** Default-coverage enforcement.

On participant default at window close closes the defaulter out against its pre-funded margin and allocates any residual loss through the clearing-fund allocation table. Socialisation is audit-anchored.

### 4.7 KmaUmaIntegrator

**Role.** Kore Mesh / Unified Mesh Account bridge.

Binds clearing cycles to the Kore Mesh Account and Unified Mesh Account layers — `SettlementClearingKmaUmaIntegration` — so cycle-level finality flows back into the mesh aggregate surface.

### 4.8 CycleAuditor

**Role.** Replay and attestation surface.

Publishes per-cycle audit envelopes (admission roster, obligation tape, netting hash, settlement receipts, default allocations) sealed by LICK and delivered to RegulatoryGateway.

### 4.99 Operational Flow

The canonical operational flow of SettlementClearing is:

**Admit → Accumulate → Net → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

SettlementClearing exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit a participant (gRPC)

```proto
rpc AdmitParticipant(AdmissionRequest) returns (AdmissionReceipt);

message AdmissionRequest {
  string netting_set = 1;          // bilateral / multilateral set id
  string participant_kid = 2;
  Money margin_posting = 3;
  string margin_account = 4;       // KoreTreasury handle
  QuorumPolicy admission_quorum = 5;
}

message AdmissionReceipt {
  string netting_set = 1;
  string participant_kid = 2;
  string admission_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp admitted_at = 5;
}
```

### 5.2 Window-close cycle envelope (JSON)

```json
POST /v1/clearing/window/close
Authorization: Bearer <clearing-cycle-token>

{
  "netting_set": "mns.za.gbcc.batch.2026q2",
  "window_id": "2026-04-19T15:00:00Z",
  "gross_to_net_ratio": 0.1183,
  "netting_hash": "0x7e4a9c1b3d5f8a2c6e1b4f7d0c9a3e5b2c8d7f0a1e4c9b8d5a3f6e0c2b1d4a7f",
  "default_allocation_table": "ref://defaultallocation/kn-zar-za-2026q2",
  "quorum_signatures": [
    {"signer_kid": "kid:cch_ops_a", "sig": "bls:0x2a8f..."},
    {"signer_kid": "kid:cch_ops_b", "sig": "bls:0x7c1d..."}
  ]
}
```

### 5.3 Cycle audit pack (CLI)

```bash
settlementclearing audit-pack \
    --netting-set mns.za.gbcc.batch.2026q2 \
    --window 2026-04-19T15:00:00Z \
    --report /var/evidence/clearing/pack.json
```

## 6. Security & Compliance

Security in SettlementClearing is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered netting tape | Obligation tape is hashed incrementally; any alteration breaks the hash chain and fails attestation at cycle close. |
| Repudiation | Participant denies an attested net leg | Net legs carry the cycle's netting hash and are KoreChain-anchored at window close; participant attestation is bound to a KoreID-signed receipt. |
| Spoofing | Fabricated participant admission | Admissions require a quorum-signed admission envelope; unbound admissions fail ClearingCycleAdmitter checks before any obligation is accumulated. |
| Information Disclosure | Leak of intra-cycle exposure state | Exposure state is lens-scoped to the participant and to sovereign oversight; cross-participant reads are denied. |
| Elevation of Privilege | Unauthorised override of defaulter-pays table | DefaulterPaysEngine consumes a LICK-sealed allocation table; overrides are refused unless countersigned by a sovereign quorum. |
| Denial of Service | Overload of cycle close at window | Cycle close is bulkheaded per netting set; overloaded sets escalate through Sentinel and hold-close until the set drains. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on clearing-cycle admission and allocation envelopes
- SHA-256 canonical hash on every cycle's netting tape and netting hash
- HMAC-SHA256 LICK seals on settlement dispatch envelopes
- TLS 1.3 mutual authentication across every participant-facing surface

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 4 / 5 / 6 / 7 | Credit, collateral, margin and liquidity risk |
| CPMI-IOSCO PFMI Principle 13 | Participant-default rules and procedures |
| Basel III LCR / NSFR | Liquidity coverage and stable funding |
| SOC 2 Type II | Clearing-cycle integrity |
| ISO 27001 A.12 / A.14 | Operations and secure development |

### 6.4 Fail-Closed Posture

SettlementClearing is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

SettlementClearing is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Window close latency p99 | ≤ 2 s | window-cut to finality |
| Net-zero accuracy | 100% | netting equation balances |
| Default coverage | ≥ 110% | pre-funded margin vs peak exposure |
| Cycle replay determinism | 100% | same tape → same hash |
| Exposure-breach hold-rate | 100% | breaching obligations held |

### 7.2 Runbook Triggers

- **Exposure near ceiling.** Participant utilisation crosses escalation threshold; ExposureEnvelope emits KorePulse alert; margin top-up request dispatched; obligation queue throttled pending top-up.
- **Participant default at window close.** Participant cannot fund net obligation; DefaulterPaysEngine closes out against pre-funded margin; residual — if any — socialised per the allocation table; regulator disclosure composed.
- **Netting hash mismatch.** NettingEngine hash mismatches tape replay; cycle close held; tape integrity review opens; resolved or cycle voided under sovereign approval.
- **Settlement dispatch failure.** A net leg fails dispatch to its rail; SettlementDispatcher routes to fallback rail per policy; incident tracked to resolution; cycle finality held until every leg is dispatched.

### 7.3 Observability Surface

- KorePulse signals: `clearing.admitted`, `clearing.obligation`, `clearing.exposure.alert`, `clearing.window.closing`, `clearing.netted`, `clearing.settled`, `clearing.default`.
- Metrics: `netting_latency_ms`, `gross_to_net_ratio`, `exposure_utilisation_pct`, `default_coverage_pct`, `break_count_per_cycle`.
- Traces: admit → accumulate → net → settle → attest → anchor.
- Dashboards: Clearing Cycle Health, Exposure Heatmap, Default Coverage, Settlement Dispatch Health.
- Per-cycle id + netting hash + participant id in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-cycle obligation tape | Hash-chained obligation record |
| Per-cycle netting hash | Gross-to-net attestation |
| Per-participant margin posting | Pre-funded default cover |
| Per-cycle KoreChain anchor | Anchored cycle envelope |

## 8. Deployment Footprint

The production footprint of SettlementClearing is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — settlementclearing namespace |
| Namespace | settlementclearing-prod |
| Runtime | .NET 10 (`SettlementClearing.Module.csproj`) + KMA/UMA integration |
| Container image | kmsacr.azurecr.io/settlementclearing:v1.0.0-g2c595962866f |
| Replica topology | 6 accumulator / 4 netting / 4 dispatcher / 2 defaulter-pays / 2 audit |
| Resource footprint (per replica) | 4 vCPU / 8Gi per netting replica; NVMe-backed persistent volume for obligation tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

SettlementClearing holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Participant + signer identity |
| KoreTreasury | Margin account funding |
| KoreExchange | Instrument-level obligation feed |
| KoreOracle | Mark-to-market price feed |
| CorridorManagement | Corridor-scoped cycle definitions |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Net-leg posting |
| RTGSConnector | Central-bank net settlement |
| SovereignEscrow | Contingent settlement |
| PaymentFinality | Finality crystallisation |
| KoreReconcile | Cycle-close break resolution |
| RegulatoryGateway | Window-close disclosure |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of SettlementClearing. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Bilateral / Multilateral Netting | A standing sovereign commitment of SettlementClearing — participant-by-participant netting sets. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Exposure Windows | A standing sovereign commitment of SettlementClearing — per-participant running exposure envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Defaulter-Pays | A standing sovereign commitment of SettlementClearing — participant default pre-funded against margin. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Finality Point | A standing sovereign commitment of SettlementClearing — crystallised finality at each window close. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KMA / UMA Integration | A standing sovereign commitment of SettlementClearing — kore mesh / unified mesh account coupling. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Oversight | A standing sovereign commitment of SettlementClearing — every clearing cycle anchored and attested. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of SettlementClearing. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Accumulate | A declared step in the canonical operational flow of SettlementClearing. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Net | A declared step in the canonical operational flow of SettlementClearing. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of SettlementClearing. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of SettlementClearing. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within SettlementClearing. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korereconcile | A versioned, signed, policy-bound interface with korereconcile. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreexchange | A versioned, signed, policy-bound interface with koreexchange. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by SettlementClearing falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in SettlementClearing is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

SettlementClearing is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

SettlementClearing operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by SettlementClearing produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'settlementclearing' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by SettlementClearing in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered netting tape

**Adversary intent.** An actor attempts the following against SettlementClearing: altered netting tape. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Obligation tape is hashed incrementally; any alteration breaks the hash chain and fails attestation at cycle close.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.settlementclearing.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Participant denies an attested net leg

**Adversary intent.** An actor attempts the following against SettlementClearing: participant denies an attested net leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Net legs carry the cycle's netting hash and are KoreChain-anchored at window close; participant attestation is bound to a KoreID-signed receipt.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.settlementclearing.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Fabricated participant admission

**Adversary intent.** An actor attempts the following against SettlementClearing: fabricated participant admission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Admissions require a quorum-signed admission envelope; unbound admissions fail ClearingCycleAdmitter checks before any obligation is accumulated.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.settlementclearing.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing SettlementClearing from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in SettlementClearing. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to SettlementClearing over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

SettlementClearing performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Accumulate.**

SettlementClearing performs the `accumulate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Net.**

SettlementClearing performs the `net` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

SettlementClearing performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

SettlementClearing performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for SettlementClearing are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SCL-01 | Participant default greater than pre-funded margin | Catastrophic | Defaulter-pays allocation table + sovereign-clearing-fund top-up + regulator disclosure; residual Medium. |
| RR-SCL-02 | Netting hash mismatch at close | High | Hash-chained obligation tape + deterministic replay + cycle-hold until reconciled; residual Low. |
| RR-SCL-03 | Exposure-envelope breach | High | ExposureEnvelope hard-stop + margin top-up workflow + Sentinel escalation; residual Low. |
| RR-SCL-04 | Settlement-dispatch to wrong rail | High | SettlementDispatcher rail-policy table + per-leg confirmation; residual Low. |
| RR-SCL-05 | Corridor-scope misconfiguration | Medium | CorridorManagement quorum-signed scope + cycle admission gate; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Window close latency p99 | ≤ 2 s | window-cut to finality |
| Net-zero accuracy | 100% | netting equation balances |
| Default coverage | ≥ 110% | pre-funded margin vs peak exposure |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 4 / 5 / 6 / 7 — Credit, collateral, margin and liquidity risk
- CPMI-IOSCO PFMI Principle 13 — Participant-default rules and procedures
- Basel III LCR / NSFR — Liquidity coverage and net stable funding
- SOC 2 Type II — Clearing-cycle integrity
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `SettlementClearing.Module/Services/*` (SettlementClearingService, SettlementClearingKmaUmaIntegration)
- KoreNet internal: `KMA / UMA` — Kore Mesh Account / Unified Mesh Account

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-045.*
