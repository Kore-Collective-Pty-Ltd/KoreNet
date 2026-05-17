# UnifiedAccountView — Cross-rail account aggregation with canonical APO posture

**Publication.** KN-WP-040 · Core Platform · Visibility
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

UnifiedAccountView is the sovereign cross-rail account-aggregation
module of the Kore Nation. For every account-holder the platform
serves — retail, institutional, sovereign operator, correspondent —
UnifiedAccountView produces a single consolidated view of every
balance that holder is entitled to see, across every rail, with a
canonical APO posture overlay per slice and a UETR-linked lineage
from the view back to every posting that produced the current state.
It is the visibility surface the application layer consumes; it is
explicitly not an authoritative balance — authority still resides
with KoreLedger.

Every read through UnifiedAccountView is KoreID-entitlement gated.
Counterparty redaction overlays are applied per corridor and per
regulator lens, so the same underlying posting can be served to the
account-holder with full detail, to a correspondent with partial
redaction, and to a regulator with the mandated transparency — all
from the same anchored source. The APO posture overlay is taken
directly from the RailSync Universal Visibility plane with sub-two-
second freshness, and a slice that is not in a posting-eligible state
is displayed with a drift badge that reflects the exact reason
(awaiting anchor confirmation, Sentinel hold, corridor throttle,
pending reconciliation resolution).

UnifiedAccountView is paired with KoreVault (slice catalogue),
KoreLedger (authoritative balance source), RailSync (APO overlay),
OmniView (UV plane), KoreID (entitlement), Sentinel (clearance
posture) and RegulatoryGateway (regulator-lens composition). The
module is read-only by design; it can surface a break, it can
escalate a clearance anomaly, but it cannot post, hold or release
— those authorities remain with the modules that own them.

This white paper defines, in sovereign institutional terms, the constitutional role of UnifiedAccountView inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *UnifiedAccountView operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

UnifiedAccountView carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Cross-Rail Aggregation | One view across every rail |
| APO-Posture Overlay | Every slice carries APO state |
| UETR-Linked History | Full posting lineage per slice |
| Entitlement-Scoped Reads | KoreID-gated access |
| Regulator Lens | Counterparty redaction overlays |
| Drift Badge | Live drift indicator per slice |

## 3. Scope & Positioning

**UnifiedAccountView is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Cross-Rail Aggregation, APO-Posture Overlay, UETR-Linked History, Entitlement-Scoped Reads, Regulator Lens, Drift Badge |
| Primary flow | Assemble → Overlay → Redact → Serve → Attest |
| Upstream dependencies (authoritative sources) | KoreLedger, KoreVault, RailSync, KoreID, Sentinel, KoreAudit |
| Downstream consumers (authoritative sinks) | OmniView, KoreDex, RegulatoryGateway, KoreNet.API |
| Regulatory classification | GDPR / POPIA Art. 5, PCI DSS v4.0 Req. 3, SOC 2 Type II |

**UnifiedAccountView is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

UnifiedAccountView is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ViewComposer

**Role.** Per-request consolidated view composer.

On every authorised read, resolves the account-holder's slice set from KoreVault, pulls the authoritative balance from KoreLedger, overlays APO posture from RailSync and stitches the response under the caller's entitlement scope.

### 4.2 EntitlementGate

**Role.** KoreID entitlement enforcer.

Resolves the caller's KoreID, entitlements and active lens (holder, counterparty, regulator) and enforces the scope on every field returned. An unscoped field is, by contract, never serialised.

### 4.3 RedactionOverlay

**Role.** Per-lens redaction composer.

Applies the lens-specific redaction policy (counterparty amount bucketing, regulator transparency window, holder full detail) at serialisation time so the same backing posting can be rendered differently for different callers without maintaining duplicate state.

### 4.4 LineageResolver

**Role.** UETR-linked posting-lineage resolver.

For a slice balance, walks the UETR-linked posting lineage back to its anchored source — genesis anchor, corridor charter, correspondent funding, reconciliation compensation — so a caller can prove the balance from the root chain of evidence.

### 4.5 PostureFreshnessMonitor

**Role.** UV-plane freshness enforcer.

Tracks the RailSync UV feed's freshness and degrades the view to a drift-badge state (not stale-balance) whenever freshness exceeds the two-second envelope. Callers never see a balance they cannot rely on without the drift badge.

### 4.6 RegulatorLens

**Role.** Regulator-scoped view composer.

Composes the regulator-lens view from the same backing data with the mandated transparency window, watermarks the render with the regulator's channel watermark and hands the composition to RegulatoryGateway for delivery.

### 4.99 Operational Flow

The canonical operational flow of UnifiedAccountView is:

**Assemble → Overlay → Redact → Serve → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

UnifiedAccountView exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 View compose (gRPC)

