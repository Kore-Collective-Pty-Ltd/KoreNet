# KoreVaultDAO — KoreVault DAO — sovereign tokenisation, membership, proposals, voting and Web3 financial vault primitives

**Publication.** KN-WP-109 · Core Platform · DAO Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreVaultDAO is the sovereign decentralised-autonomous-organisation
primitive of the Kore Nation. It is the single module authorised to
form a DAO inside the platform, to enrol or remove members under a
sovereign roster envelope, to author and vote on proposals against the
DAO's governance policy, to execute a quorum-passed proposal through
the DAO's execution surface, and to tokenise a real-world asset under
the DAO's custody. Every DAO carries a KoreID-bound member roster, a
policy envelope naming quorum thresholds and voting rules, and a
lifecycle state (FORMED / ACTIVE / PAUSED / DISSOLVED) that is
authoritative across the platform. No DAO action may occur outside
KoreVaultDAO; external calls are refused at the DAO boundary.

Proposal and voting discipline is the operational heart of the module.
A proposal carries a canonical envelope — proposal type, target DAO,
payload, proposer KoreID, voting window, quorum threshold, execution
surface. Votes are signed, per-member, and appended to the proposal's
vote record; the vote record is anchored on KoreChain on every
material state change (open, quorum-reached, passed, failed, executed).
Execution runs only when the quorum is met, the voting window has
elapsed, and the DAO's policy envelope admits execution under the
target of the proposal. A proposal whose execution path breaches the
DAO's envelope is refused and surfaced to Sentinel.

KoreVaultDAO is paired with KoreVault (key custody), KoreID (member
identity), KoreChain (anchoring), KoreLedger (on-platform posting),
Tokenisation Pipeline (RWA path), SmartContracts (Web3 vault
primitives), Sentinel (incident escalation) and Regulatory Gateway
(disclosure lens). It operates under the Kore Society Sovereign DAO
Cooperative's DAO-primitive mandate, with the Sovereign Operator
accountable for roster integrity, governance discipline and execution
fidelity.

Dissolution is a first-class authority. A DAO is dissolved only under
a quorum-signed dissolution envelope that names the reason, the asset
disposition plan, the member-notification log and the final anchor
block; the dissolution is anchored on KoreChain and the DAO enters the
retired-state lens. Tokenised assets under a dissolving DAO are either
transferred to a successor DAO under a signed transfer envelope or
returned to the origin custodian under the disposition plan.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreVaultDAO inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreVaultDAO operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreVaultDAO carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| DAO-Scoped Membership | Every member bound to a sovereign DAO |
| Proposal Quorum Discipline | Proposals execute only on quorum-pass |
| On-Ledger Voting | Every vote anchored on KoreChain |
| Tokenisation Surface | Real-world assets tokenised under DAO custody |
| Web3 Vault Primitives | Smart-contract vaults under DAO quorum |
| Membership Transfer Authority | Explicit transfer path with LICK seal |
| Dissolution Envelope | Governance-gated dissolution with reason |

## 3. Scope & Positioning

**KoreVaultDAO is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | DAO-Scoped Membership, Proposal Quorum Discipline, On-Ledger Voting, Tokenisation Surface, Web3 Vault Primitives, Membership Transfer Authority, Dissolution Envelope |
| Primary flow | Form → Enrol → Propose → Vote → Execute |
| Upstream dependencies (authoritative sources) | KoreVault, KoreID, Tokenization Pipeline, SmartContracts, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, Sentinel, OmniView, RegulatoryGateway, PaymentFinality |
| Regulatory classification | MiCA Title II / III, Wyoming DAO LLC Act, POPIA / GDPR Article 5 |

**KoreVaultDAO is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreVaultDAO is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreVaultDAOService

**Role.** Authoritative DAO orchestrator.

Admits DAO form / member / proposal / vote / execute / dissolve operations. Lives in `KoreVaultDAO.Module/Services/KoreVaultDAOService.cs`.

### 4.2 DAORegistry

**Role.** DAO-scope anchor.

