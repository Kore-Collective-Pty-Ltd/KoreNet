# KoreChain-DLT — Bridge & Atomic Swap — Associate (KN-A-DLT-BAS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for
the KoreChain-DLT Bridge & Atomic Swap Associate credential. It is
authored from the production codebase and sovereign operating
doctrine of the Kore Nation and is designed to carry the candidate
from no prior exposure to bridge engineering (assuming only the
pre-requisite literacies stated in the syllabus) to a doctrinal
and practical competence at the Associate tier. The handbook
covers the four anchor modules — KoreBridge, KoreVault (as it
applies to bridge inventory), KoreChain, and the KoreNation
corridor plane — and the sovereign doctrine that binds them.

The handbook is exhaustive. Associate candidates read it
cover-to-cover over the six-week programme; faculty reference it
for every teaching session; examiners mark against it. It
interlocks with the syllabus (`01-syllabus.md`), the lab runbook
(`03-lab-runbook.md`), the mock examination (`04-mock-exam.md`),
the casebook (`05-case-scenarios.md`), and the instructor guide
(`06-instructor-guide.md`). All six artefacts together form the
credential pack.

The handbook adopts sovereign institutional prose discipline:
third-person, formal present tense, British English. Commands
and envelope fragments appear in fenced code blocks; state
machines and role matrices appear as markdown tables; pull
quotes appear as blockquotes. No mermaid diagrams; no emoji; no
placeholder language.

## 2. Sovereign Pillars

The handbook is organised around eight sovereign pillars that
govern the KoreChain-DLT Bridge & Atomic Swap track. Each
pillar is expanded across the module deep-dives and the
worked exemplars; each is tested in the assessment.

1. **Atomic swap discipline.** Every swap is atomic; either both
   legs succeed or both legs fail. The `SwapState` machine
   enforces the atomicity.
2. **Threshold-signed custody.** No single persona may move
   bridge inventory. The `BridgeCustodyKey` is threshold-signed
   under a 3-of-5 default quorum.
3. **HTLC integrity.** Every swap uses a SHA-256 hashed
   time-locked contract with sovereign time-bounds.
4. **Witness-committee evidence.** A sovereign
   `WitnessCommittee` attests to dual-chain events; no swap
   completes without witness evidence.
5. **Sovereign recovery.** Stuck swaps are rescued by
   `SovereignIntervention` under quorum control.
6. **Observability and anchoring.** Inventory, flow, and drift
   are continuously observable; bridge attestations are
   anchored on KoreChain every 15 minutes.
7. **Regulatory alignment.** Every bridge operation aligns with
   ISO 20022 tokenisation messaging, FATF Rec 16 for VASPs,
   MiCAR, MAS PS-N02, and the UK JMLSG guidance.
8. **Bond of Honour.** The Bond is continuous and absolute for
   every bridge operator.

## 3. Historical & Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates cross-ledger atomic swaps as a
sovereign instrument of settlement. The bridge is not a
commercial experiment; it is a sovereign plane for the
movement of asset-class inventory across ledgers of distinct
jurisdictional authority. The sovereign posture requires that
every bridge operator understand, doctrinally, what they do
when they participate in a swap — not merely what buttons they
press. The handbook exists to inculcate that doctrinal
understanding.

The handbook is also the authoritative reference for the
Academy's Board of Examiners. When candidates are marked, they
are marked against the handbook; when faculty calibrate rubric,
they calibrate against the handbook; when regulators observe
the credential, they observe the handbook's fidelity to the
production codebase.

### 3.2 Sovereign posture

The Kore Nation approaches bridge engineering from a sovereign
posture — not from the exuberance of open-ledger communities,
nor from the caution of legacy custody banks, but from a
sovereign third position. The sovereign posture is that a
bridge is a fiduciary instrument of settlement; that its
inventory is the sovereign's balance sheet; that its
attestations are the sovereign's memory; and that its operators
are trustees, not merely engineers.

### 3.3 Failure modes guarded against

The handbook's structure is in part defensive: it is organised
around the failure modes the Kore Nation is guarded against.
Those failure modes include:

- **Reentrancy attack** against the claim or refund path.
- **Partial-fill exploitation** against the inventory ledger.
- **Custody-key compromise** at a single operator.
- **Dual-leg divergence** where one leg settles and the other
  does not.
- **Witness collusion** where a quorum of witnesses attests
  falsely.
- **Corridor drift** where the whitelist and the production
  manifest diverge.
- **Sovereign stasis** where a stuck swap cannot be rescued.
- **Regulatory drift** where the operator's jurisdiction moves
  and the corridor does not adjust.

Each failure mode has a defending discipline; each discipline
has a named subsystem; each subsystem is covered in the module
deep-dives.

### 3.4 The four anchor modules

The handbook's Module Deep-Dive (§4) treats four anchor modules.
Each is a production module with a whitepaper in the repository
tree; each is tested in the lab; each is anchored to a regulatory
standard in §6.

- KoreBridge — the swap-lifecycle and custody plane.
- KoreVault — the sovereign custody engine (bridge-compartment
  view).
- KoreChain — the anchor plane.
- KoreNation corridor plane — the governance layer for
  sovereign corridors.

## 4. Module Deep-Dive

### 4.1 KoreBridge

#### 4.1.1 Charter

KoreBridge is the sovereign cross-ledger swap plane of the Kore
Nation. Its charter is to operate atomic swaps between the Kore
Nation and external ledgers with sovereign custody, sovereign
evidence, and sovereign recovery. KoreBridge does not merely
facilitate swaps; it is the sovereign party to every swap it
operates.

KoreBridge is implemented as a .NET 10 service set with a
PostgreSQL primary store and a Redis fast-path. Its sovereign
inputs are `SwapProposal` envelopes received over the gateway;
its sovereign outputs are dual-chain events on the originating
and beneficiary ledgers, bridge inventory updates, and
`BridgeAttestation` anchors on KoreChain.

#### 4.1.2 Subsystems and named components

- **SwapProposalService.** Receives and validates
  `SwapProposal` envelopes. Rejects any proposal whose corridor
  is not whitelisted or whose expiry is outside the sovereign
  tolerance.
- **BridgeFunder.** Executes the funding leg of a swap. Holds
  inventory in the `PartialFillBuffer` until the funding is
  complete.
- **ClaimWitness.** Validates the claim preimage, confirms the
  preimage matches the hash lock, and advances the swap to
  `CLAIMED`.
- **RefundConductor.** Invokes the refund leg on expiry or
  counterparty failure; moves the swap to `REFUNDED`.
- **HtlcTimekeeper.** Enforces sovereign time-bounds on
  HTLC expiry; signals expiry to the refund path.
- **ReentrancyGuard.** State-lock discipline preventing
  re-entrant invocation of claim or refund paths.
- **PartialFillBuffer.** Transient buffer holding
  partially-filled swaps.
- **BridgeInventory.** Live per-asset-class, per-corridor
  inventory ledger.
- **SwapTelemetry.** Stream of health metrics (swap
  throughput, queue depth, expiry drift).
- **FeeRouter.** Partitions fees across Kore Nation, corridor,
  and operator accounts.
- **BridgeAttestation.** Cryptographic periodic attestation of
  bridge state.
- **WitnessCommittee.** The sovereign validator set.
- **BridgeKeyRotator.** Rotates `BridgeCustodyKey` families.
- **SovereignInterventionCoordinator.** Executes the
  `SovereignIntervention` primitive under quorum.
- **BridgeIncidentDossier.** Canonical incident dossier
  authoring.

#### 4.1.3 Data model

KoreBridge persists the following canonical records (simplified
schema, production-faithful field names).

`swap_proposal` table:

| Column | Type | Retention |
|--------|------|-----------|
| `proposal_id` | UUIDv4 PK | 7 years |
| `uetr` | char(36) | 7 years |
| `corridor` | varchar(64) | 7 years |
| `leg_a` | jsonb | 7 years |
| `leg_b` | jsonb | 7 years |
| `hash_lock` | bytea(32) | 7 years |
| `expiry` | timestamptz | 7 years |
| `proposer_persona` | varchar | 7 years |
| `signed_body` | bytea | 7 years |
| `created_at` | timestamptz | 7 years |

`swap_state_row` table:

| Column | Type | Retention |
|--------|------|-----------|
| `swap_id` | UUIDv4 PK | 7 years |
| `proposal_id` | UUIDv4 FK | 7 years |
| `state` | enum `SwapState` | 7 years |
| `state_since` | timestamptz | 7 years |
| `last_event` | varchar(64) | 7 years |

`bridge_inventory` table:

| Column | Type | Retention |
|--------|------|-----------|
| `inventory_id` | UUIDv4 PK | 7 years |
| `corridor` | varchar | 7 years |
| `asset_class` | enum | 7 years |
| `amount_minor` | int8 | 7 years |
| `encumbered_minor` | int8 | 7 years |
| `as_of` | timestamptz | 7 years |

`bridge_attestation` table:

| Column | Type | Retention |
|--------|------|-----------|
| `attestation_id` | UUIDv4 PK | 7 years |
| `as_of` | timestamptz | 7 years |
| `inventory_digest` | bytea(32) | 7 years |
| `state_digest` | bytea(32) | 7 years |
| `korechain_anchor` | varchar | 7 years |
| `witness_set` | jsonb | 7 years |

