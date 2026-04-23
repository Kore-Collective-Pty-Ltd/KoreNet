# NFT — Sovereign non-fungible token module — provenance-anchored minting, custody and disposition

**Publication.** KN-WP-106 · Core Platform · Token Primitive
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

NFT is the sovereign non-fungible token module of the Kore Nation. It
is the single module authorised to mint a non-fungible token inside the
platform, hold the minted token in sovereign custody, compose the
transfer envelope when custody moves between parties, distribute the
royalty leg on every transfer and crystallise the lifecycle transition
on KoreChain. Every NFT carries a provenance envelope — signed by the
minter, bound to a collection policy, anchored in KoreVault — that
names the asset class, the original custodian, the royalty schedule,
the transfer policy and the regulator-disclosure lens. An NFT minted
without a verifiable provenance envelope is refused; the refusal is
surfaced to Regulatory Gateway for review.

Transfer discipline is a central doctrine. An NFT transfer is admitted
only against a policy envelope that the target collection's quorum has
signed; the transfer engine checks the proposed custody move against
the collection's transfer policy (counterparty KoreID class, royalty
compliance, sanctions posture, jurisdictional envelope) and refuses
when any gate is breached. When the transfer is admitted, the royalty
leg is composed first — the royalty is distributed to the registered
recipients, each recipient leg is KoreChain-anchored, and only then is
the principal custody move posted to KoreLedger under the transfer
UETR.

NFT is paired with KoreVault (custody), KoreID (minter / counterparty
identity), KoreLedger (posting), KoreChain (anchoring), Tokenisation
Pipeline (composite asset / offering flow), Sentinel (incident
escalation), OmniView (lifecycle badges) and Regulatory Gateway
(disclosure lens). It operates under the Kore Society Sovereign DAO
Cooperative's token primitive mandate, with the Sovereign Operator
accountable for provenance integrity, transfer discipline and royalty
fidelity.

Per-collection governance is the mechanism by which minting policy,
transfer policy and royalty schedule are authored and revised. Each
collection carries a quorum of sovereign signers, a policy envelope
and a disclosure lens; revisions to any of these artefacts are LICK-
signed by the collection quorum, anchored on KoreChain, and surfaced
to OmniView before they take effect. No silent policy change is
admitted.

This white paper defines, in sovereign institutional terms, the constitutional role of NFT inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *NFT operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

NFT carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Provenance-Anchored Minting | Every mint bound to a signed provenance envelope |
| Sovereign Custody | KoreVault-backed custody of every NFT record |
| Transfer-Gate Discipline | Transfer admitted only against policy envelope |
| Royalty Surface | First-class royalty distribution on every transfer |
| Collection Governance | Per-collection quorum governing minting policy |
| KoreChain Anchoring | Every NFT lifecycle transition anchored |
| Regulator Disclosure Lens | Per-collection disclosure lens for regulators |

## 3. Scope & Positioning

**NFT is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Provenance-Anchored Minting, Sovereign Custody, Transfer-Gate Discipline, Royalty Surface, Collection Governance, KoreChain Anchoring, Regulator Disclosure Lens |
| Primary flow | Mint → Custody → Transfer → Royalty → Anchor |
| Upstream dependencies (authoritative sources) | KoreVault, KoreID, Tokenization Pipeline, Sentinel, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, RegulatoryGateway, OmniView, PaymentFinality |
| Regulatory classification | MiCA Title III, FATF R.15, POPIA / GDPR Article 5 |

**NFT is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

NFT is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 NFTService

**Role.** Authoritative NFT lifecycle orchestrator.

Admits mint / transfer / retire operations against a registered collection. Lives in `NFT.Module/Services/NFTService.cs`.

### 4.2 CollectionRegistry

**Role.** Policy-bearing collection index.

Maintains the canonical registry of sovereign NFT collections, their mint / transfer / royalty policies, their signer quora and their disclosure lenses.

### 4.3 ProvenanceComposer

**Role.** Mint-time provenance sealer.

Composes a canonical provenance envelope for every mint — minter KoreID, collection policy hash, asset-class attestation, anchor metadata — and seals it with LICK.

### 4.4 TransferAuthority

**Role.** Policy-gated transfer composer.

Admits a transfer only when the collection's transfer policy admits the custody move; composes the transfer envelope and fans the royalty leg out before the principal leg.

### 4.5 RoyaltyEngine

**Role.** Per-transfer royalty distributor.

Distributes the royalty amount to the registered recipients under the collection's royalty schedule; each recipient leg is KoreChain-anchored.

### 4.6 CustodyService

**Role.** KoreVault-backed custody surface.

Holds every NFT record under KoreVault with sovereign key material; exposes the custody surface to authorised consumers under ULL entitlement.

### 4.7 RetirementAuthority

**Role.** Retire / burn path composer.

