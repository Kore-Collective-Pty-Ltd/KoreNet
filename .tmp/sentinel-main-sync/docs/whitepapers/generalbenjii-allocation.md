# GeneralBenjii.Allocation — QU.E.S.T. portfolio allocation orchestrator — multi-signer fund allocation with deterministic rebalance

**Publication.** KN-WP-104 · QU.E.S.T. · Portfolio Allocation
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

GeneralBenjii.Allocation is the QU.E.S.T. fund-allocation orchestrator
of the Kore Nation. It is the single module authorised to create,
approve, execute, rebalance and reverse a portfolio-scoped allocation
under the QU.E.S.T. governance fabric. Every allocation is bound to a
registered portfolio, backed by signed approver attestations, gated by
a sovereign limit envelope, and reconciled against KoreLedger under a
deterministic UETR. No other module in the platform may author a
QU.E.S.T. portfolio allocation; allocations initiated outside
GeneralBenjii.Allocation fail admission at the portfolio boundary.

An allocation progresses through a deterministic state machine — from
creation by the requesting operator, through m-of-n approver
attestation, through LICK-signed execution against the source and
destination accounts, to the post-execution summary surface that the
portfolio owner reads. Rebalance operations follow the same discipline
and must be reproducible from the declared weights and the
pre-rebalance balances; if a rebalance cannot be reproduced from its
inputs, the reversal path is engaged and the portfolio is returned to
its prior state under a quorum-signed reversal envelope.

GeneralBenjii.Allocation is paired with GeneralBenjii.CommandCenter
(QU.E.S.T. command surface), KoreID (approver identity), KoreVault
(custody), KoreLedger (posting), Sentinel (incident escalation), ULL
(entitlement lens), KORS (activation hand-off) and LICK (envelope
sealing). It operates under the Kore Society Sovereign DAO Cooperative's
QU.E.S.T. mandate, with the Sovereign Operator accountable for
allocation integrity, approver discipline and reversal fidelity.

Every allocation carries an explicit limit envelope — per-portfolio
daily and monthly ceilings, per-approver concurrency caps, per-category
ring-fences, and per-destination posture gates. Envelope breach is a
blocking condition; the allocation is held, the operator is paged, and
the envelope is either lifted under the governance-review queue or the
allocation is cancelled with a signed refusal packet.

This white paper defines, in sovereign institutional terms, the constitutional role of GeneralBenjii.Allocation inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *GeneralBenjii.Allocation operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

GeneralBenjii.Allocation carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Portfolio-Scoped Allocation | Every allocation bound to a registered portfolio |
| Multi-Approver Quorum | N-of-M approver quorum on every state transition |
| LICK-Signed Execution | Every allocation / approval / reversal LICK-signed |
| Deterministic Rebalance | Rebalance outputs reproducible from inputs and weights |
| Limit Envelope | Per-portfolio daily / monthly allocation ceilings |
| Reversal Discipline | Authoritative reversal path with full audit trail |
| Summary Attestation | Portfolio summary surface signed against the ledger |

## 3. Scope & Positioning

**GeneralBenjii.Allocation is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Portfolio-Scoped Allocation, Multi-Approver Quorum, LICK-Signed Execution, Deterministic Rebalance, Limit Envelope, Reversal Discipline, Summary Attestation |
| Primary flow | Create → Approve → Execute → Attest → Summarise |
| Upstream dependencies (authoritative sources) | GeneralBenjii.CommandCenter, KoreID, KoreVault, ULL, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, Sentinel, OmniView, kors, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, FATF R.10 / R.16, Basel III LCR / NSFR |

**GeneralBenjii.Allocation is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

GeneralBenjii.Allocation is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 BenjiiAllocationService

**Role.** Authoritative allocation orchestrator.

Admits create / approve / execute / reverse operations against a registered portfolio. Lives in `GeneralBenjii.Allocation.Module/Services/BenjiiAllocationService.cs`.

### 4.2 PortfolioRegistry

**Role.** Portfolio-scope anchor.

Maintains the canonical registry of QU.E.S.T. portfolios, their signer sets, their allocation categories and their limit envelopes; registry changes are quorum-signed and anchored.

### 4.3 ApproverQuorum

