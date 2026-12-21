# Supersonic — Sovereign multi-chain deployment injector with parallel dispatch and LICK-sealed bytecode pinning

**Publication.** KN-WP-087 · Core Platform · Multi-Chain Injection
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

Supersonic is the Kore Nation's high-speed multi-chain deployment
injector. It is the single module authorised to fan out a contract or
bytecode deployment across the sovereign chain set — ethereum, bitcoin
(programmable runes / ordinals), tron, polygon, bsc, avalanche,
arbitrum, optimism, base and solana — under a deterministic deployment
identifier and a LICK HMAC-SHA256 seal. Every fan-out carries a KOR-
SSONIC-prefixed deploy identifier, a UETR that threads the deploy
across all target chains, and an explicit per-chain bytecode pin so
that audit replay can reconstruct exactly what was deployed to each
chain.

Parallel dispatch is bounded by bridge integrity: before a fan-out is
admitted, SupersonicService probes each target chain's bridge health
and refuses dispatch if any of the chain-level bridges returns a
degraded posture. When dispatch proceeds, the gRPC + HTTP fan-out holds
p95 dispatch under 900 ms across the chain set; the module is tuned
for parallel socket pools, multiplexed HTTP/2 connections and chain-
local nonce managers. Partial fan-outs are not an admitted outcome —
any chain-level failure triggers a full-set revert envelope, a Sentinel
incident and a KoreChain-anchored rollback.

Supersonic is deploy-time, not runtime. Once a bytecode set is
deployed, further interaction with the deployed contracts is the
responsibility of SmartContracts (on KoreChain) or of the target-chain-
specific orchestration modules (which own per-chain invocation). That
separation keeps Supersonic's surface narrow — its job is injection, not
operation — and keeps the dispatch path deterministic.

Supersonic is paired with SmartContracts (platform-side contract
authority), KoreChain (anchoring of deploy envelopes), KoreVault
(deploy-key custody), LICK (envelope sealing), Sentinel (incident
escalation), KorePulse (signals) and RailSync (cross-chain UV
visibility). It operates under the Kore Society's multi-chain-
injection mandate, with the Sovereign Operator accountable for fan-out
discipline, bytecode-pin integrity and revert posture.

This white paper defines, in sovereign institutional terms, the constitutional role of Supersonic inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Supersonic operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

Supersonic carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Parallel Chain Dispatch | Deploys fan out across ethereum / bitcoin / tron / polygon / bsc / avalanche / arbitrum / optimism / base / solana |
| Deterministic Deploy ID | KOR-SSONIC-prefixed deploy identifiers canonical across chains |
| Per-Chain Bytecode Pin | Chain-specific bytecode hash retained for replay and audit |
| LICK-Sealed Envelope | HMAC-SHA256 seal on every deploy payload |
| UETR-Indexed | UETR threads the deploy across all target chains |
| Sub-Second Dispatch | Parallel HTTP + gRPC fan-out holds p95 dispatch under 900 ms |
| Bridge-Integrity Gate | Cross-chain bridge health probed before dispatch |

## 3. Scope & Positioning

**Supersonic is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Parallel Chain Dispatch, Deterministic Deploy ID, Per-Chain Bytecode Pin, LICK-Sealed Envelope, UETR-Indexed, Sub-Second Dispatch, Bridge-Integrity Gate |
| Primary flow | Prepare → Pin → Fan-Out → Confirm → Anchor |
| Upstream dependencies (authoritative sources) | SmartContracts, KoreChain, KoreVault |
| Downstream consumers (authoritative sinks) | LICK, Sentinel, KorePulse, RailSync, KoreAudit, KoreChain |
| Regulatory classification | EU MiCA Title IV (crypto-asset service providers), POPIA / GDPR Art. 5, US SEC Rule 15c2-11 disclosure analogues |

**Supersonic is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Supersonic is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SupersonicService

**Role.** Authoritative multi-chain deployment injection service.

Lives in `Supersonic.Module/Services/SupersonicService.cs`. Owns the admit → classify → act → anchor pipeline for Supersonic and is the single authority through which every multi-chain deployment injection request crosses the sovereign boundary inside the Kore Nation.

### 4.2 SupersonicGrpcService

**Role.** gRPC surface for Supersonic.

Lives in `Supersonic.Module/Services/SupersonicGrpcService.cs`. Presents the canonical proto-3 interface to platform callers over HTTP/2 with mutual TLS 1.3 and LICK HMAC-SHA256 envelope sealing; refuses any request whose envelope fails replay or whose caller identity is not KoreID-bound.

### 4.3 SupersonicUetrSearchService

