# UAL — Unified Access Layer — sovereign access-policy surface bound to KoreID and KoreVault

**Publication.** KN-WP-091 · Core Platform · Identity & Access
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

UAL (Unified Access Layer) is the Kore Nation's authoritative access-
policy surface. It is the single source of truth for who, under what
scope, for what resource, under what corridor, may perform what
operation on the platform. No module runs its own parallel access
database; modules evaluate against UAL, and UAL's decisions are bound
by KoreID (subject identity), KoreVault (key custody), LICK (seal) and
KoreChain (anchored decision log). The platform's access surface is, in
other words, a single lens — not a patchwork of per-module checks.

Grants are least-privilege by construction. A grant names the subject
(a KoreID), the resource (a canonical handle), the operation (a named
action), the corridor (where applicable) and the lens (where the scope
is narrowed further). Grants carry an explicit lifespan; expiration is
honoured without operator action. Every grant is sealed under HMAC-
SHA256 with a rotated key class; forgery requires breaking the
rotation discipline, which the KoreVault-backed custody prevents.

Decisions are audit-replayable. Every allow or deny is composed with
the evidence chain that drove it — subject attestation, policy chain,
corridor posture, toggle state — and is anchored on KoreChain as a
compressed decision envelope. An auditor replaying the log can
reconstruct any decision from the anchored envelope alone; the live
system does not need to be available. Elevations — grants beyond the
default lens — require a sovereign quorum and are anchored as separate
quorum envelopes.

UAL is paired with KoreID (subject identity), KoreVault (signing-key
custody), UCC (secured-transactions policy surface), UFG (operation
authorisation), Sentinel (posture escalation on anomalous decision
rate), RegulatoryGateway (regulator lens) and KorePulse (decision
signal bus). It operates under the Kore Society's identity-and-access
mandate, with the Sovereign Operator accountable for policy integrity,
grant discipline and decision evidence.

This white paper defines, in sovereign institutional terms, the constitutional role of UAL inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *UAL operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

UAL carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Policy Authority | UAL is the single source of truth for platform access policy |
| KoreID-Bound Subjects | Every subject carries a KoreID signer identity |
| Scope-Least Privilege | Grants expressed in corridor + lens + resource scope |
| LICK-Sealed Grants | Every grant sealed by HMAC-SHA256 under rotation |
| Audit-Replayable Decisions | Every allow/deny decision reconstructable from evidence |
| Quorum-Gated Elevations | Elevation grants require sovereign quorum |

## 3. Scope & Positioning

**UAL is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Policy Authority, KoreID-Bound Subjects, Scope-Least Privilege, LICK-Sealed Grants, Audit-Replayable Decisions, Quorum-Gated Elevations |
| Primary flow | Author → Evaluate → Grant → Revoke → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, UCC |
| Downstream consumers (authoritative sinks) | UFG, Sentinel, RegulatoryGateway, KorePulse, KoreAudit, KoreChain |
| Regulatory classification | ISO 27001 A.9 access control, POPIA / GDPR Art. 5, SOC 2 CC6 logical access |

**UAL is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

UAL is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UALModuleService

**Role.** Authoritative unified access policy service.

Lives in `UAL.Module/Services/UALModuleService.cs`. Owns the admit → classify → act → anchor pipeline for UAL and is the single authority through which every unified access policy request crosses the sovereign boundary inside the Kore Nation.

### 4.2 UALGrpcService

**Role.** gRPC surface for UAL.

Lives in `UAL.Module/Services/UALGrpcService.cs`. Presents the canonical proto-3 interface to platform callers over HTTP/2 with mutual TLS 1.3 and LICK HMAC-SHA256 envelope sealing; refuses any request whose envelope fails replay or whose caller identity is not KoreID-bound.

### 4.3 UALDecisionSearchService

**Role.** UETR-indexed lookup for UAL.

Lives in `UAL.Module/Services/UALDecisionSearchService.cs`. Hosts the authoritative UETR-indexed search surface for unified access policy, backed by a PostgreSQL materialised view and kept hot via the KorePulse signal bus; returns the full evidence envelope for every matched record.

