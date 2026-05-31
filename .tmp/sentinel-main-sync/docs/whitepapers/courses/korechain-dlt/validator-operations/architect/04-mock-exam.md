# KoreChain-DLT -- Validator Operations -- Architect (KN-X-DLT-VO) -- Mock Examination

## 1. Examination Overview

**Credential:** KoreChain-DLT Validator Operations Architect (`KN-X-DLT-VO`)
**Reference:** `KN-CM-DLT-VO-X-001`
**Total marks:** 200
**Duration:** 4 hours (240 minutes)
**Permitted materials:** Sovereign Pillars card (one side, issued with paper). No other materials.
**Bloom level:** Evaluate and Create throughout.

### Section allocation

| Section | Title | Marks | Description |
|---|---|---:|---|
| A | Sovereign doctrine and module mastery | 60 | 20 MCQ at 3 marks each |
| B | Architecture scenario design | 80 | 3 architect-level scenarios at 20-30 marks |
| C | Artefact inspection and ADR review | 40 | 3 inspection exercises at 10-15 marks |
| D | Sovereign architecture essay | 20 | One essay requiring synthesis |

Pass mark: 140 / 200 (70%). No individual section may be below 50% at pass.

---

## 2. Section A -- Sovereign Doctrine and Module Mastery

*Three marks each. Select the single best answer. Full model answer and mark scheme follow each question.*

---

**A-01.** The BFT quorum threshold for a validator set of size N is expressed as:

A. âŒŠN/2âŒ‹+1
B. âŒˆ2N/3âŒ‰
C. âŒˆ2N/3âŒ‰+1
D. N-1
E. âŒŠ(2N+1)/3âŒ‹

**Model answer: C**

The threshold âŒˆ2N/3âŒ‰+1 is the Byzantine Fault Tolerant quorum rule, ensuring that no two conflicting
sets of validators each reach quorum simultaneously. For N=10 this yields 7; for N=7 this yields 5.
Option A is the simple majority rule (not BFT). Option B is one below the BFT threshold. Option D
requires all-but-one, which is impractical. Option E is incorrect.

---

**A-02.** Which subsystem is responsible for detecting double-signing events across the KoreMesh
gossip layer and packaging the evidence for the `SlashingLedger`?

A. `GenesisPipeline`
B. `DoubleSignGuard`
C. `ConsensusReplay`
D. `EpochRetroAttestation`
E. `ValidatorDossier`

**Model answer: B**

`DoubleSignGuard` is the named detector for double-signing across forks. It runs on each validator node
and on designated sentinel nodes, maintaining a detection window of configurable depth. On detection,
it packages the two conflicting signatures, block hashes, and the validator's persona reference into an
evidence record for the `SlashingLedger`. The other options are unrelated to double-sign detection.

---

**A-03.** Under the sovereign evidence SLO, a batch compaction of records must complete their
KoreChain anchor within:

A. 30 seconds
B. 60 seconds
C. 90 seconds
D. 300 seconds
E. 900 seconds

**Model answer: D**

The batch compaction SLO is 300 seconds. Individual write operations must be anchored within 90 seconds.
The KoreChain anchor cadence (independent minimum) is 15 minutes (900 seconds), but this is a cadence
floor, not an SLO ceiling for individual records. Option C (90 seconds) is the individual write SLO;
Option E (900 seconds) is the cadence floor.

---

**A-04.** The `ValidatorKeyHierarchy` has three tiers. In ascending order of security level
(least to most restricted access), the correct order is:

A. Root / Epoch / Operational
B. Operational / Root / Epoch
C. Epoch / Root / Operational
D. Operational / Epoch / Root
E. Root / Operational / Epoch

**Model answer: D**

The operational key is the least restricted: it is used by the running validator process and is
accessible (via HSM only) for block signing. The epoch key is more restricted: it is held in a
per-data-centre epoch HSM cluster, accessed only by the epoch-key distribution service. The root key
is the most restricted: it is held offline in a sovereign vault, accessible only by a M-of-N custodian
quorum during key ceremonies.

