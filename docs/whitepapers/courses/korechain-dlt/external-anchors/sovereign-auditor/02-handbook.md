# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`, reference `KN-CM-DLT-EA-SA-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier, with a principal emphasis on the audit obligations, evidence review methodology, and Board-reporting functions that distinguish this tier from the practitioner and engineer grades below it.

The handbook covers the four anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code, a sovereign standard, or a recognised regulatory anchor. The handbook is the examiner's marking reference and the candidate's study text throughout the programme. No claim made in this handbook should be treated as a matter of mere convention: each doctrine stated here is operative in production and is enforceable under the Bond of Honour.

The Sovereign Auditor tier is the highest single credential in the KoreChain-DLT External Anchors ladder before the Board of Examiners itself. Holders are expected to issue formal audit opinions, review external anchor attestation packages, correspond with external chain operators, construct AuditBundles covering cross-chain events, identify SovereignIntervention triggers, and represent the Kore Nation's evidentiary position before regulators. The handbook accordingly covers not only operational concepts but also the methodology, epistemic standards, and reporting obligations that define the Sovereign Auditor's role.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists. The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack for `KN-CM-DLT-EA-SA-001`.

---

## 2. Sovereign Pillars

The seven sovereign pillars are the doctrinal backbone of the External Anchors track. Every module, concept, assessment question, and audit finding in this credential pack is traceable to one or more of these pillars. Candidates are expected to cite the relevant pillar by number and exact text when providing any answer, whether in written examination or oral viva.

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

The seventh pillar is the governing meta-pillar for the Sovereign Auditor tier: it is the lens through which all other pillars are read. An auditor who cannot demonstrate that a given piece of evidence will survive Board scrutiny has not completed the audit.

---

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the External Anchors corridor as a sovereign instrument — not a commercial offering, not a technical experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that every person operating on this corridor understands, doctrinally, what their actions discharge: not merely which commands they execute, but which sovereign obligations those commands fulfil, which evidentiary records those obligations generate, and which regulatory anchors govern the retention and reviewability of those records.

The Sovereign Auditor tier exists precisely because sovereign obligations are not self-certifying. The Kore Nation requires independent, credentialled review of the evidence produced by anchor operations. The handbook documents the doctrine that the Sovereign Auditor is expected to apply. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

The handbook is not a tutorial. It is a doctrinal reference. Candidates read it in full before their first laboratory session and continue consulting it throughout the programme. Faculty do not paraphrase it; they teach it.

### 3.2 The External Anchors track

The External Anchors track: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.*

Its four anchor modules are KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), and TRON adapter. Together these modules manage the full lifecycle of sovereign anchoring to external public chains: the generation and embedding of the `ExternalAnchorPayload`, the submission of anchor transactions to the target chain, the confirmation of those transactions at the configured `ConfirmationDepth`, the management of fee strategy through the `FeeMarketOracle`, tolerance of chain reorganisations within the `ReorgWindow`, and the forensic retrieval of evidence from raw chain data via the `EvidenceRecoveryKit`.

The track is one of five KoreChain-DLT tracks in the programme. Each track has its own credential ladder spanning associate, practitioner, engineer, architect, and sovereign-auditor tiers. The Sovereign Auditor tier for External Anchors certifies the holder for independent audit of all four anchor modules and their production cross-chain evidence.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes that the Kore Nation specifically guards against in this track. For each failure mode, the handbook names the defending discipline, the responsible module, and the evidence consequence of a failure.

- **`ExternalAnchorPayload` mishandling.** The payload is the chain-specific embedding of a KoreChain root on an external public chain. Incorrect construction or omission produces an anchor record without a valid root commitment. Such a record cannot be used to prove settlement integrity to a regulator or a Board.
- **`ConfirmationDepth` misconfiguration.** The confirmation depth governs when an anchor transaction is considered sovereign-final on a given external chain. A depth that is too shallow exposes the Kore Nation to reorganisation risk; a depth that is not reached before the evidence SLO window expires creates an `anchor_pending=true` record that must be resolved under the compaction protocol.
- **`FeeMarketOracle` failure.** The fee market oracle provides dynamic fee bids per chain. A failure or misconfiguration causes anchor transactions to go unsubmitted, to be dropped from the mempool, or to be confirmed with insufficient economic priority. Each outcome has a distinct evidence consequence.
- **`ReorgWindow` violation.** The reorganisation tolerance window defines the maximum depth to which a chain reorganisation may propagate before the Kore Nation treats the anchor as unconfirmed. A violation requires immediate sovereign review and may trigger a `SovereignIntervention`.
- **`BitcoinOpReturn` malformation.** The `OP_RETURN` commitment must embed the KoreChain root in the exact format required by the Bitcoin adapter. Malformation produces a transaction that is confirmed on-chain but cannot be verified by the forensic ledger.
- **`EthereumAnchorContract` governance breach.** The smart contract holding committed roots on Ethereum is governed by a multi-signature scheme. Any operation that bypasses governance — including emergency operations — must be documented and presented to the Sovereign Auditor for review within the SLO.

### 3.4 Regulatory posture

The track is anchored to five sovereign regulatory standards. The Sovereign Auditor is expected to know which regulatory anchor governs each module and concept, what evidence each anchor requires, and what the minimum retention period is for that evidence under each anchor.

1. **FATF Rec 15 (New Technologies).** Requires that virtual asset service providers apply risk-based controls to new technologies including distributed ledger technology. Relevant to the custody, topology, and lifecycle operations of all four anchor modules.
2. **EU MiCAR (Markets in Crypto-Assets Regulation).** Governs the issuance, trading, and service provision for crypto-assets within the European Union. Relevant to the evidence completeness requirements for anchor transactions that touch EU-domiciled assets or counterparties.
3. **UK FCA Cryptoasset Financial Promotions Regime.** Governs the communication of financial promotions relating to qualifying cryptoassets in the United Kingdom. Relevant to the disclosure and documentation obligations of anchor operations visible to UK-resident participants.
4. **MAS PS-N02 (Singapore) DPT guidelines.** Provides regulatory guidance for Digital Payment Token service providers in Singapore. Relevant to the operational safeguards, evidence handling, and audit trail requirements for anchor operations affecting Singapore-domiciled participants.
5. **US FinCEN 31 CFR 1010 (MSB obligations).** Sets out the reporting, recordkeeping, and compliance obligations for money services businesses operating in the United States. Relevant to the KYC/AML evidence chain that accompanies anchor transaction records for US-domiciled participants.

No operation on the External Anchors corridor is exempt from the regulatory framework. The Sovereign Auditor reviews evidence against all five anchors and issues opinions that are binding on the Kore Nation's regulatory correspondence.

### 3.5 The Sovereign Auditor in the External Anchors track

The Sovereign Auditor occupying the `KN-SA-DLT-EA` credential is the principal independent reviewer of the External Anchors corridor's evidentiary output. The holder does not operate the corridor; the holder reviews, assesses, certifies, and — where necessary — escalates what the corridor produces.

The Sovereign Auditor's obligations in this track are six-fold:

1. **Evidence envelope review.** The auditor reviews every `AuditBundle` produced by cross-chain anchor operations and certifies that the bundle is complete, correctly signed, and retainable for seven years under sovereign doctrine.
2. **External attestation verification.** The auditor reviews attestation records produced by `ExternalChainObserver` and verifies that co-signatures from independent external observers are present, LICK-valid under HMAC-SHA256/RSA-4096, and free from substitution.
3. **Chain-of-custody review.** The auditor traces the chain of custody from the KoreChain root through the external anchor transaction to the confirmation record, identifying any break in the chain and quantifying the evidentiary risk of each break.
4. **Audit opinion issuance.** The auditor issues a formal written opinion — in a format prescribed by the Board of Examiners — on the cross-chain integrity of the corridor over the review period. The opinion is the primary deliverable of the Sovereign Auditor's engagement.
5. **SovereignIntervention escalation.** The auditor has the authority — and the obligation — to trigger a `SovereignIntervention` when the external anchor evidence crosses the intervention threshold defined in section 9.4 of this handbook.
6. **Board and regulator correspondence.** The auditor is the named correspondent for any regulator or Board inquiry touching the External Anchors corridor. All such correspondence is countersigned by the Lead Faculty or the Board of Examiners before despatch.

The Sovereign Auditor does not approve anchor operations before they execute; that is the function of the Architect tier. The Sovereign Auditor reviews them after execution, certifies the evidence, and holds the right of retrospective challenge.

---

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign ledger that anchors all External Anchors track events. Its charter is to make `ExternalAnchorPayload` and all related corridor evidence attributable, reviewable, and governable within the posture of pillar one: *External chain adapter topology and custody.*

Every production action on `KoreChain` is LICK-signed using HMAC-SHA256/RSA-4096, timestamped, and anchored on KoreChain within the sovereign evidence SLO — 90 seconds for write operations and 300 seconds for batch compactions. The KoreChain itself anchors to external public chains on a 15-minute cadence. No operation completes without an `anchor_tx_id` except under a documented sovereign compaction-lag waiver countersigned by the Lead Faculty or a Board of Examiners member.

#### 4.1.2 What the Sovereign Auditor examines on KoreChain

The Sovereign Auditor examines the following surfaces on `KoreChain` during a scheduled or triggered audit engagement:

1. The completeness of all `ExternalAnchorPayload` records within the review window — every record must have `anchor_tx_id` populated and `anchor_pending=false` within the SLO.
2. The LICK signature chain for each `ExternalAnchorPayload` — the auditor verifies the HMAC-SHA256/RSA-4096 signature against the public key held in the LICK key family registry.
3. The `BitcoinOpReturn` records that carry the KoreChain root to the Bitcoin network — the auditor confirms that the embedded root in each `OP_RETURN` output matches the corresponding `ExternalAnchorPayload.root_hash`.
4. The 15-minute KoreChain anchor cadence — the auditor verifies the timestamp delta between consecutive anchor events does not exceed 15 minutes except under documented waiver.
5. The `ForensicLedger` entries that index each external anchor transaction per root — the auditor confirms that every `anchor_tx_id` in the `ExternalAnchorPayload` records appears in the `ForensicLedger`.

#### 4.1.3 Evidence completeness criteria for KoreChain

The following table defines the minimum evidence criteria for a `KoreChain` record to be regarded as complete by the Sovereign Auditor. A record failing any criterion is flagged as an evidence gap.

| Field | Completeness criterion | Regulatory anchor |
|---|---|---|
| `korechain_id` | UUIDv4, unique, non-null | All |
| `corridor_ref` | Non-null, matches entitlement scope | FATF Rec 15 |
| `persona_ref` | Non-null, valid KoreID persona | FATF Rec 15 |
| `state_code` | Non-null, within canonical state ordinal set | All |
| `evidence_ref` | Non-null, resolvable signed artefact pointer | EU MiCAR |
| `anchor_tx_id` | Non-null; populated within SLO; verifiable on-chain | All |
| `anchor_pending` | False within 300 seconds of record creation | All |
| `recorded_at` | Non-null, ISO 8601 UTC, within 500 ms of actual event | MAS PS-N02 |
| LICK signature | Present, HMAC-SHA256/RSA-4096, verifiable | All |
| `root_hash` | Non-null, matches `BitcoinOpReturn` or external tx payload | All |
| Retention marker | Record marked for 7-year retention | All |

#### 4.1.4 Red flags and audit triggers on KoreChain

The following conditions constitute red flags on `KoreChain` that the Sovereign Auditor must investigate and record in the AuditBundle:

- `anchor_tx_id=null` on any record older than 300 seconds.
- `anchor_pending=true` on any record older than 600 seconds without a compaction-lag waiver.
- LICK signature absent or failing verification on any record.
- `recorded_at` timestamp more than 500 ms in the future relative to the KoreChain node's NTP reference.
- Any gap in the 15-minute anchor cadence exceeding 20 minutes without a documented waiver.
- `root_hash` in `ExternalAnchorPayload` that does not match the payload embedded in the corresponding `BitcoinOpReturn` transaction.
- `state_code=0` (REJECTED) on more than 0.1% of records in a 24-hour window.
- Any `ForensicLedger` entry missing a corresponding `anchor_tx_id` in `ExternalAnchorPayload`.

#### 4.1.5 Audit procedures for KoreChain

The Sovereign Auditor follows these steps when auditing `KoreChain`:

**Step 1 — Scope definition.** Define the review window (start and end timestamp in ISO 8601 UTC) and the corridor scope. Record both in the AuditBundle cover sheet.

**Step 2 — Record enumeration.** Extract all `ExternalAnchorPayload` records within the review window from the read API:

```bash
korecli external-anchors query \
  --module korechain \
  --corridor <corridor_ref> \
  --from <start_ts> \
  --to <end_ts> \
  --out ./audit/<engagement_id>/korechain-records.json
```

**Step 3 — Completeness check.** For each record, verify all fields against the evidence completeness criteria table in §4.1.3. Flag any record failing a criterion.

**Step 4 — Signature verification.** For each record, verify the LICK signature:

```bash
korecli lick verify \
  --record ./audit/<engagement_id>/korechain-records.json \
  --key-family lick-family:production:external-anchors \
  --out ./audit/<engagement_id>/korechain-lick-verify.json
```

**Step 5 — `BitcoinOpReturn` cross-reference.** For each `anchor_tx_id` referencing a Bitcoin transaction, verify the embedded `root_hash` against the `BitcoinOpReturn` output on-chain.

**Step 6 — Cadence verification.** Verify the 15-minute KoreChain anchor cadence by examining the timestamp delta series across the review window.

**Step 7 — Red flag assessment.** Assess all records against the red flag conditions in §4.1.4. For each red flag observed, create a finding record with severity per the matrix in §8.

**Step 8 — AuditBundle assembly.** Assemble all records, signatures, cross-references, findings, and the cover sheet into the AuditBundle. Sign the bundle with the auditor's LICK key.

#### 4.1.6 `ExternalAnchorPayload` in auditor context

`ExternalAnchorPayload` represents: *Chain-specific payload embedding a KoreChain root.*

From the Sovereign Auditor's perspective, the `ExternalAnchorPayload` is the primary evidentiary object of the External Anchors track. It is the record that links a KoreChain state root to an on-chain transaction on an external public ledger. The auditor's task is to verify that every `ExternalAnchorPayload` record in the review window has a corresponding on-chain anchor transaction that can be independently verified by any party with access to the public chain.

The auditor does not merely count records; the auditor verifies that each record's `root_hash` matches what was embedded on-chain, that the embedding timestamp precedes or is concurrent with the `recorded_at` field in the `ExternalAnchorPayload`, and that the embedding was performed by an authorised `AnchorWallet` under the `ChainSelectionMatrix` for the relevant asset class.

#### 4.1.7 `BitcoinOpReturn` in auditor context

`BitcoinOpReturn` represents: *OP_RETURN commitment embedding the KoreChain root.*

The `BitcoinOpReturn` surface records the specific Bitcoin transaction in which the KoreChain root was embedded using the `OP_RETURN` opcode. From the auditor's perspective, the `BitcoinOpReturn` record must satisfy two verification conditions simultaneously:

1. The `OP_RETURN` output on the Bitcoin blockchain must contain the exact bytes of the `root_hash` field from the corresponding `ExternalAnchorPayload`.
2. The Bitcoin transaction must be confirmed at or beyond the configured `ConfirmationDepth` for Bitcoin — the auditor must retrieve the current confirmation count from the Bitcoin network and compare it to the sovereign confirmation depth parameter.

A `BitcoinOpReturn` record that passes both conditions contributes a positive finding to the auditor's chain-of-custody narrative. A record failing either condition contributes a negative finding with a severity rating per §8.

#### 4.1.8 Canonical data model for KoreChain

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
| `root_hash` | varchar(128) | KoreChain state root embedded in anchor payload | 7 years |
| `lick_sig` | text | LICK HMAC-SHA256/RSA-4096 signature over record | 7 years |
| `chain_target` | varchar(32) | Target external chain (bitcoin, ethereum, tron) | 7 years |
| `confirmed_depth` | smallint | Confirmation depth at audit time | 7 years |

#### 4.1.9 Sovereign API surfaces for KoreChain

| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/external-anchors/korechain/status` | System and corridor health |
| GET | `/v1/external-anchors/korechain/evidence/{id}` | Single evidence record retrieval |
| GET | `/v1/external-anchors/korechain/records` | Enumerated records by corridor and window |
| POST | `/v1/external-anchors/korechain/review` | Submit review attestation |
| POST | `/v1/external-anchors/korechain/attest` | Submit auditor attestation |
| POST | `/v1/external-anchors/korechain/anchor` | Manual re-anchor trigger (authorised only) |
| GET | `/v1/external-anchors/korechain/forensic/{anchor_tx_id}` | Forensic retrieval by anchor tx |
| POST | `/v1/external-anchors/korechain/audit-bundle` | Submit completed AuditBundle |

All endpoints require a valid LICK-signed `Authorization` header under HMAC-SHA256/RSA-4096, and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the caller's persona.

---

### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is the sovereign Bitcoin integration module. Its charter is to submit, confirm, and prove anchor transactions on the Bitcoin network, embedding KoreChain roots via the `OP_RETURN` opcode. The governing pillar is pillar two: *Anchor transaction lifecycle — submit, confirm, prove.*

The adapter uses the NBitcoin library for transaction construction and the Nethereum variant for nodes that expose Ethereum-compatible RPC surfaces. The choice of variant is determined by the `ChainSelectionMatrix` and is fixed at corridor onboarding. The Sovereign Auditor must be able to identify which variant was active during any reviewed operation.

Every Bitcoin anchor operation is LICK-signed, timestamped, and anchored on KoreChain within the 90-second SLO. Fee bids are determined by the `FeeMarketOracle` for Bitcoin. The `ConfirmationDepth` for Bitcoin is set at corridor onboarding and is not changed without a formal change-control record countersigned by the Sovereign Auditor.

#### 4.2.2 What the Sovereign Auditor examines in the Bitcoin adapter

The Sovereign Auditor examines the following surfaces in the Bitcoin adapter:

1. `ConfirmationDepth` configuration — the auditor verifies that the configured depth matches the value in the current `ChainSelectionMatrix` and that no unilateral changes have been made.
2. `AnchorRateLimit` — the auditor verifies that the sovereign-budget rate limit on Bitcoin anchor transactions has not been exceeded in the review window and that any approach to the limit was flagged to the `SovereignBudgetBook`.
3. `SovereignBudgetBook` — the auditor reviews the treasury book entries for all Bitcoin anchor costs in the review window, verifying that actual costs are within the approved budget envelope.
4. `AnchorWallet` — the auditor reviews the threshold-custody wallet records to confirm that the wallet holding funds for Bitcoin anchoring has not been accessed outside of anchor operations, and that all multi-signature quorum records are present.
5. `BitcoinOpReturn` records from the Bitcoin adapter — the auditor cross-references these against the `KoreChain` `ExternalAnchorPayload` records to confirm end-to-end chain of custody.

#### 4.2.3 Evidence completeness criteria for Bitcoin adapter

| Field | Completeness criterion | Regulatory anchor |
|---|---|---|
| `bitcoin_adapter_id` | UUIDv4, unique, non-null | All |
| `corridor_ref` | Non-null, matches entitlement scope | FATF Rec 15 |
| `persona_ref` | Non-null, valid KoreID persona | FATF Rec 15 |
| `btc_tx_id` | Non-null, valid Bitcoin transaction hash (64 hex chars) | All |
| `confirmation_depth_configured` | Non-null, matches `ChainSelectionMatrix` value | All |
| `confirmation_depth_actual` | Non-null, >= `confirmation_depth_configured` at the time of evidence finalisation | EU MiCAR |
| `fee_bid_satoshis` | Non-null, within `SovereignBudgetBook` approved range | All |
| `fee_market_oracle_ref` | Non-null, valid `FeeMarketOracle` record reference | All |
| `anchor_tx_id` | Non-null; matches KoreChain `ExternalAnchorPayload.anchor_tx_id` | All |
| `op_return_payload` | Non-null, contains valid KoreChain root bytes | All |
| LICK signature | Present, HMAC-SHA256/RSA-4096, verifiable | All |
| Retention marker | Record marked for 7-year retention | All |

#### 4.2.4 Red flags and audit triggers in Bitcoin adapter

- Confirmation depth actual less than confirmation depth configured at the time of evidence finalisation.
- `AnchorRateLimit` breached in any 24-hour window — even a single breach is a red flag.
- `SovereignBudgetBook` showing costs exceeding the approved budget envelope by more than 5% without a formal overspend authorisation.
- `AnchorWallet` accessed by a persona outside the authorised threshold-custody quorum.
- `op_return_payload` that does not decode to a valid KoreChain root.
- Fee bid more than three standard deviations above the `FeeMarketOracle` recommendation for the timestamp.
- Any Bitcoin adapter record with no corresponding `ExternalAnchorPayload` on KoreChain.

#### 4.2.5 Audit procedures for Bitcoin adapter

**Step 1 — `ConfirmationDepth` configuration audit.** Retrieve the current `ConfirmationDepth` parameter from the corridor configuration and compare it to the `ChainSelectionMatrix`. Any discrepancy is a finding.

```bash
korecli external-anchors config \
  --module bitcoin-adapter \
  --corridor <corridor_ref> \
  --param confirmation_depth \
  --out ./audit/<engagement_id>/btc-confirmation-depth.json
```

**Step 2 — `AnchorRateLimit` review.** Count anchor transactions per 24-hour period across the review window. Compare to the `AnchorRateLimit` value.

**Step 3 — `SovereignBudgetBook` reconciliation.** Sum all `fee_bid_satoshis` values across the review window. Compare the sum to the approved budget envelope in the `SovereignBudgetBook`.

**Step 4 — `AnchorWallet` custody review.** Retrieve all `AnchorWallet` access records for the review window. Verify each access is associated with an authorised anchor operation.

**Step 5 — On-chain verification.** For a sample of `BitcoinOpReturn` records (at minimum 10% of the population or the first ten records, whichever is greater), verify the `OP_RETURN` output on the Bitcoin blockchain and confirm that the embedded root matches.

```bash
korecli external-anchors forensic \
  --chain bitcoin \
  --tx-id <btc_tx_id> \
  --expected-root <root_hash> \
  --out ./audit/<engagement_id>/btc-forensic-<n>.json
```

**Step 6 — Cross-reference with KoreChain.** For each `bitcoin_adapter_id` record, verify the corresponding `ExternalAnchorPayload` exists on KoreChain with matching `anchor_tx_id`.

#### 4.2.6 `ConfirmationDepth` in auditor context

`ConfirmationDepth` represents: *Sovereign confirmation depth per external chain.*

The confirmation depth is a governance parameter set at corridor onboarding. For the Bitcoin adapter, the sovereign default is six blocks. The Sovereign Auditor must verify that the parameter has not been changed unilaterally, that every anchor transaction cited as sovereign-final has been confirmed at or beyond the configured depth, and that any transaction confirmed at a lesser depth due to a reorganisation has been investigated and documented.

A confirmation depth failure is not merely a technical anomaly — it is a chain of custody break. A Bitcoin anchor transaction that has not achieved the configured confirmation depth cannot be cited as sovereign evidence of KoreChain anchoring in any regulatory filing or Board report.

#### 4.2.7 `SovereignBudgetBook` in auditor context

`SovereignBudgetBook` represents: *Sovereign treasury book tracking anchor costs.*

The `SovereignBudgetBook` is the financial evidence record of the External Anchors corridor. The Sovereign Auditor reviews it to ensure that anchor costs are within the approved budget envelope, that overspends are formally documented, and that the fee strategy recommended by the `FeeMarketOracle` is being followed. Any undocumented deviation from the fee strategy is a finding, even if the cost consequence is immaterial.

#### 4.2.8 Canonical data model for Bitcoin adapter

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bitcoin_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona | 7 years |
| `btc_tx_id` | varchar(64) | Bitcoin transaction hash | 7 years |
| `confirmation_depth_configured` | smallint | Configured sovereign depth | 7 years |
| `confirmation_depth_actual` | smallint | Actual depth at finalisation | 7 years |
| `fee_bid_satoshis` | bigint | Fee bid in satoshis | 7 years |
| `fee_market_oracle_ref` | varchar(128) | FeeMarketOracle record reference | 7 years |
| `op_return_payload` | bytea | OP_RETURN embedded payload | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor tx reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of record | 7 years |
| `lick_sig` | text | LICK signature over record | 7 years |

---

### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is the sovereign Ethereum integration module. Its charter is to submit anchor transactions to the `EthereumAnchorContract`, confirm them at the configured `ConfirmationDepth`, and record the result on KoreChain. The governing pillar is pillar three: *Fee market posture and sovereign budget envelope.*

The adapter uses the Nethereum library and interacts with the `EthereumAnchorContract` — a smart contract holding committed KoreChain roots on the Ethereum mainnet. The contract is governed by a multi-signature scheme; no root can be committed without quorum approval from the authorised `AnchorWallet` key holders.

The `FeeMarketOracle` for Ethereum produces dynamic gas price bids in gwei, accounting for EIP-1559 base fee dynamics and priority fee competition. The Sovereign Auditor reviews whether the oracle's bids have been followed and whether any manual overrides have been documented.

#### 4.3.2 What the Sovereign Auditor examines in the Ethereum adapter

1. `FeeMarketOracle` records — the auditor verifies that gas bids used in submitted transactions correspond to `FeeMarketOracle` recommendations within the acceptable deviation margin.
2. `EthereumAnchorContract` governance records — the auditor verifies that every root commitment transaction was produced with the required multi-signature quorum and that no unilateral transactions were submitted.
3. `TronAnchorTx` cross-references — since the TRON adapter shares governance surfaces with the Ethereum adapter, the auditor verifies that `TronAnchorTx` records do not reference the Ethereum adapter unless the `ChainSelectionMatrix` authorises such cross-references.
4. `CrossChainBridgePosture` — the auditor reviews the posture document describing the Ethereum adapter's bridge relationships with other chains and verifies that no bridge operation has been performed outside the authorised posture.
5. `ExternalChainObserver` co-signatures — the auditor verifies that independent external observer co-signatures are present for all Ethereum anchor transactions in the review window.

#### 4.3.3 Evidence completeness criteria for Ethereum adapter

| Field | Completeness criterion | Regulatory anchor |
|---|---|---|
| `ethereum_adapter_id` | UUIDv4, unique, non-null | All |
| `eth_tx_hash` | Non-null, valid Ethereum transaction hash (66 chars including 0x prefix) | All |
| `contract_address` | Non-null, matches `EthereumAnchorContract` address in corridor config | All |
| `gas_price_gwei` | Non-null, within `FeeMarketOracle` recommended range (±15% tolerance) | All |
| `gas_used` | Non-null | All |
| `confirmation_depth_configured` | Non-null, matches `ChainSelectionMatrix` | All |
| `confirmation_depth_actual` | Non-null, >= configured at finalisation | EU MiCAR |
| `root_hash_committed` | Non-null, matches KoreChain `ExternalAnchorPayload.root_hash` | All |
| `multisig_quorum_record` | Non-null, multi-sig quorum record reference | All |
| `external_observer_sig` | Non-null, `ExternalChainObserver` co-signature present | All |
| LICK signature | Present, HMAC-SHA256/RSA-4096, verifiable | All |
| Retention marker | Record marked for 7-year retention | All |

#### 4.3.4 Red flags and audit triggers in Ethereum adapter

- Gas price more than 15% above the `FeeMarketOracle` recommendation without documented override.
- Multi-signature quorum record absent or showing fewer signatories than configured minimum.
- `ExternalChainObserver` co-signature absent or failing LICK verification.
- `CrossChainBridgePosture` document more than 90 days old without renewal.
- Any `EthereumAnchorContract` transaction submitted to an address other than the authorised contract address in the corridor config.
- `TronAnchorTx` record referencing the Ethereum adapter outside the `ChainSelectionMatrix` authorisation.

#### 4.3.5 Audit procedures for Ethereum adapter

**Step 1 — `FeeMarketOracle` compliance review.** For each anchor transaction in the review window, compare the `gas_price_gwei` used to the `FeeMarketOracle` recommendation for the transaction timestamp. Flag any deviation exceeding 15%.

**Step 2 — `EthereumAnchorContract` governance verification.** For each root commitment, retrieve the multi-signature quorum record and verify against the configured minimum signatories.

```bash
korecli external-anchors forensic \
  --chain ethereum \
  --tx-hash <eth_tx_hash> \
  --contract <contract_address> \
  --expected-root <root_hash> \
  --out ./audit/<engagement_id>/eth-forensic-<n>.json