`fee_ledger` table:

| Column | Type | Retention |
|--------|------|-----------|
| `fee_id` | UUIDv4 PK | 7 years |
| `swap_id` | UUIDv4 FK | 7 years |
| `kn_share_minor` | int8 | 7 years |
| `corridor_share_minor` | int8 | 7 years |
| `operator_share_minor` | int8 | 7 years |
| `currency` | char(3) | 7 years |
| `posted_at` | timestamptz | 7 years |

`witness_attestation` table:

| Column | Type | Retention |
|--------|------|-----------|
| `attestation_id` | UUIDv4 PK | 7 years |
| `swap_id` | UUIDv4 FK | 7 years |
| `witness_persona` | varchar | 7 years |
| `chain` | enum | 7 years |
| `event_hash` | bytea(32) | 7 years |
| `signature` | bytea | 7 years |
| `attested_at` | timestamptz | 7 years |

Retention for every KoreBridge table is seven years under
sovereign data-governance policy, enforced by the retention
agent.

#### 4.1.4 Public interfaces

KoreBridge exposes the following public interfaces through the
KoreNet gateway (ingress). The gateway applies the shared
core-platform discipline: LICK signature, SovereignHeader,
entitlement resolution, corridor manifest.

REST:

- `POST /v1/bridge/swap/propose` — propose a swap.
- `POST /v1/bridge/swap/fund` — fund the originating leg.
- `POST /v1/bridge/swap/claim` — claim the beneficiary leg
  with a preimage.
- `POST /v1/bridge/swap/refund` — invoke the refund path.
- `GET /v1/bridge/swap/{swap_id}` — read swap state.
- `GET /v1/bridge/inventory/{corridor}/{asset_class}` — read
  inventory.
- `GET /v1/bridge/attestation/{attestation_id}` — read an
  attestation.
- `POST /v1/bridge/intervention/invoke` — invoke
  SovereignIntervention (quorum-gated).

Events on the KoreBridge topic:

- `bridge.proposal.created`
- `bridge.swap.funded`
- `bridge.swap.claimed`
- `bridge.swap.refunded`
- `bridge.swap.stuck`
- `bridge.intervention.invoked`
- `bridge.attestation.published`

#### 4.1.5 State machines

`SwapState` enum:

| Value | Name |
|------:|------|
| 0 | PROPOSED |
| 1 | FUNDED |
| 2 | CLAIMED |
| 3 | REFUNDED |
| 4 | CANCELLED |
| 5 | STUCK |

Transition table:

| From | Event | To |
|------|-------|----|
| (none) | Proposal accepted | PROPOSED |
| PROPOSED | Funding success | FUNDED |
| PROPOSED | Expiry reached | CANCELLED |
| FUNDED | Preimage revealed | CLAIMED |
| FUNDED | Expiry reached | REFUNDED |
| FUNDED | Stuck detected | STUCK |
| STUCK | Intervention success | CLAIMED or REFUNDED |

`SwapState` and `TransactionState` (from the core platform's
Sentinel enum) are orthogonal; the bridge records swap
lifecycle on `SwapState` and transaction lifecycle on
`TransactionState`. Sentinel cases attach to both axes as
appropriate.

#### 4.1.6 Security posture

- **Crypto primitives.** SHA-256 for hash locks; HMAC-SHA256 for
  LICK signatures; threshold BLS (configured) for custody.
- **Threat model (STRIDE).**
  - Spoofing: LICK + persona binding.
  - Tampering: signed bodies; evidence anchors.
  - Repudiation: `ReplayLedger` + witness attestations.
  - Information disclosure: TLS 1.3 with sovereign mTLS;
    encryption at rest.
  - Denial of service: rate limiting at the gateway; bridge
    rate caps at `SwapProposalService`.
  - Elevation of privilege: quorum on every custody move;
    `SovereignIntervention` under quorum only.
- **Regulatory anchors.** FATF Rec 16 (Travel Rule for VASPs);
  MiCAR; MAS PS-N02; UK JMLSG.

#### 4.1.7 Operational posture

- **SLA.** Swap proposal to funding within 60 seconds on a
  healthy corridor; claim latency within 30 seconds of
  preimage reveal.
- **Observability.** Full trace on the sandbox and production
  observability dashboards; swap telemetry stream live.
- **Runbooks.** Reliability chamber runbooks cover hub-node
  degradation, custody key rotation, witness rotation, and
  sovereign intervention.
- **Scaling.** Horizontal scaling on the `SwapProposalService`
  and `ClaimWitness`; single-writer discipline on
  `BridgeInventory`.
- **Disaster recovery.** Active-active topology; regional
  failover; re-anchor protocol on KoreChain recovery.

### 4.2 KoreVault (bridge-compartment view)

#### 4.2.1 Charter

KoreVault is the sovereign custody engine. In the bridge
context, KoreVault holds the bridge inventory under sovereign
compartments, applies the APO discipline to those compartments,
and exposes them to KoreBridge for swap execution. KoreVault is
the source of truth for custody; KoreBridge is the executive of
swap.

#### 4.2.2 Subsystems and named components (bridge-relevant)

- **BridgeCompartment.** A sovereign compartment holding
  bridge inventory per (corridor, asset-class).
- **BridgeCustodyKey.** The threshold-signed key authorising
  custody moves.
- **VaultApoPromoter.** Promotes compartment APO states on
  rail / chain evidence.
- **VaultCompartmentLocker.** Locks a compartment for swap
  execution; releases on completion.
- **VaultCompartmentReconciler.** Reconciles compartment state
  against the bridge inventory ledger.

#### 4.2.3 Data model (bridge-relevant)

`compartment` (bridge-kind):

| Column | Type | Retention |
|--------|------|-----------|
| `compartment_id` | UUIDv4 PK | 7 years |
| `kind` | enum (`bridge` value) | 7 years |
| `corridor` | varchar | 7 years |
| `asset_class` | enum | 7 years |
| `balance_minor` | int8 | 7 years |
| `apo_state` | enum `ApoState` | 7 years |

`custody_key_family`:

| Column | Type | Retention |
|--------|------|-----------|
| `family_id` | UUIDv4 PK | indefinite (key material is at HSM) |
| `corridor` | varchar | — |
| `threshold_numerator` | int2 | — |
| `threshold_denominator` | int2 | — |
| `rotation_state` | enum | — |

#### 4.2.4 Public interfaces

- `POST /v1/vault/compartment/bridge/lock`
- `POST /v1/vault/compartment/bridge/release`
- `POST /v1/vault/compartment/bridge/apo/promote`
- `GET  /v1/vault/compartment/bridge/{id}`

#### 4.2.5 State machines

