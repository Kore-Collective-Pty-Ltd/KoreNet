# KoreChain-DLT — Bridge & Atomic Swap — Engineer (KN-E-DLT-BAS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Bridge & Atomic Swap Engineer credential (`KN-E-DLT-BAS`, reference `KN-CM-DLT-BAS-E-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Engineer tier, which sits immediately below Architect in the KoreChain-DLT ladder.

The handbook covers the anchor modules — KoreBridge, KoreVault, KoreChain, KoreNation (corridor plane) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack. The syllabus is the contract; the handbook is the doctrine; the runbook is the operating manual; the mock examination, casebook, and instructor guide are the assessment instruments.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists; pull quotes render in blockquotes.

---

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

---

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Bridge & Atomic Swap corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign cross-ledger settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

> "The Bond of Honour is continuous and absolute. It does not suspend during laboratory sessions, examinations, or off-hours operations. A candidate who allows a sovereign evidence gap to persist without escalation is already in breach."

### 3.2 The Bridge & Atomic Swap track

The Bridge & Atomic Swap track provides: *Cross-ledger atomic swaps with sovereign custody binding.*

Its anchor modules are KoreBridge, KoreVault, KoreChain, and KoreNation (corridor plane). Its governing concepts include `HTLC`, `SwapProposal`, `BridgeCustodyKey`, `ClaimProofWindow`, `ReentrancyGuard`, `SovereignIntervention`, `BridgeInventory`, `SwapTelemetry`, `PartialFillBuffer`, `FeeRouter`, `BridgeAttestation`, `CorridorWhitelist`, `SwapRefundPath`, `WitnessCommittee`, and `BridgeIncidentDossier`. Its regulatory anchors are: ISO 20022 asset-tokenisation messaging; FATF Rec 16 Travel Rule (VASP-to-VASP); MiCAR — CASP requirements for crypto-asset services; MAS PS-N02 DPT and DPT-gateway rules; UK JMLSG guidance on cryptoasset onboarding.

The track is one of five KoreChain-DLT tracks. Each track has its own credential ladder: associate, practitioner, engineer, architect, sovereign-auditor. The Engineer tier requires the Practitioner credential plus 24 months combined tenure plus two signed production incident postmortems.

### 3.3 Evidence doctrine for engineers

The Engineer tier bears heightened evidence obligations relative to Practitioner. An engineer does not merely record; an engineer is responsible for the integrity, completeness, and timely anchoring of every evidence record that passes through the systems they operate or deploy.

The following constants are sovereign and non-negotiable at the Engineer tier:

1. **KoreChain anchoring cadence.** The production KoreChain anchor runs every 15 minutes. Any evidence record with `anchor_pending=true` for more than one cadence cycle must be escalated.
2. **Write-operation SLO.** A write operation on any anchor module must produce a fully anchored record within 90 seconds. After 90 seconds, `anchor_pending` remains `true` and the SLO breach is logged.
3. **Batch compaction SLO.** Batch compaction operations must complete within 300 seconds. Breaches trigger `CASE_OPEN`.
4. **Evidence retention.** All evidence artefacts are retained for a minimum of 7 years under sovereign doctrine. Artefacts touching Bond Court matters are retained indefinitely until the matter is formally closed.
5. **LICK floor.** The minimum acceptable integrity-check signature for any sovereign evidence record is HMAC-SHA256. The sovereign ceiling for custody-class operations is RSA-4096 via HSM.

### 3.4 The SwapState machine

All atomic swap operations traverse the canonical SwapState machine. Engineers must know all four states and all valid transitions. No transition may be omitted; no state may be skipped; no state may be re-entered after a terminal state is reached.

| State | Ordinal | Meaning | Terminal |
|---|---:|---|---|
| `PENDING` | 0 | Swap proposed; funding not yet confirmed | No |
| `TIMELOCKED` | 1 | HTLC timelock active; awaiting claim or expiry | No |
| `COMPLETED` | 2 | Both legs claimed; swap settled | Yes |
| `REFUNDED` | 3 | Timelock expired without claim; originator refunded | Yes |

Valid transitions:

- `PENDING` → `TIMELOCKED`: Funding confirmed on both legs; HTLC timelock begins.
- `TIMELOCKED` → `COMPLETED`: Counterparty presents valid claim proof within the `ClaimProofWindow`.
- `TIMELOCKED` → `REFUNDED`: `ClaimProofWindow` expires without a valid claim proof; `SwapRefundPath` executes.
- No other transitions are valid. A swap that reaches `COMPLETED` or `REFUNDED` is immutable.

Engineers are responsible for confirming that every produced state-transition record contains a populated `anchor_tx_id` within the write-operation SLO. A transition record with `anchor_pending=true` beyond the SLO window is a sovereignty breach.

### 3.5 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **HTLC mishandling.** Incorrect HTLC preimage handling or timelock misconfiguration produces unclaimed swaps that expire silently, leaving inventory in `TIMELOCKED` state beyond the natural expiry window. This violates the sovereign time-bound pillar.
- **BridgeCustodyKey compromise.** A custody key that is not provisioned under 3-of-5 threshold policy, or whose signatories are not independently credentialled, exposes the bridge inventory to single-point custody failure.
- **ReentrancyGuard bypass.** A re-entrant claim or refund call against an HTLC that is already in `COMPLETED` or `REFUNDED` state can, if unguarded, produce double-spend evidence records that pollute the audit trail.
- **PartialFillBuffer overflow.** A buffer that is not bounded and drained on cadence can accumulate partially-filled swap records beyond the `ClaimProofWindow`, producing irrecoverable evidence gaps.
- **ClaimProofWindow misconfiguration.** A window that is too narrow misses legitimate claims; too wide creates extended inventory lock that inflates risk.
- **SovereignIntervention misuse.** The SovereignIntervention primitive requires WitnessCommittee quorum. An operator who invokes it without quorum produces an unsigned intervention record that is rejected by the KoreChain anchor and leaves the swap stuck permanently.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.6 Regulatory posture

The track is anchored to the following sovereign standards:

1. **ISO 20022** asset-tokenisation messaging — governs structured message formatting for all cross-ledger settlement messages including `SwapProposal` envelopes.
2. **FATF Rec 16** Travel Rule (VASP-to-VASP) — governs originator and beneficiary information that must accompany every `SwapProposal` above the applicable threshold.
3. **MiCAR** — CASP requirements for crypto-asset services — governs custody arrangements, notably the `BridgeCustodyKey` threshold policy.
4. **MAS PS-N02** DPT and DPT-gateway rules — governs gateway admission controls and corridor whitelist maintenance under Singapore jurisdiction.
5. **UK JMLSG** guidance on cryptoasset onboarding — governs KYC/AML obligations for corridor counterparties and re-attestation cadences.

No operation on this corridor is exempt from the regulatory framework. Engineers are expected to name the applicable anchor for any operation without prompting during assessment.

---

## 4. Module Deep-Dives

### 4.1 KoreBridge

#### 4.1.1 Purpose and charter

`KoreBridge` is the primary execution surface of the Bridge & Atomic Swap track. Its charter is to construct, govern, and settle HTLC-based atomic swaps under sovereign time-bounds. Every swap originates in KoreBridge; every settled or refunded swap produces a KoreBridge evidence record that must be anchored on KoreChain within the write-operation SLO.

KoreBridge owns the HTLC smart-contract lifecycle: deployment, funding confirmation, claim-proof verification, and refund-path execution. It delegates custody signing to KoreVault and inventory accounting to KoreChain. It emits telemetry to KoreNation (corridor plane) for observability.

> "KoreBridge does not complete a settlement until KoreChain has confirmed the anchor. The SLO of 90 seconds is a maximum, not a target."

#### 4.1.2 Subsystems and named components

| Subsystem | Handle | Role |
|---|---|---|
| `HTLC` | `korebridge.htlc` | Hashed time-locked contract governing an atomic swap |
| `SwapProposal` | `korebridge.swapproposal` | Originator proposal describing both legs and expiry |
| `BridgeCustodyKey` | `korebridge.bridgecustodykey` | Threshold-signed custody key holding bridge inventory |
| `ClaimProofWindow` | `korebridge.claimproofwindow` | Window within which claim proofs must be presented |
| `ReentrancyGuard` | `korebridge.reentrancyguard` | Defence preventing re-entrant claim or refund attempts |
| `SovereignIntervention` | `korebridge.sovereignintervention` | Quorum-gated primitive rescuing stuck swaps |
| `BridgeInventory` | `korebridge.bridgeinventory` | Live inventory ledger per asset class and corridor |
| `PartialFillBuffer` | `korebridge.partialfillbuffer` | Transient buffer holding partially-filled swaps |
| `BridgeAuditBundle` | `korebridge.bridgeauditbundle` | Signed package of all evidence records for a single swap lifecycle |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `swap_state` | enum | SwapState ordinal: PENDING/TIMELOCKED/COMPLETED/REFUNDED | 7 years |
| `htlc_hash` | varchar(64) | SHA-256 hash of the HTLC preimage | 7 years |
| `htlc_timelock_expiry` | timestamptz | Absolute expiry of the HTLC timelock | 7 years |
| `custody_key_ref` | varchar(128) | Reference to the BridgeCustodyKey record | 7 years |
| `claim_proof_window_end` | timestamptz | End of the ClaimProofWindow | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `reentrancy_guard_state` | varchar(32) | Guard state: UNLOCKED/LOCKED/TRIGGERED | 7 years |
| `partial_fill_ref` | varchar(128) | Reference to PartialFillBuffer record if applicable | 7 years |
| `lick_signature` | varchar(512) | HMAC-SHA256 minimum; RSA-4096 HSM for custody class | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

| Verb | Path | Purpose |
|---|---|---|
| `GET` | `/v1/bridge-atomic-swap/korebridge/status` | Health and current swap inventory summary |
| `GET` | `/v1/bridge-atomic-swap/korebridge/evidence/{id}` | Retrieve a specific evidence record |
| `POST` | `/v1/bridge-atomic-swap/korebridge/proposal` | Submit a new SwapProposal |
| `POST` | `/v1/bridge-atomic-swap/korebridge/fund` | Confirm funding for a PENDING swap |
| `POST` | `/v1/bridge-atomic-swap/korebridge/claim` | Submit a claim proof for a TIMELOCKED swap |
| `POST` | `/v1/bridge-atomic-swap/korebridge/refund` | Trigger the SwapRefundPath for an expired TIMELOCKED swap |
| `POST` | `/v1/bridge-atomic-swap/korebridge/review` | Submit a review record for Board inspection |
| `POST` | `/v1/bridge-atomic-swap/korebridge/attest` | Submit a cryptographic attestation record |
| `POST` | `/v1/bridge-atomic-swap/korebridge/anchor` | Force-queue a pending anchor (SLO breach recovery) |
| `POST` | `/v1/bridge-atomic-swap/korebridge/intervene` | Invoke SovereignIntervention (WitnessCommittee quorum required) |

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the calling persona.

