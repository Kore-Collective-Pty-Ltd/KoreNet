# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Associate credential (`KN-A-DLT-EA`, reference `KN-CM-DLT-EA-A-001`). It is authored directly from the production codebase and sovereign operating doctrine of the Kore Nation and carries the full authority of the Board of Examiners as the marking reference for this credential tier.

The handbook covers four anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), and TRON adapter — together with the sovereign doctrine that binds them into a single coherent External Anchors corridor. Every concept named in the handbook corresponds to a named subsystem in production; every claim is traceable to a sovereign standard, a regulatory anchor, or a production code surface. No concept in the handbook is illustrative or hypothetical.

The Associate tier is the foundational credential on the External Anchors ladder. It prepares candidates for supervised operational work within the corridor, equips them with the doctrinal language required for Board and regulator interaction, and establishes the evidence discipline without which no higher credential is attainable. The tier does not qualify the holder to ratify corridor configurations, perform independent audit, or exercise architectural authority; those powers are reserved to Practitioner and above.

The handbook is Part 2 of the six-artefact credential pack: `01-syllabus.md` (governing contract), `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the complete credential pack and carry collective authority. Any apparent contradiction between artefacts is escalated to the Lead Faculty before delivery or examination.

The handbook adopts sovereign institutional prose throughout: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as structured tables; doctrinal statements appear as numbered lists. No informal language, no speculative framing, and no deviation from the production vocabulary of the Kore Nation is permitted in this document or in candidate submissions.

The credential code `KN-A-DLT-EA` is the sole valid notation for this credential in all evidence artefacts, examination scripts, and regulatory submissions. Candidates are advised that any artefact that omits or misstates this code may be rejected at the evidence-bundle review stage.


## 2. Sovereign Pillars

The External Anchors track is governed by seven sovereign pillars. All doctrinal content in this handbook is traceable to one or more of these pillars. Candidates are required to be able to cite the correct pillar for any concept, scenario, or evidence artefact presented during assessment.

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

The first pillar establishes the topology of the External Anchors corridor: four named adapter modules, each responsible for a specific external chain, each operating under threshold-custody wallet governance. The second pillar defines the canonical lifecycle of every anchor transaction: submission, confirmation, and proof. No lifecycle phase may be skipped or compressed without a documented sovereign waiver. The third pillar governs the financial posture of the corridor: fee market oracle discipline, sovereign budget envelope, and rate-limit controls. The fourth pillar addresses the inherent instability of external chains: re-organisation windows, confirmation depth discipline, and the conditions under which a confirmed anchor is treated as final. The fifth pillar covers evidence retrieval: forensic ledger, chain observer, and the evidence recovery kit. The sixth pillar covers operational recovery: what happens when an external network is stressed, unavailable, or behaving anomalously. The seventh pillar is absolute: no evidence record, no evidence chain, and no evidence bundle is acceptable to the Board, a regulator, or a sovereign auditor unless it is machine-verifiable, LICK-signed, and retained for the required period.

The seven pillars are not independent axioms; they form a coherent doctrinal system. Pillar 1 creates the topology; pillar 2 describes how that topology is exercised in a single operation; pillar 3 governs the resource posture; pillar 4 governs the temporal posture with respect to chain instability; pillar 5 provides the forensic retrieval surface; pillar 6 governs behaviour under degraded conditions; and pillar 7 frames the overarching evidentiary obligation that governs all the rest. An Associate who understands pillar 7 as the sovereign superordinate understands why every other pillar exists.


## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the External Anchors corridor as a sovereign instrument of fiduciary settlement — not as a commercial offering, not as a prototype, and not as an experimental capability. The corridor is live, regulated, and subject to continuous sovereign audit. Every operator who acts on the corridor does so under Bond of Honour; every action is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO.

The Bond of Honour is absolute and continuous. It applies to every person who holds an entitlement on the corridor, including candidates, faculty, lab invigilators, guest practitioners, and external examiners. The Bond of Honour is not a soft commitment or an aspirational standard; it is the sovereign instrument under which any dishonest act — fabrication, impersonation, rubric engineering, evidence manipulation — is escalated unconditionally to the Board of Examiners and, where applicable, to the Bond Court. Candidates recite the Bond of Honour at the commencement of every examination sitting and every laboratory session; this recitation is itself an evidence-generating event.

The handbook exists to inculcate doctrinal understanding. Procedural competence — knowing which command to run — is necessary but not sufficient. The sovereign posture requires that operators understand what sovereign obligations each command discharges, which pillar it satisfies, which regulatory anchor governs it, and what evidence the action must produce. This understanding is what distinguishes an accredited operator from an unaccredited one, and it is what the Board of Examiners marks against.

The handbook is authored from the production codebase and reviewed against it before each cohort. Faculty are required to report any discrepancy between the handbook and the live codebase to the Lead Faculty immediately. Candidates are expected to work with the handbook as the authoritative doctrinal reference; where a candidate believes the handbook contains an error, the correct sovereign response is to raise the matter formally, not to substitute personal judgement in an examination answer.

Every clause in this handbook has been reviewed by the Board of Examiners and carries their collective authority. Deviation from the handbook's doctrine is not acceptable in examination, in production, or in regulatory submission.

### 3.2 The External Anchors track overview

The External Anchors track mission is stated as: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.*

The track operates four anchor modules: KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), and TRON adapter. Each module is responsible for a specific class of interaction with an external chain. KoreChain is the sovereign control surface; the three adapter modules each manage the chain-specific mechanics of submission, confirmation, and proof for their respective networks.

The track credential ladder is: Associate → Practitioner → Engineer → Architect → Sovereign Auditor. The Associate tier is the foundational step. It requires 90 contact hours and 120 self-study hours over six weeks. The Bloom ceiling for the Associate tier is Understand and Apply; analysis, synthesis, and independent ratification are reserved for higher tiers.

The track's governing concepts, as defined in the syllabus, are: `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract`, `TronAnchorTx`, `AnchorWallet`, `EvidenceRecoveryKit`, `AnchorRateLimit`, `ExternalChainObserver`, `ForensicLedger`, `ChainSelectionMatrix`, `SovereignBudgetBook`, and `CrossChainBridgePosture`. All fifteen concepts are assessed. None may be omitted from an Associate's study.

The track is anchored to five regulatory frameworks: FATF Rec 15 (New Technologies), EU MiCAR (Markets in Crypto-Assets Regulation), UK FCA Cryptoasset Financial Promotions Regime, MAS PS-N02 (Singapore) DPT guidelines, and US FinCEN 31 CFR 1010 (MSB obligations). Associates are required to be familiar with all five anchors and to apply them correctly in scenario and viva assessment.

KoreChain anchors the corridor state every 15 minutes on sovereign schedule and within 90 seconds of any individual write operation. Batch compactions complete within 300 seconds. These SLOs are sovereign obligations, not targets; any miss is a Board-reportable event. The anchoring cadence of every 15 minutes is the fundamental tempo of the corridor: it is the heartbeat against which all evidence-production timelines are measured, and it is the baseline against which any anchor delay is assessed as a potential SLO breach.

### 3.3 Failure modes and their defending disciplines

The handbook is structured in part defensively, organised around the failure modes the Kore Nation has documented and guards against in production. Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives in section 4. Associates must be able to name each failure mode, its defending discipline, its module home, and the sovereign evidence consequence.

**ExternalAnchorPayload mishandling.** `ExternalAnchorPayload` is the chain-specific payload embedding a KoreChain root. Incorrect construction — wrong root hash, wrong chain-specific envelope, or unsigned payload — produces an anchor record that cannot be verified by an independent external observer. The failure survives as a Board finding because the anchor record exists but cannot be proved. The defending discipline is payload construction discipline under `KoreChain`.

**ConfirmationDepth mishandling.** `ConfirmationDepth` is the sovereign confirmation depth per external chain. Accepting a transaction as confirmed before it has reached the sovereign depth threshold creates a re-org exposure window. If the external chain re-organises beyond the accepted depth, the anchor is invalidated and the evidence record is orphaned. The defending discipline is confirmation depth governance under `Bitcoin adapter (Nethereum/NBitcoin variants)`.

**FeeMarketOracle mishandling.** `FeeMarketOracle` is the oracle producing dynamic fee bids per chain. Submitting an anchor transaction with a fee below the current market floor results in the transaction sitting unconfirmed in the mempool, potentially indefinitely. The anchor SLO is missed; the anchor record is written with `anchor_pending=true` and cannot be used as sovereign evidence until the anchor completes. The defending discipline is fee market posture under `Ethereum adapter (Nethereum)`.

**ReorgWindow mishandling.** `ReorgWindow` is the maximum allowed depth for reorganisation tolerance. An excessively narrow re-org window creates false finalisation; an excessively wide one delays evidence production beyond acceptable operational windows. The sovereign re-org window is defined per external chain and may not be adjusted without Corridor Chamber ratification. The defending discipline is re-org tolerance configuration under `TRON adapter`.

**BitcoinOpReturn mishandling.** `BitcoinOpReturn` is the OP_RETURN commitment embedding the KoreChain root in a Bitcoin transaction. A malformed OP_RETURN script, an over-sized payload, or a transaction that is not mined produces a null anchor reference. The defending discipline is Bitcoin forensic evidence discipline under `KoreChain`.

**EthereumAnchorContract mishandling.** `EthereumAnchorContract` is the smart contract holding committed roots with governance. An incorrect contract address, a failed governance call, or a contract that has not been ratified by the Corridor Chamber produces an anchor record that the `ForensicLedger` cannot verify. The defending discipline is Ethereum contract governance under `Bitcoin adapter (Nethereum/NBitcoin variants)`.

**TronAnchorTx mishandling.** `TronAnchorTx` is the TRON transaction carrying the anchor payload with governance. A TRON transaction that is not included in a finalised block within the re-org window produces an unconfirmed anchor. The defending discipline is TRON transaction lifecycle management under `Ethereum adapter (Nethereum)`.

**AnchorWallet mishandling.** `AnchorWallet` is the threshold-custody wallet funding external anchors. An underfunded wallet results in transaction submission failure; a wallet whose threshold-custody quorum is unavailable cannot sign and submit anchors. Either condition suspends the corridor until resolved. The defending discipline is wallet custody governance under `TRON adapter`.

**AnchorRateLimit mishandling.** `AnchorRateLimit` is the sovereign-budget rate limit on anchor transactions. Exceeding the rate limit without a waiver produces a `RATE_LIMIT_EXCEPTION`, a Sentinel `CASE_OPEN`, and a Board-reportable event if the breach is sustained. The defending discipline is rate-limit enforcement across all adapter modules.

**ExternalChainObserver unavailability.** `ExternalChainObserver` is the independent external observer co-signing confirmations. If the observer is unavailable, records cannot transition from CONFIRMED (state_code=3) to FINALIZED (state_code=4); evidence that has not reached FINALIZED is provisional only and may not be used in regulatory submissions without an explicit Corridor Chamber waiver. The defending discipline is observer co-signature governance under `Ethereum adapter (Nethereum)`.

**ForensicLedger corruption.** `ForensicLedger` is the ledger indexing external anchor transactions per root. Corruption of the ledger — whether through hardware fault, software error, or malicious action — severs the forensic retrieval path for all affected anchors. Recovery requires the `EvidenceRecoveryKit`, a Sovereign Auditor co-signature, and a Board-reportable corrective action plan. The defending discipline is forensic ledger integrity under `TRON adapter`.

**ChainSelectionMatrix violation.** `ChainSelectionMatrix` governs which external chain anchors which asset class. Operating outside the matrix — anchoring an asset class on a chain not listed as its primary, secondary, or fallback — produces a `CHAIN_SELECTION_VIOLATION` at the gateway and an unanchored transaction. The defending discipline is matrix governance under `KoreChain`.

**SovereignBudgetBook overrun.** `SovereignBudgetBook` is the sovereign treasury book tracking anchor costs. An overrun — total fees exceeding the corridor's budget allocation for the period — requires Corridor Chamber authorisation and is a Board-reportable event. The defending discipline is treasury allocation management under `Bitcoin adapter (Nethereum/NBitcoin variants)`.

**CrossChainBridgePosture misapplication.** `CrossChainBridgePosture` is the posture document describing bridge relationships with each chain. Routing an anchor to a bridge path not ratified in the posture document produces an unratified anchor. The defending discipline is bridge posture ratification under `Ethereum adapter (Nethereum)`.

Each failure mode described above is examinable at the Associate tier. Candidates must be able to name the failure mode, name the defending discipline, name the relevant module, and explain the sovereign evidence consequence.

### 3.4 Regulatory posture

The External Anchors track operates under five regulatory anchors. The Associate tier requires familiarity with all five; higher tiers require the ability to prepare and defend compliance submissions.

**FATF Rec 15 (New Technologies).** This recommendation requires that virtual asset service providers apply risk-based compliance measures to new technologies, including distributed ledger technology. For the External Anchors corridor, FATF Rec 15 governs the evidence discipline for all anchor operations: records must be created, retained, and producible on demand. The sovereign retention period of seven years exceeds the FATF minimum and is not negotiable.

**EU MiCAR (Markets in Crypto-Assets Regulation).** MiCAR establishes a comprehensive regulatory framework for crypto-assets in the European Union. For the External Anchors corridor, MiCAR governs the disclosure, operational continuity, and evidence handling obligations of the corridor operator. Audit trail completeness and regulator-accessible evidence packages are direct MiCAR obligations.

**UK FCA Cryptoasset Financial Promotions Regime.** The UK FCA regime governs the promotion and operation of cryptoasset services in the United Kingdom. For the External Anchors corridor, the regime applies to any operation involving UK-connected counterparties and governs the evidence quality standards for regulatory inspection.

**MAS PS-N02 (Singapore) DPT guidelines.** The Monetary Authority of Singapore Payment Services Notice PS-N02 governs Digital Payment Token service providers. For the External Anchors corridor, MAS PS-N02 governs the operational and evidence standards for operations involving Singapore-connected counterparties and requires prompt anomaly escalation and audit-trail integrity.

**US FinCEN 31 CFR 1010 (MSB obligations).** US FinCEN regulations governing Money Services Businesses require record-keeping, reporting, and compliance programme obligations. For the External Anchors corridor, these obligations govern operations involving US-connected counterparties and require evidence records to be complete, signed, and producible within regulatory timeframes.

No operation on the External Anchors corridor is exempt from this regulatory framework. Associates who are uncertain which anchor governs a specific operation default to the most stringent applicable anchor and escalate.

Associate-level obligations by regulatory anchor:

| Regulatory anchor | Associate obligation |
|---|---|
| FATF Rec 15 (New Technologies) | Name the anchor; state the retention period; explain why it applies to anchor operations |
| EU MiCAR (Markets in Crypto-Assets Regulation) | Name the anchor; state its scope for crypto-asset operators; explain audit trail requirements |
| UK FCA Cryptoasset Financial Promotions Regime | Name the anchor; identify its applicability by counterparty geography; state evidence quality standard |
| MAS PS-N02 (Singapore) DPT guidelines | Name the anchor; explain anomaly escalation obligation; state retention period |
| US FinCEN 31 CFR 1010 (MSB obligations) | Name the anchor; explain record-keeping obligations; state producibility timeframe |

### 3.5 Sovereign doctrine constants

The following constants are sovereign — they are fixed by the Board of Examiners and may not be adjusted at the module, corridor, or operator level without a formal sovereign waiver:

| Constant | Value | Scope |
|---|---|---|
| Bond of Honour | Continuous and absolute | All personnel, all sessions |
| KoreChain anchor cadence | Every 15 minutes (scheduled) | Corridor-wide |
| Write operation anchor SLO | 90 seconds | Individual operations |
| Batch compaction SLO | 300 seconds | Batch operations |
| Evidence HMAC algorithm | HMAC-SHA256 | All signed artefacts |
| Evidence signature algorithm | RSA-4096 | LICK key family |
| Retention period — working submissions | 24 months | Academy records |
| Retention period — moderation bundles | 7 years | Sovereign doctrine |
| Retention period — Bond Court matters | Until matter closed | Bond Court records |
| Re-attestation cadence | Annual abbreviated; full at 24 months | Credential holders |
| Bitcoin confirmation depth | 6 blocks | Bitcoin adapter |
| Ethereum confirmation depth | 12 blocks | Ethereum adapter |
| TRON confirmation depth | 19 blocks | TRON adapter |
| AnchorWallet signing threshold | 3-of-5 | All anchor wallets |
| Fee oracle multiplier (Ethereum) | 1.25x base_fee | Ethereum adapter |
| Fee oracle priority fee (Ethereum) | 2 gwei minimum | Ethereum adapter |
| Fee ceiling (Ethereum) | 200 gwei | Ethereum adapter |
| TransactionState FROZEN | 12 | Sovereign state ordinal |

The Asset Publication Obligation (APO) states govern the readiness posture of anchored assets. The four APO states are:

| APO State | Meaning |
|---|---|
| VISIBLE | Asset record is present and identifiable in the corridor but not yet confirmed |
| DEPENDABLE | Asset record has achieved sovereign confirmation depth and may be relied upon |
| AVAILABLE | Asset record is finalised and available for downstream settlement |
| SPENDABLE | Asset record is cleared for irrevocable transfer operations |

`TransactionState FROZEN=12` is the sovereign state ordinal for a transaction that has been frozen by regulatory instruction, sovereign waiver, or Bond Court order. A frozen transaction may not be released without a countersigned Sovereign Auditor authorisation and a documented KoreChain-anchored resolution record.

### 3.6 Associate tier scope

The Associate tier is the entry point to the External Anchors credential ladder. The table below defines what the Associate is expected to do, and what is beyond their scope.

| Capability | Associate (this tier) | Practitioner and above |
|---|---|---|
| Name all fifteen governing concepts | Required | Required |
| Explain each concept's sovereign meaning | Required | Required |
| Map each concept to its doctrinal pillar | Required | Required |
| Execute standard corridor operations under supervision | Required | Unsupervised |
| Identify failure modes from observable state | Required | Required; must also diagnose |
| Prepare evidence artefacts for inspection | Required | Required; must also attest |
| Defend evidence provenance in oral examination | Required | Required; also in Board |
| Ratify corridor configurations | Not in scope | Practitioner scope |
| Conduct independent audit | Not in scope | Sovereign Auditor scope |
| Exercise architectural authority | Not in scope | Architect scope |
| Counter-sign regulatory submissions | Not in scope | Practitioner scope |


## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

> KoreChain is the sovereign control surface within the External Anchors track. Its primary responsibility is the production and custody of ExternalAnchorPayload — the chain-specific payload embedding a KoreChain root. Its charter encompasses the entire lifecycle of sovereign anchor evidence from initial payload construction through final archival. KoreChain satisfies pillar 1: External chain adapter topology and custody.

`KoreChain` is the sovereign control surface within the External Anchors track. Its primary responsibility is the production and custody of `ExternalAnchorPayload` — the chain-specific payload embedding a KoreChain root. Its charter encompasses the entire lifecycle of sovereign anchor evidence from initial payload construction through final archival.

The charter of `KoreChain` within this track is stated in pillar 1: *External chain adapter topology and custody.* Every action taken under `KoreChain` must be traceable to this pillar. No action is permissible that does not serve the custody and integrity of anchor evidence.

Every production action on `KoreChain` is LICK-signed using HMAC-SHA256 for the message body and RSA-4096 for the envelope signature. The signed action is timestamped at the gateway and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes in a usable evidence state without an `anchor_tx_id` except under a documented sovereign compaction-lag waiver signed by the Corridor Chamber.

`KoreChain` also hosts the `ChainSelectionMatrix` — the configuration artefact that governs which external chain anchors which asset class — and the `BitcoinOpReturn` and `EvidenceRecoveryKit` service surfaces that support forensic retrieval on the Bitcoin side of the corridor. Associates must understand that `KoreChain` is not simply a logging layer; it is the sovereign authority surface through which all external anchor operations gain their doctrinal legitimacy.

#### 4.1.2 Named subsystems

| Subsystem | Role | Pillar |
|---|---|---|
| `ExternalAnchorPayload` service surface | Constructs and routes chain-specific payloads embedding KoreChain roots | 1 — Topology and custody |
| `ConfirmationDepth` service surface | Enforces sovereign confirmation depth thresholds per external chain | 2 — Lifecycle |
| `FeeMarketOracle` service surface | Queries and applies dynamic fee bids to pending anchor transactions | 3 — Fee market posture |
| `ReorgWindow` service surface | Configures and enforces re-org tolerance windows per external chain | 4 — Re-org discipline |
| `BitcoinOpReturn` service surface | Constructs and verifies OP_RETURN commitments for Bitcoin anchors | 5 — Chain forensics |
| `EthereumAnchorContract` service surface | Interfaces with the Ethereum smart contract for cross-chain fallback | 6 — Recovery |
| `TronAnchorTx` service surface | Constructs and submits TRON anchor transactions | 1 — Topology and custody |
| `EvidenceRecoveryKit` service surface | Executes evidence reconstruction from raw chain data | 2 — Lifecycle |
| `ChainSelectionMatrix` service surface | Determines which external chain anchors which asset class | 1 — Topology and custody |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary sovereign identifier for the record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference; must match caller entitlement | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle; must be a KoreID-enrolled persona | 7 years |
| `state_code` | smallint | Canonical state ordinal: 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=CONFIRMED, 4=FINALIZED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer; must resolve to a verifiable object | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null only if anchor_pending=true | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met; false once anchor_tx_id is populated | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change; set by gateway on receipt | 7 years |
| `chain_type` | varchar(32) | External chain identifier: 'bitcoin', 'ethereum', 'tron', or fallback variants | 7 years |
| `external_tx_hash` | varchar(128) | Hash of the external chain transaction carrying the anchor payload | 7 years |
| `confirmation_depth_achieved` | smallint | Depth of confirmations observed on the external chain at finalisation | 7 years |
| `fee_paid_native` | bigint | Fee paid in chain-native units (satoshi / gwei / SUN) | 7 years |
| `reorg_window_applied` | smallint | Re-org window configuration ordinal applied to this anchor | 7 years |
| `lick_signature` | varchar(512) | RSA-4096 LICK envelope signature of the anchor record | 7 years |
| `hmac_body` | varchar(128) | HMAC-SHA256 of the canonical record body before signing | 7 years |

#### 4.1.4 Sovereign API surfaces

All calls require a LICK-signed `Authorization` header using the RSA-4096 LICK key family and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the caller persona.

- `GET /v1/external-anchors/korechain/status` — Returns the current health and operational status of the KoreChain module. Response includes last anchor timestamp, SLO compliance flag, and active corridor references.
- `GET /v1/external-anchors/korechain/evidence/{id}` — Retrieves a specific evidence record by `korechain_id`. Returns the full canonical record including `anchor_tx_id` and LICK signature.
- `GET /v1/external-anchors/korechain/evidence/search` — Searches evidence records by corridor, persona, state code, or time window. Paginated; maximum 500 records per page.
- `GET /v1/external-anchors/korechain/anchor/verify/{tx_id}` — Verifies that a given `anchor_tx_id` exists on the sovereign KoreChain and returns the verification proof.
- `GET /v1/external-anchors/korechain/chain-selection-matrix` — Returns the current `ChainSelectionMatrix` configuration, including primary, secondary, and fallback chains per asset class.
- `POST /v1/external-anchors/korechain/review` — Submits a corridor operation for KoreChain review. Body must be a LICK-signed JSON envelope containing the corridor reference and operation details.
- `POST /v1/external-anchors/korechain/attest` — Creates an attestation record for a completed operation. Body must include the evidence reference and the attestor persona.
- `POST /v1/external-anchors/korechain/anchor` — Requests an anchor of a pending record. Used when `anchor_pending=true` and the operator is expediting within the compaction window.
- `DELETE /v1/external-anchors/korechain/evidence/{id}/retract` — Sovereign-auditor-only: retracts an evidence record. Requires a 3-of-5 quorum signature in the request body.

#### 4.1.5 `ExternalAnchorPayload` — deep concept coverage

`ExternalAnchorPayload` is the chain-specific payload embedding a KoreChain root in an external chain transaction. It is the primary evidence object produced by the External Anchors corridor and the first concept a candidate must master.

**Definition.** The `ExternalAnchorPayload` is a structured binary envelope constructed by the `KoreChain` module. It contains: the KoreChain root hash (32 bytes, SHA-256); the corridor reference (truncated to fit the chain-specific payload limit); the sovereign timestamp (Unix epoch, 8 bytes); and the LICK HMAC-SHA256 of the preceding fields. The envelope is then serialised into the format required by the target external chain: OP_RETURN script for Bitcoin, calldata for Ethereum, memo field for TRON.

**What an Associate must be able to do.**
1. Define `ExternalAnchorPayload` verbatim.
2. Identify the chain-specific serialisation format for Bitcoin, Ethereum, and TRON.
3. Explain the sovereign consequence of a missing or malformed payload.
4. Locate the record in the audit trail within three minutes of a panel request.
5. Name the doctrinal pillar the concept satisfies (pillar 1).

**Worked example — Bitcoin.** The operator calls `POST /v1/external-anchors/korechain/anchor` with `chain_type=bitcoin` and `root_hash=a3f4...` (32-byte hex). The `KoreChain` module constructs the `ExternalAnchorPayload` envelope:

```
payload_body = sha256_root(32 bytes)
             + corridor_ref(truncated to 24 bytes)
             + timestamp(8 bytes, Unix epoch)