**Role.** UETR-indexed lookup for Supersonic.

Lives in `Supersonic.Module/Services/SupersonicUetrSearchService.cs`. Hosts the authoritative UETR-indexed search surface for multi-chain deployment injection, backed by a PostgreSQL materialised view and kept hot via the KorePulse signal bus; returns the full evidence envelope for every matched record.

### 4.4 SupersonicEnvelopeComposer

**Role.** Canonical envelope composer.

Composes the canonical multi-chain deployment injection envelope as deterministic JSON, stamps it with a SHA-256 hash over the canonical form, seals it under LICK HMAC-SHA256 with the active rotation key class and persists the envelope against the module's hash chain.

### 4.5 SupersonicPolicyGate

**Role.** UAL-bound authorisation gate.

Evaluates every admit request against UAL with the caller's KoreID-bound signer envelope; refuses admission on any deny and emits a structured refusal envelope that is anchored on KoreChain as a separate denial record for audit replay.

### 4.6 SupersonicDispatcher

**Role.** Sovereign dispatcher.

Drives the downstream dispatch path for multi-chain deployment injection, resolves the target module against the sovereign module catalogue, emits the KorePulse `supersonic.dispatched` signal and binds the dispatch to the operation's UETR so every downstream leg is UETR-indexed.

### 4.7 SupersonicEvidenceRegistry

**Role.** Evidence retention registry.

Retains the per-operation evidence pack — admit envelope, classifier result, dispatch receipt, downstream response, anchor record — for the retention class mandated by RegulatoryGateway; every pack is sealed under LICK and anchored on KoreChain before the module returns.

### 4.8 SupersonicAnchorClient

**Role.** KoreChain anchor client.

Submits the canonical operation envelope to KoreChain under the module's deploy identity, captures the anchor block identifier and the network confirmation and writes the anchor back into the operation record; fail-closed on any anchor failure.

### 4.9 SupersonicSentinelBridge

**Role.** Sentinel incident bridge.

Mirrors structured incidents — quorum-seal failures, evidence gaps, posture degradations, anchor-latency breaches — into Sentinel under the `supersonic` persona with the full evidence envelope attached for triage.

### 4.10 SupersonicOmniViewBinder

**Role.** OmniView surface binder.

Publishes module posture, operation counters and per-corridor utilisation to OmniView via the KorePulse signal bus; every badge rendered by OmniView for Supersonic is sourced from this binder, not from ad-hoc queries against the module.

### 4.99 Operational Flow

The canonical operational flow of Supersonic is:

**Prepare → Pin → Fan-Out → Confirm → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Supersonic exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical Supersonic admit (gRPC)

```proto
InjectMultiChain(InjectRequest) returns (InjectReceipt);

message Request {
  string deploy_id = 1;   // KOR-SSONIC-prefixed identifier
  string uetr = 2;   // 36-char alphanumeric
  repeated ChainTarget targets = 3;   // ethereum | bitcoin | tron | polygon | bsc | avalanche | arbitrum | optimism | base | solana
  bytes bytecode = 4;
  map<string, string> config = 5;   // chain-specific deploy args
  string lick_signature = 6;   // HMAC-SHA256 seal
}

message Receipt {
  string deploy_id = 1;
  repeated ChainConfirmation confirmations = 2;
  string anchor_block = 3;
  google.protobuf.Timestamp sealed_at = 4;
}
```

### 5.2 Supersonic operation submission (JSON)

```json
POST /v1/supersonic/inject
Authorization: Bearer <koreid-caller-token>

{
  "deploy_id": "KOR-SSONIC-7a4b1c8d2e3f",
  "uetr": "9b2c5d6e7f8a0b1c2d3e4f5a6b7c8d9e0f1a",
  "targets": [
    "ethereum",
    "polygon",
    "arbitrum",
    "optimism",
    "base"
  ],
  "bytecode_hash": "0x4c9b2e8a1f5b3c67d89e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d",
  "lick_signature": "hmac-sha256:3f1c...",
  "caller_kid": "kid:za_engineering_a"
}
```

### 5.3 Supersonic evidence replay (CLI)

```bash
supersonic inject \
    --deploy-id KOR-SSONIC-7a4b1c8d2e3f \
    --chains ethereum,polygon,arbitrum,optimism,base \
    --bytecode ./build/contract.bin \
    --report /var/evidence/supersonic/inject.json
```

## 6. Security & Compliance

