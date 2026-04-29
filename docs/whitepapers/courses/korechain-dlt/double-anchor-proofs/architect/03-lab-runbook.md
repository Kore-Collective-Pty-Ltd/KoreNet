# KoreChain-DLT — Double Anchor & Proofs — Architect (KN-X-DLT-DAP) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Double Anchor & Proofs Architect credential (`KN-X-DLT-DAP`). The Architect laboratory is distinguished from lower-tier laboratories by its emphasis on design work: candidates are not merely asked to operate the corridor but to design, specify, review, and defend proof-infrastructure architectures. Every exercise requires a ratifiable artefact — an Architecture Decision Record, a topology specification, a compliance review, or a disaster recovery design — in addition to or in lieu of purely operational evidence.

The laboratory consists of a 15-item pre-flight checklist, ten primary architecture exercises (L-01 through L-10), three advanced exercises (AL-01 through AL-03) for progression preparation, a set of laboratory invariants that govern all sessions, and a submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes full handbook literacy at the relevant section depth; conceptual gaps are resolved by consulting the handbook, not by consulting the invigilator. The invigilator supervises Bond compliance, manages the evidence archive, and certifies submission artefacts. The invigilator does not explain architecture concepts.

This runbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks. Evidence requirements appear as numbered lists. Rubric criteria appear as tables.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact or a ratifiable design document.
8. **Bond of Honour.** Candidates are on Bond throughout all laboratory sessions. Any infraction is escalated immediately and unconditionally.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:double-anchor-proofs-x`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:double-anchor-proofs:x:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:double-anchor-proofs:x:<NNN>`
- Track entitlements: `entitlement:double-anchor-proofs:sandbox:x`
- Architecture design entitlement: `entitlement:double-anchor-proofs:sandbox:x:design`

### 3.3 Endpoint map

| Endpoint            | Host                                               |
|---------------------|----------------------------------------------------|
| Gateway             | `gw.sandbox.double-anchor-proofs.kore.net`         |
| KoreChain (write)   | internal via gateway                               |
| KoreChain (read)    | `chain.sandbox.double-anchor-proofs.kore.net`      |
| KoreChain.Validators| `validators.sandbox.double-anchor-proofs.kore.net` |
| Fabric.Data API     | `fabric.sandbox.double-anchor-proofs.kore.net`     |
| Observability       | `obs.sandbox.double-anchor-proofs.kore.net`        |
| ADR Registry        | `adr.sandbox.double-anchor-proofs.kore.net`        |
| Sentinel (read)     | internal via gateway                               |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Design artefacts (ADRs, topology specifications, review reports) are retained in the candidate's evidence archive and survive session reset.
- Operational evidence (anchor records, spans) is reset with the corridor state.

## 4. Pre-Flight Checklist

The following fifteen items must be completed and acknowledged before any exercise begins. The candidate records each item in the session log and the invigilator counter-signs on Bond.

1. Candidate handle issued and acknowledged in writing.
2. Workstation NTP-synchronised; clock drift confirmed under 100 ms.
3. Sovereign client SDK installed and verified at the programme-mandated version.
4. LICK key family provisioned; candidate signs a known test body and verifies the signature against `KoreChain` via the proof API.
5. KoreID persona certificate valid and visible in the entitlement endpoint; expiry confirmed beyond the session end date.
6. Track entitlements visible: `entitlement:double-anchor-proofs:sandbox:x`.
7. Architecture design entitlement visible: `entitlement:double-anchor-proofs:sandbox:x:design`.
8. Corridor manifest version recorded in the session log.
9. Sandbox gateway health check returns HTTP 200 on `/v1/health`.
10. Sandbox `KoreChain` health check returns HTTP 200 via gateway.
11. Sandbox `KoreChain.Validators` health check returns HTTP 200 on its status endpoint.
12. Sandbox `Fabric.Data` API health check returns HTTP 200 on its status endpoint.
13. Sandbox KoreChain reader reachable; last committed `MerkleRoot` within 15 minutes.
14. ADR Registry accessible; candidate confirms write access by creating a test ADR stub (deleted after confirmation).
15. Candidate recites Bond of Honour aloud; invigilator counter-signs the session log with timestamp.

## 5. Lab Exercises

