# UCC — Sovereign Uniform Commercial Code filing registry with perfection, continuation and termination integrity

**Publication.** KN-WP-092 · Core Platform · Secured-Transactions Registry
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

UCC is the Kore Nation's sovereign Uniform Commercial Code filing
registry. It owns the authoritative filing record for secured-
transactions — UCC-1 financing statements, UCC-3 amendments /
continuations / terminations, UCC-5 correction statements — across
every US state and federal district in which the platform is
transactionally active, together with the international equivalents
(PPSA in Canada and Australia, the UK's Companies Act security
register, the SARB-adjacent NCR surface in South Africa, and others
admitted by the sovereign corridor set). Every filing event is
anchored on KoreChain with a UCC deed envelope bound to the debtor's
KoreID.

Perfection discipline is strict. Perfection timing — the moment at
which the secured party's interest attaches and is perfected against
third parties — is immutable once admitted to the registry. UCC
cannot retroactively rewrite perfection; any correction that affects
perfection is filed as a UCC-5 correction statement and anchored
separately, preserving the original perfection envelope. Continuation
statements (UCC-3 continuations) are refused outside the statutory
window — typically six months preceding lapse — and the registry emits
a KorePulse warning to the secured party as the window opens and again
as it closes.

Termination is clean. When a secured party files a UCC-3 termination,
the registry unwinds perfection, emits a termination receipt to the
debtor, anchors the termination envelope on KoreChain and retains the
full lifecycle record in the sovereign-evidence retention class. A
termination cannot be filed by anyone other than the secured party
(or their KoreID-bound delegate) and is rejected closed on any
signature mismatch. Every filing carries a hash-linked deed envelope
so that the debtor and the secured party can reproduce the filing from
the anchored evidence alone.

UCC is paired with KoreID (debtor + secured-party identity),
KoreVault (deed-signature custody), UAL (secured-party scope policy),
UFG (orchestration of filing operations), RegulatoryGateway (regulator
disclosure), KoreAudit (retention) and LICK (envelope sealing). It
operates under the Kore Society's secured-transactions mandate, with
the Sovereign Operator accountable for perfection integrity,
continuation discipline and termination cleanliness.

This white paper defines, in sovereign institutional terms, the constitutional role of UCC inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *UCC operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

UCC carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Jurisdiction-Scoped Filings | Filings scoped per US state / federal district / international equivalent |
| Perfection Discipline | Perfection timing immutable once admitted |
| Continuation Windows | Continuation statements strictly inside statutory windows |
| Termination Integrity | Termination unwinds perfection cleanly with anchored receipt |
| Anchored Filing Record | Every filing event anchored on KoreChain |
| Deed-Bound Evidence | Every filing carries a UCC deed envelope bound to the debtor KoreID |

## 3. Scope & Positioning

**UCC is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Jurisdiction-Scoped Filings, Perfection Discipline, Continuation Windows, Termination Integrity, Anchored Filing Record, Deed-Bound Evidence |
| Primary flow | Intake → Perfect → Maintain → Terminate → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, UAL |
| Downstream consumers (authoritative sinks) | UFG, RegulatoryGateway, KoreAudit, LICK, KoreAudit, KoreChain |
| Regulatory classification | US UCC Article 9 (all state enactments), POPIA / GDPR Art. 5, Canada PPSA (provincial) |

**UCC is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

UCC is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UCCService

**Role.** Authoritative Uniform Commercial Code filing registry service.

Lives in `UCC.Module/Services/UCCService.cs`. Owns the admit → classify → act → anchor pipeline for UCC and is the single authority through which every Uniform Commercial Code filing registry request crosses the sovereign boundary inside the Kore Nation.

### 4.2 UCCGrpcService

**Role.** gRPC surface for UCC.

Lives in `UCC.Module/Services/UCCGrpcService.cs`. Presents the canonical proto-3 interface to platform callers over HTTP/2 with mutual TLS 1.3 and LICK HMAC-SHA256 envelope sealing; refuses any request whose envelope fails replay or whose caller identity is not KoreID-bound.

### 4.3 UCCFilingSearchService

**Role.** UETR-indexed lookup for UCC.

Lives in `UCC.Module/Services/UCCFilingSearchService.cs`. Hosts the authoritative UETR-indexed search surface for Uniform Commercial Code filing registry, backed by a PostgreSQL materialised view and kept hot via the KorePulse signal bus; returns the full evidence envelope for every matched record.