`ApoState` is reused from the core platform:
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`. In the bridge
context, the sovereign reading is: bridge inventory held at
`DEPENDABLE (1)` is encumbered against an in-flight swap;
inventory at `AVAILABLE (2)` is free for funding; inventory at
`SPENDABLE (3)` is settled out.

#### 4.2.6 Security posture

- Threshold-signed custody under HSM.
- Compartment encryption at rest.
- Sovereign entitlements on every custody move.
- Reconciliation against the bridge inventory ledger every 15
  minutes.

#### 4.2.7 Operational posture

- Custody move latency: under 2 seconds on a healthy
  corridor.
- Reconciliation drift tolerance: zero material drift at
  15-minute cadence.
- HSM availability: 99.99% per region.
- Key rotation: quarterly with a 30-minute grace window.

### 4.3 KoreChain

#### 4.3.1 Charter

KoreChain is the sovereign anchor chain of the Kore Nation. In
the bridge context, KoreChain receives the `BridgeAttestation`
anchors, the witness-attestation anchors, the sovereign
intervention anchors, and the evidence bundle anchors. It is
the sovereign memory of the bridge.

#### 4.3.2 Subsystems and named components (bridge-relevant)

- **EvidenceAnchorer.** Anchors bridge evidence to KoreChain.
- **KoreChainValidator.** Validates anchor transactions.
- **ChainReader.** Reads anchors on demand.
- **AnchorRetryBackoff.** Retries failed anchors on back-off.

#### 4.3.3 Data model (bridge-relevant)

KoreChain is an append-only ledger. Anchors are represented as
transactions on the sovereign chain; the off-chain index:

| Column | Type | Retention |
|--------|------|-----------|
| `anchor_ref` | varchar PK | 7 years |
| `kind` | enum | 7 years |
| `subject_id` | varchar | 7 years |
| `subject_kind` | enum | 7 years |
| `anchored_at` | timestamptz | 7 years |
| `chain_height` | int8 | 7 years |

#### 4.3.4 Public interfaces

- `POST /v1/chain/anchor` — request an anchor (gateway-mediated).
- `GET  /v1/chain/anchor/{ref}` — read an anchor.

#### 4.3.5 State machines

Anchors are terminal: once anchored, the anchor is immutable.
Retry state is tracked off-chain.

#### 4.3.6 Security posture

- Anchor transactions signed by `EvidenceAnchorer` under HSM.
- Chain validator quorum discipline.
- Retention and audit per sovereign data-governance policy.

#### 4.3.7 Operational posture

- Anchor latency: under 60 seconds on a healthy chain.
- Retry ceiling: 15 minutes.
- Drift tolerance: reconciliation via Omnivision UV.

### 4.4 KoreNation corridor plane

#### 4.4.1 Charter

The KoreNation corridor plane is the sovereign governance layer
over bridge corridors. It ratifies corridor whitelists,
sovereign counterparties, fee partitions, and asset-class
admissions. It is not a runtime plane; it is a governance plane.

#### 4.4.2 Subsystems and named components

- **CorridorChamber.** The sovereign chamber that ratifies
  whitelists.
- **CorridorWhitelist.** The ratified whitelist record.
- **CorridorManifest.** The runtime manifest derived from the
  whitelist (shared with the core platform).
- **CorridorCertRegistry.** The registry of counterparty
  certificates per corridor.
- **FeePartitionRatifier.** Ratifies fee partition updates.

#### 4.4.3 Data model

`corridor_whitelist`:

| Column | Type | Retention |
|--------|------|-----------|
| `whitelist_id` | UUIDv4 PK | indefinite |
| `corridor` | varchar | — |
| `counterparties` | jsonb | — |
| `asset_classes` | jsonb | — |
| `effective_from` | timestamptz | — |
| `ratified_by` | jsonb (Board minute ref) | — |

#### 4.4.4 Public interfaces

- `POST /v1/corridor/whitelist` — propose a whitelist update
  (Board-mediated).
- `GET  /v1/corridor/whitelist/{corridor}` — read the current
  whitelist.

#### 4.4.5 State machines

Whitelists have a ratification state machine:

| State | Next state | Event |
|-------|------------|-------|
| DRAFT | RATIFIED | Board ratification |
| DRAFT | REJECTED | Board rejection |
| RATIFIED | RETIRED | Supersession |

#### 4.4.6 Security posture

- Sovereign admission under Board minute.
- KoreChain anchor of ratified whitelists.
- External counterparty certificate discipline.

#### 4.4.7 Operational posture

- Ratification cadence: quarterly or ad-hoc.
- Propagation: corridor manifest hot-reload within 60 seconds.
- Drift tolerance: zero; propagation is synchronous.

## 5. Cross-Module Flows

### 5.1 Flow A — Clean atomic swap

An atomic swap proceeds cleanly from proposal to claim.

| Step | Actor | Event | State |
|-----:|-------|-------|-------|
| 1 | Operator | Submits `SwapProposal` | SwapState not yet assigned |
| 2 | Gateway | Admits envelope | — |
| 3 | SwapProposalService | Validates corridor | — |
| 4 | KoreBridge | Creates swap row | PROPOSED |
| 5 | BridgeFunder | Funds leg A on origin ledger | FUNDED |
| 6 | WitnessCommittee | Attests leg A | — |
| 7 | Counterparty | Funds leg B on beneficiary ledger | — |
| 8 | WitnessCommittee | Attests leg B | — |
| 9 | Claimant | Reveals preimage | — |
| 10 | ClaimWitness | Verifies preimage | CLAIMED |
| 11 | FeeRouter | Partitions fees | — |
| 12 | EvidenceAnchorer | Anchors swap evidence | — |
| 13 | BridgeAttestation | Scheduled anchor at next cadence | — |

### 5.2 Flow B — Expiry-triggered refund

A swap expires without a claim; the refund path is invoked.

| Step | Actor | Event | State |
|-----:|-------|-------|-------|
| 1 | Operator | Submits `SwapProposal` | PROPOSED |
| 2 | BridgeFunder | Funds leg A | FUNDED |
| 3 | Counterparty | Fails to fund leg B | — |
| 4 | HtlcTimekeeper | Signals expiry | — |
| 5 | RefundConductor | Invokes refund | REFUNDED |
| 6 | Vault | Releases encumbrance | — |
| 7 | FeeRouter | Posts no fee (refunded) | — |
| 8 | EvidenceAnchorer | Anchors refund evidence | — |

### 5.3 Flow C — Stuck swap and sovereign intervention

A swap becomes stuck; the sovereign intervenes.

| Step | Actor | Event | State |
|-----:|-------|-------|-------|
| 1 | Operator | Submits `SwapProposal` | PROPOSED |
| 2 | BridgeFunder | Funds leg A | FUNDED |
| 3 | Counterparty | Funds leg B | — |
| 4 | ClaimWitness | Finds preimage unavailable | STUCK |
| 5 | Sentinel | Opens `CASE_ELEVATED` | — |
| 6 | Board of Reliability | Convenes quorum | — |
| 7 | WitnessCommittee | Attests to stuck state | — |
| 8 | SovereignInterventionCoordinator | Invokes intervention | — |
| 9 | KoreBridge | Resolves swap to REFUNDED or CLAIMED | — |
| 10 | EvidenceAnchorer | Anchors intervention evidence | — |
| 11 | BridgeIncidentDossier | Authored | — |

## 6. Regulatory & Standards Anchors

### 6.1 ISO 20022 tokenisation messaging

The Kore Nation's tokenisation messaging adheres to ISO 20022
asset-tokenisation guidelines. `SwapProposal` envelopes follow
the tokenisation message shapes where applicable;
`BridgeAttestation` records use ISO 20022 reporting schemas.
The sovereign interpretation is that ISO 20022 compliance is
mandatory for any swap that touches an institutional
counterparty; optional tokenisation-specific fields must be
populated exhaustively.

### 6.2 FATF Recommendation 16 (Travel Rule for VASPs)

Rec 16 is interpreted as requiring a complete originator and
beneficiary attribution chain on every swap. The sovereign
interpretation extends this to include the Kore Nation
operator persona and the counterparty VASP certificate. Every
`SwapProposal` carries full attribution; partial attribution is
refused at gateway.

### 6.3 MiCAR

MiCAR (Markets in Crypto-Assets Regulation) defines CASP
(crypto-asset service provider) requirements. The Kore Nation
operates bridge corridors into MiCAR jurisdictions under CASP
obligations and binds MiCAR's risk-management and disclosure
disciplines to the KoreBridge operations. The sovereign
interpretation is that MiCAR is the floor; the Kore Nation's
discipline exceeds it.

### 6.4 MAS PS-N02 (DPT and DPT-gateway)

MAS Notice PS-N02 (Singapore) governs Digital Payment Tokens
and DPT-gateway operations. The Kore Nation binds MAS PS-N02
to corridors touching Singapore counterparties and treats the
MAS discipline as the sovereign floor for that jurisdiction.

### 6.5 UK JMLSG

The UK Joint Money Laundering Steering Group guidance on
cryptoasset onboarding governs UK counterparty onboarding.
The sovereign interpretation is that JMLSG is the onboarding
floor; the Kore Nation's onboarding discipline exceeds it.

## 7. Concept Catalogue

### 7.1 HTLC

A Hashed Time-Locked Contract is a cross-ledger contract whose
claim path is gated by (a) knowledge of a preimage whose
SHA-256 digest is the hash lock, and (b) the claim being made
within the sovereign time-bound. Expiry without claim triggers
refund. The Kore Nation's HTLC discipline binds the preimage to
the sovereign claimant and the time-bound to the
`HtlcTimekeeper`.

### 7.2 SwapProposal

A SwapProposal is the originator's envelope proposing both legs
of a swap, the corridor, the expiry, and the hash lock. The
proposer signs the canonical body with LICK; the gateway
admits; `SwapProposalService` validates.

### 7.3 BridgeCustodyKey

A threshold-signed custody key authorising custody moves on
bridge inventory. The default quorum is 3-of-5; the key family
is HSM-bound in Azure Key Vault and registered in the
`KeyFamilyRegistry`.

### 7.4 ClaimProofWindow

The sovereign window within which claim proofs must be
presented. A claim outside the window is rejected; the swap
proceeds to refund.

### 7.5 ReentrancyGuard

The state-lock discipline that prevents re-entrant invocation
of claim or refund paths. Implemented as a sovereign lock at
the swap row.

### 7.6 SovereignIntervention

The quorum-gated primitive rescuing stuck swaps. Requires
3-of-5 Board of Reliability quorum, a witness-committee
countersignature, and a written sovereign narrative.

### 7.7 BridgeInventory

The live per-asset-class, per-corridor inventory ledger. Updated
on every swap phase transition; reconciled against the vault
compartment every 15 minutes.

### 7.8 SwapTelemetry

The telemetry stream exposing bridge health metrics. Published
to the observability dashboard and to Sentinel.

### 7.9 PartialFillBuffer

The transient buffer holding partially-filled swaps. The
discipline is that partial fills do not touch inventory until
the full swap completes.

### 7.10 FeeRouter

The subsystem that partitions fees across Kore Nation,
corridor, and operator accounts. Default partition 60 / 30 / 10
configurable by corridor manifest.

### 7.11 BridgeAttestation

Periodic cryptographic attestation of bridge state. Default
cadence 15 minutes; anchored on KoreChain.

### 7.12 CorridorWhitelist

The whitelist of permitted bridge corridors per counterparty.
Ratified by the Corridor Chamber; anchored on KoreChain.

### 7.13 SwapRefundPath

The deterministic refund path invoked on expiry or
counterparty failure. Executed by `RefundConductor`.

### 7.14 WitnessCommittee

The sovereign validator set. Attests to dual-chain events;
rotates on sovereign cadence; quorum-bound.

### 7.15 BridgeIncidentDossier

The canonical dossier for bridge incidents and resolutions.
Authored by the Reliability chamber, anchored on KoreChain,
retained for seven years.

## 8. Worked Exemplars

### 8.1 Exemplar 1 — Clean ZAR-to-USDC swap

**Scenario.** An institutional originator submits a swap of
ZAR 10,000,000 (fiat leg) for an equivalent USDC amount (token
leg) via the Kore Nation bridge on corridor
`ZA-USDC-INSTITUTIONAL-V1`. The HTLC hash lock is the SHA-256
of a 32-byte preimage known to the originator's sovereign
beneficiary. Expiry is 30 minutes.

**Step-by-step.**

1. Originator signs the `SwapProposal` envelope.
2. Gateway admits; `SwapProposalService` validates corridor and
   expiry.
3. KoreBridge creates the swap row at `PROPOSED`.
4. `BridgeFunder` funds leg A (ZAR) from the sovereign
   treasury compartment; compartment moves to
   `ApoState.DEPENDABLE (1)` against the swap.
5. `WitnessCommittee` attests leg A.
6. Counterparty funds leg B (USDC) on the external ledger.
7. `WitnessCommittee` attests leg B.
8. Beneficiary reveals the preimage.
9. `ClaimWitness` verifies the preimage against the hash lock.
10. Swap moves to `CLAIMED`; leg A is released to the
    counterparty chain, leg B is received by the sovereign
    beneficiary.
11. `FeeRouter` partitions fees 60% Kore Nation / 30% corridor
    / 10% operator.
12. `EvidenceAnchorer` anchors the swap evidence on KoreChain.
13. Next attestation cadence captures the inventory delta.

**Evidentiary artefacts.** SwapProposal envelope,
funding evidence, witness attestations, preimage reveal event,
claim witness report, fee ledger entries, KoreChain anchor
refs, attestation anchor ref.

### 8.2 Exemplar 2 — Expiry-triggered refund

**Scenario.** An originator funds leg A; the counterparty
fails to fund leg B within the time-bound.

**Step-by-step.**

1. Originator signs the `SwapProposal`.
2. Gateway admits; KoreBridge at `PROPOSED`.
3. `BridgeFunder` funds leg A.
4. `WitnessCommittee` attests leg A.
5. Counterparty fails to fund leg B within expiry window.
6. `HtlcTimekeeper` signals expiry at minute 30.
7. `RefundConductor` invokes refund on leg A.
8. Swap moves to `REFUNDED`.
9. Vault releases encumbrance on the ZAR compartment.
10. No fee is posted.
11. `EvidenceAnchorer` anchors refund evidence.
12. Sentinel opens `CASE_OPEN` for counterparty drift review.

### 8.3 Exemplar 3 — Stuck swap and sovereign intervention

**Scenario.** Both legs fund; preimage reveal fails because the
beneficiary chain suffers a validator outage.

**Step-by-step.**

1. Both legs funded; witness attestations collected.
2. Beneficiary attempts to reveal preimage on beneficiary
   chain; reveal fails because the chain is in validator
   outage.
3. Expiry window approaches; preimage still not revealed.
4. `ClaimWitness` marks swap `STUCK`; Sentinel opens
   `CASE_ELEVATED`.
5. Board of Reliability convenes quorum.
6. `WitnessCommittee` attests to the stuck state and the chain
   outage.
7. `SovereignInterventionCoordinator` invokes intervention:
   the preimage, verified by the sovereign witness, is
   accepted off-chain; the swap is resolved to `CLAIMED`
   under the sovereign intervention evidence.
8. Evidence anchor on KoreChain includes the intervention
   record and the Board minute reference.
9. `BridgeIncidentDossier` is authored.

### 8.4 Exemplar 4 — Reentrancy attack blocked

**Scenario.** A hostile counterparty attempts to re-invoke the
claim path during a claim state transition.

**Step-by-step.**

1. Both legs funded.
2. Beneficiary reveals preimage.
3. `ClaimWitness` begins verification.
4. Hostile counterparty invokes a second claim call on the
   same swap row.
5. `ReentrancyGuard` detects the re-entrant invocation; the
   swap row is under a state lock.
6. The second invocation is rejected with
   `policy.denied` and `reason=reentrancy`.
7. Sentinel opens `CASE_ELEVATED` for the attack pattern.
8. The swap completes cleanly; the hostile counterparty is
   recorded.

### 8.5 Exemplar 5 — Partial-fill exploit blocked

**Scenario.** A counterparty attempts to exploit a partial fill
to drain inventory.

**Step-by-step.**

1. Counterparty submits partial funding of leg B.
2. `PartialFillBuffer` absorbs the partial fill; inventory
   ledger is not updated.
3. Counterparty attempts to claim as if leg B is fully funded.
4. `ClaimWitness` refuses: preimage is valid, but leg B is
   only partially funded per the buffer.
5. Swap remains `FUNDED` until either the full funding is
   completed or expiry.
6. Sentinel opens `CASE_OPEN` for partial-fill pattern review.
7. If expiry reached without full funding, swap refunds under
   `RefundConductor`.

## 9. Common Pitfalls

### 9.1 Pitfall 1 — Confusing SwapState with TransactionState

Candidates map SwapState values onto TransactionState values
and find themselves narrating events incorrectly. Corrective
doctrine: the two enums are orthogonal; swap lifecycle is on
SwapState, transaction lifecycle on TransactionState.

### 9.2 Pitfall 2 — Assuming the preimage is stored on the bridge

Candidates sometimes assume the Kore Nation holds the preimage
on the bridge. Corrective doctrine: the preimage is known only
to the sovereign claimant until reveal. The bridge holds the
hash lock, not the preimage.

### 9.3 Pitfall 3 — Treating partial fills as inventory

Candidates sometimes treat a partial fill as an inventory
update. Corrective doctrine: partial fills live in the
`PartialFillBuffer` and do not touch inventory until the
swap completes.

### 9.4 Pitfall 4 — Approving a custody move with a single signature

Candidates sometimes forget the threshold-signature discipline
and attempt a single-signature custody move. Corrective
doctrine: the quorum is 3-of-5; attempts below quorum are
refused by the HSM.

### 9.5 Pitfall 5 — Failing to rotate witness committee

Candidates sometimes hold a witness committee beyond its
rotation window. Corrective doctrine: rotate per sovereign
cadence; hold-over is a Bond breach.

### 9.6 Pitfall 6 — Assuming fee partition is runtime-modifiable

Candidates sometimes assume the fee partition can be modified
at runtime. Corrective doctrine: the partition is defined by
the corridor manifest; modifications go through the Board's
`FeePartitionRatifier`.

### 9.7 Pitfall 7 — Authoring the incident dossier retrospectively

Candidates sometimes compose the incident dossier after the
intervention. Corrective doctrine: the dossier is authored
concurrently with the intervention; retrospective authoring is
a Bond breach because the evidence trail must be contemporaneous.

### 9.8 Pitfall 8 — Mis-reading `ClaimProofWindow`

Candidates sometimes read the ClaimProofWindow as a rolling
window. Corrective doctrine: it is a fixed window from the
swap's funding confirmation; outside it, claim fails.

### 9.9 Pitfall 9 — Conflating the corridor manifest with the whitelist

Candidates sometimes conflate the `CorridorManifest` (runtime
configuration) with the `CorridorWhitelist` (ratified
governance record). Corrective doctrine: the whitelist is
governance, the manifest is runtime; they must be consistent,
but they are distinct records.

### 9.10 Pitfall 10 — Expecting KoreChain to be transactional

Candidates sometimes expect KoreChain to participate in the
swap's atomicity. Corrective doctrine: KoreChain is the
sovereign memory; it is not a transactional participant. Swap
atomicity is on the two legs of the HTLC.

### 9.11 Pitfall 11 — Treating sovereign intervention as a normal path

Candidates sometimes plan for sovereign intervention as if it
is a normal path. Corrective doctrine: intervention is the
exceptional path; it is expensive, reviewed, and anchored
explicitly.

### 9.12 Pitfall 12 — Holding KoreID persona beyond sovereign role

Candidates sometimes use a sovereign persona from a role they
no longer hold. Corrective doctrine: personas are bound to
roles; role exit retires the persona.

## 10. Exam Preparation Map

| Topic | Outcomes | Handbook § | Lab | Mock Exam § | Case |
|-------|----------|------------|-----|-------------|------|
| T-01 Lifecycle | 01, 05, 06, 13 | §4.1, §5.1 | L-01, L-02 | A, B | C-01, C-02 |
| T-02 HTLC | 02 | §4.1, §7.1 | L-03 | A, C | C-01 |
| T-03 Custody | 03 | §4.2 | L-04 | A, B | C-03 |
| T-04 Witnesses | 04 | §4.1.2 | L-05 | B | C-04 |
| T-05 Inventory | 11, 12 | §4.1.2 | L-06 | A, B | C-05 |
| T-06 Reentrancy / Partial | 08, 09 | §4.1.2, §9 | L-07 | B, C | C-06 |
| T-07 Fees | 10 | §4.1.2 | L-08 | A | C-07 |
| T-08 Attestations | 11 | §4.1.2, §4.3 | L-09 | A | C-08 |
| T-09 Corridor | 12 | §4.4 | L-10 | A | C-09 |
| T-10 Intervention | 14, 15 | §4.1.2, §5.3 | L-10 | B, D | C-10 |
| T-11 Regulatory | 16 | §6 | — | A, D | — |

## 11. Reading List

1. KoreBridge whitepaper (`docs/whitepapers/korebridge.md`).
2. KoreVault whitepaper (`docs/whitepapers/korevault.md`).
3. KoreChain whitepaper (`docs/whitepapers/korechain.md`).
4. Kore Nation constitutional whitepaper
   (`docs/whitepapers/korenation.md`).
5. Sentinel whitepaper (`docs/whitepapers/sentinel.md`).
6. LICK whitepaper (`docs/whitepapers/lick.md`).
7. `Sentinel.Module/Enums/SentinelEnums.cs`.
8. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`.
9. `RailSync.Module/Services/UniversalVisibilityService.cs`.
10. ISO 20022 tokenisation messaging usage guideline.
11. FATF Recommendation 16 (VASPs, Travel Rule).
12. FATF Recommendation 15 (VASP definitions).
13. MiCAR Regulation (EU) 2023/1114.
14. MAS PS-N02 (DPT and DPT-gateway).
15. UK JMLSG cryptoasset guidance.
16. BIS CPMI, `Cross-border payments and DLT
    interoperability`.
