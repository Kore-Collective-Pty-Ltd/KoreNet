# KoreVault — Institutional custody with APO spendability pipeline

**Publication.** KN-WP-004 · Core Platform · Sovereign Custody
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreVault — sovereign hero plate](assets/heroes/korevault.png)

> *Institutional custody with APO spendability pipeline.*

## 1. Abstract

KoreVault is the sovereign custody engine of the Kore Nation. It holds
every unit of institutional liquidity the platform is authorised to
manage — fiat reserves, crypto inventories, NCD positions, escrow
balances, nostro/vostro books, rail-pre-funding floats, and the reserve
assets supporting the KoreCard product stack. In the canonical production
deployment it is anchored by the KORE-KCSA-EUR500B vault with its
€500,000,000,000 institutional capacity, alongside the jurisdictionally
segregated Investec (ZAR/USD) and Bank ABC Zimbabwe (USD/ZAR) nostro
pools referenced directly in the PayLockX companion codebase.

Doctrinally, KoreVault enforces the *APO spendability pipeline*:
`INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`, with
the extended UV pipeline adding `LOCKED` and `SETTLED` terminal states
for capital that has been encumbered or finally released. Nothing
transitions forward without the full evidence required by the subsequent
state — an invisible credit becomes visible only on compliance and AML
clearance; visible becomes dependable only on settlement-rail
confirmation; dependable becomes available only on GL and sub-ledger
posting; available becomes spendable only on reconciliation, entitlement
confirmation, risk clearance (Sentinel), behavioural match (Hummingbird)
and treasury sign-off (KoreTreasury). Every state transition is signed
by LICK and witnessed by OmniView.

KoreVault is *not* a rail. It does not move money into or out of the
outside world on its own. Movement is always executed through the
downstream rail connector appropriate to the corridor (GBCC for SWIFT/
RTGS, KoreSettlement for SWIFT MT + ISO 20022 pacs.008/009, KoreBridge
for cross-chain and Bitcoin–Fiat, KoreCard for card rails). What KoreVault
contributes is the *authoritative balance of record* and the encumbrance
layer that reserves capital for the duration of a live transfer through
the PayLockX Lock primitive — a threading-aware lock that prevents any
other actor from spending the same units while a multi-signature
execution is in flight.

The doctrinal posture of KoreVault is *five-layer reconciliation*.
OmniView continuously computes the drift score between the edge ledger
(KoreNet.API), the core ledger (Fabric.Data), the vault ledger
(KoreVault), the chain ledger (KoreChain) and the rail ledger
(GBCC/KoreSettlement). A non-zero drift score halts all outbound
movement on the affected corridor until the divergence is reconciled.
This is the operational manifestation of the Kore Nation's
*fail-closed* principle at the custody layer.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreVault inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *The vault does not accept instructions. It accepts attestations.*

---

## 2. Sovereign Pillars

KoreVault carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| APO Pipeline | Visible → Dependable → Available → Spendable |
| Balance Ledger | Double-anchored · multi-currency |
| Encumbrance | Legal hold · escrow · margin lock |
| PayLockX Bridge | Threading-aware vault locks |
| Audit Envelope | Cryptographic provenance |
| Multi-Party Release | Quorum-signed extractions |

## 3. Scope & Positioning

**KoreVault is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | APO Pipeline, Balance Ledger, Encumbrance, PayLockX Bridge, Audit Envelope, Multi-Party Release |
| Primary flow | Visible → Dependable → Available → Spendable → Extract |
| Upstream dependencies (authoritative sources) | LICK, KoreChain, KoreOrchestrator, PayLockX, Escrow, KoreTreasury |
| Downstream consumers (authoritative sinks) | KoreNet.API, OmniView, KoreSettlement, KoreBridge, KoreCard |
| Regulatory classification | Basel III Liquidity Coverage Ratio, IFRS 9, SARB / PRA / OCC |

**KoreVault is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreVault is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 VaultLedger

**Role.** Authoritative balance of record across all managed pools.