### 5.1 L-01 — Double-Anchor Topology Design

**Outcome mapping.** LO-DAP-X-01, LO-DAP-X-07.

**Objective.** Design and document the double-anchor topology for a new production corridor. The candidate selects one of the four recognised topology options (A, B, C, or D from Handbook Section 5.1), justifies the selection against the sovereign pillars and the corridor's stated requirements, and produces a ratifiable topology specification document.

**Scenario input.** The candidate receives the following corridor requirements at session start:

- Asset class: regulated securities under Basel Committee treatment.
- Peak event throughput: 8,000 events per 15-minute window.
- Bilateral confirmation requirement: required for settlement events; not required for reporting events.
- Availability zone count: two zones available.
- Operational tolerance for anchor-pending state: maximum 2 minutes.

**Design deliverables.**

1. Topology selection with written justification (minimum 400 words).
2. A `DoubleAnchorReceipt` schema specification showing all fields, types, and constraints.
3. SLO specification for the corridor (write-path SLO and batch-compaction SLO).
4. A named failure mode that the topology selection guards against, with the guard mechanism described.
5. The topology document uploaded to the ADR Registry as a ratification-pending record.

**Sovereign commands.**

```bash
# Verify ADR Registry write access
korecli adr create-stub \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --title "L-01 Topology Design — Candidate $CANDIDATE_ID" \
  --out ./evidence/L-01/adr-stub.json

# Upload completed topology document
korecli adr submit \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --document ./evidence/L-01/topology-spec.md \
  --out ./evidence/L-01/adr-submission.json
```

**Pass criteria.**

- Topology selection is one of the four recognised options; selection is justified with reference to at least two sovereign pillars.
- SLO specification is consistent with the selected topology.
- Failure mode is correctly named and the guard mechanism is architecturally coherent.
- ADR Registry submission is accepted; `adr_status=PENDING_RATIFICATION`.
- Topology document is signed by the candidate and machine-verifiable.

**Failure branches.**

- Topology option not recognised → exercise fails; candidate must re-select from the recognised set.
- Justification under 400 words → partial credit only; full credit requires minimum word count.
- ADR Registry submission rejected → candidate investigates entitlement; retries with invigilator present.

**Evidentiary artefacts.**

- `topology-spec.md` — completed topology specification.
- `adr-submission.json` — ADR Registry submission confirmation with `adr_status=PENDING_RATIFICATION`.
- Session log entry acknowledging the exercise completion.

**Time budget.** 75 minutes.

---

### 5.2 L-02 — MerkleRoot Architecture and Root Commit Schedule Design

**Outcome mapping.** LO-DAP-X-02, LO-DAP-X-10.

**Objective.** Design the `MerkleRoot` construction and `RootCommitSchedule` configuration for the corridor specified in L-01. Produce an ADR for the root commit schedule interval, justifying the selected interval against the corridor's throughput requirements and the sovereign pillars.

**Design deliverables.**

1. A Merkle tree specification: hash function, domain separation scheme, arity, and leaf-set construction method.
2. A `RootCommitSchedule` configuration specification: interval, leaf accumulator bounds, and SLO implications.
3. A capacity calculation showing that the `KoreChain.Validators` re-derivation throughput is sufficient for the specified interval and peak leaf count.
4. An ADR (following the four-field format: Context, Options, Decision, Consequences) for the schedule interval selection.
5. The ADR uploaded to the ADR Registry as a ratification-pending record.

**Sovereign commands.**

```bash
# Query the sandbox HashChainLedger to count current leaf rate
korecli fabric-data ledger count \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --window 15m \
  --out ./evidence/L-02/leaf-rate.json

# Submit the ADR
korecli adr submit \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --document ./evidence/L-02/adr-root-commit-schedule.md \
  --out ./evidence/L-02/adr-submission.json
```

**Pass criteria.**

- Merkle tree specification correctly specifies SHA-256 with domain separation (0x00/0x01 prefixes).
- ADR follows the four-field format and references ADR-001 from the Handbook as a precedent.
- Capacity calculation is arithmetically correct and references the throughput figures from Handbook Section 5.7.
- ADR Registry submission accepted.

**Evidentiary artefacts.**

