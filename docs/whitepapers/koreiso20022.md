# KoreISO20022 — Canonical ISO 20022 rendering, validation and MT/MX equivalence

**Publication.** KN-WP-035 · Core Platform · Wire Format Core
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreISO20022 is the canonical wire-format core of the Kore Nation for
ISO 20022 messaging. It owns the CBPR+ migration discipline across
customer, interbank and reporting message families, the bidirectional
MT ⇄ MX equivalence attestation pipeline, and the schema-and-business-
rule validation gate through which every outbound message must pass
before any transport module (KoreSwiftNet, GBCC, KoreBridge) is
permitted to dispatch it. The module is the only authority in the
platform empowered to declare that a given CBPR+ envelope and its
legacy MT equivalent represent the same financial instruction.

Doctrinally the module is *schema-strict on ingress, schema-strict on
egress*. There is no leniency mode, no graceful-downgrade path that
weakens validation to achieve dispatch. A message that fails schema or
business-rule validation is rejected back to its origin saga through
KoreOrchestrator with a structured diagnostic; it is never transmitted
with warnings. The CBPR+ canonical representation KoreISO20022 emits
is the one the rest of the platform is expected to reason about;
KoreSwiftNet translates outward from that canon, KoreBridge translates
outward from that canon, and KoreSettlement draws its finality evidence
from that canon.

KoreISO20022 is paired with KoreSwiftNet (SWIFT attachment),
KoreBridge (bridge-native rail adapters), KoreSettlement (finality
declaration), Sentinel (business-rule anomaly surveillance) and
KoreChain (equivalence attestation anchoring). The module's
availability is a precondition of every outbound ISO 20022 dispatch:
when KoreISO20022 is unavailable, KoreOrchestrator holds the saga at
the validation gate rather than dispatching unvalidated traffic.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreISO20022 inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreISO20022 operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreISO20022 carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| CBPR+ Canon | pacs / pain / camt shapes as authoritative |
| MT/MX Equivalence | Lossless round-trip attestation |
| Schema Validation | Strict pre-dispatch validator |
| Business Rule Engine | Purpose code · LEI · regulatory annex |
| UETR Binding | Every message carries a sovereign UETR |
| Evidence Renderer | Machine- and human-readable packs |

## 3. Scope & Positioning

**KoreISO20022 is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | CBPR+ Canon, MT/MX Equivalence, Schema Validation, Business Rule Engine, UETR Binding, Evidence Renderer |
| Primary flow | Compose → Validate → Render → Sign → Dispatch |
| Upstream dependencies (authoritative sources) | KoreOrchestrator, KoreNation, KoreID, LICK |
| Downstream consumers (authoritative sinks) | KoreSwiftNet, KoreBridge, KoreSettlement, Sentinel, KoreAudit, KoreChain |
| Regulatory classification | ISO 20022 CBPR+, FATF Rec. 16, SWIFT CBPR+ migration plan |

**KoreISO20022 is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreISO20022 is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CanonicalSchemaStore

**Role.** Authoritative ISO 20022 schema repository.

Holds the platform's canonical ISO 20022 schema set — pacs, pain, camt, admi — at the CBPR+ migration revision. Every outbound message is validated against this store; no other store is authoritative.

### 4.2 MessageComposer

**Role.** CBPR+-canonical message builder.

Composes outbound ISO 20022 messages from the platform's canonical saga state, applying purpose codes, LEI and regulatory annexes per corridor policy. Emits fully signed envelopes for transport modules to dispatch.

### 4.3 SchemaValidator

**Role.** Strict schema gate.

Validates every outbound message against its schema and business-rule set before any transport module is permitted to dispatch. No leniency mode, no graceful-downgrade path.

### 4.4 BusinessRuleEngine

**Role.** Purpose-code · LEI · annex engine.

Applies the regulatory business rules that schema alone does not enforce: purpose-code appropriateness for corridor and counterparty, LEI resolution, regulator annex completeness. Violations are surfaced as structured diagnostics.

### 4.5 MxMtEquivalenceAttestor

**Role.** MT ⇄ MX round-trip attestation.

Attests bidirectional lossless translation between MT and MX for every corridor that requires both formats. The attestation is the only authority by which the platform is permitted to fall back from MX to MT.

### 4.6 UetrBinder

**Role.** Canonical UETR attachment.

Ensures every outbound message carries a canonical UETR and every inbound message has its UETR captured before hand-off. The binder is the UETR source of truth for SWIFT-side traffic.

### 4.7 EvidenceRenderer

**Role.** Machine + human evidence pack composer.

For every message produces a machine-readable canonical envelope and a human-readable PDF companion. Used by regulator handover packs and counterparty statements.