---

**A-05.** The `GenesisPipeline` stage that requires a countersignature from at least two existing
active validators is:

A. Stage 1
B. Stage 2
C. Stage 3
D. Stage 4
E. Stage 5

**Model answer: E**

Stage 5 is the quorum-sponsor countersignature stage. The canonical stage order is: (1) key-generation
attestation from the HSM; (2) `ValidatorDossier` submission and review acceptance; (3) HSM-custody
proof for the operational key; (4) KoreID registration and persona certificate issuance; (5) quorum-
sponsor countersignature from at least two existing active validators.

---

**A-06.** A corridor deployed with N=7 validators across three fault domains (3-2-2) is assessed
against BIS Principles for Financial Market Infrastructures single-site-loss tolerance. Which domain
combination, if simultaneously unavailable, would leave the network below quorum threshold?

A. Domain 1 and Domain 2 simultaneously
B. Domain 1 alone
C. Domain 2 and Domain 3 simultaneously
D. Domain 1 and Domain 3 simultaneously
E. None of the above; the design satisfies single-site-loss tolerance

**Model answer: A**

With N=7 and threshold=5, losing Domain 1 (3 validators) and Domain 2 (2 validators) simultaneously
leaves 2 validators -- well below the threshold of 5. This is a multi-site failure, not a single-site
failure, but the question tests whether candidates understand that the 3-2-2 placement exceeds
âŒŠN/3âŒ‹=2 validators in Domain 1. Single-site loss from Domain 1 alone (3 validators lost, 4 remaining)
falls below the threshold of 5, making Option B also correct as a single-site failure. Option E is
incorrect because single-site loss from Domain 1 (3 validators) leaves only 4 validators, below the
threshold of 5.

*(Note: full marks for Option B with correct reasoning. Option A also acceptable with full reasoning.)*

---

**A-07.** Under MAS Notice PSN02, the minimum HSM security level for the root tier of the
`ValidatorKeyHierarchy` is:

A. FIPS 140-2 Level 1
B. FIPS 140-2 Level 2
C. FIPS 140-2 Level 3
D. FIPS 140-2 Level 4
E. Common Criteria EAL 4+

**Model answer: C**

MAS Notice PSN02 operational risk requirements specify FIPS 140-2 Level 3 for key custody at the
root tier, which requires physical tamper evidence and identity-based authentication. Epoch and
operational tiers require Level 2 as minimum. Level 4 (Option D) is acceptable but above the minimum
requirement and impractical for a per-data-centre epoch HSM cluster.

---

**A-08.** The `CheckpointManifest` serves as the start point for `ConsensusReplay`. The canonical
maximum interval between checkpoints, expressed in epochs, is:

A. 6 epochs
B. 12 epochs
C. 24 epochs
D. 48 epochs
E. 100 epochs

**Model answer: C**

The canonical maximum checkpoint interval is 24 epochs. At a 1-hour epoch duration, this ensures that
no replay window exceeds 24 hours. Longer intervals increase the computational cost and elapsed time
of forensic replay, which is a regulatory risk if post-incident forensics is required within 24 hours.

---

**A-09.** The `SafetyLivenessPair` invariant states that, in the presence of a network partition:

A. Liveness is maintained; safety may be sacrificed.
B. Safety is maintained; liveness may be sacrificed.
C. Both safety and liveness are maintained unconditionally.
D. Both safety and liveness are sacrificed until partition heals.
E. The network votes to prioritise either safety or liveness per epoch.

**Model answer: B**

The KoreChain validator design prioritises safety over liveness (consistent with the FLP impossibility
result). Under partition, honest validators will refuse to finalise conflicting blocks; the network halts
rather than producing conflicting finalised blocks. Liveness is sacrificed until the partition heals.
Option A describes a design that prioritises liveness (consistency vs. availability trade-off, as in
AP systems). Option C is impossible under partition (FLP impossibility). Option D is incorrect; safety
is not sacrificed. Option E is not a feature of the sovereign design.