- `adr-root-commit-schedule.md` — completed ADR.
- `leaf-rate.json` — observed leaf rate from sandbox query.
- `adr-submission.json` — submission confirmation.

**Time budget.** 70 minutes.

---

### 5.3 L-03 — ChainWitness Quorum Specification

**Outcome mapping.** LO-DAP-X-08, LO-DAP-X-15.

**Objective.** Specify the `ChainWitness` quorum configuration for the corridor from L-01. Justify the selection from the recognised quorum configurations. Produce an ADR for the quorum threshold and document the availability zone distribution plan for the witness set.

**Design deliverables.**

1. Quorum configuration selection (Minimum, Standard, Elevated, or Maximum from Handbook Table 5.3).
2. Written justification for the selection, citing the corridor's regulatory classification and the failure tolerance requirement.
3. Availability zone distribution plan: for N registered witnesses, which zones host which witnesses.
4. ADR (four-field format) for the quorum configuration.
5. A named single-point-of-failure scenario that the distribution plan mitigates, with the mitigation mechanism described.

**Sovereign commands.**

```bash
# Query the sandbox validator to confirm current quorum configuration
korecli validators quorum-status \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-03/quorum-status.json

# Submit the quorum ADR
korecli adr submit \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --document ./evidence/L-03/adr-quorum.md \
  --out ./evidence/L-03/adr-submission.json
```

**Pass criteria.**

- Quorum configuration is one of the four recognised options; selection is justified with reference to the corridor's Basel Committee classification.
- Distribution plan specifies at least two availability zones for all configurations.
- Single-point-of-failure scenario is plausible and the mitigation is architecturally sound.
- ADR Registry submission accepted.

**Time budget.** 65 minutes.

---

### 5.4 L-04 — AnchorCompactor Capacity Planning

**Outcome mapping.** LO-DAP-X-07, LO-DAP-X-13.

**Objective.** Produce an `AnchorCompactor` capacity plan for the corridor from L-01, applying the capacity planning framework from Handbook Section 5.4. Determine the required compactor run interval and batch size for the specified peak throughput, and document the scale triggers.

**Design deliverables.**

1. Peak throughput analysis for the corridor: events per 5-minute window at peak load.
2. Compactor configuration selection: run interval and batch size, with justification.
3. Scale trigger table populated with values specific to the corridor.
4. An `AuditBundleEnvelope` schema extension proposal (if any) required by the corridor's Basel Committee obligations.
5. The capacity plan uploaded as a ratification-pending record to the ADR Registry.

**Sovereign commands.**

```bash
# Simulate a compaction cycle on the sandbox
korecli korechain compact \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --dry-run \
  --out ./evidence/L-04/compact-dry-run.json

# Query current queue depth
korecli korechain pending-queue-depth \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-04/queue-depth.json
```

**Pass criteria.**

- Peak throughput analysis uses the 8,000 events/15-minute figure from the L-01 scenario and derives the 5-minute equivalent.
- Compactor configuration is consistent with ADR-003 from the Handbook.
- Scale trigger table is complete (all four trigger conditions populated with corridor-specific values).
- Dry-run output is attached as evidence.

**Time budget.** 60 minutes.

---

### 5.5 L-05 — ProofRetentionPolicy Infrastructure Design

**Outcome mapping.** LO-DAP-X-05, LO-DAP-X-06.

**Objective.** Design the `ProofRetentionPolicy` and storage tier configuration for the corridor from L-01, applying the storage tier framework from Handbook Section 6.4. Produce a retention schedule and a partition plan for the `HashChainLedger`.

**Design deliverables.**

1. Retention schedule table: for each asset class carried by the corridor, the retention period and storage tier.
2. Storage tier plan: hot tier duration, warm tier duration, cold archive threshold.
3. `HashChainLedger` partition key selection and granularity justification.
4. A written description of the lifecycle management process for partition promotion from hot to warm.
5. The retention policy and partition plan uploaded to the ADR Registry.

**Sovereign commands.**

```bash
# Query current retention policy configuration on sandbox
korecli validators retention-policy \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/retention-policy.json

# Query partition layout on sandbox Fabric.Data
korecli fabric-data partition-list \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/partition-list.json
```

**Pass criteria.**

