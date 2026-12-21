# KoreNation — Sovereign jurisdiction policy and rail entitlement

**Publication.** KN-WP-019 · Core Platform · Sovereign Authority
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreNation — sovereign hero plate](assets/heroes/korenation.png)

> *Sovereign jurisdiction policy and rail entitlement.*

## 1. Abstract

KoreNation is the sovereign jurisdiction policy and rail entitlement
engine of the Kore Nation. It is the module that decides, on an
instruction-by-instruction basis, whether a given transaction is
permissible under the applicable regulatory regime, which rails it
may lawfully traverse, which counterparties it may lawfully involve,
and which reporting obligations it triggers. It is the constitutional
layer of the platform — the module whose policy decisions supersede
every optimisation, every AI advisory, every operator preference.

Doctrinally KoreNation is the *constitutional authority*. Every
jurisdiction has a declared sovereign policy encoding — permitted
rails (SWIFT, RTGS, ACH, SEPA, CBDC bridges, KoreSettlement S2S IBAN),
permitted counterparty classes (banks, brokers, sovereigns,
institutions, sanctioned entities), permitted asset classes (fiat,
crypto, tokenised, CBDC), permitted operations (issue, transfer,
escrow, extract, lend, hedge), and the regulatory reporting schema
(OECD CRS, FATCA, EU DAC6, local tax, local sanctions, local AML
escalation). Every transaction traversing the platform is evaluated
against the policy of every jurisdiction it touches.

KoreNation runs the *continuous sanctions ingest*. The OFAC Specially
Designated Nationals list, the EU consolidated sanctions list, the UN
Security Council consolidated list, the UK HMT list, and the local
per-jurisdiction sanctions lists are ingested continuously (at least
every 60 minutes) and propagated across the platform through KorePulse.
A sanctioned counterparty appearing on any list is immediately
propagated into GBCC's sanctions perimeter, KoreNet.API's entitlement
layer, Sentinel's KRPT tripwires, and KoreVault's encumbrance
controls.

Finally, KoreNation is the *S2S IBAN registrar*. The Sovereign-to-
Sovereign IBAN rail — the inter-state settlement rail operated by
the Kore Nation for allied sovereign states — is registered and
governed here. Each S2S IBAN is bound to a sovereign authority
(KoreNation), a signer quorum (LICK), a corridor envelope (KoreNation
jurisdiction policy), and a rail operator (KoreSettlement). The S2S
IBAN registry is the canonical record of which sovereign states have
signed the bilateral operating agreement with the Kore Nation and
what their corridor envelope allows.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreNation inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *The Kore Nation is not a brand. It is a sovereign operator quorum with a constitutional mandate and an anchored ledger.*

---

## 2. Sovereign Pillars

KoreNation carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Jurisdiction Policy | Per-country rail matrix |
| Rail Entitlement | Who may transact where |
| Regulatory Gateway | Licence · permit · consent |
| Sanctions Fabric | Continuous list ingest |
| Tax & Reporting | Per-jurisdiction schemas |
| Sovereign Ledger | Authority-grade record |

## 3. Scope & Positioning

**KoreNation is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Jurisdiction Policy, Rail Entitlement, Regulatory Gateway, Sanctions Fabric, Tax & Reporting, Sovereign Ledger |
| Primary flow | Declare → Licence → Entitle → Enforce → Report |
| Upstream dependencies (authoritative sources) | QU.E.S.T., LICK, KoreChain |
| Downstream consumers (authoritative sinks) | KoreNet.API, KoreOrchestrator, GBCC, KoreSettlement, KoreBridge, KoreCard |
| Regulatory classification | FATF Recommendations 1-40, OECD CRS, FATCA |

**KoreNation is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreNation is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 JurisdictionRegistry

**Role.** Per-country sovereign policy encoding.

For every declared jurisdiction: permitted rails, permitted counterparty classes, permitted asset classes, permitted operations, reporting schema, local sanctions list, local AML escalation path. Signed and versioned.

### 4.2 PolicyEvaluator

**Role.** Per-instruction jurisdictional policy evaluation.

Every instruction is evaluated against every jurisdiction it touches. A non-permitted combination halts the instruction at the gateway; a permitted combination produces a signed jurisdictional decision that is stamped onto the envelope.

### 4.3 SanctionsIngester

**Role.** Continuous ingest of OFAC / EU / UN / UK / local lists.

Ingests the authoritative feeds at least every 60 minutes, normalises to the canonical sanctions schema, and publishes deltas through KorePulse for downstream propagation.

### 4.4 ReportingSchemaManager

**Role.** Per-jurisdiction regulatory reporting schemas.

OECD CRS, FATCA, EU DAC6, local tax, local sanctions reporting, local AML escalation reports. Maintained as signed schema versions with backward-compatible migration rules.

