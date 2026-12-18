# Kore Academy — Compliance, Enforcement & Sovereignty — Associate (KN-A-CES) — Lab Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of
the Compliance, Enforcement & Sovereignty Associate credential. It defines the
sandbox topology, pre-flight checks, ten ordered exercises, advanced
progression drills, laboratory invariants, incident doctrine, and the submission
rubric. Candidates use the runbook to perform bounded screening, case review,
freeze inspection, and evidence assembly against a faculty-controlled corridor.

## 2. Sovereign Pillars

1. Every lab action must leave attributable evidence.
2. Screening results must be linked to case state before conclusions are drawn.
3. Freeze and lift handling may be rehearsed but not improvised.
4. Behavioural signals must be recorded with their baseline context.
5. Travel-rule incompleteness is a pause condition.
6. Jurisdiction boundaries must be checked before corridor progression.
7. The Bond of Honour governs the whole lab corridor.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on `corridor:sandbox:ka-ces-a`, isolated from production but
backed by real-shaped Sentinel, Hummingbird, GBCC, and compliance-lane
KorePulse services.

### 3.2 Issued handles

- KoreID persona: `persona:kn:sandbox:ka-ces-a:candidate-<NNN>`
- LICK key family: `lick-family:sandbox:ka-ces-a:<NNN>`
- Evidence workspace: `C:\Sandbox\KA-CES-A\candidate-<NNN>`
- Evidence directory: `C:\Sandbox\KA-CES-A\evidence\<exercise>`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.ka-ces-a.kore.net` |
| Sentinel | `sentinel.sandbox.ka-ces-a.kore.net` |
| Hummingbird | `hummingbird.sandbox.ka-ces-a.kore.net` |
| GBCC | `gbcc.sandbox.ka-ces-a.kore.net` |
| KorePulse | `pulse.sandbox.ka-ces-a.kore.net` |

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
4. LICK signing test succeeds.
5. Sentinel evaluation endpoint responds.
6. Hummingbird baseline endpoint responds.
7. GBCC posture endpoint responds.
8. KorePulse compliance dashboard loads.
9. Evidence directory exists for the current exercise.
10. Candidate has read the exercise objective aloud.
11. Invigilator countersigns the candidate's Bond reaffirmation.
12. Prior exercise evidence has been sealed.
13. No active sandbox incident banner is displayed.
14. Candidate can name `FROZEN = 12` without prompting.
15. Candidate can distinguish `TransactionState` from `SentinelState`.

## 5. Lab Exercises

### 5.1 L-01 — Read a Sentinel case

Outcome mapping: `LO-CES-A-01`, `LO-CES-A-02`, `LO-CES-A-12`.

Objective: retrieve a Sentinel case, identify its `TransactionState`,
`SentinelState`, and case chronology, and capture the evidence needed to explain
the current posture.

### 5.2 L-02 — Inspect a behavioural anomaly

Outcome mapping: `LO-CES-A-04`, `LO-CES-A-13`.

Objective: inspect a `HummingbirdSniff`, identify the baseline context, and
record why the sniff is not yet a verdict.

### 5.3 L-03 — Review a sanctions-screening result

Outcome mapping: `LO-CES-A-06`, `LO-CES-A-15`.

Objective: inspect a sanctions result, identify the match rationale, and package
the evidence without overstating the hit.

### 5.4 L-04 — Review a PEP case

Outcome mapping: `LO-CES-A-07`, `LO-CES-A-15`.

Objective: review `PEPScoring`, identify enhanced-due-diligence implications,
and record the correct escalation posture.

### 5.5 L-05 — Validate a travel-rule payload

Outcome mapping: `LO-CES-A-08`, `LO-CES-A-15`.

Objective: inspect `TravelRulePayload`, identify missing fields, and state why
movement must pause.

### 5.6 L-06 — Inspect a freeze order

Outcome mapping: `LO-CES-A-02`, `LO-CES-A-09`.

Objective: retrieve a `FreezeOrder`, identify the basis of action, and verify
that the case chronology and ledger references are intact.

### 5.7 L-07 — Review a lift package

Outcome mapping: `LO-CES-A-09`, `LO-CES-A-15`.

Objective: inspect a `LiftAuthorisation` request and identify whether the
attributable authority chain is complete.

### 5.8 L-08 — Apply a GBCC boundary check

Outcome mapping: `LO-CES-A-05`, `LO-CES-A-15`.

Objective: inspect `GBCCFilter` output, identify the jurisdiction rule in play,
and record the resulting pause or routing posture.

### 5.9 L-09 — Prepare an STR evidence pack

Outcome mapping: `LO-CES-A-10`, `LO-CES-A-12`, `LO-CES-A-15`.

Objective: assemble a compact `STRArtefact` dossier from provided source
artefacts and chronology notes.

### 5.10 L-10 — Assemble the full evidence envelope

Outcome mapping: `LO-CES-A-15`.

Objective: compile the course evidence envelope containing screening results,
case chronology, freeze or lift references, and reporting material.

## 6. Advanced Exercises

Associate candidates read but do not sit the following unless authorised for
Practitioner preparation:

1. Multi-signal escalation case with Hummingbird and sanctions conflict.
2. Boundary-driven freeze with external-authority review.
3. Attestation review against a backlog of unresolved compliance cases.

## 7. Laboratory Invariants

1. Every exercise must preserve chronology.
2. No candidate may invent authority not present in the dossier.
3. Behavioural signals must retain their baseline context.
4. Travel-rule payloads must include explicit completeness status.
5. Freeze and lift records must be attributable.
6. Invigilator countersignature is required at exercise close.

## 8. Incident Doctrine

If the corridor misbehaves, the candidate pauses immediately, captures the last
healthy identifier set, records timestamp and endpoint, and alerts the
invigilator. No candidate is permitted to improvise a freeze, lift, or boundary
decision outside the runbook.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| State interpretation | 20% |
| Screening and payload reading | 20% |
| Freeze/lift reasoning | 20% |
| Chronology discipline | 20% |
| Evidence packaging | 20% |

## 10. References

1. Handbook sections 4 through 9
2. Academy lab operating doctrine
3. Bond of Honour reaffirmation script

## 11. Closing Statement

The laboratory trains the candidate's hands and eyes to read sovereign
enforcement evidence correctly. The Associate who completes it can inspect
screening results, state transitions, freeze or lift packages, and reporting
bundles without confusing signal, state, and authority.