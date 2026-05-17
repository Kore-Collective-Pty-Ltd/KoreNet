# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Student Handbook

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

`TransactionState FROZEN=12` indicates that the relevant transaction or validator record has been frozen by a sovereign command and must not be modified, re-queued, or released without a Board-countersigned thaw authorisation. An Engineer encountering `FROZEN=12` halts all operations on the affected record and raises an incident.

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
- **SafetyLivenessPair service surface.** Invariant pair observed on every block proposal. Safety ensures that no two validators sign conflicting blocks in the same epoch; liveness ensures that the quorum makes progress.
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

- `GET /v1/validator-operations/korechain_validators/status` — returns current validator state and epoch
- `GET /v1/validator-operations/korechain_validators/evidence/{id}` — returns the signed evidence record for a given operation identifier
- `POST /v1/validator-operations/korechain_validators/genesis/init` — initialises the genesis pipeline for a new validator candidate
- `POST /v1/validator-operations/korechain_validators/genesis/advance` — advances a validator through the next pipeline stage gate
- `GET /v1/validator-operations/korechain_validators/epoch/current` — returns the current epoch number and validator set commitment hash
- `POST /v1/validator-operations/korechain_validators/replay/submit` — submits attestation sequence for deterministic replay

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

The `anchor_slo_warn_s` parameter triggers an internal warning log at 75 seconds; `anchor_slo_hard_s` triggers a circuit-breaker halt at 90 seconds. Engineers must not raise `anchor_slo_hard_s` above 90 without a recorded Board waiver. The `epoch_poll_interval_s` governs how frequently the node polls for epoch boundary events; 15 seconds is the sovereign default and aligns with the KoreChain block cadence.

Stage gating in `GenesisPipeline` is enforced as follows. Each stage gate returns a signed gate certificate that must be preserved alongside the validator node record. The pipeline stages are:

1. `STAGE_IDENTITY` — the validator entity is verified against the ValidatorDossier.
2. `STAGE_KEY_PROVISION` — the HSM-resident root key is verified; the epoch key and operational key are derived.
3. `STAGE_QUORUM_ENROL` — the validator is enrolled into the BFT quorum for the next epoch.
4. `STAGE_OBSERVABILITY` — DriftScore and QuestLedger handles are provisioned.
5. `STAGE_ACTIVATED` — the validator is marked active and its set-commitment hash is written to KoreChain.

A validator node that fails `STAGE_KEY_PROVISION` must not proceed. The Engineer re-triggers HSM provisioning with a new slot assignment and re-submits from stage one. All intermediate failure records are retained.

### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is the sovereign ledger infrastructure that records validator state, key hierarchies, slashing events, and finality certificates. Its charter within the Validator Operations track is to provide an immutable, attributable, and auditor-accessible record of every sovereign action taken by or against a validator.

Within the track the Engineer interacts with `KoreChain` in two principal modes: as a writer (submitting anchor transactions) and as a reader (verifying that submitted anchors have finalised and retrieving evidence for audit or replay).

#### 4.2.2 ValidatorKeyHierarchy

`ValidatorKeyHierarchy` is the Root/Epoch/Operational key tree with HSM custody. Its structure is:

- **Root key** — generated in the HSM at node provisioning; never exported; used only to certify epoch keys.
- **Epoch key** — derived by the HSM at each epoch boundary; signs the epoch commitment submitted to KoreChain.
- **Operational key** — derived by the HSM within the epoch; signs individual attestations and block proposals.

The key hierarchy is recorded on KoreChain at each epoch rotation. A broken chain of custody — any missing derivation record, any unsigned epoch commitment, or any operational key used without a valid epoch parent — constitutes a slashable offence and is recorded in the `SlashingLedger`.

Engineer obligations for key management:

1. Provision the HSM before presenting the validator to the genesis pipeline.
2. Verify the root key certificate against the sovereign certificate authority after provisioning.
3. Confirm epoch key derivation at each epoch boundary via `POST /v1/validator-operations/epoch/key-rotate`.
4. Archive the epoch key commitment receipt to the seven-year evidence store immediately after derivation.
5. Destroy operational keys at epoch close via HSM zeroisation command; record the zeroisation receipt.

```bash
# Provision the HSM root key
korenet validator hsm provision \
  --slot 0 \
  --label "vn-root-<instance>" \
  --algorithm RSA-4096 \
  --output /secure/vn-root-<instance>.cert

# Verify the root key certificate
korenet validator hsm verify \
  --slot 0 \
  --cert /secure/vn-root-<instance>.cert \
  --ca-bundle /etc/korenet/sovereign-ca.bundle

# Rotate epoch key at boundary
korenet validator epoch rotate \
  --slot 0 \
  --epoch $(korenet chain epoch current) \
  --sign-with root \
  --output /secure/epoch-key-<epoch>.receipt
```

#### 4.2.3 SlashingLedger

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

#### 4.2.4 ValidatorDossier

`ValidatorDossier` is the canonical dossier covering legal entity, custody, insurance, and operational declarations for each validator. The Engineer is responsible for:

1. Creating the initial dossier via `POST /v1/validator-operations/dossier/submit`.
2. Refreshing the dossier at each epoch boundary or upon any change to the covered declarations.
3. Ensuring the dossier is countersigned by the Legal Entity Officer before each epoch gate at `STAGE_QUORUM_ENROL`.
4. Archiving each dossier version to the seven-year evidence store with the epoch reference.

A dossier that is stale at epoch enrolment blocks the validator from advancing through `STAGE_QUORUM_ENROL` and triggers a `SL-005` warning. If not remediated within the epoch window, it escalates to a full slashing event.

### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh` is the peer transport layer for the Validator Operations track. It carries attestations, block proposals, epoch boundary signals, and gossip between validators. The Engineer is responsible for configuring, monitoring, and maintaining the mesh connections that underpin BFT quorum operation.

The KoreMesh configuration governs peer discovery, attestation routing, and the gossip channel parameters for `AttestationGossip`. Any misconfiguration that degrades mesh connectivity below the BFT quorum threshold is a slashable event under `SL-004`.

#### 4.3.2 BFTQuorum

`BFTQuorum` enforces the threshold signature rule per epoch. The quorum threshold is the ceiling function of two-thirds of the total validator count plus one. The Engineer must understand this threshold in operational terms:

- With 10 validators: threshold = 7.
- With 19 validators: threshold = 13.
- With 100 validators: threshold = 67.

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

The `gossip_fanout` of 5 means each node forwards each attestation to five random peers. At 15 validators with fanout 5, attestation propagation reaches all live nodes within approximately 3 gossip rounds (1.5 seconds at 500 ms interval). Engineers must verify that observed propagation times remain within 2 seconds at all epoch boundaries.

#### 4.3.3 DoubleSignGuard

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

`halt_on_detect = true` is mandatory in production. An Engineer who sets this to `false` without a recorded Board waiver is in violation of the sovereign doctrine and may be subject to Bond forfeiture proceedings.

#### 4.3.4 AttestationGossip

`AttestationGossip` is the peer gossip channel carrying attestations across the mesh. The Engineer configures the gossip channel parameters to ensure attestations propagate to all quorum members within the epoch window. Attestations that do not reach the required count by the end of the gossip window are treated as missing and counted against `SL-004`.

Engineer monitoring obligations for `AttestationGossip`:

1. Monitor `attestation.propagation_latency_p99` in the observability dashboard; alert threshold is 2000 ms.
2. Monitor `attestation.missing_count_per_epoch`; alert threshold is 1 per epoch.
3. Monitor `mesh.peer_connectivity`; alert threshold is fewer than `threshold` live peers.

#### 4.3.5 SafetyLivenessPair

`SafetyLivenessPair` is the invariant pair observed on every block proposal. The Engineer verifies the pair at each epoch boundary using the `ConsensusReplay` tool:

```bash
korenet validator replay verify \
  --epoch <epoch_id> \
  --attestation-log /var/lib/korenet/attestations/epoch-<epoch_id>.log \
  --expect-safety \
  --expect-liveness \
  --output /evidence/replay/epoch-<epoch_id>-verify.json
```

The output JSON must contain `"safety": true` and `"liveness": true`. Any epoch boundary verification that does not produce both must be reported as an incident.

## 5. Implementation Patterns

### 5.1 Validator Node Deployment — Command Sequence

A complete validator node deployment follows the sequence below. Engineers must execute each step in order and preserve the output of each step as evidence.

```bash
# Step 1: Pre-deployment environment check
korenet env check \
  --env <deployment-env> \
  --required-tools hsm-client,korenet-cli,mesh-probe \
  --output /evidence/deployment/env-check.json

# Step 2: HSM provisioning
korenet validator hsm provision \
  --slot 0 \
  --label "vn-root-$(hostname)" \
  --algorithm RSA-4096 \
  --output /evidence/deployment/hsm-root.cert

# Step 3: Validator node configuration
cat > /etc/korenet/validator.toml << EOF
[validator]
node_id = "vn:$(cat /etc/korenet/org-id):$(hostname)"
lick_family = "lick-family:$(cat /etc/korenet/env):validator-operations:$(hostname)"
hsm_slot = 0
hsm_pin_env = "KN_HSM_PIN"
genesis_endpoint = "https://gw.$(cat /etc/korenet/env).validator-operations.kore.net/v1/validator-operations/korechain_validators/genesis"
epoch_poll_interval_s = 15
anchor_slo_warn_s = 75
anchor_slo_hard_s = 90

[double_sign_guard]
db_path = "/var/lib/korenet/signing-db"
db_sync = "fdatasync"
halt_on_detect = true
report_endpoint = "https://gw.$(cat /etc/korenet/env).validator-operations.kore.net/v1/validator-operations/slashing/report"

[mesh]
bootstrap_peers = ["peer1.$(cat /etc/korenet/env).mesh.kore.net:9000", "peer2.$(cat /etc/korenet/env).mesh.kore.net:9000"]
gossip_fanout = 5
gossip_interval_ms = 500
attestation_buffer_size = 1024
EOF

# Step 4: Dossier submission
korenet validator dossier submit \
  --config /etc/korenet/validator.toml \
  --dossier /etc/korenet/validator-dossier.json \
  --sign-with /secure/vn-root-$(hostname).cert \
  --output /evidence/deployment/dossier-receipt.json

# Step 5: Genesis pipeline — Stage 1: Identity
korenet validator genesis advance \
  --stage STAGE_IDENTITY \
  --dossier-receipt /evidence/deployment/dossier-receipt.json \
  --output /evidence/deployment/stage-identity.cert

# Step 6: Genesis pipeline — Stage 2: Key Provision
korenet validator genesis advance \
  --stage STAGE_KEY_PROVISION \
  --hsm-slot 0 \
  --output /evidence/deployment/stage-key-provision.cert

# Step 7: Genesis pipeline — Stage 3: Quorum Enrol
korenet validator genesis advance \
  --stage STAGE_QUORUM_ENROL \
  --dossier-receipt /evidence/deployment/dossier-receipt.json \
  --output /evidence/deployment/stage-quorum-enrol.cert

# Step 8: Genesis pipeline — Stage 4: Observability
korenet validator genesis advance \
  --stage STAGE_OBSERVABILITY \
  --obs-endpoint "https://obs.$(cat /etc/korenet/env).validator-operations.kore.net" \
  --output /evidence/deployment/stage-observability.cert

# Step 9: Genesis pipeline — Stage 5: Activate
korenet validator genesis advance \
  --stage STAGE_ACTIVATED \
  --output /evidence/deployment/stage-activated.cert

# Step 10: Verify activation on KoreChain
korenet chain verify \
  --record-type validator-activation \
  --node-id "vn:$(cat /etc/korenet/org-id):$(hostname)" \
  --output /evidence/deployment/chain-verify.json

# Step 11: Seal deployment evidence bundle
korenet evidence seal \
  --input-dir /evidence/deployment/ \
  --lick-family "lick-family:$(cat /etc/korenet/env):validator-operations:$(hostname)" \
  --output /evidence/deployment/deployment-bundle.seal
```

### 5.2 Key Management Lifecycle Automation

Key management automation must cover three lifecycle events: initial provisioning, epoch rotation, and decommission zeroisation.

```bash
#!/usr/bin/env bash
# key-lifecycle.sh — Sovereign key lifecycle automation for KoreChain validators

set -euo pipefail

ENV="${KN_ENV:?KN_ENV must be set}"
NODE_ID="${KN_NODE_ID:?KN_NODE_ID must be set}"
HSM_SLOT="${KN_HSM_SLOT:-0}"
EVIDENCE_DIR="/evidence/key-lifecycle"

function provision_root_key() {
  mkdir -p "${EVIDENCE_DIR}/provision"
  korenet validator hsm provision \
    --slot "${HSM_SLOT}" \
    --label "vn-root-${NODE_ID}" \
    --algorithm RSA-4096 \
    --output "${EVIDENCE_DIR}/provision/root.cert" 2>&1 | tee "${EVIDENCE_DIR}/provision/provision.log"
  korenet validator hsm verify \
    --slot "${HSM_SLOT}" \
    --cert "${EVIDENCE_DIR}/provision/root.cert" \
    --ca-bundle /etc/korenet/sovereign-ca.bundle \
    --output "${EVIDENCE_DIR}/provision/verify.json"
}

function rotate_epoch_key() {
  local EPOCH
  EPOCH=$(korenet chain epoch current)
  mkdir -p "${EVIDENCE_DIR}/epoch-${EPOCH}"
  korenet validator epoch rotate \
    --slot "${HSM_SLOT}" \
    --epoch "${EPOCH}" \
    --sign-with root \
    --output "${EVIDENCE_DIR}/epoch-${EPOCH}/epoch-key.receipt" 2>&1 | tee "${EVIDENCE_DIR}/epoch-${EPOCH}/rotate.log"
  korenet chain anchor \
    --record-type epoch-key-rotation \
    --epoch "${EPOCH}" \
    --receipt "${EVIDENCE_DIR}/epoch-${EPOCH}/epoch-key.receipt" \
    --output "${EVIDENCE_DIR}/epoch-${EPOCH}/anchor.json"
}

function zeroize_operational_key() {
  local EPOCH
  EPOCH=$(korenet chain epoch current)
  mkdir -p "${EVIDENCE_DIR}/epoch-${EPOCH}/close"
  korenet validator hsm zeroize \
    --slot "${HSM_SLOT}" \
    --key-label "vn-op-${NODE_ID}-${EPOCH}" \
    --output "${EVIDENCE_DIR}/epoch-${EPOCH}/close/zeroize.receipt" 2>&1 | tee "${EVIDENCE_DIR}/epoch-${EPOCH}/close/zeroize.log"
  korenet evidence seal \
    --input-dir "${EVIDENCE_DIR}/epoch-${EPOCH}/close/" \
    --lick-family "lick-family:${ENV}:validator-operations:${NODE_ID}" \
    --output "${EVIDENCE_DIR}/epoch-${EPOCH}/close/close-bundle.seal"
}

case "${1:-help}" in
  provision) provision_root_key ;;
  rotate)    rotate_epoch_key ;;
  zeroize)   zeroize_operational_key ;;
  *) echo "Usage: $0 {provision|rotate|zeroize}" && exit 1 ;;
esac
```

### 5.3 Quorum Software Configuration

BFT quorum configuration must be validated before each epoch boundary. The Engineer maintains a quorum configuration document under version control and applies it via the mesh configuration endpoint.