### 4.4 UCCEnvelopeComposer

**Role.** Canonical envelope composer.

Composes the canonical Uniform Commercial Code filing registry envelope as deterministic JSON, stamps it with a SHA-256 hash over the canonical form, seals it under LICK HMAC-SHA256 with the active rotation key class and persists the envelope against the module's hash chain.

### 4.5 UCCPolicyGate

**Role.** UAL-bound authorisation gate.

Evaluates every admit request against UAL with the caller's KoreID-bound signer envelope; refuses admission on any deny and emits a structured refusal envelope that is anchored on KoreChain as a separate denial record for audit replay.

### 4.6 UCCDispatcher

**Role.** Sovereign dispatcher.

Drives the downstream dispatch path for Uniform Commercial Code filing registry, resolves the target module against the sovereign module catalogue, emits the KorePulse `ucc.dispatched` signal and binds the dispatch to the operation's UETR so every downstream leg is UETR-indexed.

### 4.7 UCCEvidenceRegistry

**Role.** Evidence retention registry.

Retains the per-operation evidence pack — admit envelope, classifier result, dispatch receipt, downstream response, anchor record — for the retention class mandated by RegulatoryGateway; every pack is sealed under LICK and anchored on KoreChain before the module returns.

### 4.8 UCCAnchorClient

**Role.** KoreChain anchor client.

Submits the canonical operation envelope to KoreChain under the module's deploy identity, captures the anchor block identifier and the network confirmation and writes the anchor back into the operation record; fail-closed on any anchor failure.

### 4.9 UCCSentinelBridge

**Role.** Sentinel incident bridge.

Mirrors structured incidents — quorum-seal failures, evidence gaps, posture degradations, anchor-latency breaches — into Sentinel under the `ucc` persona with the full evidence envelope attached for triage.

### 4.10 UCCOmniViewBinder

**Role.** OmniView surface binder.

Publishes module posture, operation counters and per-corridor utilisation to OmniView via the KorePulse signal bus; every badge rendered by OmniView for UCC is sourced from this binder, not from ad-hoc queries against the module.

### 4.99 Operational Flow

The canonical operational flow of UCC is:

**Intake → Perfect → Maintain → Terminate → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

UCC exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical UCC admit (gRPC)

```proto
SubmitFiling(FilingRequest) returns (FilingReceipt);

message Request {
  string filing_id = 1;
  string jurisdiction = 2;   // US-DE | US-NY | CA-ON | AU-NSW | UK-EW | ZA
  FilingKind kind = 3;   // UCC1 | UCC3_CONTINUATION | UCC3_AMENDMENT | UCC3_TERMINATION | UCC5
  string debtor_kid = 4;
  string secured_party_kid = 5;
  Collateral collateral = 6;   // structured collateral description
  bytes deed_envelope = 7;   // KoreID-signed deed
}

message Receipt {
  string filing_id = 1;
  string perfection_time = 2;   // immutable
  string anchor_block = 3;
  google.protobuf.Timestamp admitted_at = 4;
}
```

### 5.2 UCC operation submission (JSON)

```json
POST /v1/ucc/continuation
Authorization: Bearer <koreid-caller-token>

{
  "filing_id": "ucc-us-de-2026q2-a0f31c8b",
  "jurisdiction": "US-DE",
  "secured_party_kid": "kid:us_de_sp_a",
  "continuation_window_open": "2025-11-15",
  "continuation_window_close": "2026-05-15",
  "deed_hash": "0x7b2c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c"
}
```

### 5.3 UCC evidence replay (CLI)

```bash
ucc search \
    --debtor-kid kid:us_de_debtor_a \
    --jurisdiction US-DE \
    --include-deed \
    --report /var/evidence/ucc/search.json
```

## 6. Security & Compliance

