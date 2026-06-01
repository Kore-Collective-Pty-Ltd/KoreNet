# PayLockX — Ultra-high-value payment execution with multi-signature trace pack

**Publication.** KN-WP-018 · Adjacent · High-Value Payment Engine
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![PayLockX — sovereign hero plate](assets/heroes/paylockx.png)

> *Ultra-high-value payment execution with multi-signature trace pack.*

## 1. Abstract

PayLockX is the sovereign ultra-high-value payment execution engine of
the Kore Nation. It is the module operators invoke when the
transaction size, the counterparty sensitivity, the rail combination,
or the jurisdictional footprint means the default transfer path is
not enough — when the platform must produce a complete, cryptographically
sealed, multi-signature-approved, jurisdictionally-attested evidence
dossier before the first outbound byte of the payment is allowed to
cross the wire.

Doctrinally PayLockX operates at the *ULTRA_CRITICAL* security level.
Every invocation is gated by four controls: (i) the LICK-signed JWT
bearer on the ingress request; (ii) the InvisibleForceValidator schema
and rate-limiting pass; (iii) the multi-signature quorum (a minimum of
two authorised signers, including at least one LICK-held key, with
four-signatory notarisation for release-note artefacts — BW Maiden,
Governor, Kore Society Sovereign DAO Cooperative, General Benjii);
and (iv) the threading-aware *PayLockX Lock* over the specific vault
capacity being spent, including the fee buffer.

PayLockX is *not* a ledger, not a signer, not a rail. It is an
orchestrator with evidence discipline. The canonical balance of
record remains in KoreVault; the signatures are produced by LICK;
the rail dispatch is performed by GBCC, KoreSettlement, KoreBridge
or KoreCard depending on the corridor; the risk clearance is Sentinel;
the behavioural clearance is Hummingbird. What PayLockX owns is the
*composition contract* that guarantees the transaction is executed
atomically across all of these layers or not at all, and the
*evidence contract* that guarantees every composed action produces
its corresponding evidence artefact.

Finally, PayLockX is the producer of the canonical *comprehensive
trace pack*. Every transaction above the configured value threshold
produces a four-trace dossier — the copy slip (payment details,
beneficiary, authorisation, compliance), the mirrored-ledger trace
(Merkle root, cryptographic verification, blockchain anchors), the
SniffSniff AI trace (Hummingbird anomaly analysis, PEP screening,
behavioural binding), and the HB777 trace (Hummingbird Data Logic
Engine with GPU acceleration metrics) — which are assembled into a
single multi-page PDF using the Kore Collective template and
archived to KoreChain with release-code verification hashes.

This white paper defines, in sovereign institutional terms, the constitutional role of PayLockX inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *PayLockX is the tarmac of the sovereign wire. Every transfer arrives on it before it becomes real.*

---

## 2. Sovereign Pillars

PayLockX carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Multi-Signature | Quorum-gated release |
| Thread-Aware Locks | Concurrency-safe vault |
| Trace Pack | Comprehensive evidence bundle |
| Pre-Flight Gates | Sanctions · policy · limit |
| Atomic Execution | All-or-nothing payment |
| Post-Trade Evidence | Per-leg receipts |

## 3. Scope & Positioning

**PayLockX is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Multi-Signature, Thread-Aware Locks, Trace Pack, Pre-Flight Gates, Atomic Execution, Post-Trade Evidence |
| Primary flow | Arm → Lock → Authorise → Execute → Evidence |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreID, LICK, KoreVault, KoreOrchestrator, Hummingbird |
| Downstream consumers (authoritative sinks) | GBCC, KoreSettlement, KoreBridge, KoreChain, OmniView, KorePulse |
| Regulatory classification | ISO 20022 pacs.008, SWIFT MT103 / MT202COV, FIPS 140-3 Level 3 |

**PayLockX is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

PayLockX is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 VaultTransactionProcessor

**Role.** 300-second transaction lifecycle state machine.