### 4.4 UALEnvelopeComposer

**Role.** Canonical envelope composer.

Composes the canonical unified access policy envelope as deterministic JSON, stamps it with a SHA-256 hash over the canonical form, seals it under LICK HMAC-SHA256 with the active rotation key class and persists the envelope against the module's hash chain.

### 4.5 UALPolicyGate

**Role.** UAL-bound authorisation gate.

Evaluates every admit request against UAL with the caller's KoreID-bound signer envelope; refuses admission on any deny and emits a structured refusal envelope that is anchored on KoreChain as a separate denial record for audit replay.

### 4.6 UALDispatcher

**Role.** Sovereign dispatcher.

Drives the downstream dispatch path for unified access policy, resolves the target module against the sovereign module catalogue, emits the KorePulse `ual.dispatched` signal and binds the dispatch to the operation's UETR so every downstream leg is UETR-indexed.

### 4.7 UALEvidenceRegistry

**Role.** Evidence retention registry.

Retains the per-operation evidence pack — admit envelope, classifier result, dispatch receipt, downstream response, anchor record — for the retention class mandated by RegulatoryGateway; every pack is sealed under LICK and anchored on KoreChain before the module returns.

### 4.8 UALAnchorClient

**Role.** KoreChain anchor client.

Submits the canonical operation envelope to KoreChain under the module's deploy identity, captures the anchor block identifier and the network confirmation and writes the anchor back into the operation record; fail-closed on any anchor failure.

### 4.9 UALSentinelBridge

**Role.** Sentinel incident bridge.

Mirrors structured incidents — quorum-seal failures, evidence gaps, posture degradations, anchor-latency breaches — into Sentinel under the `ual` persona with the full evidence envelope attached for triage.

### 4.10 UALOmniViewBinder

**Role.** OmniView surface binder.

Publishes module posture, operation counters and per-corridor utilisation to OmniView via the KorePulse signal bus; every badge rendered by OmniView for UAL is sourced from this binder, not from ad-hoc queries against the module.

### 4.99 Operational Flow

The canonical operational flow of UAL is:

**Author → Evaluate → Grant → Revoke → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

UAL exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical UAL admit (gRPC)

```proto
EvaluateDecision(DecisionRequest) returns (DecisionReceipt);

message Request {
  string subject_kid = 1;
  string operation = 2;   // canonical action name
  string resource = 3;   // canonical handle
  string corridor = 4;
  string lens = 5;
  bytes evidence_envelope = 6;   // LICK-sealed policy chain
}

message Receipt {
  DecisionOutcome outcome = 1;   // ALLOW | DENY
  string anchor_block = 2;
  string decision_id = 3;
  google.protobuf.Timestamp decided_at = 4;
}
```

### 5.2 UAL operation submission (JSON)

```json
POST /v1/ual/grant
Authorization: Bearer <koreid-caller-token>

{
  "subject_kid": "kid:za_ret_a0f31c8b9d4a",
  "resource": "korepay:leg:issue",
  "operation": "submit",
  "scope": {
    "corridor": "kn-zar-za",
    "lens": "retail-payments"
  },
  "lifespan_minutes": 60,
  "issuer_kid": "kid:za_access_steward_a"
}
```

### 5.3 UAL evidence replay (CLI)

```bash
ual replay \
    --decision-id ual-dec-2026q2-9c1d2e3f \
    --include-evidence \
    --report /var/evidence/ual/replay.json
```

## 6. Security & Compliance