### 4.8 LegacyFormatBridge

**Role.** Hold-and-translate bridge for non-CBPR+ corridors.

Manages corridors still on legacy MT or older MX revisions with a hold-and-translate discipline: no traffic leaves the platform without a canonical CBPR+ representation alongside.

### 4.99 Operational Flow

The canonical operational flow of KoreISO20022 is:

**Compose → Validate → Render → Sign → Dispatch**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreISO20022 exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Schema validation (internal)

```proto
rpc Validate(MessageEnvelope) returns (ValidationReceipt);

message ValidationReceipt {
  bool   accepted = 1;
  string schema_id = 2;               // e.g. "pacs.008.001.10"
  repeated BusinessRuleOutcome rules = 3;
  string canonical_hash = 4;          // SHA-256 of canonical body
  string validation_id = 5;
}

message BusinessRuleOutcome {
  string rule_id = 1;
  string verdict = 2;                  // "PASS" | "FAIL" | "N/A"
  string reason = 3;
}
```

### 5.2 MT/MX equivalence attestation (JSON)

```json
{
  "attestation_id": "att_01HQY7H8...",
  "mt_message_id": "MT103-01HQY7H7...",
  "mx_message_id": "PACS008-01HQY7H7...",
  "round_trip_verified": true,
  "fields_compared": 42,
  "anchor_id": "kcn_0x8c31...22",
  "signers": ["kid:iso_a", "kid:iso_b"]
}
```

### 5.3 Evidence pack rendering (CLI)

```bash
koreiso20022 render-pack \
    --uetr 97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11 \
    --format both \
    --output /var/evidence/iso20022/97ddef1a.pack \
    --signer-manifest /etc/koreid/signers.yaml
```

## 6. Security & Compliance

Security in KoreISO20022 is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Schema mutation outside governance | CanonicalSchemaStore changes require governance-quorum LICK envelope + KoreChain anchor; tests replay prior messages against new schema before activation. |
| Elevation of Privilege | Dispatch without validation | SchemaValidator is architecturally required; dispatch modules reject messages not carrying a validation attestation. |
| Tampering | Business-rule regression | BusinessRuleEngine versioned with signed release manifests; prior-version replay protects against silent regressions. |
| Repudiation | Denial of equivalence attestation | MxMtEquivalenceAttestor produces LICK-signed, KoreChain-anchored attestations; no downstream fallback is possible without one. |
| Information Disclosure | PII in human-readable evidence pack | EvidenceRenderer redacts PII per corridor policy; full unredacted pack available only to entitlement-cleared auditors. |
| Denial of Service | Validation saturation | Per-corridor queue + priority by materiality + fail-closed rather than fail-open on saturation. |

### 6.2 Cryptographic Primitives

- SHA-256 hashing on canonical message envelopes
- HMAC-SHA256 LICK envelopes on equivalence attestations
- X.509 signer certificates from KoreID PKI
- BLS threshold signatures on schema-release manifests

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 CBPR+ | pacs / pain / camt canonical shapes |
| FATF Rec. 16 | Wire transfer accompanying information |
| SWIFT CBPR+ migration plan | 2025–2026 compatibility discipline |
| ISO 20022 Message Definition Report v2 | Schema authority |

### 6.4 Fail-Closed Posture

KoreISO20022 is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreISO20022 is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Schema validation p99 | ≤ 60 ms | per message |
| Business-rule evaluation p99 | ≤ 40 ms | per message |
| Equivalence attestation p99 | ≤ 200 ms | per MT/MX pair |
| Render latency p95 | ≤ 80 ms | per evidence pack |
| Availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Schema release.** Governance quorum + regression replay + anchor activation; old schema retained for replay fidelity.
- **Validation spike.** Diagnose upstream saga producing malformed messages; fail-closed rather than fail-open.
- **Equivalence attestor disagreement.** Halt fallback; hold traffic at MX; escalate to KoreISO20022 operations.
- **Business-rule regression report.** Version manifest with LICK signature + KoreChain anchor; activate only after regression suite passes.
- **Render-pipeline outage.** Fail-closed on evidence pack emission; downstream consumers hold until restored.

### 7.3 Observability Surface

- KorePulse signals: `iso20022.message.validated`, `iso20022.message.rejected`, `iso20022.equivalence.attested`.
- Metrics: `validation_latency_ms`, `business_rule_latency_ms`, `attestation_latency_ms`, `render_latency_ms`.
- Per-message UETR + schema + decision in structured logs.
- Traces: compose → validate → business-rule → render.
- Dashboards: Validation Health, Schema Activity, Equivalence Posture.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-message validation attestation | LICK envelope + canonical hash |
| Per-message equivalence attestation | Where applicable, KoreChain-anchored |
| Per-release schema manifest | Governance-quorum signed + anchored |
| Regulator handover packs | Drawn from message store on request |