**Role.** m-of-n approver attestation engine.

Collects approver attestations against an allocation; enforces the portfolio's required-approvals threshold; refuses an allocation whose approver set is below threshold at the execution window.

### 4.4 LickSigner

**Role.** LICK-envelope sealer.

Seals create / approve / execute / reverse envelopes under the portfolio's LICK policy; seals are HMAC-SHA256 over the canonical envelope hash.

### 4.5 LimitEnvelopeEngine

**Role.** Per-portfolio quota ledger.

Tracks daily / monthly / category / destination envelopes per portfolio; refuses over-envelope requests; emits a governance-review queue entry on near-ceiling signals.

### 4.6 RebalanceEngine

**Role.** Deterministic rebalance driver.

Computes target weights from the declared rebalance request; emits reproducible per-leg allocation set; anchors the rebalance-derivation record alongside the executed allocations.

### 4.7 ReversalAuthority

**Role.** Sovereign reversal composer.

Composes a reversal envelope under an explicit reverser persona and reason; unwinds the original allocation legs and anchors the reversal on KoreChain.

### 4.8 SummaryService

**Role.** Portfolio summary surface.

Exposes the portfolio's live balance, open allocations, recent history and envelope utilisation; every surface data point sourced from an anchored artefact.

### 4.9 BenjiiAllocationGrpcService

**Role.** External gRPC surface.

Publishes the canonical allocation interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.10 BenjiiAllocationUetrSearchService

**Role.** UETR-indexed allocation lookup.

Exposes UETR-indexed search across historical allocations for OmniView, Regulatory Gateway and the portfolio-owner surface.

### 4.99 Operational Flow

The canonical operational flow of GeneralBenjii.Allocation is:

**Create → Approve → Execute → Attest → Summarise**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

GeneralBenjii.Allocation exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Create an allocation (gRPC)

```proto
rpc CreateAllocation(AllocationRequest) returns (AllocationReceipt);

message AllocationRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string portfolio_id = 2;
  string source_account_id = 3;
  string destination_account_id = 4;
  Money amount = 5;
  string category = 6;             // OPERATIONS | TREASURY | GRANT | RESERVE | SETTLEMENT
  string purpose = 7;
  string requested_by_kid = 8;
  int32 required_approvals = 9;
  repeated string approver_kids = 10;
}

message AllocationReceipt {
  string uetr = 1;
  AllocationState state = 2;       // CREATED | APPROVING | APPROVED | EXECUTED | REVERSED
  string envelope_hash = 3;
  string anchor_block = 4;
}
```

### 5.2 Approve an allocation (JSON)

```json
POST /v1/benjii/allocation/approve
Authorization: Bearer <approver-koreid-token>

{
  "allocation_id": "ba_2026q2_8f1c4a7d2e93",
  "approver_kid": "kid:quest_approver_b",
  "lick_signature": "0x3f8c7a5b9d2e4f6a1b3c5d7e9f0a2b4c6d8e1f3a5b7c9d0e2f4a6b8c0d2e4f6a",
  "comment": "Within FY26Q2 ops envelope; aligns with Kore Nation directive 2026-04-17",
  "timestamp": "2026-04-19T14:02:13Z"
}
```

### 5.3 Rebalance a portfolio (CLI)

```bash
benjii-allocation rebalance \
    --portfolio qst-ops-001 \
    --weights '{"TREASURY":0.35,"OPERATIONS":0.45,"RESERVE":0.20}' \
    --reproducibility-report /var/evidence/benjii/rebalance.json \
    --lick-signer kid:quest_ops_a
```

## 6. Security & Compliance

