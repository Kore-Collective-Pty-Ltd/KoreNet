# KoreChain-DLT - External Anchors - Sovereign Auditor (KN-SA-DLT-EA) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Sovereign Auditor credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The External Anchors track exists because sovereign operations need a common doctrine for the modules KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter. Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: External chain adapter topology and custody. Anchor transaction lifecycle — submit, confirm, prove. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is treated in this handbook as a sovereign control surface inside the External Anchors track. Its charter is to make `ExternalAnchorPayload` and related corridor evidence attributable, reviewable, and governable within the broader posture 'External chain adapter topology and custody.'.

#### 4.1.2 Subsystems and named components

1. ExternalAnchorPayload service surface
2. ConfirmationDepth service surface
3. FeeMarketOracle service surface
4. ReorgWindow service surface
5. BitcoinOpReturn service surface
6. EthereumAnchorContract service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/external-anchors/korechain/status`
- `GET /v1/external-anchors/korechain/evidence/{id}`
- `POST /v1/external-anchors/korechain/review`
- `POST /v1/external-anchors/korechain/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ExternalAnchorPayload` and `ReorgWindow`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially FATF Rec 15 (New Technologies). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreChain` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ReorgWindow` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is treated in this handbook as a sovereign control surface inside the External Anchors track. Its charter is to make `ConfirmationDepth` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Anchor transaction lifecycle — submit, confirm, prove.'.

#### 4.2.2 Subsystems and named components

1. BitcoinOpReturn service surface
2. EthereumAnchorContract service surface
3. TronAnchorTx service surface
4. AnchorWallet service surface
5. EvidenceRecoveryKit service surface
6. AnchorRateLimit service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `bitcoin-adapter-nethereum/nbitcoin-variants_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/external-anchors/bitcoin-adapter-nethereum/nbitcoin-variants/status`
- `GET /v1/external-anchors/bitcoin-adapter-nethereum/nbitcoin-variants/evidence/{id}`
- `POST /v1/external-anchors/bitcoin-adapter-nethereum/nbitcoin-variants/review`
- `POST /v1/external-anchors/bitcoin-adapter-nethereum/nbitcoin-variants/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ConfirmationDepth` and `BitcoinOpReturn`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially EU MiCAR (Markets in Crypto-Assets Regulation). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `Bitcoin adapter (Nethereum/NBitcoin variants)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `BitcoinOpReturn` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is treated in this handbook as a sovereign control surface inside the External Anchors track. Its charter is to make `FeeMarketOracle` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Fee market posture and sovereign budget envelope.'.

#### 4.3.2 Subsystems and named components

1. EvidenceRecoveryKit service surface
2. AnchorRateLimit service surface
3. ExternalChainObserver service surface
4. ForensicLedger service surface
5. ChainSelectionMatrix service surface
6. SovereignBudgetBook service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `ethereum-adapter-nethereum_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/external-anchors/ethereum-adapter-nethereum/status`
- `GET /v1/external-anchors/ethereum-adapter-nethereum/evidence/{id}`
- `POST /v1/external-anchors/ethereum-adapter-nethereum/review`
- `POST /v1/external-anchors/ethereum-adapter-nethereum/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `FeeMarketOracle` and `EthereumAnchorContract`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially UK FCA Cryptoasset Financial Promotions Regime. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `Ethereum adapter (Nethereum)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `EthereumAnchorContract` remains within the drift, timing, or governance boundaries declared by the track.
### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

`TRON adapter` is treated in this handbook as a sovereign control surface inside the External Anchors track. Its charter is to make `ReorgWindow` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Re-org tolerance and confirmation depth discipline.'.

#### 4.4.2 Subsystems and named components

1. ChainSelectionMatrix service surface
2. SovereignBudgetBook service surface
3. CrossChainBridgePosture service surface
4. ExternalAnchorPayload service surface
5. ConfirmationDepth service surface
6. FeeMarketOracle service surface

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `tron-adapter_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.4.4 Public interfaces

- `GET /v1/external-anchors/tron-adapter/status`
- `GET /v1/external-anchors/tron-adapter/evidence/{id}`
- `POST /v1/external-anchors/tron-adapter/review`
- `POST /v1/external-anchors/tron-adapter/attest`

#### 4.4.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ReorgWindow` and `TronAnchorTx`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.4.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially MAS PS-N02 (Singapore) DPT guidelines. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.4.7 Operational posture

Operationally, `TRON adapter` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `TronAnchorTx` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain | Intake the governing event | signed request or identifier |
| 2 | Bitcoin adapter (Nethereum/NBitcoin variants) | Validate policy and scope | countersigned review note |
| 3 | TRON adapter | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain | Detect off-nominal posture | metric, identifier, or state code |
| 2 | TRON adapter | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. FATF Rec 15 (New Technologies) matters because the Kore Nation interprets it as a sovereign obligation on external anchors evidence, control, and review quality.
2. EU MiCAR (Markets in Crypto-Assets Regulation) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. UK FCA Cryptoasset Financial Promotions Regime matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. MAS PS-N02 (Singapore) DPT guidelines matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. US FinCEN 31 CFR 1010 (MSB obligations) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `ExternalAnchorPayload`

Chain-specific payload embedding a KoreChain root. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'External chain adapter topology and custody.'.

### 7.2 `ConfirmationDepth`

