# KoreChain-DLT — External Anchors — Engineer (KN-E-DLT-EA) — Case Scenarios

## Governance

**Credential:** KN-E-DLT-EA  
**Reference:** KN-CM-DLT-EA-E-001  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona pattern:** `persona:kn:sandbox:external-anchors:e:candidate-<NNN>`

This document presents twenty case scenarios for the External Anchors Engineer credential. Cases C-01 through C-10 are **active cases** used in the practical assessment. Cases C-11 through C-20 are **self-study cases** for independent preparation.

Each active case carries a maximum of 15 marks distributed as follows:

| Component | Marks |
|---|---|
| Sovereign conflict identification | 4 |
| Escalation path | 3 |
| Regulatory anchor citation | 3 |
| Evidence artefacts | 3 |
| Bond of Honour statement | 2 |
| **Total** | **15** |

Candidates are expected to work through each active case within 12 minutes. All responses are submitted under Bond of Honour.

---

## Active Cases (C-01 through C-10)

---

### C-01 — Duplicate Anchor Transaction on Bitcoin Adapter

**Case reference:** `CASE-EA-E-C01`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-101`  
**Module:** Bitcoin adapter

**Timeline.**  
At 09:14:00 the connector submits an anchor transaction for `korechain_id=aa11bb22` to the Bitcoin network. The `ExternalAnchorPayload` is serialised and submitted via `SerialiseOpReturnData`. At 09:14:45 the connector's retry logic fires because the first submission returned a network timeout. A second identical transaction is submitted. At 09:15:10 both transactions appear in the Bitcoin mempool. At 09:18:00 both transactions are confirmed in the same block. The `ForensicLedger` records two entries for the same `korechain_id`.

**Doctrinal conflict.**  
The deduplication store was not checked before the retry submission. The `ExternalAnchorPayload` deduplication check is keyed on `(korechain_id, "BTC_ANCHOR")`. The connector bypassed this check because the first submission returned a timeout rather than an explicit failure. Two confirmed Bitcoin transactions now contain an `OP_RETURN` commitment to the same `korechain_id`. While the KoreChain record itself is not duplicated, the on-chain evidence is ambiguous: any party querying the Bitcoin chain for the anchor evidence for `aa11bb22` will find two competing transactions. The sovereign evidence for this record is weakened.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict. Which pillar is violated, and what is the specific operational failure?

   **Model answer.** Pillar 5 (chain-specific forensics and evidence retrieval) is violated because the on-chain evidence is now ambiguous. The specific failure is that the idempotency mechanism was not correctly implemented: the deduplication check must cover network-timeout scenarios as well as explicit failures. The deduplication key `(korechain_id, "BTC_ANCHOR")` must be written to the deduplication store at the moment the first submission is dispatched, not only when a confirmation is received.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer opens a `CASE_ELEVATED` Sentinel case citing dual anchor transaction on Bitcoin. The Lead Engineer is notified immediately. The `ForensicLedger` entries are preserved. A post-incident report is filed within 24 hours, documenting both `btc_txid` values, the deduplication failure root cause, and the corrective action.

3. **(3 marks)** Cite the regulatory anchor and state the specific obligation.

   **Model answer.** EU MiCAR: the evidence package must be unambiguous and reconstructable from raw chain data. Two competing `OP_RETURN` transactions for the same `korechain_id` fail the unambiguous requirement. The engineer must document which transaction is the canonical anchor and why (e.g., the earlier one by block position) and include this documentation in the `EvidenceRecoveryKit`.

4. **(3 marks)** List the evidence artefacts the engineer must produce.

   **Model answer.** (a) The `ForensicLedger` extract showing both entries. (b) The `bitcoin_adapter_id` record for `korechain_id=aa11bb22` with both `btc_txid` values. (c) The deduplication store state at the time of the retry. (d) The post-incident report including the code-level fix applied to the retry logic.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all information herein is accurate and complete, and that the corrective action has been applied to prevent recurrence."

---

### C-02 — AnchorRateLimit Exhaustion Before End of Window

**Case reference:** `CASE-EA-E-C02`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-102`  
**Module:** Bitcoin adapter