hmac_body    = HMAC-SHA256(payload_body, lick_key)
opreturn_payload = payload_body + hmac_body[0:8]   # 72 bytes total, within 80-byte limit
```

The Bitcoin adapter constructs a transaction with one OP_RETURN output containing `opreturn_payload` and one change output. The transaction is signed by `AnchorWallet` (3-of-5 threshold) and broadcast. The KoreChain gateway records `korechain_id=550e8400-e29b-41d4-a716-446655440001`, `state_code=2` (PENDING), `chain_type=bitcoin`, `external_tx_hash=null` (populated on mining). Once the Bitcoin transaction is mined and reaches `ConfirmationDepth=6`, the record transitions to `state_code=3` (CONFIRMED) and `external_tx_hash` is populated.

**Worked example — Ethereum.** For `chain_type=ethereum`, the payload is ABI-encoded as `commitRoot(bytes32 root, bytes32 corridorRef, uint256 timestamp)` calldata and submitted to the `EthereumAnchorContract`. The contract emits a `RootCommitted(bytes32 indexed root, uint256 indexed commitmentId, uint256 blockNumber)` event. The `ExternalChainObserver` co-signs the commitment, and the record transitions to `state_code=3` once `ConfirmationDepth=12` is reached.

**Worked example — TRON.** For `chain_type=tron`, the payload is hex-encoded and placed in the TRON transaction memo field (maximum 512 bytes). The `TRON adapter` constructs and submits the `TronAnchorTx`. The record transitions to `state_code=3` once `ConfirmationDepth=19` is reached.

**State transition for ExternalAnchorPayload.**

| State | Code | Condition |
|---|---|---|
| PENDING | 2 | Payload constructed; external transaction not yet mined |
| ACCEPTED | 1 | External transaction mined; below sovereign confirmation depth |
| CONFIRMED | 3 | Sovereign confirmation depth achieved |
| FINALIZED | 4 | Re-org window elapsed without invalidating re-org |
| REJECTED | 0 | Payload malformed or submission failed |
| STUCK | 5 | Transaction unconfirmed beyond operational window |

**Failure mode.** If the payload exceeds the chain-specific size limit (80 bytes for Bitcoin OP_RETURN), the submission is rejected at the adapter layer with `reason=payload_oversized`. The operator must truncate the corridor reference, re-sign the envelope, and re-submit. The failed submission is logged with `state_code=0` (REJECTED) and retained for audit.

#### 4.1.6 `BitcoinOpReturn` — deep concept coverage

`BitcoinOpReturn` is the OP_RETURN commitment embedding the KoreChain root in a Bitcoin transaction. It is the Bitcoin-specific realisation of the `ExternalAnchorPayload` and the primary Bitcoin forensic evidence artefact.

**Definition.** Bitcoin's OP_RETURN opcode marks a transaction output as provably unspendable and allows up to 80 bytes of arbitrary data to be embedded in the output. The `KoreChain` module uses this mechanism to embed the `ExternalAnchorPayload` in a Bitcoin transaction, creating a publicly verifiable, immutable commitment to the KoreChain root on the Bitcoin blockchain.

**What an Associate must be able to do.**
1. Name the concept and state the 80-byte limit.
2. Describe the forensic retrieval path using the `ForensicLedger` and the `EvidenceRecoveryKit`.
3. Explain the sovereign consequence of a malformed OP_RETURN (null anchor reference; Board finding).
4. Map the concept to pillar 5 (chain-specific forensics and evidence retrieval).

**Worked example.** A settlement window closes. The `KoreChain` module constructs the `ExternalAnchorPayload` for the window's final root hash `b7c1...`. The payload is serialised as: `OP_RETURN <32-byte KoreChain root> <8-byte timestamp> <8-byte HMAC prefix>`. The Bitcoin adapter constructs a transaction with one OP_RETURN output and one change output returning unused funds to the `AnchorWallet`. The transaction is signed by the `AnchorWallet` (3-of-5 quorum) and broadcast. The transaction hash is `3a9f2c...`. Once mined with `ConfirmationDepth=6`, the `external_tx_hash=3a9f2c...` is stored in the KoreChain record and `state_code` transitions to `3` (CONFIRMED).

**Forensic retrieval.** To retrieve the `BitcoinOpReturn` evidence for a specific root, the operator uses the `EvidenceRecoveryKit`: (1) query the `ForensicLedger` using `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/search?root_hash=b7c1...` to obtain the `btc_tx_hash`; (2) retrieve the raw Bitcoin transaction using the sandbox Bitcoin CLI; (3) extract the OP_RETURN output; (4) verify the HMAC against the KoreChain record. The verification confirms the payload is authentic and unmodified.

```bash
# Step 2: retrieve raw Bitcoin transaction from full node
bitcoin-cli getrawtransaction 3a9f2c... true
# Step 3: extract OP_RETURN data (vout[0].scriptPubKey.asm will contain OP_RETURN <hex>)
```

#### 4.1.7 `EvidenceRecoveryKit` — deep concept coverage

`EvidenceRecoveryKit` is the runbook for reconstructing anchor evidence from raw chain data. It is invoked when: an evidence record has been corrupted; an `anchor_tx_id` cannot be resolved; or a regulator requests reconstruction of historical evidence from first principles.

**Definition.** The kit specifies a four-step procedure: (1) query the `ForensicLedger` for the `external_tx_hash` of the target record; (2) retrieve the raw transaction from an external chain full node using the chain-specific CLI commands; (3) verify the HMAC-SHA256 of the extracted payload against the KoreChain record; (4) produce an attested reconstruction record signed by the operator and counter-signed by a Sovereign Auditor. The operator's invocation of the kit is itself an evidence-generating event: it is logged, LICK-signed, and anchored.

**What an Associate must be able to do.**
1. Name the four invocation conditions.
2. Describe the four-step procedure.
3. State that Associates do not invoke the kit themselves — invocation is a Practitioner-and-above action.
4. Explain the escalation obligation: Associates recognise conditions, escalate to Practitioner, and preserve state.

**Invocation conditions table.**

| Condition | Trigger | Associate action |
|---|---|---|
| Evidence record corrupted | Hash mismatch on nightly reconciliation | Escalate immediately; do not modify the record |
| `anchor_tx_id` unresolvable | Verify endpoint returns 404 | Escalate; record the 404 response as evidence |
| Regulator reconstruction request | Formal regulatory demand | Escalate to Practitioner and Lead Faculty; preserve all related records |
| Board inspection request | Board notice of review | Escalate to Lead Faculty; provide all accessible record identifiers |

#### 4.1.8 `ChainSelectionMatrix` — governance surface

`ChainSelectionMatrix` governs which external chain anchors which asset class. It is a configuration artefact held within `KoreChain` and ratified by the Corridor Chamber before any new asset class is brought onto the corridor. The matrix maps `asset_class` to `primary_chain` + `secondary_chain` + `fallback_chain`. Any change to the matrix requires a Corridor Chamber ratification quorum and is anchored on KoreChain.

**What an Associate must be able to do.**
1. Name the concept and explain its governance role.
2. Describe the consequence of operating on an un-ratified chain for a given asset class (submission rejected at gateway; `reason=chain_selection_violation`).
3. Identify the Corridor Chamber as the ratification authority.

**Example matrix entry.**

| Asset class | Primary chain | Secondary chain | Fallback chain |
|---|---|---|---|
| Sovereign settlement | Bitcoin | Ethereum | TRON |
| Digital asset transfer | Ethereum | TRON | Bitcoin |
| Micro-settlement | TRON | Ethereum | Bitcoin |


### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

> Bitcoin adapter (Nethereum/NBitcoin variants) is the sovereign module responsible for the Bitcoin-specific mechanics of the anchor transaction lifecycle. Its primary responsibility is the production of confirmable, sovereign-depth Bitcoin anchor transactions and the evidence records attesting to their confirmation. It satisfies pillar 2: Anchor transaction lifecycle — submit, confirm, prove.

`Bitcoin adapter (Nethereum/NBitcoin variants)` wraps NBitcoin for raw Bitcoin transaction construction (key derivation, input selection, OP_RETURN output construction, fee computation) and optionally Nethereum for any cross-chain bridging surfaces. The sovereign posture of the module is conservative: it over-estimates fee requirements, applies the maximum configured `ConfirmationDepth`, and never marks a transaction as confirmed before the sovereign depth is achieved.

Every production action on `Bitcoin adapter (Nethereum/NBitcoin variants)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. The module's evidence surface is the `bitcoin_adapte_id` record family.