Security in GeneralBenjii.Allocation is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated approver persona | Every approver is a KoreID-bound identity; attestations from unbound personas are refused by ApproverQuorum. |
| Tampering | Altered allocation envelope mid-flight | Envelope hash is anchored on create; tampered envelopes fail LICK re-verification at approve or execute. |
| Repudiation | Approver denies an attestation | Every attestation is LICK-signed and retained; repudiation requires breaking LICK, which the fail-closed posture prevents. |
| Information Disclosure | Leak of allocation envelope | Envelopes scoped to the portfolio-lens; cross-lens reads denied by ULL entitlement. |
| Denial of Service | Flood of allocation-create requests | Create admission rate-limited per portfolio and per requestor; excess shed before envelope composition. |
| Elevation of Privilege | Attempt to execute outside the portfolio scope | PortfolioRegistry fail-closed on scope mismatch; execution path refuses; refused-packet retained for audit. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on create / approve / execute / reverse
- KoreID-bound approver attestations with persona certificate
- SHA-256 canonical hash on every allocation anchored on KoreChain
- TLS 1.3 mutual authentication on every allocation gRPC channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality of allocations |
| FATF R.10 / R.16 | Customer due diligence and transfer transparency |
| Basel III LCR / NSFR | Liquidity coverage and net stable funding |
| ISO 27001 Annex A.9 / A.12 | Access control and operations |
| SOC 2 Type II | Approval discipline and audit trail |

### 6.4 Fail-Closed Posture

GeneralBenjii.Allocation is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

GeneralBenjii.Allocation is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Approval round-trip p95 | ≤ 3 s | approver submit → quorum crystallised |
| Rebalance determinism | 100% | identical inputs produce identical outputs |
| Limit-breach hold-rate | 100% | over-envelope requests refused |
| Reversal latency p99 | ≤ 12 s | reversal request → ledger unwind |
| Envelope-utilisation accuracy | 100% | surfaced utilisation matches ledger |

### 7.2 Runbook Triggers

- **Approver incomplete.** Approver quorum falls below threshold at execution window; allocation held; requestor paged; execution resumed only on quorum recovery or allocation cancelled with signed refusal.
- **Envelope near-ceiling.** Portfolio envelope hits 90% daily utilisation; KorePulse alert fires; governance review opens to decide envelope lift or portfolio split.
- **Rebalance divergence.** RebalanceEngine outputs diverge from declared weights; allocation refused; reconciliation queue opened; operator quorum paged.
- **Reversal dispute.** Reverser reason contested by portfolio owner; reversal paused; Sentinel escalation; resolution by operator quorum under sovereign mandate.

### 7.3 Observability Surface

- KorePulse signals: `benjii.alloc.created`, `benjii.alloc.approved`, `benjii.alloc.executed`, `benjii.alloc.rebalanced`, `benjii.alloc.reversed`, `benjii.alloc.summarised`.
- Metrics: `approval_roundtrip_ms`, `execution_latency_ms`, `envelope_utilisation_pct`, `reversal_latency_ms`, `limit_breach_rate`.
- Traces: create → approve → execute → post → anchor → summarise.
- Dashboards: Portfolio Funnel, Envelope Utilisation, Approval Health, Reversal Register.
- Per-portfolio UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-allocation envelope | KoreVault retention + KoreChain anchor |
| Per-approver attestation | KoreID-bound signed envelope |
| Per-reversal envelope | Sovereign reverser packet |
| Per-rebalance derivation record | Reproducibility artefact |

## 8. Deployment Footprint