Composes a retirement envelope under a quorum-signed mandate; anchors the retirement on KoreChain; removes the NFT from the live collection surface.

### 4.8 CollectionGovernance

**Role.** Per-collection policy-quorum surface.

Admits LICK-signed revisions to mint / transfer / royalty policy; anchors every revision; surfaces the policy-history ledger on OmniView.

### 4.9 NFTGrpcService

**Role.** External gRPC surface.

Publishes the canonical NFT interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.10 NFTLifecycleSearchService

**Role.** UETR-indexed NFT-event lookup.

Exposes UETR-indexed search across historical mints / transfers / retirements for OmniView and Regulatory Gateway.

### 4.99 Operational Flow

The canonical operational flow of NFT is:

**Mint → Custody → Transfer → Royalty → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

NFT exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Mint an NFT (gRPC)

```proto
rpc MintNFT(MintRequest) returns (MintReceipt);

message MintRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string collection_id = 2;
  string minter_kid = 3;
  string asset_class = 4;          // RWA_TRADE_DOC | MEDIA | MEMBERSHIP | SOVEREIGN_BADGE
  string asset_ref = 5;            // KoreVault-retained asset handle
  repeated RoyaltyLeg royalty_schedule = 6;
  string provenance_envelope_hash = 7;
}

message MintReceipt {
  string uetr = 1;
  string nft_id = 2;
  NFTState state = 3;              // MINTED | TRANSFERRED | RETIRED
  string anchor_block = 4;
}
```

### 5.2 Transfer an NFT (JSON)

```json
POST /v1/nft/transfer
Authorization: Bearer <owner-koreid-token>

{
  "nft_id": "nft_rwa_2026q2_8c1f4a7d",
  "from_kid": "kid:za_custodian_a",
  "to_kid": "kid:eu_investor_b",
  "sale_amount": {"currency": "USD", "value": 4500000},
  "royalty_schedule_hash": "0x7c3f8a2e1d9b5c4f6a8b0c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f",
  "transfer_policy_hash": "0x1e3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a"
}
```

### 5.3 Replay an NFT lifecycle (CLI)

```bash
nft replay-lifecycle \
    --nft nft_rwa_2026q2_8c1f4a7d \
    --from-anchor 0x4c9b5a7e2f8d1c3b6a0e9f4d7c2b5a8e1f3d6c9b \
    --report /var/evidence/nft/lifecycle.json
```

## 6. Security & Compliance

Security in NFT is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated mint provenance | Provenance envelope carries a canonical minter KoreID binding; unbound mints are refused by ProvenanceComposer. |
| Tampering | Altered transfer envelope in flight | Envelope hash is anchored on admission and re-verified before the principal leg posts. |
| Repudiation | Beneficiary denies a transfer | Every transfer is LICK-signed and KoreChain-anchored; repudiation cannot stand against the anchor. |
| Information Disclosure | Leak of collection policy | Policy material is scoped per collection lens; cross-lens reads denied by ULL entitlement. |
| Denial of Service | Mint flood against a collection | Mint admission is rate-limited per collection; excess shed before provenance sealing. |
| Elevation of Privilege | Transfer outside the collection's policy | TransferAuthority fail-closed on policy breach; refused-packet retained; Sentinel escalation. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on mint / transfer / retire
- KoreID-bound minter and counterparty signatures on every lifecycle event
- SHA-256 canonical hash on every NFT event anchored on KoreChain
- TLS 1.3 mutual authentication on every NFT gRPC channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA Title III | Crypto-asset issuance and trading |
| FATF R.15 | Virtual-asset service providers |
| POPIA / GDPR Article 5 | Lawfulness and minimisation of personal data |
| ISO 27001 Annex A.14 | Secure development and custody |
| SOC 2 Type II | Custody controls and audit trail |

### 6.4 Fail-Closed Posture

NFT is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

NFT is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Mint finality p95 | ≤ 8 s | mint submit → anchor crystallised |
| Royalty distribution integrity | 100% | every transfer distributes royalty |
| Collection-policy enforcement | 100% | mint refused on policy gap |
| Transfer latency p95 | ≤ 5 s | transfer submit → principal leg posted |
| Custody-drift detection | ≤ 60 s | custody record divergence surfaced |

### 7.2 Runbook Triggers

- **Provenance gap.** Mint request lacks a complete provenance envelope; mint refused; minter paged; collection governance quorum notified.
- **Transfer policy breach.** Transfer request breaches collection transfer policy; transfer held; counterparty paged; governance review opened.
- **Royalty recipient disabled.** A royalty recipient is disabled mid-transfer; royalty leg held; collection governance paged; resumption on recipient re-enable or policy amendment.
- **Retirement dispute.** Retirement contested by a collection member; retirement paused; Sentinel incident opened; adjudication by collection quorum.

### 7.3 Observability Surface