```json
{
  "quorum_config_version": "2",
  "epoch": "<current_epoch>",
  "validators": [
    {"node_id": "vn:<org>:node-01", "epoch_key_cert": "<cert_hash>", "status": "active"},
    {"node_id": "vn:<org>:node-02", "epoch_key_cert": "<cert_hash>", "status": "active"},
    {"node_id": "vn:<org>:node-03", "epoch_key_cert": "<cert_hash>", "status": "active"}
  ],
  "threshold": 2,
  "gossip_fanout": 5,
  "attestation_ttl_ms": 5000
}
```

The `threshold` field must equal the ceiling of two-thirds of the active validator count plus one. Engineers must recompute the threshold whenever a validator is added, removed, halted, or frozen. A quorum configuration applied with an incorrect threshold is a slashable event.

### 5.4 Monitoring Setup — Observability Integration

The Engineer configures two mandatory monitoring integrations: the DriftScore handler and the QuestLedger handler.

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
```

The `drift_score_alert_threshold` of 0.05 means the node raises an alert if its block proposal rate deviates from the expected rate by more than 5%. The `bond_signal_interval_s` of 900 seconds (15 minutes) governs the KoreChain Bond anchor cadence; any interval exceeding 15 minutes constitutes a Bond lapse.

Key metrics the Engineer monitors:

| Metric | Alert threshold | Implication if breached |
|---|---|---|
| `validator.drift_score` | > 0.05 | Approaching `SL-004` condition |
| `attestation.propagation_latency_p99_ms` | > 2000 | Quorum convergence at risk |
| `anchor.slo_breach_count` | > 0 | Evidence integrity at risk |
| `quorum.live_peer_count` | < threshold | Liveness at risk |
| `bond.last_anchor_age_s` | > 900 | Bond lapse; immediate escalation |
| `epoch.key_rotate_pending` | true at epoch-5m | Key rotation overdue |
| `slashing.open_case_count` | > 0 | Requires immediate response |

### 5.5 Replay-Safe Validator Event Handling

Replay safety is mandatory for all validator event handlers. An event handler that is not idempotent risks producing duplicate slashing reports, duplicate anchor submissions, or duplicate dossier entries if the KoreChain delivery guarantee delivers the event more than once.

The Engineer implements replay safety using the sovereign deduplication pattern:

```python
from korenet.sdk import EventHandler, AnchorClient, SentinelClient
from korenet.sdk.dedup import IdempotencyGuard

guard = IdempotencyGuard(
    store_path="/var/lib/korenet/dedup-db",
    ttl_seconds=86400,  # 24-hour deduplication window
)

class ValidatorEventHandler(EventHandler):
    def __init__(self, anchor_client: AnchorClient, sentinel: SentinelClient):
        self.anchor = anchor_client
        self.sentinel = sentinel

    def handle(self, event: dict) -> None:
        event_id = event["event_id"]
        if guard.is_duplicate(event_id):
            # Idempotent: log and return without re-processing
            return

        with guard.mark_processing(event_id):
            self._process(event)
            guard.mark_done(event_id)

    def _process(self, event: dict) -> None:
        # Submit anchor first; anchor_tx_id is the evidence anchor
        anchor_result = self.anchor.submit(
            record_type=event["type"],
            payload=event,
        )
        # Raise sentinel case if anchor SLO breach detected
        if anchor_result.get("slo_breached"):
            self.sentinel.open_case(
                persona_ref=event["persona_ref"],
                reason="ANCHOR_SLO_BREACH",
                evidence_ref=anchor_result["anchor_tx_id"],
            )
```

The `IdempotencyGuard` uses the `event_id` as the deduplication key. The 24-hour TTL ensures that events are deduplicated within the gossip propagation window. The guard persists to durable storage so that a node restart does not expose a gap in deduplication.

### 5.6 Circuit-Breaker Patterns for Validators

The Engineer implements circuit-breaker protection around the three external dependencies that validators rely upon: the KoreChain anchor endpoint, the Sentinel endpoint, and the mesh gossip channel.

```python
from korenet.sdk.circuit_breaker import CircuitBreaker, CircuitState

anchor_breaker = CircuitBreaker(
    name="anchor-endpoint",
    failure_threshold=3,
    recovery_timeout_s=60,
    half_open_probe_count=1,
)

def submit_anchor_with_breaker(record):
    if anchor_breaker.state == CircuitState.OPEN:
        # Queue the record for retry; raise internal alert
        queue_for_retry(record)
        alert_ops("ANCHOR_CIRCUIT_OPEN", record["event_id"])
        return None

    try:
        result = anchor_breaker.call(anchor_client.submit, record)
        return result
    except Exception as exc:
        if anchor_breaker.state == CircuitState.OPEN:
            alert_ops("ANCHOR_CIRCUIT_TRIPPED", str(exc))
        raise
```

When the anchor circuit is open, the Engineer queues anchor submissions to a durable local queue. The queue is drained when the circuit recovers. All queued records that exceed the SLO hard limit (90 seconds from the originating event) are escalated to Sentinel as `ANCHOR_SLO_BREACH` regardless of circuit state.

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
```

### 5.8 Performance Profiling for Validator Throughput

The Engineer profiles validator throughput at three points: epoch boundary transition, steady-state attestation processing, and ConsensusReplay under load.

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

## 6. Compliance Obligations per Regulatory Anchor

### 6.1 BIS Principles for Financial Market Infrastructures

| Obligation | Engineer action | Evidence |
|---|---|---|
| Operational risk management | Deploy validators with circuit-breaker and replay-safe handlers | Circuit-breaker config, handler unit tests |
| Participant requirements | Maintain ValidatorDossier current at each epoch | Dossier receipts in evidence store |
| Tiered participation | Enforce BFT threshold; halt if below | Quorum config, halt log |
| Incident reporting | Submit SL-code reports within SLO | Slashing reports, Sentinel case refs |
| Record-keeping | Retain all evidence seven years | Evidence store policy config |

### 6.2 MAS Notice PSN02 (PT & DPT operators)

| Obligation | Engineer action | Evidence |
|---|---|---|
| Technology risk management | HSM key custody; no key export | HSM provision log, custody declaration |
| Business continuity | ConsensusReplay deployed; epoch logs retained | Replay config, log retention config |
| Incident notification | Sentinel case opened within SLO on any slashing event | Sentinel case records |
| Audit trails | All API interactions LICK-signed and anchored | Anchor records, LICK family config |

### 6.3 ISO/IEC 27035 (Incident management)

| Phase | Engineer obligation | Trigger |
|---|---|---|
| Detection | Monitor all seven alert metrics | Threshold breach |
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

### 6.5 IOSCO Principles for oversight of ETN/ETP markets

| Principle | Engineer relevance | Engineer action |
|---|---|---|
| Governance | Validator Dossier maintenance | Refresh dossier at each epoch |
| Risk management | Slashing condition monitoring | Monitor all SL-codes |
| Transparency | Evidence anchoring on public KoreChain | Anchor all validator events |
| Auditability | ConsensusReplay deterministic tool available | Verify replay at each epoch close |

## 7. Engineer Role Obligations

| Obligation | Frequency | Delegation allowed | Evidence required |
|---|---|---|---|
| Validator node deployment and commissioning | Per deployment | No | Deployment evidence bundle |
| HSM root key provisioning and verification | Per node lifecycle | No | HSM provision log, verify JSON |
| Epoch key rotation | Per epoch boundary | No | Epoch key receipt, anchor reference |
| Operational key zeroisation | Per epoch close | No | Zeroisation receipt, sealed bundle |
| Quorum configuration update | Per validator set change | With Lead Faculty countersign | Versioned config artefact, update record |
| Dossier submission and refresh | Per epoch boundary | No | Dossier receipt with epoch reference |
| Monitoring and alerting configuration | Per deployment; reviewed quarterly | No | Monitoring config, alert test record |
| Integration test execution | Per deployment; after each config change | No | Test report, verification JSON |
| Performance profiling | Quarterly; after throughput events | No | Profiling report |
| Incident response — halt and report | On any SL-code detection | No | Halt log, SL-code report, Sentinel case |
| ConsensusReplay at epoch close | Per epoch boundary | No | Replay output JSON |
| Bond of Honour re-attestation | Annual abbreviated; 24-month full | No | Bond re-attestation record |
| Evidence archival — seven-year store | Continuous | No | Archive transfer receipts |

