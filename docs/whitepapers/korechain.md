# KoreChain — Double-anchored institutional ledger and validator mesh

**Publication.** KN-WP-002 · Core Platform · Ledger Anchor
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreChain — sovereign hero plate](assets/heroes/korechain.png)

> *Double-anchored institutional ledger and validator mesh.*

## 1. Abstract

KoreChain is the sovereign ledger anchor of the Kore Nation. It is the
mechanism by which every financially material fact produced anywhere in the
platform is made *cryptographically unforgeable* and independently
verifiable by counterparties, regulators and downstream reconciliation
systems. Each posting, each state transition, each multi-signature
release, each KORS.GoLive section advancement is mirrored onto KoreChain as
a hash-linked record and, at an external anchor cadence, further attested
onto the public Bitcoin and Ethereum networks to provide external
notarisation that is not under the operator's control.

The module implements a double-anchor discipline. The primary anchor is
the internal KoreChain validator mesh: a set of BFT-quorum validators
(21 BTC validators, 35 ETH validators, 48 TRON validators in the current
production roster) that collectively sign every committed batch. The
secondary anchor is the public-chain inclusion proof written into
Bitcoin and Ethereum over an anchor cadence bounded at 60 minutes.
The two anchors together establish what the KoreNet doctrine calls the
*double-anchored record*: a state known to the platform's own operators
*and* to external observers, with neither able to alter the other.

KoreChain is not a business ledger. Balance of record for fiat liquidity
remains in KoreVault; card-money remains in KoreCard's processor ledger;
NCD inventory remains on KoreTreasury's institutional book. KoreChain
records the *cryptographic shadow* of those ledgers. Every Fabric.Data
persistence commit, every PayLockX trace pack, every Sentinel enforcement
action writes a SHA-256 forward-chained audit record that KoreChain
aggregates into Merkle trees, commits against the validator quorum, and
publishes into the external anchor stream. Regulators, auditors and
counterparty banks are offered Merkle inclusion and exclusion proofs on
demand.

Doctrinally, KoreChain operates under the principle of *deterministic
replay*. Given a KoreChain inclusion proof and the Fabric.Data persistence
dump at the corresponding epoch, any neutral party must be able to replay
the ledger forward and arrive bit-identically at the posted state. This
principle is a hard requirement for sovereign audit and is validated by
the nightly replay job on the `korechain-replay-<region>` AKS workload.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreChain inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Truth in the Kore Nation is what two independent ledgers agree on. Double-anchoring is not redundancy — it is the precondition for sovereignty.*

---

## 2. Sovereign Pillars

KoreChain carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Double Anchoring | PostgreSQL ↔ KoreChain hashes |
| Validator Mesh | BFT quorum · threshold signatures |
| External Anchors | Bitcoin · Ethereum · TRON |
| Audit Chain | SHA-256 forward-chained records |
| Proof Services | Merkle inclusion · exclusion proofs |
| Replay & Recovery | Deterministic ledger replay |

## 3. Scope & Positioning

**KoreChain is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Double Anchoring, Validator Mesh, External Anchors, Audit Chain, Proof Services, Replay & Recovery |
| Primary flow | Submit → Validate → Commit → Anchor → Prove |
| Upstream dependencies (authoritative sources) | KoreNet.API, Sentinel, KoreVault, LICK, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | OmniView, KoreTreasury, QU.E.S.T. |
| Regulatory classification | NIST FIPS 180-4, IETF RFC 9380, ISO 19005-3 (PDF/A-3) |

**KoreChain is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreChain is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ChainCommitService

**Role.** Orchestrates batch assembly, Merkle construction and commit.

Runs on a 250ms batch cadence. Collects all signed evidence envelopes produced by KoreNet modules in the current window, canonicalises them, hashes each leaf with SHA-256, and assembles the Merkle tree. Signs the root with the commit-service key (HSM-held via LICK) and emits the batch to the validator set.

### 4.2 ValidatorMesh (BFT)

