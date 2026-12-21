# GBCC — Global Banking Correspondence and Clearing fabric

**Publication.** KN-WP-007 · Adjacent · Rail Connectors
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![GBCC — sovereign hero plate](assets/heroes/gbcc.png)

> *Global Banking Correspondence and Clearing fabric.*

## 1. Abstract

GBCC — the Global Banking Correspondence and Clearing fabric — is the
sovereign rail layer of the Kore Nation. It is the module through which
the platform speaks to the outside banking world in the language of
SWIFT MT, ISO 20022 MX, RTGS host interfaces, ACH file formats, and
regional clearing protocols. It owns the canonical correspondent graph
(nostro, vostro and loro relationships), the per-bank playbooks
(cutoffs, format variants, acknowledgement expectations, reconciliation
windows) and the rail-dispatch automation that routes instructions to
the correct bank on the correct rail in the correct format at the
correct moment.

Doctrinally GBCC is the *translation surface*. Every outbound
instruction enters GBCC in the canonical KoreNet envelope and leaves
as the specific format the receiving institution is expecting — a
Wells Fargo RTGS submission, an Investec SWIFT MT103, a HSBC ISO
20022 pacs.008, a Bank ABC Zimbabwe file upload, a Bank of China
CBDC bridge call, a Standard Chartered nostro instruction. The
translation is deterministic, reversible, and cryptographically
bound to the original canonical envelope so that an auditor can
replay the translation and prove the outbound instruction is
semantically identical to the one authorised upstream.

GBCC runs the CBPR+ migration path. Every corridor is mapped to
both an MT and an MX representation; outbound traffic defaults to
MX (pacs.008, pacs.009) when the counterparty is CBPR+-capable, and
falls back to MT (MT103, MT202COV) when it is not. Every MX-to-MT
fallback produces a cryptographic equivalence attestation that is
stored alongside the instruction, so that a regulator can audit the
equivalence without re-deriving it.

Finally, GBCC is the *sanctions perimeter*. Every outbound instruction
is screened against the continuously-ingested OFAC, EU, UN and local
sanctions lists before GBCC signs the dispatch envelope. A screening
hit causes the dispatch to halt, the instruction to be quarantined in
the sanctions-review queue, and a Sentinel enforcement event to be
raised. The sanctions workflow is governed by the sovereign KoreNation
policy engine and the corridor-specific regulatory annex.

This white paper defines, in sovereign institutional terms, the constitutional role of GBCC inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Correspondence is a sovereign act; the Kore Nation does not outsource its counterparty posture.*

---

## 2. Sovereign Pillars

GBCC carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Rail Dispatcher | Per-bank routing automation |
| MT ↔ ISO 20022 | MX translation · CBPR+ |
| Correspondent Graph | Nostro · vostro · loro |
| Per-Bank Playbooks | Cutoff · format · rails |
| Evidence Capture | MT199/900/910 · pacs.002 |
| Sanctions Gating | OFAC · EU · UN lists |

## 3. Scope & Positioning

**GBCC is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Rail Dispatcher, MT ↔ ISO 20022, Correspondent Graph, Per-Bank Playbooks, Evidence Capture, Sanctions Gating |
| Primary flow | Map → Route → Dispatch → Acknowledge → Reconcile |
| Upstream dependencies (authoritative sources) | KoreSettlement, KoreNation, Sentinel, LICK, KoreTreasury |
| Downstream consumers (authoritative sinks) | KoreChain, KoreVault, OmniView, Sentinel |
| Regulatory classification | SWIFT CSCF 2025, ISO 20022 CBPR+, OFAC / EU / UN / UK sanctions |

**GBCC is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

GBCC is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CorrespondentGraph

**Role.** Nostro / vostro / loro graph across all allied institutions.

Nodes: Kore Nation institutions (KCSA vault, KoreCard processor), allied correspondents (Investec, Standard Chartered, Bank ABC Zimbabwe, HSBC, Wise, Standard Bank, Bank of China CBDC bridge). Edges: nostro / vostro / loro relationships with per-edge SLA, cutoff, format variant, and cryptographic identity.