- Retention schedule specifies a minimum of seven years for all asset classes.
- Storage tier plan is consistent with ADR-004 from the Handbook.
- Partition plan is consistent with ADR-005 from the Handbook (composite corridor-month partitioning).
- Lifecycle management process is described with sufficient precision to be operationally executable.

**Time budget.** 65 minutes.

---

### 5.6 L-06 — HashChainLedger Integrity Architecture

**Outcome mapping.** LO-DAP-X-09.

**Objective.** Design the integrity verification architecture for the `HashChainLedger`. Specify the chain integrity check frequency, the check scope, the escalation path on a chain integrity failure, and the DR recovery procedure for a confirmed hash-chain break.

**Design deliverables.**

1. Chain integrity check specification: frequency, scope (full chain versus incremental), and expected duration.
2. A decision table for responses to chain integrity check results (pass, advisory, failure).
3. A DR recovery procedure for a hash-chain break: detection, containment, recovery, and post-recovery verification steps.
4. A NIST SP 800-107 compliance statement for the chain hash function.
5. All documents uploaded to the evidence archive and the compliance statement submitted to the ADR Registry.

**Sovereign commands.**

```bash
# Run a chain integrity check on the sandbox HashChainLedger
korecli fabric-data chain-integrity-check \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --scope incremental \
  --out ./evidence/L-06/integrity-check.json

# Query the integrity check history
korecli fabric-data chain-integrity-history \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --last 10 \
  --out ./evidence/L-06/integrity-history.json
```

**Pass criteria.**

- Integrity check frequency is specified as no less than once per `RootCommitSchedule` window.
- Decision table covers all three outcomes (pass, advisory, failure) with correct escalation paths.
- DR recovery procedure references the `ForensicReplayKit` as the first recovery tool.
- NIST SP 800-107 compliance statement correctly identifies SHA-256 and domain separation as the compliance mechanism.

**Time budget.** 60 minutes.

---

### 5.7 L-07 — Compliance Architecture Review

**Outcome mapping.** LO-DAP-X-03, LO-DAP-X-04, LO-DAP-X-05.

**Objective.** Conduct a systematic compliance architecture review of a provided corridor design specification, identifying any gaps against the five regulatory anchors of this track. The corridor specification is provided by the invigilator at session start and contains at least three deliberate compliance gaps.

**Review procedure.**

1. For each of the five regulatory anchors (ISO 20022, Basel Committee, NIST SP 800-107, RFC 6962, ISO/IEC 27037), review the provided specification against the obligations listed in Handbook Section 7.
2. For each gap identified, document: the obligation number, the gap description, the architectural remedy, and the evidence artefact that would demonstrate compliance.
3. Produce a gap analysis report in the prescribed format.
4. Submit the gap analysis to the ADR Registry as a compliance review record.

**Gap report format.**

Each gap entry must contain:
- Regulatory anchor identifier (e.g., `ISO-20022-7.1.1`)
- Gap description (clear statement of what is absent or incorrect in the provided specification)
- Architectural remedy (the design change required)
- Evidence artefact (the specific artefact that would prove the remedy is in place)
- Severity classification: Critical (blocks corridor admission), Major (must be remediated within 30 days), Minor (best practice)

**Sovereign commands.**

```bash
# Download the provided corridor specification for review
korecli adr fetch \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --adr-id $PROVIDED_SPEC_ADR_ID \
  --out ./evidence/L-07/provided-spec.md

# Submit the gap analysis
korecli adr submit \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --document ./evidence/L-07/gap-analysis.md \
  --type compliance-review \
  --out ./evidence/L-07/submission.json
```

**Pass criteria.**

- All three deliberate gaps are identified.
- No false positives (gaps reported that are not actual gaps).
- Each gap entry is complete (all five required fields populated).
- At least one Critical gap is correctly classified as Critical.
- Submission accepted by ADR Registry.

**Time budget.** 80 minutes.

---

### 5.8 L-08 — Disaster Recovery Design for DoubleAnchorReceipt Loss

**Outcome mapping.** LO-DAP-X-01, LO-DAP-X-09, LO-DAP-X-14.

**Objective.** Design a disaster recovery plan for the scenario in which a regional outage causes `DoubleAnchorReceipt` records to be unverifiable from the primary data store. The plan must apply the DR design principles from Handbook Section 5.5 and must specify RPO, RTO, and recovery verification.