Maintains the canonical registry of sovereign DAOs, their policy envelopes, their member rosters and their lifecycle state (FORMED / ACTIVE / PAUSED / DISSOLVED).

### 4.3 MembershipEngine

**Role.** Roster manager.

Admits member add / remove / transfer operations under the DAO policy; emits roster deltas as anchored envelopes; refuses roster moves that would breach policy.

### 4.4 ProposalComposer

**Role.** Proposal-envelope builder.

Composes the proposal envelope — type, target DAO, payload, voting window, quorum threshold, execution surface — and seals it with LICK.

### 4.5 VotingEngine

**Role.** Per-member vote collector.

Collects member votes under KoreID-bound signatures, appends them to the proposal's vote record, and anchors state changes (open, quorum-reached, passed/failed, executed) on KoreChain.

### 4.6 ExecutionAuthority

**Role.** Passed-proposal executor.

Executes a quorum-passed proposal against the declared execution surface; refuses to execute if the execution path breaches the DAO's policy envelope.

### 4.7 AssetTokenizationService

**Role.** RWA tokenisation surface.

Tokenises real-world assets under DAO custody through the Tokenisation Pipeline; every tokenisation is bound to a DAO proposal and a KoreVault-retained asset envelope.

### 4.8 Web3FinancialVaultService

**Role.** Smart-contract vault surface.

Operates the DAO's on-chain financial vault primitives under the DAO's quorum policy; every vault call is LICK-sealed and anchored.

### 4.9 DissolutionAuthority

**Role.** Sovereign dissolution composer.

Composes a dissolution envelope (reason, asset disposition plan, member-notification log); anchors it on KoreChain; retires the DAO to the retired-state lens.

### 4.10 KoreVaultDAOGrpcService

**Role.** External gRPC surface.

Publishes the canonical DAO interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.99 Operational Flow

The canonical operational flow of KoreVaultDAO is:

**Form → Enrol → Propose → Vote → Execute**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreVaultDAO exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Create a proposal (gRPC)

```proto
rpc CreateProposal(ProposalRequest) returns (ProposalReceipt);

message ProposalRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string dao_id = 2;
  string proposer_kid = 3;
  string proposal_type = 4;        // MEMBERSHIP | TREASURY | TOKENISATION | POLICY | DISSOLUTION
  bytes payload = 5;
  int32 quorum_threshold_bps = 6;  // basis points of voting power
  google.protobuf.Timestamp voting_closes_at = 7;
  string execution_surface = 8;    // target module + method identifier
}

message ProposalReceipt {
  string uetr = 1;
  string proposal_id = 2;
  ProposalState state = 3;         // OPEN | QUORUM_REACHED | PASSED | FAILED | EXECUTED
  string anchor_block = 4;
}
```

### 5.2 Cast a vote (JSON)

```json
POST /v1/korevaultdao/vote
Authorization: Bearer <member-koreid-token>

{
  "dao_id": "dao_kore_treasury_001",
  "proposal_id": "prop_2026q2_3c8e5a4d6f91",
  "member_kid": "kid:dao_member_c",
  "choice": "FOR",
  "voting_power_bps": 425,
  "lick_signature": "0x6a4e7b2c8f1d5a3e9c0b4d6f8a7e2c1b5d3a9f0e4c7b2a8d6f1e3c5b7a9d0f2e"
}
```

### 5.3 Dissolve a DAO (CLI)

```bash
korevaultdao dissolve \
    --dao dao_kore_treasury_001 \
    --reason 'mandate-completed 2026-04-19; successor dao dao_kore_treasury_002 onboarded' \
    --disposition-plan /var/evidence/korevaultdao/disposition-plan.json \
    --quorum-signers kid:dao_ops_a,kid:dao_ops_b,kid:treasury_lead
```

## 6. Security & Compliance