Security in Supersonic is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on a multi-chain deployment injection admit | Every caller is KoreID-bound at the gRPC boundary; SupersonicPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set. |
| Tampering | Altered envelope in flight between the caller and Supersonic | Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope. |
| Repudiation | Caller denies a multi-chain deployment injection operation they admitted | Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of sovereign multi-chain deployment injection evidence | Evidence packs are lens-scoped and sealed under LICK with retention-class-bound key material; cross-lens reads are refused by KoreVault scope and every access is logged. |
| Denial of Service | Flood of multi-chain deployment injection admit requests | Admission is KEDA-scaled on request depth; UAL-gated rate limits hold per-caller per-minute ceilings; overflow is shed with a structured rate-limit refusal envelope. |
| Elevation of Privilege | Attempt to dispatch a multi-chain deployment injection operation outside the caller's sanctioned scope | SupersonicPolicyGate consults UAL with the full policy chain; any scope over-reach is refused and mirrored to Sentinel as an elevation-attempt incident. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every multi-chain deployment injection operation pack
- KoreID-bound signer envelopes on caller admission and on quorum-sealed escalation paths
- SHA-256 canonical-form hash on every admitted envelope anchored on KoreChain
- TLS 1.3 with mutual authentication on every external surface exposed by `Supersonic.Module`
- KoreVault-backed key custody with quarterly rotation for every signing-key class used by the module

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| EU MiCA Title IV (crypto-asset service providers) | Operational-risk envelope |
| POPIA / GDPR Art. 5 | Lawfulness, fairness and minimisation of processing |
| US SEC Rule 15c2-11 disclosure analogues | Sectoral discipline |
| CPMI-IOSCO PFMI Principle 17 | Operational risk of a financial market infrastructure |
| SARB Exchange Control Circular 8 | Access control and communications security |
| ISO 27001 A.9 / A.13 | Access control and communications security |

### 6.4 Fail-Closed Posture

Supersonic is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Supersonic is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Dispatch p95 | ≤ 900 ms | inject → per-chain acceptance |
| Chain-parity ratio | ≥ 99.95% | fan-out matches intended target set |
| Revert-on-partial rate | 100% | any chain fail triggers full-set revert |
| Bytecode-pin hit-rate | 100% | every deploy pinned per chain |
| Anchor latency p99 | ≤ 7 s | complete → anchored on KoreChain |
| Refusal-evidence hit-rate | 100% | every refusal carries a structured envelope |

### 7.2 Runbook Triggers

- **Quorum-seal failure.** A multi-chain deployment injection envelope that requires quorum sealing fails to collect a complete signer set inside the quorum window; the envelope is held open, the missing signers are paged, the `supersonic.quorum.stall` signal is emitted, and the envelope is either resumed when quorum completes or refused and anchored as a denial record on window close.
- **Evidence-envelope gap.** A multi-chain deployment injection admit request arrives without the full evidence pack required by the classifier; the request is refused closed with a structured `supersonic.evidence.gap` refusal envelope, the caller is notified and Sentinel is paged if the gap pattern recurs.
- **Anchor-latency breach.** Anchor latency crosses the p99 SLO; KorePulse fires the `supersonic.anchor.latency` alert, the anchor client's retry envelope is widened under governance review, and any in-flight operation that fails to anchor inside the extended window is rolled back under the module's anchor-rollback workflow.
- **Corridor-posture degradation.** A corridor carried by the module is posture-degraded by KorePulse; admission of new operations on the corridor is frozen, existing operations complete or are refused, and the module emits a posture-degraded badge to OmniView until the corridor returns to nominal.
- **UAL elevation attempt.** UAL returns a deny on an elevation path; the attempt is anchored as a denial record, Sentinel is paged under the `supersonic` persona with the full policy chain attached, and the caller is notified through the standard refusal path.

### 7.3 Observability Surface

- KorePulse signals: `supersonic.inject.admitted`, `supersonic.fanout.dispatched`, `supersonic.chain.confirmed`, `supersonic.fanout.sealed`, `supersonic.revert.issued`, `supersonic.bridge.degraded`.
- Metrics: `dispatch_latency_ms`, `fanout_parity_pct`, `bridge_health_score`, `revert_count`, `chain_rtt_ms`.
- Traces: admit → classify → dispatch → settle → anchor across `Supersonic.Module`.
- Dashboards: Supersonic Funnel, Supersonic Corridor Posture, Supersonic Anchor Health, Supersonic Refusal Patterns.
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