#### 4.2.2 Named subsystems

| Subsystem | Role | Pillar |
|---|---|---|
| `ConfirmationDepth` service surface | Enforces sovereign Bitcoin confirmation depth (default 6 blocks) | 2 — Lifecycle |
| `FeeMarketOracle` service surface | Queries Bitcoin mempool fee market for dynamic fee bids | 3 — Fee market posture |
| `ReorgWindow` service surface | Configures Bitcoin re-org tolerance (default 6 blocks, aligned with ConfirmationDepth) | 4 — Re-org discipline |
| `BitcoinOpReturn` service surface | Constructs OP_RETURN output for the anchor payload | 5 — Chain forensics |
| `EthereumAnchorContract` service surface | Manages cross-chain bridge posture to the Ethereum anchor contract | 6 — Recovery |
| `TronAnchorTx` service surface | Routes fallback anchor submission to TRON when Bitcoin is unavailable | 1 — Topology |
| `AnchorWallet` service surface | Signs and submits Bitcoin transactions from the threshold-custody wallet | 2 — Lifecycle |
| `AnchorRateLimit` service surface | Enforces sovereign rate limit on Bitcoin anchor submissions | 3 — Fee posture |
| `SovereignBudgetBook` service surface | Records anchor cost against the sovereign treasury allocation | 2 — Lifecycle |
| `ForensicLedger` service surface | Indexes all Bitcoin anchor transactions for forensic retrieval | 5 — Chain forensics |

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bitcoin_adapte_id` | UUIDv4 PK | Primary sovereign identifier for the Bitcoin adapter record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=CONFIRMED, 4=FINALIZED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `btc_tx_hash` | varchar(64) | Bitcoin transaction hash (txid, 32 bytes hex) | 7 years |
| `btc_block_height` | bigint | Bitcoin block height at which the transaction was confirmed | 7 years |
| `confirmation_depth` | smallint | Number of Bitcoin block confirmations observed | 7 years |
| `fee_sat_per_vbyte` | numeric(18,8) | Fee rate in satoshis per virtual byte at submission | 7 years |
| `total_fee_sat` | bigint | Total fee paid in satoshis for the anchor transaction | 7 years |
| `reorg_window_blocks` | smallint | Re-org window in blocks applied to this anchor submission | 7 years |
| `opreturn_payload_hex` | varchar(160) | Hex-encoded OP_RETURN payload (max 80 bytes = 160 hex characters) | 7 years |
| `wallet_ref` | varchar(128) | AnchorWallet identifier used for transaction signing | 7 years |
| `budget_ref` | varchar(64) | SovereignBudgetBook allocation reference for fee debit | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/status` — Module health, last anchor timestamp, and current mempool fee estimate.
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{id}` — Retrieve a specific Bitcoin adapter evidence record by `bitcoin_adapte_id`.
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/search` — Search records by corridor, persona, state code, or time window. Paginated.
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/fee-estimate` — Returns the current `FeeMarketOracle` estimate in satoshis per virtual byte, with priority tiers (slow, standard, fast).
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/confirmation/{tx_hash}` — Returns the current confirmation depth for a given Bitcoin transaction hash.
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/forensic-ledger/search` — Queries the `ForensicLedger` for anchor records by root hash, time window, or state.
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/review` — Submits a corridor operation for review. LICK-signed envelope required.
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/attest` — Creates an attestation for a confirmed Bitcoin anchor.
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/anchor` — Submits a new Bitcoin anchor transaction.