```proto
rpc ComposeView(ViewRequest) returns (ViewResponse);

message ViewRequest {
  string koreid = 1;
  string lens = 2;              // HOLDER | COUNTERPARTY | REGULATOR
  string account_id = 3;
  google.protobuf.Timestamp as_of = 4;
  repeated string scope = 5;    // slice-ids requested
}

message ViewResponse {
  repeated SliceView slices = 1;
  string uv_freshness = 2;      // millis
  bytes  view_hash = 3;         // canonical render hash
  string drift_badge = 4;       // OK | DEGRADED | HELD
}
```

### 5.2 Regulator-lens render (JSON)

```json
POST /v1/view/regulator
Authorization: Bearer <koreid-regulator-token>

{
  "regulator_channel": "SARB.SupervisoryReporting",
  "account_id": "acct_01HQY7K2...",
  "transparency_window": "P90D",
  "watermark": "SARB-FSCA-2026-Q2"
}
```

### 5.3 Lineage resolve (CLI)

```bash
uav resolve-lineage \
    --slice slice_01HQY7K2... \
    --uetr 4d7f1c... \
    --out /var/evidence/uav/lineage.json
```

## 6. Security & Compliance

Security in UnifiedAccountView is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Information Disclosure | Balance leakage to an unentitled caller | EntitlementGate resolves KoreID on every read; unscoped fields are never serialised; redaction overlay applies at the serialiser. |
| Tampering | Stale balance passed off as live | PostureFreshnessMonitor attaches a drift badge when the UV feed exceeds the two-second envelope; callers cannot mistake stale data for live. |
| Spoofing | Forged bearer on a view request | KoreID attestation + mTLS on every request; bearer tokens are short-lived and anchored to the caller's KoreID. |
| Elevation of Privilege | Writes attempted through the view surface | Architectural — the module is read-only; there is no write path at runtime. |
| Denial of Service | View saturation during market open | Per-caller rate limit + read-through cache scoped by entitlement + KEDA scaling on queue depth; caches are lens-bound. |
| Repudiation | Caller denies having received a balance view | Every rendered view is hashed and recorded against the caller's KoreID in KoreAudit under the view-evidence retention class. |

### 6.2 Cryptographic Primitives

- TLS 1.3 with mutual authentication on every read
- JWT access tokens signed by KoreID with short validity and entitlement claims
- HMAC-SHA256 LICK envelopes on every rendered view hash recorded to KoreAudit
- SHA-256 canonical hash of the rendered view pinned to the caller's KoreID

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| GDPR / POPIA Art. 5 | Data minimisation and purpose limitation |
| PCI DSS v4.0 Req. 3 | Protect stored account data |
| SOC 2 Type II | Access-control and monitoring discipline |
| ISO 27001 A.9 | Access control |
| FATF R.16 | Beneficiary information completeness on regulator views |

### 6.4 Fail-Closed Posture

UnifiedAccountView is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

UnifiedAccountView is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| View compose p99 | ≤ 250 ms | request-to-render |
| UV freshness p99 | ≤ 2 s | posting-to-view |
| Entitlement-enforcement integrity | 100% | no unscoped field serialised |
| Lineage resolve p95 | ≤ 500 ms | slice-to-root |
| View availability | 99.95% | read window |

### 7.2 Runbook Triggers

- **UV-plane staleness.** PostureFreshnessMonitor attaches a drift badge; entitled operators see the underlying RailSync health; callers continue to receive views with the badge until freshness recovers.
- **Entitlement resolver outage.** ViewComposer fails closed; callers receive a structured diagnostic; no partial views are served. KoreID operations is paged.
- **Read-saturation event.** Per-caller token-bucket tightens; the lens-scoped cache is extended; read-side KEDA scaling lifts composer replicas.
- **Regulator lens composition.** RegulatorLens composes the lens-scoped render, watermarks by channel and hands off to RegulatoryGateway; the hash of the rendered view is anchored for the caller's audit.

### 7.3 Observability Surface

- KorePulse signals: `uav.view.rendered`, `uav.view.denied`, `uav.freshness.degraded`, `uav.lineage.resolved`.
- Metrics: `compose_latency_ms`, `uv_freshness_ms`, `cache_hit_rate`, `lineage_depth`.
- Per-call KoreID + lens + account-slice scope in structured logs.
- Traces: request → entitlement → compose → redact → serialise.
- Dashboards: View Health, UV Freshness, Entitlement Denials, Lens Coverage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-view rendered-hash record | KoreID + lens + canonical hash |
| Per-denial structured record | Entitlement gap + policy reason |
| Per-regulator-lens render | Watermarked and delivered via RegulatoryGateway |
| Per-lineage resolve trace | UETR-walk anchored to root |

## 8. Deployment Footprint

