# KoreChain-DLT — Bridge & Atomic Swap — Architect (KN-X-DLT-BAS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Bridge & Atomic Swap Architect credential (`KN-X-DLT-BAS`, reference `KN-CM-DLT-BAS-X-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Architect tier.

The handbook covers the four anchor modules — KoreBridge, KoreVault, KoreChain, and KoreNation (corridor plane) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The Architect tier is explicitly concerned with system design decisions, protocol specification, threat-modelling methodology, architecture decision records (ADRs), cross-chain topology design, threshold-signing scheme selection, witness committee governance design, integration patterns with external chains, sovereign compliance architecture, and formal review obligations. The Engineer tier established operational competence; the Architect tier establishes the ability to design, specify, and defend the systems that Engineers operate. This handbook addresses all Architect-tier domains in full.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack for `KN-X-DLT-BAS`. The examiner marks against the handbook; the candidate studies from it; the Board of Examiners ratifies its alignment with the production codebase before each cohort commences.

The Bond of Honour is continuous and absolute. It applies from the moment the candidate commences study and persists through certification, renewal, and any subsequent role exercised under this credential. No temporal gap, role change, or system failure suspends the Bond. Any breach — however minor in appearance — is escalated immediately to the Board of Examiners.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as markdown tables; doctrinal statements appear as numbered lists; pull quotes that summarise sovereign obligations appear in blockquotes; architecture decision records appear in the canonical ADR format prescribed in Section 14.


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

The Kore Nation operates the Bridge & Atomic Swap corridor as a sovereign instrument. It is not a commercial offering optimised for throughput alone, nor an experimental protocol subject to informal revision. It is a fiduciary instrument of sovereign settlement — one that binds the Kore Nation, its corridor counterparties, and the individuals who operate it under the same Bond of Honour that governs every sovereign obligation within the Nation.

The handbook exists to inculcate that doctrinal understanding at depth. The Board of Examiners marks candidates against its content; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase during periodic audit inspections. No deviation from the handbook's doctrine is acceptable in examination, in production, or in any supervised work performed under the `KN-X-DLT-BAS` credential.

At the Architect tier, the obligation extends beyond operational fluency. An Architect holding `KN-X-DLT-BAS` is expected to make design decisions that are:

1. Doctrinally grounded — every decision is traceable to a sovereign pillar.
2. Threat-aware — every design surface has an associated threat model.
3. Regulatorily anchored — every design constraint is mapped to a named regulatory obligation.
4. Formally documented — every significant decision is recorded as an ADR countersigned by the responsible faculty or sovereign authority.
5. Evidence-preserving — every design ensures that evidence artefacts survive Board, regulator, and sovereign-auditor scrutiny for the full seven-year retention period.

> The Architect's obligation is not merely to build what works, but to build what endures sovereign scrutiny.

The handbook is authored to discharge the Academy's obligation to the Bond of Honour: to ensure that no candidate holds the `KN-X-DLT-BAS` credential without having internalised the doctrine, the failure modes, the recovery paths, and the regulatory obligations that the credential certifies.

The handbook is updated before each cohort to reflect production codebase changes. Candidates receive the version current at cohort commencement; the version number is part of the evidence envelope. If a candidate's evidence references an out-of-date concept definition, the Board of Examiners may require re-submission.

Evidence retention under the handbook's doctrine follows the sovereign schedule: working submissions are held for 24 months; moderation bundles are held for 7 years; any matter that enters Bond Court adjudication is retained indefinitely until the matter is formally closed by the Board of Examiners.


### 3.2 The Bridge & Atomic Swap track overview

The Bridge & Atomic Swap track governs: *Cross-ledger atomic swaps with sovereign custody binding.* Its anchor modules are KoreBridge, KoreVault, KoreChain, and KoreNation (corridor plane). These modules are not independent systems; they form a tightly coupled sovereign stack in which each module's evidence surface feeds the next.

The governing concepts of the track are fifteen named entities, each resident in a specific module, each satisfying one or more doctrinal pillars:

| Concept | Resident module | Doctrinal anchor |
|---|---|---|
| `HTLC` | KoreBridge | HTLC construction and sovereign time-bounds |
| `SwapProposal` | KoreVault | Bridge custody keys under threshold cryptography |
| `BridgeCustodyKey` | KoreChain | Atomic swap lifecycle — propose, fund, claim, refund |
| `ClaimProofWindow` | KoreNation (corridor plane) | Bridge observability — flows, inventory, drift |
| `ReentrancyGuard` | KoreBridge | Defence against re-entrancy and partial-swap exploits |
| `SovereignIntervention` | KoreVault | Recovery via SovereignIntervention primitive |
| `BridgeInventory` | KoreChain | Evidence must survive Board, regulator, and sovereign-auditor scrutiny |
| `SwapTelemetry` | KoreNation (corridor plane) | HTLC construction and sovereign time-bounds |
| `PartialFillBuffer` | KoreBridge | Bridge custody keys under threshold cryptography |
| `FeeRouter` | KoreVault | Bridge observability — flows, inventory, drift |
| `BridgeAttestation` | KoreChain | Defence against re-entrancy and partial-swap exploits |
| `CorridorWhitelist` | KoreNation (corridor plane) | Recovery via SovereignIntervention primitive |
| `SwapRefundPath` | KoreBridge | HTLC construction and sovereign time-bounds |
| `WitnessCommittee` | KoreVault | Bridge custody keys under threshold cryptography |
| `BridgeIncidentDossier` | KoreChain | Atomic swap lifecycle — propose, fund, claim, refund |

The track is positioned within the five KoreChain-DLT tracks and has its own credential ladder from Associate to Sovereign Auditor. The Architect tier (`KN-X-DLT-BAS`) sits one step below the Sovereign Auditor tier. An Architect has ratification authority over production design documents, corridor onboarding dossiers, and threshold-key ceremony records, but does not independently audit the sovereign stack — that authority is reserved for the Sovereign Auditor tier.

The cross-chain topology the track governs is a hub-and-spoke architecture centred on KoreChain as the anchor ledger. KoreBridge adapts external chain protocols into sovereign envelopes; KoreVault holds the custody primitives; KoreNation (corridor plane) enforces the corridor governance layer. All four modules emit evidence to KoreChain on the sovereign anchoring cadence: every 15 minutes.

The regulatory anchors that govern the track are:

1. ISO 20022 asset-tokenisation messaging — standardised messaging for tokenised asset operations across ledgers.
2. FATF Rec 16 Travel Rule (VASP-to-VASP) — counterparty identification and information transfer in cross-chain value flows.
3. MiCAR — CASP requirements for crypto-asset services — operational and governance requirements for crypto-asset service providers operating within the European Union regulatory perimeter.
4. MAS PS-N02 DPT and DPT-gateway rules — Monetary Authority of Singapore digital payment token and gateway obligations.
5. UK JMLSG guidance on cryptoasset onboarding — Joint Money Laundering Steering Group guidance applicable to UK-regulated entities offering cryptoasset services.

The Architect is required to understand what each anchor requires operationally, which concepts and evidence surfaces it touches, and how a gap in evidence handling produces a regulatory finding. This is tested in Section B of the mock examination and in the case defence viva.


### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track. Each failure mode has a named concept, a defending discipline, and a documented recovery path. Architects must be able to traverse this failure-mode-to-recovery mapping without prompting.

**HTLC mishandling.** If the Hashed Time-Locked Contract governing an atomic swap is constructed with an incorrect hash function, an incorrect time-bound, or a missing pre-image commitment, the swap enters an irrecoverable state that cannot be resolved within the sovereign evidence SLO. The defending discipline is rigorous HTLC construction review (documented as ADR-BAS-001 in Section 14). The recovery path is `SovereignIntervention` with a full `BridgeAuditBundle` and WitnessCommittee attestation.

**SwapProposal mishandling.** If the originator's proposal does not correctly specify both legs and the expiry, the counterparty has no valid basis for funding and the swap will expire to REFUNDED. The defending discipline is `SwapProposal` schema validation at submission time, enforced by KoreVault. The recovery path is resubmission within the `ClaimProofWindow` or, if expired, `SovereignIntervention`.

**BridgeCustodyKey compromise.** If fewer than three of the five BridgeCustodyKey shareholders are reachable, or if a keyshare is compromised, bridge operations halt until the threshold is restored or a key ceremony is convened. The defending discipline is geographic distribution of keyshares (no more than two per jurisdiction zone) with HSM custody at the RSA-4096 sovereign ceiling. The recovery path is emergency key ceremony under Sovereign Auditor supervision.

**ClaimProofWindow expiry.** If a claim proof is not presented within the designated window, the HTLC expires and the swap transitions to REFUNDED. The defending discipline is `SwapTelemetry` monitoring with automated alerts at 75% and 90% of the window. The recovery path is `SwapRefundPath` execution, which is deterministic and requires no quorum.

**ReentrancyGuard failure.** If the mutex protecting claim or refund operations fails, an attacker can re-enter the claim function and drain bridge inventory. The defending discipline is the `ReentrancyGuard` primitive (check-effects-interactions pattern enforced at the protocol layer) combined with per-operation LICK-signed lock tokens. The recovery path is automatic rollback on reentrancy detection, Sentinel `CASE_OPEN`, and `SovereignIntervention` to recover the affected inventory.

**SovereignIntervention misuse.** If `SovereignIntervention` is invoked without the required quorum or without a complete evidence dossier, it constitutes a Bond of Honour breach. The defending discipline is the quorum-gated primitive design: no single persona can invoke `SovereignIntervention`; a minimum of three WitnessCommittee members must countersign the invocation record. The recovery path for misuse is Bond Court referral.

**BridgeInventory drift.** If the live inventory ledger drifts from the on-chain state — due to compaction lag, processing error, or adversarial manipulation — bridge operations become untrustworthy. The defending discipline is the 15-minute KoreChain anchoring cadence combined with `BridgeAttestation` periodic reconciliation. The recovery path is anchor-based reconstruction of the inventory from the canonical KoreChain record.

**WitnessCommittee quorum failure.** If fewer than three WitnessCommittee members are available to attest a bridge state, operations requiring attestation must be queued. Queued operations continue to accrue evidence but cannot be finalised until quorum is restored. The defending discipline is the five-member committee design with geographic distribution. The recovery path is emergency quorum expansion under Sovereign Auditor authorisation.

**PartialFillBuffer overflow.** If the buffer holding partially-filled swaps is not flushed before its capacity or TTL is reached, partial fills are abandoned and the originator's funds are eligible for refund. The defending discipline is `SwapTelemetry` buffer monitoring with automated flush triggers. The recovery path is `SwapRefundPath` execution for all abandoned partials.

**FeeRouter misconfiguration.** If the fee split configuration is incorrect, fees accumulate in the wrong account and require a reconciliation operation under Sovereign Auditor supervision. The defending discipline is configuration validation at corridor onboarding (checked against the `CorridorWhitelist` record). The recovery path is a `BridgeAuditBundle` reconciliation operation.

**BridgeAttestation gap.** If the periodic cryptographic attestation of bridge state lapses, the evidence chain has a gap that a regulator may treat as an evidence failure. The defending discipline is automated attestation on the 15-minute cadence with Sentinel alerting on missed windows. The recovery path is retrospective attestation from the KoreChain anchor record, documented in a `BridgeIncidentDossier`.

**CorridorWhitelist violation.** If a corridor not on the whitelist is used, the gateway rejects the operation. However, if the whitelist is stale — not updated after a counterparty's authorisation expires — operations may proceed on an unauthorised corridor. The defending discipline is quarterly whitelist review with FATF Rec 16 counterparty re-identification. The recovery path is immediate suspension of the corridor and opening of a `BridgeIncidentDossier`.

**SwapRefundPath execution failure.** If the refund path executes incorrectly — returning funds to the wrong address or at the wrong amount — the corridor sustains a loss of trust and a potential regulatory breach. The defending discipline is deterministic refund path derivation from the original `SwapProposal` record, verified by the `WitnessCommittee` before execution. The recovery path is `SovereignIntervention`.

**WitnessCommittee attestation conflict.** If two WitnessCommittee members produce conflicting attestations for the same bridge state, the state machine is paused until the conflict is resolved by the Sovereign Auditor. The defending discipline is unanimous attestation within each quorum window. The recovery path is Sovereign Auditor tie-breaking with a `BridgeAuditBundle` as evidence.

**BridgeIncidentDossier incompleteness.** If a bridge incident dossier lacks required fields — such as the `anchor_tx_id` of the resolution record, the responsible persona's countersignature, or the regulatory anchor mapping — the Board of Examiners rejects it. The defending discipline is the canonical dossier schema enforced by KoreChain. The recovery path is re-submission with the missing fields after Sovereign Auditor approval.


### 3.4 Regulatory posture

The Bridge & Atomic Swap track operates within a specific and non-negotiable regulatory framework. The Architect tier requires the ability to map every design surface to its regulatory obligation, identify the evidence requirements of each anchor, and design systems that produce the required evidence without manual intervention.

**ISO 20022 asset-tokenisation messaging.** This anchor governs the messaging format for all tokenised asset operations crossing a KoreBridge corridor. All `SwapProposal`, `ClaimProofWindow`, and `BridgeInventory` records must be expressible in ISO 20022-compliant message structures. The Architect is responsible for designing the message transformation layer in KoreBridge that converts internal protocol data to ISO 20022 format before any cross-system transmission. Evidence retention under this anchor: minimum 7 years under Kore Nation sovereign doctrine.

**FATF Rec 16 Travel Rule (VASP-to-VASP).** This anchor requires that originator and beneficiary information travel with each value transfer. For every `SwapProposal` that crosses a corridor, the `persona_ref` fields of both the originator and beneficiary must be resolvable to verified KoreID persona records. The `CorridorWhitelist` must be audited quarterly to confirm that all listed counterparties remain compliant with FATF Rec 16. The Architect is responsible for designing the Travel Rule payload attachment in `SwapProposal` and the verification hooks in KoreVault. Evidence retention: 7 years minimum plus indefinitely for any matter referred to Bond Court.