### 4.5 S2SIbanRegistrar

**Role.** Sovereign-to-Sovereign IBAN rail registry.

Registry of allied sovereign states that have signed the bilateral operating agreement. Each entry binds the sovereign authority, the signer quorum, the corridor envelope, and the rail operator.

### 4.6 BilateralMlatRegistry

**Role.** Mutual Legal Assistance Treaty registry per corridor.

Encoding of the bilateral MLATs governing legal-hold, data-request, and asset-freezing cooperation between the Kore Nation and each counterparty jurisdiction.

### 4.7 SovereignReportingPackGenerator

**Role.** Daily regulatory reporting pack producer.

Produces the daily per-jurisdiction reporting pack: sanctions activity, regulator-relevant transactions, AML escalations, legal-hold status. Signed by the sovereign operator quorum and committed to KoreChain.

### 4.99 Operational Flow

The canonical operational flow of KoreNation is:

**Declare → Licence → Entitle → Enforce → Report**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreNation exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Jurisdictional policy entry

```json
{
  "jurisdiction": "ZA",
  "permitted_rails": ["rtgs-safsys", "swift-mx", "swift-mt", "ach-zappp"],
  "permitted_counterparty_classes": ["allied-sovereign", "tier-1-bank", "tier-2-bank"],
  "permitted_asset_classes": ["fiat", "stablecoin", "cbdc"],
  "reporting_schema_refs": ["sarb-cem", "fic-fatf"],
  "sanctions_feed_refs": ["ofac", "eu", "un", "uk", "za-fic"],
  "signed_by": "sovereign-operator-quorum-2026-03",
  "signature": "MEUCIQC..."
}
```

### 5.2 Per-regulator reporting pack (excerpt)