## 8. Deployment Footprint

The production footprint of KoreISO20022 is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreiso20022 namespace |
| Namespace | koreiso20022-prod |
| Runtime | .NET 10 + CBPR+ schema store + business-rule engine |
| Container image | kmsacr.azurecr.io/koreiso20022:v1.0.0-gfca9ca4eea76 |
| Replica topology | 8 validator / 4 composer / 4 attestor / 4 renderer |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HPA on validation throughput |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreISO20022 holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Saga state for composition |
| KoreNation | Corridor regulatory annex policy |
| KoreID | Signer entitlement for schema release |
| LICK | LICK envelope on attestations |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreSwiftNet | CBPR+ canonical outbound |
| KoreBridge | Bridge-adapter message shapes |
| KoreSettlement | Finality-evidence composition |
| Sentinel | Business-rule anomaly signals |
| KoreAudit | Per-message evidence envelope |
| KoreChain | Equivalence-attestation anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreISO20022. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| CBPR+ Canon | A standing sovereign commitment of KoreISO20022 — pacs / pain / camt shapes as authoritative. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| MT/MX Equivalence | A standing sovereign commitment of KoreISO20022 — lossless round-trip attestation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Schema Validation | A standing sovereign commitment of KoreISO20022 — strict pre-dispatch validator. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Business Rule Engine | A standing sovereign commitment of KoreISO20022 — purpose code · lei · regulatory annex. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Binding | A standing sovereign commitment of KoreISO20022 — every message carries a sovereign uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Renderer | A standing sovereign commitment of KoreISO20022 — machine- and human-readable packs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Compose | A declared step in the canonical operational flow of KoreISO20022. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Validate | A declared step in the canonical operational flow of KoreISO20022. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Render | A declared step in the canonical operational flow of KoreISO20022. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign | A declared step in the canonical operational flow of KoreISO20022. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreISO20022. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreISO20022. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreswiftnet | A versioned, signed, policy-bound interface with koreswiftnet. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koresettlement | A versioned, signed, policy-bound interface with koresettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to gbcc | A versioned, signed, policy-bound interface with gbcc. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korebridge | A versioned, signed, policy-bound interface with korebridge. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreISO20022 falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreISO20022 is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreISO20022 is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreISO20022 operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreISO20022 produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreiso20022' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreISO20022 in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Schema mutation outside governance

**Adversary intent.** An actor attempts the following against KoreISO20022: schema mutation outside governance. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** CanonicalSchemaStore changes require governance-quorum LICK envelope + KoreChain anchor; tests replay prior messages against new schema before activation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreiso20022.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Elevation of Privilege: Dispatch without validation

**Adversary intent.** An actor attempts the following against KoreISO20022: dispatch without validation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** SchemaValidator is architecturally required; dispatch modules reject messages not carrying a validation attestation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreiso20022.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Tampering: Business-rule regression

**Adversary intent.** An actor attempts the following against KoreISO20022: business-rule regression. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** BusinessRuleEngine versioned with signed release manifests; prior-version replay protects against silent regressions.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreiso20022.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreISO20022 from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreISO20022. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreISO20022 over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Compose.**

KoreISO20022 performs the `compose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Validate.**

KoreISO20022 performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Render.**

KoreISO20022 performs the `render` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Sign.**

KoreISO20022 performs the `sign` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Dispatch.**

KoreISO20022 performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreISO20022 are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ISO-01 | Dispatch without validation | Catastrophic | SchemaValidator architectural; dispatch modules verify attestation; residual Low. |
| RR-ISO-02 | Silent MT/MX fallback | High | Attestor gate; fallback refused without attestation; residual Low. |
| RR-ISO-03 | Schema regression | High | Regression replay pre-activation; signed release manifests; residual Low. |
| RR-ISO-04 | Business-rule misclassification | Medium | Governance-signed rule manifests + operator review; residual Low. |
| RR-ISO-05 | Evidence-pack PII leakage | Medium | Redaction policy + entitlement-gated full-pack release; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Schema pass-rate | 100% | pre-dispatch |
| MT/MX fidelity | 100% | equivalence attestation |
| Render latency p95 | ≤ 80 ms | per message |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 Message Definition Report v2
- ISO 20022 CBPR+ migration plan (2025–2026)
- SWIFT MT / MX equivalence guidance
- FATF Recommendation 16 — Wire transfer accompanying information
- IETF RFC 9562 — UUID v4 / UETR discipline
- KoreNet internal: `KoreISO20022.Module/*` (composer, validator, rule engine, attestor, renderer)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-035.*