The production footprint of UnifiedAccountView is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — unifiedaccountview namespace |
| Namespace | uav-prod |
| Runtime | .NET 10 (`KoreNet.UnifiedAccountView.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/unifiedaccountview:v1.0.0-gab418eda9d5e |
| Replica topology | 8 composer / 4 entitlement-gate / 4 lineage-resolver / 4 regulator-lens |
| Resource footprint (per replica) | 4 vCPU / 8Gi per composer; lens replicas provisioned with regulator-scope quota |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

UnifiedAccountView holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Authoritative balance |
| KoreVault | Slice catalogue |
| RailSync | APO posture overlay |
| KoreID | Entitlement and lens resolution |
| Sentinel | Clearance-posture flags |
| KoreAudit | View-evidence retention |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| OmniView | Cross-platform composite views |
| KoreDex | Counterparty eligibility rendering |
| RegulatoryGateway | Regulator-lens pack composition |
| KoreNet.API | Authenticated read surface |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of UnifiedAccountView. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Cross-Rail Aggregation | A standing sovereign commitment of UnifiedAccountView — one view across every rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| APO-Posture Overlay | A standing sovereign commitment of UnifiedAccountView — every slice carries apo state. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Linked History | A standing sovereign commitment of UnifiedAccountView — full posting lineage per slice. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Entitlement-Scoped Reads | A standing sovereign commitment of UnifiedAccountView — koreid-gated access. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Lens | A standing sovereign commitment of UnifiedAccountView — counterparty redaction overlays. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift Badge | A standing sovereign commitment of UnifiedAccountView — live drift indicator per slice. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Assemble | A declared step in the canonical operational flow of UnifiedAccountView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Overlay | A declared step in the canonical operational flow of UnifiedAccountView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Redact | A declared step in the canonical operational flow of UnifiedAccountView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Serve | A declared step in the canonical operational flow of UnifiedAccountView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of UnifiedAccountView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within UnifiedAccountView. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to omniview | A versioned, signed, policy-bound interface with omniview. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by UnifiedAccountView falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in UnifiedAccountView is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

UnifiedAccountView is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

UnifiedAccountView operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by UnifiedAccountView produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'unifiedaccountview' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by UnifiedAccountView in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Information Disclosure: Balance leakage to an unentitled caller

**Adversary intent.** An actor attempts the following against UnifiedAccountView: balance leakage to an unentitled caller. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** EntitlementGate resolves KoreID on every read; unscoped fields are never serialised; redaction overlay applies at the serialiser.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.unifiedaccountview.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Stale balance passed off as live

**Adversary intent.** An actor attempts the following against UnifiedAccountView: stale balance passed off as live. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** PostureFreshnessMonitor attaches a drift badge when the UV feed exceeds the two-second envelope; callers cannot mistake stale data for live.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.unifiedaccountview.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Forged bearer on a view request

**Adversary intent.** An actor attempts the following against UnifiedAccountView: forged bearer on a view request. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KoreID attestation + mTLS on every request; bearer tokens are short-lived and anchored to the caller's KoreID.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.unifiedaccountview.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing UnifiedAccountView from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in UnifiedAccountView. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to UnifiedAccountView over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Assemble.**

UnifiedAccountView performs the `assemble` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Overlay.**

UnifiedAccountView performs the `overlay` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Redact.**

UnifiedAccountView performs the `redact` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Serve.**

UnifiedAccountView performs the `serve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

UnifiedAccountView performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for UnifiedAccountView are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-UAV-01 | Balance leakage to unentitled caller | Catastrophic | EntitlementGate + per-lens serialiser redaction; residual Low. |
| RR-UAV-02 | Stale balance served without drift badge | High | PostureFreshnessMonitor pinned to 2s envelope; residual Low. |
| RR-UAV-03 | Read saturation during market open | Medium | Per-caller token-bucket + lens-bound cache + KEDA scale; residual Low. |
| RR-UAV-04 | Regulator-lens mis-scope to another regulator | High | RegulatorLens channel-binding + RegulatoryGateway scope check; residual Low. |
| RR-UAV-05 | View-evidence retention gap | Medium | Rendered-view hash anchored to KoreID in KoreAudit; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Read latency p99 | ≤ 150 ms | assembled view |
| Posture freshness | ≤ 2 s | from UV plane |
| Entitlement hit-rate | 100% | no ungated read |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- GDPR Article 5 — Principles relating to processing of personal data
- POPIA (RSA) Condition 3 — Purpose specification
- PCI DSS v4.0 Requirement 3 — Protect stored account data
- SOC 2 Type II — Access-control and monitoring discipline
- ISO 27001 Annex A.9 — Access control
- FATF Recommendation 16 — Beneficiary information on regulator views
- IETF RFC 9562 — Universally unique identifiers (UUIDv4, UETR)
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNet.UnifiedAccountView.Module/*` (composer, entitlement-gate, lineage-resolver, regulator-lens, posture-monitor)
- KoreNet internal: `RailSync.Module/*` — Universal Visibility plane

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-040.*
