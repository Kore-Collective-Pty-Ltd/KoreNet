# KoreCard — Institutional card issuance and processing under PCI-DSS

**Publication.** KN-WP-012 · Adjacent · Card Rails
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreCard — sovereign hero plate](assets/heroes/korecard.png)

> *Institutional card issuance and processing under PCI-DSS.*

## 1. Abstract

KoreCard is the sovereign card issuance and processing rail of the Kore
Nation. It operates the issuance pipeline for virtual, physical, and
metal-tier (KoreOne Black) payment cards, runs the authorisation,
clearing and settlement flows with the scheme networks (Visa, Mastercard,
American Express, domestic schemes), and maintains the PCI-DSS Level 1
compliant cardholder-data environment that stores every primary account
number under DUKPT tokenisation with keys held in the Azure Dedicated
HSM referenced by LICK.

Doctrinally KoreCard is *scheme-aligned but sovereign-anchored*. The
scheme-facing surface — authorisation request/response (ISO 8583),
clearing files (IPM, TCR, ECCF), settlement reports, chargeback and
dispute flows — is compliant with the scheme's published specifications
to the letter. On the internal surface, every authorisation creates a
KoreVault encumbrance, every clearing batch creates a Sentinel evidence
dossier, every settlement report produces a double-anchored KoreChain
record, and every dispute opens a KoreOrchestrator saga with
compensating-action discipline.

KoreCard's compliance posture rests on PCI-DSS Level 1, EMV Integrated
Circuit Card Specifications v4.4, 3-D Secure 2.x for cardholder
authentication, PSD2 Strong Customer Authentication for European
corridors, and the network-specific scheme rules in each deployed
corridor. The module operates a continuous quarterly ASV scan programme
and an annual on-site QSA assessment as required by PCI-DSS, with the
scan and assessment artefacts archived to KoreChain for regulator
access.

Finally, KoreCard is the home of the *KoreOne Black* institutional card
tier: hand-milled metal cards, sovereign-tier authorisation limits, and
direct settlement into the KCSA vault's USD/EUR/GBP sub-accounts. The
KoreOne Black tier operates under a bespoke risk envelope governed by
KoreTreasury's position-keeping desk, with every authorisation above
the configured threshold requiring live Sentinel evidence confirmation
before capture.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreCard inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Every card is a signed persona extension; issuance is a sovereign act.*

---

## 2. Sovereign Pillars

KoreCard carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Card Issuance | Virtual · physical · metal tier |
| Tokenisation | PCI-DSS · DUKPT · HSM |
| Authorisation | Online · stand-in · velocity |
| Clearing & Settlement | Network-aligned pipelines |
| Fraud Controls | Behavioural binding |
| Back-Office | Disputes · chargebacks |

## 3. Scope & Positioning

**KoreCard is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Card Issuance, Tokenisation, Authorisation, Clearing & Settlement, Fraud Controls, Back-Office |
| Primary flow | Issue → Authorise → Capture → Clear → Settle |
| Upstream dependencies (authoritative sources) | KoreID, KoreNation, Hummingbird, Sentinel, LICK, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | KoreVault, KoreSettlement, KoreChain, OmniView, KorePulse |
| Regulatory classification | PCI-DSS Level 1, EMVCo Specifications v4.4, PSD2 RTS-SCA |

**KoreCard is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreCard is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 IssuanceEngine

**Role.** Virtual, physical, and KoreOne Black metal issuance pipeline.

Production of virtual card PANs (CMS-backed), physical plastics via the contracted personalisation bureau, and KoreOne Black metal tier via the hand-milling partner. Every PAN is tokenised at issuance with DUKPT keys derived from the LICK HSM.

### 4.2 PciTokenisationVault

**Role.** PCI-DSS Level 1 cardholder-data environment.

Stores every PAN as an HSM-wrapped token under DUKPT. The cardholder data environment is network-isolated in a dedicated AKS namespace with NetworkPolicy locking down ingress / egress to only the authorised scheme endpoints and the tokenisation service.

### 4.3 AuthorisationEngine (ISO 8583)

**Role.** Scheme-facing authorisation request / response processor.

Handles the ISO 8583 authorisation message set from the scheme (Visa, Mastercard, American Express). Applies stand-in rules when the issuer connection is impaired, velocity controls, behavioural binding via Hummingbird, and KoreVault encumbrance on approval.

### 4.4 ClearingProcessor

**Role.** Scheme clearing file import / export (IPM, TCR, ECCF).

Processes inbound scheme clearing files, reconciles against prior authorisations, creates the Sentinel evidence dossier for each cleared transaction, and emits the outbound clearing file for the Kore Nation's own acquired traffic.

### 4.5 SettlementReconciler

**Role.** Scheme settlement report reconciliation.