**Timeline.**  
The Bitcoin adapter is configured with an `AnchorRateLimit` of 100 anchor submissions per 15-minute window. At 11:00:00 the window opens. By 11:08:30 the limit has been exhausted. Ninety-four further anchor requests are queued but cannot be submitted. The 15-minute KoreChain anchor cycle fires at 11:14:55, but the batch of 94 records cannot be committed because the rate limit is not reset until 11:15:00. The SLO for 12 of the queued records is breached by the time the window resets.

**Doctrinal conflict.**  
The `AnchorRateLimit` is a sovereign budget constraint, not merely a technical throttle. Exhausting the limit before the anchor cycle fires means that records are not anchored within the SLO. The sovereign evidence chain is degraded for the 12 records whose SLO was breached. The corridor's `SovereignBudgetBook` should have flagged the approaching limit at 75% consumption (75 submissions).

**Questions.**

1. **(4 marks)** Identify the sovereign conflict and the pillar violated.

   **Model answer.** Pillar 3 (fee market posture and sovereign budget envelope) is violated. The `SovereignBudgetBook` alert threshold was not configured or was ignored. The rate limit is a sovereign constraint analogous to a fee budget: exhausting it before the anchor cycle constitutes a failure to manage the sovereign budget. The 12 SLO-breached records represent a measurable evidence degradation.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer opens a `CASE_OPEN` Sentinel case for SLO breach on 12 records. The Sentinel case is elevated to `CASE_ELEVATED` if the records are not anchored within the next cycle. The `SovereignBudgetBook` alert threshold is reviewed and corrected. The Lead Engineer is notified.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** US FinCEN 31 CFR 1010: all anchor records must be retained for 7 years with complete and accurate evidence. SLO-breached records that are subsequently anchored in the next cycle must carry an annotation that the original SLO was breached. The annotation preserves the complete and accurate record required by FinCEN.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The `AnchorRateLimit` consumption log for the affected window. (b) The list of 12 `korechain_id` values whose SLO was breached. (c) The `SovereignBudgetBook` configuration showing the 75% alert threshold (or its absence). (d) The Sentinel case record.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all twelve affected records have been subsequently anchored and that the SLO breach annotation has been applied to each."

---

### C-03 — FeeMarketOracle Returning Zero for Base Fee

**Case reference:** `CASE-EA-E-C03`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-103`  
**Module:** Ethereum adapter

**Timeline.**  
At 14:00:00 the Ethereum adapter queries the `FeeMarketOracle`. The oracle returns `base_fee_gwei: 0` and `stale: false`. The connector treats this as a valid oracle response and submits three anchor transactions with `max_fee_gwei: 0.5`. The transactions enter the Ethereum mempool. By 14:05:00 none has been included in a block; the actual network base fee at that moment is 22 gwei.

**Doctrinal conflict.**  
A `base_fee_gwei` of zero is not a valid EIP-1559 value when the network is active. The connector lacked a guard that rejects oracle responses with physically impossible fee values. The oracle source was likely mis-configured or was returning a test-environment value. The connector should have detected the anomaly and refused to submit until a valid oracle response was obtained.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict.

   **Model answer.** Pillar 3 (fee market posture) is violated. The `FeeMarketOracle` validation guard is missing: a zero `base_fee_gwei` from a live-network oracle is physically impossible and must be rejected. Submitting anchor transactions at `max_fee_gwei: 0.5` on a live Ethereum network where the base fee is 22 gwei guarantees non-inclusion, producing an SLO breach. The connector's validation logic is a design defect.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer opens a `CASE_ELEVATED` Sentinel case citing zero-fee oracle anomaly and SLO breach. The three stuck transactions are fee-bumped using RBF (Replace-By-Fee on Ethereum: resubmit with the same nonce and a higher gas price). The oracle source configuration is investigated and corrected. A code fix is deployed to add a `base_fee_gwei > 0` validation guard in the connector.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** UK FCA Cryptoasset Financial Promotions Regime: fee bids must be sourced from a valid and approved oracle. An oracle returning physically impossible values is not a valid source. The connector's submission using an invalid oracle source is a compliance exposure.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The oracle response log showing `base_fee_gwei: 0`. (b) The three Ethereum transaction receipts (or mempool status) for the stuck transactions. (c) The fee-bump transaction receipts. (d) The code change implementing the validation guard.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that the oracle validation guard has been deployed and that all three affected transactions have been fee-bumped and confirmed."

---

### C-04 — ReorgWindow Breach on TRON During Planned Maintenance

**Case reference:** `CASE-EA-E-C04`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-104`  
**Module:** TRON adapter