---

**A-10.** The `BondSlashSchedule` version identifier must appear in every `SlashingLedger` entry
because:

A. It provides a human-readable description of the penalty.
B. It ensures that the penalty computation is reproducible with the exact schedule version
   in effect at the time of the offence.
C. It is required by the LICK signing scheme for all audit records.
D. It identifies the personnel responsible for approving the slash event.
E. It satisfies the 90-second anchor SLO requirement.

**Model answer: B**

The `BondSlashSchedule` version identifier ensures that any party (including external regulators)
can reproduce the penalty computation from the evidence inputs and the schedule version without
ambiguity about which schedule was in effect. Schedules are versioned and may change over time through
the sovereign governance process. Without the version identifier, the penalty could not be
independently verified after a schedule update.

---

**A-11.** Which of the following is NOT a field in the canonical `KoreChain.Validators` data model?

A. `korechain_vali_id`
B. `anchor_tx_id`
C. `genesis_stage`
D. `gossip_fanout`
E. `finality_cert_ref`

**Model answer: D**

`gossip_fanout` is a field in the `KoreMesh` data model, not the `KoreChain.Validators` data model.
The `KoreChain.Validators` model includes `korechain_vali_id`, `anchor_tx_id`, `genesis_stage`,
`finality_cert_ref`, and other validator-specific fields. Gossip topology metrics belong to `KoreMesh`.

---

**A-12.** The `EpochRetroAttestation` is produced by each validator at epoch close and covers:

A. The key-generation attestation for the next epoch.
B. The validator's duties performed during the closing epoch.
C. The Tier 2 slash events for the closing epoch.
D. The `CheckpointManifest` for the closing epoch.
E. The governance approval record for the next `BondSlashSchedule`.

**Model answer: B**

`EpochRetroAttestation` is the end-of-epoch retrospective attestation of duties performed. It is
mandatory evidence for any `ConsensusReplay` operation covering that epoch. The collection window is
60 seconds after the epoch boundary; the aggregation is threshold-signed by the incoming epoch's quorum.
Options A, C, D, and E describe different artefacts.

---

**A-13.** The `FinalityCertificate` production path completes within the 90-second write SLO. This
means that from the block achieving threshold-signature count, the `FinalityCertificate` must be:

A. Drafted by the Architect for that epoch.
B. Written to `KoreChain` and the `anchor_pending` flag must be false within 90 seconds.
C. Delivered to the external consumer endpoint within 90 seconds.
D. Signed by the current epoch's proposer within 90 seconds.
E. Archived in the seven-year retention store within 90 seconds.

**Model answer: B**

The sovereign write SLO requires that the record is written to `KoreChain` and anchored (i.e.,
`anchor_pending=false`) within 90 seconds of the triggering event. The certificate delivery to external
consumers (Option C) occurs after anchoring and is not part of the 90-second SLO measurement. The
other options describe actions that are either irrelevant or secondary to the SLO.

---

**A-14.** A candidate for the Architect credential who countersigns a defective ADR is:

A. Exempt from Bond liability because they were reviewing, not authoring.
B. Subject to a minor Bond notation but not a formal infraction.
C. Subject to a Bond infraction of the same severity as authoring a defective ADR.
D. Required to revise the ADR within 48 hours to correct the deficiency.
E. Referred to the track faculty for guidance, not to the Board of Examiners.

**Model answer: C**

The Bond of Honour applies equally to the reviewing Architect's countersignature as to the authoring
Architect's signature. Countersigning a defective ADR certifies the design's adequacy and is a Bond
infraction of the same severity as authoring the defect. Both parties are escalated to the Board of
Examiners unconditionally.

---

**A-15.** The regulatory anchor that governs the `ValidatorDossier` programme and the
HSM key custody design is:

A. BIS Principles for Financial Market Infrastructures
B. MAS Notice PSN02 (PT & DPT operators)
C. ISO/IEC 27035 (Incident management)
D. SOC 2 Type II
E. IOSCO Principles for the oversight of ETN/ETP markets

**Model answer: B**

MAS Notice PSN02 governs PT (payment token) and DPT (digital payment token) operators in Singapore
and sets requirements for key custody, operational risk management, and legal-entity identification of
validators. The `ValidatorDossier` programme exists to satisfy PSN02's KYC/KYB obligations. BIS
Principles (Option A) governs network resilience. ISO/IEC 27035 (Option C) governs incident management.
SOC 2 (Option D) governs availability and processing integrity. IOSCO (Option E) governs market finality.

---

**A-16.** In the context of a validator upgrade strategy, the "feature-flag gate" pattern means:

A. The new protocol version replaces the old version atomically across all validators.
B. The new protocol version is deployed as an inactive flag and activated at a coordinated epoch boundary.
C. The new protocol version is tested on half the validators before rolling out to the rest.
D. The new protocol version requires manual activation by each validator operator.
E. The new protocol version is activated by the Architect's ADR without quorum approval.

**Model answer: B**

The feature-flag gate pattern deploys the new protocol version as an inactive feature flag to all
validators (at week N-2, before the target activation epoch N). The flag is activated atomically at
the epoch boundary by `GenesisPipeline` staging. This ensures that no epoch boundary is crossed with
a split protocol version. Threshold-signature governance approval is required before the flag is armed.

---

**A-17.** The sovereign evidence SLO for individual write operations is 90 seconds. What is the
consequence if the `anchor_pending` flag remains `true` after 300 seconds?

A. The record is deleted and the write must be retried.
B. The Architect is notified by email.
C. The record is automatically escalated to Sentinel.
D. The `anchor_tx_id` field is populated with a placeholder value.
E. The write SLO breach is logged but no action is taken until 15 minutes elapses.

**Model answer: C**

Records where `anchor_pending=true` beyond the 300-second batch SLO are automatically escalated to
Sentinel, which opens a `CASE_OPEN`. The compaction watchdog is the mechanism; it monitors all records
with `anchor_pending=true` and raises the alert when the SLO is breached. Option A (deletion) is not
a sovereign pattern; records are retained even if anchoring is delayed. Option D is incorrect;
placeholder values are not used.

---

**A-18.** The minimum number of validator nodes for a sovereign settlement corridor, per sovereign
production policy, is:

A. N = 4 (threshold 3)
B. N = 5 (threshold 4)
C. N = 7 (threshold 5)
D. N = 10 (threshold 7)
E. N = 13 (threshold 9)

**Model answer: C**

The canonical minimum for a sovereign production corridor is N=7 with threshold âŒˆ2*7/3âŒ‰+1 = 5. For
corridors requiring single-domain-loss tolerance with three domains (where one domain holds âŒŠ7/3âŒ‹=2
validators), this minimum is satisfied because loss of the largest single domain (up to 2 validators)
leaves 5, which still meets the threshold. Option D (N=10) is the recommended minimum for corridors
requiring single-domain-loss tolerance with five domains.

---

**A-19.** Which two headers are required on every sovereign corridor API request?

A. `Content-Type` and `Accept`
B. `X-Request-ID` and `X-Kore-Bond-Attestation`
C. `Authorization` and `X-Kore-Corridor`
D. `Authorization` and `X-Kore-Bond-Attestation`
E. `X-Kore-Corridor` and `X-Kore-Anchor-Pending`

**Model answer: C**

The `Authorization` header carries the LICK-signed token (HMAC-SHA256/RSA-4096), and the
`X-Kore-Corridor` header carries the corridor entitlement scope. Both are required on every request.
Requests lacking either are refused with HTTP 401 and a Sentinel `CASE_OPEN`. The
`X-Kore-Bond-Attestation` header (Option D) is required only on `POST` endpoints. The
`X-Kore-Anchor-Pending` header appears in responses, not requests.

