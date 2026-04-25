# Kore Academy — Ledger, Chain & Bridge — Engineer (KN-E-LCB) — Case Scenarios

## 1. Abstract

These cases require Engineer candidates to defend corrective design decisions
for chain and bridge evidence failures.

## 2. Sovereign Pillars

1. Diagnose root cause.
2. Redesign for replayability.
3. Preserve governance boundaries.
4. Justify hardening choices.

## 3. Case Defence Format

Read, design, defend, and answer Board-style challenges.

The panel should require a complete engineering defence: decisive defect,
hardening principle, proving test, residual risk, and rollback path. A
candidate who only describes the failure has not completed the Engineer task.

## 4. Cases

### 4.1 LCB-E-01 — Nondeterministic Replay After Partial Receipt-Index Lag

Scenario: a replay run succeeds sometimes and diverges at other times because a
receipt-index gap is being patched implicitly rather than handled structurally.

Model defence: redesign replay packaging so ordered evidence remains
deterministic even when receipt indexing is partially delayed or restored.

### 4.2 LCB-E-02 — Observer Topology Too Centralised for Corridor Policy

Scenario: the observer mesh performs well operationally but is too concentrated
to support treaty or corridor independence expectations.

Model defence: redesign observer placement and brokering so independence is
structural and route-aware instead of socially assumed.

### 4.3 LCB-E-03 — Quorum Certificate Accepted from Stale Membership Data

Scenario: a certificate is technically well-formed but was issued against
membership data that had not propagated fully across the corridor.

Model defence: harden membership freshness and certificate validation so stale
legitimacy becomes impossible or explicitly flagged.

### 4.4 LCB-E-04 — Bridge Attestation Path Loses Custody Linkage Under Retry

Scenario: a bridge attestation can be retried and recovered, but the custody
continuity that explains the path later is no longer durable.

Model defence: rebuild the evidence path so retry and recovery preserve custody
linkage and later reviewability.

### 4.5 LCB-E-05 — Exclusion-Proof Service Allows Cross-Route Leakage

Scenario: an exclusion-proof path can answer correctly in one route while using
scope that should never have been visible outside another route boundary.

Model defence: restore scope handling as a route-pure control and prove the
boundary with regression tests.

### 4.6 LCB-E-06 — Slashing Evidence Is Incomplete After Validator Outage

Scenario: the corridor can describe the outage, but the evidence required to
support later slashing review is incomplete or unordered.

Model defence: redesign the evidence pipeline so slashing review remains
governable after outage and delayed propagation.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The single disqualifying design defect.
2. The hardening principle rather than the patch alone.
3. The proving test that confirms the redesign.
4. The replay, route, or custody harm if the defect persists.
5. The rollback path if the hardening fails in production.

## 6. Composite Drill

Present a combined failure where replay is nondeterministic, membership is
stale, and bridge recovery weakens custody linkage. Candidates must prioritise
the first structural defect and then describe the sequencing of the remaining
fixes.

## 7. Panel Notes

Reward coherent design remediation and penalise patches that do not preserve
deterministic auditability.

Top marks go to candidates who defend why their design survives hostile review,
not only why it appears plausible during a friendly demonstration.

## 8. Evidentiary Recording

Each viva record should preserve the defect named, the hardening principle, the
proving test proposed, the residual risk identified, and the rollback path if
the redesign fails.

## 9. Closing Statement

The Engineer viva tests whether the candidate can repair sovereign memory
systems rather than merely describe their failure.