`initiate → add-co-signer-approvals → (on quorum) execute → attest`. Initiation starts the 300s timer; approvals must arrive within it or the transaction auto-expires. Implemented in the PayLockx companion `backend/app/main.py` as the canonical FastAPI lifecycle handler.

### 4.2 InvisibleForceValidator

**Role.** Strict JSON schema + X.509 cert + PoW + rate limit.

Strict JSON-schema validation, 15-minute X.509 signer certificates (RSA-2048), per-vault rate limiting (10 × required_signers per hour with 24-hour freeze on breach), SHA3-256 proof-of-work with `0000` difficulty for rejection votes, hybrid ECDSA + Dilithium3-SHA3 signatures.

### 4.3 MultiSignatureCollector

**Role.** Quorum management for 2+ signers.

Collects and validates signatures from authorised signers (typically General Benjii and BW Maiden, with the Governor and KSS DAO Cooperative for release-note artefacts). Each signature is bound to a policy envelope and validated via LICK.

### 4.4 PayLockXLock

**Role.** Threading-aware vault-capacity lock.

Reserves the exact capacity required for a live transfer, including the fee buffer, for the duration of the PayLockX transaction. Released on settlement finality or on signed abort.

### 4.5 TraceGenerators

**Role.** Four canonical traces per transaction.

`CopySlipGenerator` (payment details, beneficiary, authorisation, compliance), `MirrorLedgerTraceGenerator` (Merkle root + blockchain anchors), `SniffSniffAiTraceGenerator` (Hummingbird anomaly + PEP), `HB777TraceGenerator` (Hummingbird Data Logic Engine GPU metrics).

### 4.6 PdfPackAssembler

**Role.** Kore Collective template assembler with release codes.

Builds the comprehensive PDF pack using the Kore Collective Template (A4, word-wrapped tables, non-breaking sections, adequate header/footer space). Embeds the release codes (Certificate Hash, KESF-{date}-{guid} Settlement Transaction ID, Release ID, CC-{date}-{uuid} Compliance Certificate Number, PID primary/secondary, Verification Hash).

### 4.7 ForcedCreditProcessor

**Role.** T+0 immediate-settlement path for specific rails.

For Investec nostro and Zimbabwe nostro: `settlement_mode="T+0_IMMEDIATE"`, `processing_priority="EMERGENCY"` after dual-control approval. Produces the forced-credit evidence record signed by the four sovereign signatories.

### 4.8 GlobalFinancialGateway

**Role.** QuantumRouter, ComplianceNexus, SettlementMatrix, AISupervisor.

The outbound payment-plane composition: `QuantumRouter` selects the corridor and rail; `ComplianceNexus` enforces the jurisdiction policy; `SettlementMatrix` coordinates the rail dispatch; `AISupervisor` provides the Hummingbird-assisted advisory.

### 4.99 Operational Flow

The canonical operational flow of PayLockX is:

**Arm → Lock → Authorise → Execute → Evidence**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

PayLockX exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Initiation payload (FastAPI KOREVAULT ENGINE)

```json
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "vault_id": "KORE-KCSA-EUR500B",
  "required_signers": 2,
  "debit": { "amount": "1000000.00", "currency": "USD" },
  "credit": { "beneficiary_iban": "...", "beneficiary_name": "..." },
  "rail_preference": "swift-mt",
  "forced_credit": true,
  "processing_priority": "EMERGENCY",
  "initiated_by": "bw-maiden",
  "initiated_at": "2026-04-19T18:12:44.027Z",
  "invisible_force": {
    "x509_signer_cert_pem": "...",
    "rate_limit_bucket": "vault:KORE-KCSA-EUR500B",
    "pow_difficulty": "0000",
    "hybrid_signature": { "ecdsa": "...", "dilithium3": "..." }
  }
}
```

### 5.2 Approval payload