**Timeline.**  
The TRON network undergoes an unannounced soft fork at block 18,500,000. The fork produces a transient fork condition lasting 22 blocks. The `ReorgWindow` monitor detects a re-org at depth 22, which exceeds the configured `reorg_window_depth` of 18. Four anchor transactions confirmed between blocks 18,499,996 and 18,499,999 are flagged as `state_code=9` (DISPUTED). The TRON network stabilises at 18,500,011.

**Doctrinal conflict.**  
The soft fork produced a re-org depth that exceeded the sovereign `ReorgWindow`. Four anchor records that were released as confirmed are retroactively invalidated. The corridor's `ChainSelectionMatrix` should include a mechanism for detecting planned and unplanned TRON soft fork events and temporarily raising `reorg_window_depth` before the event. This mechanism does not exist.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict.

   **Model answer.** Pillar 4 (re-org tolerance and confirmation depth discipline) is violated. The `reorg_window_depth` was configured at 18, which was insufficient for a TRON soft fork event. The absence of a fork-event monitor that could trigger a temporary `reorg_window_depth` elevation is a design gap. The four disputed records represent a sovereign evidence gap that must be addressed via `EvidenceRecoveryKit`.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer opens a `CASE_ELEVATED` Sentinel case for four disputed records. The `EvidenceRecoveryKit` procedure for TRON is initiated for each affected record. A post-incident review is scheduled to update the `ChainSelectionMatrix` with TRON soft fork risk. A change proposal to increase `reorg_window_depth` for TRON is submitted to the Corridor Chamber.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** MAS PS-N02 (Singapore): `ReorgWindow` parameters for TRON must be reviewed against current network conditions. The soft fork event is evidence that the current parameter is insufficient. The review and parameter change must be recorded in the change-management ledger.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The `ReorgWindow` monitor log showing the re-org detection at depth 22. (b) The four `tron_adapter_id` records with `state_code=9`. (c) The TRON network fork event data (block numbers, fork resolution). (d) The `EvidenceRecoveryKit` execution results for the four records.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all four disputed records have been re-anchored and that the change proposal for `reorg_window_depth` has been submitted."

---

### C-05 — Implementing a New External Chain Adapter