**MiCAR — CASP requirements for crypto-asset services.** This anchor governs the operational framework for the Kore Nation as a Crypto-Asset Service Provider operating within the EU regulatory perimeter. It requires documented governance of all bridge custody operations, periodic risk assessments, and evidence that the `BridgeCustodyKey` threshold scheme meets the CASP custody standards. The Architect is responsible for the custody architecture design document that maps BridgeCustodyKey operations to MiCAR Article requirements. Evidence retention: in perpetuity for governance documents; 7 years for operational records.

**MAS PS-N02 DPT and DPT-gateway rules.** This anchor governs Digital Payment Token service providers licensed or operating under the Monetary Authority of Singapore. It requires specific operational continuity standards, audit trail requirements, and incident reporting timelines. The `BridgeIncidentDossier` schema is designed in part to satisfy MAS PS-N02 incident report format requirements. The Architect is responsible for ensuring that the dossier schema remains aligned with MAS PS-N02 during each annual review. Evidence retention: 5 years under MAS rules; 7 years under Kore Nation sovereign doctrine (the more stringent applies).

**UK JMLSG guidance on cryptoasset onboarding.** This anchor governs UK-regulated entities applying the Joint Money Laundering Steering Group's guidance to cryptoasset customer onboarding and transaction monitoring. All `CorridorWhitelist` entries for UK-connected counterparties must have passed a JMLSG-compliant KYC review. The `SwapTelemetry` monitoring layer must include transaction monitoring rules aligned with JMLSG risk categories. The Architect is responsible for the onboarding and monitoring architecture design that maps to JMLSG chapter references. Evidence retention: minimum 5 years under JMLSG; 7 years under Kore Nation sovereign doctrine.

> Regulatory anchors are not optional overlays. They are structural constraints on the design of every surface in this track. An architecture that cannot produce the required evidence for all five anchors is not compliant with the sovereign operating posture.


## 4. Module Deep-Dives

### 4.1 KoreBridge

#### 4.1.1 Purpose and charter

`KoreBridge` is the sovereign boundary adapter between the Kore Nation's internal settlement stack and external ledger protocols. Its primary responsibility is the construction, management, and termination of `HTLC` contracts — the cryptographic instrument by which atomic swaps are bound across ledger boundaries. Every external value flow passing through a KoreBridge corridor is wrapped in an HTLC envelope before it touches any internal Kore Nation state.

KoreBridge's charter is encapsulated in the pillar: *HTLC construction and sovereign time-bounds.* This means:

1. Every HTLC constructed by KoreBridge uses SHA-256 as the hash function (ADR-BAS-001). No alternative hash function is permitted without a Board-ratified ADR amendment and a corresponding update to this handbook.
2. Every HTLC time-bound is derived from the `ClaimProofWindow` value in the originating `SwapProposal`, with a mandatory grace period of 10% of the window value (minimum 60 seconds) added to accommodate network latency.
3. Every HTLC pre-image commitment is stored in a LICK-signed record within KoreBridge before the contract is submitted to the external chain. The record is anchored on KoreChain within the 90-second write SLO.
4. No HTLC is constructed on a corridor not present in the `CorridorWhitelist`. Attempts on unlisted corridors are rejected at the gateway with `reason=corridor_not_whitelisted` and trigger a Sentinel `CASE_OPEN`.

KoreBridge is not a stateless adapter. It maintains a `PartialFillBuffer` for swaps whose originating leg has been funded but whose counterparty leg has not yet been fully matched. It maintains a `SwapRefundPath` record for every funded HTLC, so that deterministic refund execution is always available without referencing external state. It maintains a `ReentrancyGuard` mutex state for every active HTLC, preventing concurrent claim or refund attempts on the same contract.

#### 4.1.2 Architecture mandate and design principles

The KoreBridge architecture mandate, as recorded in ADR-BAS-002, establishes the following design principles:

1. **Fail-closed.** Any ambiguous or incomplete state defaults to rejection at the gateway, not to partial acceptance. A partial acceptance creates an evidence gap that is harder to remediate than a clean rejection.
2. **Immutable evidence.** Every state transition in KoreBridge produces an immutable, LICK-signed record. No record is deleted; records are only superseded by correction records that reference the superseded record's `korebridge_id`.
3. **Deterministic refund.** The `SwapRefundPath` for every funded HTLC is deterministically derivable from the `SwapProposal` record. No human judgment is required to execute a refund; the path is computed and executed automatically on HTLC expiry.
4. **Reentrancy-proof.** The `ReentrancyGuard` mutex is the last line of defence against reentrancy exploits. It must be engaged before any state-modifying operation and released only after the state update is committed and anchored.
5. **External chain isolation.** KoreBridge does not share state storage with any external chain adapter. All state is internal to the Kore Nation stack. External chain events are ingested as signed events and processed through the HTLC state machine; they do not directly modify KoreBridge state.

#### 4.1.3 Subsystems and named components

| Component | Role | Resident module | Description |
|---|---|---|---|
| `SwapProposal` | Governance | KoreBridge | Originator proposal describing both legs and expiry |
| `BridgeCustodyKey` | Custody | KoreBridge | Threshold-signed custody key holding bridge inventory |
| `ClaimProofWindow` | Time-bounding | KoreBridge | Window within which claim proofs must be presented |
| `ReentrancyGuard` | Security | KoreBridge | Defence preventing re-entrant claim or refund attempts |
| `SovereignIntervention` | Recovery | KoreBridge | Quorum-gated primitive rescuing stuck swaps |
| `BridgeInventory` | Inventory | KoreBridge | Live inventory ledger per asset class and corridor |
| `PartialFillBuffer` | Matching | KoreBridge | Transient buffer holding partially-filled swaps |
| `SwapRefundPath` | Recovery | KoreBridge | Deterministic refund path if the counterparty fails |
| `HTLC` | Core | KoreBridge | Hashed time-locked contract governing an atomic swap |

#### 4.1.4 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier for this KoreBridge record | 7 years |
| `swap_id` | UUIDv4 FK | Parent swap identifier (from SwapProposal) | 7 years |
| `corridor_ref` | varchar(64) | CorridorWhitelist-validated corridor identifier | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (KoreID) | 7 years |
| `htlc_hash` | varchar(64) | SHA-256 hash commitment for this HTLC | 7 years |
| `htlc_expiry_ts` | timestamptz | Absolute HTLC expiry timestamp (UTC) | 7 years |
| `claim_proof_window_s` | integer | ClaimProofWindow duration in seconds | 7 years |
| `state_code` | smallint | SwapState machine ordinal (see Section 9) | 7 years |
| `reentrancy_lock` | boolean | True if ReentrancyGuard mutex is engaged | 7 years |
| `partial_fill_ref` | varchar(256) | PartialFillBuffer entry reference, null if fully matched | 7 years |
| `refund_path_hash` | varchar(64) | Hash of deterministic SwapRefundPath derivation | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO (90 s) not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `lick_signature` | varchar(512) | LICK signature over the record body (floor: HMAC-SHA256; ceiling: RSA-4096 HSM) | 7 years |
| `audit_bundle_ref` | varchar(256) | BridgeAuditBundle reference, populated on bundle assembly | 7 years |

#### 4.1.5 Sovereign API surfaces