17. BIS CPMI-IOSCO PFMI, with Principles 3, 17, 23.
18. FSB report, `Regulation, Supervision and Oversight of
    Crypto-Asset Activities and Markets`.
19. NIST SP 800-63-3 (Digital Identity).
20. FIPS 140-3 (Cryptographic Module Validation).
21. RFC 2104 (HMAC).
22. RFC 4122 (UUID).
23. RFC 6234 (SHA-2 family).
24. Kore Nation Bond of Honour.
25. Honour Ledger sovereign operating doctrine.
26. Sandbox corridor manifest bundle
    (`corridor:sandbox:ka-dlt-bas-a`).
27. Sovereign client SDK reference.
28. Kore Academy Board of Examiners standing orders.
29. Kore Nation reliability chamber runbooks.
30. Kore Academy revision history (cohort 001 onwards).

## 12. Closing Statement

This handbook is the sovereign textbook of the KoreChain-DLT
Bridge & Atomic Swap Associate credential. It is exhaustive
by design and authored under sovereign discipline. The
candidate who reads it cover-to-cover, rehearses the lab, and
defends the cases is on pathway to a sovereign career in
bridge engineering at the Kore Nation.

The Bond of Honour is the sovereign covenant under which this
handbook is authored. Faculty are reminded of that covenant in
every teaching session; candidates are reminded of it in every
lab and every viva; examiners are reminded of it in every mark.
The handbook itself is written to the sovereign standard it
examines, and the Board of Examiners holds it to that standard.

