# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier.

The handbook covers the anchor modules — KoreBridge, KoreVault, KoreChain, KoreNation (corridor plane) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Bridge & Atomic Swap corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Bridge & Atomic Swap track

The Bridge & Atomic Swap track: *Cross-ledger atomic swaps with sovereign custody binding.*

Its anchor modules are KoreBridge, KoreVault, KoreChain, KoreNation (corridor plane). Its governing concepts include `HTLC`, `SwapProposal`, `BridgeCustodyKey`, `ClaimProofWindow`, `ReentrancyGuard`, `SovereignIntervention` and related production surfaces. Its regulatory anchors are: ISO 20022 asset-tokenisation messaging; FATF Rec 16 Travel Rule (VASP-to-VASP); MiCAR — CASP requirements for crypto-asset services; MAS PS-N02 DPT and DPT-gateway rules; UK JMLSG guidance on cryptoasset onboarding.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Sovereign Auditor tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **HTLC mishandling.** Hashed time-locked contract governing an atomic swap. Incorrect handling produces evidence gaps that survive as Board findings.
- **SwapProposal mishandling.** Originator proposal describing both legs and expiry. Incorrect handling produces evidence gaps that survive as Board findings.
- **BridgeCustodyKey mishandling.** Threshold-signed custody key holding bridge inventory. Incorrect handling produces evidence gaps that survive as Board findings.
- **ClaimProofWindow mishandling.** Window within which claim proofs must be presented. Incorrect handling produces evidence gaps that survive as Board findings.
- **ReentrancyGuard mishandling.** Defence preventing re-entrant claim or refund attempts. Incorrect handling produces evidence gaps that survive as Board findings.
- **SovereignIntervention mishandling.** Quorum-gated primitive rescuing stuck swaps. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO 20022 asset-tokenisation messaging
2. FATF Rec 16 Travel Rule (VASP-to-VASP)
3. MiCAR — CASP requirements for crypto-asset services
4. MAS PS-N02 DPT and DPT-gateway rules
5. UK JMLSG guidance on cryptoasset onboarding

The Sovereign Auditor tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreBridge

#### 4.1.1 Purpose and charter

`KoreBridge` is the sovereign control surface within the Bridge & Atomic Swap track responsible for hashed time-locked contract governing an atomic swap.  Its charter is to make `HTLC` and related corridor evidence attributable, reviewable, and governable within the posture:

> "HTLC construction and sovereign time-bounds."

Every production action on `KoreBridge` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **SwapProposal service surface.** Originator proposal describing both legs and expiry.
- **BridgeCustodyKey service surface.** Threshold-signed custody key holding bridge inventory.
- **ClaimProofWindow service surface.** Window within which claim proofs must be presented.
- **ReentrancyGuard service surface.** Defence preventing re-entrant claim or refund attempts.
- **SovereignIntervention service surface.** Quorum-gated primitive rescuing stuck swaps.
- **BridgeInventory service surface.** Live inventory ledger per asset class and corridor.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/bridge-atomic-swap/korebridge/status`
- `GET /v1/bridge-atomic-swap/korebridge/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korebridge/review`
- `POST /v1/bridge-atomic-swap/korebridge/attest`
- `POST /v1/bridge-atomic-swap/korebridge/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `SwapProposal` in context

`SwapProposal` represents: *Originator proposal describing both legs and expiry.*

Within `KoreBridge`, `SwapProposal` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `SwapProposal` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `BridgeCustodyKey` as governance surface

`BridgeCustodyKey` represents: *Threshold-signed custody key holding bridge inventory.*

At the Sovereign Auditor tier the candidate recognises `BridgeCustodyKey` when it appears in a viva scenario and can describe its relationship to the broader Bridge & Atomic Swap governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreVault

#### 4.2.1 Purpose and charter

`KoreVault` is the sovereign control surface within the Bridge & Atomic Swap track responsible for originator proposal describing both legs and expiry.  Its charter is to make `SwapProposal` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Bridge custody keys under threshold cryptography."