## 8. Failure-Mode-to-Implementation-Fix Matrix

| Failure mode | Observed symptom | Root cause category | Implementation fix | Evidence artefact |
|---|---|---|---|---|
| Genesis pipeline stall at `STAGE_KEY_PROVISION` | `genesis.advance` returns `STAGE_FAILED` | HSM slot misconfigured or pin missing | Re-provision HSM with correct slot and pin; re-submit from `STAGE_IDENTITY` | Stage failure record, new provision log |
| Anchor SLO breach | `anchor.slo_breach_count` metric alerts | Network latency to KoreChain anchor endpoint | Enable anchor queuing; circuit-breaker; verify endpoint health | Breach alert record, queue drain log |
| DoubleSignGuard false-positive halt | Node halts without actual double-sign | Clock drift causes duplicate (height, view) tuple | NTP re-sync; clear signing-db entry for affected tuple after Board approval | Guard log, NTP sync record, Board approval |
| BFTQuorum below threshold | `quorum.live_peer_count` below threshold | Validator offline or FROZEN | Restore or replace offline validator; unfreeze with Board countersign if FROZEN=12 | Incident dossier, quorum restore log |
| AttestationGossip high latency | `attestation.propagation_latency_p99_ms` > 2000 | Mesh peer connectivity degraded | Expand bootstrap peer list; increase gossip fanout; diagnose network path | Mesh connectivity log, fanout config change |
| Epoch key rotation not completed | `epoch.key_rotate_pending` still true after boundary | Automation script failure or HSM unavailable | Re-run key lifecycle script; verify HSM health; manually complete rotation within SLO | Rotation log, HSM health check |
| SlashingLedger record missing anchor | `slashingledger.anchor_pending = true` | Anchor submission rejected by KoreChain | Re-submit anchor for slashing record; escalate to Sovereign Auditor if record > 48 hours old | Re-submission log, escalation dossier |
| Bond lapse — signal missing | `bond.last_anchor_age_s` > 900 | Bond automation script failed or node disconnected | Restart Bond signal process; submit manual Bond anchor; open `CASE_ELEVATED` | Bond restart log, manual anchor receipt |
| ConsensusReplay non-determinism | Replay output does not match expected hash | Attestation log corruption or out-of-order delivery | Restore attestation log from backup; re-run replay; report to Sovereign Auditor | Replay diff log, escalation record |
| DriftScore alert — high deviation | `validator.drift_score` > 0.05 | Block proposal rate deviation | Profile attestation processing; check for resource contention; re-tune gossip parameters | Profiling report, parameter change record |
| ValidatorDossier stale at epoch gate | `STAGE_QUORUM_ENROL` blocked | Dossier not refreshed before gate | Refresh dossier; obtain Legal Entity Officer countersign; re-submit | Dossier refresh receipt, gate clearance log |
| TransactionState FROZEN=12 on validator record | All operations on record rejected | Board or Sovereign Auditor freeze command | Halt all operations; open incident; obtain Board-countersigned thaw authorisation | Halt log, Board thaw authorisation |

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

Between re-attestations, the Engineer must maintain a production activity log demonstrating at least four validator lifecycle events per quarter. The log is submitted to the Lead Faculty at the annual abbreviated session and is a contributing factor in the re-attestation assessment.

---

## 10. Integration Test Framework Specification

### 10.1 Purpose and scope

The Engineer maintains a live integration test suite that verifies every validator lifecycle stage against the production KoreChain environment. The integration test suite is a mandatory examination artefact: all ten laboratory exercises (L-01 through L-10) must be accompanied by passing integration test evidence anchored on KoreChain.

### 10.2 Test suite architecture

The test suite is structured around four layers: unit tests verify individual functions against mock state; integration tests verify the validator against the sandbox KoreChain node; end-to-end tests verify full epoch lifecycles; and regression tests verify that known defect patterns do not reappear.

| Test layer | Scope | Minimum passing rate | Anchoring requirement |
|---|---|---|---|
| Unit | Individual functions and state transitions | 100% | Not required |
| Integration | Validator to KoreChain sandbox | 100% | Anchored per laboratory |
| End-to-end | Full epoch lifecycle | 95% | Anchored per epoch simulation |
| Regression | Known defect patterns | 100% | Anchored at submission |

### 10.3 Test harness components

The test harness uses the `korenet.testing` SDK module, which provides a sandboxed KoreChain node, a mock Sentinel endpoint, and an in-memory KoreMesh channel. The sandbox node exposes the same API surface as the production node and enforces all protocol invariants.

```python
from korenet.testing import SandboxNode, MockSentinel, InMemoryMesh

sandbox = SandboxNode(epoch_duration_s=60)
sentinel = MockSentinel(breach_threshold=3)
mesh = InMemoryMesh(validator_count=4)
```

### 10.4 Evidence submission

Test run evidence consists of: (1) the test execution log with pass/fail per test case; (2) the sandbox anchor transaction identifiers; and (3) the KoreChain anchor proof for the log. The evidence is assembled into a single JSON artefact and anchored to the production chain under the laboratory submission key.

---

## 11. Production Monitoring Architecture

### 11.1 Observable surfaces

The Engineer monitors four observable surfaces: the epoch lifecycle, the BFT quorum health, the anchor pipeline throughput, and the DriftScore trajectory. Each surface has defined SLOs and alert thresholds.

### 11.2 Metrics reference

| Metric | Description | Alert threshold | SLO breach threshold |
|---|---|---|---|
| `validator_uptime_ratio` | Validator uptime in epoch | < 0.9995 | < 0.9995 |
| `quorum_headroom` | Active validators above quorum floor | < 2 | < 1 |
| `anchor_write_latency_p99` | 99th-percentile anchor write latency | > 60 s | > 90 s |
| `batch_compaction_latency_p99` | 99th-percentile batch compaction | > 240 s | > 300 s |
| `drift_score` | DriftScore for the validator | > 0.15 | > 0.25 |
| `epoch_key_rotation_lag_s` | Seconds after boundary until rotation completes | > 60 s | > 90 s |
| `bond_signal_gap_s` | Seconds since last bond signal | > 600 s | > 900 s |

### 11.3 Dashboard configuration

The Engineer maintains a persistent monitoring dashboard configured to display all seven metrics above with real-time streaming. The dashboard is anchored quarterly as a sovereign evidence artefact. Dashboard configuration is stored in the validator dossier and versioned under the dossier update policy.

### 11.4 Alert routing

Alerts route through the KoreMesh secure message channel to the on-call Engineer. The Engineer acknowledges each alert within 15 minutes during business hours and within 30 minutes outside business hours. Unacknowledged alerts escalate automatically to the Lead Faculty.

---

## 12. Epoch Management Deep Reference

### 12.1 Epoch lifecycle stages

An epoch proceeds through six stages: PENDING, OPEN, CLOSING, ROTATING, CLOSED, and ANCHORED. The Engineer must understand the invariants and obligations at each stage.

| Stage | Entry condition | Engineer obligation | SLO |
|---|---|---|---|
| PENDING | Epoch scheduled | Verify epoch key is derived and loaded | Prior to epoch start |
| OPEN | Epoch start timestamp reached | Maintain uptime; attest all assigned blocks | Continuous |
| CLOSING | 5 minutes before epoch end | Begin key rotation preparation | T−5 min |
| ROTATING | Epoch end timestamp reached | Complete key rotation; zeroisation | Within 90 s |
| CLOSED | Rotation complete | Submit epoch summary | Within 30 min |
| ANCHORED | Epoch summary anchored | Verify anchor proof | Within 60 min |

