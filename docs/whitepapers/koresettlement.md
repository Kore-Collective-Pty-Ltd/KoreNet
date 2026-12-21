# KoreSettlement — SWIFT and ISO 20022 settlement engine with S2S IBAN

**Publication.** KN-WP-020 · Core Platform · Settlement Engine
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreSettlement — sovereign hero plate](assets/heroes/koresettlement.png)

> *SWIFT and ISO 20022 settlement engine with S2S IBAN.*

## 1. Abstract

KoreSettlement is the sovereign SWIFT and ISO 20022 settlement engine
of the Kore Nation. It is the module that produces the final-state
settlement instruction — in SWIFT MT format (MT103, MT202COV,
MT202, MT910, MT900, MT199), in ISO 20022 MX format (pacs.008,
pacs.009, pacs.002, camt.053, camt.054, camt.056), or in the
Sovereign-to-Sovereign IBAN format — and coordinates its dispatch,
its counterparty acknowledgement, and its evidence-bound finality
declaration.

Doctrinally KoreSettlement is *evidence-bound final*. A settlement
is considered *final* at KoreSettlement only when the platform holds:
(i) the outbound instruction in its canonical form; (ii) the rail
dispatch attestation from GBCC; (iii) the counterparty ACK in the
matching format (pacs.002 for MX, MT199/900/910 for MT); (iv) the
KoreChain double-anchor inclusion proof; (v) the KoreVault APO
advancement to the SPENDABLE state; (vi) the Sentinel evidence
dossier completion; and (vii) the OmniView drift-score confirmation
that the five ledger layers are consistent. The absence of any of
these seven artefacts causes the settlement to be held in the
SETTLEMENT_PENDING Sentinel state and not yet declared final.

KoreSettlement operates the *CBPR+ migration path*. Every corridor
is dual-mapped to MT and MX; outbound traffic defaults to MX
(pacs.008 or pacs.009 depending on corridor) when the counterparty
is CBPR+-capable; falls back to MT (MT103 or MT202COV) when it is
not; and always produces a cryptographically-attested equivalence
record. The migration path is governed by the SWIFT ISO 20022
adoption timeline and the corridor-specific regulatory annex, with
the fallback window shrinking as counterparties complete their own
migration.

Finally, KoreSettlement operates the *S2S IBAN rail*. For allied
sovereign states that have signed the bilateral operating agreement
registered in KoreNation, inter-state settlements use the Sovereign-
to-Sovereign IBAN rail — a point-to-point settlement path that
bypasses the public SWIFT network and operates on the KoreMesh
quantum-resistant transport. The S2S IBAN rail is the fastest,
most-sovereign settlement channel in the Kore Nation and is used for
emergency liquidity movements, strategic settlements, and the
sovereign daily net-settlement cycle between allied states.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreSettlement inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Settlement is irrevocable; therefore it is ceremonial. Every settlement is attested before it is real.*

---

## 2. Sovereign Pillars

KoreSettlement carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| SWIFT + ISO 20022 | MT ↔ pacs.008/009 end-to-end |
| S2S IBAN | Sovereign-to-Sovereign rail |
| Atomic Settlement | All-or-nothing wire |
| Payment Finality | Evidence-bound finality |
| Cutoff Management | Per-corridor clock |
| Reconciliation | nostro / vostro daily |

## 3. Scope & Positioning

**KoreSettlement is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | SWIFT + ISO 20022, S2S IBAN, Atomic Settlement, Payment Finality, Cutoff Management, Reconciliation |
| Primary flow | Instruct → Route → Debit → Credit → Finalise |
| Upstream dependencies (authoritative sources) | KoreOrchestrator, KoreNation, KoreTreasury, LICK, Sentinel |
| Downstream consumers (authoritative sinks) | GBCC, KoreMesh, KoreVault, KoreChain, OmniView, KorePulse |
| Regulatory classification | ISO 20022 CBPR+, SWIFT MT/MX migration timeline, T2 / TARGET2 / CHAPS |