**Role.** 21 BTC / 35 ETH / 48 TRON validator quorum with threshold signatures.

Each validator runs the `korechain-validator` workload, tails the commit service's batch stream, re-computes the Merkle root from the canonicalised leaves, and signs the batch with its BLS key. A batch is committed when ≥2f+1 signatures are collected (BFT threshold). Validators rotate on a governance-signed cadence.

### 4.3 AnchorPublisher (BTC / ETH)

**Role.** External double-anchor on public Bitcoin and Ethereum.

Every 60 minutes (or earlier if value-at-risk exceeds the configured band), the committed Merkle root is embedded into a Bitcoin OP_RETURN transaction and an Ethereum contract call. The two anchor transactions and their confirmations form the external notarisation that is independent of KoreNet's own operators.

### 4.4 MerkleProofService

**Role.** Serves inclusion and exclusion proofs on demand.

Exposes `GET /proof/{epoch}/{leaf-hash}` and `GET /exclusion/{epoch}/{leaf-hash}` endpoints. Every proof response is signed with the proof-service key so that a receiving auditor can verify the proof offline. The proof surface supports both Merkle inclusion (leaf + siblings) and Merkle exclusion (two surrounding leaves).

### 4.5 ReplayRunner

**Role.** Nightly deterministic replay against Fabric.Data snapshot.

Takes a Fabric.Data snapshot at a canonical epoch, replays the chronologically-ordered committed leaves forward through the replay engine, and asserts bit-for-bit equality with the reported state. A replay divergence halts outbound traffic on the affected corridor under the OmniView drift-score guardrail.

### 4.6 AnchorVerifier

**Role.** Cross-checks internal commit against external anchors.

Watches the BTC and ETH anchor inclusion stream, recomputes the Merkle root, and cross-references against the internal validator-mesh commit for the same epoch. A divergence between internal commit and external anchor is classed as a Sentinel CRIT-1 enforcement event and halts all outbound traffic.

### 4.7 ChainStore (Fabric.Data shard)

**Role.** Durable storage of every committed leaf, root and signature set.

Partitioned by epoch, replicated three ways across AKS availability zones, encrypted at rest with per-epoch keys held in the Azure Key Vault `koreconfigsa`. Retention is permanent — KoreChain is the sovereign audit record of the Kore Nation and is never pruned.

### 4.8 GovernanceRegistry

**Role.** Validator-set membership, threshold and rotation policy.

Signed by the sovereign operator quorum (including BW Maiden, Governor, and the KSS DAO Cooperative). Every change to the validator set, the BFT threshold, or the anchor cadence is recorded in the registry and committed to the chain as the first leaf of the subsequent epoch.

### 4.99 Operational Flow

The canonical operational flow of KoreChain is:

**Submit → Validate → Commit → Anchor → Prove**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreChain exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Inclusion proof query

```http
GET /proof/1812488/a1b2c3d4e5f6...?format=compact HTTP/1.1
Host: chain.korenet.cloud
Authorization: LICK HMAC-SHA256
```

### 5.2 Inclusion proof response

```json
{
  "epoch": 1812488,
  "committed_at": "2026-04-19T18:12:44.362Z",
  "leaf_hash": "a1b2c3d4e5f6...",
  "merkle_root": "0xf1e2d3...",
  "proof": [
    { "hash": "b2c3d4...", "direction": "right" },
    { "hash": "c3d4e5...", "direction": "right" },
    { "hash": "d4e5f6...", "direction": "left"  }
  ],
  "external_anchors": [
    { "chain": "bitcoin",  "txid": "2f3e...", "confirmations": 6 },
    { "chain": "ethereum", "txhash": "0xa1...", "block": 22014998 }
  ],
  "proof_service_signature": "MEUCIBC..."
}
```

### 5.3 Validator batch commit event

```json
{
  "epoch": 1812488,
  "merkle_root": "0xf1e2d3...",
  "validator_signatures": {
    "bitcoin_quorum":  { "required": 14, "collected": 17 },
    "ethereum_quorum": { "required": 24, "collected": 29 },
    "tron_quorum":     { "required": 32, "collected": 39 }
  },
  "leaf_count": 18422,
  "committed_at": "2026-04-19T18:12:44.362Z"
}
```

