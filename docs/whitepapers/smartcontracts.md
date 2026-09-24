# SmartContracts — Sovereign KoreChain smart-contract lifecycle with quorum-gated upgrades and source-evidenced bytecode

**Publication.** KN-WP-086 · Core Platform · Ledger Programmability
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

SmartContracts is the sovereign smart-contract lifecycle primitive of the
Kore Nation. It is the single module authorised to deploy bytecode onto
KoreChain, invoke contract methods, upgrade contracts under governance
authority, pause contracts under incident response and decommission
contracts at end of life. Every one of those transitions carries a
deterministic UETR, an HMAC-SHA256 LICK envelope, a canonical ABI hash
and an anchored receipt. No other module in the platform may originate
a contract deploy, an upgrade or a pause; modules that need contract
behaviour call SmartContracts over gRPC or HTTP.

The contract surface is source-evidenced: every deploy envelope carries
a build manifest naming the source commit hash, the Solidity / Vyper /
ink! compiler version, the reproducible build provenance, and the
resulting bytecode hash. The SmartContractsModuleService verifies the
manifest against the submitted bytecode before admitting the deploy,
and rejects any manifest whose source or compiler it cannot resolve.
That discipline is what makes auditor replay possible — the contract's
behaviour is reconstructable from the source evidence, not from the
opaque bytecode alone.

Upgrades are not a casual path. Every upgrade envelope is sealed by an
m-of-n sovereign quorum (Treasury + Operations + Engineering cohorts
of the Kore Society) and anchored on KoreChain on admission. An upgrade
that cannot produce a complete quorum envelope is refused. State is
preserved across upgrades under a structured migration manifest; any
migration that is not deterministic is refused. Pauses follow the same
quorum discipline and are the canonical incident-response lever when a
contract is observed to behave outside its specification.

SmartContracts is paired with KoreChain (anchoring + state), KoreVault
(deploy-key custody), UAL (caller-scope policy), LICK (envelope
sealing), KorePulse (lifecycle signals), Sentinel (incident
escalation) and RegulatoryGateway (disclosure). It operates under the
Kore Society Sovereign DAO Cooperative's ledger-programmability
mandate, with the Sovereign Operator accountable for deploy discipline,
upgrade integrity and pause posture.

This white paper defines, in sovereign institutional terms, the constitutional role of SmartContracts inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *SmartContracts operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

SmartContracts carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Deterministic Execution | Every invocation reproducible from the anchored state |
| Source-Evidenced Bytecode | Bytecode hash bound to signed source and build manifest |
| Quorum-Gated Upgrades | Upgrade envelope sealed by m-of-n sovereign signers |
| Canonical ABI | Interface hash anchored; call decoding reproducible off-chain |
| Anchored Lifecycle | Deploy / invoke / upgrade / pause anchored on KoreChain |
| Fail-Closed Reverts | Revert emits a signed failure envelope, never silent loss |
| Lens-Scoped State | State reads gated by KoreID lens + UAL policy |

## 3. Scope & Positioning

**SmartContracts is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Deterministic Execution, Source-Evidenced Bytecode, Quorum-Gated Upgrades, Canonical ABI, Anchored Lifecycle, Fail-Closed Reverts, Lens-Scoped State |
| Primary flow | Compose → Verify → Deploy → Invoke → Anchor |
| Upstream dependencies (authoritative sources) | KoreChain, KoreVault, UAL |
| Downstream consumers (authoritative sinks) | LICK, KorePulse, Sentinel, RegulatoryGateway, KoreAudit, KoreChain |
| Regulatory classification | SARB-NPSD ledger-programmability guidance, POPIA / GDPR Art. 5, EU MiCA Title III (asset-referenced tokens) |

**SmartContracts is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

SmartContracts is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SmartContractsModuleService

**Role.** Authoritative smart-contract lifecycle service.

Lives in `SmartContracts.Module/Services/SmartContractsModuleService.cs`. Owns the admit → classify → act → anchor pipeline for SmartContracts and is the single authority through which every smart-contract lifecycle request crosses the sovereign boundary inside the Kore Nation.

### 4.2 SmartContractsGrpcService

**Role.** gRPC surface for SmartContracts.

Lives in `SmartContracts.Module/Services/SmartContractsGrpcService.cs`. Presents the canonical proto-3 interface to platform callers over HTTP/2 with mutual TLS 1.3 and LICK HMAC-SHA256 envelope sealing; refuses any request whose envelope fails replay or whose caller identity is not KoreID-bound.

### 4.3 SmartContractsUetrSearchService

**Role.** UETR-indexed lookup for SmartContracts.