**KoreSettlement is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreSettlement is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CanonicalInstructionBuilder

**Role.** KoreNet-canonical instruction representation.

Accepts the upstream composed instruction from KoreOrchestrator and produces the KoreNet-canonical form: UETR, debit side, credit side, amount, currency, value date, intermediary chain, remittance info, regulatory annex, LICK signature. The canonical form is the stable representation from which all rail formats are derived.

### 4.2 MtFormatter

**Role.** SWIFT MT103 / MT202COV / MT202 / MT900 / MT910 / MT199 formatter.

Produces the SWIFT MT format from the canonical instruction with full field validation (2-char codes, 3-char codes, BIC, IBAN, LEI). Output passes SWIFT Alliance Gateway validation before dispatch.

### 4.3 MxFormatter

**Role.** ISO 20022 pacs.008 / pacs.009 / pacs.002 / camt.053 / camt.054 / camt.056.

Produces the ISO 20022 MX format, CBPR+-aligned. Output is validated against the ISO 20022 XSD before dispatch and carries the CBPR+ enhanced data (LEI, purpose-of-payment, structured remittance).

### 4.4 MxMtEquivalenceAttestor

**Role.** Cryptographic equivalence attestation for MX ↔ MT fallback.

When falling back from MX to MT for a non-CBPR+ counterparty, produces a cryptographic equivalence attestation signed by LICK. The attestation is stored alongside the instruction so that a regulator can audit the equivalence without re-deriving it.

### 4.5 FinalityDeclarator

**Role.** Seven-artefact evidence-bound finality declaration.

Declares a settlement FINAL only when: (i) the outbound instruction is held in canonical form; (ii) the rail dispatch attestation from GBCC is held; (iii) the counterparty ACK in the matching format is held; (iv) the KoreChain double-anchor inclusion proof is held; (v) the KoreVault APO is at SPENDABLE; (vi) the Sentinel dossier is complete; (vii) the OmniView drift-score confirmation is zero for the corridor.

### 4.6 AckIntake

**Role.** MT199/900/910 and pacs.002 inbound acknowledgement intake.

Ingests inbound acknowledgements, correlates on UETR, updates the canonical instruction's finality state, and emits a `settlement.ack.received` KorePulse signal. Mismatches or timeouts raise Sentinel exceptions.

### 4.7 S2SIbanDispatcher

**Role.** Sovereign-to-Sovereign IBAN outbound dispatcher.

For allied sovereign corridors, dispatches over the KoreMesh transport rather than SWIFT. The S2S IBAN dispatcher uses the Kyber-1024 / Dilithium-5 PQC channel and produces a hybrid-signed evidence record.

### 4.8 ReconciliationExporter

**Role.** Daily settlement reconciliation to KoreTreasury and OmniView.

Exports the daily settlement reconciliation — every dispatched instruction with its finality state, its ACK, its KoreChain anchor — to KoreTreasury for the position book and to OmniView for the drift-score baseline.

### 4.99 Operational Flow

The canonical operational flow of KoreSettlement is:

**Instruct → Route → Debit → Credit → Finalise**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreSettlement exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical settlement instruction

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "canonical_form": {
    "debit":  { "bic": "KCSAXXXX", "iban": "CH1234...", "amount": "250000.00", "currency": "EUR" },
    "credit": { "bic": "ALLTGB2L", "iban": "GB29NWBK6016...", "amount": "250000.00", "currency": "EUR" },
    "value_date": "2026-04-19",
    "intermediary_chain": [],
    "remittance_info": "SETTLEMENT REF KESF-20260419-...",
    "regulatory_annex": { "lei": "213800ABC...", "purpose_code": "TREA" }
  },
  "rail": "swift-mx",
  "format": "pacs.008.001.10",
  "lick_signature": "MEUCIQC..."
}
```

### 5.2 Seven-artefact finality declaration

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "artefacts": {
    "canonical_instruction_ref": "ks-canon-01HW9DQR...",
    "gbcc_dispatch_attestation_ref": "gbcc-disp-01HW9DQR...",
    "counterparty_ack_ref": "gbcc-ack-01HW9DQR...",
    "korechain_inclusion_ref": "kc-incl-1812488-a1b2c3...",
    "korevault_apo_ref": "kv-apo-01HW9DQR...",
    "sentinel_dossier_ref": "sent-dossier-01HW9DQR...",
    "omniview_drift_attestation_ref": "ov-drift-01HW9DQR..."
  },
  "declared_final_at": "2026-04-19T18:12:48.117Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreSettlement is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | MX↔MT equivalence drift on fallback | MxMtEquivalenceAttestor produces signed equivalence; drift detectable on audit replay. |
| Repudiation | Counterparty denies having acknowledged | ACK intake records signed ACK envelopes; UETR-correlated. |
| Information Disclosure | Payment detail leakage on wire | SWIFT Alliance Gateway encryption; dedicated IPsec for RTGS; counterparty pubkey for ACH. |
| Denial of Service | Counterparty non-response past cutoff | Cutoff scheduler enforces corridor clock; escalation path to GBCC playbook for bilateral follow-up. |
| Elevation of Privilege | Finality declaration without full evidence | Seven-artefact rule architecturally enforced; bypass impossible. |
| S2S Compromise | Sovereign-to-sovereign IBAN channel breach | PQC hybrid signatures; KoreMesh transport; dual-anchor on KoreChain. |

### 6.2 Cryptographic Primitives

- SWIFT CSP-compliant SWIFT traffic
- IPsec tunnels for RTGS hosts
- ISO 20022 XSD-validated MX format
- Dilithium-5 + ECDSA P-384 hybrid for S2S IBAN
- Seven-artefact signed finality attestation

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 CBPR+ | Cross-border payment migration |
| SWIFT MT/MX migration timeline | Bank-by-bank migration posture |
| T2 / TARGET2 / CHAPS | Per-corridor RTGS governance |
| ECB PMIM | Payments-market-infrastructure requirements |
| PFMI (CPMI-IOSCO) | Principles for Financial Market Infrastructure |

### 6.4 Fail-Closed Posture

KoreSettlement is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreSettlement is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Canonical build p95 | ≤ 40 ms | per instruction |
| MT/MX format p95 | ≤ 80 ms | per format |
| Dispatch p95 | ≤ 900 ms | rail-specific |
| ACK match p95 | ≤ 2 s | post-receipt |
| Finality declare p95 | ≤ 5 s | seven-artefact complete |

### 7.2 Runbook Triggers

- **Format validation fail.** Engage settlement supervisor, verify rail-specific validator, open KorePulse P2.
- **Dispatch fail.** Retry per rail playbook, escalate to GBCC counterparty operations on persistent fail.
- **ACK timeout.** Engage bilateral operations, preserve evidence, open Sentinel review.
- **Finality artefact gap.** Halt declaration, engage OmniView + Sentinel, open CRIT-2 if sustained.

### 7.3 Observability Surface

- Prometheus scrape (canonical_build_latency, format_latency, dispatch_latency, ack_match_latency, finality_declare_latency).
- OTLP spans on every lifecycle event.
- Grafana dashboard `koresettlement/<rail>`.
- Per-rail format-validator health probe.
- ACK match stream monitored.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Canonical instruction | Signed canonical envelope |
| Format emission | Signed per-format envelope |
| Dispatch | Signed dispatch envelope + rail receipt |
| ACK match | Signed match record + counterparty ACK |
| Finality declaration | Seven-artefact signed finality envelope |

## 8. Deployment Footprint

The production footprint of KoreSettlement is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koresettlement namespace |
| Namespace | koresettlement-prod |
| Runtime | .NET 10 + MX/MT validators + rail adapters |
| Container image | kmsacr.azurecr.io/koresettlement:v1.0.0-ge7f3f61d0f35 |
| Replica topology | 8 canonical / 8 formatter / 4 dispatch / 4 ack |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreSettlement holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Composed settlement instructions |
| KoreNation | Corridor policy |
| KoreTreasury | Exposure envelope |
| LICK | Canonical + format signing |
| Sentinel | Enforcement state |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| GBCC | Rail dispatch |
| KoreMesh | S2S IBAN dispatch |
| KoreVault | Finality posting |
| KoreChain | Finality anchor |
| OmniView | Settlement tier feed |
| KorePulse | Settlement signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreSettlement. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| SWIFT + ISO 20022 | A standing sovereign commitment of KoreSettlement — mt ↔ pacs.008/009 end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| S2S IBAN | A standing sovereign commitment of KoreSettlement — sovereign-to-sovereign rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Settlement | A standing sovereign commitment of KoreSettlement — all-or-nothing wire. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Payment Finality | A standing sovereign commitment of KoreSettlement — evidence-bound finality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cutoff Management | A standing sovereign commitment of KoreSettlement — per-corridor clock. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reconciliation | A standing sovereign commitment of KoreSettlement — nostro / vostro daily. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Instruct | A declared step in the canonical operational flow of KoreSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of KoreSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Debit | A declared step in the canonical operational flow of KoreSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Credit | A declared step in the canonical operational flow of KoreSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Finalise | A declared step in the canonical operational flow of KoreSettlement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreSettlement. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to GBCC | A versioned, signed, policy-bound interface with GBCC. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreSettlement falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreSettlement is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreSettlement is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreSettlement operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreSettlement produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koresettlement' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreSettlement in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: MX↔MT equivalence drift on fallback

**Adversary intent.** An actor attempts the following against KoreSettlement: mx↔mt equivalence drift on fallback. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** MxMtEquivalenceAttestor produces signed equivalence; drift detectable on audit replay.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresettlement.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Counterparty denies having acknowledged

**Adversary intent.** An actor attempts the following against KoreSettlement: counterparty denies having acknowledged. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** ACK intake records signed ACK envelopes; UETR-correlated.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresettlement.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Payment detail leakage on wire

**Adversary intent.** An actor attempts the following against KoreSettlement: payment detail leakage on wire. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** SWIFT Alliance Gateway encryption; dedicated IPsec for RTGS; counterparty pubkey for ACH.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresettlement.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreSettlement from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreSettlement. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreSettlement over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Instruct.**

KoreSettlement performs the `instruct` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Route.**

KoreSettlement performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Debit.**

KoreSettlement performs the `debit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Credit.**