---

**A-20.** The seven-year evidence retention requirement applies to:

A. Only records where `anchor_tx_id` is populated.
B. Only records produced in the preceding 24 months.
C. All fields of all records, regardless of operational status.
D. Only records flagged by the regulator for specific retention.
E. Records produced after the corridor's most recent `ValidatorDossier` review.

**Model answer: C**

Sovereign evidence doctrine mandates seven-year retention for all fields of all records, regardless
of operational status, anchor status, or any other condition. The retention applies unconditionally
from the `recorded_at` timestamp. No exception exists for operationally inactive records.

---

## 3. Section B -- Architecture Scenario Design

*Architect-level scenarios. Full written responses required. Mark scheme follows.*

---

**B-01 (30 marks).** A new sovereign settlement corridor is being designed for a cross-border
payment network operating across four data centres in three regulatory jurisdictions (Singapore,
the United Kingdom, and South Africa). The corridor must satisfy BIS Principles single-site-loss
tolerance. The expected peak throughput is 200 TPS; the settlement finality SLO is 90 seconds.

Produce:
1. A quorum topology specification including N, threshold, fault-domain placement, and a demonstration
   that single-site-loss tolerance is satisfied.
2. A t_agg calculation for the chosen topology with t_gossip=70 ms.
3. A regulatory compliance mapping table covering all five regulatory anchors.
4. An identification of the two most significant design risks and their remediation approach.

**Mark scheme (30 marks total):**
- Quorum specification (N, threshold, placement): 10 marks
  - Correct N (minimum N=7; 10 for 4 data centres): 3 marks
  - Correct threshold calculation: 3 marks
  - Fault-domain placement table: 2 marks
  - Single-site-loss tolerance demonstration: 2 marks
- t_agg calculation: 5 marks
  - Correct formula applied: 2 marks; correct arithmetic: 2 marks; within finality SLO: 1 mark
- Regulatory mapping: 10 marks
  - Correct anchor for quorum (BIS): 2 marks
  - Correct anchor for key custody (MAS PSN02): 2 marks
  - Correct anchor for incident management (ISO 27035): 2 marks
  - Correct anchor for availability (SOC 2): 2 marks
  - Correct anchor for finality (IOSCO): 2 marks
- Risk identification: 5 marks
  - Two risks from the handbook failure-mode matrix: 2 marks each; named remediation: 1 mark

**Model answer guidance:** Minimum N=10 for four data centres (2+2+3+3 placement), threshold=7.
Loss of largest single domain (3 validators) leaves 7, meeting threshold. t_agg = 70*ceil(log2(10))
+ 0.5*(10-7+1) = 70*4 + 2 = 282 ms; within 90-second SLO with margin. Top risks: quorum-insufficiency
under concurrent site failure; epoch key distribution failure before boundary.

---

**B-02 (25 marks).** Following an incident in which a validator's operational key was suspected of
compromise at 14:37 UTC, the Architect must design and execute the response. The validator is in a
N=10 corridor with threshold=7. There are no active cold-standby validators. The current block height
is 18,421.

Describe:
1. The immediate actions taken within the first five minutes.
2. The `DoubleSignGuard` state management during the response.
3. The key revocation and replacement procedure.
4. The evidence artefacts produced and their anchor obligations.
5. Whether the network can remain live during the procedure, and why.

**Mark scheme (25 marks total):**
- Immediate actions: 5 marks
  - Signal compromise via sovereign client: 2 marks; mark validator SUSPENDED: 2 marks; notify: 1 mark
- `DoubleSignGuard` management: 5 marks
  - Detection window heightened: 2 marks; evidence packaging: 2 marks; escalation path: 1 mark
- Revocation and replacement: 8 marks
  - Step-by-step procedure citing named subsystems: 4 marks; within one epoch: 2 marks;
    GenesisPipeline expedited path: 2 marks