Lives in `SmartContracts.Module/Services/SmartContractsUetrSearchService.cs`. Hosts the authoritative UETR-indexed search surface for smart-contract lifecycle, backed by a PostgreSQL materialised view and kept hot via the KorePulse signal bus; returns the full evidence envelope for every matched record.

### 4.4 SmartContractsEnvelopeComposer

**Role.** Canonical envelope composer.

Composes the canonical smart-contract lifecycle envelope as deterministic JSON, stamps it with a SHA-256 hash over the canonical form, seals it under LICK HMAC-SHA256 with the active rotation key class and persists the envelope against the module's hash chain.

### 4.5 SmartContractsPolicyGate

**Role.** UAL-bound authorisation gate.

Evaluates every admit request against UAL with the caller's KoreID-bound signer envelope; refuses admission on any deny and emits a structured refusal envelope that is anchored on KoreChain as a separate denial record for audit replay.

### 4.6 SmartContractsDispatcher

**Role.** Sovereign dispatcher.

Drives the downstream dispatch path for smart-contract lifecycle, resolves the target module against the sovereign module catalogue, emits the KorePulse `smartcontracts.dispatched` signal and binds the dispatch to the operation's UETR so every downstream leg is UETR-indexed.

### 4.7 SmartContractsEvidenceRegistry

**Role.** Evidence retention registry.

Retains the per-operation evidence pack — admit envelope, classifier result, dispatch receipt, downstream response, anchor record — for the retention class mandated by RegulatoryGateway; every pack is sealed under LICK and anchored on KoreChain before the module returns.

### 4.8 SmartContractsAnchorClient

**Role.** KoreChain anchor client.

Submits the canonical operation envelope to KoreChain under the module's deploy identity, captures the anchor block identifier and the network confirmation and writes the anchor back into the operation record; fail-closed on any anchor failure.

### 4.9 SmartContractsSentinelBridge

**Role.** Sentinel incident bridge.

Mirrors structured incidents — quorum-seal failures, evidence gaps, posture degradations, anchor-latency breaches — into Sentinel under the `smartcontracts` persona with the full evidence envelope attached for triage.

### 4.10 SmartContractsOmniViewBinder

**Role.** OmniView surface binder.

Publishes module posture, operation counters and per-corridor utilisation to OmniView via the KorePulse signal bus; every badge rendered by OmniView for SmartContracts is sourced from this binder, not from ad-hoc queries against the module.

### 4.99 Operational Flow

The canonical operational flow of SmartContracts is:

**Compose → Verify → Deploy → Invoke → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

SmartContracts exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical SmartContracts admit (gRPC)

```proto
DeployContract(DeployRequest) returns (DeployReceipt);

message Request {
  string uetr = 1;   // 36-char alphanumeric
  string namespace = 2;   // contract namespace
  bytes bytecode = 3;   // compiled bytecode
  string source_manifest_hash = 4;   // SHA-256 over source + compiler + provenance
  string abi_hash = 5;   // canonical ABI hash
  QuorumPolicy upgrade_quorum = 6;   // m-of-n sovereign signers
}

message Receipt {
  string contract_address = 1;   // KoreChain address
  string anchor_block = 2;
  string bytecode_hash = 3;
  google.protobuf.Timestamp deployed_at = 4;
}
```

### 5.2 SmartContracts operation submission (JSON)

```json
POST /v1/smartcontracts/invoke
Authorization: Bearer <koreid-caller-token>

{
  "uetr": "8a1b4c5d6e7f0a2b3c4d5e6f7a8b9c0d1e2f",
  "contract": "kc-sc:koresovereign:v1:escrow",
  "method": "release",
  "args": [
    {
      "name": "lock_id",
      "value": "se_2026q2_7a0c1e8b2f34"
    }
  ],
  "caller_kid": "kid:za_treasury_ops_1",
  "scope": {
    "corridor": "kn-zar-za",
    "lens": "treasury-operations"
  }
}
```

### 5.3 SmartContracts evidence replay (CLI)

```bash
smartcontracts replay \
    --contract kc-sc:koresovereign:v1:escrow \
    --from-block 0x1a44f2 \
    --report /var/evidence/smartcontracts/escrow-replay.json
```

## 6. Security & Compliance