### 12.2 Key rotation procedure

The epoch signing key is an ED25519 key derived per-epoch using HKDF-SHA256 from the sovereign root key. The sovereign root key never leaves the FIPS 140-2 Level 3 HSM. Key rotation consists of: (1) deriving the next epoch key from the HSM; (2) loading the new key into the validator signing module; (3) zeroing the old key from memory; and (4) anchoring the rotation event with the Bond of Honour signal.

### 12.3 Zeroisation verification

After zeroisation, the Engineer verifies that the old epoch key is no longer accessible by: (1) querying the HSM for the old key handle and confirming it returns `KEY_NOT_FOUND`; and (2) running the `KoreChain.Validators.KeyAudit` procedure which independently confirms the key state. The verification result is logged as a sovereign evidence artefact.

---

## 13. ValidatorKeyHierarchy Technical Specification

### 13.1 Three-tier hierarchy

The ValidatorKeyHierarchy is a three-tier structure. Each tier serves a distinct purpose and is governed by distinct security requirements.

| Tier | Key type | Algorithm | Storage | Exportable |
|---|---|---|---|---|
| 1 — Sovereign root | Long-term identity | RSA-4096 | FIPS 140-2 Level 3 HSM | Never |
| 2 — Epoch signing | Per-epoch attestation | ED25519 | Validator signing module | Never |
| 3 — Attestation sub-key | Per-session ephemeral | Derived via HKDF-SHA256 | In-memory only | Never |

### 13.2 Derivation chain

The tier-3 attestation sub-key is derived from the tier-2 epoch signing key using HKDF-SHA256 with a session-scoped salt. The derivation is deterministic given the session identifier, meaning that any node in the quorum can independently verify the sub-key derivation for audit purposes.

### 13.3 Key compromise response

In the event of a suspected key compromise at any tier, the Engineer follows the halt-and-preserve procedure: (1) immediately halt all validator signing operations; (2) capture the full volatile memory image under chain-of-custody; (3) notify the Lead Faculty; and (4) initiate the key compromise investigation protocol. Key compromise at tier 1 triggers immediate SovereignIntervention. Key compromise at tiers 2 or 3 is investigated under the standard incident protocol.

---

## 14. Slashing Conditions Comprehensive Reference

### 14.1 Slashing condition registry

KoreChain defines ten slashing conditions (SL-codes). The Engineer must be able to identify each condition, its detection mechanism, and its consequence.

| SL-code | Name | Detection | Consequence |
|---|---|---|---|
| SL-01 | DoubleSign | Quorum detects two valid signatures on conflicting blocks from the same key in the same epoch | Immediate bond forfeiture; credential suspension |
| SL-02 | EpochKeyLapse | Key rotation not complete within 90 s of epoch boundary | Bond signal; dossier entry; investigation |
| SL-03 | DossierStaleness | Dossier not updated within the required cycle | Bond signal; Lead Faculty notification |
| SL-04 | BondSignalLapse | Bond signal gap exceeds 900 s | Bond ledger entry; investigation |
| SL-05 | AttestationAbsence | No attestation submitted in epoch despite OPEN status | Uptime SLO breach; dossier entry |
| SL-06 | QuorumDropBelowThreshold | Active validators fall below BFTQuorum floor | Emergency protocol; SovereignIntervention risk |
| SL-07 | EvidenceFabrication | Any evidence artefact shown to be fabricated or falsified | Immediate credential revocation |
| SL-08 | ReplayNonDeterminism | Deterministic replay produces different result than original | Root cause required; possible suspension |
| SL-09 | UnauthorisedKeyExport | Any key exported from HSM without authorised procedure | Immediate revocation; legal referral |
| SL-10 | InstitutionalDossierFraud | Fraudulent claims in institutional dossier | Immediate credential revocation; legal referral |

### 14.2 Slashing investigation procedure

Upon detection of a potential slashing condition, the Engineer opens a slashing investigation case on KoreMesh. The case includes: the SL-code; the detection timestamp; the raw evidence; and the initial root cause hypothesis. The case is shared with the Lead Faculty within one hour of detection.

### 14.3 Forfeiture ledger

The Bond of Honour forfeiture ledger records all slashing events, partial forfeitures, and reinstatements. The ledger is a sovereign evidence artefact anchored on KoreChain. The Engineer reviews the forfeiture ledger at each quarterly performance review and ensures that all entries are accurate and anchored.

---

## 15. BFT Quorum Mathematical Reference

### 15.1 Quorum formula

The Byzantine Fault Tolerant quorum floor Q for a validator set of N active validators is given by: Q = ⌈2N/3⌉ + 1. For common validator set sizes: N=4 gives Q=3; N=7 gives Q=5; N=10 gives Q=7; N=13 gives Q=9.

### 15.2 Safety and liveness properties

BFT quorum guarantees safety — meaning no two honest nodes commit conflicting blocks — when at most ⌊(N−1)/3⌋ validators are Byzantine. Liveness requires that the number of failed validators is less than ⌊(N−1)/3⌋ + 1. The Engineer understands that safety and liveness are in tension: maximising safety requires a high quorum threshold, which reduces liveness in the face of failures.

### 15.3 Quorum headroom monitoring

The Engineer monitors quorum headroom — the number of active validators above the quorum floor — as the primary quorum health metric. A headroom of 1 means the quorum is one failure away from halting. The alert threshold is headroom less than 2. The SLO breach threshold is headroom less than 1.

### 15.4 Quorum recovery

When quorum drops below threshold, the Engineer initiates the quorum recovery protocol: (1) identify the failing validators; (2) attempt immediate restart of failing validators; (3) notify the Lead Faculty; and (4) if quorum cannot be recovered within 30 minutes, escalate to SovereignIntervention.

---

## 16. Bond of Honour — Engineering Obligations

### 16.1 Continuous obligation

The Bond of Honour is a continuous and absolute obligation. It is not satisfied by passing the examination; it must be maintained throughout the operational lifecycle. The Bond of Honour signal must be transmitted at intervals not exceeding 900 seconds.

### 16.2 Bond ledger entries

Every slashing event, every bond signal gap, and every reinstatement is recorded in the Bond of Honour forfeiture ledger. The ledger is a sovereign evidence artefact anchored on KoreChain. The Engineer may not dispute a ledger entry after 30 days of the entry date.

### 16.3 Bond obligations at examination

The Bond of Honour examination obligation requires the candidate to: (1) affirm that all evidence submitted is authentic and unaltered; (2) affirm that all examination answers represent their own work; and (3) acknowledge that any breach of these obligations constitutes SL-07 EvidenceFabrication.

### 16.4 Reinstatement process

Following a bond forfeiture event other than SL-01, SL-07, SL-09, and SL-10 which are irrevocable, the Engineer may apply for reinstatement after a mandatory cooling-off period of 90 days. The reinstatement application includes a root cause analysis, a corrective action plan, and a re-attestation of competence at the appropriate tier.

---

## 17. Regulatory Reference for Engineers

### 17.1 Applicable regulatory instruments

| Instrument | Jurisdiction | Relevance |
|---|---|---|
| BIS Principles for Financial Market Infrastructures | Global | Settlement finality; operational resilience |
| MAS Notice PSN02 | Singapore | Payment token and digital payment token operators |
| ISO/IEC 27035 | International | Incident management standard |
| SOC 2 Type II | United States | Service organisation controls |
| IOSCO Principles | International | Market infrastructure oversight |

### 17.2 Settlement finality obligations

