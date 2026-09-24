# KCSA — Sovereign central security assurance — KORE-KCSA-EUR500B-class sovereign vault assurance and posture plane

**Publication.** KN-WP-099 · Core Platform · Central Security Assurance
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KCSA is the Kore Central Security Assurance plane of the Kore
Nation. It is the module that operates the assurance plane over
every KCSA-class sovereign vault, including the headline
KORE-KCSA-EUR500B pool and its paired KORE-KCSA-USD and
KORE-KCSA-GBP pools. KCSA surfaces the live vault posture to
governance, attests every persona that touches the vault,
co-signs the KESF release envelope on behalf of the assurance
plane, and publishes the vault lens to the regulator under the
declared disclosure cadence.

KCSA is drift-closed by design. The vault posture it publishes
is continuously cross-checked against KoreLedger,
NostroManagement and UMA; any drift above the envelope is
emitted as a KorePulse `kcsa.vault.drift` incident and halts
every corridor draw against the affected vault until the
drift is resolved through the drift-audit ceremony. The
rate-limit bucket against every KCSA pool (e.g.
`vault:KORE-KCSA-EUR500B`) is enforced continuously; buckets
are not overridden without a quorum-signed envelope.

KCSA is paired with KoreVault (sovereign vault substrate), KESF
(ceremony substrate), PayLockX (release tarmac), LICK (policy
binding), KoreID (persona identity), KoreLedger (posting
substrate), RegulatoryGateway (regulator posture lens),
Sentinel (drift escalation), OmniView (vault dashboards) and
KoreChain (posture anchor). It operates under the Kore Society
Sovereign DAO Cooperative's central-assurance mandate, with
the Sovereign Operator accountable for posture freshness,
persona-attestation coverage and release-gate coupling.

This white paper defines, in sovereign institutional terms, the constitutional role of KCSA inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KCSA operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KCSA carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Central Assurance | Single sovereign assurance plane over every KCSA-class vault |
| EUR500B Pool Discipline | KORE-KCSA-EUR500B operated under quorum-gated release policy |
| Posture Publication | Vault posture surfaced continuously to governance |
| Attested Access | Every vault-touching persona attested on every request |
| Ceremony Coupling | Vault release couples to the KESF ceremony |
| Regulator-Binding | Per-regulator lens on the full vault posture |

## 3. Scope & Positioning

**KCSA is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Central Assurance, EUR500B Pool Discipline, Posture Publication, Attested Access, Ceremony Coupling, Regulator-Binding |
| Primary flow | Observe → Attest → Gate → Release → Anchor |
| Upstream dependencies (authoritative sources) | KoreVault, LICK, KoreID, KESF, KoreLedger |
| Downstream consumers (authoritative sinks) | PayLockX, RegulatoryGateway, Sentinel, OmniView, KoreChain, PaymentFinality |
| Regulatory classification | CPMI-IOSCO PFMI Principle 9 / 10, Basel III Liquidity Coverage Ratio, SOC 2 Type II |

**KCSA is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KCSA is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KCSAService

**Role.** Authoritative central assurance orchestrator.

Operates the central assurance plane over every KCSA-class sovereign vault (including KORE-KCSA-EUR500B); binds the vault posture to the KESF ceremony. Lives in `KCSA.Module/Services/KCSAService.cs`.

### 4.2 VaultPostureMonitor

**Role.** Continuous posture plane.

Polls KoreVault for every KCSA-class pool, surfaces the live balance, posting stream and pool lock state, and emits a signed posture tick on every change.

### 4.3 PersonaAttestor

**Role.** Per-request attestor.

Validates the KoreID persona on every vault-touching request — reads included — and refuses any request whose persona fails attestation or whose entitlement is stale.

### 4.4 ReleaseCoSigner

**Role.** Ceremony co-signer.

Co-signs the KESF release envelope on behalf of the assurance plane; a KESF release without a KCSA co-signature does not hand off to PayLockX.

### 4.5 LockStateGuard

**Role.** Vault lock guard.