```json
{
  "pack_id": "korenation-pack-ZA-2026-04-19",
  "regulator": "SARB",
  "period": { "start": "2026-04-19", "end": "2026-04-19" },
  "sections": [
    "sanctions_activity", "regulatory_relevant_transactions",
    "aml_escalations", "legal_hold_status"
  ],
  "total_transactions_reported": 18422,
  "signed_by": "sovereign-operator-quorum-2026-03",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreNation is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Policy-engine rule mutation outside governance | Rules are signed and versioned; mutations outside the ceremony are rejected and logged as sovereign breaches. |
| Repudiation | Sovereign operator denies having signed a jurisdiction | Jurisdiction entries are signed envelopes; KoreChain-anchored. |
| Information Disclosure | Regulatory reporting pack leakage | Packs are persona-scoped to the destination regulator; encryption at rest with per-regulator keys. |
| Denial of Service | Sanctions-ingest feed outage | Multi-feed redundancy; fail-closed behaviour on sustained gap; Sentinel CRIT on prolonged gap. |
| Elevation of Privilege | Unauthorised S2S IBAN registration | S2S IBAN requires bilateral operating agreement + signed attestation; bypass architecturally impossible. |
| Jurisdictional Drift | Policy version divergence across instances | Policy is canonicalised and hash-anchored; divergence triggers a KoreNation CRIT event. |

### 6.2 Cryptographic Primitives

- Sovereign-quorum-signed jurisdictional policy
- Signed sanctions-ingest feed outputs
- Per-regulator encrypted reporting packs
- S2S IBAN bilateral-agreement attestations
- KoreChain-anchored policy versions

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendations 1-40 | Sovereign regulatory framework |
| OECD CRS | Tax transparency reporting |
| FATCA | US tax information reporting |
| EU DAC6 / DAC7 / DAC8 | Cross-border reporting obligations |
| UN Security Council Resolutions | Mandatory sanctions alignment |

### 6.4 Fail-Closed Posture

KoreNation is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreNation is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Jurisdiction policy eval p95 | ≤ 20 ms | per instruction |
| Sanctions feed refresh | ≤ 60 min | per authoritative source |
| Reporting pack cadence | Daily / per-regulator | per jurisdiction |
| S2S IBAN establish SLA | Variable by bilateral treaty | per corridor |
| Policy update cadence | Quorum ceremony | per version |

### 7.2 Runbook Triggers

- **Sanctions feed gap.** Fail closed per corridor, engage sovereign supervisor, open Sentinel CRIT-1.
- **Policy eval latency breach.** Engage policy supervisor, scale evaluator, open KorePulse P2.
- **Reporting pack gap.** Engage compliance supervisor, regenerate from signed sources, commit late pack with attestation.
- **S2S IBAN channel breach.** Halt corridor, engage Governor + allied-sovereign operator, preserve evidence, open Sentinel CRIT-1.

### 7.3 Observability Surface

- Prometheus scrape (policy_eval_latency, sanctions_refresh_gap, reporting_pack_gen_success, s2s_iban_channel_health).
- OTLP spans on every policy evaluation.
- Grafana dashboard `korenation/policy` + `korenation/sanctions`.
- Per-regulator pack delivery tracking.
- S2S IBAN channel health feed.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Policy evaluation | Signed decision envelope |
| Sanctions ingest | Signed feed output |
| Reporting pack | Signed per-regulator pack |
| S2S IBAN registration | Bilateral-quorum-signed envelope |
| Policy version | Sovereign-quorum-signed policy envelope |

## 8. Deployment Footprint

The production footprint of KoreNation is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korenation namespace |
| Namespace | korenation-prod |
| Runtime | .NET 10 + Fabric.Data |
| Container image | kmsacr.azurecr.io/korenation:v1.0.0-g00cd2b0be9fa |
| Replica topology | 4 policy / 2 sanctions-ingest / 2 reporting |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreNation holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| QU.E.S.T. | Sovereign operator quorum |
| LICK | Policy envelope signing |
| KoreChain | Policy version anchoring |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreNet.API | Policy decisions |
| KoreOrchestrator | Policy decisions |
| GBCC | Corridor policy |
| KoreSettlement | Corridor policy |
| KoreBridge | Corridor policy |
| KoreCard | Scheme policy |
| KoreMesh | Routing policy |
| Sentinel | Sanctions feed |
| KoreID | Persona jurisdiction overlay |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreNation. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Jurisdiction Policy | A standing sovereign commitment of KoreNation — per-country rail matrix. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Rail Entitlement | A standing sovereign commitment of KoreNation — who may transact where. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulatory Gateway | A standing sovereign commitment of KoreNation — licence · permit · consent. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sanctions Fabric | A standing sovereign commitment of KoreNation — continuous list ingest. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tax & Reporting | A standing sovereign commitment of KoreNation — per-jurisdiction schemas. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Ledger | A standing sovereign commitment of KoreNation — authority-grade record. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Declare | A declared step in the canonical operational flow of KoreNation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Licence | A declared step in the canonical operational flow of KoreNation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Entitle | A declared step in the canonical operational flow of KoreNation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Enforce | A declared step in the canonical operational flow of KoreNation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Report | A declared step in the canonical operational flow of KoreNation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreNation. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreID | A versioned, signed, policy-bound interface with KoreID. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to GBCC | A versioned, signed, policy-bound interface with GBCC. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreNation falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreNation is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreNation is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreNation operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreNation produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korenation' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreNation in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Policy-engine rule mutation outside governance

**Adversary intent.** An actor attempts the following against KoreNation: policy-engine rule mutation outside governance. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Rules are signed and versioned; mutations outside the ceremony are rejected and logged as sovereign breaches.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenation.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Sovereign operator denies having signed a jurisdiction

**Adversary intent.** An actor attempts the following against KoreNation: sovereign operator denies having signed a jurisdiction. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Jurisdiction entries are signed envelopes; KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenation.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Regulatory reporting pack leakage

**Adversary intent.** An actor attempts the following against KoreNation: regulatory reporting pack leakage. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Packs are persona-scoped to the destination regulator; encryption at rest with per-regulator keys.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenation.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreNation from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreNation. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreNation over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Declare.**

KoreNation performs the `declare` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Licence.**

KoreNation performs the `licence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Entitle.**

KoreNation performs the `entitle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Enforce.**

KoreNation performs the `enforce` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Report.**

KoreNation performs the `report` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreNation are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-NAT-01 | Sanctions feed outage | Catastrophic | Multi-feed redundancy + fail-closed; residual Low. |
| RR-NAT-02 | Policy mutation outside governance | High | Signed envelope + KoreChain anchor; residual Low. |
| RR-NAT-03 | Reporting pack gap | High | Regeneration + signed sources + late-pack attestation; residual Low. |
| RR-NAT-04 | S2S IBAN channel breach | Catastrophic | PQC hybrid + KoreMesh + Sentinel CRIT-1; residual Low. |
| RR-NAT-05 | Jurisdictional drift | High | Canonical hash + KoreChain anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Scope | Multi-jurisdiction | sovereign coverage |
| Enforcement | Continuous | sanctions + entitlement |
| Reporting | Per-country | tax · regulator |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 1–40
- OECD Common Reporting Standard (CRS)
- FATCA (US IRC Chapter 4)
- EU DAC6 / DAC7 / DAC8
- UN Security Council sanctions resolutions
- KoreNet internal: `KoreNation.Module/JurisdictionRegistry/*`, `PolicyEvaluator/*`, `SanctionsIngester/*`, `S2SIbanRegistrar/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-019.*