Imports scheme settlement reports, reconciles against KoreVault's card-float pool, and produces the cleared net settlement instruction for KoreSettlement to dispatch to the scheme-nominated settlement bank.

### 4.6 DisputesAndChargebacks

**Role.** Back-office chargeback, arbitration, and dispute lifecycle.

Handles the inbound chargeback stream, drives the KoreOrchestrator dispute saga, coordinates evidence collection (transaction detail, 3DS record, authorisation log, behavioural trace), submits the response per scheme timetable, and resolves the outcome.

### 4.7 FraudControls

**Role.** Behavioural, velocity, geographic, merchant-category controls.

Per-card, per-persona, per-corridor controls. Integrates with Hummingbird for behavioural scoring, Sentinel for enforcement state, and the EntitlementGraph for persona × merchant-category policy.

### 4.8 ScheduledComplianceRunner

**Role.** Quarterly ASV scan and annual QSA assessment orchestrator.

Triggers the quarterly ASV scan programme and the annual on-site QSA assessment; archives the outcomes to KoreChain as part of the compliance evidence pack delivered to regulators.

### 4.99 Operational Flow

The canonical operational flow of KoreCard is:

**Issue → Authorise → Capture → Clear → Settle**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreCard exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Authorisation message (ISO 8583 canonical fields)

```json
{
  "mti": "0100",
  "pan_token": "CMS-TOK-01HW9DQR...",
  "processing_code": "000000",
  "amount_transaction": "25000",
  "currency": "840",
  "stan": "442301",
  "acquirer_bin": "421234",
  "merchant_category_code": "5812",
  "merchant_name": "ALLIED RESTAURANT LDN",
  "pos_entry_mode": "071",
  "3ds_record": { "version": "2.2.0", "transaction_status": "Y", "eci": "05" },
  "behavioural_score": 0.08,
  "entitlement_decision_ref": "koreid-ed-01HW9DQR..."
}
```

### 5.2 Scheme clearing file excerpt (IPM)

```text
HDR Clearing File Date 2026-04-19
...TCR-0 1403 PAN-TOK=CMS-TOK-01HW9DQR... AMT=25000 CUR=840
...TCR-1 ARD=approved MERCHANT=ALLIED RESTAURANT LDN MCC=5812
...TCR-2 AUTH-CODE=442301 STAN=442301 KoreID-Persona=bw-maiden
```

## 6. Security & Compliance

Security in KoreCard is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged authorisation request | All authorisation messages carry cryptographic MACs per scheme; MAC validation is the first gate. |
| Tampering | PAN compromise at rest | DUKPT tokenisation with per-card unique keys; PANs never stored in clear; cardholder data environment network-isolated. |
| Repudiation | Cardholder disputes a clearing transaction | Every authorisation is persisted with full context (3DS record, behavioural trace, velocity); dispute response built from cryptographically-linked evidence. |
| Information Disclosure | CHD leak via log surface | PAN redaction pipeline at log ingest; CHD environment masked; PCI-DSS Req. 3 controls enforced. |
| Denial of Service | Scheme connectivity interruption | Stand-in authorisation rules engage during issuer-connection impairment; velocity controls tighten automatically. |
| Elevation of Privilege | Rogue issuance to fraudulent persona | Issuance requires KoreID persona certificate plus KoreNation jurisdictional eligibility; four-eyes for KoreOne Black. |

### 6.2 Cryptographic Primitives

- DUKPT (Derived Unique Key Per Transaction) for PAN tokenisation
- EMV Integrated Circuit Card Specifications v4.4
- 3-D Secure 2.x cardholder authentication
- PSD2 SCA for European corridors
- Azure Dedicated HSM-backed scheme keys

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| PCI-DSS Level 1 | Cardholder data environment governance |
| EMVCo Specifications v4.4 | Chip-and-PIN transaction protocol |
| PSD2 RTS-SCA | European strong customer authentication |
| 3-D Secure 2.x | Cardholder authentication protocol |
| Scheme rules (Visa, MC, Amex) | Per-scheme operational rules |

### 6.4 Fail-Closed Posture

KoreCard is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreCard is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Authorisation p95 | ≤ 180 ms | issuer approval |
| Scheme availability | 99.99% per quarter | per scheme |
| Clearing file import SLA | 100% within scheme window | daily |
| Settlement reconciliation cadence | Daily | per scheme |
| Dispute response SLA | 100% within scheme-defined window | per dispute |

### 7.2 Runbook Triggers

- **Authorisation latency breach.** Engage scheme connectivity supervisor, verify tokenisation vault health, open KorePulse P2.
- **Stand-in activation.** Tighten velocity rules, engage KoreCard supervisor, open KorePulse P1 if prolonged.
- **Clearing file gap.** Engage scheme operations, preserve evidence, re-import on recovery, open Sentinel review.
- **Dispute escalation.** Engage disputes supervisor, assemble evidence pack, submit per scheme timetable.