Under BIS PFMI Principle 8, KoreChain settlement is final and irrevocable at the point of anchoring. The Engineer must not take any action that could jeopardise settlement finality. Any action that could result in a settled transaction being reversed requires immediate SovereignIntervention escalation.

### 17.3 Incident reporting obligations

ISO/IEC 27035 requires that material information security incidents be reported within defined timelines. The Engineer is responsible for recognising which incidents qualify as material under the applicable standard and for initiating the notification chain within the required timeframe.

### 17.4 SOC 2 evidence obligations

For SOC 2 Type II compliance, the Engineer maintains continuous evidence of: availability controls via uptime logs; processing integrity controls via batch compaction logs; and confidentiality controls via key management logs. Evidence must cover the full SOC 2 audit period without gaps.

---

## 18. Competency Framework and Assessment Mapping

### 18.1 Competency domains

The Engineer credential assesses competency across six domains: technical implementation; operational discipline; regulatory knowledge; incident management; evidence management; and stakeholder communication.

### 18.2 Assessment mapping

| Competency domain | Assessment instrument | Minimum score |
|---|---|---|
| Technical implementation | Written exam §A + Integration test review | 60% |
| Operational discipline | Laboratory submission + Case defence viva | 60% |
| Regulatory knowledge | Written exam §B | 60% |
| Incident management | Case defence viva | 60% |
| Evidence management | Laboratory submission + Written exam §C | 60% |
| Stakeholder communication | Case defence viva | 60% |

### 18.3 Competency gap remediation

A candidate who fails any single competency domain — even if the aggregate score would otherwise pass — is required to complete a targeted remediation programme. The remediation programme is designed by the Lead Faculty and completed within 60 days. The remediation outcome is assessed by a single focused re-examination covering the failed domain.

---

## 19. Evidence Retention Reference

### 19.1 Retention schedule

All sovereign evidence artefacts are retained for a minimum of 2555 days from the date of creation. The retention schedule aligns with the most conservative applicable regulatory retention requirement across all jurisdictions in which KoreChain operates.

### 19.2 Evidence categories

| Category | Examples | Minimum retention |
|---|---|---|
| Epoch lifecycle evidence | Key rotation logs; epoch summary reports | 2555 days |
| Incident evidence | Incident cases; root cause analyses; corrective actions | 2555 days |
| Examination evidence | Written exam scripts; lab submissions; viva recordings | 2555 days |
| Bond of Honour evidence | Bond signal logs; forfeiture ledger entries | 2555 days |
| Regulatory evidence | PSN02 notifications; SOC 2 audit evidence | 2555 days |

### 19.3 Evidence integrity

All evidence artefacts are anchored on KoreChain as part of their creation. The anchor proof — consisting of the transaction identifier, the block reference, and the epoch signature — constitutes the integrity guarantee. Any evidence artefact presented without a valid anchor proof is inadmissible in any re-attestation or disciplinary proceeding.

---

## 20. Glossary of Engineering Terms

| Term | Definition |
|---|---|
| APO | Account Processing Object — the four-state lifecycle object: VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE |
| BFT | Byzantine Fault Tolerant — a class of consensus algorithms resistant to arbitrary node failures |
| Bond of Honour | The continuous operational obligation underpinning the Engineer credential |
| DriftScore | A scalar measure of validator state divergence from the canonical chain |
| Epoch | A fixed-duration operational period during which validators attest blocks and rotate keys |
| FIPS 140-2 Level 3 | A US government cryptographic module standard requiring physical tamper resistance |
| HKDF-SHA256 | HMAC-based Key Derivation Function using SHA-256, used in tier-3 sub-key derivation |
| HSM | Hardware Security Module — a tamper-resistant device for cryptographic key storage |
| LICK | Ledger Integrity Check Key — a sovereign MAC key; floor algorithm HMAC-SHA256 per NIST SP 800-107 §5.3 |
| QuestLedger | The validator task ledger tracking assigned attestation quests per epoch |
| SL-code | Slashing condition code — a named violation triggering forfeiture or investigation |
| SovereignIntervention | A governance-level escalation action reserved for the most severe operational failures |
| TransactionState FROZEN | State code 12 — a transaction frozen pending investigation |
| ValidatorKeyHierarchy | The three-tier key structure: sovereign root RSA-4096 HSM, epoch signing ED25519, attestation sub-key ephemeral HKDF-SHA256 |

---

## 21. Document Control

| Field | Value |
|---|---|
| Document identifier | KN-CM-DLT-VO-EN-002 |
| Version | 1.0 |
| Status | Approved |
| Author | Kore Academy — Curriculum Development Unit |
| Approver | Board of Examiners |
| Issue date | 2025-01-01 |
| Next review | 12 months from issue date |

---

## 22. Operational Runbook Reference

### 22.1 Runbook index

The Engineer maintains familiarity with all ten laboratory runbooks. The runbook index provides a quick-reference cross-mapping between laboratory exercises and the operational scenarios they cover.

| Runbook | Laboratory | Scenario coverage |
|---|---|---|
| L-01 | Genesis pipeline | Validator activation from scratch |
| L-02 | Epoch rotation | Full epoch key rotation under time pressure |
| L-03 | Slashing investigation | SL-01 DoubleSign detection and response |
| L-04 | Quorum recovery | Quorum headroom drop to 1; recovery |
| L-05 | Bond of Honour | Bond signal gap; investigation; reinstatement |
| L-06 | Evidence bundle assembly | Full evidence bundle from a simulated incident |
| L-07 | Integration test suite | Running the full integration test suite |
| L-08 | Disaster recovery | Full deterministic replay from a genesis snapshot |
| L-09 | Regulatory tabletop | PSN02 notification decision exercise |
| L-10 | Re-attestation submission | Assembling and submitting the re-attestation bundle |

### 22.2 Emergency runbook access

Emergency runbooks are stored on the KoreMesh secure channel and are accessible offline via the encrypted runbook archive. The encryption key for the offline archive is stored in the HSM as a secondary key under the sovereign root. The Engineer verifies offline archive access at each quarterly operational review.

### 22.3 Runbook versioning

All runbooks are versioned and anchored on KoreChain. The Engineer always uses the current anchored version. Using a superseded runbook version is a dossier entry and may constitute a compliance finding under the SOC 2 Type II processing integrity control.

---

## 23. Advanced Slashing Investigation Procedures

### 23.1 Investigation phases

A slashing investigation proceeds through four phases: detection; preservation; analysis; and disposition. Each phase has defined inputs, outputs, and time obligations.

### 23.2 Detection phase

The detection phase begins when the validator monitoring system raises a slashing alert. The Engineer immediately: (1) acknowledges the alert on KoreMesh; (2) opens a slashing investigation case; and (3) executes the halt-and-preserve procedure to freeze the validator state.

### 23.3 Preservation phase

During preservation, the Engineer captures: the full validator log from the 60 minutes preceding the alert; the memory image; the HSM audit log; and the KoreChain block log from the relevant epoch window. All captured artefacts are immediately anchored on KoreChain under chain-of-custody.

### 23.4 Analysis phase

The Engineer performs root cause analysis using the `KoreChain.Validators.SlashingAnalyser` tool, which cross-correlates the validator log, the block log, and the HSM audit log to identify the causal sequence. The analysis report is a sovereign evidence artefact.

### 23.5 Disposition phase

Based on the analysis, the Lead Faculty determines the disposition: (1) confirmed slashing — forfeiture proceeds; (2) false positive — case closed with written explanation; (3) inconclusive — investigation extended with additional evidence collection.

---

## 24. Quorum Recovery Procedures

### 24.1 Quorum health states

The quorum health monitor reports three states: HEALTHY when headroom is 2 or greater; DEGRADED when headroom is 1; and HALTED when active validators fall below Q. The Engineer responds differently to each state.

### 24.2 DEGRADED response