Every production action on `KoreVault` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **BridgeCustodyKey service surface.** Threshold-signed custody key holding bridge inventory.
- **ClaimProofWindow service surface.** Window within which claim proofs must be presented.
- **ReentrancyGuard service surface.** Defence preventing re-entrant claim or refund attempts.
- **SovereignIntervention service surface.** Quorum-gated primitive rescuing stuck swaps.
- **BridgeInventory service surface.** Live inventory ledger per asset class and corridor.
- **SwapTelemetry service surface.** Telemetry stream exposing bridge health metrics.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korevault_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/bridge-atomic-swap/korevault/status`
- `GET /v1/bridge-atomic-swap/korevault/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korevault/review`
- `POST /v1/bridge-atomic-swap/korevault/attest`
- `POST /v1/bridge-atomic-swap/korevault/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `BridgeCustodyKey` in context

`BridgeCustodyKey` represents: *Threshold-signed custody key holding bridge inventory.*

Within `KoreVault`, `BridgeCustodyKey` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `BridgeCustodyKey` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ClaimProofWindow` as governance surface

`ClaimProofWindow` represents: *Window within which claim proofs must be presented.*

At the Sovereign Auditor tier the candidate recognises `ClaimProofWindow` when it appears in a viva scenario and can describe its relationship to the broader Bridge & Atomic Swap governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 KoreChain

#### 4.3.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Bridge & Atomic Swap track responsible for threshold-signed custody key holding bridge inventory.  Its charter is to make `BridgeCustodyKey` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Atomic swap lifecycle — propose, fund, claim, refund."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **ClaimProofWindow service surface.** Window within which claim proofs must be presented.
- **ReentrancyGuard service surface.** Defence preventing re-entrant claim or refund attempts.
- **SovereignIntervention service surface.** Quorum-gated primitive rescuing stuck swaps.
- **BridgeInventory service surface.** Live inventory ledger per asset class and corridor.
- **SwapTelemetry service surface.** Telemetry stream exposing bridge health metrics.
- **PartialFillBuffer service surface.** Transient buffer holding partially-filled swaps.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/bridge-atomic-swap/korechain/status`
- `GET /v1/bridge-atomic-swap/korechain/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korechain/review`
- `POST /v1/bridge-atomic-swap/korechain/attest`
- `POST /v1/bridge-atomic-swap/korechain/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `ClaimProofWindow` in context

`ClaimProofWindow` represents: *Window within which claim proofs must be presented.*

Within `KoreChain`, `ClaimProofWindow` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `ClaimProofWindow` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ReentrancyGuard` as governance surface

`ReentrancyGuard` represents: *Defence preventing re-entrant claim or refund attempts.*

At the Sovereign Auditor tier the candidate recognises `ReentrancyGuard` when it appears in a viva scenario and can describe its relationship to the broader Bridge & Atomic Swap governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.4 KoreNation (corridor plane)

#### 4.4.1 Purpose and charter

`KoreNation (corridor plane)` is the sovereign control surface within the Bridge & Atomic Swap track responsible for window within which claim proofs must be presented.  Its charter is to make `ClaimProofWindow` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Bridge observability — flows, inventory, drift."

Every production action on `KoreNation (corridor plane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.4.2 Subsystems and named components

- **ReentrancyGuard service surface.** Defence preventing re-entrant claim or refund attempts.
- **SovereignIntervention service surface.** Quorum-gated primitive rescuing stuck swaps.
- **BridgeInventory service surface.** Live inventory ledger per asset class and corridor.
- **SwapTelemetry service surface.** Telemetry stream exposing bridge health metrics.
- **PartialFillBuffer service surface.** Transient buffer holding partially-filled swaps.
- **FeeRouter service surface.** Splits fees across Kore Nation, corridor, and operator accounts.

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenation_cor_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/bridge-atomic-swap/korenation_corridor_plane/status`
- `GET /v1/bridge-atomic-swap/korenation_corridor_plane/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korenation_corridor_plane/review`
- `POST /v1/bridge-atomic-swap/korenation_corridor_plane/attest`
- `POST /v1/bridge-atomic-swap/korenation_corridor_plane/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.4.5 `ReentrancyGuard` in context

`ReentrancyGuard` represents: *Defence preventing re-entrant claim or refund attempts.*

Within `KoreNation (corridor plane)`, `ReentrancyGuard` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `ReentrancyGuard` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.4.6 `SovereignIntervention` as governance surface

`SovereignIntervention` represents: *Quorum-gated primitive rescuing stuck swaps.*

At the Sovereign Auditor tier the candidate recognises `SovereignIntervention` when it appears in a viva scenario and can describe its relationship to the broader Bridge & Atomic Swap governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `HTLC`

**Definition.** Hashed time-locked contract governing an atomic swap.

**Doctrinal anchor.** `HTLC` satisfies the pillar *'HTLC construction and sovereign time-bounds.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `HTLC` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `HTLC` with `SwapProposal` because both appear in `KoreBridge`. They are distinct: `HTLC` is hashed time-locked contract governing an atomic swap while `SwapProposal` is originator proposal describing both legs and expiry..


### 5.2 `SwapProposal`

**Definition.** Originator proposal describing both legs and expiry.

**Doctrinal anchor.** `SwapProposal` satisfies the pillar *'Bridge custody keys under threshold cryptography.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreVault`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SwapProposal` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SwapProposal` with `BridgeCustodyKey` because both appear in `KoreVault`. They are distinct: `SwapProposal` is originator proposal describing both legs and expiry while `BridgeCustodyKey` is threshold-signed custody key holding bridge inventory..