```

**Step 3 — `ExternalChainObserver` co-signature verification.** For each anchor transaction, retrieve the `ExternalChainObserver` co-signature and verify via LICK.

**Step 4 — `CrossChainBridgePosture` review.** Retrieve the current `CrossChainBridgePosture` document and verify its date is within 90 days.

**Step 5 — `TronAnchorTx` cross-reference check.** Enumerate any `TronAnchorTx` records that reference the Ethereum adapter and verify each against the `ChainSelectionMatrix`.

**Step 6 — On-chain state verification.** For a sample of Ethereum anchor transactions, verify the committed root in the `EthereumAnchorContract` storage against the KoreChain `ExternalAnchorPayload.root_hash`.

#### 4.3.6 `FeeMarketOracle` in auditor context

`FeeMarketOracle` represents: *Oracle producing dynamic fee bids per chain.*

The auditor's task with respect to the `FeeMarketOracle` is not to evaluate whether the oracle's recommendations were optimal, but to verify that the recommendations were followed and that any deviation was formally documented. A deviation that was not documented is a finding of the highest severity, regardless of whether it saved cost.

#### 4.3.7 `EthereumAnchorContract` in auditor context

`EthereumAnchorContract` represents: *Smart contract holding committed roots with governance.*

The smart contract is the on-chain record of all KoreChain roots committed to Ethereum. The auditor retrieves the contract's event log for the review window and verifies that each `RootCommitted` event corresponds to a `ExternalAnchorPayload` record on KoreChain. Orphaned `RootCommitted` events — those without a corresponding KoreChain record — are critical findings.

#### 4.3.8 Canonical data model for Ethereum adapter

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `ethereum_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor reference | 7 years |
| `eth_tx_hash` | varchar(66) | Ethereum transaction hash | 7 years |
| `contract_address` | varchar(42) | EthereumAnchorContract address | 7 years |
| `gas_price_gwei` | numeric(20,9) | Gas price in gwei | 7 years |
| `gas_used` | bigint | Gas consumed | 7 years |
| `root_hash_committed` | varchar(128) | KoreChain root committed | 7 years |
| `multisig_quorum_record` | varchar(256) | Quorum record reference | 7 years |
| `external_observer_sig` | text | ExternalChainObserver co-signature | 7 years |
| `confirmation_depth_configured` | smallint | Configured depth | 7 years |
| `confirmation_depth_actual` | smallint | Actual depth at finalisation | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor tx reference | 7 years |
| `recorded_at` | timestamptz | Record timestamp | 7 years |
| `lick_sig` | text | LICK signature | 7 years |

---

### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

`TRON adapter` is the sovereign TRON integration module. Its charter is to submit `TronAnchorTx` transactions carrying the anchor payload to the TRON network, confirm them at the configured `ConfirmationDepth`, and manage reorganisation exposure within the `ReorgWindow`. The governing pillar is pillar four: *Re-org tolerance and confirmation depth discipline.*

The TRON network has different reorganisation characteristics from Bitcoin and Ethereum. The `ReorgWindow` parameter for TRON must reflect the empirical reorganisation behaviour of the TRON Delegated Proof of Stake consensus and is reviewed by the Sovereign Auditor at each annual re-attestation.

The `AnchorWallet` on TRON holds TRX to fund bandwidth and energy for anchor transactions. The wallet is under threshold custody; its balance and access logs are reviewed by the Sovereign Auditor as part of the chain-of-custody assessment.

#### 4.4.2 What the Sovereign Auditor examines in the TRON adapter

1. `ReorgWindow` configuration and compliance — the auditor verifies the parameter is current, consistent with empirical TRON reorganisation data, and that no anchor transaction was finalised during an active reorganisation within the window depth.
2. `TronAnchorTx` records — the auditor reviews all TRON anchor transactions in the review window, verifying payload embedding, `ConfirmationDepth`, and wallet authorisation.
3. `AnchorWallet` TRON balance and access logs — the auditor verifies that the wallet balance was sufficient throughout the review window and that no access occurred outside anchor operations.
4. `ForensicLedger` TRON entries — the auditor verifies that the `ForensicLedger` contains an entry for every `TronAnchorTx` in the review window and that each entry correctly indexes the transaction by the corresponding KoreChain root.
5. `EvidenceRecoveryKit` availability — the auditor verifies that the TRON `EvidenceRecoveryKit` runbook is current and that at least one recovery drill has been performed in the last 12 months.

#### 4.4.3 Evidence completeness criteria for TRON adapter

| Field | Completeness criterion | Regulatory anchor |
|---|---|---|
| `tron_adapter_id` | UUIDv4, unique, non-null | All |
| `tron_tx_id` | Non-null, valid TRON transaction hash (64 hex chars) | All |
| `reorg_window_configured` | Non-null, matches current `ChainSelectionMatrix` | All |
| `reorg_window_actual` | Non-null; no reorganisation within depth during finalisation | All |
| `anchor_wallet_ref` | Non-null, valid `AnchorWallet` reference | All |
| `payload_embedded` | Non-null, contains valid KoreChain root bytes | All |
| `confirmation_depth_configured` | Non-null | All |
| `confirmation_depth_actual` | Non-null, >= configured at finalisation | EU MiCAR |
| `forensic_ledger_ref` | Non-null, ForensicLedger entry reference | All |
| `energy_consumed` | Non-null | All |
| LICK signature | Present, HMAC-SHA256/RSA-4096, verifiable | All |
| Retention marker | Record marked for 7-year retention | All |

#### 4.4.4 Red flags and audit triggers in TRON adapter

- `ReorgWindow` actual showing a reorganisation at depth equal to or exceeding the configured `ReorgWindow` parameter.
- `AnchorWallet` TRON balance dropping below the 48-hour operational reserve at any point in the review window.
- `ForensicLedger` TRON entry absent for any `TronAnchorTx` in the review window.
- `EvidenceRecoveryKit` runbook more than 12 months old without renewal.
- `TronAnchorTx` payload that does not decode to a valid KoreChain root.
- Any TRON anchor transaction submitted outside the `ReorgWindow` safe zone following an observed reorganisation.

#### 4.4.5 Audit procedures for TRON adapter

**Step 1 — `ReorgWindow` compliance verification.** Retrieve the TRON reorganisation log for the review window and verify no reorganisation reached the configured depth during any active anchor operation.

**Step 2 — `TronAnchorTx` enumeration and verification.** Enumerate all TRON anchor transactions in the review window. For a sample, verify the payload on-chain:

```bash
korecli external-anchors forensic \
  --chain tron \
  --tx-id <tron_tx_id> \
  --expected-root <root_hash> \
  --out ./audit/<engagement_id>/tron-forensic-<n>.json
```

**Step 3 — `AnchorWallet` custody review.** Retrieve all TRON `AnchorWallet` access records and balance snapshots for the review window.

**Step 4 — `ForensicLedger` completeness check.** Enumerate `ForensicLedger` TRON entries and verify one-to-one correspondence with `TronAnchorTx` records.

**Step 5 — `EvidenceRecoveryKit` review.** Retrieve the TRON `EvidenceRecoveryKit` runbook and verify its date and last drill record.

**Step 6 — Cross-reference with KoreChain.** For each `tron_adapter_id` record, verify the corresponding `ExternalAnchorPayload` exists on KoreChain with matching `anchor_tx_id`.

#### 4.4.6 `ReorgWindow` in auditor context

`ReorgWindow` represents: *Maximum allowed depth for reorganisation tolerance.*

The `ReorgWindow` is a chain-specific governance parameter. For TRON, the sovereign default reflects the empirical block confirmation behaviour of the TRON Delegated Proof of Stake consensus mechanism. The auditor must verify not only that the parameter is correctly configured but also that the operational team has been monitoring the TRON network for reorganisation events and responding appropriately.

A reorganisation event that reaches the `ReorgWindow` depth is a `SovereignIntervention` trigger (see §9.4). The auditor must document any such event and include it in the AuditBundle as a critical finding.

#### 4.4.7 `ForensicLedger` in auditor context

`ForensicLedger` represents: *Ledger indexing external anchor transactions per root.*

The `ForensicLedger` is the secondary index that makes the evidence envelope searchable by KoreChain root rather than by transaction ID. The auditor uses the `ForensicLedger` as the primary navigation tool for cross-chain evidence retrieval. A missing `ForensicLedger` entry is a finding because it indicates that the evidence cannot be retrieved by its primary identifier (the KoreChain root) — a condition that directly impairs the Kore Nation's ability to respond to a regulator's evidence request.