Maintains the sovereign lock state for every KCSA pool and enforces the rate-limit bucket `vault:KORE-KCSA-EUR500B` style policy on every draw.

### 4.6 RegulatorLens

**Role.** Vault disclosure.

Publishes the vault posture to the regulator under the declared disclosure cadence with a quorum-signed cover sheet and a KoreChain anchor on every publication.

### 4.7 DriftDetector

**Role.** Posture drift guard.

Cross-checks vault posture against KoreLedger, NostroManagement and UMA continuously; any drift above the envelope is emitted as a KorePulse `kcsa.vault.drift` incident and halts corridor draws.

### 4.8 KCSAGrpcService

**Role.** gRPC surface.

Exposes `GetPosture`, `Attest`, `CoSignRelease` with mutual-TLS 1.3 and LICK-signed envelopes.

### 4.9 AnchorBroker

**Role.** Anchor plane.

Submits every posture tick and co-signed release to KoreChain within the declared cadence and mirrors every anchor onto the BTC + ETH triple-anchor rail.

### 4.99 Operational Flow

The canonical operational flow of KCSA is:

**Observe → Attest → Gate → Release → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KCSA exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Fetch vault posture (gRPC)

```proto
rpc GetPosture(PostureRequest) returns (PostureResponse);

message PostureRequest {
  string vault_id = 1;           // KORE-KCSA-EUR500B | KORE-KCSA-USD250B | KORE-KCSA-GBP150B
  string persona_kid = 2;
  string lens = 3;               // FULL | POOL_ONLY | REGULATOR_LENS
}

message PostureResponse {
  string vault_id = 1;
  Money total_balance = 2;
  Money encumbered = 3;
  Money available = 4;
  string lock_state = 5;         // OPEN | CEREMONY_ARMED | CEREMONY_SEALED | HOLD
  string posture_hash = 6;
  string anchor_block = 7;
  google.protobuf.Timestamp as_of = 8;
}
```

### 5.2 Co-sign a KESF release (JSON)

```json
POST /v1/kcsa/release/co-sign
Authorization: Bearer <kcsa-operator-token>

{
  "settlement_id": "KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S",
  "vault_id": "KORE-KCSA-EUR500B",
  "uetr": "4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a",
  "amount": {"currency": "EUR", "value": "100000000000.00"},
  "persona_kid": "kid:operator_kcsa_a",
  "co_sign_quorum": [
    "kid:kcsa_gov_a", "kid:kcsa_gov_b", "kid:kcsa_gov_c"
  ]
}
```

### 5.3 Vault drift audit (CLI)

```bash
kcsa drift-audit \
    --vault KORE-KCSA-EUR500B \
    --window 2026-04-19T00:00:00Z/2026-04-19T23:59:59Z \
    --report /var/evidence/kcsa/drift.json
```

## 6. Security & Compliance

Security in KCSA is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised KCSA client | Every caller is bound to a KoreID persona certificate; Kore Central Security Assurance refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KCSA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a KCSA envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a KCSA envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a KCSA surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The KCSA.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate KCSA outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the KCSA ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 9 / 10 | Money settlements and physical settlement integrity |
| Basel III Liquidity Coverage Ratio | LCR-eligible sovereign pool |
| SOC 2 Type II | Central assurance integrity |
| ISO 27001 Annex A.9 / A.10 / A.18 | Access, cryptography and compliance |
| POPIA / GDPR Article 32 | Security of processing |

### 6.4 Fail-Closed Posture