### 4.2 PlaybookRegistry

**Role.** Per-bank operational playbook (cutoff, format, rails).

Each counterparty has a signed playbook: acceptable formats (MT vs MX preference, specific field variants, STP / non-STP branching), cutoff times by currency, rail selection defaults, acknowledgement expectations, dispute flow, and reconciliation cadence. Playbooks are updated via the governance signing ceremony.

### 4.3 MxMtTranslator

**Role.** Bidirectional ISO 20022 ↔ SWIFT MT translation.

Canonicalises KoreNet instructions, emits MX (pacs.008 / pacs.009 / pacs.002 / camt.053 / camt.054 / camt.056) for CBPR+-ready counterparties, emits MT (MT103 / MT202COV / MT202 / MT900 / MT910 / MT199) for non-CBPR+ counterparties. Every translation carries a cryptographic equivalence attestation.

### 4.4 RailDispatcher

**Role.** SWIFT / RTGS / ACH / CBDC outbound dispatcher.

Submits the translated instruction to the appropriate rail — SWIFT Alliance Gateway for SWIFT traffic, the RTGS host interface for domestic RTGS, ACH file upload for ACH corridors, CBDC bridge call for CBDC corridors. Each dispatch is signed by LICK and recorded as a Sentinel evidence artefact.

### 4.5 SanctionsPerimeter

**Role.** Continuous screening against OFAC / EU / UN / UK / local lists.

Lists are ingested at least every 60 minutes from the authoritative government feeds. Every outbound instruction is screened against every list before dispatch; hits quarantine the instruction to the sanctions-review queue and raise a Sentinel enforcement event.

### 4.6 AcknowledgementMatcher

**Role.** Matches inbound MT199/900/910 and pacs.002 to outbound instructions.

Correlates acknowledgements on UETR, reference number, and amount; updates the KoreSettlement finality state machine on match; raises a Sentinel exception on mismatch or timeout.

### 4.7 CutoffScheduler

**Role.** Per-corridor cutoff clock and queueing.

Runs the per-currency, per-corridor cutoff clock. Outbound instructions arriving after cutoff are queued for the next business window; exception paths are available for Governor-signed emergency releases. The clock is tied to the KoreNation jurisdictional time-zone policy.

### 4.8 ReconciliationEngine

**Role.** Daily nostro / vostro reconciliation.

Pulls EOD statements (camt.053 or MT950), normalises, compares against KoreVault's per-pool balance, produces the reconciliation attestation. Divergences raise an OmniView drift event and are routed to KoreTreasury for investigation.

### 4.99 Operational Flow

The canonical operational flow of GBCC is:

**Map → Route → Dispatch → Acknowledge → Reconcile**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

GBCC exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 SWIFT dispatch (pacs.008 inner payload, truncated)

```xml
<FIToFICstmrCdtTrf>
  <GrpHdr>
    <MsgId>4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93</MsgId>
    <CreDtTm>2026-04-19T18:12:44Z</CreDtTm>
    <NbOfTxs>1</NbOfTxs>
  </GrpHdr>
  <CdtTrfTxInf>
    <PmtId>
      <InstrId>KN-INSTR-01HW9DQR...</InstrId>
      <EndToEndId>KESF-20260419-E2E-...</EndToEndId>
      <UETR>4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93</UETR>
    </PmtId>
    <IntrBkSttlmAmt Ccy="EUR">250000.00</IntrBkSttlmAmt>
    <Dbtr><Nm>Kore Nation Treasury</Nm></Dbtr>
    <Cdtr><Nm>Allied Sovereign Treasury</Nm></Cdtr>
    <CdtrAcct><Id><IBAN>GB29NWBK60161331926819</IBAN></Id></CdtrAcct>
  </CdtTrfTxInf>
</FIToFICstmrCdtTrf>
```

### 5.2 Correspondent playbook record