- Evidence artefacts: 4 marks
  - Correct artefacts named: 2 marks; anchor obligations stated (90-second SLO): 2 marks
- Network liveness: 3 marks
  - Correct: yes, N-1=9 remaining validators exceed threshold of 7: 2 marks; reasoning: 1 mark

---

**B-03 (25 marks).** An Architect is asked to review a proposed `BondSlashSchedule` for a new
corridor. The proposal sets:
- Tier 1 (Missed block signing): 3% bonded stake per epoch, grace window 1 epoch.
- Tier 2 (Equivocation): 3% bonded stake, grace window 1 epoch.
- Tier 3 (Double-sign on finalised block): 50% bonded stake, grace window 1 epoch.

The Architect finds three specific problems with this proposal. Identify the three problems, explain
why each is a design defect, and propose a corrected parameter for each.

**Mark scheme (25 marks total):**
- Problem 1 -- Tier 1 severity: 8 marks
  - Identification: 3% for missed blocks is too aggressive and will slash honest validators under
    routine maintenance windows: 3 marks; explanation: 3 marks; correction (0.5% per epoch): 2 marks
- Problem 2 -- Tier 2 / Tier 3 parity: 8 marks
  - Identification: Tier 2 and Tier 3 at the same severity (3% vs 3%) fails to escalate deterrence;
    Tier 3 should be materially higher (100%) for finality attacks: 3 marks; explanation: 3 marks;
    correction (Tier 2: 5%, Tier 3: 100%): 2 marks
- Problem 3 -- Grace window for Tier 3: 9 marks
  - Identification: A grace window for a Tier 3 (double-sign on a finalised block) offence is
    categorically wrong; the offence represents an attack on finality and must trigger an immediate
    penalty without grace: 4 marks; explanation: 3 marks; correction (no grace window for Tier 2 or
    Tier 3): 2 marks

---

## 4. Section C -- Artefact Inspection and ADR Review

*Mark scheme follows each exercise.*

---

**C-01 (15 marks).** The following ADR extract is presented for review.

> "The corridor will use N=5 validators across two fault domains (3 and 2). The quorum threshold is 4.
> This satisfies single-site-loss tolerance under BIS Principles because losing one domain leaves
> at least 2 validators available."

Identify all errors in this extract. For each error, state: (a) the specific claim that is wrong;
(b) the correct value or statement; and (c) the regulatory or doctrinal basis for the correction.

**Mark scheme (15 marks):**
- Error 1 -- Threshold: The stated threshold of 4 is correct for N=5 (âŒˆ2*5/3âŒ‰+1=4): 0 marks deducted
  here if the candidate confirms threshold is correct (it is).
- Error 2 -- Single-site-loss tolerance: Loss of Domain 1 (3 validators) leaves 2 validators, which
  is below the threshold of 4. Single-site-loss tolerance is NOT satisfied: 6 marks (identification 3,
  correct statement 2, regulatory basis -- BIS Principles 1).
- Error 3 -- Domain placement exceeds âŒŠN/3âŒ‹: Domain 1 holds 3 validators, which exceeds âŒŠ5/3âŒ‹=1.
  Sovereign placement rules limit any single domain to âŒŠN/3âŒ‹ validators: 6 marks.
- Error 4 -- N=5 is below the sovereign minimum of N=7 for production corridors: 3 marks.

---

**C-02 (15 marks).** An evidence record is presented for inspection:

```json
{
  "korechain_vali_id": "a3f2-7b9d-...",
  "corridor_ref": "corridor:prod:settlement-sgd",
  "persona_ref": "persona:kn:ops:validator-node-04",
  "state_code": 3,
  "evidence_ref": "ev:lick:sha256:a3f2...",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-08-14T09:15:33Z",
  "genesis_stage": 3
}
```