#### 4.4.8 Canonical data model for TRON adapter

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `tron_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor reference | 7 years |
| `tron_tx_id` | varchar(64) | TRON transaction hash | 7 years |
| `reorg_window_configured` | smallint | Configured reorganisation depth | 7 years |
| `reorg_window_actual` | smallint | Maximum reorg depth observed at finalisation | 7 years |
| `payload_embedded` | bytea | Anchor payload bytes | 7 years |
| `anchor_wallet_ref` | varchar(128) | AnchorWallet reference | 7 years |
| `energy_consumed` | bigint | TRON energy consumed | 7 years |
| `forensic_ledger_ref` | varchar(256) | ForensicLedger entry reference | 7 years |
| `confirmation_depth_configured` | smallint | Configured depth | 7 years |
| `confirmation_depth_actual` | smallint | Actual depth at finalisation | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor tx reference | 7 years |
| `recorded_at` | timestamptz | Record timestamp | 7 years |
| `lick_sig` | text | LICK signature | 7 years |

---

## 5. Audit Methodology for External Anchors

### 5.1 Overview of the Sovereign Auditor's methodology

The Sovereign Auditor's methodology for the External Anchors corridor is structured around three assertions that must be established for every cross-chain anchor event in the review window:

1. **Completeness.** Every KoreChain state root that was anchored to an external chain is represented by a complete, LICK-signed `ExternalAnchorPayload` record on KoreChain.
2. **Integrity.** The root hash embedded in every external chain anchor transaction matches the corresponding `ExternalAnchorPayload.root_hash` on KoreChain.
3. **Finality.** Every external chain anchor transaction has been confirmed at or beyond the configured `ConfirmationDepth` for the target chain.

These three assertions — completeness, integrity, and finality — are collectively known as the anchor triad. The Sovereign Auditor issues an unqualified opinion only when the anchor triad is established for the full review window. A qualified opinion identifies the specific records or chains for which one or more assertions cannot be established.

### 5.2 Cross-chain evidence envelope

The cross-chain evidence envelope is the full set of artefacts that together prove a KoreChain root has been anchored to one or more external public chains. The envelope for a single anchoring event consists of:

| Artefact | Source | Purpose |
|---|---|---|
| `ExternalAnchorPayload` record | KoreChain | Primary KoreChain evidence of the anchor intent |
| LICK signature on `ExternalAnchorPayload` | LICK key family registry | Proves authorised execution |
| External anchor transaction record | Relevant adapter (Bitcoin/Ethereum/TRON) | Proves the transaction was submitted |
| On-chain transaction receipt | External public chain node | Proves the transaction was confirmed |
| `ConfirmationDepth` snapshot | Adapter at finalisation | Proves the sovereign depth was reached |
| `BitcoinOpReturn` / `EthereumAnchorContract` event / `TronAnchorTx` record | Respective adapter | Proves the payload was embedded correctly |
| `ExternalChainObserver` co-signature | Observer service | Independent co-verification of the on-chain event |
| `ForensicLedger` entry | ForensicLedger service | Secondary index by KoreChain root |
| `SovereignBudgetBook` entry | Treasury service | Fee cost recorded |

The Sovereign Auditor verifies that every artefact in the envelope is present, correctly signed, and internally consistent. An envelope missing any single artefact is incomplete. An incomplete envelope cannot be cited as sovereign evidence.

### 5.3 AuditBundle completeness for external events

The `AuditBundle` is the formal deliverable of a Sovereign Auditor engagement on the External Anchors corridor. It must contain the following components to be regarded as complete by the Board of Examiners:

| Component | Mandatory | Description |
|---|---|---|
| Cover sheet | Yes | Engagement scope, review window, auditor persona, date |
| Corridor configuration snapshot | Yes | Full configuration at the start of the review window |
| `ExternalAnchorPayload` record set | Yes | All records in the review window with completeness assessment |
| Bitcoin adapter record set | Yes if Bitcoin anchors in scope | All Bitcoin adapter records with completeness assessment |
| Ethereum adapter record set | Yes if Ethereum anchors in scope | All Ethereum adapter records with completeness assessment |
| TRON adapter record set | Yes if TRON anchors in scope | All TRON adapter records with completeness assessment |
| LICK verification report | Yes | Batch LICK signature verification results |
| `ExternalChainObserver` verification report | Yes | Co-signature verification results |
| On-chain forensic samples | Yes (min. 10% sample per chain) | Forensic verification of on-chain payloads |
| `ForensicLedger` completeness report | Yes | One-to-one check of ForensicLedger vs AnchorPayload |
| `ConfirmationDepth` compliance report | Yes | Depth verification per anchor tx per chain |
| `SovereignBudgetBook` reconciliation | Yes | Fee cost vs approved envelope |
| Red flag register | Yes | All red flags identified with severity ratings |
| Finding schedule | Yes | All audit findings with severity, root cause, recommendation |
| Audit opinion | Yes | Formal opinion statement (see §9.2) |
| Auditor LICK signature | Yes | HMAC-SHA256/RSA-4096 signature over the full bundle |

An AuditBundle lacking any mandatory component is returned to the auditor for completion. A returned bundle resets the delivery SLO.

### 5.4 Chain-of-custody from external source

The chain of custody for a cross-chain anchor event begins at the point of KoreChain root generation and ends at the confirmation of the external anchor transaction at the sovereign `ConfirmationDepth`. The Sovereign Auditor must be able to trace every link in this chain:

1. **KoreChain root generation.** The root is generated deterministically from the canonical KoreChain state at a given block height. The `ExternalAnchorPayload.root_hash` must match the root of the KoreChain block at the `recorded_at` timestamp.

2. **Payload construction.** The `ExternalAnchorPayload` is constructed by the anchor module and LICK-signed by the operating persona. The payload is submitted to the relevant external chain adapter.

3. **Transaction construction.** The adapter constructs the external chain transaction — a Bitcoin transaction with an `OP_RETURN` output, an Ethereum call to `EthereumAnchorContract.commitRoot()`, or a TRON transaction carrying the `TronAnchorTx` payload.

4. **Transaction submission.** The transaction is submitted to the external chain node. The `FeeMarketOracle` provides the fee bid. The `AnchorWallet` funds the transaction.

5. **Mempool observation.** The transaction enters the external chain's mempool. The adapter monitors the mempool and alerts on drops or replacements.

6. **Block inclusion.** The transaction is included in a block. The adapter records the block height and transaction index.

7. **Confirmation depth achievement.** Subsequent blocks build on the block containing the anchor transaction. The adapter tracks the growing confirmation depth.

8. **Sovereign finalisation.** When `confirmation_depth_actual >= confirmation_depth_configured`, the adapter sets `anchor_pending=false` and updates the `ExternalAnchorPayload` record on KoreChain. The `ExternalChainObserver` co-signs the finalisation.

9. **`ForensicLedger` entry creation.** The `ForensicLedger` records the finalised anchor event, indexed by KoreChain root.

10. **`SovereignBudgetBook` update.** The final fee cost is recorded in the `SovereignBudgetBook`.

The Sovereign Auditor must be able to produce documentary evidence of each step. A chain-of-custody break at any step is a finding. The severity depends on the step: breaks at steps 3–5 (transaction construction, submission, mempool) are high severity; breaks at steps 7–10 (confirmation, finalisation, ledger) are critical severity.

### 5.5 External attestation verification

External attestation refers to the co-signatures and records produced by parties external to the Kore Nation's own infrastructure that corroborate the occurrence of a cross-chain anchor event. The primary source of external attestation in the External Anchors corridor is the `ExternalChainObserver`.

#### 5.5.1 ExternalChainObserver

`ExternalChainObserver` represents: *Independent external observer co-signing confirmations.*

The `ExternalChainObserver` is an independent service, operated by a sovereign-approved third party, that monitors the external public chains for anchor transactions and co-signs confirmation events. The Sovereign Auditor must verify:

1. The identity of the `ExternalChainObserver` operator against the approved observer registry maintained by the Board of Examiners.
2. The validity of each co-signature under the observer's registered LICK public key.
3. The timeliness of co-signatures — each co-signature must be produced within 300 seconds of the sovereign finalisation event.
4. The completeness of co-signatures — every anchor transaction finalisation in the review window must have a corresponding `ExternalChainObserver` co-signature.
5. The absence of substitution — no co-signature may reference an observer that was not the registered observer at the time of the event.

A co-signature from an unregistered observer is a critical finding and is treated as an unauthenticated attestation. The Sovereign Auditor may not rely on an unauthenticated attestation in the audit opinion.

#### 5.5.2 Correspondence with external chain operators

In addition to `ExternalChainObserver` co-signatures, the Sovereign Auditor has the authority to correspond directly with external chain operators — such as Bitcoin node operators, Ethereum infrastructure providers, or TRON network participants — to obtain independent confirmation of specific anchor events. Such correspondence must be:

1. Initiated by the Sovereign Auditor using their credentialled KoreID persona.
2. Countersigned by the Lead Faculty or Board of Examiners before despatch.
3. Responded to within a documented timeframe (typically 10 business days).
4. Preserved in the AuditBundle as supporting correspondence.

The Sovereign Auditor may not promise confidentiality to an external chain operator without Board authorisation. All correspondence is treated as potentially disclosable to regulators.

### 5.6 Reviewing external anchor attestation legitimacy

The legitimacy of an external anchor attestation rests on four conditions:

| Condition | Test | Finding if failed |
|---|---|---|
| Observer registration | Observer identity matches the Board-approved observer registry | Critical — unauthenticated attestation |
| Signature validity | LICK HMAC-SHA256/RSA-4096 signature verifies against registered public key | Critical — signature repudiation risk |
| Timeliness | Co-signature produced within 300 seconds of sovereign finalisation | High — SLO breach |
| Content consistency | Co-signature references same root hash, tx id, and chain as the internal record | Critical — evidence inconsistency |

The Sovereign Auditor applies all four tests to every `ExternalChainObserver` co-signature in the review window. A finding on any test is elevated to the Board of Examiners regardless of overall finding count.

### 5.7 SovereignIntervention triggers for external anchor failures

A `SovereignIntervention` is a formal sovereign act invoked by the Sovereign Auditor when the external anchor evidence crosses a defined threshold of risk. The following conditions trigger mandatory `SovereignIntervention`:

| Trigger | Threshold | Authority |
|---|---|---|
| Incomplete anchor triad | Any single anchor event with no on-chain confirmation and > 24 hours elapsed | Sovereign Auditor |
| `ConfirmationDepth` breach | Any chain reorganisation reaching or exceeding configured depth | Sovereign Auditor |
| `ExternalChainObserver` absence | > 5% of anchor events in review window lacking a co-signature | Sovereign Auditor |
| Critical finding accumulation | > 3 critical findings in a single AuditBundle | Sovereign Auditor with Board notification |
| `AnchorWallet` unauthorised access | Any access outside authorised operations | Sovereign Auditor with immediate Board notification |
| `EthereumAnchorContract` bypass | Any root committed to the contract outside the multi-sig governance | Sovereign Auditor with immediate Board notification |
| `BitcoinOpReturn` malformation | > 1% of `OP_RETURN` outputs not containing a valid KoreChain root | Sovereign Auditor |

A `SovereignIntervention` halts all further anchor operations on the affected corridor pending investigation. The Sovereign Auditor issues a `SovereignIntervention` order using the gateway API:

```bash
korecli sovereign-intervention issue \
  --corridor <corridor_ref> \
  --trigger <trigger_code> \
  --auditor-persona $AUDITOR_PERSONA \
  --out ./audit/<engagement_id>/sovereign-intervention-order.json