**Scenario.** The primary PostgreSQL (Fabric.Data) instance in Region A is unavailable due to a storage failure. Approximately 12 hours of `HashChainLedger` writes are potentially affected. KoreChain anchors for the period are intact on the chain. The secondary region (Region B) replica has an RPO of 20 minutes.

**Design deliverables.**

1. Impact assessment: how many `DoubleAnchorReceipt` records are potentially unverifiable?
2. Recovery sequencing: the precise steps, in order, to recover proof verifiability.
3. `ForensicReplayKit` invocation plan: commands, expected output, and verification criteria.
4. RPO and RTO declaration for this scenario.
5. Post-recovery verification procedure: how does the candidate confirm that all affected receipts are now verifiable?
6. A regulatory notification requirement analysis: which regulatory anchors require notification, within what window, and to whom?

**Sovereign commands.**

```bash
# Query KoreChain for anchor records in the affected time window
korecli korechain evidence-range \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --from "2026-04-28T06:00:00Z" \
  --to "2026-04-28T18:00:00Z" \
  --out ./evidence/L-08/chain-anchors.json

# Initiate a ForensicReplayKit replay for a sample leaf
korecli validators replay \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --leaf-id $SAMPLE_LEAF_ID \
  --out ./evidence/L-08/replay-result.json
```

**Pass criteria.**

- Impact assessment correctly identifies the RPO gap (20 minutes of records not on the Region B replica).
- Recovery sequencing references the `ForensicReplayKit` as the primary recovery tool for the RPO gap.
- RPO is correctly declared as 20 minutes (the replica lag); RTO is specified with an estimate based on replay throughput.
- Regulatory notification analysis correctly identifies Basel Committee and ISO/IEC 27037 as requiring notification.

**Time budget.** 85 minutes.

---

### 5.9 L-09 — Cross-Module Integration Architecture Review

**Outcome mapping.** LO-DAP-X-11, LO-DAP-X-12.

**Objective.** Review a provided cross-module integration architecture document for the three anchor modules, applying the integration principles from Handbook Section 5.6. Identify any integration anti-patterns, missing failure-handling paths, or API surface gaps.

**Review criteria.** The candidate reviews the provided architecture against the following specific checks:

1. Is the `KoreChain` → `KoreChain.Validators` notification path asynchronous with appropriate queuing?
2. Is the `KoreChain.Validators` → PostgreSQL (Fabric.Data) re-derivation path synchronous with a defined SLO?
3. Is the `PostgreSQL (Fabric.Data)` → `KoreChain` anchor request path correctly configured to fall back to the compactor queue?
4. Is the `ProofPortal` read path decoupled from the chain API (no chain calls in the read path)?
5. Are failure handling paths documented for all three inter-module communication channels?
6. Is the separation-of-duties invariant (KoreChain and KoreChain.Validators on separate infrastructure) explicitly stated and verifiable?

**Deliverables.**

1. A structured review report addressing each of the six checks.
2. For each failed check, a proposed remediation.
3. An overall architecture assessment: Approved, Conditionally Approved (listing conditions), or Rejected (listing critical defects).
4. Submission to the ADR Registry as an integration review record.

**Time budget.** 70 minutes.

---

### 5.10 L-10 — Architecture Decision Record Production: ForensicReplayKit Deployment

**Outcome mapping.** LO-DAP-X-14.

**Objective.** Produce a complete, ratification-ready Architecture Decision Record for the `ForensicReplayKit` deployment architecture. The ADR must follow the canonical four-field format, compare at least two deployment options, and justify the selected option with reference to the corridor's RTO requirement and the regulatory anchors.

**Scenario input.** The corridor from L-01 has an RTO of 60 minutes for proof-availability restoration after a primary-region failure. The `ForensicReplayKit` must be deployed in a manner that supports this RTO.

**ADR contents required.**

- **Context.** The scenario requiring the `ForensicReplayKit`, its role in the DR plan, and the RTO constraint.
- **Options considered.** At least two deployment options: for example, (a) co-located with the primary Fabric.Data instance versus (b) deployed in the secondary region with a replica `HashChainLedger` connection.
- **Decision.** The selected option with explicit justification.
- **Consequences.** The positive and negative consequences of the decision, including the RTO impact, the operational overhead, and the compliance implications.