```
GET  /v1/bridge-atomic-swap/korebridge/status
GET  /v1/bridge-atomic-swap/korebridge/evidence/{id}
GET  /v1/bridge-atomic-swap/korebridge/inventory
GET  /v1/bridge-atomic-swap/korebridge/htlc/{swap_id}
POST /v1/bridge-atomic-swap/korebridge/review
POST /v1/bridge-atomic-swap/korebridge/attest
POST /v1/bridge-atomic-swap/korebridge/anchor
POST /v1/bridge-atomic-swap/korebridge/claim
POST /v1/bridge-atomic-swap/korebridge/refund
POST /v1/bridge-atomic-swap/korebridge/intervention
```

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`. The `POST /claim` and `POST /refund` endpoints additionally require the `ReentrancyGuard` mutex to be free at the time of submission; if the mutex is engaged, the endpoints return HTTP 409 with `reason=reentrancy_guard_engaged`.

#### 4.1.6 HTLC construction — detailed specification

`HTLC` represents: *Hashed time-locked contract governing an atomic swap.*

The HTLC construction protocol in KoreBridge proceeds as follows:

1. The originator submits a `SwapProposal` to KoreVault. KoreVault validates the proposal and generates a `swap_id`.
2. KoreBridge retrieves the validated `SwapProposal` and derives the HTLC parameters:
   - Hash function: SHA-256 (mandated by ADR-BAS-001; see Section 14 for the full ADR record).
   - Pre-image: a 32-byte random value generated by the originator and held in a LICK-signed record within KoreBridge. The pre-image is never transmitted to the counterparty until the claim phase.
   - Hash commitment: `htlc_hash = SHA-256(pre-image)`, expressed as a 64-character hexadecimal string.
   - Time-bound: `htlc_expiry_ts = submission_ts + claim_proof_window_s + grace_period_s`, where `grace_period_s = max(60, floor(claim_proof_window_s * 0.10))`.
3. KoreBridge creates the `korebridge_id` record with `state_code = 0` (PENDING) and `anchor_pending = true`.
4. KoreBridge submits the HTLC to the external chain adapter. The adapter returns an external chain transaction reference.
5. KoreBridge updates the record with the external transaction reference and transitions the state to `state_code = 1` (TIMELOCKED).
6. The record is anchored on KoreChain within 90 seconds. On anchor confirmation, `anchor_tx_id` is populated and `anchor_pending` is set to false.

**Worked example.**

Suppose a `SwapProposal` specifies a `claim_proof_window_s` of 3600 (one hour). The HTLC construction proceeds:
- `grace_period_s = max(60, floor(3600 * 0.10)) = max(60, 360) = 360`
- `htlc_expiry_ts = T + 3600 + 360 = T + 3960` (66 minutes from submission)
- `htlc_hash = SHA-256(<32-byte pre-image>)` — a 64-character hex string
- State transitions: PENDING → TIMELOCKED (on external chain confirmation) → COMPLETED (on valid claim) or REFUNDED (on expiry)

The pre-image is revealed to the counterparty only when the originator's leg is fully funded and the originator elects to proceed with the claim. This is the fundamental atomicity guarantee: if the counterparty does not fund their leg before `htlc_expiry_ts`, the originator's HTLC expires and the refund path executes automatically.

**Assessment signal.** In a viva, the panel may present a scenario where the HTLC `htlc_hash` does not match the `SwapProposal`'s expected commitment. The candidate must: (a) identify the discrepancy as a potential evidence integrity failure; (b) halt operations on the affected `swap_id`; (c) open a `BridgeIncidentDossier`; (d) escalate to the WitnessCommittee for attestation verification; (e) cite ISO 20022 asset-tokenisation messaging as the applicable regulatory anchor for evidence integrity.

#### 4.1.7 ReentrancyGuard — design and threat model

`ReentrancyGuard` represents: *Defence preventing re-entrant claim or refund attempts.*

The reentrancy threat in bridge protocols arises when a claim or refund callback on an external chain triggers a re-entry into the same KoreBridge claim or refund function before the first invocation has completed its state update. Without a guard, an attacker can drain bridge inventory across multiple reentrancy cycles before the state transitions to COMPLETED or REFUNDED.

KoreBridge's `ReentrancyGuard` implementation follows the check-effects-interactions (CEI) pattern:

1. **Check:** Verify that `reentrancy_lock = false` for the target `korebridge_id`. If `true`, reject with HTTP 409.
2. **Effect:** Set `reentrancy_lock = true` and commit the state change. LICK-sign the lock engagement record and queue it for anchoring.
3. **Interaction:** Execute the external chain interaction (claim or refund submission).
4. **Release:** On successful interaction completion, execute the state transition (COMPLETED or REFUNDED), set `reentrancy_lock = false`, and queue the updated record for anchoring.

The LICK-signed lock token serves a secondary function: it provides an evidence record of when the mutex was engaged and by which persona. If a reentrancy attempt occurs, the Sentinel detects the 409 response and opens a `CASE_OPEN` that references both the original lock token and the rejected attempt. The `BridgeIncidentDossier` for reentrancy attempts must include both records and the KoreChain anchors for both.

**Threat model surface.** The `ReentrancyGuard` defends against:
- Callback-based reentrancy from malicious external chain contracts.
- Concurrent submission of claim and refund operations by the same persona.
- Race conditions between claim and expiry processing when the HTLC is at its time-bound.

It does not defend against: cross-function reentrancy (a claim that calls a different KoreBridge function before completing); this is defended by the LICK-signed lock token scope, which covers the entire `swap_id` rather than only the specific function.

#### 4.1.8 PartialFillBuffer — design

`PartialFillBuffer` represents: *Transient buffer holding partially-filled swaps.*

The PartialFillBuffer is a bounded in-memory structure with a persistent backing store in KoreBridge. It holds `SwapProposal` records where the originating leg has been funded but the counterparty leg has not yet been fully matched. The buffer serves two functions: (1) it prevents the HTLC from timing out before a counterparty match is found, and (2) it provides the evidence basis for a partial-fill refund if no match is found within the buffer TTL.

Buffer design parameters (recorded in ADR-BAS-004; see Section 14):
- Maximum buffer size: 1,000 entries per corridor (configurable per corridor in `CorridorWhitelist`).
- Buffer TTL: 50% of the `claim_proof_window_s` of the oldest entry. When the TTL is reached, the entry is promoted to `SwapRefundPath` execution.
- Flush trigger: any new matching counterparty proposal within the buffer's asset class and corridor triggers an attempt to match and fill.
- Evidence: each buffer entry is LICK-signed and anchored on KoreChain. Buffer entry creation and flush events are both anchored within the 90-second SLO.

#### 4.1.9 SwapRefundPath — design

`SwapRefundPath` represents: *Deterministic refund path if the counterparty fails.*

The refund path is the sovereign guarantee that no originator loses funds to counterparty inaction. It is derived deterministically from the `SwapProposal` record at HTLC construction time and stored as `refund_path_hash` in the `korebridge_id` record. No human judgment is required to execute a refund.

Refund path execution:
1. On HTLC expiry (confirmed by KoreChain timestamp comparison), KoreBridge automatically transitions the state from TIMELOCKED to REFUNDED.
2. The `refund_path_hash` is verified against the `SwapProposal` record. If they do not match, a `BridgeIncidentDossier` is opened before any execution proceeds.
3. The refund transaction is submitted to the external chain adapter.
4. On external chain confirmation, the REFUNDED state is final. The `BridgeInventory` is updated.
5. The full refund sequence — expiry, state transition, execution, confirmation, inventory update — is anchored on KoreChain as a single compound record within the 300-second batch compaction SLO.

#### 4.1.10 KoreBridge threat model

The Architect is responsible for maintaining and updating the KoreBridge threat model as part of the corridor onboarding dossier for any new corridor. The threat model identifies the following attack surfaces:

| Threat | Vector | Defending control | Residual risk |
|---|---|---|---|
| HTLC pre-image theft | Insider exfiltration of pre-image before reveal | LICK-signed encryption of pre-image record; HSM storage | Low |
| Reentrancy drain | Malicious external chain callback | ReentrancyGuard CEI pattern | Very low |
| Time-bound manipulation | NTP poisoning to advance or delay expiry | Sovereign NTP anchored to KoreChain timestamps | Low |
| Corridor spoofing | Forged `X-Kore-Corridor` header | CorridorWhitelist gateway enforcement; LICK signature | Very low |
| PartialFillBuffer exhaustion | DoS by flooding with invalid proposals | Per-persona rate limiting; buffer size ceiling | Low |
| Refund path corruption | Modification of `SwapProposal` after submission | Immutable LICK-signed records; KoreChain anchoring | Very low |
| Cross-chain replay | Reuse of HTLC parameters on a different corridor | `swap_id` uniqueness enforced across all corridors | Very low |


### 4.2 KoreVault

#### 4.2.1 Purpose and charter

`KoreVault` is the sovereign custody and governance module within the Bridge & Atomic Swap stack. Its primary responsibility is the management of the `BridgeCustodyKey` — the threshold-signed custody key that holds the bridge's cross-ledger inventory. KoreVault is the module that receives `SwapProposal` records from originators, validates them against the `CorridorWhitelist`, and coordinates the WitnessCommittee attestation that precedes any custody key operation.

KoreVault's charter is encapsulated in the pillar: *Bridge custody keys under threshold cryptography.* This means:

1. The `BridgeCustodyKey` is a 3-of-5 threshold key: any three of the five designated key custodians must sign a custody operation for it to be valid.
2. Each of the five keyshares is held under RSA-4096 HSM custody (the sovereign LICK ceiling). No keyshare is stored in software. No single jurisdiction zone holds more than two keyshares.
3. The WitnessCommittee must attest every custody key operation before it is finalised. A minimum quorum of three WitnessCommittee members must countersign each attestation record.
4. The `SovereignIntervention` primitive in KoreVault is the recovery mechanism for stuck swaps. Its invocation requires a WitnessCommittee quorum of three and a complete `BridgeAuditBundle`.
5. The `FeeRouter` component in KoreVault splits transaction fees across three accounts: the Kore Nation sovereign account, the corridor operator account, and the designated beneficiary account. Split percentages are defined in the `CorridorWhitelist` entry for each corridor.

#### 4.2.2 BridgeCustodyKey — 3-of-5 threshold design

`BridgeCustodyKey` represents: *Threshold-signed custody key holding bridge inventory.*

The threshold scheme is a Shamir Secret Sharing (SSS) construction with the following parameters (recorded in ADR-BAS-003; see Section 14):

| Parameter | Value | Rationale |
|---|---|---|
| Scheme | Shamir Secret Sharing (SSS) | Mathematically provable threshold security; no single-point of failure |
| Threshold (k) | 3 | Majority quorum; balances availability with security |
| Total shares (n) | 5 | Provides two redundant shares; tolerates two simultaneous unavailabilities |
| Share custody | RSA-4096 HSM per share | Sovereign LICK ceiling; hardware-bound key protection |
| Geographic distribution | Maximum 2 shares per jurisdiction zone | Prevents zone-level takeover |
| Key rotation cadence | Annual, at the discretion of the Sovereign Auditor | Limits exposure window of any compromised share |
| Key ceremony | Requires Sovereign Auditor presence and WitnessCommittee quorum | Evidence-gated key lifecycle |

When a custody key operation is required, the following sequence is executed:
1. Three of the five key custodians are convened. Each custodian authenticates to their HSM and generates a partial signature over the operation payload.
2. The three partial signatures are combined to produce the full BridgeCustodyKey signature.
3. The WitnessCommittee attests the combined signature and the operation payload.
4. The attested operation is submitted to KoreVault. KoreVault verifies the threshold signature and the WitnessCommittee attestation before executing.
5. The full operation record — payload, threshold signature, attestation, and KoreVault response — is LICK-signed and anchored on KoreChain within the 90-second write SLO.

**Threat model.** A successful attack on the `BridgeCustodyKey` requires compromising at least three of the five HSMs simultaneously. Given geographic distribution (maximum two per zone), this requires a cross-zone attack — a significantly higher threat threshold than a single-HSM compromise. The annual key rotation limits the exposure window of any single compromised share.

#### 4.2.3 WitnessCommittee — governance design

`WitnessCommittee` represents: *Committee validating bridge swap evidence.*

The WitnessCommittee is a standing governance body with the following composition:

| Member role | Entitlement handle | Appointing authority |
|---|---|---|
| Sovereign Representative | `entitlement:witcom:sovereign` | Board of Examiners |
| Corridor Operator Delegate | `entitlement:witcom:corridor` | Corridor Chamber |
| External Auditor | `entitlement:witcom:auditor` | Academy Registrar |
| Compliance Officer | `entitlement:witcom:compliance` | Regulatory Affairs Faculty |
| Technical Architect (this credential) | `entitlement:witcom:architect` | Lead Faculty, KN-X-DLT-BAS |

Quorum rules:
- Standard operations (attestation, refund path verification): 3 of 5 members.
- `SovereignIntervention` invocation: 4 of 5 members.
- Key ceremony (BridgeCustodyKey rotation): 5 of 5 members.
- Dispute resolution: 4 of 5 members.

The WitnessCommittee meets on a scheduled cadence (at minimum quarterly) and on demand for any event requiring quorum attestation. All meeting records are anchored on KoreChain within 24 hours. Meeting records that contain `SovereignIntervention` invocations are retained indefinitely under the Bond of Honour.

#### 4.2.4 SovereignIntervention — design and operational protocol

`SovereignIntervention` represents: *Quorum-gated primitive rescuing stuck swaps.*

A swap enters a "stuck" state when it cannot progress through the SwapState machine by normal means — typically because: (a) the HTLC has not expired but the counterparty is unresponsive; (b) the WitnessCommittee attestation is contested; or (c) a technical failure has left the state in an ambiguous position that the automatic refund path cannot resolve.

`SovereignIntervention` invocation protocol:
1. The operator identifies the stuck `swap_id` and opens a `BridgeIncidentDossier`.
2. The operator requests `SovereignIntervention` via `POST /v1/bridge-atomic-swap/korevault/intervention` with the dossier reference.
3. KoreVault checks that the WitnessCommittee quorum (4 of 5 for `SovereignIntervention`) has been obtained. If not, the request is queued pending quorum.
4. On quorum confirmation, KoreVault executes the intervention: it overrides the SwapState machine for the specified `swap_id`, transitions the state to REFUNDED (or, in exceptional cases, COMPLETED where evidence supports), and records the intervention with the quorum signatures.
5. The intervention record is anchored on KoreChain as a Priority Anchor within 30 seconds (half the normal SLO, given the safety criticality).
6. The `BridgeIncidentDossier` is updated with the intervention record and closed by the WitnessCommittee.

Bond of Honour obligation: `SovereignIntervention` may only be invoked where the supporting `BridgeIncidentDossier` is complete and where the WitnessCommittee quorum has been obtained. Any invocation without these preconditions is a Bond breach and is referred to Bond Court immediately.

#### 4.2.5 KoreVault data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korevault_id` | UUIDv4 PK | Primary identifier | 7 years |
| `swap_id` | UUIDv4 FK | Parent swap identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor identifier (CorridorWhitelist-validated) | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `witness_committee_quorum` | smallint | Number of WitnessCommittee members who signed | 7 years |
| `bck_threshold_signatures` | jsonb | Partial signatures from BridgeCustodyKey custodians | 7 years |
| `fee_split_ref` | varchar(256) | FeeRouter configuration reference | 7 years |
| `whitelist_entry_ref` | varchar(256) | CorridorWhitelist entry hash | 7 years |
| `state_code` | smallint | SwapState machine ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `lick_signature` | varchar(512) | LICK signature (HMAC-SHA256 floor; RSA-4096 HSM ceiling) | 7 years |


### 4.3 KoreChain

#### 4.3.1 Purpose and charter

`KoreChain` is the sovereign anchor ledger for the Bridge & Atomic Swap stack. Its role in this track is not execution — it does not process swaps or hold bridge inventory directly — but immutable evidence anchoring. Every state transition in KoreBridge, KoreVault, and KoreNation (corridor plane) must produce an anchor record on KoreChain within the sovereign evidence SLO (write operations: 90 seconds; batch compactions: 300 seconds). The anchoring cadence is every 15 minutes for batch compactions; single-record write anchors are submitted as they occur.

KoreChain's charter within this track is the pillar: *Atomic swap lifecycle — propose, fund, claim, refund.* This means that the complete lifecycle of every swap — from `SwapProposal` receipt to final state (COMPLETED or REFUNDED) — is recorded on KoreChain with full provenance. A regulator or Sovereign Auditor can reconstruct the complete lifecycle of any swap from the KoreChain record alone, without reference to the originating module.

KoreChain also hosts the `BridgeInventory` ledger — the canonical record of bridge inventory per asset class and corridor. All inventory changes produced by KoreBridge and KoreVault are reflected in `BridgeInventory` within the 15-minute compaction cadence. The `BridgeAttestation` record is produced by KoreChain at each compaction to confirm that the inventory is consistent with the current anchor state.

#### 4.3.2 BridgeInventory — design

`BridgeInventory` represents: *Live inventory ledger per asset class and corridor.*

The BridgeInventory is maintained as a double-entry ledger structure on KoreChain. Each inventory record has a credit entry and a debit entry; no unilateral inventory changes are possible. The ledger is reconciled at each 15-minute compaction; discrepancies between the running total and the KoreChain-anchored total trigger an automatic `BridgeAttestation` anomaly alert and a Sentinel `CASE_OPEN`.

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `inventory_id` | UUIDv4 PK | Inventory record identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor identifier | 7 years |
| `asset_class` | varchar(32) | Asset class (e.g., `TOKEN:KN`, `FIAT:USD`) | 7 years |
| `debit_amount` | numeric(38,18) | Amount debited from corridor inventory | 7 years |
| `credit_amount` | numeric(38,18) | Amount credited to corridor inventory | 7 years |
| `running_balance` | numeric(38,18) | Balance as at this record | 7 years |
| `swap_id` | UUIDv4 FK | Originating swap | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor | 7 years |
| `recorded_at` | timestamptz | Timestamp | 7 years |

#### 4.3.3 BridgeAttestation — design

`BridgeAttestation` represents: *Periodic cryptographic attestation of bridge state.*

The BridgeAttestation record is produced at each 15-minute compaction cycle. It attests that: (a) all pending anchor records have been processed; (b) the `BridgeInventory` balance is consistent with the sum of completed and refunded swaps; (c) no `anchor_pending = true` records are older than the compaction SLO (300 seconds). The attestation is signed by the KoreChain consensus layer and by the WitnessCommittee's automated agent (which holds a standing single-member entitlement for automated attestations, not counted toward the human quorum).

A gap in the BridgeAttestation sequence — any 15-minute window without an attestation record — constitutes an evidence gap. The Architect must design the monitoring and alerting architecture to detect gaps within 60 seconds of occurrence, and the remediation procedure to produce a retrospective attestation from the KoreChain anchor record within 4 hours.

#### 4.3.4 BridgeIncidentDossier — schema

`BridgeIncidentDossier` represents: *Canonical dossier for bridge incidents and resolutions.*

Every bridge incident that results in a Sentinel `CASE_ELEVATED` or above must be documented in a `BridgeIncidentDossier`. The canonical schema:

| Field | Type | Meaning | Required |
|---|---|---|---|
| `dossier_id` | UUIDv4 PK | Dossier identifier | Yes |
| `incident_type` | varchar(64) | Enumerated incident type | Yes |
| `affected_swap_ids` | UUIDv4[] | All swap IDs affected | Yes |
| `sentinel_case_ref` | varchar(128) | Sentinel case identifier | Yes |
| `regulatory_anchor` | varchar(256) | Applicable regulatory anchor | Yes |
| `timeline` | jsonb | Chronological event log | Yes |
| `responsible_persona` | varchar(128) | Persona handle | Yes |
| `resolution_summary` | text | Narrative resolution description | Yes |
| `resolution_anchor_tx_id` | varchar(128) | KoreChain anchor of resolution record | Yes |
| `sovereign_auditor_ref` | varchar(128) | Sovereign Auditor countersignature | Conditional |
| `witness_committee_attestation` | jsonb | WitnessCommittee attestation records | Conditional |
| `closed_at` | timestamptz | Dossier closure timestamp | On close |