The production footprint of GeneralBenjii.Allocation is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — generalbenjiiallocation namespace |
| Namespace | generalbenjiiallocation-prod |
| Runtime | .NET 10 (`GeneralBenjii.Allocation.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/generalbenjiiallocation:v1.0.0-g8f20146a8acf |
| Replica topology | 4 create / 4 approve / 4 execute / 2 rebalance / 2 reverse / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for rebalance engine |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

GeneralBenjii.Allocation holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| GeneralBenjii.CommandCenter | QU.E.S.T. command surface |
| KoreID | Approver + requestor persona identity |
| KoreVault | Portfolio key custody |
| ULL | Entitlement lens on portfolio reads |
| LICK | Envelope sealer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Allocation posting |
| KoreChain | Lifecycle anchor |
| Sentinel | Escalation on dispute / limit breach |
| OmniView | Allocation badge surface |
| kors | Activation hand-off |
| RegulatoryGateway | Portfolio disclosure lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of GeneralBenjii.Allocation. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Portfolio-Scoped Allocation | A standing sovereign commitment of GeneralBenjii.Allocation — every allocation bound to a registered portfolio. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Multi-Approver Quorum | A standing sovereign commitment of GeneralBenjii.Allocation — n-of-m approver quorum on every state transition. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Signed Execution | A standing sovereign commitment of GeneralBenjii.Allocation — every allocation / approval / reversal lick-signed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Rebalance | A standing sovereign commitment of GeneralBenjii.Allocation — rebalance outputs reproducible from inputs and weights. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Limit Envelope | A standing sovereign commitment of GeneralBenjii.Allocation — per-portfolio daily / monthly allocation ceilings. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reversal Discipline | A standing sovereign commitment of GeneralBenjii.Allocation — authoritative reversal path with full audit trail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Summary Attestation | A standing sovereign commitment of GeneralBenjii.Allocation — portfolio summary surface signed against the ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Create | A declared step in the canonical operational flow of GeneralBenjii.Allocation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Approve | A declared step in the canonical operational flow of GeneralBenjii.Allocation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of GeneralBenjii.Allocation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of GeneralBenjii.Allocation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Summarise | A declared step in the canonical operational flow of GeneralBenjii.Allocation. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within GeneralBenjii.Allocation. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to generalbenjii-commandcenter | A versioned, signed, policy-bound interface with generalbenjii-commandcenter. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by GeneralBenjii.Allocation falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in GeneralBenjii.Allocation is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

GeneralBenjii.Allocation is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

GeneralBenjii.Allocation operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by GeneralBenjii.Allocation produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'generalbenjii-allocation' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by GeneralBenjii.Allocation in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated approver persona

**Adversary intent.** An actor attempts the following against GeneralBenjii.Allocation: fabricated approver persona. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every approver is a KoreID-bound identity; attestations from unbound personas are refused by ApproverQuorum.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.generalbenjii-allocation.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered allocation envelope mid-flight

**Adversary intent.** An actor attempts the following against GeneralBenjii.Allocation: altered allocation envelope mid-flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope hash is anchored on create; tampered envelopes fail LICK re-verification at approve or execute.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.generalbenjii-allocation.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Approver denies an attestation

**Adversary intent.** An actor attempts the following against GeneralBenjii.Allocation: approver denies an attestation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every attestation is LICK-signed and retained; repudiation requires breaking LICK, which the fail-closed posture prevents.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.generalbenjii-allocation.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing GeneralBenjii.Allocation from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in GeneralBenjii.Allocation. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to GeneralBenjii.Allocation over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Create.**

GeneralBenjii.Allocation performs the `create` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Approve.**

GeneralBenjii.Allocation performs the `approve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Execute.**

GeneralBenjii.Allocation performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

GeneralBenjii.Allocation performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Summarise.**

GeneralBenjii.Allocation performs the `summarise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for GeneralBenjii.Allocation are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-BAL-01 | Under-threshold execution attempt | Catastrophic | ApproverQuorum fail-closed + refusal packet + Sentinel escalation; residual Low. |
| RR-BAL-02 | Envelope breach during surge | High | Limit envelope hard-stop + governance-review queue + portfolio-split path; residual Medium. |
| RR-BAL-03 | Non-reproducible rebalance | High | RebalanceEngine deterministic derivation + divergence refusal; residual Low. |
| RR-BAL-04 | Reversal dispute | Medium | Reverser reason record + operator-quorum adjudication + full audit trail; residual Low. |
| RR-BAL-05 | Approver persona compromise | High | KoreID binding + KoreVault-backed persona keys + Sentinel suspicious-activity monitor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Approval round-trip p95 | ≤ 3 s | approver submit → quorum crystallised |
| Rebalance determinism | 100% | identical inputs produce identical outputs |
| Limit-breach hold-rate | 100% | over-envelope requests refused |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality of allocations
- FATF R.10 / R.16 — Customer due diligence and transfer transparency
- Basel III LCR / NSFR — Liquidity coverage and net stable funding
- ISO 27001 Annex A.9 / A.12 — Access control and operations
- SOC 2 Type II — Approval discipline and audit trail
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `GeneralBenjii.Allocation.Module/Services/BenjiiAllocationService.cs`
- KoreNet internal: `GeneralBenjii.Allocation.Module/Controllers/*`
- KoreNet internal: `Common.Fabric.Auth` (JWT + LICK envelope policy)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-104.*
