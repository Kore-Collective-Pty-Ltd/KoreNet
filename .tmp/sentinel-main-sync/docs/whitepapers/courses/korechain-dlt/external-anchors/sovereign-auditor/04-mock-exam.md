# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component
of the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). It carries
the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three
hours, closed-book. Candidates sit the mock under invigilated conditions in the final fortnight
of the programme; the mark contributes to formative feedback only and does not count towards the
credential result.

The examination tests the candidate's capacity to apply sovereign audit methodology to cross-chain
anchor evidence, to form and communicate regulatory-grounded audit opinions, and to respond with
precision to scenario-based problems drawn from production-faithful situations.

---

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

---

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book. No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision throughout.
- Candidate identifies themselves with KoreID persona certificate before the examination commences.
- Handwritten or typed answers on Academy-issued materials only; no personal devices or media.
- The sitting is conducted under Bond of Honour; any infraction is escalated immediately.
- No communication between candidates is permitted from the time of entry to the room until
  all materials are collected.

### 3.2 Mark allocation

| Section | Focus | Marks |
|---|---|---:|
| A — Short-answer | Audit concepts and vocabulary | 60 |
| B — Scenario | Applied audit methodology | 70 |
| C — Artefact inspection | Evidence review and finding formation | 30 |
| D — Doctrinal essay | Synthesis and certification methodology | 40 |
| **Total** | | **200** |

### 3.3 Thresholds