Conditional fields are required when the incident involved `SovereignIntervention` or WitnessCommittee quorum operations. A dossier submitted to the Board of Examiners with missing conditional fields is rejected without marking.


### 4.4 KoreNation (corridor plane)

#### 4.4.1 Purpose and charter

`KoreNation (corridor plane)` is the governance enforcement layer for the Bridge & Atomic Swap stack. It is responsible for: maintaining the `CorridorWhitelist`; processing `ClaimProofWindow` events; routing `SwapTelemetry` to the observability infrastructure; managing the `BridgeInventory` view visible to the corridor plane; and coordinating the `SovereignIntervention` request pipeline from the corridor into KoreVault.

The corridor plane operates between the external-facing gateway and the internal sovereign stack. It enforces the regulatory compliance constraints at the point of ingress: every operation is checked against the `CorridorWhitelist` before being admitted to the stack. Operations from counterparties whose `CorridorWhitelist` entries have expired are rejected with `reason=whitelist_entry_expired` regardless of the LICK signature validity.

KoreNation (corridor plane)'s charter is the pillar: *Bridge observability — flows, inventory, drift.* This means that the corridor plane is the sovereign monitoring surface: it streams `SwapTelemetry` to the observability infrastructure in near-real-time; it maintains the `BridgeInventory` view per corridor; and it tracks inventory drift — the divergence between the KoreChain anchor record and the running `BridgeInventory` total.

#### 4.4.2 CorridorWhitelist — design and governance

`CorridorWhitelist` represents: *Whitelist of permitted bridge corridors per counterparty.*

Each whitelist entry specifies:

| Field | Type | Meaning |
|---|---|---|
| `whitelist_id` | UUIDv4 PK | Entry identifier |
| `corridor_ref` | varchar(64) | Corridor identifier |
| `counterparty_persona` | varchar(128) | Counterparty KoreID persona |
| `authorised_asset_classes` | varchar(32)[] | Permitted asset classes for this corridor |
| `fatf_rec16_status` | varchar(16) | FATF Rec 16 compliance status (`COMPLIANT`, `PENDING`, `SUSPENDED`) |
| `fee_split_config` | jsonb | FeeRouter split percentages |
| `expiry_ts` | timestamptz | Whitelist entry expiry |
| `ratified_by` | varchar(128) | Corridor Chamber ratifier persona |
| `ratification_anchor_tx_id` | varchar(128) | KoreChain anchor of ratification |

Governance process for whitelist additions:
1. The corridor operator submits a corridor onboarding dossier to the Corridor Chamber. The dossier must include: FATF Rec 16 counterparty identification, MiCAR CASP compliance evidence, a sandbox test report from the BAS sandbox corridor, and a fee split configuration reviewed by the Lead Faculty.
2. The Corridor Chamber reviews the dossier (minimum three members) and produces a ratification record.
3. The Architect holding `KN-X-DLT-BAS` countersigns the ratification record to confirm the technical design review is complete.
4. The whitelist entry is added to KoreNation (corridor plane) and anchored on KoreChain within 90 seconds.

Whitelist expiry is set by the Corridor Chamber at ratification; the maximum expiry window is 12 months. Expiry renewal requires a re-submission of FATF Rec 16 evidence. Corridors whose whitelist entries expire automatically transition to `status=SUSPENDED` in the `CorridorWhitelist`; operations on suspended corridors are rejected at the corridor plane gateway.

#### 4.4.3 SwapTelemetry — observability design

`SwapTelemetry` represents: *Telemetry stream exposing bridge health metrics.*

The SwapTelemetry stream is a structured event stream emitted by the corridor plane in near-real-time. Each telemetry event has the following structure:

| Field | Type | Meaning |
|---|---|---|
| `telemetry_id` | UUIDv4 | Event identifier |
| `corridor_ref` | varchar(64) | Source corridor |
| `event_type` | varchar(64) | Enumerated event type |
| `swap_id` | UUIDv4 | Originating swap (if applicable) |
| `state_code` | smallint | Current SwapState ordinal |
| `inventory_balance` | numeric(38,18) | Running BridgeInventory balance |
| `drift_pct` | decimal(5,2) | Inventory drift percentage (alert threshold: 0.01%) |
| `latency_ms` | integer | Processing latency in milliseconds |
| `emitted_at` | timestamptz | Emission timestamp |

The Architect is responsible for designing the SwapTelemetry consumer architecture. Required consumer integrations:
1. **Sentinel feed:** drift alerts, latency threshold breaches (SLO: 90 seconds), missed BridgeAttestation windows.
2. **Regulatory reporting feed:** ISO 20022-formatted aggregates for regulatory reporting.
3. **FATF Rec 16 monitoring:** originator/beneficiary flow monitoring for Travel Rule compliance.
4. **MAS PS-N02 incident reporting:** automated incident report generation when `event_type=INCIDENT_THRESHOLD_BREACH`.

#### 4.4.4 ClaimProofWindow — time governance

`ClaimProofWindow` represents: *Window within which claim proofs must be presented.*

The ClaimProofWindow is the sovereign time-bound on the claim phase of a swap. It is set in the `SwapProposal` and enforced by the corridor plane. The corridor plane monitors all active HTLC instances and emits `SwapTelemetry` alerts at:
- 75% of window consumed: `event_type=CLAIM_PROOF_WINDOW_WARNING`
- 90% of window consumed: `event_type=CLAIM_PROOF_WINDOW_CRITICAL`
- 100% of window consumed (expiry): `event_type=CLAIM_PROOF_WINDOW_EXPIRED` — triggers `SwapRefundPath` execution

The minimum ClaimProofWindow value permitted by the corridor plane is 1,800 seconds (30 minutes). Values below this minimum are rejected at the gateway with `reason=claim_proof_window_too_short`. The maximum value is 604,800 seconds (7 days); values above this maximum are rejected with `reason=claim_proof_window_too_long`. These bounds are recorded in ADR-BAS-005 (see Section 14).


## 5. Concept Dictionary

### 5.1 `HTLC`

**Definition.** Hashed time-locked contract governing an atomic swap.

**Doctrinal anchor.** `HTLC` satisfies the pillar *HTLC construction and sovereign time-bounds.* At the Architect tier the candidate evaluates the sovereign design decisions embedded in the HTLC construction: SHA-256 as the hash function (ADR-BAS-001), the time-bound derivation formula, and the pre-image custody protocol.

**Architecture obligations.** The Architect is required to: (1) specify the HTLC hash function selection in a ratified ADR; (2) design the pre-image custody protocol to prevent pre-image theft; (3) design the time-bound formula that incorporates the ClaimProofWindow and grace period; (4) design the expiry monitoring integration with SwapTelemetry.

**Common misreading.** Candidates sometimes conflate the HTLC's SHA-256 hash with the LICK signature. The HTLC hash is an application-layer commitment (SHA-256 over the pre-image); the LICK signature is the transport-layer authentication envelope (HMAC-SHA256 floor, RSA-4096 HSM ceiling). They serve different purposes and operate at different layers.

**Assessment signal.** A panel presenting an HTLC with `htlc_hash` of the wrong length (not 64 hex characters) expects the candidate to identify this as a non-SHA-256 hash, name the ADR violation, and describe the immediate response (halt, BridgeIncidentDossier, WitnessCommittee attestation request).


### 5.2 `SwapProposal`

**Definition.** Originator proposal describing both legs and expiry.

**Doctrinal anchor.** `SwapProposal` satisfies the pillar *Bridge custody keys under threshold cryptography.* The proposal is the instrument by which the originator declares both sides of the swap: the asset and amount leaving the originating corridor, the asset and amount expected on the destination corridor, and the `ClaimProofWindow` within which the counterparty must respond.

**Architecture obligations.** The Architect is required to: (1) specify the `SwapProposal` schema, ensuring ISO 20022 compatibility for cross-system messaging; (2) design the FATF Rec 16 Travel Rule payload as a required field in the proposal; (3) design the validation pipeline in KoreVault that checks the `CorridorWhitelist`, the FATF Rec 16 payload completeness, and the fee split configuration before accepting a proposal.

**State machine position.** A valid `SwapProposal` transitions the parent swap from PENDING to TIMELOCKED once both legs are funded. A proposal that fails validation causes an immediate REFUNDED transition with `reason=proposal_validation_failed`.


### 5.3 `BridgeCustodyKey`

**Definition.** Threshold-signed custody key holding bridge inventory.

**Doctrinal anchor.** `BridgeCustodyKey` satisfies the pillar *Atomic swap lifecycle — propose, fund, claim, refund.* The custody key is the cryptographic anchor for the bridge's cross-ledger inventory: no inventory movement is valid without a custody key signature. The 3-of-5 threshold scheme ensures that inventory custody is operationally resilient while remaining under meaningful sovereign control.

**Architecture obligations.** The Architect is required to: (1) specify the threshold scheme parameters in ADR-BAS-003; (2) design the key ceremony protocol for both initial issuance and annual rotation; (3) design the geographic distribution plan for keyshares; (4) specify the HSM requirements per share (RSA-4096 minimum); (5) design the WitnessCommittee attestation integration for each custody key operation.

**Threat note.** A candidate who identifies only the threshold as the security property, without addressing HSM custody, geographic distribution, or key ceremony governance, does not meet the Architect-tier standard. All four properties are required together.


### 5.4 `ClaimProofWindow`

**Definition.** Window within which claim proofs must be presented.

**Doctrinal anchor.** `ClaimProofWindow` satisfies the pillar *Bridge observability — flows, inventory, drift.* The window is the sovereign time-bound that converts a bi-lateral trade intention (the `SwapProposal`) into a time-bound atomic obligation. Without the ClaimProofWindow, the HTLC has no termination condition and the swap cannot be deterministically resolved.

**Architecture obligations.** The Architect is required to: (1) specify the minimum and maximum window bounds (ADR-BAS-005); (2) design the SwapTelemetry alert schedule (75%, 90%, 100%); (3) design the automated expiry processing pipeline that transitions swaps to REFUNDED without human intervention; (4) specify the grace period formula that ensures HTLC expiry accounts for network latency.


### 5.5 `ReentrancyGuard`

**Definition.** Defence preventing re-entrant claim or refund attempts.

**Doctrinal anchor.** `ReentrancyGuard` satisfies the pillar *Defence against re-entrancy and partial-swap exploits.* The guard is the KoreBridge protocol-layer enforcement of the check-effects-interactions (CEI) pattern. It is not an advisory control; it is a mandatory execution constraint that the Architect must verify is implemented at the protocol layer, not only at the application layer.

**Architecture obligations.** The Architect is required to: (1) specify the CEI pattern implementation in the protocol specification for KoreBridge; (2) design the LICK-signed lock token scheme for the mutex; (3) specify the Sentinel integration for reentrancy detection (HTTP 409 response triggers CASE_OPEN); (4) design the state rollback procedure for detected reentrancy attempts; (5) specify the `ReentrancyGuard` scope as covering the full `swap_id`, not only the specific function.

**Cross-function reentrancy note.** The Architect must document the scope of the `ReentrancyGuard` explicitly in the protocol specification. The guard covers the entire `swap_id` lifecycle: no claim, refund, or intervention on the same `swap_id` may execute concurrently with any other operation on that `swap_id`.


### 5.6 `SovereignIntervention`

**Definition.** Quorum-gated primitive rescuing stuck swaps.

**Doctrinal anchor.** `SovereignIntervention` satisfies the pillar *Recovery via SovereignIntervention primitive.* It is the mechanism of last resort when the normal SwapState machine cannot resolve a swap. Its use is documented, quorum-gated, and evidence-bounded: no intervention executes without a complete `BridgeIncidentDossier` and a WitnessCommittee quorum of four.

**Architecture obligations.** The Architect is required to: (1) specify the invocation protocol in the KoreVault API design; (2) specify the quorum requirements for each category of intervention (standard: 3 of 5; SovereignIntervention: 4 of 5; key ceremony: 5 of 5); (3) design the Priority Anchor mechanism that anchors interventions within 30 seconds; (4) design the Bond of Honour escalation path for uninvited or unauthorized interventions.


### 5.7 `BridgeInventory`

**Definition.** Live inventory ledger per asset class and corridor.

**Doctrinal anchor.** `BridgeInventory` satisfies the pillar *Evidence must survive Board, regulator, and sovereign-auditor scrutiny.* The inventory is the canonical record of what the bridge holds: every funded HTLC, every completed swap, every refunded amount. It is the primary evidence surface for any regulatory inspection of bridge operations.

**Architecture obligations.** The Architect is required to: (1) specify the double-entry ledger structure; (2) design the reconciliation procedure that runs at each 15-minute compaction; (3) design the drift-detection alert in SwapTelemetry (threshold: 0.01%); (4) specify the anchor-based reconstruction procedure for inventory recovery after a processing failure.


### 5.8 `SwapTelemetry`

**Definition.** Telemetry stream exposing bridge health metrics.

**Doctrinal anchor.** `SwapTelemetry` satisfies the pillar *HTLC construction and sovereign time-bounds.* The telemetry stream is the observability layer that makes HTLC time-bounds operationally visible: without SwapTelemetry, an operator cannot know that a ClaimProofWindow is approaching expiry until it is too late to intervene.

**Architecture obligations.** The Architect is required to: (1) design the telemetry schema (see Section 4.4.3 for the canonical schema); (2) specify the consumer integrations (Sentinel, regulatory reporting, FATF Rec 16 monitoring, MAS PS-N02 incident reporting); (3) design the latency SLO for telemetry emission (target: under 5 seconds from event to consumer receipt); (4) design the telemetry gap alert (any gap over 60 seconds triggers CASE_OPEN in Sentinel).


### 5.9 `PartialFillBuffer`

**Definition.** Transient buffer holding partially-filled swaps.

