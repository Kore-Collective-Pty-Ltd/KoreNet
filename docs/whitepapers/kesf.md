# KESF — Sovereign enterprise security framework binding settlement IDs, release gates and attested posture to every corridor

**Publication.** KN-WP-098 · Core Platform · Enterprise Security
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KESF is the Kore Enterprise Security Framework of the Kore
Nation. It is the module that operates the settlement-ID
minter, the release-gate, the policy-binding engine, and the
ceremony that produces the comprehensive evidence pack on
every release of sovereign value. The familiar
`KESF-{date}-{guid}` settlement identifier is a KESF artefact;
the `CC-{date}-{uuid}` compliance-certificate number is a KESF
artefact; the release-ID / certificate-hash / verification-hash
triple that every sovereign release carries is a KESF artefact.

KESF is release-ceremonial by doctrine. No value is released
through PayLockX until the KESF ceremony has run to completion —
policy classified, policy binding live, quorum assembled,
evidence pack composed, ceremony anchored on KoreChain (plus
the BTC + ETH triple anchor). A release that cannot complete
every step of the ceremony is refused; there is no
partial-release mode. The same applies to the operator-visible
and regulator-visible lenses: they are published in symmetric
pairs, never one without the other.

KESF is paired with LICK (policy binding), PayLockX (release
tarmac), KoreAudit (evidence retention), KoreID (persona signer
identity), PaymentFinality (crystallisation pointer), KoreVault
(release-target pool), RegulatoryGateway (regulator lens),
Sentinel (release-gate escalation) and KoreChain (ceremony
anchor). It operates under the Kore Society Sovereign DAO
Cooperative's enterprise-security mandate, with the Sovereign
Operator accountable for release-gate discipline,
evidence-ceremony integrity and regulator symmetry.

This white paper defines, in sovereign institutional terms, the constitutional role of KESF inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KESF operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KESF carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Framework Posture | Sovereign-wide posture is the KESF posture |
| Settlement-ID Binding | Every settlement carries a KESF-{date}-{guid} identifier |
| Release-Gate Discipline | No value released without KESF release-gate signature |
| Policy-Bound Enforcement | Every gate is bound to a LICK-sealed policy binding |
| Evidence Ceremony | Every release produces a ceremonial evidence pack |
| Regulator Symmetry | Regulator-facing lens mirrors operator-facing lens |

## 3. Scope & Positioning

**KESF is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Framework Posture, Settlement-ID Binding, Release-Gate Discipline, Policy-Bound Enforcement, Evidence Ceremony, Regulator Symmetry |
| Primary flow | Classify → Bind → Release → Attest → Anchor |
| Upstream dependencies (authoritative sources) | LICK, KoreAudit, KoreID, PaymentFinality, KoreVault |
| Downstream consumers (authoritative sinks) | PayLockX, RegulatoryGateway, Sentinel, OmniView, KoreChain, SettlementClearing |
| Regulatory classification | CPMI-IOSCO PFMI Principle 2 / 3, FATF Recommendation 10 / 16, SOC 2 Type II |

**KESF is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KESF is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KESFService

**Role.** Authoritative framework orchestrator.

Issues settlement IDs of the form `KESF-{date}-{guid}`, binds them to policy, and signs the release envelope after quorum concurrence. Lives in `KESF.Module/Services/KESFService.cs`.

### 4.2 SettlementIdMinter

**Role.** Deterministic ID minter.

Mints `KESF-YYYYMMDD-{ulid}` settlement identifiers; collision-free by construction and bound 1:1 to the UETR of the sovereign payment the ID is covering.

### 4.3 ReleaseGate

**Role.** Release-gate guard.

Runs the sovereign release policy against the candidate envelope (corridor, counterparty, amount, vault, evidence pack) and refuses release on any gap without a quorum override.

### 4.4 PolicyBindingEngine

**Role.** LICK binding engine.

Binds every release decision to a LICK-sealed policy binding, indexed by corridor + rail + amount band; a release without a live binding is refused even with a full quorum.

### 4.5 EvidencePackComposer

**Role.** Ceremony composer.