```

The order is automatically LICK-signed, timestamped, anchored on KoreChain, and transmitted to the Board of Examiners. The Sovereign Auditor has 48 hours from the order's issue to produce a preliminary finding schedule.

---

## 6. Regulatory Certification per Anchor

For each regulatory anchor governing the External Anchors corridor, the Sovereign Auditor must certify the following:

| Regulatory anchor | Governed operations | Required evidence | Minimum retention | Audit certification statement |
|---|---|---|---|---|
| FATF Rec 15 (New Technologies) | All external anchor operations; custody of `AnchorWallet`; `ExternalChainObserver` engagement | Risk assessment; custody records; observer registry; chain-of-custody documentation | 5 years (or 7 years per sovereign doctrine — the stricter applies) | "The External Anchors corridor complies with FATF Rec 15 risk-based requirements for new technology. Evidence is complete, attributed, and retained per the 7-year sovereign standard." |
| EU MiCAR | Anchor operations affecting EU-domiciled assets; `EthereumAnchorContract` governance; disclosure documentation | Transaction records; governance records; disclosure artefacts; `ConfirmationDepth` snapshots | 5 years | "EU MiCAR evidence obligations are satisfied for the review window. All anchor records affecting EU-domiciled assets are complete, governed, and retained." |
| UK FCA Cryptoasset Financial Promotions Regime | Anchor operations affecting UK-resident participants; documentation visible to UK participants | Communication records; disclosure artefacts; participant records | 5 years | "UK FCA evidence obligations are satisfied. All documentation relevant to UK-resident participants is complete and retained." |
| MAS PS-N02 (Singapore) DPT guidelines | Operational safeguards; evidence handling; audit trail requirements for Singapore-domiciled participants | Operational safeguard records; evidence handling logs; audit trail completeness | 5 years | "MAS PS-N02 obligations are satisfied for the review window. All operational safeguard and evidence handling requirements are met." |
| US FinCEN 31 CFR 1010 (MSB obligations) | KYC/AML evidence chain; recordkeeping; reporting obligations for US-domiciled participants | KYC/AML records; transaction records; SAR filing log | 5 years (or 7 years per sovereign doctrine — the stricter applies) | "US FinCEN 31 CFR 1010 obligations are satisfied. KYC/AML evidence is complete, attributed, and retained for all US-domiciled participants." |

The Sovereign Auditor signs each certification statement individually and includes all five in the AuditBundle. A certification statement is only signed when all underlying evidence has been reviewed and satisfies the relevant criteria.

---

## 7. Sovereign Auditor Role Obligations

The following table defines the full set of role obligations for the holder of `KN-SA-DLT-EA`.

| Obligation | Frequency | Deliverable | Escalation if not met |
|---|---|---|---|
| Review and certify all `ExternalAnchorPayload` records within 30 days of period end | Per review period (quarterly minimum) | Certified record set in AuditBundle | Automatic Board notification |
| Verify LICK signatures across all four adapter record sets | Per review period | LICK verification report | Automatic Board notification |
| Issue an audit opinion covering the anchor triad for all chains | Per review period | Signed audit opinion in AuditBundle | Suspension of credential |
| Review `ExternalChainObserver` co-signature registry | Quarterly | Observer registry currency report | Board notification |
| Review `EvidenceRecoveryKit` currency and drill records | Annually | Recovery readiness report | Board notification |
| Review `ChainSelectionMatrix` and `ConfirmationDepth` parameters | Annually or on change | Parameter currency report | Board notification |
| Correspond with external chain operators when evidence gaps are identified | As required | Correspondence record in AuditBundle | Board notification |
| Issue `SovereignIntervention` orders on trigger breach | On trigger (immediate) | Intervention order and preliminary finding schedule | Immediate Board escalation |
| Submit AuditBundle to Board of Examiners via Academy Registrar | Per review period | Countersigned AuditBundle | Suspension of credential |
| Re-attest credential annually (abbreviated) | Annual | Re-attestation certificate | Automatic credential suspension |
| Renew credential fully at month 24 | Every 24 months | Full renewal examination | Automatic credential expiry |
| Maintain Bond of Honour continuously | Continuous | No artefact — Bond is unconditional | Immediate credential revocation |

---

## 8. Audit-Finding Severity Matrix

The Sovereign Auditor assigns every audit finding a severity rating from the following four-level matrix. The rating determines the escalation path, the reporting obligation, and the time-to-remediation SLO.

| Severity | Code | Definition | Examples | Escalation | Time to remediation |
|---|---|---|---|---|---|
| Critical | CRIT | A finding that directly impairs the sovereign evidentiary position, exposes the Kore Nation to regulatory sanction, or constitutes a Bond of Honour breach | Missing anchor tx on any chain; `ExternalChainObserver` co-signature repudiation; `EthereumAnchorContract` bypass; unauthorised `AnchorWallet` access; `ConfirmationDepth` breach | Immediate Board of Examiners notification; `SovereignIntervention` considered | 24 hours from finding |
| High | HIGH | A finding that creates a material evidence gap, a control weakness, or an SLO breach that has not been remediated | `anchor_pending=true` > 600 s without waiver; LICK signature missing on > 0.1% of records; `FeeMarketOracle` deviation > 15% undocumented; co-signature timeliness breach > 5% of records | Board notification within 24 hours; finding included in AuditBundle | 5 business days |
| Medium | MED | A finding that represents a procedural non-compliance or a control gap that has not yet produced an evidence defect | `SovereignBudgetBook` entry missing for a completed anchor; `ForensicLedger` entry delay > 60 s; `CrossChainBridgePosture` document > 90 days old | Included in AuditBundle; Board notified in routine finding schedule | 20 business days |
| Low | LOW | A finding that is informational, represents a minor deviation, or is already in the remediation pipeline | Minor timestamp skew within acceptable tolerance; `EvidenceRecoveryKit` drill record > 11 months old (approaching 12-month limit); cosmetic record formatting deviation | Included in AuditBundle for completeness | 60 business days |

Findings are cumulative. A finding is not downgraded on account of prior findings in the same record or the same module. Each finding is independently rated and independently tracked to remediation.

---

## 9. Board-Level Reporting on External Anchor Compliance

### 9.1 Report structure

The Sovereign Auditor's Board-level report on External Anchor compliance is a formal document addressed to the Board of Examiners and submitted via the Academy Registrar. It has the following mandatory structure:

1. **Executive Summary.** Not more than two pages. States the review window, the scope, the anchor triad result for each chain, the total finding count by severity, and the audit opinion (unqualified, qualified, or adverse).
2. **Scope and Methodology.** Describes the review window, the modules in scope, the methodology applied (per §5), and any sampling methodology used for forensic verification.
3. **Finding Schedule.** A full schedule of all findings by severity, module, concept, root cause, and recommendation. Each finding is uniquely identified by `FIND-<engagement_id>-<sequence>`.
4. **Regulatory Certification Schedule.** A reproduction of the certifications from §6, each signed by the Sovereign Auditor.
5. **Chain-of-Custody Narrative.** A narrative account of the chain of custody for cross-chain anchor events in the review window, citing specific records and artefacts.
6. **Audit Opinion.** The formal opinion statement (see §9.2).
7. **Auditor Declaration.** The Sovereign Auditor's declaration under the Bond of Honour, LICK-signed.

The report is classified as Sovereign Confidential and is not distributed to candidates, external auditors, or third parties without Board authorisation.

### 9.2 Audit opinion statement

The audit opinion is the Sovereign Auditor's formal conclusion on cross-chain integrity for the review window. Three opinion forms are available:

**Unqualified opinion.** The anchor triad is established for all chains in scope for all anchor events in the review window. All regulatory certifications are satisfied. No critical or high findings remain unremediated.

> "In the opinion of the undersigned Sovereign Auditor, the External Anchors corridor operated in material compliance with the sovereign evidence doctrine, the anchor triad, and the applicable regulatory anchors during the review window [start] to [end]. No material evidence gaps, chain-of-custody breaks, or unresolved critical or high findings were identified."

**Qualified opinion.** The anchor triad is established except for specifically identified records or chains. At least one regulatory certification is subject to qualification. High findings remain unremediated but are documented.

> "In the opinion of the undersigned Sovereign Auditor, the External Anchors corridor operated in material compliance with the sovereign evidence doctrine during the review window [start] to [end], except as qualified in the finding schedule (references [FIND-x, FIND-y, ...]). The qualifications are material but contained. Immediate remediation is required per the finding schedule."

**Adverse opinion.** The anchor triad cannot be established for one or more chains. Critical findings are present and unremediated. A `SovereignIntervention` order has been or should immediately be issued.

> "In the opinion of the undersigned Sovereign Auditor, the External Anchors corridor did not operate in material compliance with the sovereign evidence doctrine during the review window [start] to [end]. The deficiencies identified in the finding schedule (references [FIND-x, FIND-y, ...]) are material and pervasive. Immediate sovereign intervention and remediation are required. The Sovereign Auditor has issued [or recommends the immediate issue of] a SovereignIntervention order."

### 9.3 Correspondence with external chain operators

The Sovereign Auditor's correspondence with external chain operators is conducted under the following protocol:

1. All correspondence is drafted in formal institutional prose, referencing the credential code `KN-SA-DLT-EA` and the engagement identifier.
2. Correspondence is countersigned by the Lead Faculty before despatch.
3. The subject line of any correspondence identifies the nature of the request (evidence request, anomaly inquiry, confirmation request) and the chain in question.
4. Responses are received, authenticated, and stored in the AuditBundle.
5. An unanswered evidence request is treated as an evidence gap after the agreed response deadline.
6. No commitment is made to an external chain operator regarding the internal findings or the audit opinion without Board authorisation.

### 9.4 SovereignIntervention: operational detail

When the Sovereign Auditor issues a `SovereignIntervention` order, the following operational steps occur:

1. The gateway halts all new anchor transaction submissions on the affected corridor.
2. In-flight transactions (submitted but unconfirmed) are monitored but not recalled.
3. The Board of Examiners is notified within 30 minutes via the Sentinel escalation channel.
4. The Sovereign Auditor has 48 hours to produce a preliminary finding schedule.
5. The preliminary finding schedule is reviewed by the Board of Examiners before the corridor may be re-opened.
6. The corridor re-opening is authorised jointly by the Sovereign Auditor and the Board of Examiners.
7. The full AuditBundle covering the intervention must be submitted within 10 business days of corridor re-opening.

The Sovereign Auditor may not unilaterally lift a `SovereignIntervention` order. Joint authorisation with the Board of Examiners is always required.

---

## 10. Concept Reference

The following table provides a concise reference for each of the fifteen governing concepts in the External Anchors track. Candidates are expected to know each concept's module, pillar, and description verbatim.

| Concept | Module | Pillar | Description |
|---|---|---|---|
| `ExternalAnchorPayload` | KoreChain | 1 | Chain-specific payload embedding a KoreChain root. |
| `ConfirmationDepth` | Bitcoin adapter (Nethereum/NBitcoin variants) | 2 | Sovereign confirmation depth per external chain. |
| `FeeMarketOracle` | Ethereum adapter (Nethereum) | 3 | Oracle producing dynamic fee bids per chain. |
| `ReorgWindow` | TRON adapter | 4 | Maximum allowed depth for reorganisation tolerance. |
| `BitcoinOpReturn` | KoreChain | 5 | OP_RETURN commitment embedding the KoreChain root. |
| `EthereumAnchorContract` | Bitcoin adapter (Nethereum/NBitcoin variants) | 6 | Smart contract holding committed roots with governance. |
| `TronAnchorTx` | Ethereum adapter (Nethereum) | 1 | TRON transaction carrying anchor payload with governance. |
| `AnchorWallet` | TRON adapter | 2 | Threshold-custody wallet funding external anchors. |
| `EvidenceRecoveryKit` | KoreChain | 3 | Runbook for reconstructing anchor evidence from raw chain data. |
| `AnchorRateLimit` | Bitcoin adapter (Nethereum/NBitcoin variants) | 4 | Sovereign-budget rate limit on anchor transactions. |
| `ExternalChainObserver` | Ethereum adapter (Nethereum) | 5 | Independent external observer co-signing confirmations. |
| `ForensicLedger` | TRON adapter | 6 | Ledger indexing external anchor transactions per root. |
| `ChainSelectionMatrix` | KoreChain | 1 | Matrix governing which chain anchors which asset class. |
| `SovereignBudgetBook` | Bitcoin adapter (Nethereum/NBitcoin variants) | 2 | Sovereign treasury book tracking anchor costs. |
| `CrossChainBridgePosture` | Ethereum adapter (Nethereum) | 3 | Posture doc describing bridge relationships with each chain. |

---

## 11. Evidence SLO Reference

For quick reference, the sovereign evidence SLOs governing the External Anchors corridor are:

| SLO | Value | Scope | Consequence of breach |
|---|---|---|---|
| Write SLO | 90 seconds | All individual write operations on KoreChain | `anchor_pending=true`; compaction required; audit finding if > 600 s |
| Batch compaction SLO | 300 seconds | Batch compaction operations | Compaction-lag waiver required if exceeded; HIGH finding |
| KoreChain anchor cadence | 15 minutes | KoreChain to external chain anchoring | Gap > 20 min requires documented waiver; HIGH finding |
| `ExternalChainObserver` co-signature timeliness | 300 seconds from finalisation | All chains | HIGH finding if > 5% of records breach |
| `SovereignIntervention` preliminary finding schedule | 48 hours from order issue | Intervention-triggered engagements | Escalation to Board |
| Full AuditBundle submission | 10 business days from corridor re-opening | Post-intervention engagements | Credential suspension risk |
| Routine AuditBundle submission | 30 days from period end | Quarterly review engagements | Board notification |
| Evidence retention | 7 years | All records on all modules | Irreversible non-compliance if breached |

---

## 12. LICK Signature Reference

All sovereign signing operations in the External Anchors corridor use LICK (Licensed Identity and Credential Keychain) under HMAC-SHA256/RSA-4096. The LICK framework ensures that:

1. Every record signed under LICK is attributable to a specific KoreID persona.
2. The signature algorithm (HMAC-SHA256/RSA-4096) provides both integrity (HMAC-SHA256 over the record body) and non-repudiation (RSA-4096 over the HMAC).
3. Public keys are held in the LICK key family registry and are rotated on the sovereign key management cadence.
4. The Sovereign Auditor verifies LICK signatures using the `korecli lick verify` command, referencing the key family at the time of signing (not the current key family — key family versions are archived).

The Sovereign Auditor must maintain their own LICK key family under `lick-family:production:external-anchors:sa:<auditor_id>`. All AuditBundle submissions and audit opinion statements are signed under this key. The key family is re-issued at each annual re-attestation.

---

## 13. Glossary of Sovereign Terms

| Term | Definition |
|---|---|
| Anchor triad | The three assertions of completeness, integrity, and finality that together constitute sovereign evidence of an external chain anchor event. |
| AuditBundle | The formal packaged deliverable of a Sovereign Auditor engagement, containing all records, findings, certifications, and the signed audit opinion. |
| Bond of Honour | The continuous and absolute sovereign covenant binding all participants on the Kore Nation corridors; unconditional and not subject to waiver. |
| Compaction-lag waiver | A documented waiver allowing an anchor SLO to be exceeded; countersigned by Lead Faculty or Board. |
| `ConfirmationDepth` | Sovereign confirmation depth per external chain; a governance parameter fixed at corridor onboarding. |
| Corridor Chamber | The sovereign body responsible for corridor configuration ratification. |
| Evidence gap | A record or set of records in which one or more evidence completeness criteria are not satisfied. |
| Evidence SLO | Service level objective governing the timeliness of evidence production; 90 seconds for writes, 300 seconds for batch compaction. |
| `ExternalAnchorPayload` | Chain-specific payload embedding a KoreChain root; the primary evidentiary object of the External Anchors track. |
| `ExternalChainObserver` | Independent external observer co-signing confirmation events on public chains. |
| `ForensicLedger` | Ledger indexing external anchor transactions by KoreChain root; used for evidence retrieval. |
| LICK | Licensed Identity and Credential Keychain; the signing framework using HMAC-SHA256/RSA-4096. |
| Qualified opinion | An audit opinion that is affirmative except for specifically identified records or findings. |
| Re-attestation | Annual abbreviated examination confirming continued competence; required by the credential. |
| `ReorgWindow` | Maximum allowed depth for reorganisation tolerance on the TRON network; a chain-specific governance parameter. |
| Sentinel | The sovereign monitoring and case management system; raises `CASE_OPEN` and `CASE_ELEVATED` on anomalies. |
| `SovereignIntervention` | A formal sovereign act invoked by the Sovereign Auditor to halt corridor operations pending investigation. |
| `SovereignBudgetBook` | Sovereign treasury book tracking all anchor costs per corridor. |

---

*End of KoreChain-DLT — External Anchors — Sovereign Auditor Handbook (`KN-CM-DLT-EA-SA-001`). Issued under Bond of Honour. All contents are sovereign doctrine; no deviation is acceptable in examination or production.*

---

## 14. Credential Lifecycle

### 14.1 Acquisition pathway

The `KN-SA-DLT-EA` credential is not open-entry. Candidates must satisfy the following prerequisite conditions before an application to sit the Sovereign Auditor examination is accepted by the Board of Examiners:

1. **Active `KN-ARCH-DLT-EA` credential.** The candidate must hold the current Architect tier credential for the External Anchors track. The Architect credential must be active at the time of application, at the time of examination, and at the time of the credential award. A lapsed Architect credential disqualifies the application without prejudice to re-application.
2. **Minimum 12 months of active engagement on the External Anchors corridor.** The candidate must produce a signed engagement log attesting to at least twelve months of active corridor engagement, countersigned by the Lead Faculty or a Board of Examiners member.
3. **Two completed AuditBundle submissions (as co-auditor).** The candidate must produce evidence of having contributed to at least two completed AuditBundle submissions in a co-auditor capacity, countersigned by the supervising Sovereign Auditor.
4. **Bond of Honour acknowledgement.** The candidate must sign a new Bond of Honour acknowledgement specific to the Sovereign Auditor tier. This is distinct from any earlier Bond of Honour acknowledgements at lower tiers.
5. **Faculty recommendation.** At least one faculty recommendation from a credentialled member of the faculty for the External Anchors track.

Applications failing any of these conditions are returned to the applicant. Deficiencies are enumerable and remediable; no permanent bar exists for an incomplete application, provided the deficiency is resolved.

### 14.2 Examination structure at award

The examination for `KN-SA-DLT-EA` consists of four sections:

- **Section A — Multiple choice and short answer (40 marks).** Twenty questions drawn from modules, concepts, and doctrinal references in this handbook.
- **Section B — Applied analysis (30 marks).** Three structured scenarios requiring the candidate to identify findings, assign severity ratings, and produce a finding schedule.
- **Section C — AuditBundle construction (20 marks).** One exercise requiring the candidate to assemble a complete AuditBundle from provided evidence artefacts, including a signed audit opinion.
- **Section D — Oral viva (10 marks).** A supervised viva in which the candidate is questioned by two faculty members on one randomly selected topic from the seven sovereign pillars.

The pass mark is 70 across all four sections. A candidate who passes Sections A, B, and C but fails Section D may retake Section D only within 60 days. A candidate who fails any of Sections A, B, or C must retake the full examination.

### 14.3 Annual re-attestation

The credential expires annually. Re-attestation consists of an abbreviated assessment:

1. A written declaration confirming no material change to the candidate's independence position, conflicts register, or operating scope.
2. Submission of evidence of at least one completed AuditBundle since the last attestation (or re-attestation).
3. A 20-question multiple-choice paper on current corridor doctrine, including any updates since the last re-attestation. Pass mark: 75%.
4. Faculty countersignature of the re-attestation record.

Re-attestation must be completed within 30 days of the credential anniversary. A credential not re-attested within 30 days of anniversary is automatically suspended. A suspended credential may be reinstated by completing the re-attestation assessment within a further 60 days. A credential suspended for more than 60 days expires and requires full re-examination.

### 14.4 Full renewal at month 24

At the 24-month anniversary, the credential requires full renewal rather than abbreviated re-attestation. Full renewal is a full re-examination under the current examination structure. The examination syllabus at full renewal reflects any changes to the corridor doctrine in the intervening 24 months. Candidates are advised to review the current version of all six artefact files in this credential pack before sitting the renewal examination.

### 14.5 Credential suspension and revocation

**Suspension** occurs automatically in the following circumstances:
- Re-attestation not completed within 30 days of anniversary.
- Full renewal not completed within 60 days of the 24-month anniversary.
- A High finding in a submitted AuditBundle that is not remediated within the 5-business-day SLO, and no remediation plan is submitted to the Board of Examiners.
- A Critical finding in a submitted AuditBundle that is not actioned within 24 hours.

**Revocation** occurs in the following circumstances:
- Bond of Honour breach — any breach is grounds for immediate and permanent revocation.
- Submission of a materially false or fraudulent AuditBundle.
- Failure to issue a `SovereignIntervention` order when a trigger threshold was demonstrably crossed.
- Conviction of a relevant offence under applicable law.

Revocation is irreversible. A revoked holder may not hold any tier of `KN-*-DLT-*` credential. Revocation is recorded in the credential registry with the reason and the date.

---

## 15. Operating Standards — Independence, Conflicts, and Record-Keeping

### 15.1 Independence requirements

The Sovereign Auditor occupying `KN-SA-DLT-EA` must maintain independence from the operations they audit. Independence is defined as the absence of any financial, personal, or organisational interest that would, in the view of a reasonable observer, impair the Sovereign Auditor's ability to deliver an objective opinion.

The following circumstances automatically impair independence and must be declared immediately to the Board of Examiners:

| Circumstance | Effect | Disclosure obligation |
|---|---|---|
| Financial interest in any party whose assets are anchored on the audited corridor | Opinion on that corridor may not be issued | Immediate declaration to Board |
| Employment or engagement by the Kore Nation in an operational role on the audited corridor | Opinion may not be issued without Board waiver | Immediate declaration to Board |
| Familial relationship (first-degree) with any operating persona on the audited corridor | Specific records involving that persona must be excluded from the opinion and handed to a substitute auditor | Declaration at commencement of engagement |
| Receipt of any gift, hospitality, or inducement from any party subject to the audit | Must be declined; if inadvertently received, declared and returned | Immediate declaration to Board |
| Directorship or other governance role in any entity anchoring assets on the corridor | Opinion on that corridor may not be issued | Immediate declaration to Board |

An impairment that is not declared promptly is itself a Bond of Honour breach and grounds for revocation.

### 15.2 Conflicts register

The Sovereign Auditor maintains a conflicts register — a written record of all potential conflicts of interest, their nature, their disclosure date, and the Board of Examiners' resolution of each conflict. The register is:

1. Updated at each engagement commencement.
2. Included as an annex to each AuditBundle.
3. Reviewed by the Board of Examiners at each re-attestation.
4. Retained for 7 years per the sovereign retention standard.

An empty conflicts register entry at engagement commencement constitutes the auditor's positive assertion that no conflicts exist.

### 15.3 Record-keeping obligations

The Sovereign Auditor is personally responsible for the retention of:

| Record | Retention period | Storage requirement |
|---|---|---|
| All AuditBundles submitted | 7 years | Sovereign-classified, LICK-signed storage |
| Engagement correspondence (external and internal) | 7 years | Same |
| Conflicts register | 7 years | Same |
| Evidence samples (forensic chain retrievals) | 7 years | Same |
| `SovereignIntervention` orders and preliminary finding schedules | 7 years | Same |
| Credential acquisition, re-attestation, and renewal records | Duration of credential plus 7 years | Same |

Records stored in personal capacity (off-platform) must be protected to the equivalent standard of the on-platform sovereign storage. Loss of records is a High finding at minimum; loss of records in a context where a regulatory inquiry is pending is a Critical finding.

### 15.4 Professional conduct obligations

In addition to the Bond of Honour, the Sovereign Auditor is bound by the following professional conduct obligations:

1. **Objectivity.** The Sovereign Auditor's opinions are based on evidence. Opinions formed on the basis of personal relationships, commercial interests, or administrative convenience are not sovereign opinions.
2. **Confidentiality.** Sovereign Confidential materials are not disclosed outside the authorised audience without Board authorisation. This obligation survives the expiry or revocation of the credential.
3. **Competence.** The Sovereign Auditor does not opine on matters outside their competence. A matter outside competence is referred to the Board of Examiners for assignment to an appropriately credentialled auditor.
4. **Timeliness.** AuditBundles are submitted on time. Where a timing constraint cannot be met, the Board of Examiners is notified in advance with a revised schedule and a reason.
5. **Accuracy.** All statements of fact in an AuditBundle are accurate to the best of the Sovereign Auditor's knowledge and belief. Material errors discovered after submission require a correction addendum, LICK-signed and submitted to the Board of Examiners.

---

## 16. Circuit-Breaker Pattern and Compaction Protocol

### 16.1 Circuit-breaker pattern for bridge connectors

External Anchors corridor adapters implement a circuit-breaker pattern to protect KoreChain from cascading failures caused by external chain unavailability, fee market extremes, or persistent mempool rejection. The circuit-breaker has three states:

| State | Trigger | Behaviour | Recovery |
|---|---|---|---|
| CLOSED | Normal operating conditions | Anchor transactions submitted at the configured cadence; `FeeMarketOracle` recommendations followed | None required |
| OPEN | Five consecutive anchor transaction failures within 15 minutes; or fee market more than 5× the configured maximum bid; or external chain node unreachable for > 5 minutes | Anchor transaction submission suspended; all incoming `ExternalAnchorPayload` records remain in `anchor_pending=true` state; Sentinel `CASE_OPEN` raised | Automatic re-evaluation after 15 minutes; or manual re-close by Architect-tier persona under the Sovereign Auditor's observation |
| HALF-OPEN | 15-minute automatic re-evaluation period after OPEN | A single probe transaction is submitted; all others remain queued | If probe succeeds: circuit transitions to CLOSED; if probe fails: circuit returns to OPEN with extended 30-minute recovery timer |

The Sovereign Auditor reviews circuit-breaker state transitions during an audit engagement. Every OPEN state transition must be documented in the Sentinel case log with:

1. The triggering condition (timestamped).
2. The duration of the OPEN state.
3. The recovery method (automatic or manual).
4. The Architect-tier persona who authorised manual re-close (if applicable).
5. Whether any `ExternalAnchorPayload` records remained in `anchor_pending=true` beyond the 600-second High finding threshold during the OPEN period.

Circuit-breaker OPEN events that are not documented in the Sentinel case log are High findings. An undocumented manual re-close is a Critical finding.

### 16.2 Compaction protocol for `anchor_pending` records

When KoreChain records carry `anchor_pending=true` beyond the 300-second batch SLO — whether due to a circuit-breaker OPEN event, external chain congestion, or a `FeeMarketOracle` failure — the compaction protocol is invoked.

The compaction protocol is a documented sovereign procedure with the following steps:

**Step 1 — Compaction-lag waiver.** The operating persona requests a compaction-lag waiver from the Lead Faculty or a Board of Examiners member, citing the affected records by `korechain_id` range, the cause of the lag, and the estimated resolution time.

**Step 2 — Waiver countersignature.** The Lead Faculty or Board member countersigns the waiver within their authority. The waiver is LICK-signed and anchored on KoreChain.

**Step 3 — Backlog resolution.** Once the circuit-breaker returns to CLOSED (or the external chain conditions normalise), the queued `ExternalAnchorPayload` records are submitted in temporal order, oldest first.

**Step 4 — Confirmation tracking.** Each submitted backlog transaction is tracked to sovereign finalisation under the standard `ConfirmationDepth` requirements.

**Step 5 — `anchor_pending` clearance.** As each transaction achieves sovereign finalisation, `anchor_pending` is set to `false` and the `anchor_tx_id` is populated.

**Step 6 — Compaction-lag report.** On completion of backlog clearance, the operating persona produces a compaction-lag report listing all affected records, the waiver reference, and the actual duration of the lag.

**Step 7 — Sovereign Auditor review.** The compaction-lag report is submitted to the Sovereign Auditor for review at the next engagement. The auditor verifies that the waiver was properly authorised, that the backlog was cleared in temporal order, and that no records remain in `anchor_pending=true` beyond 600 seconds without waiver.

The Sovereign Auditor treats any `anchor_pending=true` record beyond 600 seconds without a compaction-lag waiver as a High finding. A record beyond 1800 seconds (30 minutes) without a waiver is a Critical finding.

### 16.3 `EvidenceRecoveryKit` protocol

The `EvidenceRecoveryKit` is the runbook for reconstructing anchor evidence from raw chain data in the event that KoreChain records are unavailable or suspected of corruption. It is a sovereign instrument maintained by the operating team and reviewed by the Sovereign Auditor.

The `EvidenceRecoveryKit` must contain:

1. **Chain-by-chain retrieval scripts.** Documented, tested scripts for retrieving `OP_RETURN` payloads from Bitcoin, `RootCommitted` events from the `EthereumAnchorContract`, and `TronAnchorTx` payloads from the TRON network, given only a KoreChain root hash and a date range.
2. **LICK key archive instructions.** Instructions for retrieving the archived LICK public key for any given signing period, to enable LICK signature verification against historical records.
3. **`ForensicLedger` rebuild procedure.** A procedure for rebuilding the `ForensicLedger` index from raw chain data if the live `ForensicLedger` is unavailable.
4. **`FeeMarketOracle` historical data access.** Instructions for accessing historical `FeeMarketOracle` records (for post-hoc fee compliance verification).
5. **Drill completion record.** A signed record of the most recent recovery drill, including the date, the scope (which chains were tested), the outcome, and the name of the operating persona who conducted the drill.

The Sovereign Auditor verifies the `EvidenceRecoveryKit` is current (updated within 12 months), complete (all five components present), and drilled (drill record within 12 months). A missing or expired `EvidenceRecoveryKit` is a High finding. An `EvidenceRecoveryKit` that has never been drilled is a Critical finding.

---

## Appendix A: Sovereign Auditor Quick Reference Card

This appendix provides a condensed reference for use during examination and during live audit engagements.

### A.1 Credential at a glance

| Item | Value |
|---|---|
| Credential code | `KN-SA-DLT-EA` |
| Credential reference | `KN-CM-DLT-EA-SA-001` |
| Track | KoreChain-DLT / External Anchors |
| Tier | Sovereign Auditor |
| Valid | 12 months (re-attestation); full renewal at month 24 |
| Governing document | This handbook (`02-handbook.md`) |

### A.2 Seven pillars at a glance

| # | Pillar |
|---|---|
| 1 | External chain adapter topology and custody. |
| 2 | Anchor transaction lifecycle — submit, confirm, prove. |
| 3 | Fee market posture and sovereign budget envelope. |
| 4 | Re-org tolerance and confirmation depth discipline. |
| 5 | Chain-specific forensics and evidence retrieval. |
| 6 | Recovery under external network stress. |
| 7 | Evidence must survive Board, regulator, and sovereign-auditor scrutiny. |

### A.3 Fifteen concepts at a glance

| Concept | Module | One-line description |
|---|---|---|
| `ExternalAnchorPayload` | KoreChain | Chain-specific payload embedding a KoreChain root. |
| `ConfirmationDepth` | Bitcoin adapter | Sovereign confirmation depth per external chain. |
| `FeeMarketOracle` | Ethereum adapter | Oracle producing dynamic fee bids per chain. |
| `ReorgWindow` | TRON adapter | Maximum allowed depth for reorganisation tolerance. |
| `BitcoinOpReturn` | KoreChain | OP_RETURN commitment embedding the KoreChain root. |
| `EthereumAnchorContract` | Bitcoin adapter | Smart contract holding committed roots with governance. |
| `TronAnchorTx` | Ethereum adapter | TRON transaction carrying anchor payload with governance. |
| `AnchorWallet` | TRON adapter | Threshold-custody wallet funding external anchors. |
| `EvidenceRecoveryKit` | KoreChain | Runbook for reconstructing anchor evidence from raw chain data. |
| `AnchorRateLimit` | Bitcoin adapter | Sovereign-budget rate limit on anchor transactions. |
| `ExternalChainObserver` | Ethereum adapter | Independent external observer co-signing confirmations. |
| `ForensicLedger` | TRON adapter | Ledger indexing external anchor transactions per root. |
| `ChainSelectionMatrix` | KoreChain | Matrix governing which chain anchors which asset class. |
| `SovereignBudgetBook` | Bitcoin adapter | Sovereign treasury book tracking anchor costs. |
| `CrossChainBridgePosture` | Ethereum adapter | Posture doc describing bridge relationships with each chain. |

### A.4 Critical SLOs at a glance

| SLO | Value |
|---|---|
| Write operation | 90 seconds |
| Batch compaction | 300 seconds |
| KoreChain anchor cadence | 15 minutes (20-minute outer limit with waiver) |
| `ExternalChainObserver` co-signature | 300 seconds from finalisation |
| `anchor_pending` HIGH threshold | 600 seconds |
| `anchor_pending` CRITICAL threshold | 1800 seconds |
| `SovereignIntervention` preliminary findings | 48 hours |
| Routine AuditBundle submission | 30 days from period end |
| Post-intervention AuditBundle | 10 business days from corridor re-opening |
| Evidence retention | 7 years |
| `EvidenceRecoveryKit` renewal | 12 months |

### A.5 Regulatory anchors at a glance

| Code | Regulation | Primary relevance |
|---|---|---|
| FATF-15 | FATF Rec 15 (New Technologies) | All anchor operations; custody; observer engagement |
| EU-MCAR | EU MiCAR | EU-domiciled assets; `EthereumAnchorContract` governance |
| UK-FCA | UK FCA Cryptoasset Financial Promotions Regime | UK-resident participants; disclosure |
| SG-MAS | MAS PS-N02 (Singapore) DPT guidelines | Singapore-domiciled participants; operational safeguards |
| US-FINCEN | US FinCEN 31 CFR 1010 | US-domiciled participants; KYC/AML evidence |

### A.6 Severity codes at a glance

| Code | Escalation | Remediation SLO |
|---|---|---|
| CRIT | Immediate Board notification; `SovereignIntervention` | 24 hours |
| HIGH | Board notification within 24 hours | 5 business days |
| MED | Routine Board finding schedule | 20 business days |
| LOW | AuditBundle record only | 60 business days |

---

## Appendix B: Evidence Retrieval Decision Path

The following decision path guides the Sovereign Auditor through the evidence retrieval process for any cross-chain anchor event.

| Step | Question | Yes path | No path |
|---|---|---|---|
| B.1 | Does a KoreChain `ExternalAnchorPayload` record exist for the event? | Proceed to B.2 | CRIT finding — missing primary evidence; raise `SovereignIntervention` if > 24 h elapsed |
| B.2 | Is the LICK signature on the `ExternalAnchorPayload` valid? | Proceed to B.3 | CRIT finding — signature failure |
| B.3 | Is `anchor_tx_id` populated? | Proceed to B.4 | HIGH or CRIT finding depending on elapsed time (see §8) |
| B.4 | Is `anchor_pending=false`? | Proceed to B.5 | Check elapsed time; HIGH if 600 s–1800 s; CRIT if > 1800 s without waiver |
| B.5 | Does a corresponding adapter record exist (Bitcoin/Ethereum/TRON)? | Proceed to B.6 | HIGH finding — missing adapter record |
| B.6 | Is the adapter record LICK-signed and complete? | Proceed to B.7 | HIGH finding — incomplete adapter record |
| B.7 | Is the on-chain transaction verifiable at the external node? | Proceed to B.8 | CRIT finding — on-chain evidence not retrievable |
| B.8 | Is `confirmation_depth_actual >= confirmation_depth_configured`? | Proceed to B.9 | CRIT finding — sovereign depth not reached |
| B.9 | Does the on-chain payload contain the correct `root_hash`? | Proceed to B.10 | CRIT finding — payload integrity failure |
| B.10 | Is an `ExternalChainObserver` co-signature present and valid? | Proceed to B.11 | HIGH finding if isolated; CRIT if > 5% of records in window |
| B.11 | Is a `ForensicLedger` entry present for this event? | Proceed to B.12 | MED finding — ForensicLedger indexing gap |
| B.12 | Is a `SovereignBudgetBook` entry present for the fee cost? | Evidence envelope complete | MED finding — treasury record gap |

A complete evidence envelope that passes all twelve steps contributes a positive finding to the chain-of-custody narrative and is counted toward the anchor triad. An envelope that fails any step contributes a negative finding at the severity level specified in the No path column.

---

## Appendix C: Examination Calibration Notes for Faculty

This appendix is addressed to faculty and examiners. It is not examination material.

### C.1 Marking guidance for Section B (Applied analysis)

Section B scenarios are marked against the following rubric. Each scenario is worth 10 marks.

| Criterion | Marks available | Description |
|---|---|---|
| Finding identification | 4 | Candidate identifies all findings present in the scenario. 0.5 marks per correct finding; 0.5 mark deducted per spurious finding; minimum 0. |
| Severity assignment | 2 | Candidate assigns correct severity (CRIT/HIGH/MED/LOW) to each finding. 0.5 per correctly rated finding; no penalty for misrating an unidentified finding. |
| Regulatory citation | 2 | Candidate cites the relevant regulatory anchor for each finding (FATF-15, EU-MCAR, UK-FCA, SG-MAS, US-FINCEN). 0.5 per correct citation. |
| Pillar citation | 1 | Candidate cites the relevant sovereign pillar by number and text for the overall scenario. 1 mark for correct citation; 0 for incorrect or absent. |
| Professional conduct | 1 | Candidate's analysis is expressed in institutional prose without editorial comment on the operating team; does not exceed the auditor's role; notes escalation path correctly. |

Candidates who identify all critical and high findings in a Section B scenario, even if they mis-rate some medium or low findings, are regarded as having met the minimum competence threshold for that scenario. A candidate who misses a critical finding in all three scenarios fails Section B regardless of performance on other criteria.

### C.2 Oral viva calibration

The oral viva selects one sovereign pillar at random and poses three questions:

1. A definitional question: "State pillar [n] in full and explain its doctrinal significance for the Sovereign Auditor."
2. An applied question: "In an engagement where [specific evidence condition], how does pillar [n] govern the auditor's response?"
3. A boundary question: "What is the limit of the auditor's authority under pillar [n], and who must authorise any action beyond that limit?"

Marking is holistic on a 10-point scale. 0–3: insufficient competence; 4–6: basic competence; 7–8: competent; 9–10: distinguished. Faculty assess on accuracy of doctrine, precision of language, and clarity of reasoning. Candidates who quote the handbook verbatim but cannot explain the applied and boundary questions score no higher than 6.

### C.3 AuditBundle exercise (Section C) calibration

The Section C AuditBundle exercise provides the candidate with a set of evidence artefacts — pre-populated records, forensic outputs, and fee data — and requires the candidate to assemble a complete AuditBundle and write a signed audit opinion. Marking:

| Component | Marks | Notes |
|---|---|---|
| Bundle completeness (all mandatory components present) | 8 | 0.5 per component; refer to §5.3 table |
| Audit opinion form (correct form chosen — unqualified/qualified/adverse) | 4 | 2 marks for correct form; 2 marks for correct qualification language |
| Finding schedule accuracy | 4 | 1 per correctly identified and rated finding from the provided artefacts |
| LICK-signature notation | 2 | Candidate correctly notes where LICK signatures are required and by whom |
| Regulatory certification (all five anchors addressed) | 2 | 0.4 per regulatory anchor |

A candidate who chooses the wrong opinion form (e.g., unqualified when critical findings are present) loses all 4 marks for the opinion component and is flagged to the Board of Examiners for supplementary assessment.

### C.4 Pre-examination preparation guidance for faculty

1. Faculty must read the current version of all six artefact files before each examination sitting. The syllabus (`01-syllabus.md`) takes precedence in case of any discrepancy; faculty report discrepancies to the Board of Examiners immediately.
2. Section B scenarios are refreshed by the Board of Examiners at least once every six months. Faculty must not use stale scenarios.
3. Faculty must not disclose examination content to candidates. Any inadvertent disclosure must be reported to the Board of Examiners within 24 hours.
4. Marking panels for Section B and Section C consist of two faculty members. Where marks diverge by more than 2 on any criterion, a third faculty member adjudicates.
5. Viva panels consist of two faculty members. Where the panel's holistic scores diverge by more than 2 points, the panel reconvenes for a brief moderation session before finalising.

---

*Appendices A, B, and C form an integral part of KoreChain-DLT — External Anchors — Sovereign Auditor Handbook (`KN-CM-DLT-EA-SA-001`). This document is issued under Bond of Honour. All contents are sovereign doctrine; no deviation is acceptable in examination or production.*

---

## 17. Conduct During Live Audit Engagements

### 17.1 Engagement commencement protocol

Every live audit engagement on the External Anchors corridor opens with a formal commencement protocol. The Sovereign Auditor:

1. Issues an engagement-open notification to the operating team, citing the engagement identifier, the review window, and the scope. The notification is LICK-signed and acknowledged within one business day.
2. Updates the conflicts register and annexes it to the engagement file.
3. Retrieves the current corridor configuration snapshot and records the retrieval timestamp.
4. Confirms with the Board of Examiners Registrar that the AuditBundle submission deadline is calendared.

No evidence review commences before the commencement protocol is complete. Evidence reviewed before the commencement protocol is inadmissible in the AuditBundle.

### 17.2 Evidence sampling doctrine

Where the Sovereign Auditor applies statistical sampling — for example, the 10% minimum forensic sample per chain — the sampling method must be:

1. **Documented.** The sampling method (random, systematic, risk-stratified) is stated in the AuditBundle scope and methodology section.
2. **Reproducible.** Given the same population, a second auditor applying the stated method would select the same sample or a demonstrably equivalent one.
3. **Risk-aware.** Samples must include all records that triggered a red flag condition under §4, regardless of the statistical sample. Red-flagged records are mandatory inclusions.
4. **Declared.** The sample size as a proportion of the population is stated. Any upward deviation from the 10% minimum is explained.

A sample that excludes known red-flag records, regardless of statistical justification, is not a sovereign sample. The Board of Examiners regards an understated sample as a finding against the auditor.

### 17.3 Interaction with operating team during engagement

The Sovereign Auditor may request clarification from the operating team on specific records or configurations during the engagement. The following rules govern such interaction:

| Interaction type | Permissible | Protocol |
|---|---|---|
| Request for a specific record by identifier | Yes | Written request via the gateway; response stored in engagement file |
| Request for explanation of a configuration decision | Yes | Written request; response stored in engagement file |
| Attendance at an operational stand-up or briefing | Only if expressly invited by Lead Faculty | Attendance noted in engagement file; Sovereign Auditor does not comment on operational decisions |
| Provision of advice or guidance to the operating team during engagement | No — during the engagement the Sovereign Auditor is independent of the operational function | Any such request is declined and the declination noted |
| Access to live system consoles or production tooling | No — read access via the sovereign API only | Any offer of direct console access is declined and reported to the Board of Examiners |

### 17.4 Disagreement with the operating team

Where the Sovereign Auditor and the operating team disagree on the interpretation of a finding, the following escalation path applies:

1. The disagreement is noted in writing in the engagement file, citing the specific finding and the nature of the disagreement.
2. The Sovereign Auditor's opinion prevails pending escalation.
3. The operating team may escalate to the Lead Faculty within 3 business days of the finding notation.
4. The Lead Faculty reviews the disagreement and issues a ruling within 5 business days.
5. If the operating team disagrees with the Lead Faculty's ruling, the matter is referred to the Board of Examiners for final determination.
6. The Board of Examiners' determination is final and is binding on all parties.

A finding is not withdrawn during the escalation process. It remains in the AuditBundle with a notation that it is subject to escalation. The escalation outcome is appended to the AuditBundle as a signed addendum.

### 17.5 Engagement close and AuditBundle sealing

On completion of the evidence review, the Sovereign Auditor:

1. Assembles the full AuditBundle per the mandatory components listed in §5.3.
2. Issues the audit opinion in the appropriate form (§9.2) and inserts it into the AuditBundle.
3. Signs the Auditor Declaration under the Bond of Honour.
4. Applies the LICK signature over the complete AuditBundle under the auditor's key family `lick-family:production:external-anchors:sa:<auditor_id>`.
5. Submits the sealed AuditBundle to the Board of Examiners Registrar via the gateway.
6. Issues an engagement-close notification to the operating team.

A sealed AuditBundle may not be altered after submission. Errors discovered after sealing require a signed correction addendum, submitted separately and cross-referenced to the original bundle by engagement identifier.

---

## 18. Sovereign Constants for Recall

The following constants are examined in Section A. Candidates must know them precisely.

| Constant | Value | Context |
|---|---|---|
| LICK algorithm | HMAC-SHA256/RSA-4096 | All sovereign signing operations |
| Write SLO | 90 seconds | All individual KoreChain write operations |
| Batch compaction SLO | 300 seconds | Batch compaction operations |
| KoreChain anchor cadence | 15 minutes | External chain anchoring cadence |
| Anchor cadence outer limit (with waiver) | 20 minutes | Maximum gap before waiver is required |
| `anchor_pending` HIGH threshold | 600 seconds | Below which a High finding is triggered |
| `anchor_pending` CRITICAL threshold | 1800 seconds | Above which a Critical finding is triggered |
| `FeeMarketOracle` gas deviation tolerance | ±15% | Ethereum adapter; documented override required beyond this |
| `ExternalChainObserver` timeliness SLO | 300 seconds | From sovereign finalisation |
| `ExternalChainObserver` absence HIGH trigger | > 5% of records | Threshold above which a HIGH finding is mandatory |
| Bitcoin default `ConfirmationDepth` | 6 blocks | Sovereign default; set at corridor onboarding |
| Evidence retention | 7 years | All records on all modules |
| `EvidenceRecoveryKit` renewal | 12 months | Kit and drill both required within 12 months |
| `CrossChainBridgePosture` renewal | 90 days | Maximum age before renewal finding |
| `SovereignIntervention` preliminary findings | 48 hours | From order issue |
| Post-intervention AuditBundle | 10 business days | From corridor re-opening |
| Routine AuditBundle submission | 30 days | From period end |
| Credential re-attestation window | 30 days from anniversary | Re-attestation must be complete |
| Re-attestation suspension window | 60 days from anniversary | Credential suspended if not re-attested |
| Re-attestation failure expiry | 60 days post-suspension | Credential expires; full re-examination required |
| Full renewal | Month 24 | Full re-examination required |
| Regulatory minimum retention (FATF/FinCEN) | 5 years (7 years by sovereign doctrine) | Stricter standard applies |
| `SovereignBudgetBook` overspend alert | > 5% of approved envelope | Undocumented overspend is a finding |
| Circuit-breaker OPEN auto-recovery | 15 minutes | Probe transaction sent |
| Circuit-breaker HALF-OPEN recovery failure | 30-minute extended timer | Probe failed; extended recovery |
| `AnchorRateLimit` breach | Any breach | Even a single breach is a red flag |
| `ExternalChainObserver` timeliness HIGH threshold | > 5% breach | Mandatory HIGH finding |
| `ConfirmationDepth` breach | Any reorg at or beyond configured depth | Mandatory `SovereignIntervention` |

All constants above are examined without reference materials. The candidate who cannot recall a constant under examination conditions does not hold that constant to the sovereign standard.

---

*End of KoreChain-DLT — External Anchors — Sovereign Auditor Handbook (`KN-CM-DLT-EA-SA-001`), as extended. Issued under Bond of Honour. All contents are sovereign doctrine; no deviation is acceptable in examination or production.*

---

## 19. Supplementary Doctrine — The Bond of Honour in the Sovereign Auditor Context

The Bond of Honour is the continuous and absolute sovereign covenant that binds every participant on the Kore Nation's corridors. For the Sovereign Auditor it has a specific operational meaning beyond the general covenant: the Bond of Honour obligates the auditor to issue findings, opinions, and interventions that reflect the evidence — not the interests of any party, not the administrative convenience of any schedule, not the preference of any faculty member or Board member.

The Bond of Honour is not suspended during an engagement commencement, an escalation, a dispute, or a period of corridor stress. It applies at full force at every moment from credential award to credential expiry or revocation.

### 19.1 What the Bond of Honour requires of the Sovereign Auditor specifically

1. **An adverse opinion when the evidence demands it.** If the anchor triad cannot be established and critical findings are present, the auditor issues an adverse opinion. A qualified opinion under these circumstances is a Bond of Honour breach.
2. **A `SovereignIntervention` order when a trigger threshold is crossed.** The auditor does not defer the order pending internal discussion. Deferral is a Bond of Honour breach.
3. **Full disclosure of conflicts.** The auditor discloses every conflict, however minor. A conflict concealed for administrative convenience is a Bond of Honour breach.
4. **Refusal of any attempt to influence the opinion.** Any approach — from any party, however senior — that invites the auditor to soften a finding, change an opinion, or withhold a `SovereignIntervention` order is refused in writing and reported to the Board of Examiners. Compliance with such a request is a Bond of Honour breach.
5. **Accuracy and completeness of the AuditBundle.** The auditor does not omit evidence, does not misrepresent findings, and does not present a partial finding schedule as a complete one. Any such act is a Bond of Honour breach.

The Bond of Honour is enforced by the Board of Examiners. A breach results in immediate credential revocation and permanent bar from all tiers of the `KN-*-DLT-*` credential family.

### 19.2 The Bond of Honour and regulatory correspondence

When the Sovereign Auditor corresponds with a regulator — under their own name, as the named correspondent for a regulatory inquiry — the Bond of Honour applies to every statement in that correspondence. A false statement to a regulator is not merely a Bond of Honour breach under sovereign doctrine; it may also constitute a criminal offence under applicable law. The Sovereign Auditor is personally responsible for the accuracy of all regulatory correspondence bearing their credential code.

The Kore Nation provides legal counsel to support regulatory correspondence where required. The Sovereign Auditor may request such support from the Board of Examiners. Requesting legal support does not suspend the Bond of Honour obligation to be truthful in correspondence.

### 19.3 Invoking the Bond of Honour in an AuditBundle

Every AuditBundle submitted by the Sovereign Auditor contains a signed Auditor Declaration under the Bond of Honour. The declaration text is prescribed:

> "I, [auditor persona handle], holder of `KN-SA-DLT-EA` issued under reference `KN-CM-DLT-EA-SA-001`, declare under the Bond of Honour that this AuditBundle is accurate, complete, and prepared in accordance with the sovereign doctrine of the Kore Nation External Anchors corridor. I have not concealed any material evidence, suppressed any finding, or acted under the influence of any interest other than the evidentiary record. The audit opinion contained herein reflects my independent professional judgement. Issued [date], LICK-signed under [key family reference]."

The declaration is non-negotiable. A bundle submitted without a signed declaration is not a sovereign AuditBundle. The Board of Examiners returns it immediately.

---

*The Bond of Honour doctrine above supplements and does not replace any earlier Bond of Honour acknowledgement held by the auditor. The Sovereign Auditor tier Bond of Honour is the most onerous tier of the covenant and is signed separately at credential acquisition.*

---

## Appendix D: Cross-Reference Index — Concepts, Modules, Pillars, and Sections

The following cross-reference index maps each governing concept to its module, pillar, the primary section of this handbook in which it is substantively discussed, and the examination section most likely to feature it.

| Concept | Module | Pillar | Primary handbook section | Exam section |
|---|---|---|---|---|
| `ExternalAnchorPayload` | KoreChain | 1 | §4.1.6 | A, B, C |
| `ConfirmationDepth` | Bitcoin adapter | 2 | §4.2.6, §5.4 | A, B |
| `FeeMarketOracle` | Ethereum adapter | 3 | §4.3.6, §16.2 | A, B |
| `ReorgWindow` | TRON adapter | 4 | §4.4.6, §5.7 | A, B |
| `BitcoinOpReturn` | KoreChain | 5 | §4.1.7, §4.2.5 | A, B, C |
| `EthereumAnchorContract` | Bitcoin adapter | 6 | §4.3.7, §4.3.5 | A, B |
| `TronAnchorTx` | Ethereum adapter | 1 | §4.4.5, §5.2 | A, B |
| `AnchorWallet` | TRON adapter | 2 | §4.4.2, §15.3 | A, B |
| `EvidenceRecoveryKit` | KoreChain | 3 | §16.3, §4.4.5 | A, B |
| `AnchorRateLimit` | Bitcoin adapter | 4 | §4.2.2, §18 | A |
| `ExternalChainObserver` | Ethereum adapter | 5 | §5.5.1, §5.6 | A, B, C |
| `ForensicLedger` | TRON adapter | 6 | §4.4.7, §5.2 | A, B |
| `ChainSelectionMatrix` | KoreChain | 1 | §4.2.1, §4.3.1 | A |
| `SovereignBudgetBook` | Bitcoin adapter | 2 | §4.2.7, §5.2 | A, B |
| `CrossChainBridgePosture` | Ethereum adapter | 3 | §4.3.2, §18 | A |

The cross-reference index is a study aid, not an exhaustive mapping. A concept may appear in multiple handbook sections beyond those listed; candidates are expected to navigate the handbook fully rather than relying on this index alone.

---

*End of Appendix D. This appendix, together with Appendices A, B, and C, and sections 1 through 19 above, constitutes the complete text of the KoreChain-DLT — External Anchors — Sovereign Auditor Handbook (`KN-CM-DLT-EA-SA-001`). Document version current as at credential pack issue date. All contents are sovereign doctrine. Bond of Honour applies throughout.*

---

## Document Control

| Field | Value |
|---|---|
| Document reference | KN-CM-DLT-EA-SA-001 |
| Document type | Sovereign credential handbook |
| Track | KoreChain-DLT / External Anchors |
| Tier | Sovereign Auditor |
| Credential code | KN-SA-DLT-EA |
| Governing pillars | Seven (see §2) |
| Governing concepts | Fifteen (see §10) |
| Governing regulatory anchors | Five (see §3.4 and §6) |
| Retention classification | Sovereign Confidential |
| Distribution | Board of Examiners; credentialled faculty; enrolled candidates only |
| Review cadence | Annual; or on material corridor change |

*Issued under Bond of Honour.*