#### 4.1.5 HTLC: deep coverage

`HTLC` — Hashed Time-Locked Contract — is the foundational cryptographic primitive of every atomic swap on the KoreBridge corridor. Its construction proceeds as follows:

1. The originator selects a secret preimage `s` with sufficient entropy (minimum 256 bits, drawn from a CSPRNG).
2. The HTLC hash `H = SHA-256(s)` is computed. The originator commits `H` to the swap proposal without revealing `s`.
3. The HTLC timelock `T` is set as an absolute UTC timestamp: `T = now() + configured_lock_duration`. The `configured_lock_duration` for the sandbox corridor is 3600 seconds; production values are corridor-specific and ratified by the Corridor Chamber.
4. Both legs of the swap are funded against the same `H` and `T`. The counterparty's leg uses a compatible HTLC on the target ledger with the same `H` and a shorter timelock `T' < T` to ensure the originator can always refund if the counterparty claims.
5. The counterparty claims their leg by publishing `s`. Publishing `s` reveals it to the originator, who uses it to claim the originator leg before `T` expires.
6. If neither leg claims before `T` expires, the `SwapRefundPath` executes deterministically.

**Code pattern — HTLC construction (engineer reference)**

```python
import hashlib
import os
import time

def construct_htlc_params(lock_duration_seconds: int) -> dict:
    """
    Constructs HTLC parameters for a new atomic swap proposal.
    Returns a dict safe for inclusion in a SwapProposal envelope.
    Never log the preimage; log only the hash.
    """
    preimage = os.urandom(32)  # 256-bit CSPRNG preimage
    htlc_hash = hashlib.sha256(preimage).hexdigest()
    timelock_expiry = int(time.time()) + lock_duration_seconds
    return {
        "preimage": preimage.hex(),   # store securely; never transmit
        "htlc_hash": htlc_hash,       # safe to publish in SwapProposal
        "htlc_timelock_expiry_unix": timelock_expiry,
    }
```

**Engineer obligation.** The preimage must be stored in a sovereign-grade secret store (KoreVault KMS-backed HSM) and never logged to any observable telemetry stream. The hash is the public commitment and is the only HTLC field that appears in evidence records visible to the WitnessCommittee.

#### 4.1.6 ReentrancyGuard: deep coverage

The `ReentrancyGuard` is a state-machine lock that prevents a second claim or refund call from succeeding against an HTLC that has already reached a terminal SwapState (`COMPLETED` or `REFUNDED`). Without it, a crafted re-entrant call sequence could, depending on ledger execution semantics, produce a double-spend or a double-refund record.

The guard operates at three levels in the KoreBridge stack:

1. **Application-layer guard.** Before processing any claim or refund, KoreBridge checks `reentrancy_guard_state`. If the state is `LOCKED` (operation in progress) or `TRIGGERED` (terminal reached), the call is rejected with HTTP 409 and evidence ref `ERR_REENTRANCY_BLOCKED`.
2. **Database-layer guard.** A conditional UPDATE is issued: `UPDATE swaps SET reentrancy_guard_state = 'LOCKED' WHERE korebridge_id = $1 AND reentrancy_guard_state = 'UNLOCKED'`. If zero rows are updated, the call is rejected.
3. **KoreChain-layer guard.** The anchor record for every terminal state transition carries a `reentrancy_guard_fingerprint` field. Any subsequent attempt to anchor a second terminal transition for the same `korebridge_id` is rejected by the chain validator.

**Code pattern — application-layer guard check**

```python
def acquire_reentrancy_lock(db, swap_id: str) -> bool:
    """
    Attempts to acquire the ReentrancyGuard lock for the given swap.
    Returns True if acquired; False if already locked or triggered (re-entrant call).
    Must be called inside a database transaction.
    """
    rows_updated = db.execute(
        """
        UPDATE korebridge_swaps
        SET reentrancy_guard_state = 'LOCKED'
        WHERE korebridge_id = %s
          AND reentrancy_guard_state = 'UNLOCKED'
          AND swap_state NOT IN ('COMPLETED', 'REFUNDED')
        """,
        (swap_id,)
    ).rowcount
    return rows_updated == 1
```

**Common anti-pattern.** Candidates sometimes place the guard check outside the database transaction boundary, creating a TOCTOU window. The guard check and the state-mutating operation must execute within the same serialisable transaction.

#### 4.1.7 PartialFillBuffer: deep coverage

The `PartialFillBuffer` addresses the scenario where a `SwapProposal` nominates a quantity that the corridor's available liquidity can only partially satisfy at the moment of funding. Rather than rejecting the proposal outright, KoreBridge stages the partial fill in the buffer, allowing additional liquidity to arrive before the `ClaimProofWindow` closes.

The buffer is transient: it is bounded by the `ClaimProofWindow` end timestamp of the originating swap. If the buffer has not been fully satisfied by `claim_proof_window_end`, the partial fill is voided and the funded portion is returned to the originator via the `SwapRefundPath`.

**Buffer lifecycle:**

| Stage | Trigger | Buffer state |
|---|---|---|
| Staging | Partial funding confirmed | `BUFFERING` |
| Accumulating | Additional liquidity arrives | `BUFFERING` |
| Promoting | Full amount satisfied; both legs funded | `PROMOTING` → swap transitions to `TIMELOCKED` |
| Voiding | `claim_proof_window_end` reached without full fill | `VOIDED` → SwapRefundPath executes |

**Error-handling obligation for engineers.** A voided partial fill must produce a `BridgeAuditBundle` containing: the original `SwapProposal`, every partial-fill event record, the void trigger timestamp, and the refund confirmation record. All records are anchored on KoreChain and retained for 7 years.

#### 4.1.8 BridgeAuditBundle: deep coverage

The `BridgeAuditBundle` is the canonical evidence package for a completed swap lifecycle. It is generated at terminal state (`COMPLETED` or `REFUNDED`) and contains, at minimum:

1. The original `SwapProposal` record with its LICK signature.
2. The HTLC construction parameters (hash only; preimage excluded).
3. Every intermediate state-transition record with timestamps and `anchor_tx_id` references.
4. The final state record (`COMPLETED` or `REFUNDED`) with its `anchor_tx_id`.
5. The `BridgeCustodyKey` reference used for the corridor leg.
6. The `WitnessCommittee` attestation, if a `SovereignIntervention` was invoked.
7. The `FeeRouter` settlement record showing fee distribution.
8. A bundle-level LICK signature covering the Merkle root of all component records.

The bundle is immutable once issued. Any subsequent amendment requires a new bundle with a corrective supplement record, both anchored on KoreChain.

---

### 4.2 KoreVault

#### 4.2.1 Purpose and charter

`KoreVault` is the sovereign custody and key-management surface of the Bridge & Atomic Swap track. Its charter is to provision, operate, and audit the `BridgeCustodyKey` under 3-of-5 threshold cryptography, to sign `SwapProposal` envelopes on behalf of authorised personas, and to execute the `SovereignIntervention` primitive when a WitnessCommittee quorum authorises recovery of a stuck swap.

KoreVault does not execute swap logic; it provides the cryptographic authority under which swap logic executes. Every claim proof verification, every refund path execution, and every SovereignIntervention ultimately requires a custody signature from KoreVault.

> "A custody key that is not threshold-signed is not a BridgeCustodyKey. It is an unratified key and must not be used on the production corridor under any circumstances."

#### 4.2.2 BridgeCustodyKey: deep coverage

The `BridgeCustodyKey` is a threshold-signed key held in KoreVault's HSM fabric. The threshold policy is 3-of-5: any three of five independent keyholders must co-sign any custody operation. The five keyholders are drawn from a ratified roster maintained by the Corridor Chamber and updated annually.

**Provisioning sequence (engineer reference):**

1. The Corridor Chamber issues a custody key provisioning order signed by the Chamber Quorum.
2. Each of the five nominated keyholders generates their key share in an isolated HSM partition. No keyholder ever sees another keyholder's share.
3. Each share is attested: the HSM partition produces a share attestation certificate signed by the HSM root CA.
4. KoreVault aggregates the five share attestation certificates into a `BridgeCustodyKeyManifest` record.
5. The manifest is signed by the Lead Custodian under their personal LICK key at the RSA-4096 HSM ceiling.
6. The manifest is anchored on KoreChain. The resulting `anchor_tx_id` is the permanent reference for the key's provisioning event.
7. The key is active only after the KoreChain anchor confirms.

**Engineer obligation.** An engineer who participates in a key provisioning event must retain their personal attestation record and must not disclose share values, HSM partition identifiers, or attestation certificate private keys to any party, including faculty.

#### 4.2.3 Subsystems and named components

| Subsystem | Handle | Role |
|---|---|---|
| `SwapProposal` | `korevault.swapproposal` | Originator proposal describing both legs and expiry |
| `BridgeCustodyKey` | `korevault.bridgecustodykey` | Threshold-signed custody key holding bridge inventory |
| `ClaimProofWindow` | `korevault.claimproofwindow` | Window within which claim proofs must be presented |
| `SovereignIntervention` | `korevault.sovereignintervention` | Quorum-gated primitive rescuing stuck swaps |
| `BridgeInventory` | `korevault.bridgeinventory` | Live inventory ledger per asset class and corridor |
| `SwapTelemetry` | `korevault.swaptelemetry` | Telemetry stream exposing bridge health metrics |
| `WitnessCommittee` | `korevault.witnesscommittee` | Committee validating bridge swap evidence |
| `FeeRouter` | `korevault.feerouter` | Splits fees across Kore Nation, corridor, and operator accounts |
| `BridgeAttestation` | `korevault.bridgeattestation` | Periodic cryptographic attestation of bridge state |

#### 4.2.4 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korevault_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `custody_key_manifest_ref` | varchar(256) | Reference to BridgeCustodyKeyManifest | 7 years |
| `threshold_policy` | varchar(32) | Threshold policy (e.g. `3-of-5`) | 7 years |
| `signatories_active` | smallint | Count of currently active signatories | 7 years |
| `swap_state` | enum | SwapState at point of vault operation | 7 years |
| `intervention_ref` | varchar(256) | SovereignIntervention record ref if applicable | 7 years |
| `witness_quorum_ref` | varchar(256) | WitnessCommittee quorum attestation ref | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `lick_signature` | varchar(512) | HMAC-SHA256 minimum; RSA-4096 HSM for custody class | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.5 Sovereign API surfaces

| Verb | Path | Purpose |
|---|---|---|
| `GET` | `/v1/bridge-atomic-swap/korevault/status` | KoreVault health and custody key status |
| `GET` | `/v1/bridge-atomic-swap/korevault/evidence/{id}` | Retrieve a specific vault evidence record |
| `POST` | `/v1/bridge-atomic-swap/korevault/propose` | Sign and submit a SwapProposal |
| `POST` | `/v1/bridge-atomic-swap/korevault/custody-sign` | Request a threshold custody signature |
| `POST` | `/v1/bridge-atomic-swap/korevault/attest` | Submit a BridgeAttestation record |
| `POST` | `/v1/bridge-atomic-swap/korevault/intervene` | Invoke SovereignIntervention (quorum required) |
| `POST` | `/v1/bridge-atomic-swap/korevault/witness` | Submit WitnessCommittee attestation |
| `POST` | `/v1/bridge-atomic-swap/korevault/anchor` | Force-queue a pending anchor (SLO breach recovery) |

#### 4.2.6 SovereignIntervention: deep coverage

The `SovereignIntervention` primitive is the last-resort recovery mechanism for a swap that is stuck — typically a swap in `TIMELOCKED` state where neither the claim path nor the refund path is executing due to a system fault, a custody key unavailability, or a network partition.

Invocation requires a WitnessCommittee quorum: a minimum of three of the five WitnessCommittee members must co-sign the intervention order. The intervention order must include:

1. The `korebridge_id` of the stuck swap.
2. The current `swap_state` and the target `swap_state` (typically `REFUNDED`).
3. A narrative signed by the Lead Custodian explaining why the normal refund path did not execute.
4. A timestamp confirming the `htlc_timelock_expiry` has passed.
5. A `BridgeIncidentDossier` reference documenting the fault.

**Code pattern — SovereignIntervention invocation**

```python
def invoke_sovereign_intervention(
    vault_client,
    swap_id: str,
    target_state: str,
    incident_dossier_ref: str,
    quorum_signatures: list,  # list of 3+ WitnessCommittee member signatures
) -> dict:
    """
    Invokes SovereignIntervention on a stuck swap.
    Requires WitnessCommittee quorum (minimum 3 of 5 signatures).
    Returns the intervention record with anchor_tx_id once anchored.
    """
    if len(quorum_signatures) < 3:
        raise ValueError("WitnessCommittee quorum requires minimum 3 of 5 signatures.")
    payload = {
        "swap_id": swap_id,
        "target_state": target_state,
        "incident_dossier_ref": incident_dossier_ref,
        "quorum_signatures": quorum_signatures,
    }
    return vault_client.post("/v1/bridge-atomic-swap/korevault/intervene", json=payload)