## 6. Security & Compliance

Security in KoreChain is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Post-commit alteration of a committed leaf | Merkle-tree construction with SHA-256 and BLS threshold signatures across the validator quorum; external Bitcoin and Ethereum anchors independent of operator control. |
| Repudiation | Validator denies having signed a batch | Threshold signatures are collectively verifiable and every validator's contribution is logged in the governance registry. |
| Information Disclosure | Leaf content exposed in proofs | Proofs are hashes only; full leaf content is served only to authenticated Merkle-proof consumers under KoreID entitlement. |
| Denial of Service | Validator quorum withholding signatures | Governance registry encodes the rotation policy; quorum health is monitored by KorePulse; persistent withholding triggers Sentinel. |
| Elevation of Privilege | Unauthorised validator join | Validator joins require a governance-signed attestation from the sovereign operator quorum; membership changes are themselves committed leaves on the chain. |
| Anchor Censorship | External anchor transactions suppressed | Double-anchor discipline: BTC and ETH in parallel; cadence is bounded at 60 minutes; AnchorVerifier raises CRIT-1 on gap. |

### 6.2 Cryptographic Primitives

- SHA-256 Merkle tree per committed epoch
- BLS threshold signatures (≥2f+1 of 21/35/48 validators)
- Bitcoin OP_RETURN anchor transactions
- Ethereum contract anchor calls
- Forward-chained audit across epochs

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| NIST FIPS 180-4 | SHA-256 hash function |
| IETF RFC 9380 | BLS threshold signature scheme |
| ISO 19005-3 (PDF/A-3) | Long-term archival of proof artefacts |
| FATF Recommendation 16 | Verifiable audit trail for transfers |
| MiCA (for EU corridors) | Proof-of-reserves anchoring path |

### 6.4 Fail-Closed Posture

KoreChain is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreChain is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Epoch commit cadence | 250 ms | validator mesh |
| Merkle-proof serve p95 | ≤ 80 ms | per inclusion proof |
| External anchor cadence | ≤ 60 min | BTC + ETH |
| Replay divergence rate | 0 per epoch | nightly replay |
| Validator quorum health | ≥ 17 of 21 BTC / 28 of 35 ETH / 38 of 48 TRON | continuous |

### 7.2 Runbook Triggers

- **Validator quorum below threshold.** Activate validator rotation playbook, engage governance quorum, open KorePulse P1, halt non-critical commits until quorum restored.
- **External anchor gap > 60 min.** Verify BTC / ETH client health, engage AnchorPublisher supervisor, open Sentinel CRIT-1 if gap exceeds 90 min, halt outbound on affected corridors.
- **Replay divergence detected.** Halt affected corridor, isolate divergent epoch, engage ChainStore operator + Sentinel, convene governance quorum for forensic investigation.
- **Anchor verifier mismatch.** Halt all outbound traffic, convene governance quorum, preserve evidence, publish incident attestation.

### 7.3 Observability Surface

- Per-validator Prometheus scrape (signature-latency, batch-depth).
- OTLP spans on every commit, inclusion, anchor and replay.
- Grafana dashboard `korechain/operational` + `korechain/governance`.
- External chain explorer integration (BTC / ETH / TRON) for anchor verification.
- KorePulse stream `korechain.commit.*` and `korechain.anchor.*`.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Committed epoch | ChainStore + external BTC/ETH anchor |
| Merkle-proof response | Signed by proof-service |
| Replay divergence | Signed divergence envelope to governance |
| Validator rotation | Signed governance envelope committed as chain leaf |
| Daily anchor attestation | Signed daily summary |

## 8. Deployment Footprint