Partitioned by pool (KCSA-EUR500B sovereign, Investec-ZAR, Investec-USD, Bank ABC Zimbabwe nostro, Wise holding, KoreCard float, KoreBridge liquidity bridge, KoreTreasury institutional book, escrow sub-ledgers). Every posting is a double-entry record signed by LICK and anchored on KoreChain.

### 4.2 ApoStateMachine

**Role.** VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE (→ EXTRACTED).

Each pool entry advances through the sovereign spendability pipeline. Each transition carries the evidence required for that transition: VISIBLE → DEPENDABLE requires KoreChain confirmation; DEPENDABLE → AVAILABLE requires double-anchor inclusion and PASA-rail node-desk crossing; AVAILABLE → SPENDABLE requires entitlement, Sentinel clearance, Hummingbird match, KoreTreasury sign-off.

### 4.3 PayLockXLock

**Role.** Threading-aware concurrency lock over vault capacity.

Reserves the exact capacity required for a live transfer, including the fee buffer, for the duration of the PayLockX transaction. Released on settlement finality or on signed abort. Prevents any other actor from spending the same units while a multi-signature execution is in flight.

### 4.4 EncumbranceController

**Role.** Non-PayLockX holds: escrow, dispute, regulatory, legal.

Places holds that are not tied to a live PayLockX transaction. Sources include Escrow (conditional holds), Sentinel (dispute/legal hold), KoreNation (regulatory hold), KoreTreasury (exposure hold). Every hold is attested and time-bounded with an explicit release authority.

### 4.5 NostroReconciler

**Role.** Daily reconciliation against correspondent nostro / vostro books.

Pulls the counterparty's EOD statement (camt.053 or MT950), normalises to the KoreNet canonical balance format, compares line-for-line against the VaultLedger for the corresponding pool, and produces a signed reconciliation attestation. Any divergence raises an OmniView drift event for the corridor.

### 4.6 FiveLayerDriftAgent

**Role.** Continuous diff against edge / core / chain / rail ledgers.

Consumer of the OmniView drift feed. For every managed pool, computes the difference between the vault balance and the correspondent at the edge (KoreNet.API), the core (Fabric.Data), the chain (KoreChain), and the rail (GBCC/KoreSettlement). A non-zero drift halts outbound movement.

### 4.7 VaultExtractionGate

**Role.** Governs EXTRACTED transitions — capital leaving the vault envelope.

No EXTRACTED transition is permitted without: (i) a PayLockX multi-signature quorum, (ii) a Sentinel evidence dossier in SETTLED-or-higher state, (iii) a KoreChain double-anchor on the release transaction, and (iv) a KoreTreasury sign-off that the extraction is consistent with the position envelope.

### 4.8 AuditStreamEmitter

**Role.** Forward-chained append-only audit stream.

Every vault event (posting, transition, hold, release, reconciliation) is appended to the `korevault-audit-<pool>` KoreChain stream with a forward-chained SHA-256 hash. The stream is the canonical audit record for the pool and is delivered to regulators as part of the daily reporting pack.

### 4.99 Operational Flow

The canonical operational flow of KoreVault is:

**Visible → Dependable → Available → Spendable → Extract**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreVault exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 APO transition event

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "pool": "KORE-KCSA-EUR500B",
  "amount": { "value": "250000.00", "currency": "EUR" },
  "transition": {
    "from": "DEPENDABLE",
    "to":   "AVAILABLE",
    "evidence": {
      "korechain_epoch": 1812488,
      "korechain_leaf_hash": "a1b2c3..."
    }
  },
  "signed_at": "2026-04-19T18:12:44.962Z",
  "lick_signature": "MEUCIQC..."
}
```

### 5.2 PayLockXLock acquire

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "pool": "KORE-KCSA-EUR500B",
  "amount": { "value": "250000.00", "currency": "EUR" },
  "fee_buffer": { "value": "60.00", "currency": "EUR" },
  "lock_window_seconds": 300,
  "acquired_at": "2026-04-19T18:12:44.117Z",
  "lock_id": "plx-lock-01HW9DQR..."
}
```

### 5.3 Daily nostro reconciliation attestation