The production footprint of Supersonic is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — supersonic namespace |
| Namespace | supersonic-prod |
| Runtime | .NET 10 (`Supersonic.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/supersonic:v1.0.0-g40a13b748ecc |
| Replica topology | 8 inject / 10 fan-out / 6 confirm / 4 revert / 2 bridge-health |
| Resource footprint (per replica) | 4 vCPU / 8Gi per fan-out replica; HSM-backed deploy-key pods |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Supersonic holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| SmartContracts | Platform-side contract authority |
| KoreChain | Deploy envelope anchor |
| KoreVault | Deploy-key custody |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| LICK | Envelope sealing |
| Sentinel | Incident escalation on partial fan-out |
| KorePulse | Dispatch signal bus |
| RailSync | Cross-chain UV plane |
| KoreAudit | Evidence-pack retention |
| KoreChain | Operation anchoring |
| OmniView | Supersonic lifecycle badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Supersonic. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Parallel Chain Dispatch | A standing sovereign commitment of Supersonic — deploys fan out across ethereum / bitcoin / tron / polygon / bsc / avalanche / arbitrum / optimism / base / solana. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Deploy ID | A standing sovereign commitment of Supersonic — kor-ssonic-prefixed deploy identifiers canonical across chains. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Per-Chain Bytecode Pin | A standing sovereign commitment of Supersonic — chain-specific bytecode hash retained for replay and audit. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Sealed Envelope | A standing sovereign commitment of Supersonic — hmac-sha256 seal on every deploy payload. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Indexed | A standing sovereign commitment of Supersonic — uetr threads the deploy across all target chains. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sub-Second Dispatch | A standing sovereign commitment of Supersonic — parallel http + grpc fan-out holds p95 dispatch under 900 ms. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Bridge-Integrity Gate | A standing sovereign commitment of Supersonic — cross-chain bridge health probed before dispatch. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Prepare | A declared step in the canonical operational flow of Supersonic. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Pin | A declared step in the canonical operational flow of Supersonic. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Fan-Out | A declared step in the canonical operational flow of Supersonic. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of Supersonic. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of Supersonic. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Supersonic. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to smartcontracts | A versioned, signed, policy-bound interface with smartcontracts. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Supersonic falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Supersonic is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Supersonic is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Supersonic operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Supersonic produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'supersonic' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Supersonic in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on a multi-chain deployment injection admit

**Adversary intent.** An actor attempts the following against Supersonic: fabricated caller identity on a multi-chain deployment injection admit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is KoreID-bound at the gRPC boundary; SupersonicPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.supersonic.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered envelope in flight between the caller and Supersonic

**Adversary intent.** An actor attempts the following against Supersonic: altered envelope in flight between the caller and supersonic. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.supersonic.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Caller denies a multi-chain deployment injection operation they admitted

**Adversary intent.** An actor attempts the following against Supersonic: caller denies a multi-chain deployment injection operation they admitted. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.supersonic.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Supersonic from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Supersonic. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Supersonic over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Prepare.**

Supersonic performs the `prepare` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Pin.**

Supersonic performs the `pin` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Fan-Out.**

Supersonic performs the `fan-out` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Confirm.**

Supersonic performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

Supersonic performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Supersonic are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SSN-01 | Partial fan-out admitted to production | Catastrophic | Full-set revert + KoreChain-anchored rollback + Sentinel incident; residual Low. |
| RR-SSN-02 | Bridge compromise on a target chain | Catastrophic | Bridge-health probe + admission refusal + Sentinel posture; residual Low. |
| RR-SSN-03 | Bytecode drift between chains | High | Per-chain bytecode pin + replay audit; residual Low. |
| RR-SSN-04 | Nonce-manager collision | High | Chain-local nonce manager + retry envelope + revert; residual Low. |
| RR-SSN-05 | Dispatch window exceeded | Medium | p95 dispatch budget + automatic re-schedule + refusal; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Dispatch p95 | ≤ 900 ms | inject → per-chain acceptance |
| Chain-parity ratio | ≥ 99.95% | fan-out matches intended target set |
| Revert-on-partial rate | 100% | any chain fail triggers full-set revert |
| Bytecode-pin hit-rate | 100% | every deploy pinned per chain |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- EU MiCA Title IV (crypto-asset service providers)
- US SEC Rule 15c2-11 disclosure analogues
- SARB Exchange Control Circular 8
- CPMI-IOSCO PFMI Principle 17 — Operational risk of a financial market infrastructure
- SOC 2 Type II — Operational controls
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- KoreNet internal: `Supersonic.Module/Services/*` (SupersonicService, SupersonicGrpcService, SupersonicUetrSearchService)
- KoreNet internal: Supersonic sovereign operating doctrine (Kore Society Sovereign DAO Cooperative)
- KoreNet internal: `KoreChain.Module` — sovereign anchor ledger

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-087.*