**Doctrinal anchor.** `PartialFillBuffer` satisfies the pillar *Bridge custody keys under threshold cryptography.* The buffer holds the custody obligation for partially-funded swaps until they are either completed (matched with a full counterparty position) or abandoned (TTL exceeded, routed to SwapRefundPath).

**Architecture obligations.** The Architect is required to: (1) specify the buffer capacity per corridor; (2) specify the TTL formula; (3) design the flush mechanism; (4) design the evidence record for each buffer entry creation, match attempt, and flush event; (5) design the monitoring integration with SwapTelemetry for buffer fill-level alerts (threshold: 80% capacity).


### 5.10 `FeeRouter`

**Definition.** Splits fees across Kore Nation, corridor, and operator accounts.

**Doctrinal anchor.** `FeeRouter` satisfies the pillar *Bridge observability — flows, inventory, drift.* The fee routing is itself a flow that must be observable and auditable: any misconfiguration in the FeeRouter produces an inventory drift that will be detected by BridgeAttestation and trigger a reconciliation obligation.

**Architecture obligations.** The Architect is required to: (1) specify the fee split configuration schema in the `CorridorWhitelist` entry; (2) design the FeeRouter execution path such that fee routing is atomic with swap settlement; (3) design the reconciliation procedure for fee routing failures; (4) design the evidence record for each fee routing event (anchored within 90 seconds).


### 5.11 `BridgeAttestation`

**Definition.** Periodic cryptographic attestation of bridge state.

**Doctrinal anchor.** `BridgeAttestation` satisfies the pillar *Defence against re-entrancy and partial-swap exploits.* The attestation is the periodic integrity check that confirms the bridge state is internally consistent and that no unreported inventory change has occurred.

**Architecture obligations.** The Architect is required to: (1) specify the attestation cadence (every 15 minutes, aligned with the KoreChain compaction cadence); (2) design the attestation signature procedure (KoreChain consensus layer plus WitnessCommittee automated agent); (3) design the gap detection and retrospective attestation procedure; (4) specify the evidence record for each attestation (retained 7 years).


### 5.12 `CorridorWhitelist`

**Definition.** Whitelist of permitted bridge corridors per counterparty.

**Doctrinal anchor.** `CorridorWhitelist` satisfies the pillar *Recovery via SovereignIntervention primitive.* The whitelist is the governance instrument that determines which corridors can be used and by whom. It is the first line of defence against unauthorised value flows through the bridge.

**Architecture obligations.** The Architect is required to: (1) specify the whitelist entry schema (see Section 4.4.2); (2) design the Corridor Chamber governance process for whitelist additions; (3) design the expiry and renewal procedure; (4) specify the FATF Rec 16 re-identification requirement at renewal; (5) design the automatic suspension mechanism for expired entries; (6) design the audit trail for all whitelist modifications (anchored on KoreChain within 90 seconds).


### 5.13 `SwapRefundPath`

**Definition.** Deterministic refund path if the counterparty fails.

**Doctrinal anchor.** `SwapRefundPath` satisfies the pillar *HTLC construction and sovereign time-bounds.* The refund path is the originator's sovereign protection: the unconditional right to recover their funds if the counterparty does not fulfil their obligation within the `ClaimProofWindow`.

**Architecture obligations.** The Architect is required to: (1) specify the deterministic derivation algorithm for the refund path (derived from the `SwapProposal` record at construction time, not at refund time); (2) design the automatic expiry processing pipeline; (3) specify the WitnessCommittee verification step (the committee must confirm the `refund_path_hash` matches the `SwapProposal` before execution); (4) design the evidence record for the full refund sequence.


### 5.14 `WitnessCommittee`

**Definition.** Committee validating bridge swap evidence.

**Doctrinal anchor.** `WitnessCommittee` satisfies the pillar *Bridge custody keys under threshold cryptography.* The committee is the governance body that provides human-level attestation for all custody key operations, SovereignIntervention invocations, and key ceremonies. It is the sovereign check on automated processing: no fully automated operation can bypass WitnessCommittee attestation for high-stakes operations.

**Architecture obligations.** The Architect is required to: (1) specify the committee composition and quorum rules (see Section 4.2.3); (2) design the attestation ceremony for each quorum category; (3) specify the meeting cadence and record-keeping requirements; (4) design the conflict resolution procedure; (5) specify the evidence anchoring requirement for all meeting records (24-hour KoreChain anchor).


### 5.15 `BridgeIncidentDossier`

**Definition.** Canonical dossier for bridge incidents and resolutions.

**Doctrinal anchor.** `BridgeIncidentDossier` satisfies the pillar *Atomic swap lifecycle — propose, fund, claim, refund.* Every disruption to the normal lifecycle — whether caused by a technical failure, a counterparty default, or an adversarial event — must be documented in a canonical dossier that provides a complete evidence record from incident detection to resolution.

**Architecture obligations.** The Architect is required to: (1) specify the dossier schema (see Section 4.3.4 for the canonical schema); (2) design the automated dossier population pipeline (Sentinel case creation, telemetry event aggregation, KoreChain anchor retrieval); (3) specify the mandatory fields and conditional fields; (4) design the regulatory anchor mapping requirement (every dossier must cite the applicable regulatory anchor); (5) specify the retention policy (7 years minimum; indefinitely for matters referred to Bond Court).


## 6. Cross-Chain Topology Design

### 6.1 Hub-and-spoke architecture

The Bridge & Atomic Swap stack uses a hub-and-spoke topology with KoreChain as the central hub. Each external ledger (spoke) connects to the hub through a dedicated KoreBridge adapter. No spoke communicates directly with another spoke: all value flows pass through the KoreBridge adapter on the originating side, traverse the hub for evidence anchoring, and exit through the KoreBridge adapter on the destination side.

This topology provides:
1. **Single anchor point.** All bridge state is anchored on KoreChain; the hub is the canonical truth for all corridors.
2. **Isolation.** A failure or compromise on one spoke does not propagate to other spokes; each adapter is independently LICK-signed and CorridorWhitelist-gated.
3. **Regulatory compliance.** The hub topology makes it possible to implement FATF Rec 16 at the hub layer: all VASP-to-VASP Travel Rule obligations are checked at KoreChain, not at the spoke adapters.
4. **Observability.** SwapTelemetry aggregates flows from all spokes at the hub layer; the corridor plane sees all corridors in a single observability surface.

### 6.2 Corridor pair design

Each corridor is a pair: (originating spoke, destination spoke). A corridor is identified by its `corridor_ref` — a structured identifier with the form `<originating_ledger>:<destination_ledger>:<asset_class>`. For example: `ETH:KN:TOKEN` (Ethereum to KoreChain, token assets).

The Architect is responsible for:
1. Specifying the corridor naming convention in the system design document.
2. Designing the adapter interface for each spoke type (UTXO-based chains, account-based chains, and sovereign-native chains each have distinct adapter patterns).
3. Specifying the finality model for each spoke: the number of block confirmations required before a funded HTLC is considered settled on the spoke.
4. Designing the finality monitoring integration with SwapTelemetry: finality events must be emitted within 30 seconds of the confirmation threshold being reached.

### 6.3 External chain adapter interface specification

Each KoreBridge adapter for an external spoke must implement the following interface:

```
interface KoreBridgeAdapter {
  // Submit HTLC to the external chain
  submitHTLC(htlcParams: HTLCParams): ExternalChainRef;

  // Poll for funding confirmation on the external chain
  pollFunding(externalRef: ExternalChainRef): FundingStatus;

  // Submit claim pre-image to the external chain
  submitClaim(externalRef: ExternalChainRef, preimage: bytes32): ClaimResult;

  // Submit refund to the external chain (on HTLC expiry)
  submitRefund(externalRef: ExternalChainRef): RefundResult;

  // Get current finality status for a submitted transaction
  getFinalityStatus(externalRef: ExternalChainRef): FinalityStatus;
}
```

Each adapter implementation is independently reviewed by the Architect and countersigned before it is admitted to the KoreBridge registry. The review checklist is part of the corridor onboarding dossier.

### 6.4 Finality model

The finality model specifies how many block confirmations KoreBridge requires before treating an external chain transaction as settled. Insufficient confirmation depth risks settlement finality loss — a condition where a transaction appears settled but is later reversed by a chain reorganisation.

The Architect specifies the finality threshold for each spoke in the corridor onboarding dossier. The threshold must be:
1. Derived from the spoke chain's published reorganisation statistics.
2. Conservative enough to tolerate a six-standard-deviation reorganisation event.
3. Reviewed annually and updated if the spoke chain's reorganisation statistics change materially.

The finality threshold is recorded in the `CorridorWhitelist` entry as `finality_confirmation_depth` and is enforced by the KoreBridge adapter.


## 7. BridgeCustodyKey Threshold-Signing Scheme Selection

### 7.1 Scheme selection rationale

The selection of Shamir Secret Sharing (SSS) for the BridgeCustodyKey is recorded in ADR-BAS-003 (see Section 14). The competing schemes considered were:

| Scheme | Threshold | Pros | Cons | Selected |
|---|---|---|---|---|
| Single key | 1-of-1 | Simplicity | Single point of failure; no geographic distribution | No |
| Multi-sig (naive) | 2-of-3 | Widely supported | Insufficient quorum depth; two-share compromise sufficient | No |
| Shamir Secret Sharing | 3-of-5 | Mathematically proven; no single-point; geographic distribution | Key ceremony complexity | Yes |
| Multi-Party Computation | 3-of-5 | No reconstructed key ever exists | Implementation complexity; limited HSM support | Considered |
| Threshold ECDSA | 3-of-5 | Online signing; no key reconstruction | Chain-specific; not chain-agnostic | Considered |

SSS was selected because: (a) it is mathematically proven; (b) it is chain-agnostic (the signing output is compatible with any signature scheme the external chain requires); (c) it supports HSM custody of each share; (d) it aligns with the WitnessCommittee governance model.

### 7.2 Key ceremony protocol

The key ceremony is executed at initial corridor onboarding and at each annual rotation. The protocol:

1. The Sovereign Auditor convenes the five key custodians in person or under secure multi-party video.
2. A fresh 256-bit random key is generated using a hardware RNG under Sovereign Auditor observation.
3. The SSS algorithm splits the key into five shares with threshold three.
4. Each share is immediately loaded into its designated HSM. The plaintext share is never exposed after loading.
5. The HSM generates a public attestation of the loaded share. Each attestation is countersigned by the WitnessCommittee.
6. The ceremony record — including all five attestations, the WitnessCommittee countersignatures, and the Sovereign Auditor's ratification — is anchored on KoreChain within 24 hours.
7. The previous key's shares are destroyed under Sovereign Auditor supervision at the end of the ceremony.

### 7.3 Key rotation procedure

Annual key rotation follows the same ceremony protocol. In addition:
1. All in-flight swaps using the previous key must be settled or refunded before rotation proceeds.
2. The `BridgeCustodyKey` is marked as `rotation_pending = true` in KoreVault, halting new corridor operations until the rotation is complete.
3. After the new key is loaded and attested, `rotation_pending = false` is set and operations resume.
4. The `CorridorWhitelist` entries referencing the old key are updated to reference the new key hash within 24 hours of ceremony completion.


## 8. WitnessCommittee Governance Design

### 8.1 Committee lifecycle

The WitnessCommittee has a three-year term for each member, staggered to ensure continuity. No more than two members' terms expire in the same calendar year. A member whose term expires without renewal is replaced before the expiry date; the WitnessCommittee may not operate with fewer than five active members.

### 8.2 Attestation ceremony

For standard quorum operations (3 of 5), the attestation ceremony proceeds:
1. The requesting module (KoreBridge, KoreVault, or KoreNation) generates an attestation request record with the operation payload.
2. The request is presented to WitnessCommittee members via the sovereign attestation channel.
3. Each member reviews the request and signs with their WitnessCommittee LICK key (RSA-4096 HSM).
4. When the third signature is received, the quorum is confirmed and the operation proceeds.
5. The attestation record — request, three signatures, and confirmation — is anchored on KoreChain within 90 seconds.

For Priority Anchor operations (`SovereignIntervention`), the 30-second anchor SLO applies. WitnessCommittee members operating on urgent quorum requests must respond within 15 seconds of receiving the request.

### 8.3 Conflict resolution

When two WitnessCommittee members produce conflicting attestations for the same operation:
1. The operation is paused immediately.
2. A `BridgeIncidentDossier` is opened citing the conflicting attestations.
3. The Sovereign Auditor is notified.
4. The Sovereign Auditor reviews the attestations and the supporting evidence.
5. The Sovereign Auditor issues a tie-breaking ruling, signed and anchored on KoreChain.
6. The committee member whose attestation is found to be incorrect is subject to a Bond of Honour inquiry.


## 9. SwapState Machine Reference

### 9.1 State machine definition

The canonical SwapState machine for the Bridge & Atomic Swap track has four states:

| State | Ordinal | Description |
|---|---:|---|
| PENDING | 0 | SwapProposal accepted; HTLC constructed; no legs funded yet |
| TIMELOCKED | 1 | Originating leg funded; HTLC active; awaiting counterparty funding and claim |
| COMPLETED | 2 | Both legs settled; claim proof verified; swap finalised |
| REFUNDED | 3 | HTLC expired, validation failed, or SovereignIntervention executed; originator refunded |

### 9.2 State transitions

| From | To | Trigger | Evidence required |
|---|---|---|---|
| PENDING | TIMELOCKED | Originating leg funded on external chain; finality confirmed | KoreBridge anchor record; funding confirmation from adapter |
| TIMELOCKED | COMPLETED | Counterparty funds and claims; pre-image revealed; verified by WitnessCommittee | Claim record; WitnessCommittee attestation; BridgeInventory update |
| TIMELOCKED | REFUNDED | ClaimProofWindow expired; SwapRefundPath executed | Expiry record; refund execution record; BridgeInventory update |
| PENDING | REFUNDED | SwapProposal validation failed; or SovereignIntervention before funding | Validation failure record; or SovereignIntervention dossier |
| Any non-terminal | REFUNDED | SovereignIntervention with WitnessCommittee quorum (4 of 5) | BridgeIncidentDossier; 4-of-5 quorum attestation; Priority Anchor |