```

**WitnessCommittee quorum mechanics.** Each WitnessCommittee member signs the intervention order independently using their personal RSA-4096 HSM-backed key. The signatures are aggregated before submission. KoreVault verifies each signature against the ratified WitnessCommittee roster and rejects any intervention order that does not meet the 3-of-5 threshold.

#### 4.2.7 FeeRouter: deep coverage

The `FeeRouter` distributes settlement fees generated by each completed atomic swap across three destination accounts: the Kore Nation sovereign treasury, the corridor operator account, and the participant operator account. The split percentages are defined per-corridor in the `CorridorWhitelist` configuration and are immutable for the duration of a corridor's ratification period.

**Fee distribution model:**

| Destination | Typical share | Notes |
|---|---|---|
| Kore Nation sovereign treasury | 40% | Fixed; defined by sovereign charter |
| Corridor operator | 40% | Defined per corridor in CorridorWhitelist |
| Participant operator | 20% | Defined per corridor in CorridorWhitelist |

The `FeeRouter` record is produced atomically with the `COMPLETED` state transition. A `COMPLETED` record without a corresponding `FeeRouter` record is a sovereignty breach that triggers `CASE_ELEVATED`.

---

### 4.3 KoreChain

#### 4.3.1 Purpose and charter

`KoreChain` is the sovereign immutable ledger underlying the Bridge & Atomic Swap track. Its charter is to anchor all evidence records produced by KoreBridge and KoreVault, to maintain the `BridgeInventory` per asset class and corridor, and to provide the replay-safe event log consumed by observability, audit, and compliance tooling.

KoreChain does not execute swap logic. It is the ground truth for the state of every swap, every custody key, and every intervention that has ever occurred on the corridor. Its anchoring cadence is every 15 minutes, and every anchored record is immutable.

#### 4.3.2 Subsystems and named components

| Subsystem | Handle | Role |
|---|---|---|
| `BridgeCustodyKey` | `korechain.bridgecustodykey` | Threshold-signed custody key holding bridge inventory |
| `ClaimProofWindow` | `korechain.claimproofwindow` | Window within which claim proofs must be presented |
| `ReentrancyGuard` | `korechain.reentrancyguard` | Defence preventing re-entrant claim or refund attempts |
| `BridgeInventory` | `korechain.bridgeinventory` | Live inventory ledger per asset class and corridor |
| `SwapTelemetry` | `korechain.swaptelemetry` | Telemetry stream exposing bridge health metrics |
| `PartialFillBuffer` | `korechain.partialfillbuffer` | Transient buffer holding partially-filled swaps |
| `SwapRefundPath` | `korechain.swaprefundpath` | Deterministic refund path if the counterparty fails |
| `WitnessCommittee` | `korechain.witnesscommittee` | Committee validating bridge swap evidence |
| `BridgeIncidentDossier` | `korechain.bridgeincidentdossier` | Canonical dossier for bridge incidents and resolutions |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier of the anchor record | 7 years |
| `source_record_id` | varchar(256) | UUID of the KoreBridge or KoreVault record being anchored | 7 years |
| `source_module` | varchar(64) | `korebridge` or `korevault` | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `block_height` | bigint | KoreChain block height at anchor | 7 years |
| `merkle_root` | varchar(128) | Merkle root of the anchored batch | 7 years |
| `record_hash` | varchar(128) | SHA-256 hash of the source record | 7 years |
| `inventory_delta` | jsonb | Inventory change associated with this anchor | 7 years |
| `swap_state` | enum | SwapState at point of anchoring | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain transaction ID | 7 years |
| `anchor_confirmed_at` | timestamptz | Timestamp of chain confirmation | 7 years |
| `recorded_at` | timestamptz | Timestamp of local capture | 7 years |

#### 4.3.4 Sovereign API surfaces

| Verb | Path | Purpose |
|---|---|---|
| `GET` | `/v1/bridge-atomic-swap/korechain/status` | KoreChain reader health and last anchor timestamp |
| `GET` | `/v1/bridge-atomic-swap/korechain/evidence/{id}` | Retrieve an anchor record by ID |
| `GET` | `/v1/bridge-atomic-swap/korechain/inventory` | Query current BridgeInventory per corridor |
| `GET` | `/v1/bridge-atomic-swap/korechain/inventory/drift` | Check inventory drift against expected state |
| `POST` | `/v1/bridge-atomic-swap/korechain/review` | Submit an audit review record |
| `POST` | `/v1/bridge-atomic-swap/korechain/attest` | Submit a BridgeAttestation record |
| `POST` | `/v1/bridge-atomic-swap/korechain/anchor` | Submit a record for anchoring |

#### 4.3.5 BridgeInventory: deep coverage

The `BridgeInventory` is the authoritative real-time ledger of assets held under custody by the bridge for each (asset class, corridor) pair. It is updated atomically with every state transition that changes the value of bridge-held inventory:

- `PENDING` → `TIMELOCKED`: inventory increases by the funded amount.
- `TIMELOCKED` → `COMPLETED`: inventory decreases by the settled amount; fee is routed.
- `TIMELOCKED` → `REFUNDED`: inventory decreases by the refunded amount.
- `PartialFillBuffer VOIDED`: inventory decreases by the partially-funded amount.

**Drift detection.** KoreChain runs a drift reconciliation job on every 15-minute anchoring cadence. The expected inventory is computed from the sum of all open `TIMELOCKED` swaps; the actual inventory is read from the custody wallet. A discrepancy above the configured tolerance triggers `SwapTelemetry` drift alert, `CASE_OPEN`, and an immediate notification to the Lead Custodian.

#### 4.3.6 SwapRefundPath: deep coverage

The `SwapRefundPath` is the deterministic recovery procedure that executes when a swap in `TIMELOCKED` state reaches its `htlc_timelock_expiry` without receiving a valid claim proof. The path is:

1. KoreBridge detects expiry via a scheduled watcher process that polls `htlc_timelock_expiry` fields every 30 seconds.
2. KoreBridge calls KoreVault to release the custody signature for the refund transaction.
3. KoreVault verifies: (a) the swap is in `TIMELOCKED` state; (b) `htlc_timelock_expiry` has passed; (c) no valid claim proof exists.
4. KoreVault issues a threshold custody signature (3-of-5) authorising the refund.
5. KoreBridge executes the refund transaction on the originating ledger.
6. The swap transitions to `REFUNDED` state. All records are anchored on KoreChain.
7. The `BridgeInventory` is updated.
8. A `BridgeAuditBundle` is produced for the swap lifecycle.

**Engineer obligation.** The watcher process is a critical infrastructure component. Engineers must ensure it is deployed with high-availability configuration, monitored via `SwapTelemetry`, and covered by the CI/CD pipeline's integration test suite with a simulated expiry test case.

---

### 4.4 KoreNation (corridor plane)

#### 4.4.1 Purpose and charter

`KoreNation (corridor plane)` is the corridor governance and observability plane of the Bridge & Atomic Swap track. Its charter is to maintain the `CorridorWhitelist`, gate corridor admissions, consume `SwapTelemetry` from KoreChain, and surface bridge health metrics to operators and regulators.

The corridor plane does not execute swap logic or hold custody. It is the governance shell around the technical corridor: it decides which counterparties may operate on which corridors, which asset classes are permitted, and what fee splits apply. Its decisions are encoded in the `CorridorWhitelist` and propagated to KoreBridge and KoreVault on ratification.

#### 4.4.2 Subsystems and named components

| Subsystem | Handle | Role |
|---|---|---|
| `ClaimProofWindow` | `korenation_cor.claimproofwindow` | Window within which claim proofs must be presented |
| `ReentrancyGuard` | `korenation_cor.reentrancyguard` | Defence preventing re-entrant claim or refund attempts |
| `BridgeInventory` | `korenation_cor.bridgeinventory` | Live inventory ledger per asset class and corridor |
| `SwapTelemetry` | `korenation_cor.swaptelemetry` | Telemetry stream exposing bridge health metrics |
| `PartialFillBuffer` | `korenation_cor.partialfillbuffer` | Transient buffer holding partially-filled swaps |
| `FeeRouter` | `korenation_cor.feerouter` | Splits fees across Kore Nation, corridor, and operator accounts |
| `CorridorWhitelist` | `korenation_cor.corridorwhitelist` | Whitelist of permitted bridge corridors per counterparty |
| `BridgeIncidentDossier` | `korenation_cor.bridgeincidentdossier` | Canonical dossier for bridge incidents and resolutions |
| `HTLC` | `korenation_cor.htlc` | Hashed time-locked contract governing an atomic swap |
| `SwapProposal` | `korenation_cor.swapproposal` | Originator proposal describing both legs and expiry |

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenation_cor_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `corridor_status` | varchar(32) | `ACTIVE`, `SUSPENDED`, `DECOMMISSIONED` | 7 years |
| `asset_classes_permitted` | jsonb | Array of permitted asset class identifiers | 7 years |
| `fee_split_config` | jsonb | FeeRouter split percentages per corridor | 7 years |
| `whitelist_version` | integer | CorridorWhitelist version at point of record | 7 years |
| `telemetry_alert_ref` | varchar(256) | Reference to SwapTelemetry alert if present | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.4.4 Sovereign API surfaces

| Verb | Path | Purpose |
|---|---|---|
| `GET` | `/v1/bridge-atomic-swap/korenation_corridor_plane/status` | Corridor plane health |
| `GET` | `/v1/bridge-atomic-swap/korenation_corridor_plane/evidence/{id}` | Retrieve a corridor evidence record |
| `GET` | `/v1/bridge-atomic-swap/korenation_corridor_plane/corridors` | List active corridors in the whitelist |
| `GET` | `/v1/bridge-atomic-swap/korenation_corridor_plane/telemetry` | Live SwapTelemetry metrics stream |
| `POST` | `/v1/bridge-atomic-swap/korenation_corridor_plane/review` | Submit a corridor governance review |
| `POST` | `/v1/bridge-atomic-swap/korenation_corridor_plane/attest` | Submit a BridgeAttestation record |
| `POST` | `/v1/bridge-atomic-swap/korenation_corridor_plane/anchor` | Force-queue a pending anchor |
| `POST` | `/v1/bridge-atomic-swap/korenation_corridor_plane/whitelist` | Submit a CorridorWhitelist amendment |

#### 4.4.5 CorridorWhitelist: deep coverage

The `CorridorWhitelist` is the governance register that controls which (counterparty, corridor, asset class) triples are permitted to operate on the Bridge & Atomic Swap track. It is the primary admission-control instrument of the corridor plane.

**Whitelist record structure:**

| Field | Type | Meaning |
|---|---|---|
| `whitelist_id` | UUIDv4 | Whitelist entry identifier |
| `counterparty_ref` | varchar(128) | KoreID handle of the permitted counterparty |
| `corridor_ref` | varchar(64) | Permitted corridor |
| `asset_classes` | jsonb | Array of permitted asset class identifiers |
| `max_single_swap_value` | decimal(28,8) | Maximum value per single swap (asset class units) |
| `daily_volume_limit` | decimal(28,8) | Maximum aggregate daily volume |
| `fee_split_ref` | varchar(64) | FeeRouter configuration reference |
| `ratified_by` | varchar(128) | Corridor Chamber persona that ratified this entry |
| `ratified_at` | timestamptz | Ratification timestamp |
| `expiry_at` | timestamptz | Whitelist entry expiry (annual renewal required) |
| `anchor_tx_id` | varchar(128) | KoreChain anchor of the ratification |

**Engineer obligation under MAS PS-N02.** Engineers who manage corridor admissions must verify that every counterparty in the whitelist has completed KYC/AML onboarding under the applicable gateway rules. An entry without a valid KYC record must not be ratified. The ratification record must reference the KYC dossier anchor.

#### 4.4.6 SwapTelemetry: deep coverage

The `SwapTelemetry` stream is the continuous health signal emitted by KoreChain and consumed by the corridor plane. It surfaces:

- Current `BridgeInventory` per (asset class, corridor).
- SwapState distribution: count of swaps in each state per corridor.
- Anchor latency: average and P99 time from record creation to `anchor_confirmed_at`.
- `PartialFillBuffer` occupancy per corridor.
- Drift alerts: inventory discrepancies above tolerance.
- `ReentrancyGuard` trigger counts (should be zero in normal operations).
- `SovereignIntervention` invocation count (should be zero in normal operations).

Telemetry is emitted every 60 seconds. An absence of telemetry for more than 180 seconds triggers a `CASE_OPEN` on the corridor operator persona.

---

## 5. Implementation Patterns

### 5.1 HTLC contract deployment sequence

The following sequence describes the production-faithful steps for deploying an HTLC-based atomic swap from initial proposal to terminal state. Engineers must be able to execute and verify each step independently.

**Step 1: Proposal construction and signing**

```python
from korenet_sdk.bridge import SwapProposalBuilder
from korenet_sdk.lick import LickSigner

