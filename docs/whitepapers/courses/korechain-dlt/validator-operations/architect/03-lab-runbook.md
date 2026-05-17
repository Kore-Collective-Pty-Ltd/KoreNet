# KoreChain-DLT -- Validator Operations -- Architect (KN-X-DLT-VO) -- Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT
Validator Operations Architect credential (`KN-X-DLT-VO`, reference `KN-CM-DLT-VO-X-001`). It
covers the sandbox corridor topology, the fifteen-item pre-flight checklist, ten architecture exercises
(L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants,
incident doctrine, and the submission and evaluation rubric.

At the Architect tier, laboratory exercises are design-and-specify tasks, not purely operational
execution tasks. Candidates produce Architecture Decision Records, topology specifications, key
management architecture documents, capacity models, and disaster-recovery designs. Each exercise
produces a machine-verifiable artefact that is LICK-signed, anchored to `KoreChain`, and submitted
to the sovereign evidence store before the session close.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week.
The runbook assumes handbook literacy. Candidates who encounter conceptual gaps consult the handbook,
not the invigilator. The invigilator does not explain concepts covered in the handbook but may
verify LICK key provisioning and sandbox connectivity.

## 2. Sovereign Pillars

1. Genesis pipeline -- stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability -- DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires
   a machine-verifiable artefact anchored to the sandbox `KoreChain`.
8. **Bond of Honour.** Candidates are on Bond throughout every laboratory session; invigilator
   counter-signs the Bond ledger entry at session open.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:validator-operations-x`. The
corridor is isolated from production. Its inventory is sandbox inventory; its counterparties are
sovereign-controlled test agents. All KoreChain anchors within the sandbox are written to the sandbox
ledger (`chain.sandbox.validator-operations.kore.net`) and are not visible on the production ledger.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:validator-operations:x:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:validator-operations:x:<NNN>`
- Track entitlements: `entitlement:validator-operations:sandbox:x`
- Architecture credentials: `entitlement:validator-operations:sandbox:x:architect`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.validator-operations.kore.net` |
| KoreChain.Validators | internal via gateway |
| KoreChain (read/write) | `chain.sandbox.validator-operations.kore.net` |
| KoreMesh (gossip monitor) | `mesh.sandbox.validator-operations.kore.net` |
| Observability | `obs.sandbox.validator-operations.kore.net` |
| Sentinel (read) | internal via gateway |
| ADR registry | `adr.sandbox.validator-operations.kore.net` |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Reset retains anchored ADRs and evidence artefacts on the sandbox `KoreChain`.
- Unanchored working files are lost on reset; candidates must anchor within each exercise window.

## 4. Pre-Flight Checklist

The following fifteen items must be completed and signed off before any exercise begins. The invigilator
verifies each item and records the completion time on the session Bond ledger.

1. **Candidate handle issued and acknowledged.** The candidate confirms their KoreID persona
   certificate is loaded and the handle matches the cohort roster.

2. **Workstation NTP-synced; clock drift under 100 ms.** Verify with:
   ```bash
   chronyc tracking | grep "System time"
   ```
   Clock drift beyond 100 ms causes LICK timestamp validation failures.

3. **Sovereign client SDK installed and verified at current version.** Verify with:
   ```bash
   korecli --version
   ```
   The version must match the cohort-pinned release listed in the session brief.

4. **LICK key family provisioned; candidate signs a known test body and verifies the signature.**
   ```bash
   korecli lick sign \
     --family $LICK_FAMILY \
     --body "sandbox-preflight-$(date -u +%Y%m%dT%H%M%SZ)" \
     --out ./preflight-sig.json
   korecli lick verify --sig ./preflight-sig.json
   ```

5. **KoreID persona certificate valid and visible in the entitlement endpoint.** Verify with:
   ```bash
   korecli identity status --persona $CANDIDATE_PERSONA
   ```
   Status must be `ACTIVE` with no expiry within the session window.

6. **Track entitlements visible: `entitlement:validator-operations:sandbox:x`.**
   ```bash
   korecli entitlement list --persona $CANDIDATE_PERSONA | grep validator-operations
   ```

7. **Architect entitlements visible: `entitlement:validator-operations:sandbox:x:architect`.**
   ```bash
   korecli entitlement list --persona $CANDIDATE_PERSONA | grep architect
   ```

8. **Corridor manifest version recorded for the session log.**
   ```bash
   korecli corridor manifest \
     --corridor corridor:sandbox:validator-operations-x \
     --out ./session-manifest.json
   ```
   The version field from `session-manifest.json` is copied to the session Bond ledger.

9. **Sandbox gateway health returns 200 on `/v1/health`.**
   ```bash
   curl -s -o /dev/null -w "%{http_code}" \
     https://gw.sandbox.validator-operations.kore.net/v1/health
   ```

10. **Sandbox `KoreChain.Validators` health returns 200 via gateway.**
    ```bash
    curl -s -o /dev/null -w "%{http_code}" \
      -H "Authorization: $(korecli lick token --family $LICK_FAMILY)" \
      -H "X-Kore-Corridor: corridor:sandbox:validator-operations-x" \
      https://gw.sandbox.validator-operations.kore.net/v1/validator-operations/korechain_validators/status
    ```

11. **Sandbox KoreChain reader reachable; last anchor within 15 minutes.**
    ```bash
    korecli chain last-anchor \
      --endpoint chain.sandbox.validator-operations.kore.net \
      --max-age 900
    ```
    Failure here means the sandbox anchor cadence is breached; notify the invigilator.

12. **KoreMesh gossip topology visible; fanout >= 4.**
    ```bash
    korecli mesh gossip topology \
      --corridor corridor:sandbox:validator-operations-x
    ```

13. **Observability dashboard loaded; candidate identifies their own spans.**
    Navigate to `obs.sandbox.validator-operations.kore.net`, filter by `persona_ref = $CANDIDATE_PERSONA`,
    and confirm at least one span from the LICK sign test (item 4 above) is visible.

14. **Sentinel case dashboard loaded; candidate confirms zero open cases for their persona.**
    ```bash
    korecli sentinel cases \
      --persona $CANDIDATE_PERSONA \
      --status OPEN
    ```
    Output must be empty. Any open case must be resolved before the session begins.

15. **Candidate recites Bond of Honour; invigilator counter-signs on Bond ledger.**
    The Bond of Honour is recited verbally and acknowledged in writing. The invigilator records the
    counter-signature timestamp. The session is not open until this item is complete.

---

## 5. Lab Exercises

### L-01 -- GenesisPipeline Stage-Gate Specification (Architecture Exercise)

**Outcome mapping.** LO-VO-X-01 (Evaluate). **Duration.** 60 minutes.

**Objective.** Design the full five-stage `GenesisPipeline` gate sequence for a new validator entering
a production corridor. Produce a signed Architecture Decision Record specifying: each stage's
cryptographic gate mechanism; the rollback path if a stage fails; the evidence artefact produced at
each stage; and the regulatory anchor that governs the overall sequence.

**Pre-conditions.** Pre-flight complete. Sandbox corridor manifest recorded.

**Candidate actions.**

1. Review the corridor's current active validator set topology using:
   ```bash
   korecli validator-operations korechain_validators validator-set \
     --corridor corridor:sandbox:validator-operations-x
   ```

2. Draft the five-stage gate specification in ADR format. The ADR must include:
   - Stage 1: Key-generation attestation (HSM proof).
   - Stage 2: `ValidatorDossier` submission and review acceptance.
   - Stage 3: HSM-custody proof for the operational key.
   - Stage 4: KoreID registration and persona certificate issuance.
   - Stage 5: Quorum-sponsor countersignature from existing active validators.

3. Specify the rollback procedure for each stage if the gate fails.

4. Identify the regulatory anchor governing the sequence and note the specific requirement.

5. Submit the ADR to the sandbox ADR registry and anchor it:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-01-ADR-GenesisPipeline.md \
     --out ./L-01/adr-anchor.json
   ```

**Pass criteria.**
- ADR is signed, anchored (field `anchor_tx_id` populated within 90 seconds), and retrievable.
- All five stages are correctly specified with gate mechanisms.
- Rollback path is documented for each stage.
- Regulatory anchor is correctly identified and mapped.

**Evidence artefact.** `L-01/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-02 -- BFTQuorum Topology Design (Architecture Exercise)

**Outcome mapping.** LO-VO-X-03 (Evaluate). **Duration.** 60 minutes.

**Objective.** Design a BFT quorum topology for a corridor requiring single-site-loss tolerance across
three geographic regions. Specify N, the quorum threshold, the fault-domain placement, and the expected
t_agg under the stated gossip latency. Produce a signed topology ADR.

**Candidate actions.**

1. Query the sandbox corridor's current BFT parameters:
   ```bash
   korecli validator-operations koremesh status \
     --corridor corridor:sandbox:validator-operations-x
   ```

2. Calculate the minimum N for single-site-loss tolerance with three fault domains.
   Show the calculation: âŒˆ2N/3âŒ‰+1 >= (N - âŒŠN/3âŒ‹ - 1) + 1.

3. Specify the fault-domain placement table (validator IDs, domain assignments, domain sizes).

4. Calculate t_agg for the chosen N with t_gossip = 80 ms (inter-continental sandbox latency).

5. Produce a topology ADR document and submit to the ADR registry:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-02-ADR-QuorumTopology.md \
     --out ./L-02/adr-anchor.json
   ```

6. Verify the quorum threshold in the sandbox:
   ```bash
   korecli validator-operations koremesh gossip topology \
     --corridor corridor:sandbox:validator-operations-x \
     --assert-threshold <computed_threshold>
   ```

**Pass criteria.**
- N is correctly computed; threshold correctly stated.
- Fault-domain placement satisfies single-site-loss tolerance (demonstrated mathematically).
- t_agg calculation is correct and within the corridor's finality SLO.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-02/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-03 -- ValidatorKeyHierarchy Architecture (Architecture Exercise)

**Outcome mapping.** LO-VO-X-02 (Create). **Duration.** 75 minutes.

**Objective.** Design the three-tier `ValidatorKeyHierarchy` for a corridor with two active data centres
and one offline sovereign vault. Specify the HSM class at each tier, the key rotation schedule, the
distribution mechanism for epoch keys, and the revocation path for each key level. Produce a signed
key management architecture ADR.

**Candidate actions.**

1. Inspect the current sandbox key configuration:
   ```bash
   korecli validator-operations korechain key-hierarchy \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA
   ```

2. Draft the three-tier architecture specification:
   - Root tier: HSM class, location, custodian quorum (M-of-N).
   - Epoch tier: HSM class, per-data-centre placement, rotation cadence.
   - Operational tier: HSM class, per-validator placement, rotation cadence.

3. Design the epoch-key pre-distribution window and the acknowledgement mechanism.

4. Specify the revocation path for each tier, including the recovery procedure for root key failure.

5. Map each design decision to the relevant MAS Notice PSN02 requirement.

6. Submit the key management ADR:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-03-ADR-KeyHierarchy.md \
     --out ./L-03/adr-anchor.json
   ```

**Pass criteria.**
- All three tiers correctly specified with FIPS 140-2 levels.
- Rotation cadences correctly stated.
- Revocation path complete for all tiers.
- MAS PSN02 mapping is explicit and correct.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-03/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-04 -- SlashingLedger and BondSlashSchedule Design (Architecture Exercise)

**Outcome mapping.** LO-VO-X-05 (Evaluate). **Duration.** 60 minutes.

**Objective.** Design the `SlashingLedger` offence taxonomy and `BondSlashSchedule` for a sovereign
settlement corridor. The design must be deterministic, auditable, and aligned with IOSCO Principles.
Produce a signed ADR with the taxonomy table, penalty calculations, and governance approval path.

**Candidate actions.**

1. Query the current sandbox slashing configuration:
   ```bash
   korecli validator-operations korechain slashing-ledger config \
     --corridor corridor:sandbox:validator-operations-x
   ```

2. Define the three-tier offence taxonomy (Minor, Major, Sovereign) with:
   - Detection mechanism for each tier.
   - Penalty in basis points.
   - Grace window (if any).
   - Evidence artefact format required for each tier.

3. Specify the `BondSlashSchedule` version identifier format and the governance path for schedule changes.

4. Verify that the taxonomy is consistent with the `DoubleSignGuard` detection window:
   ```bash
   korecli validator-operations koremesh double-sign config \
     --corridor corridor:sandbox:validator-operations-x
   ```

5. Submit the slashing design ADR:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-04-ADR-SlashingDesign.md \
     --out ./L-04/adr-anchor.json
   ```

**Pass criteria.**
- Three-tier taxonomy complete with deterministic penalty calculations.
- Detection mechanisms correctly mapped to named subsystems.
- IOSCO Principles mapping is explicit and correct.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-04/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-05 -- EpochRotation Design (Architecture Exercise)

**Outcome mapping.** LO-VO-X-04 (Create). **Duration.** 60 minutes.

**Objective.** Design the `EpochRotation` schedule and the epoch-boundary handover procedure for a
corridor with a 1-hour epoch duration. Specify the pre-distribution window, the key-handover overlap,
the commitment record contents, and the monitoring obligations. Produce a signed ADR.

**Candidate actions.**

1. Query the current sandbox epoch configuration:
   ```bash
   korecli validator-operations korechain_validators epoch current \
     --corridor corridor:sandbox:validator-operations-x
   ```

2. Calculate the pre-distribution window (10% of epoch = 6 minutes for 1-hour epoch).

3. Specify the epoch commitment record fields (validator-set hash, epoch sequence, checkpoint reference,
   threshold signature of outgoing quorum).

4. Design the key-handover overlap: the new operational key is provisioned one slot (6 seconds) before
   the boundary and both keys run in parallel for the overlap window.

5. Specify the monitoring obligation: the epoch-boundary log must record key-handover timing, and any
   `SafetyLivenessPair` violation must be escalated to Sentinel within 30 seconds.

6. Submit the epoch rotation ADR:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-05-ADR-EpochRotation.md \
     --out ./L-05/adr-anchor.json
   ```

**Pass criteria.**
- Pre-distribution window calculation is correct and referenced to epoch duration.
- Commitment record fields are complete and correctly specified.
- Overlap design prevents `SafetyLivenessPair` violation.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-05/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-06 -- Disaster Recovery Design (Architecture Exercise)

**Outcome mapping.** LO-VO-X-10 (Evaluate). **Duration.** 90 minutes.

**Objective.** Design the disaster recovery architecture for the validator network, covering all four
failure scenarios from the handbook (single-node, single-site, split quorum, total set loss). Produce
a DR plan document that specifies: the recovery path for each scenario; the `ConsensusReplay` invocation
procedure; the `CheckpointManifest` cadence; and the post-recovery evidence obligations.

**Candidate actions.**

1. Review the current sandbox `CheckpointManifest` history:
   ```bash
   korecli validator-operations korechain_validators checkpoint list \
     --corridor corridor:sandbox:validator-operations-x \
     --last 10
   ```

2. Identify the current checkpoint interval and verify it does not exceed the 24-epoch maximum.

3. Draft the DR plan covering all four failure scenarios with:
   - Trigger condition.
   - Recovery path (step by step).
   - Target RTO.
   - Evidence artefacts produced.

4. Specify the `ConsensusReplay` invocation procedure for the "total set loss" scenario:
   ```bash
   korecli validator-operations consensus-replay \
     --checkpoint-seq <last_seq> \
     --target-block <halt_height> \
     --evidence-store s3://sovereign-evidence/validator-ops/ \
     --verify-hash <manifest_hash> \
     --out ./L-06/replay-output/
   ```

5. Specify the quarterly DR test procedure and the evidence to be archived.

6. Submit the DR plan as an ADR:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-06-DR-Plan.md \
     --out ./L-06/adr-anchor.json
   ```

**Pass criteria.**
- All four failure scenarios are covered.
- `ConsensusReplay` invocation is correctly specified.
- `CheckpointManifest` cadence satisfies the 24-epoch maximum.
- Post-recovery evidence obligations are stated.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-06/adr-anchor.json` and `L-06/replay-output/replay-summary.json`.

---

### L-07 -- ValidatorDossier Lifecycle Design (Architecture Exercise)

**Outcome mapping.** LO-VO-X-08 (Evaluate). **Duration.** 45 minutes.

**Objective.** Design the `ValidatorDossier` lifecycle for the corridor, specifying: the dossier
contents for each legal-entity type; the review cadence; the staleness threshold; and the automatic-
suspension trigger. Map the design to MAS Notice PSN02 requirements.

**Candidate actions.**

1. Query the current dossier status for the sandbox validators:
   ```bash
   korecli validator-operations korechain dossier list \
     --corridor corridor:sandbox:validator-operations-x
   ```

2. Design the dossier contents table (fields, sources, verification methods) for:
   - Individual validators.
   - Legal entity validators.
   - Regulated institution validators.

3. Specify the review cadence (annual minimum; quarterly for high-value corridors).

4. Specify the staleness threshold and the automatic-suspension trigger (T+90 days without review).

5. Produce a dossier lifecycle specification document and submit:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-07-DossierLifecycle.md \
     --out ./L-07/adr-anchor.json
   ```

**Pass criteria.**
- Dossier contents table covers all three legal-entity types.
- Review cadence and staleness threshold are correctly specified.
- MAS PSN02 mapping is explicit.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-07/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-08 -- Capacity Modelling (Architecture Exercise)

**Outcome mapping.** LO-VO-X-14 (Create). **Duration.** 60 minutes.

**Objective.** Produce a capacity model for the validator network under the following load parameters:
peak transaction rate of 500 TPS; block interval of 6 seconds; N=10 validators; t_gossip = 80 ms.
The model must show: the expected t_agg at peak; the signature-verification throughput required per
validator; the `AttestationGossip` message volume per block; and the storage requirements for
seven years of `KoreChain` evidence records at peak load.

**Candidate actions.**

1. Calculate t_agg using the formula from the handbook:
   ```
   t_agg = t_gossip * ceil(log2(N)) + t_verify * (N - threshold + 1)
   ```
   With t_gossip=80 ms, N=10, t_verify=0.5 ms, threshold=7:
   t_agg = 80*4 + 0.5*4 = 322 ms.

2. Calculate signature-verification throughput per validator at peak:
   - Attestations per block = (N-1) * fanout = 9 * 4 = 36 messages per block.
   - At 500 TPS and 6-second block interval: 3000 transactions per block.
   - Signatures verified per second per validator = 36/6 = 6 sigs/s (well within RSA-4096 capacity).

3. Calculate `AttestationGossip` message volume per second:
   - Messages per block = N * fanout = 10 * 4 = 40 messages/block.
   - Messages per second = 40/6 = 6.7 messages/s per validator.

4. Estimate seven-year `KoreChain` storage:
   - Record size: approximately 1 KB per transaction.
   - Records per year: 500 * 86400 * 365 = ~15.8 billion.
   - Storage per year: ~15.8 TB.
   - Seven-year total: ~110 TB. Plus 3x replication = ~330 TB.

5. Produce a capacity model document and submit:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-08-CapacityModel.md \
     --out ./L-08/adr-anchor.json
   ```

**Pass criteria.**
- t_agg calculation is correct.
- Signature-verification throughput is correctly estimated.
- Gossip volume is correctly estimated.
- Seven-year storage is correctly estimated with replication.
- Document is signed, anchored, and retrievable.

**Evidence artefact.** `L-08/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-09 -- Validator Upgrade Strategy (Architecture Exercise)

**Outcome mapping.** LO-VO-X-01 / LO-VO-X-03 (Evaluate + Create). **Duration.** 60 minutes.

**Objective.** Design the protocol upgrade strategy for transitioning the validator network from
protocol version v2.4 to v2.5 across a 10-validator corridor. The strategy must use the
`GenesisPipeline` feature-flag gate and ensure that no epoch boundary is crossed with a split
protocol version. Produce a signed ADR.

**Candidate actions.**

1. Query the current protocol version in the sandbox corridor:
   ```bash
   korecli validator-operations korechain_validators epoch current \
     --corridor corridor:sandbox:validator-operations-x \
     --show-protocol-version
   ```

2. Draft the upgrade strategy covering:
   - Week N-2: Deploy v2.5 to all validators as inactive feature flag.
   - Week N-1: Submit governance proposal for activation at epoch E.
   - Collect threshold-signature approval (âŒˆ2*10/3âŒ‰+1 = 7 signatures required).
   - Pre-epoch boundary: Confirm all 10 validators have acknowledged the v2.5 deployment.
   - At epoch E boundary: `GenesisPipeline` stages the activation.
   - Validators not at v2.5 are marked SUSPENDED before the boundary.

3. Specify the rollback procedure if activation fails at the epoch boundary.

4. Define the post-upgrade validation: verify that the epoch E commitment record contains the v2.5
   protocol version hash.

5. Submit the upgrade strategy ADR:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-09-UpgradeStrategy.md \
     --out ./L-09/adr-anchor.json
   ```

**Pass criteria.**
- Feature-flag gate pattern is correctly specified.
- Threshold approval requirement is correctly calculated.
- Rollback procedure is complete.
- Post-upgrade validation is specified.
- ADR is signed, anchored, and retrievable.

**Evidence artefact.** `L-09/adr-anchor.json` with `anchor_tx_id` populated.

---

### L-10 -- Full Architecture Review (Synthesis Exercise)

**Outcome mapping.** LO-VO-X-01 through LO-VO-X-15. **Duration.** 90 minutes.

**Objective.** Conduct a full architecture review of the sandbox corridor's current design. Identify at
least three architectural gaps or risks. Produce a review report citing specific named subsystems,
failure modes, regulatory anchor gaps, and recommended remediation ADRs. The review report is the
primary evidence artefact for this exercise.

**Candidate actions.**

1. Collect the full corridor state:
   ```bash
   korecli validator-operations corridor audit \
     --corridor corridor:sandbox:validator-operations-x \
     --out ./L-10/corridor-audit.json
   ```

2. Review the audit output for the following categories:
   - Quorum topology adequacy (BIS Principles).
   - Key hierarchy currency (MAS PSN02).
   - Dossier currency (MAS PSN02).
   - Slashing schedule version and governance currency.
   - `CheckpointManifest` cadence and storage currency.
   - Anchor cadence compliance (15-minute maximum gap).
   - DR plan currency and last-tested date.

3. Identify at least three gaps or risks and document each with:
   - Named subsystem(s) affected.
   - Failure mode from the handbook matrix.
   - Regulatory anchor violated.
   - Recommended remediation ADR.

4. Produce the review report and submit:
   ```bash
   korecli adr submit \
     --corridor corridor:sandbox:validator-operations-x \
     --persona $CANDIDATE_PERSONA \
     --file ./L-10-ArchReview.md \
     --out ./L-10/adr-anchor.json
   ```

**Pass criteria.**
- At least three gaps identified with full documentation.
- Each gap cites the named subsystem, failure mode, and regulatory anchor correctly.
- Remediation ADRs are specifically recommended (not generic).
- Review report is signed, anchored, and retrievable.

**Evidence artefact.** `L-10/adr-anchor.json` and `L-10/corridor-audit.json`.

---

## 6. Advanced Exercises

### A-01 -- Emergency Quorum Reconstitution Simulation

**Prerequisites.** L-01 through L-06 completed. **Duration.** 120 minutes.

**Objective.** Simulate the sovereign emergency quorum reconstitution procedure against a sandbox
scenario in which four of ten validators are simultaneously unavailable (below quorum threshold of 7).
Produce: the Board-authorisation record; the cold-standby activation records; the `CheckpointManifest`
at the last final block; the `ConsensusReplay` output; and the post-reconstitution audit report.

Candidates must demonstrate that the reconstitution does not produce a `DoubleSignGuard` event (by
showing that the cold-standby validators have unique operational keys, not shared with the suspended
active validators).

**Pass criteria.** All five artefacts produced, signed, anchored, and retrievable. No `DoubleSignGuard`
alert on the Sentinel dashboard during the simulation.

---

### A-02 -- Cross-Corridor Compliance Architecture Review

**Prerequisites.** L-07 and L-10 completed. **Duration.** 90 minutes.

**Objective.** The sandbox contains two corridors: `corridor:sandbox:validator-operations-x` (primary)
and `corridor:sandbox:validator-operations-x:secondary`. Produce a comparative compliance architecture
review showing: the differences in quorum topology, key hierarchy, slashing schedule, and dossier
programme between the two corridors; the regulatory anchor gaps in each; and a consolidated remediation
plan. The review must map each gap to a specific ADR that would close it.

**Pass criteria.** Comparative review covers all four dimensions. At least two gaps per corridor are
identified. Remediation plan is actionable and regulatory-anchor-mapped. Review is signed, anchored.

---

### A-03 -- FinalityCertificate Consumer Verification Design

**Prerequisites.** L-01, L-02, L-09 completed. **Duration.** 60 minutes.

**Objective.** Design the external consumer verification path for `FinalityCertificate` records produced
by the corridor. The path must not require access to internal `KoreChain` state; must use the RSA-4096
LICK envelope for authenticity; and must satisfy IOSCO Principles requirements for finality certainty.
Produce a signed ADR with the verification algorithm, the consumer endpoint design, and the audit log
format for consumer verification events.

**Pass criteria.** Verification algorithm is complete and does not reference internal state. IOSCO
Principles mapping is explicit. ADR is signed, anchored, and retrievable.

---

## 7. Laboratory Invariants

The following invariants apply throughout all laboratory sessions. Violation of any invariant is a Bond
infraction and is escalated to the invigilator and, if persistent, to the Board of Examiners.

1. **Every produced artefact must be anchored within 90 seconds of signing.** The invigilator monitors
   the `anchor_pending` flag on the sandbox `KoreChain` for all candidate records.

2. **No artefact may be submitted without a valid LICK signature.** An unsigned submission is rejected
   by the gateway with HTTP 401 and a Sentinel `CASE_OPEN`.

3. **Evidence folders must be created before exercise commencement.** The path
   `/home/candidate/evidence/<exercise>/` must exist before the first korecli command is issued.

4. **No artefact may reference a concept from outside the track's namespace.** ADRs that introduce
   non-sovereign terminology without explicit cross-reference to a sovereign standard are returned for
   revision.

5. **All sandbox operations are traceable to the candidate's KoreID persona.** Sharing credentials
   between candidates is a Bond infraction.

6. **The 15-minute KoreChain anchor cadence must not be breached.** If the candidate's last anchor
   was more than 15 minutes ago, the next operation must begin with an anchor verification.

---

## 8. Submission and Evaluation Rubric

### 8.1 Submission requirements

Each exercise produces one or more evidence artefacts. The artefacts are submitted to the sandbox
ADR registry and anchored to the sandbox `KoreChain`. The submission reference (`anchor_tx_id`) is
recorded on the session Bond ledger as the exercise completion evidence.

All artefacts must be submitted before the session close (18:00 UTC). Late submissions are not accepted
without a Board-level extension granted before the session close.

### 8.2 Marking rubric

Each exercise is marked against the following criteria:

| Criterion | Description | Weight |
|---|---|---:|
| Correctness | Design decisions are technically correct and consistent with the handbook | 30% |
| Regulatory mapping | Each design decision is mapped to the correct regulatory anchor | 20% |
| Evidence completeness | All required evidence artefacts are produced, signed, and anchored | 20% |
| ADR quality | ADR structure (context, decision, consequences, regulatory alignment, evidence obligation) | 20% |
| Doctrinal alignment | Language, terminology, and framing are consistent with sovereign doctrine | 10% |

### 8.3 Aggregate laboratory grade

The laboratory component carries 40% of the credential assessment weight. The aggregate laboratory
grade is the mean of the marks for L-01 through L-10, with the highest advanced exercise score
added as a bonus (up to 5% above the aggregate). The minimum pass grade for the laboratory component
is 72%.

### 8.4 Bond infraction impact

Each Bond infraction during the laboratory session reduces the session's laboratory grade by 10
percentage points and is recorded on the Bond ledger. Two or more Bond infractions in a single session
result in a null grade for that session and require a Board-approved re-sit.

---

## 9. Quick Reference -- CLI Commands

| Task | Command |
|---|---|
| List active validators | `korecli validator-operations list --state ACTIVE` |
| Suspend a validator | `korecli validator-operations suspend --id <vali_id>` |
| Re-activate a validator | `korecli validator-operations activate --id <vali_id> --genesis-stage 5` |
| Query anchor status | `korecli anchor status --corridor-ref <ref>` |
| Force compaction | `korecli anchor compact --corridor-ref <ref> --force` |
| Rotate epoch key | `korecli epoch-key rotate --epoch <N>` |
| Invoke ConsensusReplay | `korecli validator-operations consensus-replay --checkpoint-seq <N> --target-block <B>` |
| Query DriftScore | `korecli observability drift-score --vali-id <vali_id> --epochs 24` |
| Produce SlashingLedger entry | `korecli slash record --vali-id <vali_id> --tier <1|2|3> --schedule-version <v>` |
| Export evidence record | `korecli evidence export --record-id <id> --format lick-signed-json` |
| Verify LICK signature | `korecli lick verify --token <token> --public-key <path>` |
| List CheckpointManifests | `korecli checkpoint list --corridor-ref <ref> --last 24` |