All endpoints require LICK-signed `Authorization` and `X-Kore-Corridor` headers. HTTP 401 with Sentinel `CASE_OPEN` on failure.

#### 4.2.5 `ConfirmationDepth` — deep concept coverage

`ConfirmationDepth` is the sovereign confirmation depth per external chain. For Bitcoin, the sovereign confirmation depth is six blocks (approximately 60 minutes at average 10-minute block time). This value is fixed by the Board of Examiners. It may be increased for high-value asset classes at the discretion of the Corridor Chamber, but may not be reduced without a formal sovereign waiver.

**Definition.** A Bitcoin transaction is considered provisionally accepted once it is included in the mempool (state_code=2, PENDING). It transitions to CONFIRMED (state_code=3) once the block containing it has been followed by five additional blocks (total depth = 6). It transitions to FINALIZED (state_code=4) once the re-org window has elapsed without a reorganisation invalidating the anchor block.

**What an Associate must be able to do.**
1. State the sovereign depth of 6 for Bitcoin, 12 for Ethereum, 19 for TRON.
2. Explain the state transition from PENDING through CONFIRMED to FINALIZED.
3. Describe the operational consequence of an inadequate confirmation depth (re-org exposure window).
4. Identify the STUCK state and name the Sentinel event it generates.

**State machine for Bitcoin confirmation.**