def build_and_sign_proposal(
    originator_persona: str,
    counterparty_persona: str,
    corridor_ref: str,
    originator_asset: str,
    originator_amount: str,
    counterparty_asset: str,
    counterparty_amount: str,
    lock_duration_seconds: int,
    lick_key_handle: str,
) -> dict:
    htlc_params = construct_htlc_params(lock_duration_seconds)
    proposal = SwapProposalBuilder()\
        .originator(originator_persona)\
        .counterparty(counterparty_persona)\
        .corridor(corridor_ref)\
        .originator_leg(originator_asset, originator_amount)\
        .counterparty_leg(counterparty_asset, counterparty_amount)\
        .htlc_hash(htlc_params["htlc_hash"])\
        .htlc_timelock_expiry(htlc_params["htlc_timelock_expiry_unix"])\
        .build()
    signer = LickSigner(key_handle=lick_key_handle)
    signed_proposal = signer.sign(proposal)
    # Store preimage securely; it must never appear in the proposal envelope.
    store_preimage_securely(htlc_params["preimage"], proposal["proposal_id"])
    return signed_proposal
```

**Step 2: Proposal submission and acknowledgement**

```bash
korecli bridge-atomic-swap proposal \
  --corridor "$CORRIDOR_REF" \
  --payload ./proposal_signed.json \
  --persona "$CANDIDATE_PERSONA" \
  --out ./evidence/proposal/result.json
```

The gateway returns HTTP 202 with a `proposal_id` and `anchor_pending=true`. The engineer confirms the anchor within 90 seconds by polling:

```bash
korecli bridge-atomic-swap evidence \
  --corridor "$CORRIDOR_REF" \
  --id "$PROPOSAL_ID" \
  --poll-anchor \
  --timeout 90 \
  --out ./evidence/proposal/anchor.json
```

**Step 3: Funding confirmation**

Both legs must be funded before the HTLC timelock begins. Funding confirmation is submitted to KoreBridge:

```bash
korecli bridge-atomic-swap fund \
  --corridor "$CORRIDOR_REF" \
  --swap-id "$SWAP_ID" \
  --leg originator \
  --persona "$CANDIDATE_PERSONA" \
  --out ./evidence/fund/originator.json
```

On both legs confirmed, the swap transitions `PENDING` → `TIMELOCKED`. The `htlc_timelock_expiry` is now active.

**Step 4: Claim proof presentation**

The counterparty presents the claim proof within the `ClaimProofWindow`:

```bash
korecli bridge-atomic-swap claim \
  --corridor "$CORRIDOR_REF" \
  --swap-id "$SWAP_ID" \
  --preimage "$HTLC_PREIMAGE_HEX" \
  --persona "$COUNTERPARTY_PERSONA" \
  --out ./evidence/claim/result.json
```

KoreBridge verifies: `SHA-256(preimage) == htlc_hash`. On success, the swap transitions `TIMELOCKED` → `COMPLETED`.

**Step 5: BridgeAuditBundle production**

On `COMPLETED` or `REFUNDED`, the engineer triggers bundle production:

```bash
korecli bridge-atomic-swap bundle \
  --corridor "$CORRIDOR_REF" \
  --swap-id "$SWAP_ID" \
  --persona "$CANDIDATE_PERSONA" \
  --out ./evidence/bundle/audit_bundle.json
```

The bundle is anchored on KoreChain. The `anchor_tx_id` of the bundle is the permanent evidence reference.

### 5.2 Custody key provisioning steps

The BridgeCustodyKey provisioning procedure is a controlled, audited ceremony. Engineers do not execute it unilaterally; they execute their designated step within the ceremony.

1. Receive provisioning order from the Corridor Chamber. Verify the Chamber Quorum signature.
2. Confirm your HSM partition is in a known-good state. Run attestation check:
   ```bash
   korevault hsm attest --partition "$HSM_PARTITION_ID" --out ./hsm_attest.json
   ```
3. Generate key share in isolated HSM partition:
   ```bash
   korevault custody-key generate-share \
     --partition "$HSM_PARTITION_ID" \
     --provisioning-order-ref "$ORDER_REF" \
     --out ./share_attest.json
   ```
4. Submit share attestation to KoreVault aggregator. Do not retain a copy of the share outside the HSM.
5. After all five shares are submitted, confirm manifest construction:
   ```bash
   korevault custody-key manifest-status \
     --provisioning-order-ref "$ORDER_REF"
   ```
6. After the Lead Custodian signs the manifest, confirm KoreChain anchoring within 90 seconds.
7. Record the `anchor_tx_id` as the permanent provisioning reference in the ceremony log.

### 5.3 Event-driven patterns and replay-safe handling

KoreBridge emits domain events for every state transition. Engineers who build downstream consumers (observability connectors, reconciliation services, reporting adapters) must apply replay-safe handling to every consumer.

**Replay safety requirements:**

1. Every event carries a unique `event_id` (UUIDv4) and a monotonically increasing `sequence_number` per corridor.
2. The consumer must maintain a deduplication ledger keyed on `event_id`. An event with a known `event_id` is silently acknowledged and not reprocessed.
3. The consumer must tolerate out-of-order delivery. The canonical state of a swap is determined by KoreChain, not by the event stream order.
4. The consumer must not perform state-mutating actions based on event data alone; it must confirm against the KoreChain anchor record before acting.

**Code pattern — replay-safe event consumer**

```python
class ReplaySafeSwapConsumer:
    def __init__(self, dedup_store, korechain_client):
        self.dedup_store = dedup_store
        self.korechain_client = korechain_client

    def handle_event(self, event: dict) -> None:
        event_id = event["event_id"]
        if self.dedup_store.exists(event_id):
            # Already processed; acknowledge without action.
            return
        # Confirm against KoreChain anchor before mutating local state.
        anchor = self.korechain_client.get_anchor(event["anchor_tx_id"])
        if anchor is None or anchor.get("anchor_pending"):
            # Anchor not yet confirmed; re-queue for retry after cadence.
            self.requeue(event)
            return
        # Process confirmed event.
        self._process(event, anchor)
        # Record deduplication entry after successful processing.
        self.dedup_store.record(event_id)

    def _process(self, event: dict, anchor: dict) -> None:
        # Implementation specific to downstream consumer.
        pass