```json
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "signer_persona": "gen-benjii",
  "approval": true,
  "approved_at": "2026-04-19T18:13:02.117Z",
  "lick_signature": "MEUCIQC...",
  "x509_signer_cert_pem": "..."
}
```

### 5.3 Release-code pack

```json
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "certificate_hash":             "a1b2c3...",
  "settlement_transaction_id":    "KESF-20260419-01HW9DQR...",
  "release_id":                   "REL-20260419T181244Z-01HW9DQR",
  "compliance_certificate_number":"CC-20260419-01HW9DQR-UUID",
  "pid_primary":                  "PID-P-01HW9DQR",
  "pid_secondary":                "PID-S-01HW9DQR",
  "verification_hash":            "d4e5f6..."
}
```

## 6. Security & Compliance

Security in PayLockX is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged initiation without valid signer certificate | InvisibleForceValidator refuses invalid certs; 15-minute lifetime; chain walked to KoreID intermediate. |
| Tampering | Schema-drift payload injection | Strict JSON-schema with unknown-field rejection; PoW requirement for rejection votes; hybrid ECDSA+Dilithium-3 signatures. |
| Repudiation | Signer denies approval | Every approval is LICK-signed; 300s transaction envelope; four-signatory notarisation for release notes. |
| Information Disclosure | Trace-pack leakage outside persona | Trace packs are persona-scoped; PDF delivery behind KoreID; release codes required for consumption. |
| Denial of Service | Rate-limit exhaustion by malicious vault | 10 × required_signers per hour cap; 24-hour freeze on breach; per-vault quota architectural. |
| Elevation of Privilege | Quorum bypass via certificate reuse | InvisibleForceValidator replay-cache on (cert-serial, envelope-hash); bypass architecturally impossible. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 + RSA-4096 dual-floor
- ECDSA + Dilithium-3 hybrid signatures
- SHA3-256 PoW (0000 difficulty) for rejection
- LICK HSM for all signing keys
- KoreChain double-anchor on every terminal state

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 pacs.008 | High-value payment instruction format |
| SWIFT MT103 / MT202COV | Legacy high-value formats |
| FIPS 140-3 Level 3 | LICK HSM backing |
| FATF Recommendation 16 | Travel rule for cross-border transfers |
| OFAC / EU / UN / UK | Continuous sanctions screening |

### 6.4 Fail-Closed Posture

PayLockX is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

PayLockX is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Initiation to first signature p95 | ≤ 5 s | cold path |
| Quorum collection p95 | ≤ 60 s | two-signer quorum |
| Execution p95 | ≤ 300 s | transaction envelope cap |
| Trace-pack assembly p95 | ≤ 3 s | composite traces |
| PDF pack delivery p95 | ≤ 8 s | post-execution |

### 7.2 Runbook Triggers

- **Initiation rate-limit breach.** Apply 24h freeze, engage PayLockX supervisor, open Sentinel CRIT.
- **Quorum timeout.** Auto-expire transaction, preserve envelope, engage operator for re-initiation.
- **Trace-pack failure.** Engage trace supervisor, preserve transaction state, regenerate from signed source.
- **Forced-credit dual-control.** Require secondary operator + Governor signature; preserve evidence; commit to KoreChain.

### 7.3 Observability Surface

- Prometheus scrape (initiate_latency, quorum_latency, execute_latency, trace_assembly_latency).
- OTLP spans on every lifecycle event.
- Grafana dashboard `paylockx/transactions`.
- Rate-limit breach monitor.
- Release-code emission trace.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Initiation | Signed initiation envelope |
| Approval | LICK-signed approval per signer |
| Execution | Signed execution envelope + rail dispatch receipt |
| Trace pack | Four-trace composite + release codes |
| PDF pack | Kore Collective template pack with stamp |

## 8. Deployment Footprint

The production footprint of PayLockX is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — paylockx namespace |
| Namespace | paylockx-prod |
| Runtime | FastAPI (Python 3.12) + .NET 10 adapter |
| Container image | kmsacr.azurecr.io/paylockx:v1.0.0-g165e612ab039 |
| Replica topology | 8 engines + 4 validator + 4 trace |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