On DEGRADED alert: (1) identify the failing validator; (2) attempt restart within 5 minutes; (3) notify Lead Faculty if restart unsuccessful; and (4) prepare for HALTED state if the situation does not recover within the alert window.

### 24.3 HALTED response

On HALTED state: (1) immediately notify Lead Faculty and all on-call Engineers; (2) execute the emergency validator restart procedure; (3) if restart unsuccessful within 15 minutes, escalate to SovereignIntervention; and (4) document every action with timestamps in the incident case.

### 24.4 Post-recovery validation

After quorum recovery: (1) verify that all validators are attesting correctly; (2) confirm that no blocks were missed during the halt window; (3) anchor the recovery event as a sovereign evidence artefact; and (4) submit a post-recovery report to the Lead Faculty within 24 hours.

---

## 25. Disaster Recovery and Deterministic Replay

### 25.1 Disaster recovery triggers

A disaster recovery event is declared when one or more of the following conditions apply: (1) more than 50% of the validator set is offline for more than 30 minutes; (2) the KoreChain node is unrecoverable from its operational state; or (3) the sovereign root HSM is unresponsive.

### 25.2 Genesis snapshot procedure

The genesis snapshot is a cryptographically sealed copy of the KoreChain state taken at a known-good epoch boundary. The snapshot includes: the full APO state; the full transaction history; the epoch key history; and the quorum configuration. The snapshot is stored in the HSM-protected cold archive.

### 25.3 Deterministic replay

Deterministic replay re-processes every transaction from the genesis snapshot through the current epoch boundary, applying each transaction in sequence and verifying that the resulting state matches the anchored epoch summaries. Any discrepancy triggers an SL-08 ReplayNonDeterminism investigation.

### 25.4 Recovery time objectives

| Recovery scenario | Recovery Time Objective | Recovery Point Objective |
|---|---|---|
| Single validator failure | 30 minutes | Zero — no data loss |
| Full quorum halt | 2 hours | Zero — no data loss |
| KoreChain node loss | 4 hours | Last anchored epoch |
| HSM failure (primary) | 8 hours | Zero — cold backup HSM |

---

## 26. Examination Preparation Guide

### 26.1 Written examination preparation

The written examination is divided into four sections: §A Technical implementation (50 marks); §B Regulatory knowledge (50 marks); §C Evidence management (50 marks); §D Case analysis (50 marks). The candidate prepares by reviewing this handbook in full and completing all mock examinations in the credential pack.

### 26.2 Laboratory submission preparation

Each laboratory submission must include: the test execution evidence bundle; the KoreChain anchor proofs; and the written methodology notes. The candidate prepares by completing all ten laboratory runbooks and retaining every evidence artefact in an organised, submission-ready bundle.

### 26.3 Case defence viva preparation

The case defence viva draws from the case scenarios pack. The candidate prepares by working through each scenario to conclusion, practising oral presentation of: root cause analysis; immediate response actions; regulatory obligations; and lessons learned.

### 26.4 Integration test review preparation

The integration test review requires the candidate to demonstrate a running test suite and explain their test design decisions. The candidate prepares by building a comprehensive test suite that exercises all four test layers and all ten laboratory scenarios. The examiner will ask the candidate to modify a test in real time and explain the impact on coverage.

---

## 27. Security Control Reference for Engineers

### 27.1 Cryptographic control standards

All cryptographic operations performed by the Engineer must comply with the following standards: key generation per NIST SP 800-133; key storage per FIPS 140-2 Level 3; key derivation per NIST SP 800-56C; hash functions per NIST SP 800-107; and random number generation per NIST SP 800-90A.

### 27.2 Access control matrix

| Resource | Minimum access level | Maximum access level | Authorisation required |
|---|---|---|---|
| Sovereign root HSM | Physical proximity only | Read key metadata | Board of Examiners |
| Epoch signing module | Write to load key | Execute to sign | Lead Faculty per epoch |
| KoreChain node API | Read | Write to anchor | Automatic via epoch credential |
| Slashing analyser | Read | Execute | Lead Faculty per incident |
| Evidence archive | Read | Write append-only | Automatic via Engineer credential |

### 27.3 Incident response security controls

During an incident, the Engineer must: (1) not alter any evidence artefact after it has been anchored; (2) not share slashing investigation evidence outside the authorised investigation team; and (3) not discuss the incident on unsecured channels. All communications during an active incident use the KoreMesh secure channel.

### 27.4 Security control audit

The Engineer undergoes a security control audit at each 24-month re-attestation. The audit verifies that all cryptographic operations have been performed in compliance with the standards in §27.1. Audit findings must be remediated within 30 days and the remediation evidence anchored.

---

## 28. Performance Baseline Reference

### 28.1 System baseline

The performance baseline is the set of normal operating values for each monitored metric, established from 90 days of production data. Deviations from baseline trigger investigation even before SLO breach thresholds are reached.

### 28.2 Baseline values

| Metric | Typical value | Alert threshold | SLO breach |
|---|---|---|---|
| Anchor write latency p50 | 15 s | > 60 s | > 90 s |
| Anchor write latency p99 | 45 s | > 70 s | > 90 s |
| Batch compaction p50 | 60 s | > 240 s | > 300 s |
| Epoch key rotation time | 20 s | > 60 s | > 90 s |
| DriftScore normal | 0.02 | > 0.15 | > 0.25 |
| Bond signal interval | 120 s | > 600 s | > 900 s |
| Validator uptime per epoch | 99.98% | < 99.95% | < 99.95% |

### 28.3 Performance degradation response

When a metric enters the alert zone, the Engineer: (1) opens a performance investigation note in the incident case; (2) correlates with concurrent system events such as network congestion or increased transaction volume; (3) applies appropriate mitigation; and (4) monitors for SLO breach. If the metric reaches the SLO breach threshold, the incident case is elevated.

### 28.4 Capacity planning

The Engineer contributes to quarterly capacity planning by providing performance trend data from the monitoring dashboard. Capacity planning outputs — including projected scaling requirements — are anchored as sovereign evidence artefacts.

---

## 29. Compliance Self-Assessment Checklist

### 29.1 Monthly self-assessment

The Engineer completes a monthly compliance self-assessment covering the following controls.

| Control | Verification method | Pass criterion |
|---|---|---|
| Validator uptime SLO | Review epoch uptime log | All epochs at or above 99.95% |
| Epoch key rotation SLO | Review rotation event log | All rotations completed within 90 s |
| Key zeroisation SLO | Review HSM audit log | All zeroisation completed within 300 s |
| Bond signal gap SLO | Review bond signal log | No gap exceeding 900 s |
| Evidence anchor completeness | Review anchor proof log | All artefacts anchored without gap |
| Dossier currency | Review dossier update timestamp | Updated within required cycle |

### 29.2 Quarterly self-assessment additions

The quarterly self-assessment adds: (1) the security control audit as described in §27.4; (2) the performance baseline review as described in §28.3; (3) the emergency runbook access verification as described in §22.2; and (4) the capacity planning contribution as described in §28.4.

### 29.3 Continuous improvement obligations

Beyond compliance, the Engineer maintains a continuous improvement log documenting identified inefficiencies, applied improvements, and measured outcomes. The log serves as evidence of the operational discipline dimension of the Engineer competency framework. The continuous improvement log is included in the 24-month full re-attestation evidence bundle.

---

## 30. Stakeholder Communication and Escalation Protocols

### 30.1 Routine communication schedule

The Engineer follows a defined routine communication schedule to keep all stakeholders informed of operational status. Routine communications are not a substitute for incident escalation; they are the baseline of operational transparency.

| Communication | Recipient | Frequency | Channel |
|---|---|---|---|
| Operational status summary | Lead Faculty | Weekly | KoreMesh secure message |
| Epoch summary report | Lead Faculty | Each epoch close | KoreMesh automated submission |
| Performance baseline review | Lead Faculty and Sovereign Auditor | Quarterly | Anchored document on KoreChain |
| Re-attestation evidence bundle | Board of Examiners | Annually and 24-monthly | KoreChain anchor reference |
| Capacity planning review | Board of Examiners | Quarterly | Anchored document on KoreChain |
| Continuous improvement log | Lead Faculty | Monthly | KoreMesh secure message |