**Case reference:** `CASE-EA-E-C05`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-105`  
**Module:** KoreChain (new adapter onboarding)

**Timeline.**  
The engineering team is tasked with implementing a new external chain adapter for the Polkadot network. The engineer has been assigned lead responsibility. The adapter must implement `IExternalAnchorConnector`, submit `ExternalAnchorPayload`-compliant records, integrate with the `FeeMarketOracle`, and pass sandbox integration tests. The corridor sandbox is `corridor:sandbox:external-anchors-e`.

**Doctrinal conflict.**  
There is no doctrinal conflict in this case as the scenario describes a development task. The case assesses the engineer's ability to apply the correct architecture, data model, and compliance posture from inception.

**Questions.**

1. **(4 marks)** Describe the mandatory interface methods the new adapter must implement and explain why each is non-negotiable.

   **Model answer.** The adapter must implement `IExternalAnchorConnector`: (a) `SubmitAnchorAsync(ExternalAnchorPayload payload, CancellationToken ct)` — non-negotiable because this is the canonical entry point for all anchor submissions; deviating from the interface would prevent the adapter from participating in the connector registry. (b) `QueryConfirmationAsync(string externalTxId, CancellationToken ct)` — non-negotiable because `ConfirmationDepth` enforcement depends on this method; without it the adapter cannot confirm anchor depth. (c) `RecoverEvidenceAsync(string koreChainId, CancellationToken ct)` — non-negotiable because `EvidenceRecoveryKit` relies on this method; the absence of chain-specific evidence recovery would make the Polkadot adapter incompatible with forensic audit procedures.

2. **(3 marks)** Describe the escalation path for a failed integration test in the sandbox.

   **Model answer.** The engineer opens a development Sentinel case (sandbox severity) citing the failed test. The test failure log is preserved as an artefact. The adapter code is corrected and the test re-run. No production deployment may proceed until all integration tests pass in the sandbox corridor. The Lead Engineer signs off the test results before the adapter is promoted to staging.

3. **(3 marks)** Cite the regulatory anchor relevant to the new adapter's chain selection.

   **Model answer.** FATF Rec 15 (New Technologies): a new external chain must be assessed for its ability to support `persona_ref` attributability. The Polkadot adapter must ensure that every `ExternalAnchorPayload` carries a valid `persona_ref` and that the chain's account model supports the `AnchorWallet` threshold-custody scheme.

4. **(3 marks)** List the artefacts the engineer must produce before the adapter goes live.

   **Model answer.** (a) The `IExternalAnchorConnector` implementation with full unit test coverage. (b) The `EvidenceRecoveryKit` runbook for Polkadot. (c) The `ChainSelectionMatrix` entry for Polkadot, including the proposed `ConfirmationDepth` and `ReorgWindow` parameters. (d) The sandbox integration test results signed by the Lead Engineer.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all artefacts listed are accurate and that no production deployment of the Polkadot adapter will occur before sandbox validation is complete."

---

### C-06 — SLO Breach Traced to FeeMarketOracle Staleness

**Case reference:** `CASE-EA-E-C06`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-106`  
**Module:** Ethereum adapter

**Timeline.**  
At 16:00:00 the `FeeMarketOracle` source for Ethereum goes offline without triggering the configured alert. The connector continues to use the cached fee bid from 15:55:00. Between 16:00:00 and 16:08:00, five anchor transactions are submitted using the stale bid. By 16:08:00 the Ethereum base fee has risen from 18 gwei to 45 gwei. All five transactions remain unconfirmed. The SLO breach counter increments for all five. At 16:08:30 the Sentinel alert fires and the on-call engineer is paged.

**Doctrinal conflict.**  
The `FeeMarketOracle` alert failed to fire when the source went offline. This is a monitoring defect independent of the fee-staleness issue. The connector has no guard against submitting with a bid that is more than one standard deviation below the current network floor. Both defects compounded to produce a 5-record SLO breach.

**Questions.**