## 13. Appendix A — Sovereign language style sheet

- "Admits" / "denies" — gateway acts.
- "Funds" / "refunds" — bridge acts.
- "Proposes" / "claims" — originator / claimant acts.
- "Attests" — witness acts.
- "Anchors" — chain acts.
- "Ratifies" — Board acts.
- "Intervenes" — sovereign acts under quorum.

Faculty correct deviations in the moment.

## 14. Appendix B — Canonical envelope shapes

### 14.1 SwapProposal

```json
{
  "type": "bridge.swap.propose",
  "proposal_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "corridor": "corridor:sandbox:ka-dlt-bas-a",
  "leg_a": {
    "ledger": "kn-fiat",
    "asset_class": "FIAT",
    "currency": "ZAR",
    "amount_minor": 1000000000
  },
  "leg_b": {
    "ledger": "external-chain",
    "asset_class": "USDC",
    "amount_minor": 50000000
  },
  "hash_lock": "6a3f7b3c...redacted...8b2a",
  "expiry": "2026-01-01T09:30:00Z",
  "proposer_persona": "persona:kn:sandbox:ka-dlt-bas-a:candidate-001"
}
```

### 14.2 FundingReceipt

```json
{
  "type": "bridge.swap.fund.receipt",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "leg": "A",
  "amount_minor": 1000000000,
  "funding_persona": "persona:kn:bridge:funder:01",
  "signed_at": "2026-01-01T09:00:12Z"
}
```

### 14.3 ClaimRequest

```json
{
  "type": "bridge.swap.claim",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "preimage": "0x....redacted....",
  "claimant_persona": "persona:kn:bridge:claimant:sandbox-001"
}
```

### 14.4 SovereignIntervention

```json
{
  "type": "bridge.intervention.invoke",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "quorum": [
    "persona:kn:board:reliability:01",
    "persona:kn:board:reliability:02",
    "persona:kn:board:reliability:03"
  ],
  "witness_committee": [
    "persona:kn:witness:sandbox:01",
    "persona:kn:witness:sandbox:02",
    "persona:kn:witness:sandbox:03"
  ],
  "narrative": "Beneficiary chain validator outage; sovereign rescue.",
  "invoking_persona": "persona:kn:registrar:01"
}
```

### 14.5 BridgeAttestation

```json
{
  "type": "bridge.attestation.publish",
  "attestation_id": "b1c2d3e4-f5a6-47b8-c9d0-1234567890ab",
  "as_of": "2026-01-01T09:15:00Z",
  "inventory_digest": "e1...redacted...4c",
  "state_digest": "a9...redacted...7d",
  "witness_set": [
    "persona:kn:witness:sandbox:01",
    "persona:kn:witness:sandbox:02",
    "persona:kn:witness:sandbox:03"
  ]
}
```

## 15. Appendix C — Extended STRIDE threat model

### 15.1 Spoofing

- Threat: a counterparty submits a proposal impersonating a
  sovereign persona.
- Defence: LICK envelope over canonical body with HSM-bound
  key; KoreID persona certificate; device binding.

### 15.2 Tampering

- Threat: a proposal is tampered in transit.
- Defence: TLS 1.3; LICK signature over canonical body; evidence
  anchors.

### 15.3 Repudiation

- Threat: a swap participant denies participation after the
  fact.
- Defence: witness attestations; KoreChain anchors; signed
  envelopes.

### 15.4 Information disclosure

- Threat: swap details leaked to unauthorised parties.
- Defence: TLS 1.3; encryption at rest; sovereign entitlement
  discipline on reads.

### 15.5 Denial of service

- Threat: a bursty counterparty exhausts bridge throughput.
- Defence: gateway rate limiting; bridge throughput caps at
  `SwapProposalService`; KorePulse back-pressure.

### 15.6 Elevation of privilege

- Threat: an operator attempts to invoke a privileged act
  (custody move, sovereign intervention) unilaterally.
- Defence: threshold signatures; quorum gates; Board ratification.

## 16. Appendix D — Sovereign glossary (long form)

- **Attestation.** A cryptographically signed assertion by a
  sovereign witness about a chain event or bridge state.
- **Bridge inventory.** The live per-asset-class, per-corridor
  inventory held by the Kore Nation bridge.
- **Bond of Honour.** The sovereign covenant binding every
  operator.
- **BridgeCustodyKey.** The threshold-signed custody key.
- **Claim.** The sovereign act of revealing the preimage and
  receiving leg B.
- **ClaimProofWindow.** The fixed window within which claim
  proofs are valid.
- **ClaimWitness.** The subsystem verifying preimage reveal.
- **Corridor.** The sovereign pair (origin, beneficiary) over
  which swaps are admitted.
- **CorridorWhitelist.** The ratified whitelist of permitted
  corridors per counterparty.
- **EvidenceAnchorer.** The subsystem anchoring bridge evidence
  to KoreChain.
- **Fee partition.** The split of fees across Kore Nation,
  corridor, and operator accounts.
- **FeeRouter.** The subsystem enacting the fee partition.
- **Funding.** The act of transferring leg A into sovereign
  custody.
- **HashLock.** The SHA-256 digest whose preimage unlocks the
  claim.
- **HTLC.** The sovereign cross-ledger contract.
- **Hub node.** A rail node whose crossing is the canonical
  gate for APO promotion (shared with core platform).
- **Inventory.** See Bridge inventory.
- **Leg.** One of the two sides of a swap.
- **PartialFillBuffer.** The transient buffer for partial
  fills.
- **Preimage.** The sovereign secret known to the claimant.
- **Proposal.** The originator's envelope initiating a swap.
- **ReentrancyGuard.** The state-lock discipline against
  re-entrant invocation.
- **Refund.** The act of returning leg A on expiry or
  counterparty failure.
- **RefundConductor.** The subsystem invoking the refund.
- **SovereignIntervention.** The quorum-gated rescue primitive.
- **SwapProposal.** The originator's proposal envelope.
- **SwapRefundPath.** The deterministic refund sequence.
- **SwapState.** The atomic swap lifecycle enum.
- **SwapTelemetry.** The telemetry stream of swap health
  metrics.
- **Threshold signature.** A cryptographic signature requiring
  a quorum of custodians to produce.
- **Time-lock.** The sovereign time-bound on an HTLC.
- **UETR.** The sovereign transaction reference (shared with
  core platform).
- **Witness.** A sovereign observer attesting to a swap event.
- **WitnessCommittee.** The sovereign validator set.

## 17. Appendix E — Handbook revision history

| Revision | Date | Summary |
|----------|------|---------|
| 001 | Inaugural | First authoring per `docs/whitepapers/build/courses/AUTHORING_BRIEF.md` |

Subsequent revisions are ratified by the Board of Examiners
(DLT chamber).