### 30.2 Incident escalation timeline

Incident escalation follows the timeline defined in the Incident Management Standard aligned to ISO/IEC 27035. The Engineer initiates escalation immediately upon breach of any safety metric.

| Time from incident detection | Action | Responsible party |
|---|---|---|
| T+0 | Open incident case on KoreMesh; execute halt-and-preserve | Engineer |
| T+15 min | Notify Lead Faculty | Engineer |
| T+1 h | Submit initial incident report with available evidence | Engineer |
| T+4 h | Escalate to Sovereign Auditor if unresolved | Lead Faculty |
| T+24 h | Submit full incident report with root cause analysis | Engineer |
| T+48 h | Submit corrective action plan | Engineer |
| T+30 days | Submit post-incident review | Engineer |
| T+60 days | Submit evidence of corrective action implementation | Engineer |

### 30.3 Regulatory notification obligations

Where an incident may involve a breach of MAS Notice PSN02 obligations — including material disruption to settlement finality, evidence of fraud, or a material information security incident — the Engineer notifies the Lead Faculty immediately. The Legal Entity Officer determines whether regulatory notification is required under PSN02. The notification decision and its rationale are documented and anchored as sovereign evidence artefacts.

### 30.4 Board notification triggers

The following events require immediate Board notification regardless of resolution status: (1) any SL-01 DoubleSign event; (2) any SL-07 EvidenceFabrication event; (3) any SL-09 UnauthorisedKeyExport event; (4) any SL-10 InstitutionalDossierFraud event; (5) quorum drop below safety threshold for more than 30 minutes; (6) any evidence of external compromise of the validator stack.

---

## 31. Mentorship and Knowledge Transfer Framework

### 31.1 Senior engineer obligations

An Engineer who holds a current qualification for 24 or more months is eligible to serve as a mentor to Associate-tier candidates. Mentorship is a voluntary but encouraged obligation. The Engineer accepts a maximum of two mentees concurrently. Each mentorship relationship is registered on KoreMesh and approved by the Lead Faculty.

### 31.2 Knowledge transfer activities

| Activity | Description | Minimum frequency |
|---|---|---|
| Shadow session | Mentee observes the Engineer executing a live runbook procedure | Monthly |
| Supervised lab | Engineer supervises the mentee completing a graded laboratory exercise | Monthly |
| Review session | Engineer reviews the mentee's evidence bundle draft and provides written feedback | Each submission cycle |
| Case debrief | Engineer walks the mentee through a resolved incident or case defence scenario | Quarterly |
| Viva mock | Engineer conducts a mock viva examination under examination conditions | Before each mentee examination |

### 31.3 Knowledge transfer evidence

The Engineer retains evidence of all mentorship activities as part of the continuous improvement log. Evidence includes: session logs anchored on KoreChain; written feedback submissions; and mentee pass/fail outcomes. The volume and quality of mentorship activity is noted by the Board of Examiners at 24-month re-attestation.

### 31.4 Cross-track knowledge obligations

The Engineer is expected to maintain working knowledge of adjacent tracks — Bridge and Atomic Swap, Double-Anchor Proofs, External Anchors, and Mesh Transport — at the Associate level. This cross-track knowledge ensures that the Engineer can make informed decisions at epoch boundaries that may affect multiple tracks and can contribute meaningfully to cross-track incident investigations.

---

## 32. Quick-Reference: Critical Values and SLOs

### 32.1 Numeric constants

The following numeric constants must be committed to memory by all Engineer-tier candidates. Errors in citing these constants in the examination or viva result in immediate mark deductions.

| Constant | Value | Source |
|---|---|---|
| BFTQuorum formula | Q = ⌈2N/3⌉+1 | KoreChain protocol specification |
| ValidatorUptimeSLO | 99.95% per epoch | KoreChain SLO schedule |
| Write SLO | 90 seconds | KoreChain SLO schedule |
| Batch compaction SLO | 300 seconds | KoreChain SLO schedule |
| Anchoring cadence | Every 15 minutes | KoreChain anchoring policy |
| Epoch key rotation SLO | Within 90 s of boundary | Epoch management standard |
| Key zeroisation SLO | Within 300 s of epoch boundary | Epoch management standard |
| Bond signal gap SLO | 900 seconds maximum | Bond of Honour standard |
| Evidence retention minimum | 2555 days | Sovereign evidence policy |
| LICK floor algorithm | HMAC-SHA256 per NIST SP 800-107 §5.3 | LICK specification |
| Sovereign root key | RSA-4096 FIPS 140-2 Level 3 HSM | ValidatorKeyHierarchy specification |
| APO state SPENDABLE | State 4 — VISIBLE then DEPENDABLE then AVAILABLE then SPENDABLE | APO state machine specification |
| TransactionState FROZEN | State 12 | TransactionState enum specification |
| 3 evidence SLO breaches | SovereignIntervention triggered | Escalation policy |

### 32.2 SLO breach consequences reference

| SLO | Breach threshold | Immediate consequence | Escalation consequence |
|---|---|---|---|
| ValidatorUptimeSLO | Below 99.95% in epoch | Alert; incident case opened | Dossier review; possible SL-code |
| Write SLO | Above 90 s for 3 consecutive writes | Alert; degraded mode | Engineer investigation; Lead Faculty notify |
| Batch compaction SLO | Above 300 s | Alert | Lead Faculty notify |
| Epoch key rotation SLO | Above 90 s post-boundary | SL-02 EpochKeyLapse initiated | Slashing process |
| Bond signal gap SLO | Above 900 s | SL-04 BondSignalLapse alert | Bond ledger entry; investigation |
| Evidence SLO — 3 breaches | Third breach in period | CASE_ELEVATED auto-triggered | SovereignIntervention if unresolved |

---

## 33. Continuing Professional Development Obligations

### 33.1 Annual CPD requirement

The Engineer is required to complete a minimum of 20 hours of continuing professional development per year relevant to the Validator Operations credential. CPD activities include: attendance at KoreChain protocol update briefings; completion of supplementary laboratory exercises issued by the Academy; participation in cross-track incident debriefs; and review of updated regulatory guidance.

### 33.2 CPD evidence

CPD evidence is submitted to the Lead Faculty at the annual abbreviated re-attestation. Accepted evidence types include: attendance records for briefings and workshops; completed supplementary laboratory submissions with anchor proofs; written summaries of incident debriefs; and regulatory review acknowledgement records signed and anchored on KoreChain.

### 33.3 CPD shortfall consequences

A CPD shortfall at the annual re-attestation — defined as fewer than 20 verified hours — results in a formal remediation notice. The Engineer must make up the shortfall within 90 days and submit supplementary CPD evidence. Persistent failure to meet CPD requirements constitutes grounds for credential suspension pending a Board of Examiners review.

### 33.4 Protocol update obligations

The Engineer acknowledges and reviews all KoreChain protocol updates within 14 days of issuance. Each update acknowledgement is recorded in the validator dossier and anchored on KoreChain. Where a protocol update introduces changes to SLO thresholds, slashing conditions, or key management procedures, the Engineer completes a targeted self-assessment exercise before continuing operational duties under the new protocol version.

### 33.5 Knowledge currency declaration

At each annual re-attestation, the Engineer signs a knowledge currency declaration affirming that they have reviewed all protocol updates issued since the previous re-attestation and that their operational procedures reflect the current protocol version. The declaration is anchored on KoreChain as part of the re-attestation evidence bundle. A false declaration constitutes SL-10 InstitutionalDossierFraud.

*End of handbook.*