**Sovereign commands.**

```bash
# Submit the ForensicReplayKit deployment ADR
korecli adr submit \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --document ./evidence/L-10/adr-forensic-replay.md \
  --type deployment-adr \
  --out ./evidence/L-10/adr-submission.json

# Verify the ADR is in PENDING_RATIFICATION status
korecli adr status \
  --corridor corridor:sandbox:double-anchor-proofs-x \
  --persona $CANDIDATE_PERSONA \
  --adr-id $(cat ./evidence/L-10/adr-submission.json | jq -r .adr_id) \
  --out ./evidence/L-10/adr-status.json
```

**Pass criteria.**

- ADR follows the canonical four-field format exactly.
- At least two deployment options are compared with an analysis of their RTO impact.
- The selected option is justified with reference to the 60-minute RTO and at least one regulatory anchor.
- ADR Registry submission accepted with `adr_status=PENDING_RATIFICATION`.

**Time budget.** 75 minutes.

---

## 6. Advanced Exercises

### 6.1 AL-01 — Full Corridor Architecture Design

**Outcome mapping.** LO-DAP-X-01 through LO-DAP-X-15 (all).

**Objective.** Produce a complete corridor architecture design document covering all components of the double-anchor proof infrastructure for a new sovereign corridor. The design must be of sufficient quality to be submitted for Lead Faculty ratification.

**Scenario input.** A new corridor is being established for cross-border settlement of regulated securities between two sovereign zones. The corridor must satisfy all five regulatory anchors. Peak throughput is 25,000 events per 15-minute window. Bilateral confirmation is required for all settlement events. The corridor must achieve the Elevated quorum classification.

**Design deliverables.**

1. Topology selection and justification (one of the four recognised options).
2. `MerkleRoot` construction specification and `RootCommitSchedule` ADR.
3. `ChainWitness` quorum configuration and witness distribution plan.
4. `AnchorCompactor` capacity plan with scale triggers.
5. `ProofRetentionPolicy` and storage tier plan.
6. `HashChainLedger` partition design.
7. Cross-module integration architecture diagram (in table form, not graphical).
8. DR design covering all five DR principles from Handbook Section 5.5.
9. Compliance architecture mapping for all five regulatory anchors.
10. A complete set of ADRs (one per major decision) submitted to the ADR Registry.

**Pass criteria.** All ten deliverables complete. At least six ADRs submitted. No Critical compliance gaps in the compliance mapping. DR design declares RPO and RTO. Overall design submitted to the ADR Registry as a `FULL_CORRIDOR_DESIGN` record.

**Time budget.** Full session (3 hours).

---

### 6.2 AL-02 — Regulatory Compliance Architecture Peer Review

**Outcome mapping.** LO-DAP-X-03, LO-DAP-X-05, LO-DAP-X-06, LO-DAP-X-12.

**Objective.** Conduct a full regulatory compliance architecture review of a peer candidate's L-01 design (or an invigilator-provided design if the cohort is single-candidate). Produce a formal review report that could be submitted to the Board of Examiners as an examiner's finding.

**Review procedure.**

1. Obtain the peer's topology specification from the ADR Registry.
2. Review the specification against all compliance obligations in Handbook Section 7 (all five regulatory anchors, all obligations).
3. Produce a structured review report with: executive summary, per-anchor compliance findings, gap analysis, and an overall compliance verdict.
4. Submit the review report to the ADR Registry as a peer-review record linked to the original ADR.

**Distinction criterion.** A Distinction-level review identifies at least one compliance gap that the original candidate did not identify as a risk, explains its regulatory significance with reference to the specific standard, and proposes a remediation that is architecturally sound and consistent with the Handbook.

**Time budget.** Full session (3 hours).

---

### 6.3 AL-03 — Disaster Recovery Simulation

**Outcome mapping.** LO-DAP-X-01, LO-DAP-X-09, LO-DAP-X-14.

**Objective.** Execute a simulated disaster recovery exercise on the sandbox corridor. The invigilator introduces a controlled failure (the nature of which is disclosed at session start) and the candidate executes the DR plan produced in L-08, adapted as necessary to the specific failure introduced.