```

### 5.4 Circuit-breaker pattern for bridge connectors

Bridge connectors that call external ledger adapters must implement a circuit-breaker to prevent cascading failures when the remote ledger is unavailable or responding anomalously.

**Circuit-breaker states:**

| State | Meaning | Trigger to next state |
|---|---|---|
| `CLOSED` | Normal operation; calls pass through | Failure rate exceeds threshold → `OPEN` |
| `OPEN` | All calls fail immediately; connector isolated | After `reset_timeout` → `HALF_OPEN` |
| `HALF_OPEN` | Single probe call allowed | Probe succeeds → `CLOSED`; probe fails → `OPEN` |

**Code pattern — circuit-breaker connector**

```python
class BridgeConnectorCircuitBreaker:
    def __init__(self, failure_threshold=5, reset_timeout_seconds=60):
        self.state = "CLOSED"
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout_seconds
        self.last_failure_time = None

    def call(self, fn, *args, **kwargs):
        if self.state == "OPEN":
            if self._reset_timeout_elapsed():
                self.state = "HALF_OPEN"
            else:
                raise CircuitOpenError("Circuit breaker OPEN; calls rejected.")
        try:
            result = fn(*args, **kwargs)
            self._on_success()
            return result
        except Exception as exc:
            self._on_failure()
            raise

    def _on_success(self):
        self.failure_count = 0
        self.state = "CLOSED"

    def _on_failure(self):
        import time
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"

    def _reset_timeout_elapsed(self):
        import time
        return (time.time() - self.last_failure_time) >= self.reset_timeout
```

When the circuit breaker is `OPEN`, all pending swaps that require the isolated connector must be escalated to the `PartialFillBuffer` or, if beyond the `ClaimProofWindow`, must trigger the `SwapRefundPath`.

### 5.5 CI/CD pipeline considerations for sovereign systems

Engineers who maintain the CI/CD pipeline for Bridge & Atomic Swap components must observe the following sovereign requirements:

1. **Secret management.** No sovereign secret (LICK keys, HSM partition identifiers, custody key shares) may appear in pipeline configuration, environment variables visible to shared runners, or build artefacts. All secrets are injected at runtime via KoreVault KMS.
2. **Integration test suites.** Every pipeline must include: (a) a simulated HTLC lifecycle test covering all four SwapState transitions; (b) a simulated HTLC expiry test confirming the SwapRefundPath executes; (c) a ReentrancyGuard negative test confirming re-entrant calls are rejected; (d) a PartialFillBuffer void test.
3. **Anchor SLO check.** A post-deployment smoke test must confirm that write operations anchor within 90 seconds on the staging corridor.
4. **Rollback gate.** No deployment is promoted to production without a passing integration test suite on the staging corridor. Rollback is automatic if the post-deployment smoke test fails.
5. **Evidence artefacts.** Each pipeline run produces a signed build attestation record that is anchored on the staging KoreChain. The `anchor_tx_id` is the build provenance reference.

---

## 6. Compliance and Regulatory Section

### 6.1 ISO 20022 obligations for engineers

ISO 20022 asset-tokenisation messaging governs the structured format of `SwapProposal` envelopes and settlement confirmation messages. Engineers must ensure:

1. Every `SwapProposal` envelope conforms to the ISO 20022 message schema for asset tokenisation. Non-conforming envelopes are rejected at the gateway with error code `ISO_FORMAT_VIOLATION`.
2. Settlement confirmation messages produced on `COMPLETED` transitions are formatted as ISO 20022 `sese.023` or equivalent. The message reference is included in the `BridgeAuditBundle`.
3. Message schemas are version-pinned in the production configuration. Schema version upgrades require a Corridor Chamber ratification before deployment.

### 6.2 FATF Rec 16 (Travel Rule) obligations for engineers

FATF Rec 16 Travel Rule (VASP-to-VASP) requires that originator and beneficiary information accompanies every virtual asset transfer above the applicable threshold (USD 1,000 / EUR 1,000 equivalent or as specified per jurisdiction).

Engineer obligations:

1. The `SwapProposal` envelope must include the VASP Travel Rule data block for any swap above the threshold. The block is validated at gateway admission; missing or incomplete blocks trigger rejection with `TRAVEL_RULE_MISSING`.
2. The Travel Rule data block is stored in the `evidence_ref` field and retained for 7 years.
3. Where a counterparty VASP is not Travel Rule-capable, the swap is suspended pending manual compliance review. Engineers must not bypass this gate.

### 6.3 MiCAR obligations for engineers

MiCAR — CASP requirements for crypto-asset services — governs the custody arrangements for the `BridgeCustodyKey`. Engineer obligations:

1. The `BridgeCustodyKey` must at all times be provisioned under a 3-of-5 threshold policy. Any reduction in active signatories below 3 must be escalated immediately.
2. Annual custody arrangements audit: engineers submit evidence of the current key manifest and signatory roster to the Board of Examiners.
3. MiCAR mandates segregation of client assets. Engineers must confirm that the `BridgeInventory` ledger distinguishes sovereign inventory from client-facing corridor inventory at the account level.

### 6.4 MAS PS-N02 obligations for engineers

MAS PS-N02 DPT and DPT-gateway rules govern corridor admission controls under Singapore jurisdiction. Engineer obligations:

1. Every counterparty in the `CorridorWhitelist` for Singapore-regulated corridors must hold a valid MAS DPT licence or exemption. Engineers validate the licence reference at corridor onboarding.
2. Gateway logs for Singapore-corridor operations must be submitted to MAS in the prescribed format within 30 days of each quarter end. Engineers ensure the log export pipeline is operational and tested.
3. Suspicious transaction reporting obligations apply. Engineers who observe anomalous `SwapTelemetry` metrics on Singapore corridors must escalate to the Compliance Officer immediately.

### 6.5 UK JMLSG obligations for engineers

UK JMLSG guidance on cryptoasset onboarding governs KYC/AML obligations for corridor counterparties. Engineer obligations:

1. KYC records for all `CorridorWhitelist` counterparties must be current. An expired KYC record triggers automatic whitelist suspension.
2. Re-attestation of operator credentials occurs annually under the KoreChain-DLT re-attestation cadence. Engineers ensure re-attestation events are scheduled and evidenced.
3. Suspicious activity report triggers: engineers must understand the criteria and must not impede the reporting pipeline.

---

## 7. Engineer Role Obligations

The Engineer tier carries the following standing obligations beyond those of the Practitioner:

1. **Evidence ownership.** The engineer is personally responsible for the completeness and timeliness of every evidence record that passes through systems under their operation or deployment. "The system produced no record" is not a valid defence; the engineer is expected to detect and escalate anchor failures proactively.
2. **Custody ceremony participation.** When designated as a keyholder for a `BridgeCustodyKey` provisioning or rotation ceremony, the engineer executes their designated step with full doctrinal discipline and retains their ceremony log.
3. **Integration test authorship.** Engineers are expected to author and maintain the integration test suite for their components. A test suite that does not cover all SwapState transitions, the ReentrancyGuard, and the SwapRefundPath is considered incomplete.
4. **Incident dossier authorship.** When a production incident implicates systems under the engineer's ownership, the engineer authors the `BridgeIncidentDossier`. The dossier is submitted within 24 hours of incident detection; a preliminary dossier is submitted within 4 hours.
5. **Re-attestation discipline.** Engineers must complete the annual re-attestation cycle. A gap in re-attestation is a Bond of Honour matter, not merely an administrative deficiency.
6. **Regulatory anchor familiarity.** Engineers must be able to name the applicable regulatory anchor for any operation without reference to notes or colleagues. Failure to do so in a viva is a fail signal.
7. **Bond of Honour.** The Bond of Honour is continuous and absolute. It applies in the laboratory, in examination, and in production. It is not suspended by operational pressure, time constraints, or management instruction.

---

## 8. Failure-Mode-to-Defending-Discipline Matrix

| Failure Mode | Consequence if Not Defended | Defending Discipline | Named Subsystem | Regulatory Anchor |
|---|---|---|---|---|
| HTLC preimage exposed in logs | Preimage theft; swap double-spend | Secure secret storage; log scrubbing | `KoreBridge` | MiCAR |
| HTLC timelock misconfigured | Inventory locked beyond corridor tolerance | HTLC construction review | `KoreBridge` | ISO 20022 |
| BridgeCustodyKey below threshold | Single-point custody failure; inventory at risk | Threshold monitoring; key rotation | `KoreVault` | MiCAR |
| ReentrancyGuard disabled | Double-spend or double-refund evidence record | Application + DB + chain guard stacking | `KoreBridge` | FATF Rec 16 |
| PartialFillBuffer uncapped | Irrecoverable evidence gap past ClaimProofWindow | Buffer lifecycle management; void handling | `KoreBridge` | ISO 20022 |
| ClaimProofWindow too narrow | Legitimate claims rejected; swap forced to REFUNDED | Window calibration against corridor SLA | `KoreNation (corridor plane)` | MAS PS-N02 |
| SovereignIntervention without quorum | Unsigned intervention; swap permanently stuck | WitnessCommittee roster management | `KoreVault` | MiCAR |
| Anchor SLO breach undetected | Evidence gap; Board finding | Anchor latency monitoring; escalation | `KoreChain` | ISO 20022 |
| CorridorWhitelist stale | Unlicensed counterparty operates | Annual whitelist review; KYC currency check | `KoreNation (corridor plane)` | UK JMLSG; MAS PS-N02 |
| SwapRefundPath watcher unavailable | Swaps never exit TIMELOCKED; inventory locked | HA watcher deployment; watchdog monitoring | `KoreChain` | ISO 20022 |
| BridgeAuditBundle incomplete | Evidence gap; Board finding | Bundle completeness check; anchoring | `KoreBridge` | All anchors |
| SwapTelemetry absent >180s | Inventory drift undetected | Telemetry heartbeat monitoring | `KoreNation (corridor plane)` | FATF Rec 16 |
| Travel Rule block missing | FATF Rec 16 violation; potential regulatory sanction | Gateway admission control | `KoreBridge` | FATF Rec 16 |
| Circuit breaker bypassed | Cascading failure propagates to production ledger | CB state monitoring; fallback routing | `KoreBridge` | ISO 20022 |
| Re-attestation gap | Bond of Honour matter; credential suspended | Scheduled re-attestation; calendar alerts | All modules | UK JMLSG |

---

## 9. Concept Dictionary

### 9.1 `HTLC`

**Definition.** Hashed time-locked contract governing an atomic swap.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreBridge` and, in governance context, `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer understands the full construction sequence (preimage selection, SHA-256 commitment, timelock configuration, dual-leg funding, claim-proof verification, refund-path execution). The engineer can implement the construction pattern and debug a stuck swap by reading the anchor log.

**Common misreading.** `HTLC` is not a database table; it is a protocol primitive. The database record named `korebridge_htlc` is the evidence of the HTLC's existence and state. The distinction matters in viva: the engineer is asked about the protocol, not the schema.

### 9.2 `SwapProposal`

**Definition.** Originator proposal describing both legs and expiry.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreVault` and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can construct a valid `SwapProposal` envelope including HTLC parameters, corridor reference, asset amounts, LICK signature, and FATF Rec 16 Travel Rule data block. The engineer understands the gateway validation steps and can diagnose rejection errors.