| State | Code | Condition | Evidence usable? |
|---|---|---|---|
| PENDING | 2 | Transaction in mempool; 0 confirmations | No |
| ACCEPTED | 1 | Transaction included in one block; 1 confirmation | No |
| CONFIRMED | 3 | Six block confirmations achieved | Yes (provisional) |
| FINALIZED | 4 | Re-org window elapsed; no invalidating re-org | Yes (sovereign) |
| STUCK | 5 | Unconfirmed for more than the operational window | Escalate |

**Worked example.** An anchor transaction is broadcast at block height 850,000. The `Bitcoin adapter` polls the Bitcoin full node every 30 seconds. At block height 850,006, the transaction has six confirmations. The module updates the record: `confirmation_depth=6`, `state_code=3`, `btc_block_height=850000`. The evidence SLO clock stops when the record transitions to CONFIRMED. The anchor record becomes usable as provisional sovereign evidence; it becomes fully sovereign evidence at FINALIZED.

**Failure mode.** If Bitcoin network congestion causes the transaction to remain unconfirmed beyond the operational window, the record enters `state_code=5` (STUCK). The operator investigates: checks the `FeeMarketOracle` for fee adequacy, checks the mempool for the transaction, and decides whether to replace-by-fee (RBF) or wait. The STUCK state is a Sentinel `CASE_OPEN` event.

#### 4.2.6 `EthereumAnchorContract` — deep concept coverage

`EthereumAnchorContract` is the smart contract holding committed roots with governance. Within `Bitcoin adapter (Nethereum/NBitcoin variants)`, this concept appears in the context of cross-chain bridge posture and recovery under external network stress (pillar 6).