Sovereign confirmation depth per external chain. In course doctrine, the concept is always read against the modules `Bitcoin adapter (Nethereum/NBitcoin variants)` and the pillar 'Anchor transaction lifecycle — submit, confirm, prove.'.

### 7.3 `FeeMarketOracle`

Oracle producing dynamic fee bids per chain. In course doctrine, the concept is always read against the modules `Ethereum adapter (Nethereum)` and the pillar 'Fee market posture and sovereign budget envelope.'.

### 7.4 `ReorgWindow`

Maximum allowed depth for reorganisation tolerance. In course doctrine, the concept is always read against the modules `TRON adapter` and the pillar 'Re-org tolerance and confirmation depth discipline.'.

### 7.5 `BitcoinOpReturn`

OP_RETURN commitment embedding the KoreChain root. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Chain-specific forensics and evidence retrieval.'.

### 7.6 `EthereumAnchorContract`

Smart contract holding committed roots with governance. In course doctrine, the concept is always read against the modules `Bitcoin adapter (Nethereum/NBitcoin variants)` and the pillar 'Recovery under external network stress.'.

### 7.7 `TronAnchorTx`

TRON transaction carrying anchor payload with governance. In course doctrine, the concept is always read against the modules `Ethereum adapter (Nethereum)` and the pillar 'External chain adapter topology and custody.'.

### 7.8 `AnchorWallet`

Threshold-custody wallet funding external anchors. In course doctrine, the concept is always read against the modules `TRON adapter` and the pillar 'Anchor transaction lifecycle — submit, confirm, prove.'.

### 7.9 `EvidenceRecoveryKit`

Runbook for reconstructing anchor evidence from raw chain data. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Fee market posture and sovereign budget envelope.'.

### 7.10 `AnchorRateLimit`

Sovereign-budget rate limit on anchor transactions. In course doctrine, the concept is always read against the modules `Bitcoin adapter (Nethereum/NBitcoin variants)` and the pillar 'Re-org tolerance and confirmation depth discipline.'.

### 7.11 `ExternalChainObserver`

Independent external observer co-signing confirmations. In course doctrine, the concept is always read against the modules `Ethereum adapter (Nethereum)` and the pillar 'Chain-specific forensics and evidence retrieval.'.

### 7.12 `ForensicLedger`

Ledger indexing external anchor transactions per root. In course doctrine, the concept is always read against the modules `TRON adapter` and the pillar 'Recovery under external network stress.'.

### 7.13 `ChainSelectionMatrix`

Matrix governing which chain anchors which asset class. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'External chain adapter topology and custody.'.

### 7.14 `SovereignBudgetBook`

Sovereign treasury book tracking anchor costs. In course doctrine, the concept is always read against the modules `Bitcoin adapter (Nethereum/NBitcoin variants)` and the pillar 'Anchor transaction lifecycle — submit, confirm, prove.'.

### 7.15 `CrossChainBridgePosture`

Posture doc describing bridge relationships with each chain. In course doctrine, the concept is always read against the modules `Ethereum adapter (Nethereum)` and the pillar 'Fee market posture and sovereign budget envelope.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped external anchors event involving `ExternalAnchorPayload` and a governance or control question tied to `ConfirmationDepth`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped external anchors event involving `ConfirmationDepth` and a governance or control question tied to `FeeMarketOracle`.

Actors: named operators, reviewers, and governance holders from `Bitcoin adapter (Nethereum/NBitcoin variants)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped external anchors event involving `FeeMarketOracle` and a governance or control question tied to `ReorgWindow`.

Actors: named operators, reviewers, and governance holders from `Ethereum adapter (Nethereum)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped external anchors event involving `ReorgWindow` and a governance or control question tied to `BitcoinOpReturn`.

Actors: named operators, reviewers, and governance holders from `TRON adapter`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped external anchors event involving `BitcoinOpReturn` and a governance or control question tied to `EthereumAnchorContract`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `ExternalAnchorPayload` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `ConfirmationDepth`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `FeeMarketOracle`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `ReorgWindow`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `BitcoinOpReturn`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `EthereumAnchorContract`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `TronAnchorTx`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `AnchorWallet`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `EvidenceRecoveryKit`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `AnchorRateLimit`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. FATF Rec 15 (New Technologies)
4. EU MiCAR (Markets in Crypto-Assets Regulation)
5. UK FCA Cryptoasset Financial Promotions Regime
6. MAS PS-N02 (Singapore) DPT guidelines
7. US FinCEN 31 CFR 1010 (MSB obligations)
8. KoreChain doctrine and production operating notes
9. Bitcoin adapter (Nethereum/NBitcoin variants) doctrine and production operating notes
10. Ethereum adapter (Nethereum) doctrine and production operating notes
11. TRON adapter doctrine and production operating notes
12. ExternalAnchorPayload handling standard
13. ConfirmationDepth handling standard
14. FeeMarketOracle handling standard
15. ReorgWindow handling standard
16. BitcoinOpReturn handling standard
17. EthereumAnchorContract handling standard
18. TronAnchorTx handling standard
19. AnchorWallet handling standard
20. EvidenceRecoveryKit handling standard
21. AnchorRateLimit handling standard
22. ExternalChainObserver handling standard
23. ForensicLedger handling standard
24. ChainSelectionMatrix handling standard
25. SovereignBudgetBook handling standard

## 12. Closing Statement

The External Anchors handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