Composes the comprehensive evidence pack for every release (certificate hash, release ID, CC-{date}-{uuid} compliance certificate number, PID primary/secondary, verification hash) and persists it under the sovereign retention class.

### 4.6 ReleaseAnchor

**Role.** Anchor plane.

Submits the evidence pack hash to KoreChain (plus BTC + ETH triple anchor) before value is released, closing the fail-closed cycle.

### 4.7 SentinelBridge

**Role.** Escalation bridge.

Hands any release-gate denial, policy-binding gap, or evidence-pack anomaly to Sentinel for forensic review; forward motion is held until Sentinel closes the ticket.

### 4.8 KESFGrpcService

**Role.** gRPC surface.

Publishes `MintSettlementId`, `RequestRelease`, `LookupReleasePack` with mutual-TLS 1.3 and LICK seals.

### 4.9 RegulatorLens

**Role.** Mirror lens.

Publishes the operator-visible lens to the regulator under the declared disclosure cadence; symmetry is enforced by a quorum-signed cover sheet on every publication.

### 4.99 Operational Flow

The canonical operational flow of KESF is:

**Classify → Bind → Release → Attest → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KESF exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Request a release (gRPC)

```proto
rpc RequestRelease(ReleaseRequest) returns (ReleaseEnvelope);

message ReleaseRequest {
  string uetr = 1;                 // 36-char alphanumeric, no hyphens
  string corridor = 2;
  string vault_pool = 3;           // KORE-KCSA-EUR500B | Investec-ZAR | Investec-USD | KoreCard-float
  string counterparty_kid = 4;
  Money amount = 5;
  string evidence_pack_ref = 6;    // ref://koreaudit/pack/2026/04/19/0x7c1d4a9f
  string persona_kid = 7;
}

message ReleaseEnvelope {
  string uetr = 1;
  string settlement_id = 2;        // KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S
  string release_id = 3;
  string compliance_certificate_number = 4;  // CC-20260419-6e4c2b1a9f8d0e5c7b3a2d1f4e6c8b0a
  string certificate_hash = 5;
  string verification_hash = 6;
  string anchor_block = 7;
  google.protobuf.Timestamp released_at = 8;
}
```

### 5.2 Lookup a release pack (JSON)

```json
GET /v1/kesf/release/KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S
Authorization: Bearer <koreid-operator-token>

# Response

{
  "settlement_id": "KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S",
  "uetr": "4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a",
  "corridor": "kn-eur-eu",
  "vault_pool": "KORE-KCSA-EUR500B",
  "amount": {"currency": "EUR", "value": "100000000000.00"},
  "certificate_hash": "sha256:9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b",
  "compliance_certificate_number": "CC-20260419-6e4c2b1a9f8d0e5c7b3a2d1f4e6c8b0a",
  "verification_hash": "sha256:1c2b3a4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b",
  "anchor_block": "kc:0x00000000000000001e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d"
}
```

### 5.3 Ceremony run (CLI)

```bash
kesf ceremony \
    --uetr 4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a \
    --await-anchor \
    --await-regulator-lens \
    --report /var/evidence/kesf/ceremony.json
```

## 6. Security & Compliance

Security in KESF is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised KESF client | Every caller is bound to a KoreID persona certificate; Kore Enterprise Security Framework refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KESF.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a KESF envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a KESF envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a KESF surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The KESF.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate KESF outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the KESF ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 2 / 3 | Governance and legal basis |
| FATF Recommendation 10 / 16 | CDD and wire-transfer transparency |
| SOC 2 Type II | Release-ceremony integrity |
| ISO 27001 Annex A.9 / A.12 / A.18 | Access, operations and compliance |
| POPIA / GDPR Article 5 / 32 | Minimisation and security of processing |

### 6.4 Fail-Closed Posture