Security in UCC is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on a Uniform Commercial Code filing registry admit | Every caller is KoreID-bound at the gRPC boundary; UCCPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set. |
| Tampering | Altered envelope in flight between the caller and UCC | Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope. |
| Repudiation | Caller denies a Uniform Commercial Code filing registry operation they admitted | Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of sovereign Uniform Commercial Code filing registry evidence | Evidence packs are lens-scoped and sealed under LICK with retention-class-bound key material; cross-lens reads are refused by KoreVault scope and every access is logged. |
| Denial of Service | Flood of Uniform Commercial Code filing registry admit requests | Admission is KEDA-scaled on request depth; UAL-gated rate limits hold per-caller per-minute ceilings; overflow is shed with a structured rate-limit refusal envelope. |
| Elevation of Privilege | Attempt to dispatch a Uniform Commercial Code filing registry operation outside the caller's sanctioned scope | UCCPolicyGate consults UAL with the full policy chain; any scope over-reach is refused and mirrored to Sentinel as an elevation-attempt incident. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every Uniform Commercial Code filing registry operation pack
- KoreID-bound signer envelopes on caller admission and on quorum-sealed escalation paths
- SHA-256 canonical-form hash on every admitted envelope anchored on KoreChain
- TLS 1.3 with mutual authentication on every external surface exposed by `UCC.Module`
- KoreVault-backed key custody with quarterly rotation for every signing-key class used by the module

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| US UCC Article 9 (all state enactments) | Operational-risk envelope |
| POPIA / GDPR Art. 5 | Lawfulness, fairness and minimisation of processing |
| Canada PPSA (provincial) | Sectoral discipline |
| CPMI-IOSCO PFMI Principle 17 | Operational risk of a financial market infrastructure |
| Australia PPSA 2009 | Access control and communications security |
| ISO 27001 A.9 / A.13 | Access control and communications security |

### 6.4 Fail-Closed Posture

UCC is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

UCC is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Perfection p95 | ≤ 3 s | intake → perfected state |
| Continuation-window compliance | 100% | continuations inside statutory window |
| Termination integrity | 100% | terminations cleanly unwind perfection |
| Filing-evidence hit-rate | 100% | every filing event evidenced |
| Anchor latency p99 | ≤ 7 s | complete → anchored on KoreChain |
| Refusal-evidence hit-rate | 100% | every refusal carries a structured envelope |

### 7.2 Runbook Triggers

- **Quorum-seal failure.** A Uniform Commercial Code filing registry envelope that requires quorum sealing fails to collect a complete signer set inside the quorum window; the envelope is held open, the missing signers are paged, the `ucc.quorum.stall` signal is emitted, and the envelope is either resumed when quorum completes or refused and anchored as a denial record on window close.
- **Evidence-envelope gap.** A Uniform Commercial Code filing registry admit request arrives without the full evidence pack required by the classifier; the request is refused closed with a structured `ucc.evidence.gap` refusal envelope, the caller is notified and Sentinel is paged if the gap pattern recurs.
- **Anchor-latency breach.** Anchor latency crosses the p99 SLO; KorePulse fires the `ucc.anchor.latency` alert, the anchor client's retry envelope is widened under governance review, and any in-flight operation that fails to anchor inside the extended window is rolled back under the module's anchor-rollback workflow.
- **Corridor-posture degradation.** A corridor carried by the module is posture-degraded by KorePulse; admission of new operations on the corridor is frozen, existing operations complete or are refused, and the module emits a posture-degraded badge to OmniView until the corridor returns to nominal.
- **UAL elevation attempt.** UAL returns a deny on an elevation path; the attempt is anchored as a denial record, Sentinel is paged under the `ucc` persona with the full policy chain attached, and the caller is notified through the standard refusal path.

### 7.3 Observability Surface

- KorePulse signals: `ucc.filing.admitted`, `ucc.filing.perfected`, `ucc.continuation.filed`, `ucc.amendment.filed`, `ucc.termination.filed`, `ucc.correction.filed`.
- Metrics: `perfection_latency_ms`, `continuation_window_compliance_pct`, `termination_integrity_pct`, `filing_evidence_hit_rate`, `correction_count`.
- Traces: admit → classify → dispatch → settle → anchor across `UCC.Module`.
- Dashboards: UCC Funnel, UCC Corridor Posture, UCC Anchor Health, UCC Refusal Patterns.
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