**Definition.** The `EthereumAnchorContract` is a sovereign-ratified Ethereum smart contract deployed at a fixed, Corridor-Chamber-registered address. It exposes a `commitRoot(bytes32 root, bytes32 corridorRef, uint256 timestamp)` function callable only by the `AnchorWallet`. Committed roots are stored in a mapping indexed by sequential commitment ID and emitted as `RootCommitted` events. The contract is upgradeable only through the Corridor Chamber's governance process, requiring a 3-of-5 multisig.

**What an Associate must be able to do.**
1. Name the concept and explain its governance mechanism.
2. Describe the recovery scenario in which the contract is invoked as a Bitcoin fallback.
3. State that the contract address is Corridor-Chamber-registered and may not be changed by an operator.

**Worked example.** The Bitcoin network is under extended congestion. The `ChainSelectionMatrix` triggers a fallback to Ethereum for the affected asset class. The `Bitcoin adapter` routes the anchor to the `EthereumAnchorContract` via the cross-chain bridge surface. The contract call is signed by the `AnchorWallet`, submitted to the Ethereum network, and confirmed at depth 12. The `bitcoin_adapte_id` record is updated with `chain_type=ethereum_fallback` and the `external_tx_hash` of the Ethereum transaction.

#### 4.2.7 `AnchorRateLimit` — deep concept coverage

`AnchorRateLimit` is the sovereign-budget rate limit on anchor transactions. It controls how many anchor transactions the `Bitcoin adapter` may submit per time window. The default is one anchor per 15-minute sovereign cadence; the maximum burst is three per hour under a documented waiver. Exceeding the rate limit produces a `RATE_LIMIT_EXCEPTION` and a Sentinel `CASE_OPEN`.

**What an Associate must be able to do.**
1. State the default rate limit (one per 15-minute cadence).
2. Explain the consequence of a breach (`RATE_LIMIT_EXCEPTION`, `CASE_OPEN`).
3. Describe the waiver procedure for burst operations.

#### 4.2.8 `SovereignBudgetBook` and `ForensicLedger`

`SovereignBudgetBook` is the sovereign treasury book tracking anchor costs. It records every fee paid by the `Bitcoin adapter` against a budget allocation identified by `budget_ref`. At period close, the book is reconciled against the corridor's treasury allocation. Overruns require Corridor Chamber authorisation and are a Board-reportable event. Associates must be able to name the concept, explain the reconciliation obligation, and identify an overrun as a Board-reportable event.

`ForensicLedger` is the ledger indexing external anchor transactions per root. It provides the primary lookup surface for forensic retrieval: given a KoreChain root hash, the `ForensicLedger` returns the `external_tx_hash` on each chain where the root was anchored. It is the starting point for all `EvidenceRecoveryKit` operations. Associates must be able to name the concept, explain its role as the forensic retrieval entry point, and demonstrate its use in the `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/forensic-ledger/search` endpoint.


### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

> Ethereum adapter (Nethereum) is the sovereign module responsible for Ethereum-specific anchor mechanics. Its primary responsibility is the management of fee market posture and the submission and confirmation of Ethereum anchor transactions via the EthereumAnchorContract. It satisfies pillar 3: Fee market posture and sovereign budget envelope.

`Ethereum adapter (Nethereum)` wraps Nethereum for all Ethereum interactions: RPC calls to Ethereum full nodes, ABI encoding for contract calls, EIP-1559 fee market queries, and transaction signing. The sovereign posture of the module is: use the `FeeMarketOracle` for every fee decision; never submit a transaction with a fee below the oracle's recommendation; always use the EIP-1559 transaction format.

Every production action on `Ethereum adapter (Nethereum)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO.

#### 4.3.2 Named subsystems

| Subsystem | Role | Pillar |
|---|---|---|
| `FeeMarketOracle` service surface | Queries Ethereum mempool and EIP-1559 fee parameters for dynamic bids | 3 — Fee market posture |
| `ReorgWindow` service surface | Configures Ethereum re-org tolerance (default 12 blocks) | 4 — Re-org discipline |
| `BitcoinOpReturn` service surface | Routes fallback Bitcoin anchoring when Ethereum fee ceiling is breached | 5 — Chain forensics |
| `EthereumAnchorContract` service surface | Calls commitRoot on the sovereign Ethereum smart contract | 6 — Recovery |
| `TronAnchorTx` service surface | Routes fallback TRON anchoring when both Ethereum and Bitcoin are unavailable | 1 — Topology |
| `AnchorWallet` service surface | Signs and submits Ethereum transactions from the threshold-custody wallet | 2 — Lifecycle |
| `EvidenceRecoveryKit` service surface | Recovers Ethereum anchor evidence from node and contract event logs | 2 — Lifecycle |
| `ExternalChainObserver` service surface | Co-signs confirmations from an independent Ethereum node | 5 — Chain forensics |
| `CrossChainBridgePosture` service surface | Defines bridge routing conditions between Ethereum and other chains | 3 — Fee posture |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `ethereum_adapt_id` | UUIDv4 PK | Primary sovereign identifier for the Ethereum adapter record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=CONFIRMED, 4=FINALIZED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `eth_tx_hash` | varchar(66) | Ethereum transaction hash (0x-prefixed, 32 bytes) | 7 years |
| `eth_block_number` | bigint | Ethereum block number at which the transaction was confirmed | 7 years |
| `confirmation_depth` | smallint | Number of Ethereum block confirmations observed | 7 years |
| `base_fee_gwei` | numeric(18,9) | EIP-1559 base fee in gwei at the time of submission | 7 years |
| `priority_fee_gwei` | numeric(18,9) | EIP-1559 priority fee (miner tip) in gwei | 7 years |
| `max_fee_gwei` | numeric(18,9) | Maximum fee cap submitted to the network | 7 years |
| `gas_used` | bigint | Gas consumed by the anchor contract call | 7 years |
| `contract_address` | varchar(42) | Ethereum address of the EthereumAnchorContract called | 7 years |
| `root_committed` | varchar(66) | KoreChain root committed to the contract (0x-prefixed, 32 bytes) | 7 years |
| `observer_signature` | varchar(512) | ExternalChainObserver co-signature for the confirmed anchor | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/external-anchors/ethereum_adapter_nethereum/status` — Module health, last anchor, and current EIP-1559 fee market snapshot.
- `GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}` — Retrieve a specific Ethereum adapter evidence record by `ethereum_adapt_id`.
- `GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/search` — Search records by corridor, persona, state, or time window. Paginated.
- `GET /v1/external-anchors/ethereum_adapter_nethereum/fee-market` — Returns the current `FeeMarketOracle` recommendation: `base_fee`, `priority_fee`, `max_fee`, and `gas_estimate`.
- `GET /v1/external-anchors/ethereum_adapter_nethereum/contract/roots` — Returns all roots committed to the `EthereumAnchorContract`, paginated by commitment ID.
- `GET /v1/external-anchors/ethereum_adapter_nethereum/observer/status` — Returns the `ExternalChainObserver` synchronisation status and last co-signature timestamp.
- `POST /v1/external-anchors/ethereum_adapter_nethereum/review` — Submits a corridor operation for review. LICK-signed envelope required.
- `POST /v1/external-anchors/ethereum_adapter_nethereum/attest` — Creates an attestation for a confirmed Ethereum anchor.
- `POST /v1/external-anchors/ethereum_adapter_nethereum/anchor` — Submits a new Ethereum anchor transaction via the `EthereumAnchorContract`.

#### 4.3.5 `FeeMarketOracle` — deep concept coverage

`FeeMarketOracle` is the oracle producing dynamic fee bids per chain. For Ethereum, it implements EIP-1559 fee market logic: it queries the current `base_fee` from the latest block header, applies a configured multiplier (sovereign default: 1.25x), and adds a `priority_fee` (sovereign default: 2 gwei minimum) to produce the `max_fee` recommendation.

**Definition.** The oracle is the authoritative fee source for the Ethereum adapter. No Ethereum anchor transaction may be submitted without a current `FeeMarketOracle` consultation. The consultation timestamp and its output values (`base_fee_gwei`, `priority_fee_gwei`, `max_fee_gwei`) are logged as part of the `ethereum_adapt_id` record.