The inspection is being conducted at 2024-08-14T09:22:17Z. Answer:
1. Is the record within the individual write SLO? Show the elapsed time calculation.
2. Is the record within the batch compaction SLO? Show the calculation.
3. What action is required if neither SLO has been breached yet?
4. What escalation is triggered if the 300-second SLO is breached?
5. What is the `genesis_stage=3` value telling the inspector?

**Mark scheme (15 marks):**
- Elapsed time: 2024-08-14T09:22:17Z minus 09:15:33Z = 6 minutes 44 seconds = 404 seconds: 2 marks.
- Within 90-second SLO: No (404 > 90): 2 marks; within 300-second batch SLO: No (404 > 300): 2 marks.
- Required action (if within SLO): Monitor anchor watchdog (this is hypothetical; SLOs are already
  breached at inspection time): 1 mark.
- Escalation at 300-second breach: Sentinel `CASE_OPEN` is triggered by the compaction watchdog: 4 marks.
- `genesis_stage=3`: The validator is at Stage 3 of `GenesisPipeline` (HSM-custody proof for the
  operational key), which is the third of five stages: 4 marks.

---

**C-03 (10 marks).** An Architecture Decision Record is submitted by a junior Architect for
countersignature. The ADR body concludes:

> "Therefore, the recommended topology is N=7 with threshold=5 across three domains (3-2-2).
> Regulatory compliance is achieved because the design is consistent with best practices."

The reviewing Architect must refuse to countersign. Explain why, citing at least three specific
deficiencies in the ADR body, and state what must be added before countersignature is granted.

**Mark scheme (10 marks):**
- Deficiency 1: "Best practices" is not a regulatory anchor. The ADR must cite specific regulatory
  standards (BIS Principles, MAS PSN02, etc.) and the specific requirements satisfied: 3 marks.
- Deficiency 2: The ADR does not demonstrate single-site-loss tolerance mathematically. It must show
  that loss of the largest single domain (3 validators) leaves 4 validators, which is below the
  threshold of 5 -- meaning this topology fails single-site-loss tolerance: 4 marks.
- Deficiency 3: No evidence obligation is stated. The ADR must specify the evidence artefacts required,
  their anchor obligations, and their retention period: 3 marks.

---

## 5. Section D -- Sovereign Architecture Essay

*200 words minimum; 500 words maximum. 20 marks. Full criterion rubric follows.*

**D-01.** A sovereign settlement corridor operating under BIS Principles, MAS Notice PSN02, and
IOSCO Principles for the oversight of ETN/ETP markets requires a `FinalityCertificate` that can be
verified by external consumers without access to internal `KoreChain` state.

Describe the architectural design of this `FinalityCertificate` production and verification path,
including: the subsystems involved; the signing scheme; the consumer verification algorithm; the
anchor obligations; and the regulatory basis for each design choice. Your response must name at least
six of the fifteen track concepts and cite at least three regulatory anchors.

**Mark scheme (20 marks):**

| Criterion | Description | Marks |
|---|---|---:|
| Technical accuracy | `FinalityCertificate` production path correctly described | 4 |
| Subsystem coverage | At least six named concepts cited correctly | 4 |
| Consumer verification | External verification algorithm does not reference internal state | 4 |
| Regulatory mapping | Three regulatory anchors correctly mapped to design choices | 4 |
| Doctrinal quality | Language, framing, and structure consistent with sovereign doctrine | 2 |
| Bond attestation | Essay explicitly acknowledges evidence obligations and anchor SLOs | 2 |

**Model answer guidance.** The production path: block achieves âŒˆ2N/3âŒ‰+1 threshold signatures in
`BFTQuorum`; `AttestationGossip` propagates threshold-signature components across `KoreMesh`;
`KoreChain.Validators` aggregates via RSA-4096 envelope + HMAC-SHA256 body; `FinalityCertificate`
is produced and written to `KoreChain` within 90-second write SLO; `anchor_tx_id` is included in
the certificate. Consumer verification: parse the RSA-4096 envelope with the published sovereign
public key; verify HMAC-SHA256 body hash; confirm `anchor_tx_id` against the public `KoreChain`
transaction record (available via read-only endpoint, no internal state required). Regulatory basis:
BIS Principles 17 (resilience); IOSCO Principle 7 (finality certainty); MAS PSN02 Section 4.3
(operational risk). Anchor obligations: `FinalityCertificate` anchored within 90 seconds;
`anchor_pending` flag must be false before the certificate is published to external consumers.