### 7.3 Observability Surface

- Prometheus scrape (auth_latency, stand_in_rate, clearing_success_rate, dispute_count).
- OTLP spans on every authorisation and clearing event.
- Grafana dashboard `korecard/<scheme>`.
- PCI-DSS log streams with mandatory retention (≥12 months).
- KorePulse signal stream `korecard.*`.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Authorisation | MAC-signed + 3DS record + behavioural trace |
| Clearing transaction | Signed clearing record + scheme file |
| Settlement reconciliation | Signed reconciliation attestation |
| Dispute resolution | Signed dispute-response envelope |
| Quarterly ASV scan | Signed scan outcome |

## 8. Deployment Footprint

The production footprint of KoreCard is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — CDE namespace (network-isolated) |
| Namespace | korecard-cde-prod |
| Runtime | .NET 10 + CMS + tokenisation vault + scheme connectors |
| Container image | kmsacr.azurecr.io/korecard:v1.0.0-g01a667c39b4d |
| Replica topology | 8 authorisation / 4 clearing / 4 disputes |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; PCI-DSS network policy |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreCard holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Cardholder persona certs |
| KoreNation | Corridor + scheme eligibility |
| Hummingbird | Behavioural score |
| Sentinel | Enforcement state |
| LICK | Scheme-key HSM signing |
| KoreOrchestrator | Card-leg saga step |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | Card float + encumbrance |
| KoreSettlement | Scheme settlement dispatch |
| KoreChain | Auth + clearing evidence |
| OmniView | Card tier feed |
| KorePulse | Card-system signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreCard. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Card Issuance | A standing sovereign commitment of KoreCard — virtual · physical · metal tier. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tokenisation | A standing sovereign commitment of KoreCard — pci-dss · dukpt · hsm. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Authorisation | A standing sovereign commitment of KoreCard — online · stand-in · velocity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Clearing & Settlement | A standing sovereign commitment of KoreCard — network-aligned pipelines. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fraud Controls | A standing sovereign commitment of KoreCard — behavioural binding. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Back-Office | A standing sovereign commitment of KoreCard — disputes · chargebacks. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Issue | A declared step in the canonical operational flow of KoreCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of KoreCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Capture | A declared step in the canonical operational flow of KoreCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Clear | A declared step in the canonical operational flow of KoreCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreCard. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreCard. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Hummingbird | A versioned, signed, policy-bound interface with Hummingbird. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreCard falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreCard is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreCard is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreCard operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreCard produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korecard' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreCard in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged authorisation request

**Adversary intent.** An actor attempts the following against KoreCard: forged authorisation request. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** All authorisation messages carry cryptographic MACs per scheme; MAC validation is the first gate.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: PAN compromise at rest

**Adversary intent.** An actor attempts the following against KoreCard: pan compromise at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** DUKPT tokenisation with per-card unique keys; PANs never stored in clear; cardholder data environment network-isolated.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Cardholder disputes a clearing transaction

**Adversary intent.** An actor attempts the following against KoreCard: cardholder disputes a clearing transaction. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every authorisation is persisted with full context (3DS record, behavioural trace, velocity); dispute response built from cryptographically-linked evidence.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreCard from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreCard. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreCard over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Issue.**

KoreCard performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Authorise.**

KoreCard performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Capture.**

KoreCard performs the `capture` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Clear.**

KoreCard performs the `clear` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Settle.**

KoreCard performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreCard are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-CARD-01 | PAN compromise at rest | Catastrophic | DUKPT tokenisation + network isolation + PCI-DSS; residual Low. |
| RR-CARD-02 | Scheme connectivity outage | High | Stand-in + tightened velocity; residual Medium. |
| RR-CARD-03 | Clearing file gap | Medium | Re-import path + reconciliation; residual Low. |
| RR-CARD-04 | Dispute timeline miss | Medium | Automated submit + disputes supervisor; residual Low. |
| RR-CARD-05 | Fraud burst | High | Hummingbird binding + velocity + behavioural envelope; residual Medium. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Compliance | PCI-DSS | level-1 processing |
| Tiers | KoreOne Black | metal sovereign |
| HSM-Backed | Mandatory | tokenisation + keys |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- PCI-DSS v4.0 Level 1
- EMVCo Specifications v4.4
- PSD2 RTS-SCA — Strong Customer Authentication
- 3-D Secure 2.x Specifications
- KoreNet internal: `KoreCard.Module/IssuanceEngine/*`, `AuthorisationEngine/*`, `ClearingProcessor/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-012.*