## 18. Appendix F — Extended cross-module flows

### 18.1 Flow D — Witness committee rotation mid-swap

A witness committee rotates while a swap is in flight.
Rotations are hot; in-flight swaps are attested under the
committee version seen at proposal admission. The rotation is
anchored on KoreChain; the observability dashboard records the
transition.

### 18.2 Flow E — Attestation failure and recovery

A scheduled BridgeAttestation anchor fails to land on
KoreChain due to a chain validator outage. The attestation
retries on back-off; Sentinel opens `CASE_OPEN`. On chain
recovery, the anchor lands; Omnivision UV reconciles.

### 18.3 Flow F — Corridor whitelist supersession

A corridor whitelist is superseded by a ratified update. The
old whitelist is retired; the manifest hot-reloads; in-flight
swaps complete under the old manifest version captured on
their `gw_policy_decision` row.

### 18.4 Flow G — Custody key rotation mid-swap

A custody key family is rotated while a swap is in flight. The
old family is retired; the in-flight swap is signed under the
old family within the grace window; new swaps use the new
family.

### 18.5 Flow H — Fee partition ratification

A fee partition update is ratified by the Board. The new
partition takes effect at the next whole hour; in-flight swaps
use the partition captured at proposal admission.

## 19. Appendix G — Additional pitfalls

### 19.1 Pitfall 13 — Assuming preimage reveal is a transaction

Candidates sometimes model preimage reveal as a transaction on
the sovereign chain. Corrective doctrine: preimage reveal is a
cryptographic fact, not a transaction; it is witnessed and
anchored, but not itself a transaction.

### 19.2 Pitfall 14 — Treating the bridge as a custodian

Candidates sometimes describe the bridge as a custodian.
Corrective doctrine: KoreVault is the custodian; the bridge is
the executive. Inventory lives in KoreVault; KoreBridge operates
over it.

### 19.3 Pitfall 15 — Overloading the WitnessCommittee

Candidates sometimes ask witnesses to do too much (sign
transactions, author dossiers). Corrective doctrine:
witnesses attest; they do not sign transactions or author
dossiers.

### 19.4 Pitfall 16 — Assuming MiCAR is optional for non-EU corridors

Candidates sometimes assume MiCAR applies only to EU corridors.
Corrective doctrine: where a counterparty is an EU-based CASP,
MiCAR applies regardless of the originator's jurisdiction.

### 19.5 Pitfall 17 — Ignoring MAS PS-N02 for Singapore corridors

Candidates from outside Singapore sometimes overlook MAS rules.
Corrective doctrine: Singapore-touching corridors are bound by
PS-N02.

### 19.6 Pitfall 18 — Treating sovereign intervention as self-help

Candidates sometimes think the Reliability chamber may invoke
intervention unilaterally. Corrective doctrine: intervention
requires quorum, witness countersignature, and a written
narrative; it is not self-help.

## 20. Appendix H — Extended regulatory sovereign interpretation

### 20.1 ISO 20022 tokenisation — sovereign interpretation

The Kore Nation treats ISO 20022 tokenisation messaging as
the sovereign floor for institutional swap messaging. Every
`SwapProposal` follows the applicable tokenisation shape; every
`BridgeAttestation` follows the applicable reporting shape;
optional fields applicable to the swap must be populated
exhaustively.

### 20.2 FATF Rec 16 — sovereign interpretation

FATF Recommendation 16 is interpreted as requiring a complete
originator and beneficiary attribution chain on every swap,
including Kore Nation operator persona and counterparty VASP
certificate. The attribution is bound to the LICK envelope.

### 20.3 MiCAR — sovereign interpretation

MiCAR is the sovereign floor for EU CASP obligations. The Kore
Nation's discipline exceeds MiCAR in several respects:
threshold-signed custody, continuous witness attestation, and
sovereign intervention.

### 20.4 MAS PS-N02 — sovereign interpretation

MAS PS-N02 is the sovereign floor for Singapore DPT gateway
operations. The Kore Nation binds MAS risk-management and
disclosure disciplines to KoreBridge operations touching
Singapore counterparties.

### 20.5 UK JMLSG — sovereign interpretation

UK JMLSG is the sovereign onboarding floor for UK counterparty
onboarding. The Kore Nation's onboarding discipline exceeds
JMLSG through continuous sovereign-persona discipline.

### 20.6 NIST SP 800-63-3 — sovereign interpretation

The KoreID persona binding and the HSM key custody satisfy
NIST SP 800-63-3 IAL, AAL, and FAL as continuous postures.

### 20.7 FIPS 140-3 — sovereign interpretation

FIPS 140-3 module validation is the floor for HSM selection;
only FIPS-validated families are registered.

## 21. Appendix I — Bridge corridor inventory sovereign drill

### 21.1 Canonical drill

The canonical end-of-day drill for bridge inventory:

1. Primary snapshot of `bridge_inventory` at `T-0`.
2. Primary snapshot of `compartment` (bridge-kind) at `T-0`.
3. KoreChain anchors up to `T-0` collected.
4. Omnivision UV computes drift across layers.
5. Zero material drift is the sovereign posture.
6. Any residual drift opens `CASE_OPEN` on Sentinel.

### 21.2 Zero-drift posture

Material drift is any drift that would change a `BridgeInventory`
balance or a `compartment` `ApoState`.

### 21.3 Drift resolution

Drift is resolved via the recovery envelope and, where necessary,
SovereignIntervention.

## 22. Appendix J — Observed cohort anti-patterns

- Hand-crafting SwapProposal envelopes without canonicalisation.
- Copy-pasting a preimage across test runs.
- Treating the sandbox preimage as production.
- Forgetting to rotate witness committee references.
- Mis-reading the fee partition as percentage values (they are
  minor units in the config).
- Ignoring the corridor manifest version captured on the
  proposal admission.

## 23. Appendix K — Cohort pace guidance

| Week | Focus | Handbook | Lab |
|------|-------|----------|-----|
| 1 | Orientation and KoreBridge | §3, §4.1 | L-01 |
| 2 | HTLC and custody | §4.1, §4.2, §7.1–7.3 | L-02, L-03 |
| 3 | Witnesses and attestations | §4.1.2, §4.3 | L-04, L-05 |
| 4 | Reentrancy, partial fills, fees | §4.1, §7.5, §7.9–7.10, §9 | L-06, L-07, L-08 |
| 5 | Corridor governance and regulatory | §4.4, §6 | L-09 |
| 6 | Integration and intervention | §5.3, §7.6, §8 | L-10 |

## 24. Appendix L — Advisory reading beyond the syllabus

- BIS working papers on DLT interoperability.
- IMF FinTech notes on cross-border crypto.
- EU ESMA technical standards under MiCAR.
- MAS consultation papers on DPT gateway rules.
- UK FCA cryptoasset notices.
- Kore Nation Board of Reliability minutes (reading room).

## 25. Appendix M — Hand-examination checklist

The candidate should, unaided, be able to:

1. Identify a SwapProposal envelope shape.
2. Identify the hash lock field.
3. Identify the expiry.
4. Identify leg A and leg B.
5. Identify the proposer persona.
6. Identify a funding receipt.
7. Identify a witness attestation.
8. Identify a preimage reveal event.
9. Identify a claim witness report.
10. Identify a refund conductor event.
11. Identify a SovereignIntervention envelope.
12. Identify a BridgeAttestation anchor.
13. Identify a fee ledger row.
14. Identify a corridor whitelist row.
15. Identify a BridgeIncidentDossier.
16. Identify a SwapState transition row.
17. Identify an ApoState on a bridge compartment.
18. Identify a TransactionState value on a related transaction.
19. Identify a Sentinel case file attached to a swap.
20. Identify a KoreChain anchor reference.

## 26. Appendix N — Additional worked exemplars

### 26.1 Exemplar 6 — Witness rotation mid-flight

A witness committee rotates while a swap is in flight. The
swap completes under the committee version captured at
admission; the new committee attests subsequent swaps. The
rotation is anchored on KoreChain; Omnivision reconciles no
drift.

### 26.2 Exemplar 7 — Fee partition change at hour boundary

The Board ratifies a new fee partition at 14:30; the new
partition takes effect at 15:00. Swaps in flight at 14:45 use
the old partition; swaps admitted at 15:01 use the new.

### 26.3 Exemplar 8 — Counterparty certificate expiry

A counterparty VASP certificate expires mid-swap. The swap is
paused at its current phase; Sentinel opens `CASE_ELEVATED`;
the Corridor Chamber ratifies a renewal; the swap resumes.

### 26.4 Exemplar 9 — Reentrancy with witness complicity

A hostile witness attempts a reentrancy attack. The
`ReentrancyGuard` still defends; the witness persona is
retired; the Honour Ledger opens a row.

### 26.5 Exemplar 10 — Cross-jurisdictional regulatory conflict

A corridor admits a swap where the originator's jurisdiction
(EU, MiCAR) and the beneficiary's jurisdiction (Singapore,
MAS) have differing rules. The sovereign posture is that the
stricter rule applies; the Compliance chamber reviews.

## 27. Appendix O — Faculty and Board addresses

The handbook closes with the addresses of the faculty and Board
chambers available for candidate inquiries. Candidates address
all inquiries through the sovereign channels; ad-hoc contact is
not permitted and is recorded as a Bond note.