```json
{
  "pool": "KORE-INVESTEC-ZAR",
  "reconciliation_date": "2026-04-19",
  "counterparty_statement": "camt.053.001.10",
  "balance_vault":       "842301551.27",
  "balance_counterparty":"842301551.27",
  "difference":          "0.00",
  "drift_score":         0.0,
  "signed_by": "korevault-reconciler",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreVault is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Out-of-band ledger mutation | Every posting is double-entry, signed by LICK, anchored on KoreChain; a mutation not matching the chain triggers an OmniView halt. |
| Repudiation | Operator denies having authorised an extraction | EXTRACTED transitions require PayLockX multi-sig quorum, KoreChain inclusion, and KoreTreasury sign-off — all anchored. |
| Information Disclosure | Pool-level balance leakage | Pool balances are surfaced only to entitled personas via OmniView; raw ledger access is restricted to the service mesh. |
| Denial of Service | PayLockX lock contention causing starvation | Fair-queue scheduling on the PayLockXLock; lock timeouts after the declared transaction envelope; starvation raises a KorePulse alert. |
| Elevation of Privilege | Unauthorised encumbrance placement | EncumbranceController enforces source-authority: only the declared source (Escrow, Sentinel, KoreNation, KoreTreasury) can place a hold in that category. |
| Reconciliation Drift | Vault ledger diverges from chain or rail | FiveLayerDriftAgent computes drift continuously; non-zero halts the corridor; NostroReconciler produces daily signed attestation. |

### 6.2 Cryptographic Primitives

- SHA-256 double-entry posting hashes
- LICK-signed transitions (HMAC floor + RSA-4096 ceiling)
- KoreChain anchor on every transition
- Per-pool encryption-at-rest key in Azure Key Vault
- Dilithium-5 hybrid signatures on S2S IBAN transitions

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| Basel III Liquidity Coverage Ratio | High-quality liquid asset pool |
| IFRS 9 | Instrument classification and measurement |
| SARB / PRA / OCC | Correspondent custody governance |
| FATF Recommendation 10 | Customer Due Diligence at pool level |
| ISO 20022 camt.053 | End-of-day reconciliation statement format |

### 6.4 Fail-Closed Posture

KoreVault is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreVault is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Posting latency p95 | ≤ 50 ms | double-entry write |
| APO transition latency p95 | ≤ 220 ms | VISIBLE → DEPENDABLE |
| PayLockXLock acquire p95 | ≤ 90 ms | uncontended |
| Reconciliation cadence | Daily 23:00 UTC | per nostro |
| Drift score | 0 | per corridor continuous |

### 7.2 Runbook Triggers

- **Posting invariant breach.** Halt affected pool, engage KoreVault supervisor + Sentinel, reconcile from KoreChain, open CRIT-1.
- **Lock contention.** Tighten fair-queue policy, scale lock manager replicas, open KorePulse P2, engage KoreDoctor playbook.
- **Reconciliation divergence.** Open OmniView drift event, halt corridor outbound, engage nostro-counterparty operations, archive divergence evidence.
- **Extraction gate failure.** Halt EXTRACTED transitions, verify PayLockX quorum, KoreChain anchor, KoreTreasury sign-off; open Sentinel CRIT if any missing.

### 7.3 Observability Surface

- Prometheus scrape (post_latency, apo_transition_ms, lock_queue_depth, drift_score).
- OTLP spans on every posting, transition, hold, release.
- Grafana dashboard `korevault/<pool>` and `korevault/audit`.
- OmniView drift-score feed cross-referenced per corridor.
- Daily nostro reconciliation dashboard.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Posting | LICK-signed; KoreChain anchor |
| APO transition | KoreChain anchor per transition |
| Encumbrance | Signed hold + release envelope |
| Daily reconciliation | Signed reconciliation attestation |
| Extraction | Multi-signature + treasury sign-off + double-anchor |

## 8. Deployment Footprint

The production footprint of KoreVault is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korevault namespace |
| Namespace | korevault-prod |
| Runtime | .NET 10 + Fabric.Data Azure SQL shard + Cosmos |
| Container image | kmsacr.azurecr.io/korevault:<sha> |
| Replica topology | 8–24 per pool (HPA on request-rate) |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; Azure SQL HA per pool |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreVault holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| LICK | LICK-signed posting transitions |
| KoreChain | Inclusion proofs for APO advance |
| KoreOrchestrator | Capacity reservation |
| PayLockX | PayLockXLock acquire |
| Escrow | Encumbrance holds |
| KoreTreasury | Exposure envelope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreNet.API | Balance-band inputs for entitlement |
| OmniView | Vault tier feed |
| KoreSettlement | Settlement rail cash-leg |
| KoreBridge | Fiat leg of HTLC pairs |
| KoreCard | Card float pool |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreVault. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| APO Pipeline | A standing sovereign commitment of KoreVault — visible → dependable → available → spendable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Balance Ledger | A standing sovereign commitment of KoreVault — double-anchored · multi-currency. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Encumbrance | A standing sovereign commitment of KoreVault — legal hold · escrow · margin lock. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| PayLockX Bridge | A standing sovereign commitment of KoreVault — threading-aware vault locks. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit Envelope | A standing sovereign commitment of KoreVault — cryptographic provenance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Multi-Party Release | A standing sovereign commitment of KoreVault — quorum-signed extractions. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Visible | A declared step in the canonical operational flow of KoreVault. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dependable | A declared step in the canonical operational flow of KoreVault. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Available | A declared step in the canonical operational flow of KoreVault. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Spendable | A declared step in the canonical operational flow of KoreVault. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Extract | A declared step in the canonical operational flow of KoreVault. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreVault. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreChain | A versioned, signed, policy-bound interface with KoreChain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to PayLockX | A versioned, signed, policy-bound interface with PayLockX. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Escrow | A versioned, signed, policy-bound interface with Escrow. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreVault falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreVault is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreVault is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreVault operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreVault produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korevault' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreVault in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Out-of-band ledger mutation

**Adversary intent.** An actor attempts the following against KoreVault: out-of-band ledger mutation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every posting is double-entry, signed by LICK, anchored on KoreChain; a mutation not matching the chain triggers an OmniView halt.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevault.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Operator denies having authorised an extraction

**Adversary intent.** An actor attempts the following against KoreVault: operator denies having authorised an extraction. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** EXTRACTED transitions require PayLockX multi-sig quorum, KoreChain inclusion, and KoreTreasury sign-off — all anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevault.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Pool-level balance leakage

**Adversary intent.** An actor attempts the following against KoreVault: pool-level balance leakage. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Pool balances are surfaced only to entitled personas via OmniView; raw ledger access is restricted to the service mesh.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevault.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreVault from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreVault. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreVault over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Visible.**

KoreVault performs the `visible` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Dependable.**

KoreVault performs the `dependable` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Available.**

KoreVault performs the `available` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Spendable.**

KoreVault performs the `spendable` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Extract.**

KoreVault performs the `extract` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreVault are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-VAULT-01 | Unauthorised EXTRACTED transition | Catastrophic | Four-control gate (quorum + anchor + treasury sign-off + OmniView); residual Low. |
| RR-VAULT-02 | Posting invariant breach | High | Double-entry + LICK-signed + KoreChain anchor; residual Low. |
| RR-VAULT-03 | Reconciliation drift unflagged | High | FiveLayerDriftAgent + OmniView + corridor halt; residual Low. |
| RR-VAULT-04 | PayLockXLock starvation | Medium | Fair-queue + timeout + KorePulse alert; residual Low. |
| RR-VAULT-05 | Encumbrance source spoofing | High | EncumbranceController source-authority enforcement; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Custody AUM | Sovereign-tier | institutional vaults |
| State Machine | 4 APO states | visibility → spendability |
| Reconciliation | 5 layers | Omnivision drift score |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- Basel III — Liquidity Coverage Ratio
- IFRS 9 — Financial Instruments
- ISO 20022 camt.053.001.10 — BankToCustomerStatement
- FATF Recommendation 10 — Customer Due Diligence
- KoreNet internal: `KoreVault.Module/ApoStateMachine/*`, `VaultLedger/*`, `PayLockXLock/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-004.*