COMPLETED and REFUNDED are terminal states. No transition out of a terminal state is possible without a Board of Examiners override, which is not an in-protocol operation.

### 9.3 Error states

The following conditions are not represented as states in the machine but trigger evidence-generating error branches:

| Condition | Trigger | Response |
|---|---|---|
| `anchor_pending = true` older than 300 s | Compaction SLO breach | Sentinel CASE_OPEN; BridgeAttestation anomaly |
| `reentrancy_lock = true` for over 120 s | ReentrancyGuard not released | Sentinel CASE_ELEVATED; BridgeIncidentDossier |
| `inventory_drift_pct > 0.01%` | BridgeAttestation drift detection | Sentinel CASE_OPEN; reconciliation initiated |
| WitnessCommittee quorum timeout | No quorum within 60 s of request | Operation queued; Sentinel CASE_OPEN; Lead Faculty notified |


## 10. BridgeAuditBundle Specification

### 10.1 Bundle composition

A `BridgeAuditBundle` is the complete evidence package assembled for any audit, Board of Examiners review, regulatory inspection, or `SovereignIntervention` invocation. Its canonical composition:

| Component | Source | Required for |
|---|---|---|
| KoreBridge records | KoreBridge data store | All bundles |
| KoreVault records | KoreVault data store | All bundles |
| KoreChain anchor records | KoreChain ledger | All bundles |
| WitnessCommittee attestations | WitnessCommittee meeting records | Custody and SovereignIntervention bundles |
| BridgeAttestation sequence | KoreChain compaction records | Audit and regulatory bundles |
| BridgeIncidentDossier(s) | KoreChain dossier store | Incident and SovereignIntervention bundles |
| Regulatory anchor mapping | Compliance architecture document | Regulatory bundles |
| SwapTelemetry extract | Observability infrastructure | Regulatory and audit bundles |
| LICK signature verification report | KoreBridge/KoreVault | All bundles |

### 10.2 Assembly procedure

The Architect designs the automated bundle assembly pipeline:

```bash
korecli bridge-atomic-swap bundle \
  --swap-id <swap_id> \
  --corridor <corridor_ref> \
  --from-ts <start_ts> \
  --to-ts <end_ts> \
  --include-attestations \
  --include-telemetry \
  --out ./bundles/<swap_id>-audit-bundle.zip
```

The assembled bundle is LICK-signed by the operator and the WitnessCommittee automated agent before submission. Unsigned bundles are rejected by the Board of Examiners without review.

### 10.3 Verification procedure

On receipt, the Board of Examiners verifies the bundle:
1. LICK signature on the bundle ZIP is verified against the operator's KoreID persona certificate.
2. All KoreChain anchor references (`anchor_tx_id` fields) are verified against the live KoreChain.
3. The BridgeAttestation sequence is checked for gaps.
4. The WitnessCommittee attestation records are checked for quorum sufficiency.
5. Any `anchor_pending = true` records are flagged for explanation.
6. The regulatory anchor mapping is reviewed for completeness (all five anchors must be addressed).


## 11. Compliance Architecture

### 11.1 Regulatory anchor obligations matrix

The Architect is required to produce a compliance architecture document that maps each regulatory anchor to the specific design surfaces, evidence artefacts, and retention policies it requires. The following matrix is the minimum required coverage:

| Regulatory anchor | Design surface | Evidence artefact | Retention | Architect obligation |
|---|---|---|---|---|
| ISO 20022 | SwapProposal schema; BridgeInventory messaging | ISO 20022-formatted SwapProposal; BridgeInventory extract | 7 years | Design message transformation layer in KoreBridge |
| FATF Rec 16 | SwapProposal Travel Rule payload; CorridorWhitelist FATF status | Travel Rule payload per swap; Whitelist FATF audit log | 7 years | Specify Travel Rule payload schema; design FATF status validation in KoreNation |
| MiCAR | BridgeCustodyKey custody architecture; WitnessCommittee governance | Custody architecture document; WitnessCommittee meeting records | Indefinitely (governance docs); 7 years (operational) | Author MiCAR CASP custody architecture document; design governance evidence pipeline |
| MAS PS-N02 | BridgeIncidentDossier schema; SwapTelemetry incident reporting | Incident dossiers; automated incident reports | 7 years (MAS); 7 years (sovereign doctrine) | Design MAS PS-N02 incident report format compatibility in BridgeIncidentDossier |
| UK JMLSG | CorridorWhitelist KYC review; SwapTelemetry transaction monitoring | KYC review records per whitelist entry; monitoring rule documentation | 5 years (JMLSG); 7 years (sovereign doctrine) | Design JMLSG-compliant KYC review workflow; specify transaction monitoring rules |

### 11.2 Architect-specific compliance obligations

The Architect holding `KN-X-DLT-BAS` has the following specific compliance obligations that cannot be delegated:

1. **MiCAR custody architecture document.** The Architect must author a document mapping the BridgeCustodyKey 3-of-5 threshold scheme to MiCAR Article requirements. This document must be updated annually and countersigned by the Sovereign Auditor.
2. **CorridorWhitelist ratification countersignature.** The Architect must countersign every corridor onboarding ratification record to confirm the technical design review is complete. This countersignature is required before the `CorridorWhitelist` entry is activated.
3. **ADR ratification.** Every ADR in the BAS ADR Register (Section 14) must be authored, reviewed, and ratified by the Architect. ADRs proposing changes to the hash function, threshold parameters, or state machine are additionally subject to Board of Examiners ratification.
4. **Threat model maintenance.** The Architect must maintain the threat model for each module (KoreBridge, KoreVault, KoreChain, KoreNation corridor plane) and update it whenever a new attack vector is identified or a design change is implemented.
5. **Annual compliance review.** The Architect participates in the annual compliance review alongside the Sovereign Auditor and the Regulatory Affairs Faculty. The review produces a signed compliance attestation that is anchored on KoreChain.


## 12. Architecture Role Obligations

### 12.1 What the Architect must design

The following design artefacts are mandatory outputs of the `KN-X-DLT-BAS` credential holder:

1. **HTLC protocol specification** — full specification of HTLC construction, time-bound derivation, pre-image custody, and expiry processing. Must be reviewed by the Sovereign Auditor and Board of Examiners before any corridor goes live.
2. **BridgeCustodyKey custody architecture** — specification of the 3-of-5 threshold scheme, HSM requirements, key ceremony protocol, geographic distribution plan, and key rotation procedure. Must satisfy MiCAR Article requirements.
3. **WitnessCommittee governance framework** — specification of committee composition, quorum rules, attestation ceremony, conflict resolution, and evidence anchoring requirements.
4. **Corridor onboarding dossier template** — the canonical template for onboarding a new corridor, including all regulatory anchor checks, sandbox test requirements, and Architect countersignature points.
5. **SwapTelemetry consumer architecture** — specification of the observability consumer integrations (Sentinel, regulatory reporting, FATF monitoring, MAS PS-N02 incident reporting).
6. **BridgeAuditBundle assembly pipeline** — automated pipeline design for assembling complete audit bundles on demand.
7. **Compliance architecture document** — the regulatory anchor obligations matrix from Section 11.1, expanded with specific design surface references and evidence artefact templates.

### 12.2 What the Architect must decide

The following decisions are reserved to the `KN-X-DLT-BAS` Architect:

1. Hash function selection for HTLC (currently SHA-256; any change requires a Board-ratified ADR amendment).
2. BridgeCustodyKey threshold parameters (currently 3-of-5; any change requires a Board-ratified ADR amendment).
3. ClaimProofWindow bounds (currently 1,800 s minimum, 604,800 s maximum; recorded in ADR-BAS-005).
4. PartialFillBuffer capacity and TTL parameters per corridor.
5. External chain adapter finality thresholds per spoke.
6. SwapTelemetry alert thresholds (latency SLO, drift threshold, gap alert).
7. WitnessCommittee quorum categories and thresholds.

### 12.3 What the Architect must document

1. Every design decision in the reserved list above must be documented as an ADR (see Section 14 for the canonical format and register).
2. Every threat model update must be documented with a version history.
3. Every corridor onboarding countersignature must be accompanied by a written technical review record.
4. Every compliance architecture document update must be dated, versioned, and countersigned by the Sovereign Auditor.
5. Every annual compliance review attestation must be anchored on KoreChain within 24 hours of signing.

### 12.4 Formal review obligations

The Architect participates in the following formal review processes under the `KN-X-DLT-BAS` credential:

| Review | Cadence | Output | Countersigning authority |
|---|---|---|---|
| HTLC protocol review | Annual or on hash function update | Updated HTLC specification | Board of Examiners |
| BridgeCustodyKey key ceremony | Annual | Key ceremony record | Sovereign Auditor |
| Corridor onboarding review | On each new corridor | Countersigned onboarding dossier | Corridor Chamber |
| Compliance architecture review | Annual | Signed compliance attestation | Sovereign Auditor |
| Threat model review | Annual or on new attack vector | Updated threat model | Lead Faculty, KN-X-DLT-BAS |
| ADR register review | Annual | Updated ADR register | Board of Examiners |
| WitnessCommittee governance review | Annual | Updated governance framework | Academy Registrar |


## 13. Failure-Mode-to-Defending-Discipline Matrix

The following matrix maps each failure mode to its defending discipline, the sovereign recovery procedure, and the regulatory anchor implicated. Architects use this matrix in threat model reviews and corridor onboarding dossiers.

| Failure mode | Defending discipline | Recovery procedure | Regulatory anchor |
|---|---|---|---|
| HTLC hash function collision | SHA-256 selection (ADR-BAS-001); annual review | Halt corridor; SovereignIntervention; Board of Examiners notification | ISO 20022; MiCAR |
| BridgeCustodyKey share compromise | 3-of-5 SSS; HSM custody; geographic distribution | Emergency key ceremony under Sovereign Auditor | MiCAR; FATF Rec 16 |
| ClaimProofWindow expiry undetected | SwapTelemetry monitoring; 75%/90% alerts | SwapRefundPath automatic execution | ISO 20022 |
| ReentrancyGuard bypass | CEI pattern; LICK-signed lock token; Sentinel detection | Automatic rollback; CASE_OPEN; SovereignIntervention | MiCAR |
| SovereignIntervention misuse | Quorum gate (4 of 5); BridgeIncidentDossier requirement | Bond Court referral; suspension of invocation right | MiCAR; UK JMLSG |
| BridgeInventory drift > 0.01% | BridgeAttestation every 15 min; drift alert | Reconciliation from KoreChain anchor | ISO 20022; MAS PS-N02 |
| WitnessCommittee quorum failure | Five-member design; geographic distribution | Emergency quorum expansion under Sovereign Auditor | MiCAR |
| CorridorWhitelist staleness | Quarterly review; expiry-based suspension | Corridor suspension; FATF Rec 16 re-identification | FATF Rec 16; UK JMLSG |
| BridgeAttestation gap | Automated attestation; 60-s gap alert | Retrospective attestation; BridgeIncidentDossier | ISO 20022; MAS PS-N02 |
| Travel Rule payload missing | SwapProposal validation; FATF status check | Reject proposal; CASE_OPEN; counterparty notification | FATF Rec 16 |
| FeeRouter misconfiguration | CorridorWhitelist fee split validation at onboarding | BridgeAuditBundle reconciliation; Sovereign Auditor supervised correction | ISO 20022 |
| PartialFillBuffer overflow | Buffer capacity ceiling; 80% fill alert | TTL flush; SwapRefundPath execution for abandoned partials | ISO 20022 |
| Pre-image theft | LICK-signed encryption; HSM storage | Halt corridor; BridgeIncidentDossier; Board notification | MiCAR; FATF Rec 16 |
| Finality depth underestimate | Conservative threshold (ADR); annual review against chain stats | Halt corridor; renegotiate finality threshold; re-onboard | ISO 20022; MiCAR |
| BridgeIncidentDossier incomplete | Mandatory field validation; WitnessCommittee review | Return for completion before any regulatory submission | All anchors |


## 14. ADR Register

### 14.1 ADR format

Each Architecture Decision Record (ADR) in this register follows the canonical format:

- **ADR-BAS-NNN** — identifier
- **Status** — Proposed / Accepted / Superseded / Deprecated
- **Context** — the situation that necessitated the decision
- **Decision** — the specific design choice made
- **Consequences** — the obligations and constraints that follow from the decision
- **Ratified by** — the sovereign body that ratified the ADR
- **Date** — ratification date

### 14.2 ADR-BAS-001: SHA-256 as HTLC hash function

**Status.** Accepted.
**Context.** The HTLC construction in KoreBridge requires a hash function for the pre-image commitment. The function must be: (a) supported natively on all target external chains; (b) resistant to pre-image and collision attacks; (c) compatible with ISO 20022 message integrity requirements.
**Decision.** SHA-256 is selected as the sole permitted HTLC hash function. No alternative hash function may be used without a Board-ratified ADR amendment.
**Consequences.** All HTLC records in KoreBridge have `htlc_hash` values that are exactly 64 hexadecimal characters. A record with a different-length hash value is invalid and triggers a CASE_OPEN. The Architect must include SHA-256 compatibility in all external chain adapter reviews.
**Ratified by.** Board of Examiners.

### 14.3 ADR-BAS-002: KoreBridge fail-closed design principle

**Status.** Accepted.
**Context.** KoreBridge processes operations from external chains and counterparties. Ambiguous or incomplete requests must be handled consistently. Two options were considered: fail-open (accept and flag) or fail-closed (reject and alert).
**Decision.** KoreBridge operates fail-closed: any ambiguous or incomplete request is rejected at the gateway with a specific `reason` code and a Sentinel `CASE_OPEN` is opened. No partial acceptance is possible.
**Consequences.** All KoreBridge endpoints return HTTP 400 with a structured error body for invalid requests. The `reason` field is mandatory in all error responses. Operators must resolve the reason before resubmitting. This increases operational friction but eliminates evidence gaps caused by partial acceptances.
**Ratified by.** Board of Examiners.

