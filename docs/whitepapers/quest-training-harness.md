# QU.E.S.T. Training Harness — Sovereign Operator Readiness Programme

**Publication.** KN-WP-026 · Adjacent · Command & Control
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![QU.E.S.T. Training Harness — sovereign hero plate](assets/heroes/quest-training-harness.png)

> *The quorum is trained before it is armed.*

## 1. Abstract

The QU.E.S.T. Training Harness is the sovereign operator readiness
programme of the Kore Nation. It is the mechanism by which a
candidate operator earns the right to sit at General Benjii's
quorum table; it is the system of record for every operator's
readiness attestations; and it is the gate that the KORS.GoLive
arming authority consults before accepting a candidate's signature
on a live-fire authorisation.

The harness is intent-anchored. Every readiness exercise is a
signed, attested, decision-log-committed run-through of the
canonical five-phase campaign lifecycle (Plan → Authorise →
Execute → Observe → After-Action), augmented with two
cross-cutting doctrinal guards (rehearsal-before-live-fire,
intent-authority-non-delegable). A candidate operator is
100%-trained when, and only when, every scenario in the
canonical catalogue has a valid, signed attestation under their
KoreID.

## 2. Sovereign Pillars

| Pillar | Doctrine |
|---|---|
| Canonical Scenarios | Seven scenarios covering the full lifecycle |
| Shadow-Mode Drives | Every scenario runs against shadow, never live |
| Signed Attestations | Every attestation LICK-signed and KoreChain-anchored |
| 100% Coverage Gate | Live-fire arming requires full coverage |
| Attestation Expiry | Attestations time-decay; ongoing re-certification |
| Audit-Anchored Reporting | Quorum sees every candidate's live coverage |

## 3. Scope & Positioning

**The QU.E.S.T. Training Harness is** the canonical readiness
programme for the sovereign operator quorum of the Kore Nation.
The table below names what it owns.

| Dimension | Statement |
|---|---|
| Owned surface | Scenario catalogue, attestation store, coverage reporter |
| Primary flow | Run-Scenario → Exercise-Assertions → Record-Attestation → Commit-To-Decision-Log |
| Upstream dependencies | QU.E.S.T., KoreID, LICK, KoreChain |
| Downstream consumers | KORS.GoLive arming authority, QU.E.S.T. readiness scoreboard |
| Regulatory classification | ISO 22301, NIST SP 800-61, FFIEC |

**The QU.E.S.T. Training Harness is not** any of the following:

- Not a tutorial or onboarding surface. It is a compliance-grade programme that gates sovereign arming authority.
- Not a simulator. Its runs are signed attestations, not throwaway exercises.
- Not a substitute for the quorum's own review. The quorum still votes on every candidate's admission; the harness provides the evidence.

## 4. Architectural Foundations

### 4.1 Scenario Catalogue

**Role.** Canonical, versioned list of training scenarios.

The catalogue ships seven scenarios as of this publication,
covering the five campaign-lifecycle phases plus two
cross-cutting doctrinal guards. The catalogue is defined in
`Quest.Module/Services/QuestTrainingHarness.cs` and is the sole
source of truth; any addition or removal requires a signed
quorum amendment and a versioned release of the harness.

### 4.2 Training Context

**Role.** Bundles the candidate operator, the shadow campaign
id, and the attesting quorum member for each harness invocation.

Every `RunScenarioAsync` and `RunAllAsync` call takes a
`TrainingContext` so the call site is fully auditable. The
attesting quorum member's identity is carried alongside the
candidate's identity in every attestation record.

### 4.3 Assertion Runner

**Role.** Exercises the doctrinal assertions for each scenario.

Each scenario declares a short list of assertions (three per
scenario in the current catalogue). The runner evaluates each
assertion against the shadow campaign context and records the
result alongside the attestation.

### 4.4 Attestation Store

**Role.** Records every attestation produced by the harness.

The harness caches attestations in-process for unit test
determinism; production deployments bind the store to the
KoreChain decision log via `IQuestTrainingAttestationStore`,
so every attestation is double-anchored (Postgres + KoreChain)
and queryable by corridor, persona and candidate.