**What an Associate must be able to do.**
1. Explain the EIP-1559 oracle logic: `max_fee = base_fee * 1.25 + priority_fee`.
2. State the 1.25x multiplier and 2 gwei priority fee as sovereign constants.
3. Describe the fee ceiling breach procedure (Sentinel alert, pause submission, Corridor Chamber waiver or TRON fallback).
4. Map the concept to pillar 3 (fee market posture and sovereign budget envelope).

**Worked example.** At submission time, the Ethereum latest block has `base_fee=45 gwei`. The oracle applies 1.25x multiplier: adjusted base = 56.25 gwei. Priority fee = 2 gwei. Max fee = 58.25 gwei. The anchor transaction is submitted with `max_fee_gwei=58.25` and `priority_fee_gwei=2`. The transaction is included in the next block at `base_fee=45 gwei`; the unused max fee is returned to the `AnchorWallet` by the Ethereum protocol. The `ethereum_adapt_id` record logs `base_fee_gwei=45`, `priority_fee_gwei=2`, `max_fee_gwei=58.25`.

**Fee ceiling breach.** If the Ethereum network is congested and the `base_fee` spikes above 200 gwei (sovereign ceiling), the oracle emits a `FEE_CEILING_BREACH` event and the adapter pauses submission. The operator receives a Sentinel alert and must either: (a) obtain an emergency fee ceiling waiver from the Corridor Chamber; or (b) route the anchor to the TRON fallback via the `CrossChainBridgePosture`. Both actions are evidence-generating events logged in the `ethereum_adapt_id` record.

#### 4.3.6 `TronAnchorTx` — deep concept coverage

`TronAnchorTx` is the TRON transaction carrying the anchor payload with governance. Within `Ethereum adapter (Nethereum)`, `TronAnchorTx` appears primarily as a fallback routing target: when the Ethereum adapter is unavailable or fee-capped, the anchor payload is routed to the TRON adapter for submission.

**What an Associate must be able to do.**
1. Name the concept and describe the TRON memo field payload.
2. Explain the fallback routing from Ethereum to TRON.
3. State the sovereign TRON confirmation depth (19 blocks).

**Worked example.** The Ethereum `FeeMarketOracle` triggers `FEE_CEILING_BREACH` at `base_fee=215 gwei`. The `CrossChainBridgePosture` routes the anchor to TRON. The `Ethereum adapter` records `chain_type=tron_fallback` and passes the payload to the `TRON adapter` module. The `TRON adapter` constructs and submits the `TronAnchorTx`. The `ethereum_adapt_id` record is updated with the TRON `external_tx_hash` once the TRON transaction achieves 19 confirmations.

#### 4.3.7 `ExternalChainObserver` — deep concept coverage

`ExternalChainObserver` is the independent external observer co-signing confirmations. It operates an independent Ethereum full node — not operated by the Kore Nation — and co-signs every confirmed anchor with its own LICK-equivalent signature. The co-signature is stored in `observer_signature` on the `ethereum_adapt_id` record.

**Definition.** The observer is a sovereign attestation mechanism providing a second, independent verification that a given root was committed to the Ethereum chain at the stated block and transaction hash. Board and regulator inspections may request the observer's independent records as a cross-check. The observer's signature is mandatory for a record to reach `state_code=4` (FINALIZED).

**What an Associate must be able to do.**
1. Name the concept and explain the independence requirement.
2. State that the observer's co-signature is mandatory for FINALIZED status.
3. Describe what happens when the observer is unavailable (records cannot reach FINALIZED; evidence is provisional only).

#### 4.3.8 `CrossChainBridgePosture` — governance surface

`CrossChainBridgePosture` is the posture document describing bridge relationships between the Ethereum adapter and each other chain. It is a sovereign configuration artefact ratified by the Corridor Chamber. It defines: the primary chain, secondary chain, and fallback chain for each asset class; the conditions under which bridge routing is triggered; and the evidence obligations for each routing decision.

**What an Associate must be able to do.**
1. Name the concept and state that it is a Corridor-Chamber-ratified configuration artefact.
2. Explain that it governs the routing of anchor payloads between chains under stress or fee ceiling conditions.
3. Describe the consequence of routing on an un-ratified bridge path (unratified anchor; `reason=bridge_posture_violation`).


### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

> TRON adapter is the sovereign module responsible for TRON-specific anchor mechanics. Its primary responsibility is the management of ReorgWindow — the maximum allowed depth for reorganisation tolerance — and the submission and confirmation of TRON anchor transactions. It satisfies pillar 4: Re-org tolerance and confirmation depth discipline.

The TRON network produces blocks approximately every 3 seconds, giving it a significantly shorter block time than Bitcoin or Ethereum. The sovereign confirmation depth for TRON (19 blocks, approximately 57 seconds) is calibrated to achieve a similar chronological confirmation window to Bitcoin and Ethereum while accounting for TRON's block time. The module's primary risk is TRON network re-organisations, which, while rare, have occurred in the network's history.

#### 4.4.2 Named subsystems