## 28. Appendix P — Additional advisory on honour

Honour is not a decoration but a discipline. The bridge
operator's honour is the Kore Nation's honour. Every swap is a
sovereign act; every refund is a sovereign act; every
intervention is a sovereign act. The candidate who carries this
handbook carries a sovereign charge, and is to be trusted
accordingly.

## 29. Appendix Q — Final note on discipline

The Kore Nation does not admit bridge operators on the strength
of their enthusiasm. It admits them on the strength of their
discipline. This handbook is the sovereign standard against
which the discipline is measured; the Board of Examiners is
the sovereign chamber that measures it. The candidate who
accepts the discipline accepts the credential; the candidate
who does not does not.

## 30. Appendix R — Extended module deep-dive: KoreBridge internal services

The KoreBridge module is internally composed of a coordinated
set of services. The Associate candidate is expected to
recognise each by name and by charter.

### 30.1 SwapProposalService

- **Charter.** Receive `SwapProposal` envelopes, validate
  canonical body, resolve corridor, verify counterparty
  certificate, admit or deny.
- **Inputs.** Gateway-admitted proposals.
- **Outputs.** `bridge.proposal.created` events; denied
  proposals are surfaced to the originator with a policy
  reason.
- **Failure modes.** Corridor not in whitelist, expiry outside
  sovereign tolerance, counterparty certificate expired,
  canonical body fails verification.

### 30.2 BridgeFunder

- **Charter.** Execute leg A funding against the sovereign
  vault compartment; hold partial fills in the
  `PartialFillBuffer`.
- **Inputs.** Accepted proposals.
- **Outputs.** `bridge.swap.funded` events; funding receipts.
- **Failure modes.** Vault compartment not at
  `ApoState.AVAILABLE (2)`; partial fill blocked by buffer
  policy; HSM quorum refused.

### 30.3 ClaimWitness

- **Charter.** Verify preimage reveal; advance swap to
  `CLAIMED`.
- **Inputs.** Claim requests.
- **Outputs.** `bridge.swap.claimed` events; claim reports.
- **Failure modes.** Preimage mismatch; claim outside
  `ClaimProofWindow`; reentrancy attempt; leg B not fully
  funded.

### 30.4 RefundConductor

- **Charter.** Invoke the refund path on expiry or
  counterparty failure.
- **Inputs.** HtlcTimekeeper expiry signals; counterparty
  failure flags.
- **Outputs.** `bridge.swap.refunded` events.
- **Failure modes.** Compartment release fails; evidence
  anchor fails.

### 30.5 HtlcTimekeeper

- **Charter.** Enforce sovereign time-bounds on HTLC expiry.
- **Inputs.** Swap rows at `PROPOSED` or `FUNDED` with expiry
  timestamps.
- **Outputs.** Expiry signals.
- **Failure modes.** Clock drift; NTP failure.

### 30.6 ReentrancyGuard

- **Charter.** Prevent re-entrant invocation of claim or
  refund paths.
- **Inputs.** Claim and refund invocations.
- **Outputs.** Admit or deny with
  `reason=reentrancy`.
- **Failure modes.** State lock stale (long-lived lock
  monitor catches).

### 30.7 PartialFillBuffer

- **Charter.** Absorb partial funding; prevent inventory
  corruption.
- **Inputs.** Partial funding events.
- **Outputs.** Buffered rows; release-to-inventory events on
  full funding.
- **Failure modes.** Buffer overflow (policy-rejected).

### 30.8 BridgeInventory

- **Charter.** Maintain the live per-asset-class,
  per-corridor inventory ledger.
- **Inputs.** Funded, claimed, refunded events.
- **Outputs.** Inventory digest at every update.
- **Failure modes.** Reconciliation drift against
  compartments.

### 30.9 SwapTelemetry

- **Charter.** Emit health metrics (throughput, queue depth,
  expiry drift, drift score).
- **Inputs.** Internal service metrics.
- **Outputs.** OpenTelemetry spans; Sentinel feed.
- **Failure modes.** Back-pressure on telemetry sink.

### 30.10 FeeRouter

- **Charter.** Partition fees per corridor manifest.
- **Inputs.** Claimed events; corridor manifest version.
- **Outputs.** Fee ledger rows.
- **Failure modes.** Partition version mismatch (policy
  rejects; fees not posted until resolved).

### 30.11 BridgeAttestation emitter

- **Charter.** Emit `BridgeAttestation` records at cadence.
- **Inputs.** Inventory and state digests; witness signatures.
- **Outputs.** Attestation events; KoreChain anchors.
- **Failure modes.** Anchor retry; witness shortfall.

### 30.12 WitnessCommittee

- **Charter.** Attest to dual-chain events.
- **Inputs.** Chain event observations.
- **Outputs.** Witness attestations.
- **Failure modes.** Witness unavailable; quorum shortfall.

### 30.13 BridgeKeyRotator

- **Charter.** Rotate custody key families quarterly.
- **Inputs.** Rotation schedule.
- **Outputs.** Rotation events; new key family registrations.
- **Failure modes.** HSM unavailability during rotation.

### 30.14 SovereignInterventionCoordinator

- **Charter.** Execute SovereignIntervention under quorum and
  witness countersignature.
- **Inputs.** Intervention requests from Reliability chamber.
- **Outputs.** Intervention anchors; dossier entries.
- **Failure modes.** Quorum shortfall; witness refusal.

### 30.15 BridgeIncidentDossier authoring

- **Charter.** Author contemporaneous incident dossiers.
- **Inputs.** Incident signals.
- **Outputs.** Canonical dossier records; KoreChain anchors.
- **Failure modes.** Retrospective authoring is a Bond breach
  (policy rejects).

## 31. Appendix S — KoreVault bridge compartments in depth

### 31.1 Compartment kinds

KoreVault compartments are of kinds: `retail`, `institutional`,
`treasury`, `bridge`. The `bridge` kind holds bridge
inventory; it is managed by KoreBridge, not by the originator.

### 31.2 Compartment APO semantics for bridge

- `VISIBLE (0)` — compartment exists and balance is reported.
- `DEPENDABLE (1)` — balance is encumbered against an in-flight
  swap; no further encumbrance may proceed.
- `AVAILABLE (2)` — balance is free for funding; a swap may
  encumber it.
- `SPENDABLE (3)` — balance has been released to the counterparty
  chain; the compartment is settled out.

The promotion is enforced by `VaultApoPromoter` with evidence
from the bridge and KoreChain.

### 31.3 Compartment reconciliation

`VaultCompartmentReconciler` reconciles compartment state
against the bridge inventory ledger every 15 minutes. Any
material drift opens `CASE_OPEN` on Sentinel.

### 31.4 Compartment locks

`VaultCompartmentLocker` locks a compartment during swap
execution. Locks are released on completion. Stuck locks are
monitored; a lock held beyond 90 minutes opens `CASE_ELEVATED`.

### 31.5 HSM binding

Every compartment custody key is HSM-bound under Azure Key
Vault. The key family registry tracks quorum parameters and
rotation state. Rotation is quarterly with a 30-minute grace
window during which both old and new families are valid for
signing.

## 32. Appendix T — Extended KoreChain anchor semantics

### 32.1 Anchor kinds

KoreChain anchors in the bridge context are of kinds:

- `bridge.swap.evidence` — swap lifecycle evidence bundle.
- `bridge.attestation` — periodic attestation.
- `bridge.intervention` — sovereign intervention record.
- `bridge.incident.dossier` — incident dossier.
- `bridge.corridor.whitelist` — ratified whitelist.
- `bridge.custody.rotation` — custody key rotation.

### 32.2 Anchor retention

All anchors are retained indefinitely on KoreChain. The off-chain
index is retained for seven years; deeper history is retrieved
from the chain itself.

### 32.3 Anchor verification

Candidates verify anchors by:

1. Retrieving the anchor reference from the KoreChain index.
2. Reading the anchor on-chain by height and hash.
3. Verifying the anchored digest against the off-chain artefact.

The verification is a sovereign skill; candidates practise it
in L-09.

## 33. Appendix U — KoreNation corridor plane in depth

### 33.1 CorridorChamber composition

The Corridor Chamber is composed of:

- Board of Reliability representative (chair).
- Compliance chamber representative.
- Treasury chamber representative.
- External counterparty liaison (non-voting observer).

Ratification requires a 3-of-3 vote of voting members.

### 33.2 Corridor ratification cadence

Corridor whitelists are ratified quarterly with ad-hoc
supplementary ratification for counterparty onboarding or
exceptional corridor changes.

### 33.3 Corridor retirement

Corridors are retired by Board minute; retirement is anchored
on KoreChain; retired corridors are removed from the runtime
manifest at the next manifest hot-reload.

### 33.4 Corridor observer access

Regulators and external auditors observe corridor ratifications
under sovereign warrant; observer seats are recorded on the
cohort evidence seal for Academy exercises.

## 34. Appendix V — Swap lifecycle event topology

The canonical event topology emitted by KoreBridge:

| Topic | Events |
|-------|--------|
| `bridge.proposal` | `created`, `denied` |
| `bridge.swap` | `funded`, `claimed`, `refunded`, `stuck`, `cancelled` |
| `bridge.intervention` | `invoked`, `resolved` |
| `bridge.attestation` | `published`, `anchored` |
| `bridge.inventory` | `updated`, `reconciled`, `drift` |
| `bridge.witness` | `attested`, `rotated`, `retired` |
| `bridge.fee` | `posted`, `reversed` |
| `bridge.custody` | `rotated`, `retired` |

