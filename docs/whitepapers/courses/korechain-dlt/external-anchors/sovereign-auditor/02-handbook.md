# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier.

The handbook covers the anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the External Anchors corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The External Anchors track

The External Anchors track: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.*

Its anchor modules are KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter. Its governing concepts include `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract` and related production surfaces. Its regulatory anchors are: FATF Rec 15 (New Technologies); EU MiCAR (Markets in Crypto-Assets Regulation); UK FCA Cryptoasset Financial Promotions Regime; MAS PS-N02 (Singapore) DPT guidelines; US FinCEN 31 CFR 1010 (MSB obligations).

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Sovereign Auditor tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **ExternalAnchorPayload mishandling.** Chain-specific payload embedding a KoreChain root. Incorrect handling produces evidence gaps that survive as Board findings.
- **ConfirmationDepth mishandling.** Sovereign confirmation depth per external chain. Incorrect handling produces evidence gaps that survive as Board findings.
- **FeeMarketOracle mishandling.** Oracle producing dynamic fee bids per chain. Incorrect handling produces evidence gaps that survive as Board findings.
- **ReorgWindow mishandling.** Maximum allowed depth for reorganisation tolerance. Incorrect handling produces evidence gaps that survive as Board findings.
- **BitcoinOpReturn mishandling.** OP_RETURN commitment embedding the KoreChain root. Incorrect handling produces evidence gaps that survive as Board findings.
- **EthereumAnchorContract mishandling.** Smart contract holding committed roots with governance. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. FATF Rec 15 (New Technologies)
2. EU MiCAR (Markets in Crypto-Assets Regulation)
3. UK FCA Cryptoasset Financial Promotions Regime
4. MAS PS-N02 (Singapore) DPT guidelines
5. US FinCEN 31 CFR 1010 (MSB obligations)

The Sovereign Auditor tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the External Anchors track responsible for chain-specific payload embedding a KoreChain root.  Its charter is to make `ExternalAnchorPayload` and related corridor evidence attributable, reviewable, and governable within the posture:

> "External chain adapter topology and custody."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **ConfirmationDepth service surface.** Sovereign confirmation depth per external chain.
- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.

#### 4.1.3 Canonical data model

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

#### 4.1.4 Sovereign API surfaces

- `GET /v1/external-anchors/korechain/status`
- `GET /v1/external-anchors/korechain/evidence/{id}`
- `POST /v1/external-anchors/korechain/review`
- `POST /v1/external-anchors/korechain/attest`
- `POST /v1/external-anchors/korechain/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `ConfirmationDepth` in context

`ConfirmationDepth` represents: *Sovereign confirmation depth per external chain.*

Within `KoreChain`, `ConfirmationDepth` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `ConfirmationDepth` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `FeeMarketOracle` as governance surface

`FeeMarketOracle` represents: *Oracle producing dynamic fee bids per chain.*

At the Sovereign Auditor tier the candidate recognises `FeeMarketOracle` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is the sovereign control surface within the External Anchors track responsible for sovereign confirmation depth per external chain.  Its charter is to make `ConfirmationDepth` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Anchor transaction lifecycle — submit, confirm, prove."

Every production action on `Bitcoin adapter (Nethereum/NBitcoin variants)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bitcoin_adapte_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/status`
- `GET /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{id}`
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/review`
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/attest`
- `POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `EthereumAnchorContract` in context

`EthereumAnchorContract` represents: *Smart contract holding committed roots with governance.*

Within `Bitcoin adapter (Nethereum/NBitcoin variants)`, `EthereumAnchorContract` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `EthereumAnchorContract` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `AnchorRateLimit` as governance surface

`AnchorRateLimit` represents: *Sovereign-budget rate limit on anchor transactions.*

At the Sovereign Auditor tier the candidate recognises `AnchorRateLimit` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is the sovereign control surface within the External Anchors track responsible for oracle producing dynamic fee bids per chain.  Its charter is to make `FeeMarketOracle` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Fee market posture and sovereign budget envelope."

Every production action on `Ethereum adapter (Nethereum)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `ethereum_adapt_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/external-anchors/ethereum_adapter_nethereum/status`
- `GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}`
- `POST /v1/external-anchors/ethereum_adapter_nethereum/review`
- `POST /v1/external-anchors/ethereum_adapter_nethereum/attest`
- `POST /v1/external-anchors/ethereum_adapter_nethereum/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `TronAnchorTx` in context

`TronAnchorTx` represents: *TRON transaction carrying anchor payload with governance.*