- KorePulse signals: `nft.minted`, `nft.transferred`, `nft.royalty_distributed`, `nft.retired`, `nft.anchored`, `nft.policy_revised`.
- Metrics: `mint_latency_ms`, `transfer_latency_ms`, `royalty_distribution_rate`, `policy_refusal_rate`, `custody_drift_detected`.
- Traces: mint → custody → transfer → royalty → anchor → retire.
- Dashboards: Collection Funnel, Royalty Ledger, Policy History, Custody Drift.
- Per-NFT UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-mint provenance envelope | KoreVault retention + KoreChain anchor |
| Per-transfer envelope | LICK-sealed artefact |
| Per-royalty leg record | Per-recipient anchored entry |
| Per-policy revision record | Collection-governance history |

## 8. Deployment Footprint

The production footprint of NFT is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — nft namespace |
| Namespace | nft-prod |
| Runtime | .NET 10 (`NFT.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/nft:v1.0.0-gb8cb100b1280 |
| Replica topology | 4 mint / 4 transfer / 4 royalty / 2 retire / 2 governance / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for transfer authority |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

NFT holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | Custody + key material |
| KoreID | Minter + counterparty identity |
| Tokenization Pipeline | RWA / composite issuance feed |
| Sentinel | Sanctions + incident escalation |
| LICK | Envelope sealer |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | NFT posting |
| KoreChain | Lifecycle anchor |
| RegulatoryGateway | Collection disclosure lens |
| OmniView | Collection badges |
| PaymentFinality | Royalty crystallisation |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of NFT. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Provenance-Anchored Minting | A standing sovereign commitment of NFT — every mint bound to a signed provenance envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Custody | A standing sovereign commitment of NFT — korevault-backed custody of every nft record. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Transfer-Gate Discipline | A standing sovereign commitment of NFT — transfer admitted only against policy envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Royalty Surface | A standing sovereign commitment of NFT — first-class royalty distribution on every transfer. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Collection Governance | A standing sovereign commitment of NFT — per-collection quorum governing minting policy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchoring | A standing sovereign commitment of NFT — every nft lifecycle transition anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Disclosure Lens | A standing sovereign commitment of NFT — per-collection disclosure lens for regulators. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Mint | A declared step in the canonical operational flow of NFT. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Custody | A declared step in the canonical operational flow of NFT. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Transfer | A declared step in the canonical operational flow of NFT. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Royalty | A declared step in the canonical operational flow of NFT. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of NFT. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within NFT. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by NFT falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in NFT is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

NFT is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

NFT operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by NFT produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'nft' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by NFT in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated mint provenance

**Adversary intent.** An actor attempts the following against NFT: fabricated mint provenance. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Provenance envelope carries a canonical minter KoreID binding; unbound mints are refused by ProvenanceComposer.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nft.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered transfer envelope in flight

**Adversary intent.** An actor attempts the following against NFT: altered transfer envelope in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope hash is anchored on admission and re-verified before the principal leg posts.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nft.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Beneficiary denies a transfer

**Adversary intent.** An actor attempts the following against NFT: beneficiary denies a transfer. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every transfer is LICK-signed and KoreChain-anchored; repudiation cannot stand against the anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nft.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing NFT from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in NFT. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to NFT over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Mint.**

NFT performs the `mint` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Custody.**

NFT performs the `custody` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Transfer.**

NFT performs the `transfer` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Royalty.**

NFT performs the `royalty` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

NFT performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for NFT are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-NFT-01 | Provenance-forgery attempt | Catastrophic | ProvenanceComposer fail-closed + KoreID binding + Sentinel escalation; residual Low. |
| RR-NFT-02 | Transfer policy bypass | High | TransferAuthority hard-stop + policy-hash anchored comparison; residual Low. |
| RR-NFT-03 | Royalty recipient disabled | Medium | Hold-and-retry path + governance review; residual Low. |
| RR-NFT-04 | Collection quorum loss | High | Standing alternate-quorum policy + CollectionGovernance alerting; residual Medium. |
| RR-NFT-05 | Custody-drift between KoreVault and KoreChain | High | Per-minute drift detection + anchor reconciliation + Sentinel escalation on divergence; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Mint finality p95 | ≤ 8 s | mint submit → anchor crystallised |
| Royalty distribution integrity | 100% | every transfer distributes royalty |
| Collection-policy enforcement | 100% | mint refused on policy gap |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA Title III — Crypto-asset issuance and trading
- FATF R.15 — Virtual-asset service providers
- POPIA / GDPR Article 5 — Lawfulness and minimisation of personal data
- ISO 27001 Annex A.14 — Secure development and custody
- SOC 2 Type II — Custody controls and audit trail
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `NFT.Module/Services/NFTService.cs`
- KoreNet internal: `NFT.Module/Controllers/*`
- KoreNet internal: `TokenLaunch.Module` + `Tokenization.Module` (composite pipeline)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-106.*
