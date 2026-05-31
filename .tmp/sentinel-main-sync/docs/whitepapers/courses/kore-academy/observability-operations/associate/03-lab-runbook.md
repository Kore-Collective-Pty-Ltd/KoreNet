# Kore Academy — Observability & Operations — Associate (KN-A-OPS) — Lab Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of
the Observability & Operations Associate credential. It defines the sandbox
topology, pre-flight checks, ten ordered exercises, advanced progression drills,
laboratory invariants, incident doctrine, and the submission rubric. Candidates
use the runbook to perform bounded UV review, drift inspection, runbook
handling, go-live packet review, and incident evidence assembly.

## 2. Sovereign Pillars

1. Every lab action must leave attributable evidence.
2. UV must be tied back to named sources.
3. Drift must be recorded with its source vector, not summarised vaguely.
4. Go-live review must remain section-specific.
5. Runbooks must remain signed and scoped.
6. Incident chronology must survive handover.
7. Revert handling may be inspected but not improvised.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on `corridor:sandbox:ka-ops-a`, isolated from production but
backed by real-shaped OmniView, KorePulse, Quest, KORS.GoLive, and operations-
lane Hummingbird services.

### 3.2 Issued handles

- KoreID persona: `persona:kn:sandbox:ka-ops-a:candidate-<NNN>`
- LICK key family: `lick-family:sandbox:ka-ops-a:<NNN>`
- Evidence workspace: `C:\Sandbox\KA-OPS-A\candidate-<NNN>`
- Evidence directory: `C:\Sandbox\KA-OPS-A\evidence\<exercise>`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| OmniView | `omniview.sandbox.ka-ops-a.kore.net` |
| KorePulse | `pulse.sandbox.ka-ops-a.kore.net` |
| Quest | `quest.sandbox.ka-ops-a.kore.net` |
| KORS.GoLive | `golive.sandbox.ka-ops-a.kore.net` |
| Hummingbird ops lane | `hummingbird.sandbox.ka-ops-a.kore.net` |

### 3.4 Port map

- 443 TLS 1.3 only
- No plaintext listener is permitted

### 3.5 Reset discipline

The corridor resets daily at 18:00 UTC. Evidence bundles persist across reset;
working files do not. Invigilator-triggered resets require an incident note and
preserve all submitted artefacts to that point.

## 4. Pre-Flight Checklist

1. Candidate persona certificate is valid.
2. Workstation clock drift is below 100 ms.
3. Sandbox client profile loads without error.
4. OmniView responds.
5. KorePulse responds.
6. Quest responds.
7. KORS.GoLive packet list responds.
8. Hummingbird ops endpoint responds.
9. Evidence directory exists for the current exercise.
10. Candidate has read the exercise objective aloud.
11. Invigilator countersigns the candidate's Bond reaffirmation.
12. Prior exercise evidence has been sealed.
13. No active sandbox incident banner is displayed.
14. Candidate can state KORS.GoLive has 19 sections.
15. Candidate can define drift without prompting.

## 5. Lab Exercises

### 5.1 L-01 — Read a UV event

Outcome mapping: `LO-OPS-A-01`, `LO-OPS-A-06`.

Objective: retrieve a UV event, identify source system and freshness, and record
why the event is trustworthy or stale.

### 5.2 L-02 — Inspect a drift score

Outcome mapping: `LO-OPS-A-02`, `LO-OPS-A-15`.

Objective: inspect `DriftScore`, identify the contributing layers, and record
the correct investigative posture.

### 5.3 L-03 — Review a runbook envelope

Outcome mapping: `LO-OPS-A-04`, `LO-OPS-A-05`.

Objective: inspect a `RunbookEnvelope`, identify operator, scope, and witnesses,
and state whether it is fit for lawful use.

### 5.4 L-04 — Read an alert rule

Outcome mapping: `LO-OPS-A-07`, `LO-OPS-A-15`.

Objective: inspect a `PrometheusAlertRule`, identify the severity and escalation
surface, and record the ownership context.

### 5.5 L-05 — Inspect a Quest mission

Outcome mapping: `LO-OPS-A-10`, `LO-OPS-A-15`.

Objective: inspect `QuestLedger`, identify mission chronology and gaps, and
record whether the mission is closure-ready.

### 5.6 L-06 — Review a KORS.GoLive packet

Outcome mapping: `LO-OPS-A-03`, `LO-OPS-A-15`.

Objective: inspect a go-live packet, identify incomplete sections, and state why
activation must pause.

### 5.7 L-07 — Review an incident dossier

Outcome mapping: `LO-OPS-A-09`, `LO-OPS-A-15`.

Objective: inspect an `IncidentDossier`, identify missing evidence or sign-off,
and state whether the dossier is closure-ready.

### 5.8 L-08 — Inspect revert evidence

Outcome mapping: `LO-OPS-A-11`, `LO-OPS-A-15`.

Objective: inspect a `RevertQuorum` preparation pack and identify whether the
record is sufficient even to consider reversal.

### 5.9 L-09 — Review a chaos exercise result

Outcome mapping: `LO-OPS-A-12`, `LO-OPS-A-15`.

Objective: inspect a `ChaosExerciseKit` result and identify whether declared UV
invariants held.

### 5.10 L-10 — Assemble the operations evidence envelope

Outcome mapping: `LO-OPS-A-15`.

Objective: compile the course evidence envelope containing UV, drift, runbook,
Quest, go-live, and incident references.

## 6. Advanced Exercises

Associate candidates read but do not sit the following unless authorised for
Practitioner preparation:

1. Multi-signal drift incident with conflicting telemetry.
2. KORS.GoLive packet with hidden observability defect.
3. Revert pressure under active mission backlog.

## 7. Laboratory Invariants

1. Every exercise must preserve source-system identity.
2. Drift must be recorded with all cited contributing layers.
3. Runbooks must retain operator and witness context.
4. Go-live review must preserve section references.
5. Incident and mission chronology must remain attributable.
6. Invigilator countersignature is required at exercise close.

## 8. Incident Doctrine

If the corridor misbehaves, the candidate pauses immediately, captures the last
healthy identifier set, records timestamp and endpoint, and alerts the
invigilator. No candidate is permitted to improvise a go-live approval or
revert decision outside the runbook.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Source-truth interpretation | 20% |
| Drift and telemetry reading | 20% |
| Runbook and mission discipline | 20% |
| Go-live and incident review | 20% |
| Evidence packaging | 20% |

## 10. References

1. Handbook sections 4 through 9
2. Academy lab operating doctrine
3. Bond of Honour reaffirmation script

## 11. Closing Statement

The laboratory trains the candidate's hands and eyes to read sovereign
operations evidence correctly. The Associate who completes it can inspect UV,
drift, runbook, mission, go-live, and incident artefacts without confusing
dashboard comfort for operational truth.