The production footprint of UCC is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — ucc namespace |
| Namespace | ucc-prod |
| Runtime | .NET 10 (`UCC.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/ucc:v1.0.0-g1f76ce66e7d0 |
| Replica topology | 4 intake / 4 perfect / 2 continuation / 2 amendment / 2 termination / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; encrypted PV for deed retention |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

UCC holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Debtor + secured-party identity |
| KoreVault | Deed-signature custody |
| UAL | Secured-party scope policy |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| UFG | Filing-orchestration consumer |
| RegulatoryGateway | Regulator disclosure consumer |
| KoreAudit | Retention consumer |
| LICK | Deed envelope sealing |
| KoreAudit | Evidence-pack retention |
| KoreChain | Operation anchoring |
| OmniView | UCC lifecycle badges |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of UCC. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Jurisdiction-Scoped Filings | A standing sovereign commitment of UCC — filings scoped per us state / federal district / international equivalent. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Perfection Discipline | A standing sovereign commitment of UCC — perfection timing immutable once admitted. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Continuation Windows | A standing sovereign commitment of UCC — continuation statements strictly inside statutory windows. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Termination Integrity | A standing sovereign commitment of UCC — termination unwinds perfection cleanly with anchored receipt. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchored Filing Record | A standing sovereign commitment of UCC — every filing event anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deed-Bound Evidence | A standing sovereign commitment of UCC — every filing carries a ucc deed envelope bound to the debtor koreid. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Intake | A declared step in the canonical operational flow of UCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Perfect | A declared step in the canonical operational flow of UCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Maintain | A declared step in the canonical operational flow of UCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Terminate | A declared step in the canonical operational flow of UCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of UCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within UCC. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ual | A versioned, signed, policy-bound interface with ual. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ufg | A versioned, signed, policy-bound interface with ufg. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by UCC falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in UCC is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

UCC is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

UCC operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by UCC produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'ucc' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by UCC in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on a Uniform Commercial Code filing registry admit

**Adversary intent.** An actor attempts the following against UCC: fabricated caller identity on a uniform commercial code filing registry admit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is KoreID-bound at the gRPC boundary; UCCPolicyGate refuses admission when the signer envelope cannot be resolved to a current KoreID signer set.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ucc.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered envelope in flight between the caller and UCC

**Adversary intent.** An actor attempts the following against UCC: altered envelope in flight between the caller and ucc. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries a SHA-256 canonical-form hash and a LICK HMAC-SHA256 seal under rotation; mismatch at admission voids the request and emits a structured refusal envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ucc.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Caller denies a Uniform Commercial Code filing registry operation they admitted

**Adversary intent.** An actor attempts the following against UCC: caller denies a uniform commercial code filing registry operation they admitted. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every operation carries a UETR, an evidence envelope, an anchored receipt on KoreChain and the caller's KoreID-bound signature; repudiation would require producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.ucc.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing UCC from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in UCC. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to UCC over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Intake.**

UCC performs the `intake` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Perfect.**

UCC performs the `perfect` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Maintain.**

UCC performs the `maintain` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Terminate.**

UCC performs the `terminate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

UCC performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for UCC are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-UCC-01 | Retroactive-perfection attempt | Catastrophic | Perfection-timing immutability + correction via UCC-5 only; residual Low. |
| RR-UCC-02 | Continuation outside statutory window | High | Window gate + refusal + KorePulse warning cadence; residual Low. |
| RR-UCC-03 | Unauthorised termination | Catastrophic | Secured-party signature verification + anchored denial; residual Low. |
| RR-UCC-04 | Signature-mismatch on deed | High | KoreID-bound signature verification + fail-closed; residual Low. |
| RR-UCC-05 | Jurisdiction-scope misrouting | Medium | Canonical jurisdiction table + quorum-signed scope map; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Perfection p95 | ≤ 3 s | intake → perfected state |
| Continuation-window compliance | 100% | continuations inside statutory window |
| Termination integrity | 100% | terminations cleanly unwind perfection |
| Filing-evidence hit-rate | 100% | every filing event evidenced |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- US UCC Article 9 (all state enactments)
- Canada PPSA (provincial)
- Australia PPSA 2009
- UK Companies Act 2006 Part 25
- SARB-adjacent NCR filing surface
- CPMI-IOSCO PFMI Principle 17 — Operational risk of a financial market infrastructure
- SOC 2 Type II — Operational controls
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- KoreNet internal: `UCC.Module/Services/*` (UCCService, UCCGrpcService, UCCFilingSearchService)
- KoreNet internal: UCC sovereign operating doctrine (Kore Society Sovereign DAO Cooperative)
- KoreNet internal: `KoreChain.Module` — sovereign anchor ledger

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-092.*