### 14.4 ADR-BAS-003: 3-of-5 Shamir Secret Sharing for BridgeCustodyKey

**Status.** Accepted.
**Context.** The BridgeCustodyKey requires a threshold custody scheme. Options considered: single key, 2-of-3 multi-sig, 3-of-5 SSS, 3-of-5 MPC, 3-of-5 threshold ECDSA. Requirements: chain-agnostic; HSM-compatible; supports geographic distribution; mathematically proven.
**Decision.** 3-of-5 Shamir Secret Sharing with RSA-4096 HSM custody per share and maximum two shares per jurisdiction zone.
**Consequences.** Key ceremony is required at initial issuance and annually. No corridor operations proceed during key rotation (`rotation_pending = true`). WitnessCommittee attestation is required for every custody key operation.
**Ratified by.** Board of Examiners; Sovereign Auditor.

### 14.5 ADR-BAS-004: PartialFillBuffer TTL and capacity

**Status.** Accepted.
**Context.** The PartialFillBuffer requires bounded capacity and a time-to-live policy to prevent the accumulation of stale partial fills that consume bridge inventory without completing.
**Decision.** Maximum buffer size: 1,000 entries per corridor. Buffer TTL: 50% of the `claim_proof_window_s` of the oldest entry. Flush trigger: matching counterparty proposal. Alert threshold: 80% capacity fill triggers CASE_OPEN.
**Consequences.** Corridors with high-frequency partial fills must size the ClaimProofWindow generously to avoid premature TTL expiry. The Architect must document the buffer parameters in each corridor onboarding dossier.
**Ratified by.** Board of Examiners.

### 14.6 ADR-BAS-005: ClaimProofWindow bounds

**Status.** Accepted.
**Context.** Originators may propose ClaimProofWindow values that are either too short (producing unrealisable swaps) or too long (tying up bridge inventory indefinitely). Bounds are needed.
**Decision.** Minimum: 1,800 seconds (30 minutes). Maximum: 604,800 seconds (7 days). Values outside these bounds are rejected at the KoreNation corridor plane gateway with a structured error.
**Consequences.** All `SwapProposal` records submitted to KoreVault must have `claim_proof_window_s` within [1800, 604800]. Proposals outside this range cannot proceed. The Architect must communicate these bounds to corridor counterparties during onboarding.
**Ratified by.** Board of Examiners.

### 14.7 ADR-BAS-006: Priority Anchor SLO for SovereignIntervention

**Status.** Accepted.
**Context.** SovereignIntervention is a safety-critical operation. The standard 90-second write SLO is insufficient for an intervention that overrides the SwapState machine during a live incident. A shorter SLO is needed to ensure the intervention is anchored before any downstream system processes the overridden state.
**Decision.** SovereignIntervention records are anchored via a Priority Anchor path with a 30-second SLO. This path bypasses the standard compaction queue and submits directly to the KoreChain priority anchor endpoint.
**Consequences.** The Priority Anchor path must be tested quarterly as part of corridor operational readiness. Any Priority Anchor SLO breach triggers a CASE_ELEVATED in Sentinel. The Architect must include Priority Anchor capacity in the KoreChain infrastructure design.
**Ratified by.** Board of Examiners; Sovereign Auditor.


## 15. Concept Dictionary (Continued)

### 5.10 FeeRouter

**FeeRouter** is the module within KoreBridge responsible for computing, collecting, and distributing the fees associated with each corridor swap operation. FeeRouter reads the fee schedule registered in the `CorridorWhitelist` for each corridor and applies it to every settled swap. Fee schedules may be: flat per swap, percentage of notional value, or tiered by notional band.

The fee split is defined per corridor in the onboarding dossier. A standard split allocates portions to: (a) the KoreBridge operator, (b) the WitnessCommittee operational reserve, (c) the sovereign evidence retention fund, and (d) any regulatory compliance reserve the corridor counterparty is required to maintain. FeeRouter records the fee computation and the distribution ledger entry in the BridgeInventory update that accompanies each COMPLETED swap. All fee records are anchored on KoreChain as part of the BridgeAttestation compaction.

An Architect designing a FeeRouter integration must specify: fee schedule parameters, fee split ratios, the BridgeInventory update schema for fee events, and the BridgeAuditBundle fee extract format. Misconfigured fee splits are detected during the quarterly BridgeAttestation audit and escalated to the Sovereign Auditor.

### 5.11 BridgeAttestation

**BridgeAttestation** is the periodic reconciliation process that compares the live BridgeInventory state with the KoreChain anchor record. Attestation runs every 15 minutes, matching the KoreChain anchoring cadence. Each attestation produces an `attestation_record` that is itself anchored on KoreChain.

An attestation record includes: the attestation timestamp, the BridgeInventory snapshot hash, the KoreChain anchor reference being compared, the drift percentage, and the attestation result (`clean` or `drift_detected`). If `drift_detected`, the attestation record additionally includes the set of divergent records and the reconciliation procedure initiated.

Attestation gaps — periods in which no attestation record is anchored — are detected by a Sentinel gap monitor. A gap exceeding 60 seconds triggers a CASE_OPEN. A gap exceeding 300 seconds triggers a CASE_ELEVATED and notifies the Lead Faculty. The Architect designing the attestation pipeline must ensure the pipeline has sufficient redundancy to avoid gaps under single-component failure conditions.

### 5.12 CorridorWhitelist

**CorridorWhitelist** is the sovereign registry of approved corridor pairs. Only corridors listed with status `active` in the CorridorWhitelist may process SwapProposals. Each entry includes: `corridor_ref`, the originating and destination ledger identifiers, the asset class, the finality confirmation depth, the FATF jurisdictional status, the fee schedule, the KYC review cadence, the PartialFillBuffer parameters, and the ClaimProofWindow bounds for the corridor.

The Architect designs the CorridorWhitelist schema and the validation rules enforced at the KoreNation gateway. Every new whitelist entry is countersigned by the Architect, the Sovereign Auditor, and the Corridor Chamber before activation. Suspended entries (status `suspended`) may not process new proposals but may still complete in-flight swaps if their HTLC has not expired.

### 5.13 SwapRefundPath

**SwapRefundPath** is the automated procedure executed by KoreBridge when a TIMELOCKED swap's ClaimProofWindow expires without the counterparty having claimed the pre-image. The procedure: (a) verifies the HTLC expiry on the originating chain; (b) submits the refund transaction to the originating chain; (c) updates the SwapState machine to REFUNDED; (d) produces a refund execution record in the BridgeInventory; (e) anchors the refund record on KoreChain via the standard write path.

The Architect must design the SwapRefundPath to be idempotent: if the refund transaction is submitted more than once (due to a retry) the second submission must be a no-op, not a double-refund. The ReentrancyGuard is employed on the SwapRefundPath execution to enforce idempotency at the application layer. The KoreBridge adapter for the originating chain must also implement UTXO or nonce-based double-submit protection at the chain layer.

### 5.14 WitnessCommittee

**WitnessCommittee** is the five-member sovereign governance body responsible for: (a) attesting BridgeCustodyKey ceremonies; (b) countersigning SovereignIntervention invocations; (c) providing the quorum gate for Priority Anchor operations; and (d) serving as the independent evidence reviewer for `BridgeIncidentDossier` escalations.

WitnessCommittee membership is governed by the criteria in Section 8.1. Each member holds a LICK key (RSA-4096) in a personal HSM. For standard quorum (3 of 5), any three members' signatures satisfy attestation. For SovereignIntervention, four of five signatures are required. The WitnessCommittee does not hold operational keys; it holds governance keys only. The distinction between governance and operational key possession is a core principle of the MiCAR custody architecture.

### 5.15 BridgeIncidentDossier

**BridgeIncidentDossier** is the structured evidence dossier opened for any confirmed or suspected bridge incident. A `BridgeIncidentDossier` is required before any SovereignIntervention invocation. Each dossier includes: incident identifier, opening timestamp, opening authority, affected corridors and swaps, incident classification (operational failure, security breach, compliance violation, governance irregularity), evidence records assembled, WitnessCommittee review records, and the closing authority's determination.

Dossiers are anchored on KoreChain within 24 hours of opening. Regulatory-significant dossiers (those involving Travel Rule failures, AML-related anomalies, or BridgeCustodyKey custody events) are additionally reported to the Sovereign Auditor within four hours of opening. The Architect designs the automated dossier assembly and anchoring pipeline and specifies the mandatory field validation rules for each dossier classification.


## 16. Integration Patterns

### 16.1 Integrating KoreBridge with an account-based external chain

Account-based external chains (e.g., Ethereum, Polygon, compatible EVM networks) use the `submitHTLC` adapter to deploy a time-locked smart contract to the external chain. The HTLC contract holds the originator's funds and releases them to the counterparty upon pre-image revelation or returns them to the originator upon HTLC expiry.

The Architect specifies:
1. The HTLC contract ABI and deployment procedure.
2. The LICK signature verification logic that the HTLC contract calls to validate the pre-image.
3. The finality confirmation depth for the target network.
4. The gas estimation strategy and the maximum gas price the KoreBridge adapter will pay.
5. The interaction between the account-based HTLC and the PartialFillBuffer for fills below the minimum on-chain settlement threshold.

### 16.2 Integrating KoreBridge with a UTXO-based external chain

UTXO-based external chains (e.g., Bitcoin) use script-based HTLCs rather than smart contracts. The KoreBridge adapter constructs a P2SH or P2WSH HTLC script, submits the funding transaction, and monitors the UTXO set for spend events.

The Architect specifies:
1. The HTLC script construction and the encoding of the SHA-256 hash commitment.
2. The UTXO monitoring strategy and the confirmation depth.
3. The sweep address for HTLC expiry refunds.
4. The fee estimation strategy for the UTXO chain.

### 16.3 Integrating KoreNation with external jurisdiction registries

KoreNation's corridor plane performs FATF Rec 16 originator and beneficiary VASP identification. For each active corridor, KoreNation maintains a local cache of approved VASP identifiers sourced from the external jurisdiction registries specified in the CorridorWhitelist entry.

The Architect specifies:
1. The polling cadence for refreshing the VASP registry cache.
2. The fallback policy when the external registry is unavailable (fail-closed is the sovereign default: reject the swap rather than proceed without VASP verification).
3. The VASP identifier format validation rules for each corridor jurisdiction.
4. The reconciliation procedure for cache mismatches detected by BridgeAttestation.


## 17. Examiner Marking Reference

This section is the canonical marking reference for examiners assessing `KN-X-DLT-BAS` examination submissions.

### 17.1 Core principles — examiner checklist

An acceptable answer to any `KN-X-DLT-BAS` examination question must demonstrate:

1. **Sovereign doctrine fluency.** The candidate uses doctrinal vocabulary correctly: named primitives, state machine states, module names, and sovereign process names must be used in their correct sense.
2. **Evidence-chain reasoning.** For any design or incident scenario, the candidate demonstrates a complete evidence chain from originating event to KoreChain anchor.
3. **Regulatory anchor mapping.** The candidate maps design choices and incident responses to at least one of the five regulatory anchors.
4. **Failure-mode awareness.** The candidate identifies relevant failure modes and describes the defending discipline and recovery procedure.
5. **Bond of Honour consistency.** The candidate's recommendations are consistent with the Bond of Honour: continuous accountability; no evidence gaps; no credential impersonation; immediate escalation of integrity concerns.

### 17.2 Common examiner deductions

| Error | Deduction per instance | Notes |
|---|---|---|
| Incorrect state machine state name | 2 marks | Must be exactly PENDING, TIMELOCKED, COMPLETED, or REFUNDED |
| SHA-256 substituted with incorrect hash function | 5 marks | SHA-256 is the only permitted HTLC hash function |
| BridgeCustodyKey threshold stated incorrectly | 5 marks | Must be 3-of-5; any other value is incorrect |
| KoreChain anchoring cadence stated incorrectly | 2 marks | Must be every 15 minutes |
| Write SLO stated incorrectly | 2 marks | Must be 90 seconds |
| Priority Anchor SLO stated incorrectly | 3 marks | Must be 30 seconds |
| Evidence retention period stated incorrectly | 3 marks | Must be 7 years |
| WitnessCommittee standard quorum stated incorrectly | 3 marks | Must be 3 of 5; SovereignIntervention requires 4 of 5 |
| Missing regulatory anchor mapping | 3 marks | Every design recommendation must reference at least one anchor |
| Missing Bond of Honour reference in escalation scenario | 4 marks | Escalation scenarios require explicit Bond of Honour invocation |


## 18. Concluding Statement

This handbook is a sovereign institutional instrument, authored and maintained under the authority of the Academy of KoreNet in fulfilment of the obligations of the `KN-X-DLT-BAS` credential track. The doctrinal content herein reflects the current state of approved KoreNet sovereign practice for the Bridge & Atomic Swap architecture domain.

Candidates, examiners, faculty, and operational practitioners holding `KN-X-DLT-BAS` or `KN-CM-DLT-BAS-X-001` are required to hold this handbook as authoritative. Any discrepancy between this handbook and a subordinate document (including internal design documents, corridor onboarding dossiers, or vendor documentation) is resolved in favour of this handbook pending a Board of Examiners amendment.

The Bond of Honour is continuous and absolute. It applies to every actor named in this document and to every system that processes sovereign evidence on behalf of those actors.

> Every bridge spans a gap. Every atomic swap crosses a threshold. Every sovereign architect carries the weight of what crosses that bridge, what survives that threshold, and what answer they give when the evidence is requested.
>
> — KoreNet Academy of Sovereign Practice, Bridge & Atomic Swap Track