| Subsystem | Role | Pillar |
|---|---|---|
| `ReorgWindow` service surface | Configures and enforces TRON re-org tolerance (default 19 blocks) | 4 — Re-org discipline |
| `BitcoinOpReturn` service surface | Routes fallback Bitcoin anchoring when TRON is unavailable | 5 — Chain forensics |
| `EthereumAnchorContract` service surface | Routes fallback Ethereum anchoring when TRON is unavailable | 6 — Recovery |
| `TronAnchorTx` service surface | Constructs and submits TRON anchor transactions with governance | 1 — Topology |
| `AnchorWallet` service surface | Signs and submits TRON transactions from the threshold-custody wallet | 2 — Lifecycle |
| `EvidenceRecoveryKit` service surface | Recovers TRON anchor evidence from node and memo records | 2 — Lifecycle |
| `AnchorRateLimit` service surface | Enforces sovereign rate limit for TRON anchor submissions | 3 — Fee posture |
| `ForensicLedger` service surface | Indexes all TRON anchor transactions per KoreChain root | 5 — Chain forensics |
| `ExternalAnchorPayload` service surface | Serialises the anchor payload into the TRON transaction memo field | 1 — Topology |
| `ConfirmationDepth` service surface | Enforces TRON confirmation depth (default 19 blocks) | 2 — Lifecycle |

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `tron_adapter_id` | UUIDv4 PK | Primary sovereign identifier for the TRON adapter record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=CONFIRMED, 4=FINALIZED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `tron_tx_hash` | varchar(64) | TRON transaction hash | 7 years |
| `tron_block_number` | bigint | TRON block number at which the transaction was confirmed | 7 years |
| `confirmation_depth` | smallint | Number of TRON block confirmations observed | 7 years |
| `reorg_window_blocks` | smallint | Re-org window in TRON blocks applied to this anchor | 7 years |
| `energy_used` | bigint | TRON energy consumed by the anchor transaction | 7 years |
| `bandwidth_used` | bigint | TRON bandwidth consumed by the anchor transaction | 7 years |
| `memo_payload_hex` | varchar(512) | Hex-encoded payload placed in the TRON transaction memo field | 7 years |
| `wallet_ref` | varchar(128) | AnchorWallet TRON key identifier used for signing | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/external-anchors/tron_adapter/status` — Module health, last TRON anchor timestamp, and current TRON network block production rate.
- `GET /v1/external-anchors/tron_adapter/evidence/{id}` — Retrieve a specific TRON adapter evidence record by `tron_adapter_id`.
- `GET /v1/external-anchors/tron_adapter/evidence/search` — Search records by corridor, persona, state, or time window. Paginated.
- `GET /v1/external-anchors/tron_adapter/reorg-status` — Returns current TRON network fork risk assessment and re-org window compliance status.
- `GET /v1/external-anchors/tron_adapter/confirmation/{tx_hash}` — Returns the current confirmation depth for a given TRON transaction hash.
- `GET /v1/external-anchors/tron_adapter/forensic-ledger/search` — Queries the TRON `ForensicLedger` for anchor records by root hash or time window.
- `POST /v1/external-anchors/tron_adapter/review` — Submits a corridor operation for review. LICK-signed envelope required.
- `POST /v1/external-anchors/tron_adapter/attest` — Creates an attestation for a confirmed TRON anchor.
- `POST /v1/external-anchors/tron_adapter/anchor` — Submits a new TRON anchor transaction.

#### 4.4.5 `ReorgWindow` — deep concept coverage

`ReorgWindow` is the maximum allowed depth for reorganisation tolerance. For TRON, the sovereign re-org window is 19 blocks (approximately 57 seconds at 3-second block time). This value exceeds the longest historically observed TRON re-organisation depth and is fixed by the Board of Examiners. Adjustments require Corridor Chamber ratification.

**Definition.** A TRON transaction is considered PENDING once broadcast (state_code=2). It becomes CONFIRMED (state_code=3) once 19 blocks have been appended after the block containing it. It becomes FINALIZED (state_code=4) once the re-org window of 19 blocks has elapsed without the `TRON adapter` observing a chain reorganisation that invalidates the anchor block.

**What an Associate must be able to do.**
1. State the sovereign TRON re-org window (19 blocks).
2. Explain the distinction between CONFIRMED and FINALIZED.
3. Describe the operational response to a TRON network pause: monitor `reorg-status`, initiate `compaction_lag_waiver`, escalate to Corridor Chamber.

**State machine for TRON confirmation.**

| State | Code | Condition | Evidence usable? |
|---|---|---|---|
| PENDING | 2 | Transaction broadcast; 0 confirmations | No |
| ACCEPTED | 1 | Transaction included in one block; 1 confirmation | No |
| CONFIRMED | 3 | Nineteen block confirmations achieved | Yes (provisional) |
| FINALIZED | 4 | Re-org window elapsed; no invalidating re-org | Yes (sovereign) |
| STUCK | 5 | Unconfirmed beyond operational window | Escalate |

**Worked example.** A TRON anchor is broadcast at block 65,000,000. The `TRON adapter` polls every 10 seconds. At block 65,000,019, the transaction has 19 confirmations. The module updates: `confirmation_depth=19`, `state_code=3`, `tron_block_number=65000000`. Evidence becomes provisionally usable. After the re-org window elapses with no invalidating re-org, `state_code` transitions to `4` (FINALIZED) and evidence becomes fully sovereign.

#### 4.4.6 `TronAnchorTx` and `AnchorWallet` — deep concept coverage

`TronAnchorTx` is the TRON transaction carrying the anchor payload with governance. The `ExternalAnchorPayload` for a TRON anchor is hex-encoded and placed in the TRON transaction memo field (maximum 512 bytes). The transaction is signed by the `AnchorWallet` using the TRON key family.

`AnchorWallet` is the threshold-custody wallet funding external anchors. For TRON, the wallet maintains a TRX balance sufficient to fund anchor transactions through energy and bandwidth consumption. The signing threshold is 3-of-5: at least three of five key custodians must sign before the transaction is broadcast. An underfunded wallet results in a `WALLET_INSUFFICIENT_FUNDS` exception and suspension of TRON anchoring until topped up. A quorum unavailability — fewer than three of five custodians available — results in the same operational suspension.

**What an Associate must be able to do.**
1. Name both concepts and explain their relationship.
2. State the 3-of-5 signing threshold.
3. Describe the consequence of wallet underfunding or quorum unavailability.
4. Map `AnchorWallet` to pillar 2 (anchor transaction lifecycle — submit, confirm, prove).


## 5. Compliance and Regulatory Section

### 5.1 Per-standard Associate-level obligations

The following table defines what an Associate must understand and be able to explain for each regulatory anchor, based on the corridor's production obligations.

| Regulatory standard | What must be understood | What must be explainable |
|---|---|---|
| FATF Rec 15 (New Technologies) | Risk-based compliance for new technologies; applies to all anchor operations | Why anchor records must be retained; what constitutes a producible record; the 7-year floor |
| EU MiCAR (Markets in Crypto-Assets Regulation) | EU framework for crypto-asset operators; disclosure and audit trail obligations | What an audit trail completeness breach looks like; MiCAR's evidence package requirements |
| UK FCA Cryptoasset Financial Promotions Regime | UK FCA scope; counterparty geography triggers | When the UK regime applies; minimum evidence quality standard for FCA inspection |
| MAS PS-N02 (Singapore) DPT guidelines | MAS scope; anomaly escalation obligation; audit-trail integrity | When MAS PS-N02 applies; what constitutes prompt anomaly escalation |
| US FinCEN 31 CFR 1010 (MSB obligations) | MSB record-keeping; reporting obligations; compliance programme | When FinCEN obligations apply; record producibility timeframe |

### 5.2 Retention obligations summary

| Record type | Retention period | Governing authority |
|---|---|---|
| Anchor operation records (`korechain_id`, `bitcoin_adapte_id`, `ethereum_adapt_id`, `tron_adapter_id`) | 7 years | Sovereign doctrine |
| Evidence bundles (working submissions) | 24 months | Academy doctrine |
| Moderation bundles | 7 years | Sovereign doctrine |
| Bond Court matters | Until matter closed | Bond Court |
| Regulatory submission packages | 7 years minimum | Applicable regulatory anchor |

### 5.3 Associate role obligations table

| Competency | Governing standard | Time limit |
|---|---|---|
| Name all five regulatory anchors | Sovereign doctrine | Immediate on demand |
| Explain FATF Rec 15 retention obligation | FATF Rec 15 | Within 2 minutes during viva |
| Identify MiCAR audit trail obligation | EU MiCAR | Within 2 minutes during viva |
| Apply correct regulatory anchor to a scenario | All five anchors | Within 5 minutes during scenario assessment |
| Produce evidence artefact reference in audit trail | Sovereign doctrine | Within 3 minutes during panel request |
| Escalate regulatory anomaly to Practitioner | Sovereign doctrine | Immediately on detection |


## 6. Complete Failure-Mode Matrix

| Failure mode | Concept | Module | Pillar | Evidence consequence | Associate action |
|---|---|---|---|---|---|
| Payload oversized | `ExternalAnchorPayload` | KoreChain | 1 | state_code=0 (REJECTED); record retained | Name failure; cite defending discipline; escalate |
| Confirmation depth premature acceptance | `ConfirmationDepth` | Bitcoin adapter | 2 | Re-org exposure; potential orphan | Name failure; state sovereign depth; escalate |
| Fee below market floor | `FeeMarketOracle` | Ethereum adapter | 3 | anchor_pending=true; SLO missed | Name failure; cite oracle; describe fee ceiling procedure |
| Re-org window too narrow | `ReorgWindow` | TRON adapter | 4 | False finalisation; invalid anchor | Name failure; state sovereign window; cite waiver requirement |
| Malformed OP_RETURN | `BitcoinOpReturn` | KoreChain | 5 | Null anchor reference; Board finding | Name failure; describe forensic retrieval |
| Incorrect contract address | `EthereumAnchorContract` | Bitcoin adapter | 6 | ForensicLedger unverifiable | Name failure; cite Corridor Chamber registration |
| TRON unconfirmed within re-org window | `TronAnchorTx` | Ethereum adapter | 1 | Unconfirmed anchor | Name failure; state 19-block depth |
| Wallet underfunded | `AnchorWallet` | TRON adapter | 2 | Submission failure; corridor suspended | Name failure; state 3-of-5 threshold |
| Rate limit exceeded | `AnchorRateLimit` | All modules | 3 | RATE_LIMIT_EXCEPTION; CASE_OPEN | Name failure; cite waiver procedure |
| Observer unavailable | `ExternalChainObserver` | Ethereum adapter | 5 | Cannot reach FINALIZED | Name failure; explain FINALIZED requirement |
| Ledger corrupted | `ForensicLedger` | TRON adapter | 5 | Forensic path severed | Name failure; cite EvidenceRecoveryKit escalation |
| Chain selection violation | `ChainSelectionMatrix` | KoreChain | 1 | Submission rejected; chain_selection_violation | Name failure; cite Corridor Chamber matrix |
| Budget overrun | `SovereignBudgetBook` | Bitcoin adapter | 3 | Board-reportable event | Name failure; describe reconciliation obligation |
| Un-ratified bridge path | `CrossChainBridgePosture` | Ethereum adapter | 3 | Unratified anchor | Name failure; cite Corridor Chamber posture doc |