Security in SmartContracts is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on a smart-contract lifecycle admit | Every caller is KoreID-bound at the gRPC boundary; SmartContractsPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set. |
| Tampering | Altered envelope in flight between the caller and SmartContracts | Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope. |
| Repudiation | Caller denies a smart-contract lifecycle operation they admitted | Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of sovereign smart-contract lifecycle evidence | Evidence packs are lens-scoped and sealed under LICK with retention-class-bound key material; cross-lens reads are refused by KoreVault scope and every access is logged. |
| Denial of Service | Flood of smart-contract lifecycle admit requests | Admission is KEDA-scaled on request depth; UAL-gated rate limits hold per-caller per-minute ceilings; overflow is shed with a structured rate-limit refusal envelope. |
| Elevation of Privilege | Attempt to dispatch a smart-contract lifecycle operation outside the caller's sanctioned scope | SmartContractsPolicyGate consults UAL with the full policy chain; any scope over-reach is refused and mirrored to Sentinel as an elevation-attempt incident. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every smart-contract lifecycle operation pack
- KoreID-bound signer envelopes on caller admission and on quorum-sealed escalation paths
- SHA-256 canonical-form hash on every admitted envelope anchored on KoreChain
- TLS 1.3 with mutual authentication on every external surface exposed by `SmartContracts.Module`
- KoreVault-backed key custody with quarterly rotation for every signing-key class used by the module

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| SARB-NPSD ledger-programmability guidance | Operational-risk envelope |
| POPIA / GDPR Art. 5 | Lawfulness, fairness and minimisation of processing |
| EU MiCA Title III (asset-referenced tokens) | Sectoral discipline |
| CPMI-IOSCO PFMI Principle 17 | Operational risk of a financial market infrastructure |
| US CFTC / SEC smart-contract guidance | Access control and communications security |
| ISO 27001 A.9 / A.13 | Access control and communications security |

### 6.4 Fail-Closed Posture

SmartContracts is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

SmartContracts is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Invoke finality p95 | ≤ 6 s | submit → anchored state change |
| Bytecode-evidence hit-rate | 100% | every deploy carries source manifest |
| Upgrade rollback rate | ≤ 0.01% | post-upgrade rollbacks |
| Deterministic replay | 100% | state replay matches anchor |
| Anchor latency p99 | ≤ 7 s | complete → anchored on KoreChain |
| Refusal-evidence hit-rate | 100% | every refusal carries a structured envelope |

### 7.2 Runbook Triggers

- **Quorum-seal failure.** A smart-contract lifecycle envelope that requires quorum sealing fails to collect a complete signer set inside the quorum window; the envelope is held open, the missing signers are paged, the `smartcontracts.quorum.stall` signal is emitted, and the envelope is either resumed when quorum completes or refused and anchored as a denial record on window close.
- **Evidence-envelope gap.** A smart-contract lifecycle admit request arrives without the full evidence pack required by the classifier; the request is refused closed with a structured `smartcontracts.evidence.gap` refusal envelope, the caller is notified and Sentinel is paged if the gap pattern recurs.
- **Anchor-latency breach.** Anchor latency crosses the p99 SLO; KorePulse fires the `smartcontracts.anchor.latency` alert, the anchor client's retry envelope is widened under governance review, and any in-flight operation that fails to anchor inside the extended window is rolled back under the module's anchor-rollback workflow.
- **Corridor-posture degradation.** A corridor carried by the module is posture-degraded by KorePulse; admission of new operations on the corridor is frozen, existing operations complete or are refused, and the module emits a posture-degraded badge to OmniView until the corridor returns to nominal.
- **UAL elevation attempt.** UAL returns a deny on an elevation path; the attempt is anchored as a denial record, Sentinel is paged under the `smartcontracts` persona with the full policy chain attached, and the caller is notified through the standard refusal path.

### 7.3 Observability Surface

- KorePulse signals: `smartcontracts.deploy.admitted`, `smartcontracts.deploy.confirmed`, `smartcontracts.invoke.admitted`, `smartcontracts.invoke.settled`, `smartcontracts.upgrade.quorum-sealed`, `smartcontracts.pause.activated`.
- Metrics: `deploy_latency_ms`, `invoke_latency_ms`, `upgrade_cadence`, `pause_count`, `bytecode_pin_hit_rate`.
- Traces: admit → classify → dispatch → settle → anchor across `SmartContracts.Module`.
- Dashboards: SmartContracts Funnel, SmartContracts Corridor Posture, SmartContracts Anchor Health, SmartContracts Refusal Patterns.
- Per-operation UETR and caller KoreID in every structured log line so the operation can be reconstructed from the log plane alone.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-operation admit envelope | Canonical JSON + SHA-256 hash |
| Per-operation classifier result | Risk-tier + corridor + lens record |
| Per-operation dispatch receipt | Downstream module reply |
| Per-operation anchor record | KoreChain block identifier |
| Per-operation LICK seal | HMAC-SHA256 under rotation key class |

## 8. Deployment Footprint