### 5.3 `BridgeCustodyKey`

**Definition.** Threshold-signed custody key holding bridge inventory.

**Doctrinal anchor.** `BridgeCustodyKey` satisfies the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BridgeCustodyKey` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BridgeCustodyKey` with `ClaimProofWindow` because both appear in `KoreChain`. They are distinct: `BridgeCustodyKey` is threshold-signed custody key holding bridge inventory while `ClaimProofWindow` is window within which claim proofs must be presented..


### 5.4 `ClaimProofWindow`

**Definition.** Window within which claim proofs must be presented.

**Doctrinal anchor.** `ClaimProofWindow` satisfies the pillar *'Bridge observability — flows, inventory, drift.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreNation (corridor plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ClaimProofWindow` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ClaimProofWindow` with `ReentrancyGuard` because both appear in `KoreNation (corridor plane)`. They are distinct: `ClaimProofWindow` is window within which claim proofs must be presented while `ReentrancyGuard` is defence preventing re-entrant claim or refund attempts..


### 5.5 `ReentrancyGuard`

**Definition.** Defence preventing re-entrant claim or refund attempts.

**Doctrinal anchor.** `ReentrancyGuard` satisfies the pillar *'Defence against re-entrancy and partial-swap exploits.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ReentrancyGuard` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ReentrancyGuard` with `SovereignIntervention` because both appear in `KoreBridge`. They are distinct: `ReentrancyGuard` is defence preventing re-entrant claim or refund attempts while `SovereignIntervention` is quorum-gated primitive rescuing stuck swaps..


### 5.6 `SovereignIntervention`

**Definition.** Quorum-gated primitive rescuing stuck swaps.

**Doctrinal anchor.** `SovereignIntervention` satisfies the pillar *'Recovery via SovereignIntervention primitive.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreVault`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SovereignIntervention` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SovereignIntervention` with `BridgeInventory` because both appear in `KoreVault`. They are distinct: `SovereignIntervention` is quorum-gated primitive rescuing stuck swaps while `BridgeInventory` is live inventory ledger per asset class and corridor..


### 5.7 `BridgeInventory`

**Definition.** Live inventory ledger per asset class and corridor.

**Doctrinal anchor.** `BridgeInventory` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BridgeInventory` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BridgeInventory` with `SwapTelemetry` because both appear in `KoreChain`. They are distinct: `BridgeInventory` is live inventory ledger per asset class and corridor while `SwapTelemetry` is telemetry stream exposing bridge health metrics..


### 5.8 `SwapTelemetry`

**Definition.** Telemetry stream exposing bridge health metrics.

**Doctrinal anchor.** `SwapTelemetry` satisfies the pillar *'HTLC construction and sovereign time-bounds.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreNation (corridor plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SwapTelemetry` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SwapTelemetry` with `PartialFillBuffer` because both appear in `KoreNation (corridor plane)`. They are distinct: `SwapTelemetry` is telemetry stream exposing bridge health metrics while `PartialFillBuffer` is transient buffer holding partially-filled swaps..


### 5.9 `PartialFillBuffer`

**Definition.** Transient buffer holding partially-filled swaps.

**Doctrinal anchor.** `PartialFillBuffer` satisfies the pillar *'Bridge custody keys under threshold cryptography.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `PartialFillBuffer` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `PartialFillBuffer` with `FeeRouter` because both appear in `KoreBridge`. They are distinct: `PartialFillBuffer` is transient buffer holding partially-filled swaps while `FeeRouter` is splits fees across Kore Nation, corridor, and operator accounts..