```json
{
  "counterparty": "Investec Bank (ZAF)",
  "bic": "IVESZAJJXXX",
  "preferred_format": "pacs.008.001.10",
  "fallback_format":  "MT103",
  "cutoff_times_utc": {
    "ZAR": "15:30",
    "USD": "18:00",
    "EUR": "16:00"
  },
  "acknowledgement_expected_within_seconds": 180,
  "dispute_playbook_ref": "gbcc-playbook-disputes-investec",
  "signed_by": "gbcc-governance-2026-03",
  "signature": "MEUCIQC..."
}
```

### 5.3 MT199 acknowledgement example

```text
:20:MTACK-01HW9DQR
:21:KESF-20260419-E2E-...
:79:ACKNOWLEDGED BY IVESZAJJXXX
              VALUE 2026-04-19
              AMT EUR 250000.00
              UETR 4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93
```

## 6. Security & Compliance

Security in GBCC is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged correspondent acknowledgement | Every inbound ACK is matched on UETR and signature; untrusted ACK sources are rejected at the AcknowledgementMatcher. |
| Tampering | MT↔MX translation carrying semantic drift | MxMtEquivalenceAttestor produces a cryptographic equivalence attestation; any drift is detectable on audit replay. |
| Repudiation | Bank denies having received a dispatched instruction | Dispatch produces a signed dispatch envelope; network-level delivery receipts are collected and persisted. |
| Information Disclosure | Cleartext payload in rail transit | SWIFT traffic over Alliance Gateway encrypted per SWIFT CSP; RTGS host interfaces over dedicated IPsec tunnels; ACH files encrypted with counterparty public keys. |
| Denial of Service | Sanctions-perimeter evaluation latency | Pre-computed Bloom filters over the sanctions lists for fast path; exact-match verification on positive hit; latency budgeted. |
| Elevation of Privilege | Unauthorised playbook mutation | Playbook registry is signed by the governance quorum; mutations outside the ceremony are rejected and logged. |

### 6.2 Cryptographic Primitives

- SWIFT CSP mandatory controls (CSCF 2025)
- Dedicated IPsec tunnels for RTGS hosts
- Counterparty public-key encryption for ACH files
- LICK-signed dispatch envelopes
- Sanctions Bloom filter with exact-match verification

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| SWIFT CSCF 2025 | Mandatory and advisory security controls |
| ISO 20022 CBPR+ | Cross-border payment migration |
| OFAC / EU / UN / UK sanctions | Continuous screening |
| BCBS 239 | Risk data aggregation |
| Wolfsberg Principles | Correspondent banking due diligence |

### 6.4 Fail-Closed Posture

GBCC is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

GBCC is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| SWIFT dispatch p95 | ≤ 800 ms | gateway submit |
| ACK match latency p95 | ≤ 2 s | post-ACK receive |
| Sanctions screening p95 | ≤ 60 ms | pre-dispatch |
| Cutoff adherence | 100% | per corridor |
| Reconciliation cadence | Daily per corridor | EOD |

### 7.2 Runbook Triggers

- **SWIFT Alliance gateway outage.** Engage CSP incident process, switch to standby gateway, open KorePulse P1, notify counterparties.
- **Sanctions feed gap.** Fail closed, halt outbound, engage sanctions supervisor, open Sentinel CRIT.
- **ACK timeout.** Engage bilateral operations with counterparty, open KorePulse P2, preserve evidence.
- **Playbook mutation required.** Convene governance signing ceremony, publish new version, commit to KoreChain.

### 7.3 Observability Surface

- Prometheus scrape (dispatch_latency, ack_match_latency, sanctions_eval_latency, cutoff_adherence).
- OTLP spans on every dispatch and ACK receive.
- Grafana dashboard `gbcc/<correspondent>`.
- SWIFT gateway health probe every 30s.
- Daily reconciliation attestation dashboard.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Dispatch | LICK-signed dispatch envelope + SWIFT receipt |
| ACK match | Signed match record + counterparty ACK |
| Sanctions screening | Signed screening envelope |
| Reconciliation | Signed reconciliation attestation |
| Playbook update | Governance-signed envelope + KoreChain |

## 8. Deployment Footprint