The production footprint of SmartContracts is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — smartcontracts namespace |
| Namespace | smartcontracts-prod |
| Runtime | .NET 10 (`SmartContracts.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/smartcontracts:v1.0.0-ge2e664c20b18 |
| Replica topology | 6 deploy / 6 invoke / 4 upgrade / 2 pause / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per replica; HSM-backed pod for deploy-key custody |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

SmartContracts holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreChain | Contract host + anchored state |
| KoreVault | Deploy-key custody |
| UAL | Caller-scope policy |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| LICK | Envelope sealing |
| KorePulse | Lifecycle signal bus |
| Sentinel | Incident escalation |
| RegulatoryGateway | Regulator disclosure on upgrade / pause |
| KoreAudit | Evidence-pack retention |
| KoreChain | Operation anchoring |
| OmniView | SmartContracts lifecycle badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of SmartContracts. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Deterministic Execution | A standing sovereign commitment of SmartContracts — every invocation reproducible from the anchored state. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Source-Evidenced Bytecode | A standing sovereign commitment of SmartContracts — bytecode hash bound to signed source and build manifest. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum-Gated Upgrades | A standing sovereign commitment of SmartContracts — upgrade envelope sealed by m-of-n sovereign signers. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Canonical ABI | A standing sovereign commitment of SmartContracts — interface hash anchored; call decoding reproducible off-chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchored Lifecycle | A standing sovereign commitment of SmartContracts — deploy / invoke / upgrade / pause anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Reverts | A standing sovereign commitment of SmartContracts — revert emits a signed failure envelope, never silent loss. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Lens-Scoped State | A standing sovereign commitment of SmartContracts — state reads gated by koreid lens + ual policy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Compose | A declared step in the canonical operational flow of SmartContracts. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Verify | A declared step in the canonical operational flow of SmartContracts. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Deploy | A declared step in the canonical operational flow of SmartContracts. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Invoke | A declared step in the canonical operational flow of SmartContracts. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of SmartContracts. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within SmartContracts. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ual | A versioned, signed, policy-bound interface with ual. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by SmartContracts falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in SmartContracts is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

SmartContracts is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

SmartContracts operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by SmartContracts produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'smartcontracts' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by SmartContracts in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on a smart-contract lifecycle admit

**Adversary intent.** An actor attempts the following against SmartContracts: fabricated caller identity on a smart-contract lifecycle admit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is KoreID-bound at the gRPC boundary; SmartContractsPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.smartcontracts.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered envelope in flight between the caller and SmartContracts

**Adversary intent.** An actor attempts the following against SmartContracts: altered envelope in flight between the caller and smartcontracts. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.smartcontracts.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Caller denies a smart-contract lifecycle operation they admitted

**Adversary intent.** An actor attempts the following against SmartContracts: caller denies a smart-contract lifecycle operation they admitted. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.smartcontracts.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing SmartContracts from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in SmartContracts. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to SmartContracts over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Compose.**

SmartContracts performs the `compose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Verify.**

SmartContracts performs the `verify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Deploy.**

SmartContracts performs the `deploy` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Invoke.**

SmartContracts performs the `invoke` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

SmartContracts performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for SmartContracts are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SCN-01 | Unauthorised upgrade attempt | Catastrophic | Quorum envelope refusal + KoreVault custody + Sentinel posture; residual Low. |
| RR-SCN-02 | Bytecode-manifest mismatch | High | Build-manifest verification + deploy refusal on mismatch; residual Low. |
| RR-SCN-03 | Deterministic-replay drift | High | State-migration deterministic check + replay audit gate; residual Low. |
| RR-SCN-04 | Pause abuse by a single operator | High | Quorum-gated pause + Sentinel incident on unilateral attempt; residual Low. |
| RR-SCN-05 | Upgrade state-migration failure | High | Migration dry-run + quorum review + rollback anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Invoke finality p95 | ≤ 6 s | submit → anchored state change |
| Bytecode-evidence hit-rate | 100% | every deploy carries source manifest |
| Upgrade rollback rate | ≤ 0.01% | post-upgrade rollbacks |
| Deterministic replay | 100% | state replay matches anchor |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- SARB-NPSD ledger-programmability guidance
- EU MiCA Title III (asset-referenced tokens)
- US CFTC / SEC smart-contract guidance
- CPMI-IOSCO PFMI Principle 17 — Operational risk of a financial market infrastructure
- SOC 2 Type II — Operational controls
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- KoreNet internal: `SmartContracts.Module/Services/*` (SmartContractsModuleService, SmartContractsGrpcService, SmartContractsUetrSearchService)
- KoreNet internal: SmartContracts sovereign operating doctrine (Kore Society Sovereign DAO Cooperative)
- KoreNet internal: `KoreChain.Module` — sovereign anchor ledger

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-086.*