Security in UAL is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on a unified access policy admit | Every caller is KoreID-bound at the gRPC boundary; UALPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set. |
| Tampering | Altered envelope in flight between the caller and UAL | Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope. |
| Repudiation | Caller denies a unified access policy operation they admitted | Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of sovereign unified access policy evidence | Evidence packs are lens-scoped and sealed under LICK with retention-class-bound key material; cross-lens reads are refused by KoreVault scope and every access is logged. |
| Denial of Service | Flood of unified access policy admit requests | Admission is KEDA-scaled on request depth; UAL-gated rate limits hold per-caller per-minute ceilings; overflow is shed with a structured rate-limit refusal envelope. |
| Elevation of Privilege | Attempt to dispatch a unified access policy operation outside the caller's sanctioned scope | UALPolicyGate consults UAL with the full policy chain; any scope over-reach is refused and mirrored to Sentinel as an elevation-attempt incident. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every unified access policy operation pack
- KoreID-bound signer envelopes on caller admission and on quorum-sealed escalation paths
- SHA-256 canonical-form hash on every admitted envelope anchored on KoreChain
- TLS 1.3 with mutual authentication on every external surface exposed by `UAL.Module`
- KoreVault-backed key custody with quarterly rotation for every signing-key class used by the module

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 27001 A.9 access control | Operational-risk envelope |
| POPIA / GDPR Art. 5 | Lawfulness, fairness and minimisation of processing |
| SOC 2 CC6 logical access | Sectoral discipline |
| CPMI-IOSCO PFMI Principle 17 | Operational risk of a financial market infrastructure |
| POPIA s.19 security safeguards | Access control and communications security |
| ISO 27001 A.9 / A.13 | Access control and communications security |

### 6.4 Fail-Closed Posture

UAL is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

UAL is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Decision p95 | ≤ 40 ms | policy evaluation latency |
| Decision-evidence hit-rate | 100% | every decision evidenced |
| Unauthorised-grant rate | 0 | no grant without policy chain |
| Revocation propagation p99 | ≤ 2 s | revoke → effect at every consumer |
| Anchor latency p99 | ≤ 7 s | complete → anchored on KoreChain |
| Refusal-evidence hit-rate | 100% | every refusal carries a structured envelope |

### 7.2 Runbook Triggers

- **Quorum-seal failure.** A unified access policy envelope that requires quorum sealing fails to collect a complete signer set inside the quorum window; the envelope is held open, the missing signers are paged, the `ual.quorum.stall` signal is emitted, and the envelope is either resumed when quorum completes or refused and anchored as a denial record on window close.
- **Evidence-envelope gap.** A unified access policy admit request arrives without the full evidence pack required by the classifier; the request is refused closed with a structured `ual.evidence.gap` refusal envelope, the caller is notified and Sentinel is paged if the gap pattern recurs.
- **Anchor-latency breach.** Anchor latency crosses the p99 SLO; KorePulse fires the `ual.anchor.latency` alert, the anchor client's retry envelope is widened under governance review, and any in-flight operation that fails to anchor inside the extended window is rolled back under the module's anchor-rollback workflow.
- **Corridor-posture degradation.** A corridor carried by the module is posture-degraded by KorePulse; admission of new operations on the corridor is frozen, existing operations complete or are refused, and the module emits a posture-degraded badge to OmniView until the corridor returns to nominal.
- **UAL elevation attempt.** UAL returns a deny on an elevation path; the attempt is anchored as a denial record, Sentinel is paged under the `ual` persona with the full policy chain attached, and the caller is notified through the standard refusal path.

### 7.3 Observability Surface

- KorePulse signals: `ual.policy.authored`, `ual.grant.issued`, `ual.grant.revoked`, `ual.decision.allowed`, `ual.decision.denied`, `ual.elevation.quorum-sealed`.
- Metrics: `decision_latency_ms`, `revocation_propagation_ms`, `elevation_cadence`, `unauthorised_grant_count`, `policy_chain_depth_p95`.
- Traces: admit → classify → dispatch → settle → anchor across `UAL.Module`.
- Dashboards: UAL Funnel, UAL Corridor Posture, UAL Anchor Health, UAL Refusal Patterns.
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