### 5.10 `FeeRouter`

**Definition.** Splits fees across Kore Nation, corridor, and operator accounts.

**Doctrinal anchor.** `FeeRouter` satisfies the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreVault`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `FeeRouter` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `FeeRouter` with `BridgeAttestation` because both appear in `KoreVault`. They are distinct: `FeeRouter` is splits fees across Kore Nation, corridor, and operator accounts while `BridgeAttestation` is periodic cryptographic attestation of bridge state..


### 5.11 `BridgeAttestation`

**Definition.** Periodic cryptographic attestation of bridge state.

**Doctrinal anchor.** `BridgeAttestation` satisfies the pillar *'Bridge observability — flows, inventory, drift.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BridgeAttestation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BridgeAttestation` with `CorridorWhitelist` because both appear in `KoreChain`. They are distinct: `BridgeAttestation` is periodic cryptographic attestation of bridge state while `CorridorWhitelist` is whitelist of permitted bridge corridors per counterparty..


### 5.12 `CorridorWhitelist`

**Definition.** Whitelist of permitted bridge corridors per counterparty.

**Doctrinal anchor.** `CorridorWhitelist` satisfies the pillar *'Defence against re-entrancy and partial-swap exploits.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreNation (corridor plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CorridorWhitelist` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CorridorWhitelist` with `SwapRefundPath` because both appear in `KoreNation (corridor plane)`. They are distinct: `CorridorWhitelist` is whitelist of permitted bridge corridors per counterparty while `SwapRefundPath` is deterministic refund path if the counterparty fails..



## 6. Regulatory Framework

### 6.1 ISO 20022 asset-tokenisation messaging

The Kore Nation is obligated under *ISO 20022 asset-tokenisation messaging* to maintain sovereign evidence of every operation performed within the Bridge & Atomic Swap corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreBridge` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 FATF Rec 16 Travel Rule (VASP-to-VASP)

The Kore Nation is obligated under *FATF Rec 16 Travel Rule (VASP-to-VASP)* to maintain sovereign evidence of every operation performed within the Bridge & Atomic Swap corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreVault` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 MiCAR — CASP requirements for crypto-asset services

The Kore Nation is obligated under *MiCAR — CASP requirements for crypto-asset services* to maintain sovereign evidence of every operation performed within the Bridge & Atomic Swap corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 MAS PS-N02 DPT and DPT-gateway rules

The Kore Nation is obligated under *MAS PS-N02 DPT and DPT-gateway rules* to maintain sovereign evidence of every operation performed within the Bridge & Atomic Swap corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNation (corridor plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 UK JMLSG guidance on cryptoasset onboarding

The Kore Nation is obligated under *UK JMLSG guidance on cryptoasset onboarding* to maintain sovereign evidence of every operation performed within the Bridge & Atomic Swap corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreBridge` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreBridge` requesting a `HTLC` operation within corridor `corridor:sandbox:bridge-atomic-swap-sa`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreBridge`.
2. `KoreBridge` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `HTLC` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `HTLC` (hashed time-locked contract governing an atomic swap.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `SwapProposal` envelope to `KoreBridge` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreBridge` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `SwapProposal` (originator proposal describing both legs and expiry.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `BridgeCustodyKey` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreNation (corridor plane)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `BridgeCustodyKey` (threshold-signed custody key holding bridge inventory.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `HTLC` in `KoreBridge` and `SwapProposal` in `KoreNation (corridor plane)` to complete atomically. `KoreBridge` succeeds; `KoreNation (corridor plane)` fails.

**Observed path.**

1. `KoreBridge` writes the `HTLC` record with `state_code=1`.
2. `KoreNation (corridor plane)` rejects the `SwapProposal` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreBridge` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 20% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 50% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **75%** aggregate.
- Distinction threshold: **90%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `HTLC` and `SwapProposal` handling.
2. Operational notes tied to `KoreBridge` and `KoreNation (corridor plane)`.
3. A reviewed evidence bundle showing `BridgeCustodyKey` and `ClaimProofWindow` in context.
4. An attributable case note or runbook reference using `ReentrancyGuard` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Bridge & Atomic Swap Sovereign Auditor credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `HTLC`, `SwapProposal`, `BridgeCustodyKey`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