The production footprint of GBCC is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — gbcc namespace |
| Namespace | gbcc-prod |
| Runtime | .NET 10 + SWIFT Alliance Gateway client |
| Container image | kmsacr.azurecr.io/gbcc:v1.0.0-gb49795bb74c8 |
| Replica topology | 4 per active rail |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated IPsec tunnels |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

GBCC holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreSettlement | Canonical instructions to format + dispatch |
| KoreNation | Jurisdictional policy |
| Sentinel | Sanctions screen outcomes |
| LICK | Dispatch-envelope signing |
| KoreTreasury | Exposure envelope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | Dispatch + ACK evidence leaves |
| KoreVault | Nostro reconciliation feeds |
| OmniView | Rail tier feed |
| Sentinel | ACK-timeout escalations |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of GBCC. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Rail Dispatcher | A standing sovereign commitment of GBCC — per-bank routing automation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| MT ↔ ISO 20022 | A standing sovereign commitment of GBCC — mx translation · cbpr+. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Correspondent Graph | A standing sovereign commitment of GBCC — nostro · vostro · loro. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Per-Bank Playbooks | A standing sovereign commitment of GBCC — cutoff · format · rails. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Capture | A standing sovereign commitment of GBCC — mt199/900/910 · pacs.002. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sanctions Gating | A standing sovereign commitment of GBCC — ofac · eu · un lists. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Map | A declared step in the canonical operational flow of GBCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of GBCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of GBCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Acknowledge | A declared step in the canonical operational flow of GBCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of GBCC. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within GBCC. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreSettlement | A versioned, signed, policy-bound interface with KoreSettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by GBCC falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in GBCC is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

GBCC is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

GBCC operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by GBCC produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'gbcc' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by GBCC in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged correspondent acknowledgement

**Adversary intent.** An actor attempts the following against GBCC: forged correspondent acknowledgement. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every inbound ACK is matched on UETR and signature; untrusted ACK sources are rejected at the AcknowledgementMatcher.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gbcc.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: MT↔MX translation carrying semantic drift

**Adversary intent.** An actor attempts the following against GBCC: mt↔mx translation carrying semantic drift. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** MxMtEquivalenceAttestor produces a cryptographic equivalence attestation; any drift is detectable on audit replay.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gbcc.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Bank denies having received a dispatched instruction

**Adversary intent.** An actor attempts the following against GBCC: bank denies having received a dispatched instruction. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Dispatch produces a signed dispatch envelope; network-level delivery receipts are collected and persisted.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.gbcc.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing GBCC from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in GBCC. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to GBCC over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Map.**

GBCC performs the `map` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Route.**

GBCC performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

GBCC performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Acknowledge.**

GBCC performs the `acknowledge` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Reconcile.**

GBCC performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for GBCC are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-GBCC-01 | SWIFT Alliance gateway outage | High | Standby gateway + CSP incident process; residual Medium. |
| RR-GBCC-02 | Sanctions feed gap | High | Multi-feed redundancy + fail-closed; residual Low. |
| RR-GBCC-03 | MT/MX semantic drift | Medium | Equivalence attestor + audit replay; residual Low. |
| RR-GBCC-04 | Cutoff missed on critical corridor | Medium | Corridor clock + Governor-signed emergency release; residual Low. |
| RR-GBCC-05 | Playbook mutation outside governance | High | Governance-quorum signing + KoreChain anchor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Supported Rails | SWIFT · RTGS · ACH | multi-rail coverage |
| Formats | MT · MX · pacs | ISO 20022 CBPR+ |
| Playbooks | Per-correspondent | automated per bank |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- SWIFT CSCF 2025 — Customer Security Controls Framework
- ISO 20022 CBPR+ migration plan (2025–2026)
- BCBS 239 — Principles for effective risk data aggregation
- Wolfsberg Group — Correspondent Banking Principles
- KoreNet internal: `GBCC.Module/CorrespondentGraph/*`, `PlaybookRegistry/*`, `MxMtTranslator/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-007.*