Within `Ethereum adapter (Nethereum)`, `TronAnchorTx` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `TronAnchorTx` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ExternalChainObserver` as governance surface

`ExternalChainObserver` represents: *Independent external observer co-signing confirmations.*

At the Sovereign Auditor tier the candidate recognises `ExternalChainObserver` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

`TRON adapter` is the sovereign control surface within the External Anchors track responsible for maximum allowed depth for reorganisation tolerance.  Its charter is to make `ReorgWindow` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Re-org tolerance and confirmation depth discipline."

Every production action on `TRON adapter` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.4.2 Subsystems and named components

- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data.
- **AnchorRateLimit service surface.** Sovereign-budget rate limit on anchor transactions.

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `tron_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/external-anchors/tron_adapter/status`
- `GET /v1/external-anchors/tron_adapter/evidence/{id}`
- `POST /v1/external-anchors/tron_adapter/review`
- `POST /v1/external-anchors/tron_adapter/attest`
- `POST /v1/external-anchors/tron_adapter/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.4.5 `AnchorWallet` in context

`AnchorWallet` represents: *Threshold-custody wallet funding external anchors.*

Within `TRON adapter`, `AnchorWallet` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `AnchorWallet` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.4.6 `ForensicLedger` as governance surface

`ForensicLedger` represents: *Ledger indexing external anchor transactions per root.*

At the Sovereign Auditor tier the candidate recognises `ForensicLedger` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `ExternalAnchorPayload`

**Definition.** Chain-specific payload embedding a KoreChain root.

**Doctrinal anchor.** `ExternalAnchorPayload` satisfies the pillar *'External chain adapter topology and custody.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExternalAnchorPayload` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExternalAnchorPayload` with `ConfirmationDepth` because both appear in `KoreChain`. They are distinct: `ExternalAnchorPayload` is chain-specific payload embedding a KoreChain root while `ConfirmationDepth` is sovereign confirmation depth per external chain..


### 5.2 `ConfirmationDepth`

**Definition.** Sovereign confirmation depth per external chain.

**Doctrinal anchor.** `ConfirmationDepth` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConfirmationDepth` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConfirmationDepth` with `FeeMarketOracle` because both appear in `Bitcoin adapter (Nethereum/NBitcoin variants)`. They are distinct: `ConfirmationDepth` is sovereign confirmation depth per external chain while `FeeMarketOracle` is oracle producing dynamic fee bids per chain..


### 5.3 `FeeMarketOracle`

**Definition.** Oracle producing dynamic fee bids per chain.

**Doctrinal anchor.** `FeeMarketOracle` satisfies the pillar *'Fee market posture and sovereign budget envelope.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `FeeMarketOracle` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `FeeMarketOracle` with `ReorgWindow` because both appear in `Ethereum adapter (Nethereum)`. They are distinct: `FeeMarketOracle` is oracle producing dynamic fee bids per chain while `ReorgWindow` is maximum allowed depth for reorganisation tolerance..


### 5.4 `ReorgWindow`

**Definition.** Maximum allowed depth for reorganisation tolerance.

**Doctrinal anchor.** `ReorgWindow` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ReorgWindow` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ReorgWindow` with `BitcoinOpReturn` because both appear in `TRON adapter`. They are distinct: `ReorgWindow` is maximum allowed depth for reorganisation tolerance while `BitcoinOpReturn` is oP_RETURN commitment embedding the KoreChain root..


### 5.5 `BitcoinOpReturn`

**Definition.** OP_RETURN commitment embedding the KoreChain root.

**Doctrinal anchor.** `BitcoinOpReturn` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BitcoinOpReturn` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BitcoinOpReturn` with `EthereumAnchorContract` because both appear in `KoreChain`. They are distinct: `BitcoinOpReturn` is oP_RETURN commitment embedding the KoreChain root while `EthereumAnchorContract` is smart contract holding committed roots with governance..


### 5.6 `EthereumAnchorContract`

**Definition.** Smart contract holding committed roots with governance.

**Doctrinal anchor.** `EthereumAnchorContract` satisfies the pillar *'Recovery under external network stress.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EthereumAnchorContract` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EthereumAnchorContract` with `TronAnchorTx` because both appear in `Bitcoin adapter (Nethereum/NBitcoin variants)`. They are distinct: `EthereumAnchorContract` is smart contract holding committed roots with governance while `TronAnchorTx` is tRON transaction carrying anchor payload with governance..


### 5.7 `TronAnchorTx`

**Definition.** TRON transaction carrying anchor payload with governance.

**Doctrinal anchor.** `TronAnchorTx` satisfies the pillar *'External chain adapter topology and custody.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `TronAnchorTx` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `TronAnchorTx` with `AnchorWallet` because both appear in `Ethereum adapter (Nethereum)`. They are distinct: `TronAnchorTx` is tRON transaction carrying anchor payload with governance while `AnchorWallet` is threshold-custody wallet funding external anchors..


### 5.8 `AnchorWallet`

**Definition.** Threshold-custody wallet funding external anchors.