### 9.3 `BridgeCustodyKey`

**Definition.** Threshold-signed custody key holding bridge inventory.

**Doctrinal anchor.** Satisfies pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. Lives in `KoreChain` and `KoreVault`.

**Engineer-level understanding.** The engineer understands the 3-of-5 threshold policy, the HSM provisioning ceremony, and the custody rotation procedure. The engineer can identify when the active signatory count has fallen below the threshold and initiate the escalation procedure.

### 9.4 `ClaimProofWindow`

**Definition.** Window within which claim proofs must be presented.

**Doctrinal anchor.** Satisfies pillar *'Bridge observability — flows, inventory, drift.'*. Lives in `KoreNation (corridor plane)` and `KoreChain`.

**Engineer-level understanding.** The engineer can read the `claim_proof_window_end` field, verify it against the corridor configuration, and explain the consequences of a claim submitted after the window closes (swap transitions to `REFUNDED` via `SwapRefundPath`). The engineer understands the calibration trade-offs under MAS PS-N02.

### 9.5 `ReentrancyGuard`

**Definition.** Defence preventing re-entrant claim or refund attempts.

**Doctrinal anchor.** Satisfies pillar *'Defence against re-entrancy and partial-swap exploits.'*. Lives in `KoreBridge`, `KoreChain`, and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can implement all three guard layers (application, database, chain). The engineer understands the TOCTOU anti-pattern and can review a code PR for guard placement errors.

### 9.6 `SovereignIntervention`

**Definition.** Quorum-gated primitive rescuing stuck swaps.

**Doctrinal anchor.** Satisfies pillar *'Recovery via SovereignIntervention primitive.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands when SovereignIntervention is and is not appropriate. It is a last resort — not a shortcut for swaps that are inconveniently delayed. The engineer can construct the invocation payload, confirm quorum signatures, and verify the resulting anchor.

### 9.7 `BridgeInventory`

**Definition.** Live inventory ledger per asset class and corridor.

**Doctrinal anchor.** Satisfies pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*. Lives in `KoreChain`.

**Engineer-level understanding.** The engineer can query the inventory endpoint, interpret drift alerts, and explain the reconciliation mechanism. The engineer understands that inventory state is derived from the anchor log — not from a mutable cache — and can reconstruct inventory state from first principles if the cache is corrupted.

### 9.8 `SwapTelemetry`

**Definition.** Telemetry stream exposing bridge health metrics.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreNation (corridor plane)` and `KoreChain`.

**Engineer-level understanding.** The engineer can instrument a connector to emit telemetry, configure the 60-second emission cadence, and write a monitoring alert for absence of telemetry beyond 180 seconds.

### 9.9 `PartialFillBuffer`

**Definition.** Transient buffer holding partially-filled swaps.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreBridge`.

**Engineer-level understanding.** The engineer understands the buffer lifecycle (BUFFERING → PROMOTING → VOIDED), the `ClaimProofWindow`-bounded TTL, and the error-handling obligation for voided fills. The engineer can diagnose buffer overflow scenarios and implement buffer drain logic.

### 9.10 `FeeRouter`

**Definition.** Splits fees across Kore Nation, corridor, and operator accounts.

**Doctrinal anchor.** Satisfies pillar *'Bridge observability — flows, inventory, drift.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands the three-destination fee model, the corridor-specific split configuration, and the atomicity requirement (FeeRouter record must be produced with the COMPLETED transition).

### 9.11 `BridgeAttestation`

**Definition.** Periodic cryptographic attestation of bridge state.

**Doctrinal anchor.** Satisfies pillar *'Defence against re-entrancy and partial-swap exploits.'*. Lives in `KoreChain` and `KoreVault`.

**Engineer-level understanding.** The engineer understands the attestation cadence (aligned with the 15-minute KoreChain anchor cycle), the attestation payload (Merkle root of current inventory state), and the escalation path for missed attestations.

### 9.12 `CorridorWhitelist`

**Definition.** Whitelist of permitted bridge corridors per counterparty.

**Doctrinal anchor.** Satisfies pillar *'Recovery via SovereignIntervention primitive.'*. Lives in `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can query the whitelist, interpret the ratification status of a corridor entry, and explain the impact of an expired KYC record on corridor operations. The engineer understands the MAS PS-N02 and UK JMLSG obligations that govern whitelist maintenance.

### 9.13 `SwapRefundPath`

**Definition.** Deterministic refund path if the counterparty fails.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreChain`.

**Engineer-level understanding.** The engineer understands the full refund path execution sequence, the watcher process architecture, and the HA requirements. The engineer can write an integration test that simulates HTLC expiry and verifies the refund path executes within the SLO.

### 9.14 `WitnessCommittee`

**Definition.** Committee validating bridge swap evidence.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands the WitnessCommittee roster management, the quorum requirement (3-of-5), and the consequence of an intervention invoked without quorum (unsigned; rejected by KoreChain; swap remains stuck).

### 9.15 `BridgeIncidentDossier`

**Definition.** Canonical dossier for bridge incidents and resolutions.

**Doctrinal anchor.** Satisfies pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. Lives in `KoreChain` and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can author a `BridgeIncidentDossier` from first principles: timeline, affected records, root cause, corrective action, and anchor references for all evidence. The preliminary dossier (within 4 hours) and the full dossier (within 24 hours) have distinct required fields.

---

## 10. References

1. KoreChain-DLT Bridge & Atomic Swap Engineer Syllabus (`KN-CM-DLT-BAS-E-001`).
2. Kore Nation Sovereign Operating Doctrine, current edition.
3. ISO 20022 Asset Tokenisation Messaging Standard, current edition.
4. FATF Recommendation 16 (Travel Rule), FATF, current edition.
5. Regulation (EU) 2023/1114 on Markets in Crypto-Assets (MiCAR), European Parliament.
6. MAS PS-N02 Notice on Digital Payment Token Services, Monetary Authority of Singapore.
7. UK JMLSG Guidance on Cryptoasset Onboarding, Joint Money Laundering Steering Group.
8. KoreVault Key Management System Technical Reference, Kore Nation internal.
9. KoreBridge Production Connector Specification, Kore Nation internal.
10. KoreChain Anchor Protocol Specification, Kore Nation internal.

### 5.4 Circuit-breaker pattern for bridge connectors

Bridge connectors that call external ledger adapters must implement a circuit-breaker to prevent cascading failures when the remote ledger is unavailable or responding anomalously.

**Circuit-breaker states:**

| State | Meaning | Trigger to next state |
|---|---|---|
| `CLOSED` | Normal operation; calls pass through | Failure rate exceeds threshold → `OPEN` |
| `OPEN` | All calls fail immediately; connector isolated | After `reset_timeout` → `HALF_OPEN` |
| `HALF_OPEN` | Single probe call allowed | Probe succeeds → `CLOSED`; probe fails → `OPEN` |

**Code pattern — circuit-breaker connector**

```python
class BridgeConnectorCircuitBreaker:
    def __init__(self, failure_threshold=5, reset_timeout_seconds=60):
        self.state = "CLOSED"
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout_seconds
        self.last_failure_time = None

    def call(self, fn, *args, **kwargs):
        if self.state == "OPEN":
            if self._reset_timeout_elapsed():
                self.state = "HALF_OPEN"
            else:
                raise CircuitOpenError("Circuit breaker OPEN; calls rejected.")
        try:
            result = fn(*args, **kwargs)
            self._on_success()
            return result
        except Exception as exc:
            self._on_failure()
            raise

    def _on_success(self):
        self.failure_count = 0
        self.state = "CLOSED"

    def _on_failure(self):
        import time
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"

    def _reset_timeout_elapsed(self):
        import time
        return (time.time() - self.last_failure_time) >= self.reset_timeout
```

When the circuit breaker is `OPEN`, all pending swaps that require the isolated connector must be escalated to the `PartialFillBuffer` or, if beyond the `ClaimProofWindow`, must trigger the `SwapRefundPath`.

### 5.5 CI/CD pipeline considerations for sovereign systems

Engineers who maintain the CI/CD pipeline for Bridge & Atomic Swap components must observe the following sovereign requirements:

1. **Secret management.** No sovereign secret (LICK keys, HSM partition identifiers, custody key shares) may appear in pipeline configuration, environment variables visible to shared runners, or build artefacts. All secrets are injected at runtime via KoreVault KMS.
2. **Integration test suites.** Every pipeline must include: (a) a simulated HTLC lifecycle test covering all four SwapState transitions; (b) a simulated HTLC expiry test confirming the SwapRefundPath executes; (c) a ReentrancyGuard negative test confirming re-entrant calls are rejected; (d) a PartialFillBuffer void test.
3. **Anchor SLO check.** A post-deployment smoke test must confirm that write operations anchor within 90 seconds on the staging corridor.
4. **Rollback gate.** No deployment is promoted to production without a passing integration test suite on the staging corridor. Rollback is automatic if the post-deployment smoke test fails.
5. **Evidence artefacts.** Each pipeline run produces a signed build attestation record that is anchored on the staging KoreChain. The `anchor_tx_id` is the build provenance reference.

---

## 6. Compliance and Regulatory Section

### 6.1 ISO 20022 obligations for engineers

ISO 20022 asset-tokenisation messaging governs the structured format of `SwapProposal` envelopes and settlement confirmation messages. Engineers must ensure:

1. Every `SwapProposal` envelope conforms to the ISO 20022 message schema for asset tokenisation. Non-conforming envelopes are rejected at the gateway with error code `ISO_FORMAT_VIOLATION`.
2. Settlement confirmation messages produced on `COMPLETED` transitions are formatted as ISO 20022 `sese.023` or equivalent. The message reference is included in the `BridgeAuditBundle`.
3. Message schemas are version-pinned in the production configuration. Schema version upgrades require a Corridor Chamber ratification before deployment.

### 6.2 FATF Rec 16 (Travel Rule) obligations for engineers

FATF Rec 16 Travel Rule (VASP-to-VASP) requires that originator and beneficiary information accompanies every virtual asset transfer above the applicable threshold (USD 1,000 / EUR 1,000 equivalent or as specified per jurisdiction).

Engineer obligations:

1. The `SwapProposal` envelope must include the VASP Travel Rule data block for any swap above the threshold. The block is validated at gateway admission; missing or incomplete blocks trigger rejection with `TRAVEL_RULE_MISSING`.
2. The Travel Rule data block is stored in the `evidence_ref` field and retained for 7 years.
3. Where a counterparty VASP is not Travel Rule-capable, the swap is suspended pending manual compliance review. Engineers must not bypass this gate.

### 6.3 MiCAR obligations for engineers

MiCAR — CASP requirements for crypto-asset services — governs the custody arrangements for the `BridgeCustodyKey`. Engineer obligations:

1. The `BridgeCustodyKey` must at all times be provisioned under a 3-of-5 threshold policy. Any reduction in active signatories below 3 must be escalated immediately.
2. Annual custody arrangements audit: engineers submit evidence of the current key manifest and signatory roster to the Board of Examiners.
3. MiCAR mandates segregation of client assets. Engineers must confirm that the `BridgeInventory` ledger distinguishes sovereign inventory from client-facing corridor inventory at the account level.

### 6.4 MAS PS-N02 obligations for engineers

MAS PS-N02 DPT and DPT-gateway rules govern corridor admission controls under Singapore jurisdiction. Engineer obligations:

1. Every counterparty in the `CorridorWhitelist` for Singapore-regulated corridors must hold a valid MAS DPT licence or exemption. Engineers validate the licence reference at corridor onboarding.
2. Gateway logs for Singapore-corridor operations must be submitted to MAS in the prescribed format within 30 days of each quarter end. Engineers ensure the log export pipeline is operational and tested.
3. Suspicious transaction reporting obligations apply. Engineers who observe anomalous `SwapTelemetry` metrics on Singapore corridors must escalate to the Compliance Officer immediately.

### 6.5 UK JMLSG obligations for engineers

UK JMLSG guidance on cryptoasset onboarding governs KYC/AML obligations for corridor counterparties. Engineer obligations:

1. KYC records for all `CorridorWhitelist` counterparties must be current. An expired KYC record triggers automatic whitelist suspension.
2. Re-attestation of operator credentials occurs annually under the KoreChain-DLT re-attestation cadence. Engineers ensure re-attestation events are scheduled and evidenced.
3. Suspicious activity report triggers: engineers must understand the criteria and must not impede the reporting pipeline.

---

## 7. Engineer Role Obligations

The Engineer tier carries the following standing obligations beyond those of the Practitioner:

1. **Evidence ownership.** The engineer is personally responsible for the completeness and timeliness of every evidence record that passes through systems under their operation or deployment.
2. **Custody ceremony participation.** When designated as a keyholder for a `BridgeCustodyKey` provisioning or rotation ceremony, the engineer executes their designated step with full doctrinal discipline and retains their ceremony log.
3. **Integration test authorship.** Engineers are expected to author and maintain the integration test suite for their components. A test suite that does not cover all SwapState transitions, the ReentrancyGuard, and the SwapRefundPath is considered incomplete.
4. **Incident dossier authorship.** When a production incident implicates systems under the engineer's ownership, the engineer authors the `BridgeIncidentDossier`. The dossier is submitted within 24 hours of incident detection; a preliminary dossier is submitted within 4 hours.
5. **Re-attestation discipline.** Engineers must complete the annual re-attestation cycle. A gap in re-attestation is a Bond of Honour matter, not merely an administrative deficiency.
6. **Regulatory anchor familiarity.** Engineers must be able to name the applicable regulatory anchor for any operation without reference to notes or colleagues.
7. **Bond of Honour.** The Bond of Honour is continuous and absolute. It applies in the laboratory, in examination, and in production.

---

## 8. Failure-Mode-to-Defending-Discipline Matrix

| Failure Mode | Consequence | Defending Discipline | Named Subsystem | Regulatory Anchor |
|---|---|---|---|---|
| HTLC preimage exposed in logs | Swap double-spend | Secure secret storage; log scrubbing | `KoreBridge` | MiCAR |
| HTLC timelock misconfigured | Inventory locked beyond corridor tolerance | HTLC construction review | `KoreBridge` | ISO 20022 |
| BridgeCustodyKey below threshold | Single-point custody failure | Threshold monitoring; key rotation | `KoreVault` | MiCAR |
| ReentrancyGuard disabled | Double-spend evidence record | Application + DB + chain guard stacking | `KoreBridge` | FATF Rec 16 |
| PartialFillBuffer uncapped | Irrecoverable evidence gap | Buffer lifecycle management | `KoreBridge` | ISO 20022 |
| ClaimProofWindow too narrow | Legitimate claims rejected | Window calibration | `KoreNation (corridor plane)` | MAS PS-N02 |
| SovereignIntervention without quorum | Swap permanently stuck | WitnessCommittee roster management | `KoreVault` | MiCAR |
| Anchor SLO breach undetected | Evidence gap; Board finding | Anchor latency monitoring | `KoreChain` | ISO 20022 |
| CorridorWhitelist stale | Unlicensed counterparty operates | Annual whitelist review | `KoreNation (corridor plane)` | UK JMLSG; MAS PS-N02 |
| SwapRefundPath watcher unavailable | Swaps never exit TIMELOCKED | HA watcher deployment | `KoreChain` | ISO 20022 |
| BridgeAuditBundle incomplete | Evidence gap; Board finding | Bundle completeness check | `KoreBridge` | All anchors |
| SwapTelemetry absent >180s | Inventory drift undetected | Telemetry heartbeat monitoring | `KoreNation (corridor plane)` | FATF Rec 16 |
| Travel Rule block missing | FATF Rec 16 violation | Gateway admission control | `KoreBridge` | FATF Rec 16 |
| Circuit breaker bypassed | Cascading failure to production ledger | CB state monitoring | `KoreBridge` | ISO 20022 |
| Re-attestation gap | Bond of Honour matter; credential suspended | Scheduled re-attestation | All modules | UK JMLSG |

---

## 9. Concept Dictionary

### 9.1 `HTLC`

**Definition.** Hashed time-locked contract governing an atomic swap.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreBridge` and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer understands the full construction sequence: preimage selection (256-bit CSPRNG), SHA-256 commitment, timelock configuration, dual-leg funding, claim-proof verification, and refund-path execution. The engineer can implement the construction pattern and debug a stuck swap by reading the anchor log.

**Common misreading.** `HTLC` is not a database table; it is a protocol primitive. The database record `korebridge_htlc` is the evidence of the HTLC's existence and state. The distinction matters in viva.

### 9.2 `SwapProposal`

**Definition.** Originator proposal describing both legs and expiry.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreVault` and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can construct a valid `SwapProposal` envelope including HTLC parameters, corridor reference, asset amounts, LICK signature, and FATF Rec 16 Travel Rule data block. The engineer understands gateway validation steps and can diagnose rejection errors.

**Common misreading.** Candidates sometimes equate `SwapProposal` with `BridgeCustodyKey`. They are distinct: `SwapProposal` describes the intent; `BridgeCustodyKey` authorises the custody signing that executes the intent.

### 9.3 `BridgeCustodyKey`

**Definition.** Threshold-signed custody key holding bridge inventory.

**Doctrinal anchor.** Satisfies pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. Lives in `KoreChain` and `KoreVault`.

**Engineer-level understanding.** The engineer understands the 3-of-5 threshold policy, the HSM provisioning ceremony, and the custody rotation procedure. The engineer can identify when the active signatory count has fallen below 3 and initiate escalation.

### 9.4 `ClaimProofWindow`

**Definition.** Window within which claim proofs must be presented.

**Doctrinal anchor.** Satisfies pillar *'Bridge observability — flows, inventory, drift.'*. Lives in `KoreNation (corridor plane)` and `KoreChain`.

**Engineer-level understanding.** The engineer can read `claim_proof_window_end`, verify it against the corridor configuration, and explain the consequences of a late claim. The engineer understands calibration trade-offs under MAS PS-N02.

**Common misreading.** Candidates sometimes confuse `ClaimProofWindow` with `htlc_timelock_expiry`. The window is a corridor-plane governance parameter; the HTLC timelock is a cryptographic binding. Both must be consistent, but they are governed by different subsystems.

### 9.5 `ReentrancyGuard`

**Definition.** Defence preventing re-entrant claim or refund attempts.

**Doctrinal anchor.** Satisfies pillar *'Defence against re-entrancy and partial-swap exploits.'*. Lives in `KoreBridge`, `KoreChain`, and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can implement all three guard layers: application (check before processing), database (conditional UPDATE), and chain (anchor rejection of duplicate terminal transitions). The engineer understands the TOCTOU anti-pattern and can identify it in a code review.