1. **(4 marks)** Identify the two independent defects and the pillar each violates.

   **Model answer.** Defect 1: Oracle source monitoring failed to alert on loss of connectivity (pillar 3 — fee market posture; the sovereign budget is exposed to runaway un-confirmable submissions). Defect 2: The connector has no floor-check guard against submitting a bid more than one standard deviation below the current network estimate (pillar 3 again — the connector's fee discipline is insufficient for a volatile fee environment). Together these produce the 5-record SLO breach, also implicating pillar 2.

2. **(3 marks)** Describe the escalation path and the immediate corrective actions.

   **Model answer.** The engineer opens `CASE_ELEVATED` for five SLO-breached records. Immediate actions: (a) fee-bump all five transactions using the current network fee obtained from a backup oracle; (b) activate the backup oracle as the primary until the failed source is restored; (c) file the monitoring defect as a code change request with P0 priority; (d) notify the Lead Engineer.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** UK FCA Cryptoasset Financial Promotions Regime: fee bids must be sourced from a valid and current oracle. The backup oracle must be approved in the corridor onboarding dossier; using an unapproved emergency source would itself be a compliance exposure.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The oracle source availability log showing the 16:00:00 outage. (b) The five `ethereum_adapter_id` records with their `anchor_pending=true` status and `base_fee_gwei` values. (c) The fee-bump transaction receipts for all five. (d) The Sentinel case record. (e) The code change request for the monitoring defect.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all five affected records have been confirmed and that both identified defects have been logged for remediation."

---

### C-07 — AnchorWallet Quorum Failure During Anchor Cycle

**Case reference:** `CASE-EA-E-C07`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-107`  
**Module:** All adapters

**Timeline.**  
At 08:45:00 the 15-minute KoreChain anchor cycle fires. The `AnchorWallet` quorum health check returns `quorum_state: "DEGRADED"` because key-holder 1's HSM is unreachable. The connector cannot sign anchor transactions because the 2-of-3 quorum cannot be assembled. The batch of 23 records from the cycle cannot be submitted. By 08:50:00 the SLO is breached for all 23 records.

**Doctrinal conflict.**  
The `AnchorWallet` is operating below quorum. The corridor's contingency plan for HSM unavailability was not exercised in the preceding 6-month review cycle. The `EvidenceRecoveryKit` runbook does not include a section for quorum-failure contingency.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict and the pillar violated.

   **Model answer.** Pillar 1 (external chain adapter topology and custody) is violated. The threshold-custody scheme requires 2-of-3 quorum; with key-holder 1's HSM unreachable, the corridor cannot submit anchor transactions. The 23-record SLO breach is a direct consequence of the custody architecture operating below its minimum quorum. The absence of a tested contingency plan compounds the violation.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer immediately opens `CASE_ELEVATED` for AnchorWallet quorum failure. The Lead Engineer activates the HSM recovery procedure for key-holder 1. If the HSM cannot be recovered within 30 minutes, the alternative quorum (key-holders 2 and 3) is activated under emergency authorisation. The 23 records are queued for submission as soon as quorum is restored. The contingency plan gap is filed as a post-incident action item.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** EU MiCAR: custody arrangements for signing keys must ensure continuity of operations. An HSM failure that renders the signing quorum inoperative is a MiCAR-relevant operational risk that must be documented and remediated.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The `AnchorWallet` quorum health log showing `quorum_state: "DEGRADED"`. (b) The list of 23 `korechain_id` values with their SLO breach timestamps. (c) The HSM recovery log. (d) The post-incident action item for the contingency plan update.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that all 23 records were subsequently anchored after quorum was restored and that the contingency plan update has been commissioned."

---

### C-08 — EvidenceRecoveryKit Verification Failure

**Case reference:** `CASE-EA-E-C08`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-108`  
**Module:** KoreChain

**Timeline.**  
During a scheduled quarterly forensic drill, the engineer executes the `EvidenceRecoveryKit` procedure for a Bitcoin anchor. The drill requires reconstruction of the complete evidence package from raw Bitcoin chain data only. Step 3 of the runbook (LICK signature verification) fails: the signature in the `ExternalAnchorPayload` cannot be verified because the LICK public certificate stored in the runbook is 14 months old and has been rotated since. The drill is marked as failed.

**Doctrinal conflict.**  
The `EvidenceRecoveryKit` runbook was not updated after the last `AnchorWallet` key rotation 11 months ago. The sovereign doctrine requires that the runbook be updated within 5 business days of a key rotation. The 11-month gap is a Bond of Honour violation by the engineer responsible for the runbook at the time of the rotation.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict.

   **Model answer.** Pillar 5 (chain-specific forensics and evidence retrieval) and pillar 7 (evidence must survive Board, regulator, and sovereign-auditor scrutiny) are both violated. The `EvidenceRecoveryKit` is the canonical forensic tool; if it cannot verify LICK signatures, it cannot produce a complete sovereign evidence package. The drill failure demonstrates that for any anchor signed before the current key rotation, the `EvidenceRecoveryKit` would fail under adversarial conditions. This is a dormant sovereign evidence gap.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer opens a `CASE_ELEVATED` Sentinel case for a failed forensic drill and a Bond obligation gap. The runbook is immediately updated with the current LICK certificate and the historical certificate retained as a reference. The Lead Engineer is notified of the Bond gap. The engineer who was responsible for the runbook at the time of the rotation is identified for Bond record.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** EU MiCAR: evidence must be reconstructable from raw chain data without access to the KoreChain service. If the `EvidenceRecoveryKit` fails during a live forensic audit, MiCAR compliance is compromised.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The forensic drill report showing the failure at Step 3. (b) The outdated LICK certificate from the runbook. (c) The current LICK certificate. (d) The updated `EvidenceRecoveryKit` runbook. (e) The Sentinel case record.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that the `EvidenceRecoveryKit` has been corrected and re-tested, and that the forensic drill has been re-executed successfully."

---

### C-09 — Circuit Breaker Stuck in OPEN State

**Case reference:** `CASE-EA-E-C09`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-109`  
**Module:** Bitcoin adapter

**Timeline.**  
At 10:00:00 the Bitcoin adapter's circuit breaker opens due to five consecutive `HTTP 503` responses from the Bitcoin node. The breaker transitions to OPEN with a configured cooldown of 5 minutes. At 10:05:00 the breaker should transition to HALF_OPEN and send a probe request. However, the probe request itself returns `HTTP 503`. The breaker returns to OPEN. This cycle repeats four times. By 10:25:00 the Bitcoin node has recovered, but the breaker remains in OPEN because no probe request has succeeded. The on-call engineer discovers the breaker is OPEN at 10:30:00 during a routine check.

**Doctrinal conflict.**  
The circuit breaker's HALF_OPEN probe is targeting the same unhealthy endpoint that caused the original failure. The breaker configuration does not include a fallback endpoint list. As a result, the breaker will remain OPEN indefinitely even after the underlying node recovers, unless the probe reaches a healthy endpoint. This is a design defect: the circuit breaker must be able to discover node recovery.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict and the engineering defect.

   **Model answer.** Pillar 6 (recovery under external network stress) is violated. The circuit breaker is the primary mechanism for recovery under network stress, but its design prevents self-recovery after the node returns. The engineering defect is that the probe request targets only the same failed endpoint rather than cycling through the available Bitcoin node pool. The SLO for all anchor submissions during the 10:00–10:30 window is breached.

2. **(3 marks)** Describe the immediate action and the corrective action.

   **Model answer.** Immediate: the engineer manually resets the circuit breaker to CLOSED by executing `POST /v1/external-anchors/bitcoin-adapter/circuit-breaker/reset`. Corrective: the circuit breaker configuration is updated to cycle through the node pool on probe; the design defect is logged as a code change request. The probe must cycle through all available nodes before concluding that the network is unavailable.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** US FinCEN 31 CFR 1010: all anchor records must be filed with complete and accurate evidence within the retention window. An extended circuit-breaker OPEN state delays anchor submission beyond the SLO, creating potential evidence gaps that must be documented in the compliance register.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The circuit breaker state log from 10:00:00 to 10:30:00. (b) The list of anchor submissions that were rejected during the OPEN window. (c) The manual reset log. (d) The code change request for the probe endpoint cycling fix.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that the circuit breaker has been reset, all queued submissions have been processed, and the design defect has been logged."

---

### C-10 — Cross-Chain Evidence Correlation Failure

**Case reference:** `CASE-EA-E-C10`  
**Corridor:** `corridor:sandbox:external-anchors-e`  
**Persona:** `persona:kn:sandbox:external-anchors:e:candidate-110`  
**Module:** KoreChain (cross-chain correlation)

**Timeline.**  
The sovereign auditor requests a complete evidence package for settlement record `korechain_id=ff00ee11`. The record was anchored on both Bitcoin and Ethereum on the same day. The `ForensicLedger` shows two entries: one `bitcoin_adapter_id=btc-001` and one `ethereum_adapter_id=eth-001`. The engineer queries both adapters. The Bitcoin record shows `state_code=3` (CONFIRMED). The Ethereum record shows `state_code=2` (ANCHORED) with `anchor_pending=true`, indicating the Ethereum confirmation has not yet reached `ConfirmationDepth`. The auditor is waiting for the complete package.

**Doctrinal conflict.**  
The cross-chain evidence package is incomplete: the Ethereum anchor is not yet confirmed to `ConfirmationDepth`. The corridor's `ChainSelectionMatrix` does not specify a maximum wait time for the auditor response when one chain's anchor is pending. The auditor may interpret the pending state as an evidence gap.

**Questions.**

1. **(4 marks)** Identify the sovereign conflict.

   **Model answer.** Pillar 7 (evidence must survive Board, regulator, and sovereign-auditor scrutiny) is the primary concern. The incomplete cross-chain evidence package cannot be submitted to the auditor. The secondary conflict is pillar 5 (forensics): the `ForensicLedger` correctly records both anchors, but the `ExternalChainObserver` for Ethereum has not yet co-signed the confirmation event.

2. **(3 marks)** Describe the escalation path.

   **Model answer.** The engineer informs the auditor of the Ethereum `ConfirmationDepth` status and provides the estimated time to confirmation (calculated from the current block height and the configured depth). The engineer queries the Ethereum adapter at regular intervals (every 30 seconds) until confirmation is achieved. The complete package is submitted to the auditor as soon as `state_code=3` is confirmed.

3. **(3 marks)** Cite the regulatory anchor.

   **Model answer.** EU MiCAR: the evidence package must be complete. A partial package must not be presented as complete. The engineer must communicate the pending status to the auditor with a precise timeline rather than submitting an incomplete package.

4. **(3 marks)** List the evidence artefacts.

   **Model answer.** (a) The `ForensicLedger` extract for `korechain_id=ff00ee11`. (b) The Bitcoin record with `state_code=3`. (c) The Ethereum record with current `confirmation_count` and `confirmation_depth_req`. (d) The Ethereum confirmation receipt once `state_code=3` is achieved.

5. **(2 marks)** Write the Bond statement.

   **Model answer.** "This case is submitted under Bond of Honour. I certify that the Ethereum anchor has subsequently been confirmed and that the complete cross-chain evidence package has been delivered to the auditor."

---

## Self-Study Cases (C-11 through C-20)

*These cases are provided for independent preparation. Model answers are not supplied. Candidates are expected to apply the active case rubric to produce their own answers. The rubric for each case is identical to the active case rubric (15 marks).*

---

### C-11 — Ethereum Gas Price Spike During Anchor Cycle

The Ethereum network experiences a sudden gas price spike during the 15:00:00 anchor cycle, raising the base fee from 20 gwei to 120 gwei in under 3 minutes. The `FeeMarketOracle` is polled every 30 seconds but its multiplier is configured at 1.2×. The anchor transactions submitted at the start of the cycle at 1.2× the 20 gwei base fee (24 gwei max) are now well below the network floor. Identify the sovereign conflict, the corrective action, and the regulatory anchors relevant to emergency fee-bumping procedures under UK FCA and EU MiCAR.

---

### C-12 — ConfirmationDepth Set Below Network Minimum

A junior engineer submits a configuration change reducing the Bitcoin `ConfirmationDepth` from 6 to 1 to accelerate evidence delivery during a business urgency. The change is approved without Lead Engineer sign-off. Apply the change-governance doctrine, identify the Bond of Honour obligation of the Lead Engineer, and describe the chain of events if the change is caught during the next anchor cycle versus if it is caught 6 months later by the sovereign auditor.

---

### C-13 — TronAnchorTx Submitted with Wrong Corridor Reference

A TRON anchor transaction is submitted with `corridor_ref: "corridor:sandbox:external-anchors-e"` but the `persona_ref` belongs to `corridor:prod:external-anchors`. The gateway accepts the submission because the schema validation passes. The `ForensicLedger` records the mismatch. Identify the FATF Rec 15 exposure, the evidence integrity issue, and the procedure for correcting the `corridor_ref` mismatch retroactively.

---

### C-14 — AnchorWallet Key Compromise (Suspected)

During an internal security review, a key-holder reports that their LICK private key material may have been exposed due to an unencrypted backup. The exposure has not been confirmed. Describe the immediate actions under the Bond of Honour obligation (irrespective of whether the compromise is confirmed), the quorum protocol during investigation, and the MiCAR obligation for key compromise disclosure.

---

### C-15 — ExternalChainObserver Missing Co-Signature

The `ExternalChainObserver` for Bitcoin has been offline for 18 hours due to an infrastructure failure. During this period, 12 anchor transactions have been confirmed on the Bitcoin chain, but none has received an observer co-signature. The confirmation records carry `state_code=3` because the connector's own polling confirmed the depth. Apply pillar-2 doctrine to assess whether the records are sovereign-compliant without the observer co-signature, and describe the remediation procedure.

---

### C-16 — Batch Compaction Produces Duplicate LeafHash

During an `AnchorCompactor` run, two records in the compaction batch share the same `leaf_hash`. The `MerkleRoot` is computed from the batch including the duplicate. The duplicate arose because the deduplication store was not consulted during the compaction batch assembly. Identify the data integrity failure, the pillar violated, and the recompaction procedure that must be executed under sovereign oversight.

---

### C-17 — ForensicLedger Entry Missing for Confirmed Anchor

A sovereign auditor queries the `ForensicLedger` for all events related to `korechain_id=ab12cd34`. The anchor is confirmed (`state_code=3`) on Bitcoin, but no `ForensicLedger` entry exists for the confirmation event. The `ForensicLedger` should have recorded the confirmation when `state_code` transitioned from 2 to 3. Identify the monitoring gap, the regulatory consequence, and the procedure for back-filling the missing entry.

---

### C-18 — ChainSelectionMatrix Not Updated After New Regulatory Guidance

MAS PS-N02 issues updated guidance requiring a minimum `ReorgWindow` of 25 for TRON-based DLT anchors. The corridor's `ChainSelectionMatrix` was last reviewed 18 months ago and still specifies `reorg_window_depth: 18`. The Lead Engineer is unaware of the updated guidance. Describe the sovereign obligation for monitoring regulatory anchor updates, the escalation path, and the timeline for updating the `ChainSelectionMatrix`.

---

### C-19 — SovereignBudgetBook Not Reconciled After Quarter-End

The `SovereignBudgetBook` for the Ethereum adapter has not been reconciled at quarter-end as required by the corridor's operating procedures. The reconciliation reveals that the anchor fee spend for Q3 exceeded the approved sovereign budget by 22%. The excess was caused by a misconfigured `FeeMarketOracle` multiplier during a gas spike event in August. Identify the pillar-3 violation, the Bond obligation of the engineer responsible for the quarterly reconciliation, and the governance process for approving an emergency budget adjustment retroactively.

---

### C-20 — Persona Reference Not Found in Entitlement Registry

An anchor batch submission includes seven records where `persona_ref` points to a persona that has been revoked from the entitlement registry (credential expired 3 days ago). The gateway's FATF Rec 15 check should have blocked these submissions. Identify why the submissions were not blocked, the data integrity consequence, and the procedure for revoking or quarantining the seven records pending re-submission under a valid persona.

---

## Appendix A — Case Rubric Summary

| Mark component | Definition | Maximum marks |
|---|---|---|
| Sovereign conflict identification | Correctly names the pillar violated and the specific operational failure | 4 |
| Escalation path | Describes the correct Sentinel case type and immediate corrective actions | 3 |
| Regulatory anchor | Names at least one applicable regulatory regime and states the specific obligation | 3 |
| Evidence artefacts | Lists the minimum required artefacts in the correct format | 3 |
| Bond of Honour statement | Provides a sincere and correctly structured Bond statement | 2 |
| **Total** | | **15** |

---

## Appendix B — Doctrine Reference Summary

All cases are assessed against the following doctrine constants:

| Doctrine element | Value |
|---|---|
| Anchor cadence | Every 15 minutes |
| Write SLO | 90 seconds |
| Batch compaction SLO | 300 seconds |
| Data retention | 7 years |
| LICK floor | HMAC-SHA256 |
| LICK ceiling | RSA-4096 (HSM-backed) |
| AnchorWallet quorum | 2-of-3 (Bitcoin); multi-sig (Ethereum/TRON) |
| ConfirmationDepth (Bitcoin) | 6 |
| ConfirmationDepth (Ethereum) | 12 |
| ReorgWindow (TRON) | 18 (sovereign-configured) |
| State codes | 0 REJECTED, 1 ACCEPTED, 2 ANCHORED, 3 CONFIRMED, 4 COMPACTED, 9 DISPUTED |
| Sentinel case types | CASE_OPEN (violation detected); CASE_ELEVATED (unresolved beyond threshold) |

---

*All case responses are submitted under the Bond of Honour. Fabrication, omission of known material facts, or misrepresentation constitutes a Bond violation and will be referred to Bond Court.*