Security in KoreVaultDAO is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated DAO member | Every member is a KoreID-bound identity; unbound member claims are refused by MembershipEngine. |
| Tampering | Altered proposal envelope in flight | Envelope hash is anchored on proposal admission and re-verified at every subsequent state change. |
| Repudiation | Member denies a signed vote | Every vote carries a KoreID signature, a LICK seal and a KoreChain anchor; repudiation cannot stand against the anchor. |
| Information Disclosure | Leak of DAO policy envelope | Policy material scoped per DAO lens; cross-lens reads denied by ULL entitlement. |
| Denial of Service | Proposal spam against a DAO | Proposal admission rate-limited per member per window; excess shed before envelope composition. |
| Elevation of Privilege | Execution outside policy envelope | ExecutionAuthority fail-closed on policy breach; refused-packet retained; Sentinel escalation. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on proposal / vote / execution
- BLS threshold signatures on DAO quorum seals
- SHA-256 canonical hash on every DAO event anchored on KoreChain
- TLS 1.3 mutual authentication on every DAO gRPC channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA Title II / III | Crypto-asset service-provider regime |
| Wyoming DAO LLC Act | Legal personhood of on-chain DAOs |
| POPIA / GDPR Article 5 | Personal-data minimisation in member rosters |
| ISO 27001 Annex A.9 / A.18 | Access control and compliance |
| SOC 2 Type II | Governance integrity and audit trail |

### 6.4 Fail-Closed Posture

KoreVaultDAO is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreVaultDAO is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Proposal execution latency p95 | ≤ 10 s | quorum-pass → execution |
| Vote anchor integrity | 100% | every vote anchored on KoreChain |
| Membership drift | 0 | no silent roster change |
| Tokenisation round-trip p95 | ≤ 12 s | proposal-approved → token-minted |
| Dissolution envelope completeness | 100% | every dissolution carries full artefacts |

### 7.2 Runbook Triggers

- **Proposal quorum expiry.** Voting window closes without quorum; proposal fails; proposer notified; historical vote record retained; re-proposal path available.
- **Execution policy breach.** Execution path breaches DAO envelope; ExecutionAuthority refuses; DAO quorum paged; alternative execution surface considered.
- **Member removal dispute.** Removal contested by the affected member; removal paused; Sentinel incident opened; adjudication by DAO quorum under the policy envelope.
- **Dissolution request.** DAO quorum submits dissolution; DissolutionAuthority composes envelope; assets transferred per disposition plan; members notified; DAO anchored into retired-state lens.

### 7.3 Observability Surface

- KorePulse signals: `kvdao.formed`, `kvdao.proposed`, `kvdao.voted`, `kvdao.passed`, `kvdao.executed`, `kvdao.dissolved`.
- Metrics: `execution_latency_ms`, `vote_anchor_rate`, `roster_drift_count`, `tokenisation_latency_ms`, `dissolution_completeness_pct`.
- Traces: form → enrol → propose → vote → execute → anchor → dissolve.
- Dashboards: DAO Funnel, Proposal Register, Vote Ledger, Tokenisation History.
- Per-DAO UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-DAO formation envelope | KoreVault retention + KoreChain anchor |
| Per-proposal envelope | LICK-sealed artefact |
| Per-vote record | KoreID-bound signed entry |
| Per-dissolution envelope | Sovereign disposition plan |

## 8. Deployment Footprint

