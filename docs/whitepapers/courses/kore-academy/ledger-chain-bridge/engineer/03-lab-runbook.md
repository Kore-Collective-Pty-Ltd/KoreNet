# Kore Academy — Ledger, Chain & Bridge — Engineer (KN-E-LCB) — Lab Runbook

## 1. Abstract

The Engineer lab requires candidates to design, test, and defend hardening work
across proof services, replay systems, quorum review, and bridge evidence.

## 2. Sovereign Pillars

1. Design for replay.
2. Design for isolation.
3. Design for attributable recovery.
4. Test before asserting resilience.
5. Record hardening rationale.

## 3. Laboratory Objective

The laboratory objective is to prove that the candidate can strengthen proof,
replay, quorum, and bridge evidence systems without weakening determinism,
route purity, or custody continuity. The lab should reveal whether the design
survives challenge, not merely whether it succeeds once.

## 4. Corridor Topology

Sandbox corridor: `corridor:sandbox:ka-lcb-e` with engineering entitlements on
proof, replay, observer simulation, and non-production validator test surfaces.

## 5. Pre-Flight Checklist

1. Practitioner dossier reviewed.
2. Engineering sandbox profile loaded.
3. Proof-service test harness ready.
4. Replay toolchain ready.
5. Observer simulator reachable.
6. Validator test registry loaded.
7. Time sync verified.
8. Test evidence directory created.
9. Bond reaffirmed.
10. Failure-injection plan acknowledged.
11. Rollback note prepared.
12. Existing checkpoint baseline captured.
13. Route map loaded.
14. Lab rubric read aloud.
15. Invigilator approves exercise order.

### 5.1 Baseline discipline

Before beginning, the candidate should state:

1. Which evidence surface outranks all summaries in the lab.
2. What proving test is required for a hardening claim.
3. How route purity and custody continuity will be checked after change.
4. What rollback path applies if replay fidelity degrades.

## 6. Lab Exercises

### 6.1 LCB-E-L01 — Design and test a checkpoint freshness alert

Objective: prevent stale checkpoint state from masquerading as current proof
availability.

Evidence required: prior failure mode, alert logic, proving test, residual-risk
note.

### 6.2 LCB-E-L02 — Simulate quorum-signature propagation lag and diagnose impact

Objective: show how stale membership truth affects certificate legitimacy and
why the design must surface the risk explicitly.

Evidence required: propagation lag case, certificate analysis, classification of
governance harm.

### 6.3 LCB-E-L03 — Build an inclusion-proof regression test

Objective: prove that inclusion proofs remain reproducible under degraded index
or route conditions.

Evidence required: failing test case, corrected behavior, lineage to decisive
evidence.

### 6.4 LCB-E-L04 — Build an exclusion-proof scope regression test

Objective: preserve scope correctness so exclusion proofs do not leak across
routes or treaty boundaries.

Evidence required: scope defect description, corrected test, route-purity note.

### 6.5 LCB-E-L05 — Harden replay packaging around a sequence gap

Objective: keep replay deterministic even when event sequences are incomplete,
delayed, or partially recovered.

Evidence required: replay gap case, hardened packaging path, proof of ordered
reproducibility.

### 6.6 LCB-E-L06 — Refactor a bridge attestation evidence path in sandbox

Objective: preserve custody continuity and evidence routing through retry and
bridge recovery logic.

Evidence required: prior weak path, corrected design, custody-link proof.

### 6.7 Exercise completion standard

Each completed exercise should end with:

1. The design defect or hardening goal.
2. The decisive evidence surface.
3. The proving test.
4. The rollback or containment plan.

## 7. Advanced Exercises

### 7.1 Multi-route anchor-policy design

Candidates should defend how anchor policy stays route-pure where corridor rules
diverge or external reviewers demand different proof expectations.

### 7.2 Quorum-key rotation under load

Candidates should show how membership truth remains current enough that a valid
certificate cannot quietly become stale-legitimate.

### 7.3 Deterministic replay after partial receipt-index failure

Candidates should explain how replay remains reproducible even when receipt
indexing is only partially restored.

## 8. Laboratory Invariants

Every change must remain reproducible, rollbackable, route-pure, and attributable.

No experiment may improve a summary surface by weakening source lineage,
deterministic replay, or custody continuity.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Design quality | 20% |
| Test rigor | 20% |
| Replay fidelity | 20% |
| Route / custody correctness | 20% |
| Postmortem quality | 20% |

### 9.1 Automatic fail conditions

Automatic failure applies where a candidate:

1. Asserts hardening without a proving test.
2. Allows route leakage across proof scope.
3. Weakens custody continuity during bridge recovery.
4. Improves a dashboard while weakening replay determinism.
5. Produces a postmortem without attributable action ownership.

## 10. Incident Doctrine

When a hardening experiment degrades evidence quality, the candidate must stop,
revert, capture before/after states, and open an engineering incident note.

## 11. References

Engineer handbook, Practitioner artefacts, Academy engineering standards.

## 12. Closing Statement

The Engineer lab proves that a candidate can not only identify failure but shape
and test durable corrections.