---
*Document class: KN-X-DLT-BAS Handbook | Classification: Candidate and Faculty Facing | Revision: current | Maintained by: Board of Examiners, KoreNet Academy*


## 19. Appendix A — Sovereign Evidence Checklist

The following checklist is reproduced verbatim from the KoreNet Sovereign Evidence Standard and applies to all operations covered by `KN-X-DLT-BAS`. Architects, operators, and examiners use this checklist to verify that an evidence package is complete and sovereign-compliant.

### A.1 Pre-operation checklist

Before any bridge corridor operation is initiated:

1. The `CorridorWhitelist` entry for the target corridor has status `active`.
2. The `BridgeCustodyKey` for the target corridor is not in `rotation_pending` state.
3. The WitnessCommittee has at least three active members available for quorum if the operation class requires attestation.
4. The KoreChain anchor service is operating within SLO (no gaps in the last 30 minutes of BridgeAttestation records).
5. The SwapTelemetry consumer is running and all alert thresholds are current.
6. The FeeRouter fee schedule for the target corridor is current and has been validated in the last quarterly review.
7. The FATF jurisdictional status of both the originating and destination parties has been verified against the most recent KoreNation registry cache.
8. The counterparty's KYC record is current (not expired).
9. The ClaimProofWindow proposed for the swap is within the bounds defined in ADR-BAS-005: [1,800 s, 604,800 s].
10. The PartialFillBuffer for the target corridor has not exceeded the 80% fill alert threshold.

### A.2 Post-operation checklist

After a swap has reached COMPLETED or REFUNDED:

1. The terminal state has been anchored on KoreChain with an `anchor_tx_id` on record.
2. The BridgeInventory has been updated to reflect the settled or refunded amounts.
3. The BridgeAttestation confirms zero drift between BridgeInventory and KoreChain anchor post-settlement.
4. The FeeRouter distribution ledger entry has been recorded and included in the BridgeAttestation.
5. The WitnessCommittee attestation (if required for the operation class) is on record.
6. The SwapTelemetry operation record shows latency within the 90-second write SLO (or within the 300-second batch SLO for compaction operations).
7. The regulatory anchor mapping fields in the swap record are populated: `iso20022_msg_ref`, `fatf_rec16_vasp_ref`, `compliance_framework_ref`.
8. The `BridgeAuditBundle` is assembleable for this swap on demand (manual spot-check required quarterly).

### A.3 Incident post-mortem checklist

After any incident resulting in a `BridgeIncidentDossier`:

1. The dossier has been anchored on KoreChain within 24 hours of opening.
2. If the incident is regulatory-significant, the Sovereign Auditor has been notified within four hours.
3. The WitnessCommittee has reviewed the dossier and at least three members have signed the review record.
4. The closing determination identifies: root cause, contributing factors, defending disciplines that failed or were absent, and remediation actions with owners and deadlines.
5. Each remediation action has been assigned to a named `KN-X-DLT-BAS` credential holder.
6. The ADR Register has been updated where the root cause reveals a design decision that must be amended.
7. The threat model has been updated to record the new or updated attack vector or failure mode.
8. The Bond of Honour status of any individual whose conduct contributed to the incident has been reviewed by the Lead Faculty.


## 20. Appendix B — LICK Signature Verification Procedure

The LICK (Layered Integrity and Custody Keychain) framework defines a multi-layer signature scheme for KoreNet sovereign artefacts. The verification procedure for a LICK-signed record:

1. **Identify the signing layer.** Each LICK-signed record carries a `lick_layer` field: `floor` (HMAC-SHA256) or `sovereign` (RSA-4096 HSM). For operational records, the floor layer is the minimum. For governance and regulatory records, the sovereign layer is required.
2. **Retrieve the signing key identifier.** The `lick_key_id` field in the record references the KoreID persona certificate of the signing authority. Retrieve the certificate from the KoreID registry.
3. **Verify the certificate.** Check: certificate is not expired; certificate is not revoked; certificate is issued by the KoreNet CA; the credential scope on the certificate includes the record class.
4. **Verify the signature.** For floor layer: recompute HMAC-SHA256 over the canonical record payload using the key material referenced by `lick_key_id` and compare with `lick_signature`. For sovereign layer: verify the RSA-4096 signature in `lick_signature` against the public key in the certificate.
5. **Verify the anchor reference.** For any record with an `anchor_tx_id`, verify the anchor by querying KoreChain for the transaction. The transaction payload hash must match the record's `payload_hash` field.
6. **Record the verification result.** The verification result (success or failure with reason) is recorded in the `BridgeAuditBundle` verification report.

A LICK signature verification failure on any record in a `BridgeAuditBundle` causes the bundle to fail the Board of Examiners review. Architects must design the bundle assembly pipeline to include automated LICK verification before submission.


## 21. Appendix C — Glossary of Doctrinal Abbreviations

| Abbreviation | Full form |
|---|---|
| ADR | Architecture Decision Record |
| BAS | Bridge & Atomic Swap (track designator in `KN-X-DLT-BAS`) |
| CEI | Checks-Effects-Interactions (design pattern) |
| FATF | Financial Action Task Force |
| HTLC | Hash Time-Locked Contract |
| HSM | Hardware Security Module |
| ISO 20022 | ISO financial messaging standard |
| JMLSG | Joint Money Laundering Steering Group (UK) |
| KYC | Know Your Customer |
| LICK | Layered Integrity and Custody Keychain |
| MAS PS-N02 | Monetary Authority of Singapore, PS Notice N02 |
| MiCAR | Markets in Crypto-Assets Regulation (EU) |
| MPC | Multi-Party Computation |
| SLO | Service Level Objective |
| SSS | Shamir Secret Sharing |
| TTL | Time to Live |
| UTXO | Unspent Transaction Output |
| VASP | Virtual Asset Service Provider |
| WC | WitnessCommittee (when abbreviated in operational logs) |


## 22. Appendix D — Threat Model Template

The following template is the minimum required structure for a `KN-X-DLT-BAS` threat model document. The Architect maintains one instance of this document per module in scope (KoreBridge, KoreVault, KoreChain corridor adapter, KoreNation corridor plane).

### D.1 Document metadata

| Field | Value |
|---|---|
| Module | (KoreBridge / KoreVault / KoreChain / KoreNation) |
| Credential scope | KN-X-DLT-BAS |
| Version | (increment on each review) |
| Author | (KN-X-DLT-BAS holder name and KoreID) |
| Last reviewed | (date) |
| Next review due | (date; maximum 12 months from last review) |
| Review trigger | Annual; or on discovery of new attack vector; or on design change |

### D.2 Scope

Define the module boundary for this threat model:
1. All components within the module's trust boundary.
2. All external interfaces (APIs, chain adapters, WitnessCommittee channels, SwapTelemetry feeds).
3. Out-of-scope components (cross-reference to the threat model of the module that owns them).
4. Assets at risk (pre-images, BridgeCustodyKey shares, BridgeInventory records, KoreChain anchor references, WitnessCommittee governance keys, CorridorWhitelist entries).

### D.3 Threat enumeration table

For each threat:

| Threat ID | STRIDE category | Threat description | Affected asset | Likelihood | Impact | Risk rating | Defending discipline | ADR reference |
|---|---|---|---|---|---|---|---|---|
| T-NNN | S/T/R/I/D/E | (Description) | (Asset) | H/M/L | H/M/L | H/M/L | (Discipline) | (ADR or N/A) |

STRIDE categories: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege.

### D.4 Attack tree summaries

For each HIGH-risk threat in D.3, provide a two-level attack tree:

1. **Goal** — what the attacker achieves.
2. **Attack paths** — the independent paths to the goal (one or two levels).
3. **Mitigations** — the defending disciplines blocking each path.

### D.5 Residual risk register

| Threat ID | Residual risk after mitigations | Accepted by | Date |
|---|---|---|---|
| T-NNN | (description of residual) | (KN-X-DLT-BAS holder) | (date) |

Residual risks rated HIGH must be accepted by the Board of Examiners, not by the Architect alone.

### D.6 Review history

| Version | Date | Reviewer | Changes from prior version |
|---|---|---|---|
| 1.0 | (date) | (name, KoreID) | Initial version |
| (N) | (date) | (name, KoreID) | (summary of changes) |


## 23. Appendix E — Corridor Onboarding Dossier Checklist

The Architect countersigns every corridor onboarding dossier. The following checklist confirms the technical review is complete:

1. `corridor_ref` follows the canonical naming convention (`<originating>:<destination>:<asset_class>`).
2. Finality confirmation depth for both the originating and destination chains is specified and justified against published reorganisation statistics.
3. HTLC contract or script has been reviewed for the external chain(s); SHA-256 commitment is verified.
4. KoreBridge adapter for each external chain has been admitted to the registry following the Architect's interface review.
5. Fee schedule is defined; FeeRouter split ratios sum to 100%; all distribution categories are named.
6. ClaimProofWindow bounds are within [1,800 s, 604,800 s] per ADR-BAS-005.
7. PartialFillBuffer parameters (capacity ceiling, TTL, alert threshold) are documented.
8. FATF Rec 16 originator/beneficiary identification workflow is specified for the corridor jurisdiction pair.
9. KYC review cadence and expiry policy for counterparty records are defined.
10. The corridor's threat model is complete, current, and the Architect has signed off on all HIGH-risk threats.
11. Sandbox test run has been completed: at least one COMPLETED swap and one REFUNDED swap in the sandbox environment.
12. BridgeAttestation and SwapTelemetry consumers have been verified to receive events from the corridor in sandbox.
13. WitnessCommittee has reviewed and ratified the corridor governance section of the onboarding dossier (3-of-5 quorum attested).
14. The Sovereign Auditor has reviewed the compliance architecture section of the onboarding dossier.
15. The Corridor Chamber has formally ratified the corridor entry; ratification record is available and referenced in the `CorridorWhitelist` entry.
16. The Architect's countersignature (RSA-4096 LICK sovereign layer) is applied to the final dossier package.
17. The countersigned dossier package is anchored on KoreChain within 24 hours of ratification.


## 24. Appendix F — Key Doctrinal Constants Reference Card

This reference card is reproduced in the front matter of all examination papers for `KN-X-DLT-BAS`. Candidates are not required to memorise numerical constants; they are required to understand their significance and to apply them correctly in design and analysis contexts.

| Constant | Value | Source |
|---|---|---|
| HTLC hash function | SHA-256 | ADR-BAS-001 |
| BridgeCustodyKey threshold | 3-of-5 (SSS) | ADR-BAS-003 |
| SovereignIntervention quorum | 4 of 5 (WitnessCommittee) | ADR-BAS-006 |
| LICK floor algorithm | HMAC-SHA256 | KoreNet LICK Standard |
| LICK sovereign algorithm | RSA-4096 HSM | KoreNet LICK Standard |
| KoreChain anchoring cadence | 15 minutes | KoreNet Chain Standard |
| Write operation SLO | 90 seconds | KoreNet SLO Schedule |
| Batch compaction SLO | 300 seconds | KoreNet SLO Schedule |
| Priority Anchor SLO (SovereignIntervention) | 30 seconds | ADR-BAS-006 |
| Evidence retention period | 7 years | KoreNet Sovereign Evidence Standard |
| ClaimProofWindow minimum | 1,800 seconds | ADR-BAS-005 |
| ClaimProofWindow maximum | 604,800 seconds | ADR-BAS-005 |
| BridgeInventory drift alert threshold | 0.01% | KoreBridge Sentinel Config |
| BridgeAttestation gap alert | 60 seconds | KoreBridge Sentinel Config |
| PartialFillBuffer alert threshold | 80% capacity | ADR-BAS-004 |
| ClaimProofWindow alert level 1 | 75% elapsed | KoreBridge Sentinel Config |
| ClaimProofWindow alert level 2 | 90% elapsed | KoreBridge Sentinel Config |
| WitnessCommittee minimum active members | 5 | KoreNet Governance Standard |
| Corridor onboarding countersignature deadline | 24 hours post-ratification | KoreNet Chain Standard |
| Regulatory-significant incident notification | 4 hours of opening | KoreNet Incident Standard |
| SwapState machine states | PENDING / TIMELOCKED / COMPLETED / REFUNDED | KoreBridge Protocol Spec |

---

> The constants in this reference card are doctrinal. An Architect who proposes to deviate from any constant must do so through a Board-ratified ADR amendment. No operational deviation is permitted.

---
*Document class: KN-X-DLT-BAS Handbook — Appendix F | Classification: Candidate and Faculty Facing | Maintained by: Board of Examiners*

## 25. Document Control and Amendment Procedure

### 25.1 Amendment initiation

Any change to the doctrinal content of this handbook must be initiated by a `KN-X-DLT-BAS` credential holder through the formal ADR or Amendment Request process. Cosmetic corrections (typographical errors, formatting inconsistencies) may be submitted by any faculty member and are approved by the Lead Faculty without Board review. Substantive changes (doctrinal constants, module descriptions, compliance obligations, ADR entries) require Board of Examiners ratification.

### 25.2 Version numbering

Versions are numbered `<major>.<minor>`. Major versions (N.0) require Board ratification. Minor versions (N.M) require Lead Faculty approval and notification of the Board. The current version number appears in the document footer. Candidates and faculty must verify they hold the current version before any assessed activity.

### 25.3 Distribution

This handbook is distributed through the KoreNet Academy credential management system. Recipients are notified of updates by the Academy Registrar. Receipt of an update notification creates a positive obligation on the recipient to read and acknowledge the changes within 14 days.


### 25.4 Archive policy

All superseded versions of this handbook are retained in the KoreNet Academy archive for the evidence retention period of 7 years. Archived versions are available to the Board of Examiners, the Sovereign Auditor, and regulatory inspection authorities on request. Access for other parties requires Board of Examiners approval.

---
*End of document — KN-X-DLT-BAS Handbook*