KCSA is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KCSA is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Posture freshness p99 | ≤ 500 ms | vault print → KCSA surface |
| Persona attestation coverage | 100% | every vault-touching request attested |
| Release-gate coupling integrity | 100% | no release without KESF + KCSA co-sign |
| Anchor cadence adherence | 100% | every KCSA envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | KCSA refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **KCSA ingress saturation.** Scale the KCSA.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **KCSA anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **KCSA policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **KCSA quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **KCSA drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `kcsa_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `kcsa_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `kcsa_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `kcsa_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `kcsa_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `KCSA — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.kcsa.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| KCSA envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| KCSA quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| KCSA drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| KCSA regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| KCSA runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of KCSA is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — kcsa namespace |
| Namespace | kcsa-prod |
| Runtime | .NET 10 (`KCSA.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/kcsa:v1.0.0-g3dbc3becbfc6 |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 kcsa-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KCSA holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | Sovereign vault substrate |
| LICK | Policy binding |
| KoreID | Persona identity |
| KESF | Ceremony substrate |
| KoreLedger | Posting substrate |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| PayLockX | Release tarmac |
| RegulatoryGateway | Regulator posture lens |
| Sentinel | Drift escalation |
| OmniView | Vault dashboards |
| KoreChain | Posture anchor |
| PaymentFinality | Vault-bound finality lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KCSA. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Central Assurance | A standing sovereign commitment of KCSA — single sovereign assurance plane over every kcsa-class vault. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| EUR500B Pool Discipline | A standing sovereign commitment of KCSA — kore-kcsa-eur500b operated under quorum-gated release policy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Posture Publication | A standing sovereign commitment of KCSA — vault posture surfaced continuously to governance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Attested Access | A standing sovereign commitment of KCSA — every vault-touching persona attested on every request. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Ceremony Coupling | A standing sovereign commitment of KCSA — vault release couples to the kesf ceremony. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator-Binding | A standing sovereign commitment of KCSA — per-regulator lens on the full vault posture. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of KCSA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KCSA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Gate | A declared step in the canonical operational flow of KCSA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KCSA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KCSA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KCSA. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to kesf | A versioned, signed, policy-bound interface with kesf. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paylockx | A versioned, signed, policy-bound interface with paylockx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KCSA falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KCSA is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KCSA is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KCSA operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KCSA produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'kcsa' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KCSA in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised KCSA client

**Adversary intent.** An actor attempts the following against KCSA: caller impersonates an authorised kcsa client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Kore Central Security Assurance refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KCSA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kcsa.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a KCSA envelope in transit or at rest

**Adversary intent.** An actor attempts the following against KCSA: tampering with a kcsa envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kcsa.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a KCSA envelope

**Adversary intent.** An actor attempts the following against KCSA: counterparty denies consuming or producing a kcsa envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kcsa.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KCSA from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KCSA. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KCSA over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

KCSA performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Attest.**

KCSA performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Gate.**

KCSA performs the `gate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Release.**

KCSA performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KCSA performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KCSA are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KCS-01 | Release without co-signature | Catastrophic | ReleaseCoSigner fail-closed + KESF refusal + Sentinel; residual Low. |
| RR-KCS-02 | Vault posture drift vs KoreLedger | High | DriftDetector + corridor hold + governance escalation; residual Low. |
| RR-KCS-03 | Unattested vault read | High | PersonaAttestor + KoreID bind + lens audit; residual Low. |
| RR-KCS-04 | Rate-limit bucket overrun | Medium | LockStateGuard + vault bucket backoff + operator alert; residual Low. |
| RR-KCS-05 | Anchor-window overrun | Medium | AnchorBroker fleet scaling + triple-anchor failover; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Posture freshness p99 | ≤ 500 ms | vault print → KCSA surface |
| Persona attestation coverage | 100% | every vault-touching request attested |
| Release-gate coupling integrity | 100% | no release without KESF + KCSA co-sign |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 9 / 10 — Money settlements and physical settlement integrity
- Basel III Liquidity Coverage Ratio — LCR-eligible sovereign pool
- SOC 2 Type II — Central assurance integrity
- ISO 27001 Annex A.9 / A.10 / A.18 — Access, cryptography and compliance
- POPIA / GDPR Article 32 — Security of processing
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `KCSA.Module/Services/KCSAService.cs` — central assurance orchestrator
- KoreNet internal: `KoreVault.Module` — sovereign vault substrate (KORE-KCSA-EUR500B pool)
- KoreNet internal: `KESF.Module` — ceremony substrate

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-099.*