KoreSettlement performs the `credit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Finalise.**

KoreSettlement performs the `finalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreSettlement are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SETTLE-01 | Finality declared on partial evidence | Catastrophic | Seven-artefact enforcement; residual Low. |
| RR-SETTLE-02 | Format fallback drift | Medium | MxMtEquivalenceAttestor + audit replay; residual Low. |
| RR-SETTLE-03 | Rail dispatch fail | High | Retry per playbook + GBCC escalation; residual Medium. |
| RR-SETTLE-04 | ACK timeout | Medium | Bilateral operations + Sentinel review; residual Low. |
| RR-SETTLE-05 | S2S IBAN channel compromise | Catastrophic | PQC hybrid + KoreMesh + dual anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Formats | MT + ISO 20022 | CBPR+ aligned |
| Finality | Evidence-bound | no best-effort |
| S2S IBAN | Sovereign rail | inter-state |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 CBPR+ migration plan
- SWIFT MT/MX migration timetable
- CPMI-IOSCO PFMI — Principles for Financial Market Infrastructure
- T2 / TARGET2 / CHAPS — RTGS governance
- KoreNet internal: `KoreSettlement.Module/CanonicalInstructionBuilder/*`, `MtFormatter/*`, `MxFormatter/*`, `FinalityDeclarator/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-020.*