PayLockX holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | High-value initiation |
| KoreID | Signer persona certs |
| LICK | HSM signing + PoW + hybrid |
| KoreVault | PayLockXLock |
| KoreOrchestrator | Rail-decision |
| Hummingbird | Behavioural score |
| Sentinel | Enforcement state |
| KoreTreasury | Exposure envelope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| GBCC | SWIFT/RTGS dispatch |
| KoreSettlement | Finality |
| KoreBridge | Crypto leg where applicable |
| KoreChain | Trace-pack anchor |
| OmniView | Transaction tier feed |
| KorePulse | Transaction signals |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of PayLockX. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Multi-Signature | A standing sovereign commitment of PayLockX — quorum-gated release. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Thread-Aware Locks | A standing sovereign commitment of PayLockX — concurrency-safe vault. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Trace Pack | A standing sovereign commitment of PayLockX — comprehensive evidence bundle. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Pre-Flight Gates | A standing sovereign commitment of PayLockX — sanctions · policy · limit. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Execution | A standing sovereign commitment of PayLockX — all-or-nothing payment. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Post-Trade Evidence | A standing sovereign commitment of PayLockX — per-leg receipts. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Arm | A declared step in the canonical operational flow of PayLockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Lock | A declared step in the canonical operational flow of PayLockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of PayLockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of PayLockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of PayLockX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within PayLockX. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to LICK | A versioned, signed, policy-bound interface with LICK. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by PayLockX falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in PayLockX is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

PayLockX is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

PayLockX operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by PayLockX produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'paylockx' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by PayLockX in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged initiation without valid signer certificate

**Adversary intent.** An actor attempts the following against PayLockX: forged initiation without valid signer certificate. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** InvisibleForceValidator refuses invalid certs; 15-minute lifetime; chain walked to KoreID intermediate.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paylockx.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Schema-drift payload injection

**Adversary intent.** An actor attempts the following against PayLockX: schema-drift payload injection. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Strict JSON-schema with unknown-field rejection; PoW requirement for rejection votes; hybrid ECDSA+Dilithium-3 signatures.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paylockx.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies approval

**Adversary intent.** An actor attempts the following against PayLockX: signer denies approval. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every approval is LICK-signed; 300s transaction envelope; four-signatory notarisation for release notes.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paylockx.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing PayLockX from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in PayLockX. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to PayLockX over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Arm.**

PayLockX performs the `arm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Lock.**

PayLockX performs the `lock` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Authorise.**

PayLockX performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Execute.**

PayLockX performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Evidence.**

PayLockX performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for PayLockX are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PLX-01 | Quorum bypass via cert reuse | Catastrophic | InvisibleForceValidator replay cache + binding; residual Low. |
| RR-PLX-02 | Rate-limit exhaustion | High | 10× required-signers per hour cap + 24h freeze; residual Low. |
| RR-PLX-03 | Trace-pack gap | High | Regeneration + signed source; residual Low. |
| RR-PLX-04 | Forced-credit abuse | Catastrophic | Dual-control + Governor + Kore Society Sovereign DAO Cooperative; residual Low. |
| RR-PLX-05 | PDF pack tampering | Medium | Template-signed + release-code triplet; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Signatures | Multi-party | quorum-gated |
| Value Band | Ultra-high | sovereign-tier |
| Trace Pack | Comprehensive | per-leg receipts |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 pacs.008.001.10 — High-value payments
- SWIFT MT103 / MT202COV — Legacy high-value formats
- FIPS 140-3 Level 3 — HSM
- FATF Recommendation 16 — Travel rule
- KoreNet / PayLockX internal: `backend/app/main.py` (FastAPI KOREVAULT ENGINE), `VaultTransactionProcessor`, `InvisibleForceValidator`, `TraceGenerators`, `GlobalFinancialGateway`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-018.*