**Simulation procedure.**

1. The invigilator introduces the controlled failure at the session start and records the failure time.
2. The candidate detects the failure via the observability dashboard and opens a Sentinel case.
3. The candidate executes the DR plan: impact assessment, recovery sequencing, `ForensicReplayKit` invocation, and post-recovery verification.
4. The candidate declares the corridor as recovered and submits the incident record to the ADR Registry.
5. The invigilator confirms the recovery and closes the Sentinel case.

**Measured metrics.**

| Metric                              | Target               |
|-------------------------------------|----------------------|
| Detection time (failure to Sentinel case) | Under 5 minutes     |
| Impact assessment completion        | Under 15 minutes     |
| ForensicReplayKit invocation start  | Under 20 minutes     |
| Post-recovery verification complete | Under RTO declared in L-08 |
| Regulatory notification produced    | Within 24 hours      |

**Pass criteria.** All five steps completed within the time budget. Post-recovery verification confirms all affected receipts are verifiable. Incident record is complete and signed.

**Time budget.** Full session (3 hours).

---

## 7. Laboratory Invariants

The following invariants govern all laboratory sessions. Violation of any invariant is a Bond infraction.

1. **All design artefacts are signed.** No evidence artefact (topology specification, ADR, review report, DR plan) is submitted unsigned. The candidate's LICK key family is the signing mechanism.
2. **All ADRs follow the four-field format.** Any ADR that does not include Context, Options, Decision, and Consequences is returned for revision before acceptance.
3. **No assertion without artefact.** A claim in a design document must be supported by a referenced artefact, calculation, or standard citation. Unsupported assertions are graded at zero.
4. **Regulatory anchors are cited by name.** Generic references to "regulations" or "compliance requirements" are not acceptable. The specific standard (e.g., "ISO/IEC 27037, Obligation 7.5.2") must be cited.
5. **Bond of Honour governs all review work.** When conducting a peer review (AL-02), the candidate does not communicate with the peer during the review session. All findings are documented in the formal review report.
6. **Session log is the evidence of record.** The session log records every exercise start, every submission, and every invigilator acknowledgement. A submission without a corresponding session log entry is not accepted.
7. **ADR Registry is the artefact archive.** All design artefacts are submitted to the ADR Registry as the canonical archive. Local copies in `/home/candidate/evidence/` are working copies only.

## 8. Submission and Evaluation Rubric

### 8.1 Per-exercise rubric

| Criterion                                      | Marks available | Notes                                                    |
|------------------------------------------------|-----------------|----------------------------------------------------------|
| Design deliverables complete and correctly structured | 10        | All required deliverables present and in correct format  |
| Sovereign pillar references correct and relevant      | 5         | Each pillar cited must be genuinely applicable           |
| Regulatory anchor citations precise                   | 5         | Obligation number and standard name required             |
| ADR Registry submission accepted                      | 5         | Must reach `PENDING_RATIFICATION` status                 |
| Evidence artefacts signed and machine-verifiable      | 5         | Unsigned artefacts receive zero for this criterion       |
| **Total per primary exercise**                        | **30**    |                                                          |

### 8.2 Advanced exercise rubric

| Criterion                                      | Marks available | Notes                                                    |
|------------------------------------------------|-----------------|----------------------------------------------------------|
| Completeness of all design deliverables               | 20        | Proportional credit for partially complete sets          |
| Architectural coherence (no internal contradictions)  | 20        | All ADRs must be mutually consistent                     |
| Regulatory compliance coverage (all five anchors)     | 20        | One anchor missed: -4; two missed: -12; three: fail gate |
| DR design quality (RPO, RTO, recovery sequence)       | 20        | RPO/RTO must be quantified, not stated as "fast"         |
| Ratifiability (could be submitted to Board)           | 20        | Assessed by invigilator against Handbook standard        |
| **Total per advanced exercise**                       | **100**   |                                                          |

### 8.3 Laboratory grade contribution

The laboratory component contributes 30% of the total credential assessment. The laboratory grade is the arithmetic mean of: (a) all ten primary exercise scores (weighted equally) and (b) the best two of three advanced exercise scores.

A candidate who scores below 50% on any three or more primary exercises must repeat those exercises in the supplementary session before the laboratory grade is finalised.