- Pass: 150 of 200 (75%).
- Distinction: 180 of 200 (90%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate score — a candidate who fails
  the Section B gate does not pass the examination even if the aggregate mark meets the 150
  threshold.
- Section D gate: 20 of 40 (50%) minimum regardless of aggregate score.

### 3.4 Time guidance

| Section | Marks | Suggested time |
|---|---:|---:|
| A | 60 | 50 minutes |
| B | 70 | 70 minutes |
| C | 30 | 25 minutes |
| D | 40 | 35 minutes |

Candidates may allocate time differently but are advised to pace to these suggestions. The
invigilator announces time at 30-minute intervals; no additional time extension is permitted.

---

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences. Model answers cite subsystems,
exact enum values, or named regulatory anchors. A correct answer that omits the required
subsystem citation receives 2 marks at most.

---

### A.01 — Define `ExternalAnchorPayload` and explain its audit significance.

*Model answer (3 marks).* `ExternalAnchorPayload` is the chain-specific payload that embeds a
KoreChain root hash into an external public-chain transaction (Bitcoin, Ethereum, or TRON). It is
the primary evidence artefact that connects a KoreChain settlement event to a specific on-chain
record. Its audit significance is that without a valid `ExternalAnchorPayload` the auditor cannot
certify the existence of a sovereign anchor on the external chain — making it impossible to satisfy
pillar seven. The candidate must name the subsystem (`KoreChain`) and state the consequence of
its absence.

---

### A.02 — What sovereign action results when `ConfirmationDepth` is not reached before the SLO expires on the Bitcoin adapter?

*Model answer (3 marks).* When `ConfirmationDepth` is not reached before the anchor SLO window
expires (300 seconds for confirmation), the anchor record is written with `anchor_pending=true`
and the compaction service flags the record for re-anchoring resolution. The Sovereign Auditor
must treat the unresolved record as a potential SLO breach, classify it per the handbook severity
matrix, and determine whether a regulatory notification obligation has been triggered under EU
MiCAR or FATF Rec 15 depending on the corridor's domicile context.

---

### A.03 — Which regulatory anchor governs `FeeMarketOracle` operations and what evidence must be retained?

*Model answer (3 marks).* `FeeMarketOracle` operations in the Ethereum adapter are primarily
governed by the UK FCA Cryptoasset Financial Promotions Regime, which requires that the cost
basis and execution rationale for anchor transactions are documented. The evidence that must be
retained includes: the fee bid produced by the oracle for each anchor event, the confirmation
that the submitted transaction was accepted at the stated fee, and the final on-chain fee paid.
Retention is for a minimum of seven years under sovereign doctrine. The candidate must name the
UK FCA instrument in full, not merely abbreviate it.

---

### A.04 — What doctrinal pillar does `ReorgWindow` satisfy and what is the auditor's obligation when a violation is detected?

*Model answer (3 marks).* `ReorgWindow` satisfies pillar four — 'Re-org tolerance and confirmation
depth discipline.' — by defining the maximum depth at which a chain reorganisation can propagate
before the Kore Nation treats the anchor as unconfirmed. When a `ReorgWindow` violation is
detected by the auditor, the obligation is to: (a) identify all anchor records affected by the
reorg event, (b) verify whether the reorg depth exceeded the configured `ReorgWindow` value,
(c) assess whether a `SovereignIntervention` trigger was raised automatically, and (d) produce
a finding recommending escalation if the trigger was not raised.

---

### A.05 — Describe the evidence artefact produced by a successful `BitcoinOpReturn` operation.

*Model answer (3 marks).* A successful `BitcoinOpReturn` operation produces a signed anchor
record with: (a) `bitcoinopreturn_id` (UUIDv4), (b) `corridor_ref`, (c) `state_code=1`
(ACCEPTED), (d) `anchor_tx_id` populated with the Bitcoin transaction identifier,
(e) `op_return_payload` containing the exact 32-byte KoreChain root hash, (f) `confirmation_depth`
at the time of sovereign-final status, and (g) `recorded_at` timestamp. The record must be
retained for seven years. The auditor verifies that the `op_return_payload` field matches the
expected root hash from the corresponding KoreChain event.

---

### A.06 — What governance breach does `EthereumAnchorContract` guard against and how does the auditor verify compliance?

*Model answer (3 marks).* `EthereumAnchorContract` guards against unauthorised modification of
the on-chain root commitment record by requiring a multi-signature governance scheme for all
writes to the contract. The auditor verifies compliance by: (a) retrieving the contract governance
log from the `ExternalChainObserver` records, (b) confirming that every root-commitment write
carries signatures from the required number of governance keyholders, (c) confirming that no
emergency bypass was used without a documented `SovereignIntervention` authorisation, and (d)
verifying that the governance log has not been altered since the original write event.

---

### A.07 — What co-signature requirement applies to `TronAnchorTx` and why does it matter for the audit?

*Model answer (3 marks).* `TronAnchorTx` records must carry at least one `ExternalChainObserver`
co-signature meeting the LICK floor of HMAC-SHA256. For records in settlement-finalisation state
or above, the co-signature must meet the RSA-4096 ceiling. The co-signature requirement matters
for the audit because it provides independent external corroboration that the TRON anchor
transaction was observed on-chain by a party other than the Kore Nation's own anchor service.
Without the co-signature the auditor cannot certify the record as Board-ready under pillar seven.

---

### A.08 — What is threshold custody in the context of `AnchorWallet` and why does it matter for the sovereign audit?

*Model answer (3 marks).* Threshold custody means that the `AnchorWallet` is governed by a
multi-party key scheme in which no single party holds sufficient key material to authorise an
anchor transaction independently; a defined quorum of keyholders must co-sign each operation. It
matters for the sovereign audit because the auditor must verify that: (a) the threshold was met
for every anchor transaction in the audit window, (b) no single-keyholder bypass occurred, and
(c) the custody arrangement is documented in the `CrossChainBridgePosture` document. A
single-keyholder bypass without authorisation is an audit finding of at least `reportable breach`
severity.

---

### A.09 — What does the `EvidenceRecoveryKit` reconstruct and when does the auditor invoke it?

*Model answer (3 marks).* The `EvidenceRecoveryKit` reconstructs anchor evidence from raw
external-chain data when the primary evidence records in the `ForensicLedger` are unavailable,
corrupt, or disputed. The auditor invokes it when: (a) the `ForensicLedger` query for a specific
root hash returns no result but on-chain data for the expected anchor transaction is available,
(b) the chain-of-custody trace produces a broken link at the `confirmation` step, or (c) a Board
or regulator has challenged the authenticity of a specific anchor record. The kit produces a
reconstructed record with a `recovery_method=raw_chain_reconstruction` tag; the auditor must
note in any finding that the record was reconstructed rather than primary evidence.

---

### A.10 — Why does `AnchorRateLimit` matter for Board reporting and what does the auditor check?

*Model answer (3 marks).* `AnchorRateLimit` governs the maximum rate at which anchor transactions
can be submitted to each external chain under the sovereign budget envelope, constraining spend
and protecting the `SovereignBudgetBook` from depletion. For Board reporting the auditor checks:
(a) whether any anchor events were dropped or deferred because the rate limit was reached,
(b) whether deferred events created SLO breaches, and (c) whether the rate-limit configuration
is documented in the `CrossChainBridgePosture` and consistent with the approved budget. A
rate-limit breach that caused a material SLO breach is a separate finding from the rate-limit
configuration deficiency itself.

---

### A.11 — Describe the role of `ExternalChainObserver` in co-signature validation.

*Model answer (3 marks).* `ExternalChainObserver` is an independent external observer service
that monitors each supported public chain and co-signs confirmation records for anchor
transactions it observes. In co-signature validation the auditor uses the observer's signed
records to corroborate the Kore Nation's own anchor service records, confirming that the
anchor transaction was visible on the external chain at the stated confirmation depth and
timestamp. The auditor verifies that the observer's LICK key is current, that the co-signature
algorithm meets the LICK floor (HMAC-SHA256), and that the observer's co-signature timestamp
is within the acceptable skew of the anchor confirmation timestamp.

---

### A.12 — What does `ForensicLedger` index and how does the auditor use it?

*Model answer (3 marks).* `ForensicLedger` indexes all external anchor transactions per KoreChain
root hash, providing a navigable record that maps each root to its corresponding on-chain
transaction identifiers across Bitcoin, Ethereum, and TRON. The auditor uses it as the primary
starting point for any chain-of-custody trace: the `forensic-ledger query --root-hash <HASH>`
command returns all anchor transactions associated with the root, enabling the auditor to verify
completeness (were all configured chains anchored?), correctness (did the `op_return_payload`
or contract commitment match the root?), and timeliness (were all anchors confirmed within the
SLO window?).

---

### A.13 — What governs chain selection in `ChainSelectionMatrix` and why is it an audit surface?

*Model answer (3 marks).* `ChainSelectionMatrix` is the governance document that maps each asset
class or transaction category to the external chain(s) on which it must be anchored, ensuring
that anchoring decisions are policy-driven rather than ad hoc. It is an audit surface because
the auditor must verify that: (a) every anchor transaction in the review window was submitted to
the correct chain(s) per the matrix, (b) no anchor was submitted to a chain not listed in the
matrix for the relevant asset class, and (c) the matrix itself is current and has not been
altered without Board authorisation. A deviation from the matrix is an audit finding regardless
of whether the anchor transaction was otherwise technically valid.

---

### A.14 — What does `SovereignBudgetBook` track and what does the auditor review in it?

*Model answer (3 marks).* `SovereignBudgetBook` tracks the expenditure of the sovereign budget
allocated to anchor transactions, recording the fee paid for each anchor event against the budget
envelope approved by the Board. The auditor reviews it to verify: (a) that total expenditure in
the review window is within the approved budget, (b) that the fee recorded for each anchor event
is consistent with the `FeeMarketOracle` output at the time of submission, (c) that no
unauthorised expenditure occurred (i.e. no anchor fee was paid for a transaction not in the
`ExternalAnchorPayload` records), and (d) that the budget book itself is LICK-signed and
unaltered.

---

### A.15 — What is the audit significance of `CrossChainBridgePosture` and what happens when it expires?

*Model answer (3 marks).* `CrossChainBridgePosture` is the governance document describing the
current relationship between the Kore Nation anchor service and each external chain, including
the approved adapter versions, governance keyholders, observer roster, and regulatory mappings.
When it expires, the attestation coverage it provides lapses — creating a gap period during which
the auditor cannot certify that the stated governance arrangements were in place. The auditor
must identify the exact duration of the gap, assess each regulatory anchor against the gap period
(anchors requiring continuous attestation will show a `partial` or `unmet` result), and recommend
immediate renewal as a corrective action in the finding.

---

### A.16 — What conditions trigger a `SovereignIntervention` in the external anchors context?

*Model answer (3 marks).* A `SovereignIntervention` in the external anchors context is triggered
by any of: (a) a `ConfirmationDepth` breach on any chain where the reorg depth exceeded the
configured `ReorgWindow`, (b) a `slo_critical_breach` where the anchor submission latency
exceeded 360 seconds or confirmation latency exceeded 900 seconds, (c) an `anchor_gap_prolonged`
event where no anchor records are present for more than six consecutive 15-minute cadence slots
on any chain, (d) a `lick_floor_failure_cluster` where more than 5% of co-signatures in any
24-hour window fall below the HMAC-SHA256 floor. The auditor must verify that the trigger was
raised for each qualifying event and investigate any qualifying event where no trigger was raised.

---

### A.17 — What is the distinction between the LICK floor and ceiling in the external anchors audit context?

*Model answer (3 marks).* The LICK floor (HMAC-SHA256) is the minimum co-signature algorithm
required for all `ExternalChainObserver` co-signatures on all anchor records regardless of state;
a record whose co-signature falls below the floor is a definitive LICK breach and must be rated
as a `critical` finding. The LICK ceiling (RSA-4096) is required specifically for records that
have reached settlement-finalisation state or above, where the sovereign evidence standard is
higher. Failure to meet the ceiling on a settlement-finalisation record is rated as a `major`
finding. The auditor must apply the floor and ceiling checks independently to every co-signature
in the audit window and report the counts separately.

---

### A.18 — Which records must be retained for seven years under sovereign doctrine in this track?

*Model answer (3 marks).* The seven-year retention requirement under sovereign doctrine applies
to: all `ExternalAnchorPayload` records (including those with `anchor_pending=true` at any
point), all `ForensicLedger` entries, all `ExternalChainObserver` co-signature records, all
`SovereignBudgetBook` expenditure records, all `AuditBundle` and Board finding artefacts produced
by the Sovereign Auditor, and all `SovereignInterventionLog` records. The retention clock starts
from the `created_at` timestamp of the original record, not from the date of the audit. The
auditor verifies retention compliance by checking the `retention_policy` field on each record
class against the seven-year standard.

---

### A.19 — What must be present in a complete `AuditBundle` for it to be Board-ready under the handbook completeness criteria?

*Model answer (3 marks).* A Board-ready `AuditBundle` must contain: (a) the `ExternalAnchorPayload`
record(s) covered by the bundle, (b) the corresponding `ForensicLedger` entries for each anchor
transaction, (c) the `ExternalChainObserver` co-signature records meeting LICK floor minimum,
(d) the chain-of-custody trace output confirming an intact chain or explicitly documenting any
break with a risk quantification, (e) a signed audit finding or qualified opinion with the
auditor's LICK signature, (f) a regulatory compliance map citing all applicable anchors, and
(g) a retention-policy confirmation showing the seven-year retention scope has been applied. A
bundle missing any of these seven elements is incomplete and cannot receive a Board-ready
certification.

---

### A.20 — Summarise the five regulatory anchors applicable to this track and their primary evidence obligations.

*Model answer (3 marks).* The five regulatory anchors are: (1) FATF Recommendation 15 (New
Technologies) — requires risk-based controls and evidence that new-technology DLT operations are
monitored; (2) EU Markets in Crypto-Assets Regulation (MiCAR) — requires evidence completeness
for anchor transactions touching EU-domiciled assets; (3) UK FCA Cryptoasset Financial Promotions
Regime — requires documentation of fee-market execution and promotion-related disclosures for UK
participants; (4) MAS PS-N02 (Singapore) Digital Payment Token guidelines — requires operational
safeguards and audit-trail documentation for Singapore-domiciled participants; (5) US FinCEN 31
CFR 1010 — requires recordkeeping and reporting for US-domiciled participants in MSB-regulated
transactions. The candidate must name all five correctly to receive full marks.

---

## 5. Section B — Scenario Questions (70 marks)

Three scenarios; marks as noted. Answers must demonstrate applied audit methodology, cite specific
subsystems and regulatory anchors, and produce named artefact outputs. Generic answers that do
not cite specific evidence or regulatory instruments receive half marks at most.

---

### B.01 — External Chain Attestation Gap (24 marks)

**Scenario.** The Sovereign Auditor is reviewing the Bitcoin anchor operations for a 72-hour
window. At the conclusion of the pre-flight review the auditor discovers that for a continuous
6-hour period (18:00–00:00 UTC on day 2), there are no `ExternalAnchorPayload` records on the
Bitcoin adapter. The `ForensicLedger` index for that period is empty for Bitcoin. The
`ExternalChainObserver` records also show no co-signatures for that period. The Ethereum and
TRON chains have complete records for the same period.

**Part B.01.a — Audit response methodology (12 marks).**

Describe, step by step, the audit response methodology the Sovereign Auditor applies from the
point of discovery. Name each tool command, each evidence artefact produced, and the decision
criteria applied at each step. Your answer must address: (i) the immediate containment and
evidence-preservation steps, (ii) the root-cause investigation procedure, (iii) the SLO compliance
impact assessment, and (iv) the escalation decision criteria.

*Model answer — key elements required for full marks.*

Step 1 — Evidence preservation. Immediately retrieve and archive the `ExternalAnchorPayload`
records for the 48-hour surrounding context (24h before and 24h after the gap) using
`korecli audit gap-case retrieve --gap-case-id <ID>`. This preserves the pre-gap and post-gap
population so that any subsequent modification attempt is detectable. Saved as
`B01-gap-context.json`.

Step 2 — Gap quantification. Run `korecli audit registry completeness-check --window 6h` for the
gap window to confirm the exact record count (expected: 24 records at 15-minute cadence;
actual: 0). Saved as `B01-completeness.json`.

Step 3 — Root-cause investigation. Run `korecli audit connector-log query --chain bitcoin` for
the gap window. Review the `ExternalChainObserver` health log for the same period. Run
`korecli audit connector-log root-cause` to obtain the automated hypothesis. Corroborate with
the `SovereignBudgetBook` to determine whether fee submissions were attempted during the gap.

Step 4 — SLO impact. Classify the gap as a `slo_critical_breach` (gap duration 6 hours far
exceeds the 300-second confirmation SLO and the 360-second critical threshold). Run
`korecli audit slo classify-breaches` to confirm.

Step 5 — Escalation decision. A 6-hour gap on a single chain, absent evidence of attempted but
failed submissions, meets the `anchor_gap_prolonged` trigger condition for
`SovereignIntervention`. Verify whether a `SovereignIntervention` event was auto-raised; if not,
raise one manually via `korecli audit sovereign-intervention raise --trigger anchor_gap_prolonged`.

**Part B.01.b — Board finding (12 marks).**

Produce the structure of a formal Board finding for this event. Your answer must include: case
reference format, exact gap window with UTC timestamps, regulatory anchors triggered (name each
in full), the audit conclusion tier, the recommended corrective action with a responsible party
and timeline, and the LICK signature requirement for this class of finding.

*Model answer — key elements required for full marks.*

Case reference: `BF-EA-<YYYY-MM-DD>-BTC-GAP-001`. Gap window: 18:00:00 UTC to 00:00:00 UTC
(6 hours, 0 records). Regulatory anchors triggered: (1) FATF Recommendation 15 (New Technologies)
— risk-based monitoring of DLT operations must be continuous; (2) EU Markets in Crypto-Assets
Regulation — evidence completeness for EU-domiciled transactions is unmet for the gap window.
Audit conclusion: `reportable breach` (6-hour complete absence on a single chain, with Ethereum
and TRON intact, suggesting a connector or fee-market failure rather than a systemic event).
Corrective action: the connector team must identify and remediate the Bitcoin adapter connector
failure; the `CrossChainBridgePosture` must be reviewed to confirm the connector health-check
regime is adequate; the corrective action must be completed and verified within 48 hours of this
finding. Responsible party: named Bitcoin adapter operations lead. LICK signature requirement:
RSA-4096 ceiling, because this is a `reportable breach` finding submitted to the Board.

---

### B.02 — Cross-Chain Evidence Chain-of-Custody Deficiency (24 marks)

**Scenario.** During a routine 30-day audit, the Sovereign Auditor traces the chain-of-custody
for a KoreChain root hash anchored to all three external chains. The Bitcoin and TRON custody
chains are intact. For Ethereum, the `chain-of-custody verify-links` command returns
`chain_intact=false` with `first_break=confirmation` — meaning the link between `mempool_acceptance`
and `confirmation` is absent. The `EthereumAnchorContract` governance log shows the transaction
was submitted and accepted into the mempool, but there is no confirmation record and no
`ExternalChainObserver` co-signature for that specific transaction.

**Part B.02.a — Regulatory impact assessment (12 marks).**

Assess the regulatory impact of the broken Ethereum chain-of-custody. Your answer must: (i) state
which of the five regulatory anchors is directly engaged, (ii) describe the specific obligation
that is unmet for each engaged anchor, (iii) differentiate the impact on EU-domiciled versus
non-EU-domiciled counterparties, and (iv) state whether the deficiency requires immediate
regulatory notification.

*Model answer — key elements required for full marks.*

Anchors directly engaged: (1) EU Markets in Crypto-Assets Regulation (MiCAR) — the broken
Ethereum custody chain means the Kore Nation cannot demonstrate complete evidence of the anchor
event for any EU-domiciled counterparty in the affected transaction batch; (2) FATF Recommendation
15 (New Technologies) — the absence of a confirmation record means the risk-based monitoring
documentation is incomplete for this root hash. For EU-domiciled counterparties the MiCAR
obligation is specifically to maintain a complete and auditable record of crypto-asset transactions;
the broken chain-of-custody directly violates this for any EU participant. For non-EU-domiciled
counterparties the FATF obligation still applies but with different notification timelines. The
deficiency does not immediately require regulatory notification if it is resolved within the
compaction SLO; however, if the `EvidenceRecoveryKit` cannot reconstruct the confirmation record,
the deficiency must be notified to the relevant regulatory body within the handbook's notification
window (typically 72 hours for a `reportable breach`).

**Part B.02.b — Audit opinion formation (12 marks).**

Describe how the Sovereign Auditor forms the audit opinion for the Ethereum chain-of-custody
deficiency. Your answer must address: (i) the evidence-gathering steps taken before forming an
opinion, (ii) the opinion type selected and the justification for that selection, (iii) the
qualification text that must appear in the opinion, and (iv) the conditions under which the
auditor would upgrade the opinion from `qualified` to `adverse`.

*Model answer — key elements required for full marks.*

Evidence gathering before opinion formation: (1) Invoke the `EvidenceRecoveryKit` to attempt
reconstruction of the confirmation record from raw Ethereum chain data —
`korecli audit evidence-recovery invoke --chain ethereum --tx-hash <HASH>`. (2) Review the
`EthereumAnchorContract` event log for any record of the transaction being reverted. (3) Query
the `ExternalChainObserver` archive for any delayed co-signature that may not have been indexed.
(4) Review the `ForensicLedger` for any alternative transaction ID that might represent a
re-submitted anchor.

Opinion type: `qualified` — the Bitcoin and TRON custody chains are intact; only the Ethereum
chain is deficient. An `adverse` opinion is not warranted where the deficiency is chain-specific
and isolated. Opinion type would become `adverse` if: the recovery kit cannot reconstruct the
confirmation record, the deficiency affects more than one chain for the same root hash, or the
deficiency is found to be systematic across multiple root hashes in the window.

Qualification text: "The opinion is qualified with respect to the Ethereum anchor chain-of-custody
for root hash [X]. The confirmation record and `ExternalChainObserver` co-signature are absent
for this root hash on Ethereum. The `EvidenceRecoveryKit` [succeeded/did not succeed] in
reconstructing the confirmation record. This qualification is to be treated as a `reportable
breach` pending resolution."

---

### B.03 — External Anchor SLO Non-Compliance — Audit Opinion Formation (22 marks)

**Scenario.** The Sovereign Auditor is reviewing the SLO compliance report for a 14-day window.
The `slo board-report generate` output shows: Bitcoin 94.2% compliance (submission SLO breaches:
12 minor, 4 major, 1 critical); Ethereum 99.1% compliance (1 minor breach); TRON 87.6% compliance
(submission SLO breaches: 18 minor, 9 major, 4 critical; confirmation SLO breaches: 7 major,
2 critical). The `SovereignBudgetBook` shows that TRON fee expenditure was within budget.

**Part B.03.a — SLO analysis and classification (11 marks).**

Classify the SLO compliance findings for each chain. For each chain, identify: the aggregate
compliance status, the most severe breach type, the applicable regulatory anchor for the critical
breaches, and whether the critical breaches meet the `SovereignIntervention` trigger threshold.

*Model answer — key elements required for full marks.*

Bitcoin: aggregate status `partially_compliant`. Most severe breach type: `submission_late critical`
(1 instance). Applicable regulatory anchor: FATF Rec 15 (New Technologies) for the critical
breach, which represents a submission latency exceeding 360 seconds. `SovereignIntervention`
trigger: the 1 critical submission breach does not on its own meet the `slo_critical_breach`
trigger threshold in the handbook (which requires a confirmed delivery failure, not merely
a latency breach); however, the auditor must check whether the delayed submission caused a
downstream `anchor_gap_prolonged` event.

Ethereum: aggregate status `compliant`. The single minor breach (submission 90–180s) does not
require escalation; it is noted as a finding of no material consequence.

TRON: aggregate status `non_compliant`. Most severe breach type: `confirmation_late critical`
(2 instances of confirmation latency exceeding 900 seconds). Applicable regulatory anchors: EU
MiCAR (evidence completeness for EU-domiciled assets) and FATF Rec 15. `SovereignIntervention`
trigger: the 4 critical submission breaches and 2 critical confirmation breaches collectively
exceed the `slo_critical_breach` trigger threshold; the auditor must verify that a trigger was
raised and investigate the unresolved TRON SLO failures.

**Part B.03.b — Audit opinion type and formation (11 marks).**

State the audit opinion type the Sovereign Auditor issues for this 14-day window and justify the
selection. Your answer must: (i) select the opinion type, (ii) provide the qualification text for
the TRON findings, (iii) state the conditions under which the opinion would change, and (iv)
describe the recommended corrective actions with responsible parties and timelines.

*Model answer — key elements required for full marks.*

Opinion type: `qualified`. Ethereum is compliant and Bitcoin is partially compliant with no
systemic issue; the deficiency is concentrated in TRON, which does not affect the overall
infrastructure integrity for the other chains. An `adverse` opinion is not warranted because two
of three chains are performing adequately.

Qualification text for TRON: "The opinion is qualified with respect to TRON external anchor SLO
compliance for the 14-day window ending [date]. TRON submission SLO compliance was 87.6%, with
4 critical submission breaches and 2 critical confirmation breaches. The critical confirmation
breaches (confirmation latency exceeding 900 seconds) are classified as reportable under the EU
Markets in Crypto-Assets Regulation and FATF Recommendation 15 (New Technologies). A
SovereignIntervention trigger is recommended for each critical confirmation breach where an
auto-trigger was not generated."

Condition for adverse: if the TRON non-compliance is found to be systematic across multiple
review windows, or if root-cause investigation reveals a connector or wallet governance deficiency.

Recommended corrective actions: (1) TRON adapter operations lead to review and remediate the
confirmation latency source within 48 hours; (2) `SovereignBudgetBook` review to confirm TRON
fee bids were competitive during the breach windows; (3) `CrossChainBridgePosture` update to
include a TRON confirmation latency monitoring threshold; (4) re-assessment SLO check to be
submitted within 7 days confirming TRON compliance has been restored.

---

## 6. Section C — Artefact Inspections (30 marks)

Three artefact inspections; each carries 10 marks. Each inspection presents a JSON artefact
extract; candidates identify deficiencies, state the correct value or element, and cite the
handbook section or regulatory anchor governing the requirement. Answers of fewer than three
sentences per identified deficiency receive 1 mark per deficiency at most.

---

### C.01 — External Anchor Attestation Bundle Inspection (10 marks)

**Presented artefact (extract).**

```json
{
  "bundle_id": "3a7f2c91-0000-0000-0000-abcdef012345",
  "external_chain": "bitcoin",
  "anchor_tx_id": null,
  "korenet_root_hash": "f3a9b2...(truncated)",
  "co_signatures": [
    {
      "observer_id": "obs-001",
      "algorithm": "HMAC-SHA256",
      "signature": "abc123..."
    }
  ],
  "created_at": "2026-03-15T10:00:00Z",
  "retention_policy": "3y",
  "bundle_state": "PENDING_AUDIT"
}
```

**Identify all deficiencies in this artefact and state the correct value or requirement for each.**

*Model answer — deficiencies (each correctly identified deficiency with correct value = 2 marks;
correctly cited handbook reference or regulatory anchor = 1 additional mark per deficiency).*

Deficiency 1: `anchor_tx_id` is `null`. A bundle in `PENDING_AUDIT` state must have a confirmed
`anchor_tx_id` populated from the Bitcoin adapter. A null `anchor_tx_id` means the anchor
transaction has not been confirmed; the bundle should be in `anchor_pending` state, not
`PENDING_AUDIT`. Handbook §4.1.3 (AuditBundle completeness criteria).

Deficiency 2: `retention_policy` is `3y`. The sovereign doctrine requires a seven-year retention
policy for all `ExternalAnchorPayload` records. A `3y` policy is non-compliant. Handbook §7.3
(Retention doctrine).

Deficiency 3: Only one `ExternalChainObserver` co-signature is present. The AuditBundle
completeness criteria require at least two independent co-signatures for a Board-ready bundle.
A single co-signature does not provide the independent corroboration required by pillar seven.
Handbook §5.3 (AuditBundle completeness criteria).

---

### C.02 — Cross-Chain Evidence Envelope Inspection (10 marks)

**Presented artefact (extract).**

```json
{
  "envelope_id": "env-9c12f44a",
  "root_hash": "d8e2a1...(truncated)",
  "chains_anchored": ["bitcoin", "ethereum"],
  "chain_of_custody": {
    "bitcoin": { "chain_intact": true },
    "ethereum": { "chain_intact": false, "first_break": "confirmation" }
  },
  "lick_validation": "SHA-256",
  "regulatory_map": {
    "FATF_15": "met",
    "MICAR": "met",
    "FCA": "not_assessed",
    "MAS_PSN02": "not_assessed",
    "FINCEN": "not_assessed"
  },
  "certified_at": "2026-03-20T14:30:00Z",
  "auditor_signature": null
}
```

**Identify all deficiencies in this artefact and state the correct value or requirement for each.**

*Model answer — deficiencies.*

Deficiency 1: `auditor_signature` is `null`. No audit artefact may be submitted without the
Sovereign Auditor's LICK signature. An unsigned evidence envelope is not admissible as sovereign
evidence and cannot be treated as Board-ready. Handbook §5.3; Bond of Honour clause 4.

Deficiency 2: `lick_validation` is `SHA-256`. This is below the LICK floor; the correct floor
is `HMAC-SHA256`. A `SHA-256`-only validation does not satisfy the co-signature minimum standard.
All `ExternalChainObserver` co-signatures must be verified at HMAC-SHA256 floor minimum.
Handbook §6.3 (LICK co-signature model).

Deficiency 3: Three of five regulatory anchors are `not_assessed`. A sovereign evidence envelope
must carry a regulatory assessment against all five anchors — FATF Rec 15, EU MiCAR, UK FCA
Cryptoasset Financial Promotions Regime, MAS PS-N02, and US FinCEN 31 CFR 1010. Leaving three
anchors as `not_assessed` means the envelope is incomplete and cannot be used for regulatory
correspondence. Handbook §3.4 (Regulatory posture).

Deficiency 4: TRON is absent from `chains_anchored`. If the `ChainSelectionMatrix` requires
TRON anchoring for this asset class, the absence of TRON from the envelope means the anchoring
is incomplete. The auditor must verify the matrix and flag the omission if TRON is required.
Handbook §5.1 (ChainSelectionMatrix doctrine).

---

### C.03 — Connector SLO Compliance Log Inspection (10 marks)

**Presented artefact (extract).**

```json
{
  "slo_check_id": "slo-2026-03-15-btc",
  "chain": "bitcoin",
  "window_start": "2026-03-15T00:00:00Z",
  "window_end": "2026-03-15T23:59:59Z",
  "total_anchors": 96,
  "submission_breach_count": 3,
  "confirmation_breach_count": 0,
  "slo_compliance_pct": 96.9,
  "breaches": [
    {
      "breach_id": "b001",
      "breach_type": "submission_late",
      "latency_seconds": 95,
      "severity": "minor"
    },
    {
      "breach_id": "b002",
      "breach_type": "submission_late",
      "latency_seconds": 200,
      "severity": "minor"
    },
    {
      "breach_id": "b003",
      "breach_type": "submission_late",
      "latency_seconds": 400,
      "severity": "minor"
    }
  ],
  "regulatory_citation": null,
  "auditor_signature": "hmac-sha256:aabbcc..."
}
```

**Identify all deficiencies in this artefact and state the correct value or requirement for each.**

*Model answer — deficiencies.*

Deficiency 1: Breach `b003` is classified as `minor` but the latency is 400 seconds. Under the
handbook severity matrix a submission latency of 360–900 seconds is classified as `critical`, not
`minor`. The classification is incorrect and must be updated to `severity: critical`. A critical
breach triggers different corrective-action and escalation requirements. Handbook §8.4 (Severity
classification).

Deficiency 2: Breach `b002` is classified as `minor` but the latency is 200 seconds. Under the
handbook severity matrix a submission latency of 180–360 seconds is classified as `major`, not
`minor`. The classification must be updated to `severity: major`. Handbook §8.4.

Deficiency 3: `regulatory_citation` is `null`. A SLO compliance log submitted as a Board or
regulatory artefact must carry a regulatory citation identifying the instruments under which SLO
obligations arise. For Bitcoin submission SLO breaches, the applicable instruments are FATF
Recommendation 15 (New Technologies) and EU Markets in Crypto-Assets Regulation where
EU-domiciled counterparties are involved. Handbook §3.4; Handbook §7.2.

---

## 7. Section D — Doctrinal Essay (40 marks)

**Essay question.**

*"Describe the Sovereign Auditor's methodology for certifying the integrity of externally-sourced
anchor evidence under the applicable regulatory framework. Your answer must address: (i) the
evidence-gathering stages of the audit methodology, (ii) the role of the LICK co-signature model
in certifying external evidence, (iii) the regulatory instruments that govern external anchor
evidence and the specific obligations each instrument imposes on the auditor, (iv) the conditions
under which each of the four audit opinion types is appropriate, and (v) the auditor's obligations
when a SovereignIntervention event is active during the audit window."*

**Mark allocation for Section D.**

| Dimension | Marks |
|---|---:|
| Evidence-gathering stages (structured, complete, correctly ordered) | 10 |
| LICK co-signature model (floor, ceiling, application to external evidence) | 8 |
| Regulatory framework (all five instruments, specific obligations for each) | 10 |
| Opinion type selection (all four types, conditions for each correctly stated) | 8 |
| SovereignIntervention obligations (trigger, investigation, report, opinion impact) | 4 |
| **Total** | **40** |

**Model answer — key elements.**

A distinction-quality essay addresses all five components with precise vocabulary and doctrinal
citations. The evidence-gathering stages are presented in a defined sequence: (1) pre-flight
verification of corridor access and evidence population integrity; (2) completeness review of
`ExternalAnchorPayload` records against the cadence expectation (96 per day per chain); (3) LICK
co-signature batch verification across the full population; (4) chain-of-custody trace for a
representative sample and all flagged records; (5) SLO compliance check against the 90-second
submission and 300-second confirmation thresholds; (6) regulatory compliance matrix construction
against all five instruments; (7) synthesis into a qualified opinion with numbered findings.

The LICK co-signature model is described as a layered standard: the floor (HMAC-SHA256) is
mandatory for all records and its absence is a definitive breach; the ceiling (RSA-4096) applies
to settlement-finalisation and above records and its absence is a major risk-concentration finding.
The auditor uses `korecli audit witness-signatures verify-lick` to verify both layers independently.

The five regulatory instruments are named in full: FATF Recommendation 15 (New Technologies),
EU Markets in Crypto-Assets Regulation, UK FCA Cryptoasset Financial Promotions Regime, MAS PS-N02
(Singapore Digital Payment Token guidelines), US FinCEN 31 CFR 1010 (MSB obligations). For each
instrument the essay states the specific evidence obligation: FATF Rec 15 requires continuous
risk-based monitoring records; MiCAR requires complete evidence for EU-domiciled assets; FCA
requires fee-market documentation; MAS PS-N02 requires operational safeguard evidence; FinCEN
requires KYC/AML chain-accompanying records.

The four opinion types are stated with their selection conditions: `unqualified` — all domains
are compliant, no findings of reportable or higher severity; `qualified` — one or more domains
carry a reportable finding but the overall infrastructure remains sound; `adverse` — a systemic
or pervasive deficiency undermines reliance on the evidence as a whole; `disclaimer of opinion`
— the evidence is insufficient or conflicting to the extent that no opinion can responsibly be
formed without further investigation. The essay correctly identifies that issuing an unqualified
opinion in the presence of a reportable finding is a Bond of Honour breach.

The SovereignIntervention obligations during an audit window are: (a) the auditor must not
conclude the audit without addressing all open `SovereignIntervention` events in the window;
(b) for each open event the auditor must run a `trigger-assessment` and produce an investigation
report; (c) if the trigger was not raised for a qualifying event the auditor must raise it; (d)
the existence of an unresolved SovereignIntervention event in the audit window is a mandatory
qualification in any opinion covering that window, regardless of whether other domains are clean.