The production footprint of KoreVaultDAO is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korevaultdao namespace |
| Namespace | korevaultdao-prod |
| Runtime | .NET 10 (`KoreVaultDAO.Module.csproj`) + gRPC + Web3 adapters |
| Container image | kmsacr.azurecr.io/korevaultdao:v1.0.0-g08034b5abfc0 |
| Replica topology | 4 dao-admin / 6 proposal / 8 vote / 4 execute / 2 tokenise / 2 dissolve / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for DAO quorum signing |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreVaultDAO holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | DAO key custody |
| KoreID | Member persona identity |
| Tokenization Pipeline | RWA tokenisation feed |
| SmartContracts | Web3 vault primitives |
| LICK | Envelope sealer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | DAO posting |
| KoreChain | DAO lifecycle anchor |
| Sentinel | Incident escalation on dispute |
| OmniView | DAO badge surface |
| RegulatoryGateway | DAO disclosure lens |
| PaymentFinality | Execution crystallisation |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreVaultDAO. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| DAO-Scoped Membership | A standing sovereign commitment of KoreVaultDAO — every member bound to a sovereign dao. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Proposal Quorum Discipline | A standing sovereign commitment of KoreVaultDAO — proposals execute only on quorum-pass. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| On-Ledger Voting | A standing sovereign commitment of KoreVaultDAO — every vote anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tokenisation Surface | A standing sovereign commitment of KoreVaultDAO — real-world assets tokenised under dao custody. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Web3 Vault Primitives | A standing sovereign commitment of KoreVaultDAO — smart-contract vaults under dao quorum. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Membership Transfer Authority | A standing sovereign commitment of KoreVaultDAO — explicit transfer path with lick seal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dissolution Envelope | A standing sovereign commitment of KoreVaultDAO — governance-gated dissolution with reason. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Form | A declared step in the canonical operational flow of KoreVaultDAO. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Enrol | A declared step in the canonical operational flow of KoreVaultDAO. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Propose | A declared step in the canonical operational flow of KoreVaultDAO. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Vote | A declared step in the canonical operational flow of KoreVaultDAO. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of KoreVaultDAO. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreVaultDAO. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreVaultDAO falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreVaultDAO is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreVaultDAO is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreVaultDAO operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreVaultDAO produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korevaultdao' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreVaultDAO in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated DAO member

**Adversary intent.** An actor attempts the following against KoreVaultDAO: fabricated dao member. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every member is a KoreID-bound identity; unbound member claims are refused by MembershipEngine.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevaultdao.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered proposal envelope in flight

**Adversary intent.** An actor attempts the following against KoreVaultDAO: altered proposal envelope in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope hash is anchored on proposal admission and re-verified at every subsequent state change.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevaultdao.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Member denies a signed vote

**Adversary intent.** An actor attempts the following against KoreVaultDAO: member denies a signed vote. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every vote carries a KoreID signature, a LICK seal and a KoreChain anchor; repudiation cannot stand against the anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevaultdao.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreVaultDAO from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreVaultDAO. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreVaultDAO over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Form.**

KoreVaultDAO performs the `form` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Enrol.**

KoreVaultDAO performs the `enrol` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Propose.**

KoreVaultDAO performs the `propose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Vote.**

KoreVaultDAO performs the `vote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Execute.**

KoreVaultDAO performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreVaultDAO are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KVDAO-01 | Silent roster drift | Catastrophic | MembershipEngine anchored delta + KoreChain diff monitor + Sentinel escalation; residual Low. |
| RR-KVDAO-02 | Execution outside policy envelope | Catastrophic | ExecutionAuthority fail-closed + refused-packet retention + Sentinel escalation; residual Low. |
| RR-KVDAO-03 | Proposal spam | Medium | Per-member rate-limit + governance review on abusive patterns; residual Low. |
| RR-KVDAO-04 | Dissolution without disposition plan | High | DissolutionAuthority fail-closed + full-artefact requirement + KoreChain anchor; residual Low. |
| RR-KVDAO-05 | Smart-contract-vault bug | High | Formal-verification gate + staged rollout + on-chain monitoring + circuit-breaker; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Proposal execution latency p95 | ≤ 10 s | quorum-pass → execution |
| Vote anchor integrity | 100% | every vote anchored on KoreChain |
| Membership drift | 0 | no silent roster change |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA Title II / III — Crypto-asset service-provider regime
- Wyoming DAO LLC Act — Legal personhood of on-chain DAOs
- POPIA / GDPR Article 5 — Personal-data minimisation in member rosters
- ISO 27001 Annex A.9 / A.18 — Access control and compliance
- SOC 2 Type II — Governance integrity and audit trail
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `KoreVaultDAO.Module/Services/KoreVaultDAOService.cs`
- KoreNet internal: `KoreVaultDAO.Module/Services/AssetTokenizationService.cs`
- KoreNet internal: `KoreVaultDAO.Module/Services/Web3FinancialVaultService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-109.*
