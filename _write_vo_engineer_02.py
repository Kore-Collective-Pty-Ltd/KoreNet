#!/usr/bin/env python3
"""Write 02-handbook.md for korechain-dlt / validator-operations / engineer."""
import pathlib

BASE = pathlib.Path(r"C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\validator-operations\engineer")

HANDBOOK = r'''# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Engineer credential (`KN-E-DLT-VO`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Engineer tier.

The handbook covers the anchor modules — KoreChain.Validators, KoreChain, KoreMesh (validator transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Validator Operations corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Validator Operations track

The Validator Operations track: *Operate a production KoreChain validator under sovereign discipline.*

Its anchor modules are KoreChain.Validators, KoreChain, KoreMesh (validator transport). Its governing concepts include `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`, `SlashingLedger`, `DoubleSignGuard`, `SafetyLivenessPair`, `ValidatorDossier`, `AttestationGossip`, and `ConsensusReplay`. Its regulatory anchors are: BIS Principles for Financial Market Infrastructures; MAS Notice PSN02 (PT & DPT operators); ISO/IEC 27035 (Incident management); SOC 2 Type II; IOSCO Principles for the oversight of ETN/ETP markets.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Engineer tier is one step in that ladder. The Engineer tier is characterised by an obligation to implement, configure, and validate — not merely describe or observe — the sovereign subsystems of the track.

### 3.3 Bond of Honour and continuous obligation

The Bond of Honour is not an examination formality. It is a continuous sovereign obligation that binds every holder of the Engineer credential from the moment of first attestation. The Bond requires that the Engineer:

1. Never knowingly operates a validator under configurations that deviate from the sovereign doctrine without a recorded waiver.
2. Escalates any detected evidence gap, anchor failure, or key-hierarchy inconsistency to the Sovereign Auditor immediately and unconditionally.
3. Produces attributable evidence for every production action within the sovereign SLO (90 seconds write; 300 seconds batch compaction).
4. Retains all sovereign evidence for a minimum of seven years without exception.
5. Submits to re-attestation on the annual abbreviated schedule and the full 24-month renewal cycle.

The Bond of Honour is recorded on KoreChain every 15 minutes for active corridor sessions. Any lapse in the continuous Bond signal constitutes a reportable event under ISO/IEC 27035 and triggers a Sentinel case at `CASE_ELEVATED`.

### 3.4 Sovereign evidence SLO and LICK minimum

All evidence produced by validator operations must be signed under the LICK (Layered Integrity and Custody Key) framework. The floor signing algorithm is HMAC-SHA256; the sovereign ceiling is RSA-4096 with HSM custody. Every anchor must appear on KoreChain within 90 seconds of write; batch compactions must complete within 300 seconds. Records older than the SLO that remain un-anchored are automatically escalated.

Retention is seven years from the date of the originating event. Seven-year records must be immutable, sealed, and independently verifiable by a sovereign auditor with no operator involvement in the retrieval path.

### 3.5 APO states and TransactionState

The four canonical APO (Asset-Position Object) states operative in the Validator Operations corridor are:

- `VISIBLE` — the record exists and is readable but is not yet qualified for operations.
- `DEPENDABLE` — the record is qualified and may receive dependent operations.
- `AVAILABLE` — the record is fully released and may participate in settlement.
- `SPENDABLE` — the record is available for expenditure; the highest operational authority.

`TransactionState FROZEN=12` indicates that the relevant transaction or validator record has been frozen by a sovereign command and must not be modified, re-queued, or released without a Board-countersigned thaw authorisation. An Engineer encountering `FROZEN=12` halts all operations on the affected record and raises an incident immediately.

### 3.6 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **GenesisPipeline mishandling.** Validator activation pipeline with cryptographic stage gates. Incorrect handling produces evidence gaps that survive as Board findings.
- **ValidatorKeyHierarchy mishandling.** Root/Epoch/Operational key tree with HSM custody. Incorrect handling produces evidence gaps that survive as Board findings.
- **BFTQuorum mishandling.** BFT quorum threshold rule enforced per epoch. Incorrect handling produces evidence gaps that survive as Board findings.
- **EpochRotation mishandling.** Periodic epoch boundary with validator set commitment. Incorrect handling produces evidence gaps that survive as Board findings.
- **SlashingLedger mishandling.** Forfeiture record for validator misbehaviour. Incorrect handling produces evidence gaps that survive as Board findings.
- **DoubleSignGuard mishandling.** Detector preventing double-signing across forks. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.7 Regulatory posture

The track is anchored to the following sovereign standards:

1. BIS Principles for Financial Market Infrastructures
2. MAS Notice PSN02 (PT & DPT operators)
3. ISO/IEC 27035 (Incident management)
4. SOC 2 Type II
5. IOSCO Principles for the oversight of ETN/ETP markets

The Engineer tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreChain.Validators

#### 4.1.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface within the Validator Operations track responsible for validator activation pipeline with cryptographic stage gates. Its charter is to make `GenesisPipeline`, `EpochRotation`, `SafetyLivenessPair`, `ConsensusReplay`, and related corridor evidence attributable, reviewable, and governable within the posture:

> "Genesis pipeline — stage-gated validator activation."

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **GenesisPipeline service surface.** Validator activation pipeline with cryptographic stage gates. The pipeline enforces stage gating: a validator that fails any stage gate does not advance and its record is preserved with the failing stage annotated.
- **EpochRotation service surface.** Periodic epoch boundary with validator set commitment. The rotation is scheduled and deterministic; the validator set at the boundary is committed to KoreChain within the SLO.
- **SafetyLivenessPair service surface.** Invariant pair observed on every block proposal. Safety ensures no two validators sign conflicting blocks in the same epoch; liveness ensures the quorum makes progress.
- **ConsensusReplay service surface.** Deterministic replay tool for post-incident forensics. Replay accepts a sequence of signed attestations and re-derives the expected consensus outcome for audit purposes.
- **FinalityCertificate service surface.** Quorum-signed finality artefact for external consumers. The certificate is produced once the BFT threshold is met and is the authoritative signal for downstream settlement.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `epoch_ref` | varchar(64) | Epoch identifier at time of record | 7 years |
| `key_hierarchy_ref` | varchar(128) | Validator key hierarchy handle used | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/validator-operations/korechain_validators/status` — current validator state and epoch.
- `GET /v1/validator-operations/korechain_validators/evidence/{id}` — signed evidence record for a given operation identifier.
- `POST /v1/validator-operations/korechain_validators/genesis/init` — initialises the genesis pipeline for a new validator candidate.
- `POST /v1/validator-operations/korechain_validators/genesis/advance` — advances a validator through the next pipeline stage gate.
- `GET /v1/validator-operations/korechain_validators/epoch/current` — current epoch number and validator set commitment hash.
- `POST /v1/validator-operations/korechain_validators/replay/submit` — submits attestation sequence for deterministic replay.
- `POST /v1/validator-operations/korechain_validators/safety-liveness/verify` — triggers a SafetyLivenessPair verification pass for the current epoch.

#### 4.1.5 Engineer implementation notes for KoreChain.Validators

An Engineer deploying a validator node against `KoreChain.Validators` must configure the following runtime parameters before the node is presented to the genesis pipeline:

```toml
[validator]
node_id = "vn:<org>:<instance>"
lick_family = "lick-family:<env>:validator-operations:<instance>"
hsm_slot = 0
hsm_pin_env = "KN_HSM_PIN"
genesis_endpoint = "https://gw.<env>.validator-operations.kore.net/v1/validator-operations/korechain_validators/genesis"
epoch_poll_interval_s = 15
anchor_slo_warn_s = 75
anchor_slo_hard_s = 90
```

The `anchor_slo_warn_s` parameter triggers an internal warning log at 75 seconds; `anchor_slo_hard_s` triggers a circuit-breaker halt at 90 seconds. Engineers must not raise `anchor_slo_hard_s` above 90 without a recorded Board waiver. The `epoch_poll_interval_s` governs how frequently the node polls for epoch boundary events; 15 seconds is the sovereign default.

Stage gating in `GenesisPipeline` is enforced as follows. Each stage gate returns a signed gate certificate that must be preserved alongside the validator node record. The pipeline stages are:

1. `STAGE_IDENTITY` — the validator entity is verified against the ValidatorDossier.
2. `STAGE_KEY_PROVISION` — the HSM-resident root key is verified; the epoch key and operational key are derived.
3. `STAGE_QUORUM_ENROL` — the validator is enrolled into the BFT quorum for the next epoch.
4. `STAGE_OBSERVABILITY` — DriftScore and QuestLedger handles are provisioned.
5. `STAGE_ACTIVATED` — the validator is marked active and its set-commitment hash is written to KoreChain.

A validator node that fails `STAGE_KEY_PROVISION` must not proceed. The Engineer re-triggers HSM provisioning with a new slot assignment and re-submits from stage one. All intermediate failure records are retained without exception.

#### 4.1.6 LO-VO-E-01 — GenesisPipeline implementation

`GenesisPipeline` is implemented as a staged state machine. The Engineer is responsible for driving the pipeline and verifying that each stage certificate is anchored on KoreChain before advancing. The five stages map directly to the API endpoint `POST /v1/validator-operations/korechain_validators/genesis/advance` with the `stage` body parameter set to the relevant stage name.

```bash
# Initialise the genesis pipeline
korenet validator genesis init \
  --node-id "vn:<org>:<instance>" \
  --dossier /etc/korenet/validator-dossier.json \
  --output /evidence/genesis/init.json

# Advance through each stage
for STAGE in STAGE_IDENTITY STAGE_KEY_PROVISION STAGE_QUORUM_ENROL STAGE_OBSERVABILITY STAGE_ACTIVATED; do
  korenet validator genesis advance \
    --stage "${STAGE}" \
    --node-id "vn:<org>:<instance>" \
    --output "/evidence/genesis/${STAGE}.cert" || {
    echo "Stage ${STAGE} failed — preserving failure record and halting"
    korenet evidence seal \
      --input-dir /evidence/genesis/ \
      --lick-family "lick-family:<env>:validator-operations:<instance>" \
      --output /evidence/genesis/failure-bundle.seal
    exit 1
  }
  # Verify anchor within SLO
  sleep 5
  korenet chain verify \
    --record-type genesis-stage \
    --stage "${STAGE}" \
    --node-id "vn:<org>:<instance>" \
    --output "/evidence/genesis/${STAGE}-anchor.json"
done
```

#### 4.1.7 LO-VO-E-04 — EpochRotation implementation

`EpochRotation` is scheduled by the sovereign epoch clock. The Engineer must configure an epoch-rotation handler that fires at each epoch boundary and completes within the sovereign SLO. The handler must:

1. Derive the new epoch key from the root HSM key.
2. Submit the epoch commitment to `POST /v1/validator-operations/korechain_validators/epoch/commit`.
3. Verify the commitment anchor on KoreChain within 90 seconds.
4. Zeroize the previous operational key via HSM command.
5. Archive the epoch rotation bundle to the seven-year evidence store.

```bash
# Epoch rotation handler (invoked by sovereign epoch clock signal)
EPOCH=$(korenet chain epoch current)
korenet validator epoch rotate \
  --slot 0 \
  --epoch "${EPOCH}" \
  --sign-with root \
  --output "/evidence/epoch/${EPOCH}/epoch-key.receipt"
korenet chain anchor \
  --record-type epoch-key-rotation \
  --epoch "${EPOCH}" \
  --receipt "/evidence/epoch/${EPOCH}/epoch-key.receipt" \
  --output "/evidence/epoch/${EPOCH}/anchor.json"
korenet validator hsm zeroize \
  --slot 0 \
  --key-label "vn-op-<instance>-$((EPOCH - 1))" \
  --output "/evidence/epoch/${EPOCH}/prev-op-zeroize.receipt"
korenet evidence seal \
  --input-dir "/evidence/epoch/${EPOCH}/" \
  --lick-family "lick-family:<env>:validator-operations:<instance>" \
  --output "/evidence/epoch/${EPOCH}/epoch-bundle.seal"
```

#### 4.1.8 LO-VO-E-07 — SafetyLivenessPair implementation

The Engineer verifies the `SafetyLivenessPair` invariant at each epoch boundary using the `ConsensusReplay` tool. The output JSON must contain `"safety": true` and `"liveness": true`. If either invariant is false, the Engineer halts operations and raises a `CASE_ELEVATED` incident:

```bash
korenet validator replay verify \
  --epoch "${EPOCH}" \
  --attestation-log "/var/lib/korenet/attestations/epoch-${EPOCH}.log" \
  --expect-safety \
  --expect-liveness \
  --output "/evidence/replay/epoch-${EPOCH}-verify.json"
SAFETY=$(jq -r '.safety' "/evidence/replay/epoch-${EPOCH}-verify.json")
LIVENESS=$(jq -r '.liveness' "/evidence/replay/epoch-${EPOCH}-verify.json")
if [ "${SAFETY}" != "true" ] || [ "${LIVENESS}" != "true" ]; then
  korenet sentinel case open \
    --persona-ref "$(cat /etc/korenet/persona-ref)" \
    --reason "SAFETY_LIVENESS_INVARIANT_FAILURE" \
    --epoch "${EPOCH}" \
    --evidence "/evidence/replay/epoch-${EPOCH}-verify.json" \
    --output "/evidence/replay/epoch-${EPOCH}-sentinel.json"
  exit 1
fi
```

#### 4.1.9 LO-VO-E-10 — ConsensusReplay implementation

`ConsensusReplay` is the deterministic forensic tool. The Engineer maintains it in a deployable state at all times and is expected to run it within one hour of any incident involving consensus disagreement. Replay accepts a sequence of signed attestations and re-derives the expected outcome. The Engineer submits the replay output as the primary forensic artefact in any post-incident dossier.

```bash
korenet validator replay submit \
  --attestation-log "/var/lib/korenet/attestations/epoch-${EPOCH}.log" \
  --expected-finality-hash "$(cat /evidence/epoch/${EPOCH}/finality-hash.txt)" \
  --output "/evidence/replay/epoch-${EPOCH}-replay.json"
```

### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is the sovereign ledger infrastructure that records validator state, key hierarchies, slashing events, and finality certificates. Its charter within the Validator Operations track is to provide an immutable, attributable, and auditor-accessible record of every sovereign action taken by or against a validator.

Within the track the Engineer interacts with `KoreChain` in two principal modes: as a writer (submitting anchor transactions) and as a reader (verifying that submitted anchors have finalised and retrieving evidence for audit or replay).

#### 4.2.2 LO-VO-E-02 — ValidatorKeyHierarchy

`ValidatorKeyHierarchy` is the Root/Epoch/Operational key tree with HSM custody. Its structure is:

- **Root key** — generated in the HSM at node provisioning; never exported; used only to certify epoch keys.
- **Epoch key** — derived by the HSM at each epoch boundary; signs the epoch commitment submitted to KoreChain.
- **Operational key** — derived by the HSM within the epoch; signs individual attestations and block proposals.

The key hierarchy is recorded on KoreChain at each epoch rotation. A broken chain of custody — any missing derivation record, any unsigned epoch commitment, or any operational key used without a valid epoch parent — constitutes a slashable offence and is recorded in the `SlashingLedger`.

Engineer obligations for key management:

1. Provision the HSM before presenting the validator to the genesis pipeline.
2. Verify the root key certificate against the sovereign certificate authority after provisioning.
3. Confirm epoch key derivation at each epoch boundary via the epoch rotate command.
4. Archive the epoch key commitment receipt to the seven-year evidence store immediately after derivation.
5. Destroy operational keys at epoch close via HSM zeroisation command; record the zeroisation receipt.

```bash
# Provision the HSM root key
korenet validator hsm provision \
  --slot 0 \
  --label "vn-root-<instance>" \
  --algorithm RSA-4096 \
  --output /evidence/deployment/hsm-root.cert

# Verify the root key certificate
korenet validator hsm verify \
  --slot 0 \
  --cert /evidence/deployment/hsm-root.cert \
  --ca-bundle /etc/korenet/sovereign-ca.bundle \
  --output /evidence/deployment/hsm-verify.json

# Rotate epoch key at boundary
korenet validator epoch rotate \
  --slot 0 \
  --epoch "$(korenet chain epoch current)" \
  --sign-with root \
  --output "/evidence/epoch/$(korenet chain epoch current)/epoch-key.receipt"
```

#### 4.2.3 LO-VO-E-05 — SlashingLedger

`SlashingLedger` is the forfeiture record for validator misbehaviour. It is append-only on KoreChain. The Engineer must understand the conditions that trigger a slashing entry and the operational procedure for responding to one.

Slashing conditions in the Validator Operations track:

| Condition code | Name | Trigger | Severity |
|---|---|---|---|
| `SL-001` | DoubleSign | Validator signs two conflicting blocks at the same height | Critical |
| `SL-002` | EpochKeyReuse | Epoch key used beyond its epoch boundary | High |
| `SL-003` | AnchorLapse | Anchor SLO exceeded without waiver | Medium |
| `SL-004` | AttestationGap | Validator silent for more than 3 consecutive blocks | Medium |
| `SL-005` | DossierStale | ValidatorDossier not refreshed before epoch expiry | Low |

Upon detection of any slashing condition, the Engineer must:

1. Immediately halt the validator node via `korenet validator halt --reason <SL-code>`.
2. Preserve the node state dump to the evidence folder.
3. Open a Sentinel case with `CASE_OPEN` citing the slashing condition code.
4. Submit the slashing condition record to `POST /v1/validator-operations/slashing/report`.
5. Await quorum acknowledgement before any remediation action.

The `SlashingLedger` record must reference the originating evidence, the slashing condition code, the affected epoch, and the persona of the responsible Engineer. Forfeiture computation is reserved for the Sovereign Auditor; the Engineer's obligation is accurate and timely reporting only.

```bash
# Report a slashing condition
korenet validator halt \
  --node-id "vn:<org>:<instance>" \
  --reason "SL-001" \
  --output /evidence/slashing/halt.log

korenet validator slashing report \
  --condition-code "SL-001" \
  --epoch "$(cat /var/lib/korenet/current-epoch)" \
  --evidence-dir /evidence/slashing/ \
  --output /evidence/slashing/sl-report.json

korenet sentinel case open \
  --persona-ref "$(cat /etc/korenet/persona-ref)" \
  --reason "SL-001-DOUBLE-SIGN" \
  --evidence /evidence/slashing/sl-report.json \
  --output /evidence/slashing/sentinel-case.json
```

#### 4.2.4 LO-VO-E-08 — ValidatorDossier

`ValidatorDossier` is the canonical dossier covering legal entity, custody, insurance, and operational declarations for each validator. The Engineer is responsible for:

1. Creating the initial dossier via `POST /v1/validator-operations/dossier/submit`.
2. Refreshing the dossier at each epoch boundary or upon any change to the covered declarations.
3. Ensuring the dossier is countersigned by the Legal Entity Officer before each epoch gate at `STAGE_QUORUM_ENROL`.
4. Archiving each dossier version to the seven-year evidence store with the epoch reference.

```bash
# Submit dossier
korenet validator dossier submit \
  --dossier /etc/korenet/validator-dossier.json \
  --sign-with /evidence/deployment/hsm-root.cert \
  --output /evidence/dossier/dossier-receipt.json

# Refresh dossier at epoch boundary
korenet validator dossier refresh \
  --epoch "$(korenet chain epoch current)" \
  --dossier /etc/korenet/validator-dossier.json \
  --output "/evidence/dossier/dossier-epoch-$(korenet chain epoch current).receipt"
```

### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh` is the peer transport layer for the Validator Operations track. It carries attestations, block proposals, epoch boundary signals, and gossip between validators. The Engineer is responsible for configuring, monitoring, and maintaining the mesh connections that underpin BFT quorum operation.

The KoreMesh configuration governs peer discovery, attestation routing, and the gossip channel parameters for `AttestationGossip`. Any misconfiguration that degrades mesh connectivity below the BFT quorum threshold is a slashable event under `SL-004`.

#### 4.3.2 LO-VO-E-03 — BFTQuorum

`BFTQuorum` enforces the threshold signature rule per epoch. The quorum threshold is the ceiling function of two-thirds of the total validator count plus one. In operational terms:

| Validator count N | Threshold (ceiling(2N/3)+1) |
|---|---|
| 4 | 3 |
| 7 | 5 |
| 10 | 7 |
| 13 | 9 |
| 19 | 13 |
| 100 | 67 |

The threshold is computed from the committed validator set at the epoch boundary. Validators that are halted, slashed, or in `FROZEN=12` state do not count towards the denominator. The Engineer must ensure the live validator set remains above the threshold at all times to maintain liveness.

Threshold-signature configuration in KoreMesh:

```toml
[mesh.quorum]
threshold_numerator = 2
threshold_denominator = 3
threshold_addend = 1
epoch_key_slot = 1
gossip_fanout = 5
gossip_interval_ms = 500
attestation_buffer_size = 1024
```

The `gossip_fanout` of 5 means each node forwards each attestation to five random peers. Engineers must verify that observed propagation times remain within 2 seconds at all epoch boundaries. Any epoch boundary at which propagation exceeds 2 seconds is recorded as a degraded performance event.

```bash
# Verify quorum threshold configuration
korenet mesh quorum verify \
  --epoch "$(korenet chain epoch current)" \
  --config /etc/korenet/validator.toml \
  --output /evidence/quorum/quorum-verify.json

# Check live peer count
korenet mesh peers list \
  --status active \
  --output /evidence/quorum/live-peers.json
LIVE=$(jq '.peers | length' /evidence/quorum/live-peers.json)
THRESHOLD=$(jq '.threshold' /evidence/quorum/quorum-verify.json)
if [ "${LIVE}" -lt "${THRESHOLD}" ]; then
  echo "CRITICAL: live peer count ${LIVE} below threshold ${THRESHOLD}" >&2
  korenet sentinel case open \
    --persona-ref "$(cat /etc/korenet/persona-ref)" \
    --reason "QUORUM_BELOW_THRESHOLD" \
    --evidence /evidence/quorum/ \
    --output /evidence/quorum/sentinel-case.json
fi
```

#### 4.3.3 LO-VO-E-06 — DoubleSignGuard

`DoubleSignGuard` is the local software guard that prevents a validator from producing two conflicting signatures in the same epoch. It operates as a kernel-level signing interceptor:

1. Before any signing operation, the guard checks the signing database for an existing signature at the same (block height, epoch, view) tuple.
2. If a conflicting entry exists, the signing operation is rejected with error `DOUBLE_SIGN_DETECTED` and a `SL-001` report is submitted automatically.
3. If no conflict exists, the signature is produced and the (height, epoch, view, signature hash) tuple is written atomically to the signing database before the signature is released.

The signing database must be persisted to durable storage and must survive node restarts. The Engineer configures the signing database path as follows:

```toml
[double_sign_guard]
db_path = "/var/lib/korenet/signing-db"
db_sync = "fdatasync"
halt_on_detect = true
report_endpoint = "https://gw.<env>.validator-operations.kore.net/v1/validator-operations/slashing/report"
```

`halt_on_detect = true` is mandatory in production. An Engineer who sets this to `false` without a recorded Board waiver is in violation of sovereign doctrine and may be subject to Bond forfeiture proceedings. The signing database must be backed up nightly and the backup verified for integrity using:

```bash
korenet validator dsguard verify-db \
  --db-path /var/lib/korenet/signing-db \
  --output /evidence/dsguard/db-verify.json
```

#### 4.3.4 LO-VO-E-09 — AttestationGossip

`AttestationGossip` is the peer gossip channel carrying attestations across the mesh. The Engineer configures the gossip channel parameters to ensure attestations propagate to all quorum members within the epoch window. Attestations that do not reach the required count by the end of the gossip window are counted against `SL-004`.

Engineer monitoring obligations for `AttestationGossip`:

1. Monitor `attestation.propagation_latency_p99` in the observability dashboard; alert threshold is 2000 ms.
2. Monitor `attestation.missing_count_per_epoch`; alert threshold is 1 per epoch.
3. Monitor `mesh.peer_connectivity`; alert threshold is fewer than `threshold` live peers.
4. Archive attestation logs per epoch to the seven-year evidence store.

```bash
# Verify attestation gossip propagation for current epoch
korenet mesh attestation probe \
  --epoch "$(korenet chain epoch current)" \
  --max-latency-ms 2000 \
  --output /evidence/gossip/probe.json

# Archive epoch attestation log
korenet evidence archive \
  --source "/var/lib/korenet/attestations/epoch-$(korenet chain epoch current).log" \
  --dest "/evidence/archive/attestations/epoch-$(korenet chain epoch current).log.seal" \
  --lick-family "lick-family:<env>:validator-operations:<instance>"
```

## 5. Implementation Patterns

### 5.1 Validator Node Deployment — Complete Command Sequence

A complete validator node deployment follows the sequence below. Engineers must execute each step in order and preserve the output of each step as evidence.

```bash
# ---- Step 1: Pre-deployment environment check ----
korenet env check \
  --env "<deployment-env>" \
  --required-tools hsm-client,korenet-cli,mesh-probe \
  --output /evidence/deployment/env-check.json

# ---- Step 2: HSM provisioning ----
korenet validator hsm provision \
  --slot 0 \
  --label "vn-root-$(hostname)" \
  --algorithm RSA-4096 \
  --output /evidence/deployment/hsm-root.cert

# ---- Step 3: Root key verification ----
korenet validator hsm verify \
  --slot 0 \
  --cert /evidence/deployment/hsm-root.cert \
  --ca-bundle /etc/korenet/sovereign-ca.bundle \
  --output /evidence/deployment/hsm-verify.json

# ---- Step 4: Validator node configuration ----
cat > /etc/korenet/validator.toml << 'TOML'
[validator]
node_id = "vn:${ORG_ID}:${HOSTNAME}"
lick_family = "lick-family:${KN_ENV}:validator-operations:${HOSTNAME}"
hsm_slot = 0
hsm_pin_env = "KN_HSM_PIN"
genesis_endpoint = "https://gw.${KN_ENV}.validator-operations.kore.net/v1/validator-operations/korechain_validators/genesis"
epoch_poll_interval_s = 15
anchor_slo_warn_s = 75
anchor_slo_hard_s = 90

[double_sign_guard]
db_path = "/var/lib/korenet/signing-db"
db_sync = "fdatasync"
halt_on_detect = true
report_endpoint = "https://gw.${KN_ENV}.validator-operations.kore.net/v1/validator-operations/slashing/report"

[mesh]
bootstrap_peers = ["peer1.${KN_ENV}.mesh.kore.net:9000", "peer2.${KN_ENV}.mesh.kore.net:9000"]
gossip_fanout = 5
gossip_interval_ms = 500
attestation_buffer_size = 1024

[mesh.quorum]
threshold_numerator = 2
threshold_denominator = 3
threshold_addend = 1
epoch_key_slot = 1

[observability]
endpoint = "https://obs.${KN_ENV}.validator-operations.kore.net"
push_interval_s = 10
drift_score_alert_threshold = 0.05
quest_ledger_alert_on_open = true
bond_signal_interval_s = 900
TOML

# ---- Step 5: Dossier submission ----
korenet validator dossier submit \
  --dossier /etc/korenet/validator-dossier.json \
  --sign-with /evidence/deployment/hsm-root.cert \
  --output /evidence/deployment/dossier-receipt.json

# ---- Step 6: Genesis pipeline — five stages ----
for STAGE in STAGE_IDENTITY STAGE_KEY_PROVISION STAGE_QUORUM_ENROL STAGE_OBSERVABILITY STAGE_ACTIVATED; do
  korenet validator genesis advance \
    --stage "${STAGE}" \
    --config /etc/korenet/validator.toml \
    --output "/evidence/deployment/${STAGE}.cert" || {
    echo "Stage ${STAGE} FAILED" >&2
    korenet evidence seal \
      --input-dir /evidence/deployment/ \
      --lick-family "lick-family:${KN_ENV}:validator-operations:${HOSTNAME}" \
      --output /evidence/deployment/failure-bundle.seal
    exit 1
  }
  sleep 10
  korenet chain verify \
    --record-type genesis-stage \
    --stage "${STAGE}" \
    --config /etc/korenet/validator.toml \
    --output "/evidence/deployment/${STAGE}-anchor.json"
done

# ---- Step 7: Verify activation on KoreChain ----
korenet chain verify \
  --record-type validator-activation \
  --config /etc/korenet/validator.toml \
  --output /evidence/deployment/chain-activation-verify.json

# ---- Step 8: Seal deployment evidence bundle ----
korenet evidence seal \
  --input-dir /evidence/deployment/ \
  --lick-family "lick-family:${KN_ENV}:validator-operations:${HOSTNAME}" \
  --output /evidence/deployment/deployment-bundle.seal

echo "Deployment complete. Bundle: /evidence/deployment/deployment-bundle.seal"
```

### 5.2 Key Management Lifecycle Automation

Key management automation must cover three lifecycle events: initial provisioning, epoch rotation, and decommission zeroisation. The Engineer maintains the following automation script under version control and deploys it to the validator node.

```bash
#!/usr/bin/env bash
# key-lifecycle.sh — Sovereign key lifecycle automation for KoreChain validators
set -euo pipefail

ENV="${KN_ENV:?KN_ENV must be set}"
NODE_ID="${KN_NODE_ID:?KN_NODE_ID must be set}"
HSM_SLOT="${KN_HSM_SLOT:-0}"
EVIDENCE_DIR="/evidence/key-lifecycle"
LICK_FAMILY="lick-family:${ENV}:validator-operations:${NODE_ID}"

provision_root_key() {
  local DIR="${EVIDENCE_DIR}/provision"
  mkdir -p "${DIR}"
  korenet validator hsm provision \
    --slot "${HSM_SLOT}" \
    --label "vn-root-${NODE_ID}" \
    --algorithm RSA-4096 \
    --output "${DIR}/root.cert"
  korenet validator hsm verify \
    --slot "${HSM_SLOT}" \
    --cert "${DIR}/root.cert" \
    --ca-bundle /etc/korenet/sovereign-ca.bundle \
    --output "${DIR}/verify.json"
  korenet evidence seal \
    --input-dir "${DIR}/" \
    --lick-family "${LICK_FAMILY}" \
    --output "${DIR}/provision-bundle.seal"
  echo "Root key provisioned and sealed: ${DIR}/provision-bundle.seal"
}

rotate_epoch_key() {
  local EPOCH
  EPOCH=$(korenet chain epoch current)
  local DIR="${EVIDENCE_DIR}/epoch-${EPOCH}"
  mkdir -p "${DIR}"
  korenet validator epoch rotate \
    --slot "${HSM_SLOT}" \
    --epoch "${EPOCH}" \
    --sign-with root \
    --output "${DIR}/epoch-key.receipt"
  korenet chain anchor \
    --record-type epoch-key-rotation \
    --epoch "${EPOCH}" \
    --receipt "${DIR}/epoch-key.receipt" \
    --output "${DIR}/anchor.json"
  # Verify anchor within SLO
  sleep 15
  ANCHORED=$(jq -r '.anchored' "${DIR}/anchor.json")
  if [ "${ANCHORED}" != "true" ]; then
    echo "ANCHOR SLO BREACH for epoch ${EPOCH}" >&2
    korenet sentinel case open \
      --persona-ref "$(cat /etc/korenet/persona-ref)" \
      --reason "ANCHOR_SLO_BREACH_EPOCH_ROTATION" \
      --evidence "${DIR}/" \
      --output "${DIR}/sentinel-slo-breach.json"
    exit 1
  fi
  korenet evidence seal \
    --input-dir "${DIR}/" \
    --lick-family "${LICK_FAMILY}" \
    --output "${DIR}/epoch-bundle.seal"
  echo "Epoch ${EPOCH} key rotated and sealed: ${DIR}/epoch-bundle.seal"
}

zeroize_operational_key() {
  local EPOCH="${1:?epoch argument required}"
  local DIR="${EVIDENCE_DIR}/epoch-${EPOCH}/close"
  mkdir -p "${DIR}"
  korenet validator hsm zeroize \
    --slot "${HSM_SLOT}" \
    --key-label "vn-op-${NODE_ID}-${EPOCH}" \
    --output "${DIR}/zeroize.receipt"
  korenet evidence seal \
    --input-dir "${DIR}/" \
    --lick-family "${LICK_FAMILY}" \
    --output "${DIR}/close-bundle.seal"
  echo "Operational key for epoch ${EPOCH} zeroized: ${DIR}/close-bundle.seal"
}

case "${1:-help}" in
  provision)           provision_root_key ;;
  rotate)              rotate_epoch_key ;;
  zeroize)             zeroize_operational_key "${2:-}" ;;
  *) echo "Usage: $0 {provision|rotate|zeroize <epoch>}" && exit 1 ;;
esac
```

### 5.3 Quorum Software Configuration

BFT quorum configuration must be validated before each epoch boundary. The Engineer maintains a quorum configuration document under version control and applies it via the mesh configuration endpoint. The quorum configuration document must be countersigned by the Lead Faculty at each epoch if the validator set changes.

```json
{
  "quorum_config_version": "2",
  "epoch": "<current_epoch>",
  "effective_at": "<epoch_boundary_timestamp>",
  "validators": [
    {
      "node_id": "vn:<org>:node-01",
      "epoch_key_cert": "<cert_sha256>",
      "status": "active",
      "dossier_epoch": "<current_epoch>"
    },
    {
      "node_id": "vn:<org>:node-02",
      "epoch_key_cert": "<cert_sha256>",
      "status": "active",
      "dossier_epoch": "<current_epoch>"
    },
    {
      "node_id": "vn:<org>:node-03",
      "epoch_key_cert": "<cert_sha256>",
      "status": "active",
      "dossier_epoch": "<current_epoch>"
    }
  ],
  "threshold": 2,
  "gossip_fanout": 5,
  "attestation_ttl_ms": 5000,
  "signed_by": "<lead-faculty-persona>",
  "signature_algorithm": "RSA-4096"
}
```

The `threshold` field must equal the ceiling of two-thirds of the active validator count plus one. Engineers must recompute the threshold whenever a validator is added, removed, halted, or frozen. A quorum configuration applied with an incorrect threshold is a slashable event.

```bash
# Apply updated quorum configuration
korenet mesh quorum apply \
  --config /etc/korenet/quorum-config.json \
  --epoch "$(korenet chain epoch current)" \
  --dry-run \
  --output /evidence/quorum/apply-dryrun.json

# Verify dry-run output shows correct threshold
jq '.threshold_computed == .threshold_configured' /evidence/quorum/apply-dryrun.json

# Apply for real
korenet mesh quorum apply \
  --config /etc/korenet/quorum-config.json \
  --epoch "$(korenet chain epoch current)" \
  --output /evidence/quorum/apply.json
```

### 5.4 Monitoring Setup — Observability Integration

The Engineer configures two mandatory monitoring integrations: the DriftScore handler and the QuestLedger handler. These integrations are part of the `STAGE_OBSERVABILITY` genesis stage and must be verified before the validator is activated.

```toml
[observability]
endpoint = "https://obs.<env>.validator-operations.kore.net"
push_interval_s = 10
drift_score_alert_threshold = 0.05
quest_ledger_alert_on_open = true
bond_signal_interval_s = 900

[metrics]
enabled = true
port = 9100
labels = { env = "<env>", node_id = "<node_id>", corridor = "validator-operations" }

[alerting]
pagerduty_routing_key_env = "KN_PD_KEY"
alert_on_drift_score_breach = true
alert_on_anchor_slo_breach = true
alert_on_quorum_below_threshold = true
alert_on_bond_lapse = true
```

Key metrics the Engineer monitors continuously:

| Metric | Alert threshold | Implication if breached |
|---|---|---|
| `validator.drift_score` | > 0.05 | Approaching `SL-004` condition |
| `attestation.propagation_latency_p99_ms` | > 2000 | Quorum convergence at risk |
| `anchor.slo_breach_count` | > 0 | Evidence integrity at risk |
| `quorum.live_peer_count` | < threshold | Liveness at risk |
| `bond.last_anchor_age_s` | > 900 | Bond lapse; immediate escalation |
| `epoch.key_rotate_pending` | true at epoch-5m | Key rotation overdue |
| `slashing.open_case_count` | > 0 | Requires immediate response |
| `dsguard.db_integrity_ok` | false | DoubleSignGuard corruption; halt immediately |

```bash
# Verify observability integration is active
korenet obs verify \
  --node-id "$(cat /etc/korenet/node-id)" \
  --check drift-score \
  --check quest-ledger \
  --check bond-signal \
  --output /evidence/obs/obs-verify.json
```

### 5.5 Replay-Safe Validator Event Handling

Replay safety is mandatory for all validator event handlers. An event handler that is not idempotent risks producing duplicate slashing reports, duplicate anchor submissions, or duplicate dossier entries if the delivery mechanism delivers the event more than once.

The Engineer implements replay safety using the sovereign deduplication pattern:

```python
"""replay_safe_handler.py — Sovereign replay-safe event handler for validator operations."""
from korenet.sdk import EventHandler, AnchorClient, SentinelClient
from korenet.sdk.dedup import IdempotencyGuard

guard = IdempotencyGuard(
    store_path="/var/lib/korenet/dedup-db",
    ttl_seconds=86400,  # 24-hour deduplication window
    algorithm="HMAC-SHA256",
)


class ValidatorEventHandler(EventHandler):
    """Idempotent handler for validator corridor events."""

    def __init__(self, anchor_client: AnchorClient, sentinel: SentinelClient) -> None:
        self.anchor = anchor_client
        self.sentinel = sentinel

    def handle(self, event: dict) -> None:
        """Handle a validator event; idempotent on replay."""
        event_id = event["event_id"]
        if guard.is_duplicate(event_id):
            # Idempotent path: event already processed; log and return
            return

        with guard.mark_processing(event_id):
            self._process(event)
            guard.mark_done(event_id)

    def _process(self, event: dict) -> None:
        """Internal processing; called exactly once per event_id."""
        anchor_result = self.anchor.submit(
            record_type=event["type"],
            payload=event,
        )
        if anchor_result.get("slo_breached"):
            self.sentinel.open_case(
                persona_ref=event["persona_ref"],
                reason="ANCHOR_SLO_BREACH",
                evidence_ref=anchor_result["anchor_tx_id"],
            )
```

The `IdempotencyGuard` uses `event_id` as the deduplication key. The 24-hour TTL ensures events are deduplicated within the gossip propagation window. The guard persists to durable storage so node restarts do not expose a deduplication gap. The HMAC-SHA256 algorithm satisfies the LICK floor requirement.

### 5.6 Circuit-Breaker Patterns for Validators

The Engineer implements circuit-breaker protection around the three external dependencies that validators rely upon: the KoreChain anchor endpoint, the Sentinel endpoint, and the mesh gossip channel.

```python
"""circuit_breaker.py — Circuit-breaker wrapper for validator external calls."""
from korenet.sdk.circuit_breaker import CircuitBreaker, CircuitState


anchor_breaker = CircuitBreaker(
    name="anchor-endpoint",
    failure_threshold=3,
    recovery_timeout_s=60,
    half_open_probe_count=1,
)

sentinel_breaker = CircuitBreaker(
    name="sentinel-endpoint",
    failure_threshold=5,
    recovery_timeout_s=120,
    half_open_probe_count=1,
)


def submit_anchor_with_breaker(record: dict, anchor_client, local_queue) -> dict | None:
    """Submit anchor with circuit-breaker and local queue fallback."""
    if anchor_breaker.state == CircuitState.OPEN:
        local_queue.enqueue(record)
        alert_ops("ANCHOR_CIRCUIT_OPEN", record["event_id"])
        # Check SLO from originating event timestamp
        age_s = (now_utc() - record["recorded_at"]).total_seconds()
        if age_s > 90:
            open_sentinel_case("ANCHOR_SLO_BREACH_HARD", record["event_id"])
        return None

    try:
        return anchor_breaker.call(anchor_client.submit, record)
    except Exception as exc:
        if anchor_breaker.state == CircuitState.OPEN:
            alert_ops("ANCHOR_CIRCUIT_TRIPPED", str(exc))
        raise
```

When the anchor circuit is open, the Engineer drains the local queue on circuit recovery. All queued records that exceed the SLO hard limit of 90 seconds from the originating event are escalated to Sentinel as `ANCHOR_SLO_BREACH` regardless of circuit state.

### 5.7 Integration Testing Methodology

Integration tests for the Validator Operations track must cover the following test categories:

| Test category | Coverage target | Evidence produced |
|---|---|---|
| GenesisPipeline happy path | All 5 stages complete successfully | Stage certificates, activation anchor |
| GenesisPipeline stage failure | Each stage can fail and is correctly recorded | Failure record, no downstream advancement |
| EpochRotation boundary | Key rotation completes within SLO | Epoch key receipt, anchor confirmation |
| BFTQuorum threshold enforcement | Quorum below threshold blocks progress | Liveness halt, incident record |
| DoubleSignGuard detection | Simulated double-sign is halted and reported | Guard intercept log, SL-001 report |
| AttestationGossip propagation | Attestations reach all peers within 2 seconds | Propagation latency metrics |
| SlashingLedger append | Slashing event is correctly recorded and anchored | Slashing record, anchor reference |
| ConsensusReplay determinism | Replay of known attestation sequence produces known result | Replay output JSON |
| Anchor SLO breach handling | SLO breach triggers alert and queuing | Alert record, queue dump |
| Bond signal continuity | Bond anchors appear on chain every 15 minutes | Bond anchor log |
| TransactionState FROZEN=12 handling | FROZEN record halts all operations | Halt log, incident record |
| SafetyLivenessPair verification | Epoch boundary produces both invariants true | Replay verify JSON |

```bash
# Run the full integration test suite against the sandbox corridor
korenet test integration \
  --suite validator-operations \
  --env sandbox \
  --config /etc/korenet/validator.toml \
  --evidence-dir /evidence/integration-test \
  --report-format json \
  --output /evidence/integration-test/report.json

# Verify all pass criteria
korenet test verify \
  --report /evidence/integration-test/report.json \
  --require-all-pass \
  --output /evidence/integration-test/verification.json

# Seal integration test evidence
korenet evidence seal \
  --input-dir /evidence/integration-test/ \
  --lick-family "lick-family:${KN_ENV}:validator-operations:${HOSTNAME}" \
  --output /evidence/integration-test/test-bundle.seal
```

### 5.8 Performance Profiling for Validator Throughput

The Engineer profiles validator throughput at three points: epoch boundary transition, steady-state attestation processing, and ConsensusReplay under load. Profiling is mandatory after each new deployment and quarterly thereafter.

```bash
# Epoch boundary transition profiling
korenet perf profile \
  --target epoch-rotation \
  --duration-s 300 \
  --sample-interval-ms 100 \
  --output /evidence/perf/epoch-rotation-profile.json

# Steady-state attestation profiling
korenet perf profile \
  --target attestation-processing \
  --duration-s 600 \
  --sample-interval-ms 50 \
  --output /evidence/perf/attestation-profile.json

# ConsensusReplay throughput
korenet perf profile \
  --target consensus-replay \
  --attestation-count 10000 \
  --output /evidence/perf/replay-profile.json
```

Engineer throughput targets:

| Metric | Target | Degraded threshold | Alert threshold |
|---|---|---|---|
| Attestation processing rate | 500 / second | < 400 / second | < 300 / second |
| Epoch rotation duration | < 30 seconds | > 45 seconds | > 75 seconds |
| ConsensusReplay throughput | 10,000 attestations / minute | < 8,000 | < 5,000 |
| Anchor submission latency p99 | < 2 seconds | > 5 seconds | > 10 seconds |
| DoubleSignGuard db write latency p99 | < 50 ms | > 100 ms | > 200 ms |
| Gossip propagation p99 | < 2000 ms | > 3000 ms | > 5000 ms |

```bash
# Verify throughput targets from profiling report
jq '{
  attestation_rate_ok: (.attestation_rate >= 500),
  epoch_rotation_ok: (.epoch_rotation_s <= 30),
  replay_throughput_ok: (.replay_per_min >= 10000),
  anchor_latency_ok: (.anchor_p99_s <= 2)
}' /evidence/perf/attestation-profile.json
```

## 6. Compliance Obligations per Regulatory Anchor

### 6.1 BIS Principles for Financial Market Infrastructures

| Obligation | Engineer action | Evidence |
|---|---|---|
| Operational risk management | Circuit-breaker and replay-safe handlers deployed | Circuit-breaker config, handler unit tests |
| Participant requirements | ValidatorDossier current at each epoch | Dossier receipts in evidence store |
| Tiered participation | BFT threshold enforced; halt if below | Quorum config, halt log |
| Incident reporting | SL-code reports submitted within SLO | Slashing reports, Sentinel case refs |
| Record-keeping | All evidence retained seven years | Evidence store policy config |
| Credit risk controls | FROZEN=12 records not released without Board countersign | Board thaw authorisation records |

### 6.2 MAS Notice PSN02 (PT & DPT operators)

| Obligation | Engineer action | Evidence |
|---|---|---|
| Technology risk management | HSM key custody; no key export | HSM provision log, custody declaration |
| Business continuity | ConsensusReplay deployed; epoch logs retained | Replay config, log retention config |
| Incident notification | Sentinel case opened within SLO on any slashing event | Sentinel case records |
| Audit trails | All API interactions LICK-signed and anchored | Anchor records, LICK family config |
| Key management | Epoch key rotation and zeroisation documented | Key lifecycle receipts |

### 6.3 ISO/IEC 27035 (Incident management)

| Phase | Engineer obligation | Trigger |
|---|---|---|
| Detection | Monitor all eight alert metrics | Threshold breach |
| Triage | Open Sentinel case; classify SL-code | Within 15 minutes of detection |
| Containment | Halt affected validator; freeze further signing | Immediate on detection |
| Investigation | Run ConsensusReplay for affected epoch | Within 1 hour of containment |
| Recovery | Resume only after quorum confirmation | Post-investigation |
| Post-incident | Produce and submit incident dossier | Within 24 hours |

### 6.4 SOC 2 Type II

| Control category | Engineer obligation | Evidence |
|---|---|---|
| Availability | SLO monitoring; drift-score alerting | Monitoring config, alert records |
| Confidentiality | HSM key custody; no plaintext key material | HSM logs, key lifecycle records |
| Processing integrity | Deduplication guard; idempotent handlers | Guard config, dedup-db retention |
| Change management | Quorum config versioned under change control | Version-controlled config artefacts |
| Incident response | ISO/IEC 27035 procedure followed | Incident dossiers |

### 6.5 IOSCO Principles for oversight of ETN/ETP markets

| Principle | Engineer relevance | Engineer action |
|---|---|---|
| Governance | Validator Dossier maintenance | Refresh dossier at each epoch |
| Risk management | Slashing condition monitoring | Monitor all SL-codes |
| Transparency | Evidence anchoring on public KoreChain | Anchor all validator events |
| Auditability | ConsensusReplay deterministic tool available | Verify replay at each epoch close |
| Operational resilience | DoubleSignGuard and circuit-breaker active | Guard and breaker config records |

## 7. Engineer Role Obligations

| Obligation | Frequency | Delegation allowed | Evidence required |
|---|---|---|---|
| Validator node deployment and commissioning | Per deployment | No | Deployment evidence bundle |
| HSM root key provisioning and verification | Per node lifecycle | No | HSM provision log, verify JSON |
| Epoch key rotation | Per epoch boundary | No | Epoch key receipt, anchor reference |
| Operational key zeroisation | Per epoch close | No | Zeroisation receipt, sealed bundle |
| Quorum configuration update | Per validator set change | With Lead Faculty countersign | Versioned config artefact, update record |
| Dossier submission and refresh | Per epoch boundary | No | Dossier receipt with epoch reference |
| DoubleSignGuard db verification | Daily | No | DB verify JSON |
| Monitoring and alerting configuration | Per deployment; reviewed quarterly | No | Monitoring config, alert test record |
| Integration test execution | Per deployment; after each config change | No | Test report, verification JSON |
| Performance profiling | Quarterly; after throughput events | No | Profiling report |
| Incident response — halt and report | On any SL-code detection | No | Halt log, SL-code report, Sentinel case |
| ConsensusReplay at epoch close | Per epoch boundary | No | Replay output JSON |
| SafetyLivenessPair verification | Per epoch boundary | No | Replay verify JSON |
| Bond of Honour re-attestation | Annual abbreviated; 24-month full | No | Bond re-attestation record |
| Evidence archival — seven-year store | Continuous | No | Archive transfer receipts |
| TransactionState FROZEN=12 response | On detection | No | Halt log, Board thaw authorisation |

## 8. Failure-Mode-to-Implementation-Fix Matrix

| Failure mode | Observed symptom | Root cause category | Implementation fix | Evidence artefact |
|---|---|---|---|---|
| Genesis pipeline stall at `STAGE_KEY_PROVISION` | `genesis.advance` returns `STAGE_FAILED` | HSM slot misconfigured or pin missing | Re-provision HSM with correct slot and pin; re-submit from `STAGE_IDENTITY` | Stage failure record, new provision log |
| Anchor SLO breach | `anchor.slo_breach_count` metric alerts | Network latency to KoreChain anchor endpoint | Enable anchor queuing; circuit-breaker; verify endpoint health | Breach alert record, queue drain log |
| DoubleSignGuard false-positive halt | Node halts without actual double-sign | Clock drift causes duplicate (height, view) tuple | NTP re-sync; clear signing-db entry for affected tuple after Board approval | Guard log, NTP sync record, Board approval |
| BFTQuorum below threshold | `quorum.live_peer_count` below threshold | Validator offline or FROZEN=12 | Restore or replace offline validator; obtain Board countersign for FROZEN=12 thaw | Incident dossier, quorum restore log |
| AttestationGossip high latency | `attestation.propagation_latency_p99_ms` > 2000 | Mesh peer connectivity degraded | Expand bootstrap peer list; increase gossip fanout; diagnose network path | Mesh connectivity log, fanout config change |
| Epoch key rotation not completed | `epoch.key_rotate_pending` still true after boundary | Automation script failure or HSM unavailable | Re-run key lifecycle script; verify HSM health; manually complete rotation within SLO | Rotation log, HSM health check |
| SlashingLedger record missing anchor | `slashingledger.anchor_pending = true` | Anchor submission rejected by KoreChain | Re-submit anchor; escalate to Sovereign Auditor if record > 48 hours old | Re-submission log, escalation dossier |
| Bond lapse — signal missing | `bond.last_anchor_age_s` > 900 | Bond automation script failed or node disconnected | Restart Bond signal process; submit manual Bond anchor; open `CASE_ELEVATED` | Bond restart log, manual anchor receipt |
| ConsensusReplay non-determinism | Replay output does not match expected hash | Attestation log corruption or out-of-order delivery | Restore attestation log from backup; re-run replay; report to Sovereign Auditor | Replay diff log, escalation record |
| DriftScore alert — high deviation | `validator.drift_score` > 0.05 | Block proposal rate deviation | Profile attestation processing; check for resource contention; re-tune gossip parameters | Profiling report, parameter change record |
| ValidatorDossier stale at epoch gate | `STAGE_QUORUM_ENROL` blocked | Dossier not refreshed before gate | Refresh dossier; obtain Legal Entity Officer countersign; re-submit | Dossier refresh receipt, gate clearance log |
| TransactionState FROZEN=12 on validator record | All operations on record rejected | Board or Sovereign Auditor freeze command | Halt all operations; open incident; obtain Board-countersigned thaw authorisation | Halt log, Board thaw authorisation |
| SafetyLivenessPair — liveness false at epoch close | Replay verify returns `"liveness": false` | Quorum failed to reach threshold in epoch | Investigate gossip propagation failure; run ConsensusReplay with extended log | Replay JSON, gossip probe log |
| DoubleSignGuard db corruption | `dsguard.db_integrity_ok = false` | Storage failure on signing-db path | Halt node immediately; restore signing-db from backup; verify integrity before restart | Guard halt log, db verify JSON |

## 9. Examination and Re-Attestation

### 9.1 Examination structure

The Engineer credential is assessed by four instruments:

1. Written examination — four sections, 200 marks, three hours.
2. Laboratory submission — evidence bundles from L-01 through L-10, graded per rubric.
3. Case defence viva — ten active cases from the casebook, twenty minutes per case.
4. Integration test review — candidate demonstrates a running integration test suite with evidence.

All four instruments must be passed independently. A fail in any single instrument constitutes a credential fail regardless of aggregate score.

### 9.2 Re-attestation cadence

Annual abbreviated re-attestation covers: updated quorum configuration exercises, an epoch rotation demonstration, and a slashing-condition tabletop. Full 24-month renewal covers all examination instruments. Re-attestation evidence must be submitted to the Academy Registrar within 30 days of the due date; late submission triggers a credential suspension.

### 9.3 Competence maintenance

Between re-attestations, the Engineer must maintain a production activity log demonstrating at least four validator lifecycle events per quarter. The log is submitted to the Lead Faculty at the annual abbreviated session and is a contributing factor in the re-attestation assessment. Events that qualify for the log include: epoch key rotations, quorum configuration updates, integration test executions, performance profiling runs, and incident response actions.
'''

(BASE / "02-handbook.md").write_text(HANDBOOK, encoding="utf-8")
lines = HANDBOOK.count("\n") + 1
print(f"02-handbook.md written: {lines} lines")