### 9.6 `SovereignIntervention`

**Definition.** Quorum-gated primitive rescuing stuck swaps.

**Doctrinal anchor.** Satisfies pillar *'Recovery via SovereignIntervention primitive.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands that SovereignIntervention is a last resort, not a shortcut. The engineer can construct the invocation payload, confirm 3-of-5 WitnessCommittee quorum signatures, and verify the resulting anchor record on KoreChain.

**Common misreading.** SovereignIntervention is sometimes invoked prematurely for swaps that are merely delayed rather than genuinely stuck. An engineer who invokes SovereignIntervention before the `htlc_timelock_expiry` has passed is in breach of the doctrinal posture.

### 9.7 `BridgeInventory`

**Definition.** Live inventory ledger per asset class and corridor.

**Doctrinal anchor.** Satisfies pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*. Lives in `KoreChain`.

**Engineer-level understanding.** The engineer can query the inventory endpoint, interpret drift alerts, and reconstruct inventory state from the KoreChain anchor log. The engineer understands that inventory state is derived from the immutable anchor log, not from a mutable cache.

### 9.8 `SwapTelemetry`

**Definition.** Telemetry stream exposing bridge health metrics.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreNation (corridor plane)` and `KoreChain`.

**Engineer-level understanding.** The engineer can instrument a connector to emit telemetry, configure the 60-second emission cadence, and write a monitoring alert for absence of telemetry beyond 180 seconds.

### 9.9 `PartialFillBuffer`

**Definition.** Transient buffer holding partially-filled swaps.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreBridge`.

**Engineer-level understanding.** The engineer understands the buffer lifecycle (BUFFERING → PROMOTING → VOIDED), the `ClaimProofWindow`-bounded TTL, the error-handling obligation for voided fills, and the requirement to produce a `BridgeAuditBundle` on void.

### 9.10 `FeeRouter`

**Definition.** Splits fees across Kore Nation, corridor, and operator accounts.

**Doctrinal anchor.** Satisfies pillar *'Bridge observability — flows, inventory, drift.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands the three-destination fee model (40% sovereign treasury / 40% corridor operator / 20% participant operator typical), the corridor-specific split configuration in `CorridorWhitelist`, and the atomicity requirement.

### 9.11 `BridgeAttestation`

**Definition.** Periodic cryptographic attestation of bridge state.

**Doctrinal anchor.** Satisfies pillar *'Defence against re-entrancy and partial-swap exploits.'*. Lives in `KoreChain` and `KoreVault`.

**Engineer-level understanding.** The engineer understands the 15-minute attestation cadence, the Merkle root payload construction, and the escalation path for missed attestations. A missed attestation is not a routine operational event; it requires a written explanation.

### 9.12 `CorridorWhitelist`

**Definition.** Whitelist of permitted bridge corridors per counterparty.

**Doctrinal anchor.** Satisfies pillar *'Recovery via SovereignIntervention primitive.'*. Lives in `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can query the whitelist, interpret the ratification status of a corridor entry, and explain the impact of an expired KYC record on corridor operations. The engineer understands MAS PS-N02 and UK JMLSG obligations.

### 9.13 `SwapRefundPath`

**Definition.** Deterministic refund path if the counterparty fails.

**Doctrinal anchor.** Satisfies pillar *'HTLC construction and sovereign time-bounds.'*. Lives in `KoreChain`.

**Engineer-level understanding.** The engineer understands the full refund path execution sequence, the watcher process architecture, and the HA requirements. The engineer can write an integration test that simulates HTLC expiry and verifies the refund path executes within 90 seconds.

### 9.14 `WitnessCommittee`

**Definition.** Committee validating bridge swap evidence.

**Doctrinal anchor.** Satisfies pillar *'Bridge custody keys under threshold cryptography.'*. Lives in `KoreVault`.

**Engineer-level understanding.** The engineer understands the 3-of-5 quorum requirement, the independent signing procedure, and the consequence of an intervention invoked without quorum.

### 9.15 `BridgeIncidentDossier`

**Definition.** Canonical dossier for bridge incidents and resolutions.

**Doctrinal anchor.** Satisfies pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. Lives in `KoreChain` and `KoreNation (corridor plane)`.

**Engineer-level understanding.** The engineer can author a `BridgeIncidentDossier` from first principles: timeline, affected records, root cause, corrective action, and anchor references. Preliminary dossier within 4 hours; full dossier within 24 hours of detection.

---

## 10. References

1. KoreChain-DLT Bridge & Atomic Swap Engineer Syllabus (`KN-CM-DLT-BAS-E-001`).
2. Kore Nation Sovereign Operating Doctrine, current edition.
3. ISO 20022 Asset Tokenisation Messaging Standard, current edition.
4. FATF Recommendation 16 (Travel Rule), FATF, current edition.
5. Regulation (EU) 2023/1114 on Markets in Crypto-Assets (MiCAR), European Parliament.
6. MAS PS-N02 Notice on Digital Payment Token Services, Monetary Authority of Singapore.
7. UK JMLSG Guidance on Cryptoasset Onboarding, Joint Money Laundering Steering Group.
8. KoreVault Key Management System Technical Reference, Kore Nation internal.
9. KoreBridge Production Connector Specification, Kore Nation internal.
10. KoreChain Anchor Protocol Specification, Kore Nation internal.

---

## 11. Closing Statement

### 11.1 The engineer's doctrinal posture

The KoreChain-DLT Bridge & Atomic Swap Engineer credential does not certify competence in isolation. It certifies that the holder has internalised the sovereign doctrine that governs the Bridge corridor, the atomic swap lifecycle, and the custody architecture — and that the holder is prepared to operate, deploy, and defend these systems to the standard the Kore Nation requires.

The engineer's doctrinal posture is not passive mastery of specifications. It is an active, standing commitment: to produce complete evidence, to escalate promptly, to maintain custody obligations without reminder, and to remain current with the regulatory anchors that constrain the corridor.

The sovereign posture may be summarised in four obligations:

1. **Evidence obligation.** Every operation that changes corridor state must produce a complete, anchored evidence record within the SLO. No evidence gap is acceptable.
2. **Custody obligation.** Every custody ceremony must be executed with the full rigour of the threshold policy. Improvisation is not permitted.
3. **Escalation obligation.** Any anomaly that the engineer cannot resolve with full confidence within their authority level must be escalated without delay. Waiting for certainty before escalating is a breach.
4. **Re-attestation obligation.** The Bond of Honour requires annual re-attestation. The engineer who allows their credential to lapse has withdrawn from the sovereign compact.

### 11.2 The examiner's expectation

The Board of Examiners expects engineers to:

- Cite every named primitive by its production name without hesitation.
- Trace the HTLC lifecycle from preimage selection through terminal state anchor without reference to notes.
- Identify the defending discipline for any failure mode in the matrix without reference to the matrix.
- Explain the basis of each regulatory obligation in the candidate's own words.
- Author a `BridgeIncidentDossier` to production standard under examination conditions.
- Execute every lab exercise to completion standard and produce the required evidence artefacts.

The examiner does not award partial credit for knowledge that is almost correct. A timelock value that is directionally right but numerically wrong is marked incorrect. A refund path explanation that omits the watcher process is marked incomplete. The sovereign standard is exacting because the production environment is exacting.

### 11.3 Continuing obligations post-certification

On receipt of the `KN-E-DLT-BAS` credential, the holder carries the following continuing obligations:

1. **Annual re-attestation.** Complete the credential review cycle within 12 months of issue and every 12 months thereafter.
2. **Production incident postmortems.** Author and submit postmortems for every incident under the engineer's ownership. Failure to submit a postmortem within 24 hours is a credential matter.
3. **Regulatory anchor currency.** Monitor the regulatory anchors — ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG — for material updates. Significant amendments require the engineer to submit a briefing note to the faculty.
4. **Sovereign doctrine updates.** When the Kore Nation sovereign operating doctrine is updated, the engineer must confirm familiarity with the changes within 30 days.
5. **Custody ceremony availability.** A designated keyholder who is unavailable for a scheduled custody ceremony must notify the Corridor Chamber at least 48 hours in advance and arrange a substitute keyholder.

### 11.4 Advancement to Architect tier

The Architect tier (`KN-A-DLT-BAS`) requires:

- Active `KN-E-DLT-BAS` credential.
- 48 months combined tenure across at least two production corridors.
- Authorship of at least three bridge design proposals ratified by the Corridor Chamber.
- Evidence of regulatory liaison on at least one MAS PS-N02 or MiCAR audit engagement.
- Successful completion of the Architect viva before the full Board of Examiners.

Engineers are encouraged to begin building their Architect evidence portfolio from the date of Engineer certification.

---

*Document end. This handbook is part of the six-artefact pack for credential `KN-E-DLT-BAS` (`KN-CM-DLT-BAS-E-001`). It is a sovereign institutional document. Unauthorised distribution, modification, or use outside the credential programme is prohibited.*

---

## Appendix A — Quick-Reference Constants

The following sovereign constants are non-negotiable at the Engineer tier. The candidate must recall these without reference to notes.

| Constant | Value | Authority |
|---|---|---|
| Write-operation SLO | 90 seconds | KoreChain Anchor Protocol |
| Batch compaction SLO | 300 seconds | KoreChain Anchor Protocol |
| Anchor cadence | Every 15 minutes | KoreChain Anchor Protocol |
| Evidence retention | 7 years | Regulatory minimum; sovereign floor |
| LICK floor algorithm | HMAC-SHA256 | Kore Nation LICK Policy |
| Sovereign ceiling algorithm | RSA-4096 HSM | Kore Nation LICK Policy |
| BridgeCustodyKey threshold | 3-of-5 | KoreVault Custody Policy |
| HTLC hash algorithm | SHA-256 | KoreBridge HTLC Specification |
| SwapTelemetry emission cadence | 60 seconds | KoreNation Corridor Protocol |
| Missing-telemetry alert threshold | 180 seconds | KoreNation Corridor Protocol |
| Preliminary incident dossier SLO | 4 hours from detection | Bridge Incident Policy |
| Full incident dossier SLO | 24 hours from detection | Bridge Incident Policy |
| Re-attestation cadence | Annual | Credential Policy |
| WitnessCommittee quorum | 3-of-5 | KoreVault WitnessCommittee Policy |


All constants above are examined without reference materials. The candidate who cannot recall a constant under examination conditions does not hold that constant to the sovereign standard.