The production footprint of UAL is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — ual namespace |
| Namespace | ual-prod |
| Runtime | .NET 10 (`UAL.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/ual:v1.0.0-g1c5e9db92c22 |
| Replica topology | 6 evaluate / 4 grant / 4 revoke / 2 elevation / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; Redis-backed hot policy cache |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

UAL holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Subject identity |
| KoreVault | Signing-key custody |
| UCC | Secured-transactions scope consumer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| UFG | Operation-authorisation consumer |
| Sentinel | Posture-degradation escalation |
| RegulatoryGateway | Regulator lens consumer |
| KorePulse | Decision signal bus |
| KoreAudit | Evidence-pack retention |
| KoreChain | Operation anchoring |
| OmniView | UAL lifecycle badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of UAL. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Policy Authority | A standing sovereign commitment of UAL — ual is the single source of truth for platform access policy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreID-Bound Subjects | A standing sovereign commitment of UAL — every subject carries a koreid signer identity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Scope-Least Privilege | A standing sovereign commitment of UAL — grants expressed in corridor + lens + resource scope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Sealed Grants | A standing sovereign commitment of UAL — every grant sealed by hmac-sha256 under rotation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit-Replayable Decisions | A standing sovereign commitment of UAL — every allow/deny decision reconstructable from evidence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum-Gated Elevations | A standing sovereign commitment of UAL — elevation grants require sovereign quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Author | A declared step in the canonical operational flow of UAL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evaluate | A declared step in the canonical operational flow of UAL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Grant | A declared step in the canonical operational flow of UAL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Revoke | A declared step in the canonical operational flow of UAL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of UAL. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within UAL. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ucc | A versioned, signed, policy-bound interface with ucc. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ufg | A versioned, signed, policy-bound interface with ufg. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by UAL falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in UAL is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

UAL is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

UAL operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by UAL produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'ual' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by UAL in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on a unified access policy admit

**Adversary intent.** An actor attempts the following against UAL: fabricated caller identity on a unified access policy admit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is KoreID-bound at the gRPC boundary; UALPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ual.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered envelope in flight between the caller and UAL

**Adversary intent.** An actor attempts the following against UAL: altered envelope in flight between the caller and ual. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ual.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Caller denies a unified access policy operation they admitted

**Adversary intent.** An actor attempts the following against UAL: caller denies a unified access policy operation they admitted. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ual.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing UAL from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in UAL. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to UAL over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Author.**

UAL performs the `author` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Evaluate.**

UAL performs the `evaluate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Grant.**

UAL performs the `grant` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Revoke.**

UAL performs the `revoke` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

UAL performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for UAL are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-UAL-01 | Unauthorised elevation | Catastrophic | Quorum envelope refusal + anchored denial + Sentinel incident; residual Low. |
| RR-UAL-02 | Stale revocation on cache | High | Push-based revocation propagation + TTL gate + readback; residual Low. |
| RR-UAL-03 | Policy-chain forgery | Catastrophic | LICK-sealed policy chain + KoreVault custody + Sentinel posture; residual Low. |
| RR-UAL-04 | Scope over-grant | High | Least-privilege review + governance audit + residual Low; residual Low. |
| RR-UAL-05 | Decision-log drift | High | Anchored decision envelope + replay integrity gate; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Decision p95 | ≤ 40 ms | policy evaluation latency |
| Decision-evidence hit-rate | 100% | every decision evidenced |
| Unauthorised-grant rate | 0 | no grant without policy chain |
| Revocation propagation p99 | ≤ 2 s | revoke → effect at every consumer |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 27001 A.9 access control
- SOC 2 CC6 logical access
- POPIA s.19 security safeguards
- NIST SP 800-162 (ABAC)
- CPMI-IOSCO PFMI Principle 17 — Operational risk of a financial market infrastructure
- SOC 2 Type II — Operational controls
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- KoreNet internal: `UAL.Module/Services/*` (UALModuleService, UALGrpcService, UALDecisionSearchService)
- KoreNet internal: UAL sovereign operating doctrine (Kore Society Sovereign DAO Cooperative)
- KoreNet internal: `KoreChain.Module` — sovereign anchor ledger

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-091.*