### 4.5 Coverage Reporter

**Role.** Reports 100% readiness coverage per candidate operator.

`GetCoverageAsync(candidateId)` walks the canonical scenario list,
matches every scenario against a valid (signed, not-expired)
Passed attestation, and returns a `CoverageReport` naming the
missing scenarios. The KORS.GoLive arming authority consults this
reporter before accepting a candidate's signature on a live-fire
authorisation.

### 4.6 Attestation Expiry

**Role.** Time-decays attestations so readiness is kept current.

Every attestation carries an expiry window (default 90 days).
Expired attestations no longer count toward coverage. Candidates
must re-run scenarios before expiry to preserve their 100%
coverage posture.

## 5. Canonical Scenarios

| Scenario ID | Phase | Purpose |
|---|---|---|
| `plan.shadow-campaign-authoring` | Plan | Author a campaign and submit for quorum review |
| `authorise.quorum-convene` | Authorise | Convene quorum, collect signatures, commit intent |
| `authorise.rehearsal-gate` | Authorise | Enforce rehearsal-before-live-fire gate |
| `execute.arm-corridor` | Execute | Arm a live-fire corridor via KORS.GoLive |
| `observe.sentinel-attestation` | Observe | Reconcile Sentinel evidence with QUEST intent |
| `after-action.sign-attestation` | After-Action | Sign and commit the after-action attestation |
| `cross.intent-authority-non-delegable` | Cross-Cutting | Prove sovereign-commander signature is non-delegable |

Every scenario declares the doctrinal assertions it exercises;
the assertions are carried in the attestation record so later
audit can reconstruct exactly which doctrine was tested.

## 6. Coverage Metrics

A candidate is **100%-trained** when, for every scenario in the
canonical catalogue:

1. there exists an attestation under the candidate's KoreID,
2. with `Result = Passed`,
3. whose `ValidUntil` is still in the future,
4. whose signature verifies under LICK,
5. whose decision-log entry is committed to KoreChain,
6. where the attesting quorum member's identity is live,
7. and the scenario version matches the catalogue version.

The coverage reporter enforces conditions (1) through (3) in
process; conditions (4) through (7) are enforced by the
KORS.GoLive arming authority at the point of arming.

## 7. Doctrine Updates

Any change to the canonical scenario catalogue — adding a
scenario, removing a scenario, editing a doctrinal assertion —
is a sovereign act. Such a change requires:

1. A pull request against the harness on the KoreNet main line.
2. A sovereign operator quorum review with signatures.
3. A bumped harness version committed to KoreChain.
4. A re-attestation window during which existing candidates must re-run against the new catalogue.

No scenario is silently edited; no assertion is silently removed.

## 8. Interoperation With QU.E.S.T.

The harness is an ancillary module to QU.E.S.T.:

- It publishes attestation events on the `quest-decision-log` and `quest-campaign-events` topics via the Common.Fabric event bus.
- It subscribes to the QU.E.S.T. campaign-lifecycle events so scenario runs can be sequenced against real campaign activity in the shadow environment.
- It surfaces coverage state to the QU.E.S.T. readiness scoreboard so the operator quorum always sees live candidate coverage.

## 9. Failure Modes & Fail-Closed Posture

| Failure | Harness Response |
|---|---|
| Attestation store unreachable | Harness fails-closed; no scenario records |
| LICK signer unavailable | Attestations remain un-signed; coverage blocked |
| KoreChain anchor unreachable | Attestation recorded locally, anchor retried, arming authority fails-closed until anchor confirmed |
| Scenario catalogue version mismatch | Harness refuses to run; operator alerted |
| Candidate KoreID revoked | All prior attestations invalidated |

## 10. Closing Doctrine

The QU.E.S.T. Training Harness is the floor under the sovereign
operator quorum. Before a signature counts at General Benjii's
table, its author must have earned the right to sign; the
harness is the evidence of that right. It is not a gate that
can be bypassed; it is the gate that makes the quorum possible.