**Doctrinal anchor.** `AnchorWallet` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorWallet` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorWallet` with `EvidenceRecoveryKit` because both appear in `TRON adapter`. They are distinct: `AnchorWallet` is threshold-custody wallet funding external anchors while `EvidenceRecoveryKit` is runbook for reconstructing anchor evidence from raw chain data..


### 5.9 `EvidenceRecoveryKit`

**Definition.** Runbook for reconstructing anchor evidence from raw chain data.

**Doctrinal anchor.** `EvidenceRecoveryKit` satisfies the pillar *'Fee market posture and sovereign budget envelope.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EvidenceRecoveryKit` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EvidenceRecoveryKit` with `AnchorRateLimit` because both appear in `KoreChain`. They are distinct: `EvidenceRecoveryKit` is runbook for reconstructing anchor evidence from raw chain data while `AnchorRateLimit` is sovereign-budget rate limit on anchor transactions..


### 5.10 `AnchorRateLimit`

**Definition.** Sovereign-budget rate limit on anchor transactions.

**Doctrinal anchor.** `AnchorRateLimit` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorRateLimit` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorRateLimit` with `ExternalChainObserver` because both appear in `Bitcoin adapter (Nethereum/NBitcoin variants)`. They are distinct: `AnchorRateLimit` is sovereign-budget rate limit on anchor transactions while `ExternalChainObserver` is independent external observer co-signing confirmations..


### 5.11 `ExternalChainObserver`

**Definition.** Independent external observer co-signing confirmations.

**Doctrinal anchor.** `ExternalChainObserver` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExternalChainObserver` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExternalChainObserver` with `ForensicLedger` because both appear in `Ethereum adapter (Nethereum)`. They are distinct: `ExternalChainObserver` is independent external observer co-signing confirmations while `ForensicLedger` is ledger indexing external anchor transactions per root..


### 5.12 `ForensicLedger`

**Definition.** Ledger indexing external anchor transactions per root.

**Doctrinal anchor.** `ForensicLedger` satisfies the pillar *'Recovery under external network stress.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ForensicLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ForensicLedger` with `ChainSelectionMatrix` because both appear in `TRON adapter`. They are distinct: `ForensicLedger` is ledger indexing external anchor transactions per root while `ChainSelectionMatrix` is matrix governing which chain anchors which asset class..



## 6. Regulatory Framework

### 6.1 FATF Rec 15 (New Technologies)

The Kore Nation is obligated under *FATF Rec 15 (New Technologies)* to maintain sovereign evidence of every operation performed within the External Anchors corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 EU MiCAR (Markets in Crypto-Assets Regulation)

The Kore Nation is obligated under *EU MiCAR (Markets in Crypto-Assets Regulation)* to maintain sovereign evidence of every operation performed within the External Anchors corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `Bitcoin adapter (Nethereum/NBitcoin variants)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 UK FCA Cryptoasset Financial Promotions Regime

The Kore Nation is obligated under *UK FCA Cryptoasset Financial Promotions Regime* to maintain sovereign evidence of every operation performed within the External Anchors corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `Ethereum adapter (Nethereum)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 MAS PS-N02 (Singapore) DPT guidelines

The Kore Nation is obligated under *MAS PS-N02 (Singapore) DPT guidelines* to maintain sovereign evidence of every operation performed within the External Anchors corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `TRON adapter` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 US FinCEN 31 CFR 1010 (MSB obligations)

The Kore Nation is obligated under *US FinCEN 31 CFR 1010 (MSB obligations)* to maintain sovereign evidence of every operation performed within the External Anchors corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain` requesting a `ExternalAnchorPayload` operation within corridor `corridor:sandbox:external-anchors-sa`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreChain`.
2. `KoreChain` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `ExternalAnchorPayload` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `ExternalAnchorPayload` (chain-specific payload embedding a KoreChain root.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `ConfirmationDepth` envelope to `KoreChain` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreChain` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `ConfirmationDepth` (sovereign confirmation depth per external chain.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `FeeMarketOracle` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `TRON adapter` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `FeeMarketOracle` (oracle producing dynamic fee bids per chain.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `ExternalAnchorPayload` in `KoreChain` and `ConfirmationDepth` in `TRON adapter` to complete atomically. `KoreChain` succeeds; `TRON adapter` fails.

**Observed path.**

1. `KoreChain` writes the `ExternalAnchorPayload` record with `state_code=1`.
2. `TRON adapter` rejects the `ConfirmationDepth` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreChain` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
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

1. Signed extracts demonstrating `ExternalAnchorPayload` and `ConfirmationDepth` handling.
2. Operational notes tied to `KoreChain` and `TRON adapter`.
3. A reviewed evidence bundle showing `FeeMarketOracle` and `ReorgWindow` in context.
4. An attributable case note or runbook reference using `BitcoinOpReturn` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The External Anchors Sovereign Auditor credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