---

## 6. Examination Administration Notes

*These notes are for the examination administrator and must not be distributed to candidates.*

### 6.1 Pre-Examination Checklist

- [ ] Confirm candidate identity against the credential register before distributing papers.
- [ ] Distribute the sovereign Pillars card (one side only, issued with the examination paper).
- [ ] Collect all electronic devices before the examination commences.
- [ ] Announce total duration (240 minutes) and permitted materials.
- [ ] Record start time and announce Section A first (60 minutes recommended allocation).

### 6.2 Time Allocation Guidance

| Section | Recommended time | Rationale |
|---|---:|---|
| A (20 MCQ) | 45 minutes | 2.25 min per question; includes model answer verification |
| B (3 scenarios) | 90 minutes | 30 min per scenario; all three must be attempted |
| C (3 inspections) | 45 minutes | 15 min per inspection |
| D (essay) | 45 minutes | Minimum 200 words; 500 maximum |
| Review | 15 minutes | Re-check calculations and regulatory citations |

### 6.3 Permitted Assistance

The sovereign Pillars card contains only: the seven sovereign Pillars, the five regulatory anchors,
the fifteen track concepts, and the two API headers. It does not contain formulas, penalties,
SLO values, or regulatory section references. Candidates who bring additional notes must have
them collected before the examination.

### 6.4 Section B Partial Credit

Partial credit is awarded in Section B on a per-criterion basis. Candidates who produce a complete
and correct response to three of the four criteria in B-01 receive 22-25 marks. Do not award
partial credit within a criterion; each criterion is all-or-nothing except where the mark scheme
specifies otherwise.

### 6.5 Post-Examination

- Collect all scripts, Pillars cards, and rough working.
- Record the examination end time in the session log (LICK-signed by the presiding faculty).
- Scripts must be held securely and marked within 15 business days.
- All marked scripts are retained for seven years per sovereign evidence doctrine.

---

## 7. Section A Answer Key

| Question | Correct answer |
|---:|---|
| A-01 | C |
| A-02 | B |
| A-03 | D |
| A-04 | D |
| A-05 | E |
| A-06 | B (or A with full reasoning) |
| A-07 | C |
| A-08 | C |
| A-09 | B |
| A-10 | B |
| A-11 | D |
| A-12 | B |
| A-13 | B |
| A-14 | C |
| A-15 | B |
| A-16 | B |
| A-17 | C |
| A-18 | C |
| A-19 | C |
| A-20 | C |

---

## 8. Bond of Honour Statement

Every candidate who receives this examination paper is bound by the Bond of Honour.

By writing their name on the examination paper, the candidate attests that:
1. All regulatory citations in their responses are correct to the best of their knowledge.
2. All evidence references are to real artefacts or to hypothetical artefacts correctly described.
3. No section of the examination has been pre-shared or disclosed to other candidates.
4. Their responses are their own independent work.

A candidate who makes a false regulatory citation with the intent to deceive the examiner commits
a MAJOR Bond infraction, which is referred to the Board of Examiners unconditionally and may result
in credential disqualification and permanent disbarment from the programme.

Candidates are encouraged to state clearly if they do not know the correct answer. An honest statement
of uncertainty is not a Bond infraction. A fabricated response is.

---

## 9. Credential Award Criteria

The credential is awarded where all of the following are satisfied:
- Written examination total: at least 140 out of 200 marks.
- No section below 50% of available marks.
- No outstanding MAJOR Bond infraction at the date of award.
- All summative milestones submitted (ADR-1, ADR-2, lab runbook, case scenarios).