The production footprint of KoreChain is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — validator-mesh node pool |
| Namespace | korechain-prod |
| Runtime | .NET 10 + per-validator adapter image |
| Container image | kmsacr.azurecr.io/korechain-validator:v1.0.0-g00aac99c3c93 |
| Replica topology | 21 BTC / 35 ETH / 48 TRON validator pods |
| Resource footprint (per replica) | 2 vCPU / 4Gi per validator; persistent volume for ChainStore |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreChain holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Ingress evidence |
| Sentinel | State-transition leaves |
| KoreVault | APO transitions + postings |
| LICK | ReceiptChain appends |
| KoreOrchestrator | Saga terminal evidence |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| OmniView | Inclusion proofs for chain tier |
| KoreTreasury | Anchor confirmation for position book |
| QU.E.S.T. | Decision-log anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreChain. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Double Anchoring | A standing sovereign commitment of KoreChain — postgresql ↔ korechain hashes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Validator Mesh | A standing sovereign commitment of KoreChain — bft quorum · threshold signatures. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| External Anchors | A standing sovereign commitment of KoreChain — bitcoin · ethereum · tron. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit Chain | A standing sovereign commitment of KoreChain — sha-256 forward-chained records. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Proof Services | A standing sovereign commitment of KoreChain — merkle inclusion · exclusion proofs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Replay & Recovery | A standing sovereign commitment of KoreChain — deterministic ledger replay. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Submit | A declared step in the canonical operational flow of KoreChain. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Validate | A declared step in the canonical operational flow of KoreChain. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Commit | A declared step in the canonical operational flow of KoreChain. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreChain. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Prove | A declared step in the canonical operational flow of KoreChain. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreChain. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to OmniView | A versioned, signed, policy-bound interface with OmniView. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreChain falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreChain is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreChain is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreChain operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreChain produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korechain' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreChain in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Post-commit alteration of a committed leaf

**Adversary intent.** An actor attempts the following against KoreChain: post-commit alteration of a committed leaf. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Merkle-tree construction with SHA-256 and BLS threshold signatures across the validator quorum; external Bitcoin and Ethereum anchors independent of operator control.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Validator denies having signed a batch

**Adversary intent.** An actor attempts the following against KoreChain: validator denies having signed a batch. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Threshold signatures are collectively verifiable and every validator's contribution is logged in the governance registry.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leaf content exposed in proofs

**Adversary intent.** An actor attempts the following against KoreChain: leaf content exposed in proofs. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Proofs are hashes only; full leaf content is served only to authenticated Merkle-proof consumers under KoreID entitlement.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korechain.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreChain from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreChain. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreChain over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Submit.**

KoreChain performs the `submit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Validate.**

KoreChain performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Commit.**

KoreChain performs the `commit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Anchor.**

KoreChain performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Prove.**

KoreChain performs the `prove` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreChain are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-CHAIN-01 | Validator quorum below BFT threshold | High | Governance-signed rotation + health monitoring; residual Medium. |
| RR-CHAIN-02 | External anchor censorship on one chain | Medium | Double-anchor (BTC + ETH); residual Low. |
| RR-CHAIN-03 | Merkle-proof serve latency breach | Medium | Read-replica proof service + OTLP SLO; residual Low. |
| RR-CHAIN-04 | Replay-runner divergence | High | Nightly replay + corridor halt + forensic pack; residual Medium. |
| RR-CHAIN-05 | Ancestral leaf mutation attempt | High | Forward-chained hashes + external anchors; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Finality | ≤ 2 s | internal quorum finality |
| External Anchor | ≤ 60 min | BTC/ETH anchor window |
| Validators | N ≥ 5 | BFT quorum (⌈2N/3⌉+1) |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- NIST FIPS 180-4 — SHA-256
- IETF RFC 9380 — BLS Signatures
- BIP-34 / BIP-66 — Bitcoin transaction format
- EIP-1559 — Ethereum fee market
- ISO 19005-3 (PDF/A-3) — Archival
- KoreNet internal: `KoreChain/ValidatorMesh/*`, `KoreChain/AnchorPublisher/*`, `KoreChain/MerkleProofService/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-002.*