KESF is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KESF is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Release-gate latency p99 | ≤ 900 ms | gate request → release envelope |
| Policy-binding coverage | 100% | every gate LICK-bound |
| Evidence-pack completeness | 100% | every release pack anchored |
| Anchor cadence adherence | 100% | every KESF envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | KESF refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **KESF ingress saturation.** Scale the KESF.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **KESF anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **KESF policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **KESF quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **KESF drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `kesf_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `kesf_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `kesf_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `kesf_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `kesf_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `KESF — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.kesf.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| KESF envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| KESF quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| KESF drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| KESF regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| KESF runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of KESF is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — kesf namespace |
| Namespace | kesf-prod |
| Runtime | .NET 10 (`KESF.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/kesf:v1.0.0-g3557eeeb4036 |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 kesf-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KESF holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| LICK | Policy binding source |
| KoreAudit | Evidence pack retention |
| KoreID | Persona signer identity |
| PaymentFinality | Crystallisation pointer |
| KoreVault | Release-target pool |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| PayLockX | Release tarmac |
| RegulatoryGateway | Regulator lens |
| Sentinel | Escalation target |
| OmniView | Release-ceremony dashboards |
| KoreChain | Release-pack anchor |
| SettlementClearing | Crystallisation lens consumer |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KESF. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Framework Posture | A standing sovereign commitment of KESF — sovereign-wide posture is the kesf posture. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Settlement-ID Binding | A standing sovereign commitment of KESF — every settlement carries a kesf-{date}-{guid} identifier. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Release-Gate Discipline | A standing sovereign commitment of KESF — no value released without kesf release-gate signature. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Policy-Bound Enforcement | A standing sovereign commitment of KESF — every gate is bound to a lick-sealed policy binding. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Ceremony | A standing sovereign commitment of KESF — every release produces a ceremonial evidence pack. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Symmetry | A standing sovereign commitment of KESF — regulator-facing lens mirrors operator-facing lens. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Classify | A declared step in the canonical operational flow of KESF. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Bind | A declared step in the canonical operational flow of KESF. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KESF. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KESF. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KESF. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KESF. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paylockx | A versioned, signed, policy-bound interface with paylockx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreaudit | A versioned, signed, policy-bound interface with koreaudit. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KESF falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KESF is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KESF is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KESF operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KESF produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'kesf' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KESF in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised KESF client

**Adversary intent.** An actor attempts the following against KESF: caller impersonates an authorised kesf client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Kore Enterprise Security Framework refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KESF.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kesf.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a KESF envelope in transit or at rest

**Adversary intent.** An actor attempts the following against KESF: tampering with a kesf envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kesf.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a KESF envelope

**Adversary intent.** An actor attempts the following against KESF: counterparty denies consuming or producing a kesf envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kesf.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KESF from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KESF. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KESF over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Classify.**

KESF performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Bind.**

KESF performs the `bind` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Release.**

KESF performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

KESF performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KESF performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KESF are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KES-01 | Release without live policy binding | Catastrophic | PolicyBindingEngine fail-closed + release-gate refusal + Sentinel; residual Low. |
| RR-KES-02 | Collision on settlement ID | High | Deterministic minter + collision guard + cycle-hold; residual Low. |
| RR-KES-03 | Incomplete evidence pack | High | EvidencePackComposer completeness gate + anchor refusal; residual Low. |
| RR-KES-04 | Regulator-lens asymmetry vs operator | High | Quorum-signed cover + scheduled symmetry audit; residual Low. |
| RR-KES-05 | Anchor-plane backlog | Medium | ReleaseAnchor fleet scaling + corridor hold-until-anchored; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Release-gate latency p99 | ≤ 900 ms | gate request → release envelope |
| Policy-binding coverage | 100% | every gate LICK-bound |
| Evidence-pack completeness | 100% | every release pack anchored |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 2 / 3 — Governance and legal basis
- FATF Recommendation 10 / 16 — CDD and wire-transfer transparency
- SOC 2 Type II — Release-ceremony integrity
- ISO 27001 Annex A.9 / A.12 / A.18 — Access, operations and compliance
- POPIA / GDPR Article 5 / 32 — Minimisation and security of processing
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `KESF.Module/Services/KESFService.cs` — framework orchestrator
- KoreNet internal: `PayLockX.Module` — release tarmac
- KoreNet internal: `KoreAudit.Module` — evidence retention

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-098.*