All events carry the sovereign operator persona and the
corridor reference. Events are retained on the sovereign
event store for seven years.

## 35. Appendix W — Additional worked exemplar: incident dossier

### 35.1 Scenario

A swap enters `STUCK` due to a hostile counterparty who refuses
preimage reveal. Board intervenes; dossier is authored.

### 35.2 Canonical dossier entries

- **Incident ID.** `BID-2026-001`.
- **Swap reference.** `a1b2c3d4-e5f6-4789-ab01-23456789cdef`.
- **Phase.** FUNDED.
- **Counterparty.** `vasp:external:example-001`.
- **Evidence collected.** Funding receipts, witness
  attestations, preimage request, counterparty refusal log.
- **Witness testimony.** Three sovereign witnesses attest to
  the refusal.
- **Sovereign decision.** Invoke intervention; resolve to
  `REFUNDED`; revoke counterparty certificate.
- **Anchor references.** Two KoreChain anchors (evidence and
  intervention).
- **Post-incident review.** Corridor whitelist updated to
  retire counterparty.

### 35.3 Doctrinal learning

The candidate who authors this dossier practises the sovereign
discipline of contemporaneous evidence, sovereign decision
under quorum, and regulatory reporting.

## 36. Appendix X — Additional pitfalls in depth

### 36.1 Pitfall 19 — Timestamping with workstation clock

Candidates sometimes timestamp envelopes with a workstation
clock that is drifted. Corrective doctrine: NTP-sync the
workstation; sovereign timestamps are authoritative.

### 36.2 Pitfall 20 — Reusing proposal IDs

Candidates sometimes reuse a proposal ID across retries.
Corrective doctrine: every retry uses a new UUIDv4 proposal
ID; the retry is a new proposal; idempotency is governed by
`IdempotencyTicket` (shared with core platform), not by
proposal ID.

### 36.3 Pitfall 21 — Attempting to claim on the originating ledger

Candidates sometimes attempt claim on the originating ledger.
Corrective doctrine: claim is on the beneficiary ledger.

### 36.4 Pitfall 22 — Interpreting `CANCELLED` as failure

Candidates sometimes interpret `SwapState.CANCELLED` as
failure. Corrective doctrine: `CANCELLED` is the terminal state
for a swap that was proposed but never funded; it is neither
success nor failure; it is the neutral terminal.

### 36.5 Pitfall 23 — Forgetting witness availability windows

Candidates sometimes schedule swaps in windows when witnesses
are unavailable (rotation windows). Corrective doctrine: the
sovereign calendar publishes witness availability windows;
candidates respect them.

## 37. Appendix Y — Sovereign calendar

- Witness rotation: quarterly, 07:00 UTC first Wednesday of
  the quarter, 60-minute window.
- Custody key rotation: quarterly, 05:00 UTC first Tuesday of
  the quarter, 30-minute window.
- Corridor whitelist ratification: quarterly, Board meeting.
- Attestation cadence: 15 minutes (continuous).
- Omnivision reconciliation: 15 minutes (continuous).
- Sovereign intervention: on invocation (not calendared).

## 38. Appendix Z — Closing doctrine

The handbook closes on a sovereign doctrine point. The bridge
operator at the Associate tier operates under sovereign watch;
sovereign instruments pass through the operator's hands; every
press of a button is a sovereign act. This is not a figure of
speech; it is a sovereign fact. The Associate credential is
awarded on the standard of operators who accept that fact as a
binding sovereign condition.

## 39. Appendix AA — Extended envelope samples

### 39.1 Denied proposal

```json
{
  "type": "bridge.proposal.denied",
  "proposal_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "reason": "corridor_not_whitelisted",
  "corridor": "corridor:sandbox:unknown-01",
  "denied_at": "2026-01-01T08:59:31Z"
}
```

### 39.2 Witness attestation

```json
{
  "type": "bridge.witness.attest",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "chain": "kn-fiat",
  "event_hash": "0x....redacted....",
  "witness_persona": "persona:kn:witness:sandbox:01",
  "attested_at": "2026-01-01T09:00:14Z"
}
```

### 39.3 Fee ledger row

```json
{
  "type": "bridge.fee.posted",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "kn_share_minor": 6000,
  "corridor_share_minor": 3000,
  "operator_share_minor": 1000,
  "currency": "ZAR",
  "posted_at": "2026-01-01T09:03:05Z"
}
```

### 39.4 Refund event

```json
{
  "type": "bridge.swap.refunded",
  "swap_id": "a1b2c3d4-e5f6-4789-ab01-23456789cdef",
  "refunded_at": "2026-01-01T09:30:05Z",
  "refund_persona": "persona:kn:bridge:refund:conductor:01"
}
```

## 40. Appendix BB — Doctrinal cross-references with core platform

The KoreChain-DLT Bridge track shares doctrinal ground with
the Core Platform track in several respects. The candidate
should recognise the cross-references:

- **LICK.** The envelope signing discipline is shared. Bridge
  proposals are LICK-signed on the same envelope shape as
  gateway requests.
- **UETR.** Bridge swaps carry UETRs for end-to-end
  traceability (shared with the core platform).
- **Sentinel.** Bridge events are watched by Sentinel on the
  same `TransactionState` and `SentinelState` enums.
- **APO pipeline.** Bridge compartments use the same APO
  enum as treasury compartments.
- **EvidenceBroker.** Bridge evidence is sealed and anchored
  through the shared `EvidenceBroker`.
- **IdempotencyTicket.** Bridge retries use the shared
  idempotency discipline.
- **CorridorManifest.** Shared runtime manifest; corridor
  governance is bridge-specific but the manifest shape is
  shared.
- **ActiveActiveTopology.** The bridge runs on the same
  regional topology.
- **BreakGlassProcedure.** The bridge break-glass is a
  specialisation of the shared break-glass under quorum.
- **ReplayLedger.** The bridge replay ledger is an extension
  of the gateway replay ledger.

## 41. Appendix CC — Closing sovereign charge

The Associate candidate reads the handbook end-to-end, rehearses
the lab, defends the cases, and sits the mock examination with
sovereign seriousness. On passing, the candidate receives the
credential and carries the sovereign charge of a bridge
operator. On failing, the candidate reviews, re-reads, and
returns; the Academy is a sovereign institution, not a gauntlet,
and candidates are supported through the discipline.

The last sovereign note: a bridge, for all its technical depth,
is a fiduciary instrument. The Kore Nation's bridge moves
sovereign value across sovereign borders; every operator, at
every tier, is entrusted with that fiduciary charge. The
Associate credential is the first sovereign assertion that the
candidate understands the charge; every subsequent tier is a
deeper understanding of the same charge. The Board of Examiners
is satisfied only when the understanding is sovereign.

## 42. Appendix DD — Final reading recommendation

Candidates who have completed the Associate reading and seek
deeper exposure before the Practitioner programme are
directed to:

- The Kore Nation constitutional whitepaper (re-reading).
- The Sentinel whitepaper (§ on DLT events).
- The Board of Reliability's most recent quarterly minutes.
- The KoreChain validator specification.
- The latest FATF report on VASPs and Travel Rule.
- The latest MiCAR implementing rules from ESMA.
- The latest MAS circular on DPT services.
- The latest UK FCA cryptoasset notice.
- The sovereign reading room's essay collection on
  sovereign custody.

These readings are adjunct and are not assessed at the
Associate tier; they are provided as a sovereign curiosity
channel.

## 43. Appendix EE — Sovereign assumptions restated

For clarity, the handbook restates the sovereign assumptions
under which it is authored. None of these are negotiable at the
Associate tier.

1. The Kore Nation is a sovereign party to every swap it
   operates.
2. The bridge inventory is a sovereign balance sheet.
3. Every swap is LICK-signed and evidence-anchored.
4. Every custody move is threshold-signed.
5. Every intervention is quorum-gated.
6. Every whitelist is ratified.
7. Every witness is sovereign.
8. Every operator is under Bond of Honour.
9. Every artefact is retained for seven years.
10. Every failure is sovereign to address.

## 44. Appendix FF — Declaration of fidelity

The handbook is declared, by the Kore Academy Board of
Examiners (DLT chamber), to be faithful to the KoreBridge,
KoreVault, KoreChain, and KoreNation corridor plane as they
stand at its issuance, and to the sovereign operating doctrine
of the Kore Nation. Revisions are ratified by the same Board
and anchored on KoreChain.

## 45. Appendix GG — Acknowledgement

The handbook acknowledges its anchoring to the production
codebase of the Kore Nation and the sovereign doctrine under
which that codebase is authored. It further acknowledges the
faculty, the examiners, and the candidates who together carry
the sovereign standard. The Bond of Honour is the sovereign
covenant under which this acknowledgement is made.

## 46. Appendix HH — End of handbook

The handbook ends. The candidate, having read it, is now to
commence the lab. The lab runbook, `03-lab-runbook.md`, is the
sovereign operating manual for the laboratory phase. The
runbook assumes handbook literacy and does not re-explain
concepts covered here. Candidates who encounter gaps in the
runbook read back into the handbook, not around it.

The sovereign charge continues.
