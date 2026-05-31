# Kore Academy — Settlement, Card & Rails — Associate (KN-A-SCR) — Lab Runbook

## 1. Abstract

This runbook governs the laboratory component for the Settlement, Card & Rails
Associate credential. It defines sandbox topology, pre-flight controls, ten
ordered exercises, invariants, and the evidence rubric for wire, card,
settlement, correspondent, and dispute tasks.

## 2. Sovereign Pillars

1. Every lab action must preserve rail evidence.
2. PAN material must never escape the PCI boundary.
3. Cutoff logic must be stated explicitly.
4. Failover decisions must remain reviewable.
5. Correspondent balances require bilateral reading.
6. Finality must be evidenced, not inferred.
7. Chargeback packages must remain forensic.

## 3. Corridor Topology

Candidates work in `corridor:sandbox:ka-scr-a`, backed by real-shaped
`KoreSettlement`, `KoreCard`, `RailSync`, `KoreBridge`, and sovereign rails
services. Evidence directories are provisioned under
`C:\Sandbox\KA-SCR-A\evidence\<exercise>`.

The lab objective is to teach candidates to read wire, card, settlement, and
dispute artefacts without inventing facts or breaching the PCI boundary.

## 4. Pre-Flight Checklist

1. Candidate persona certificate is valid.
2. Workstation clock drift is below 100 ms.
3. Sandbox client profile loads.
4. RailSync endpoint responds.
5. KoreCard endpoint responds.
6. KoreSettlement endpoint responds.
7. KoreBridge endpoint responds.
8. Evidence directory exists.
9. Bond reaffirmation is countersigned.
10. No raw PAN export path is open.
11. Corridor fee matrix is loaded.
12. Settlement cutoff table is loaded.
13. Correspondent view is reachable.
14. Prior exercise evidence is sealed.
15. Candidate can define settlement finality.

## 5. Lab Exercises

### 5.1 SCR-A-L01 — Read a `Pacs008Envelope`

Objective: identify the settlement references that make the message usable.

Evidence required: message identifier, linkage note, settlement reference list.

### 5.2 SCR-A-L02 — Review `Mt103Framing`

Objective: explain field-76 doctrine and the limits of narrative comfort.

Evidence required: framing excerpt, doctrine note, insufficiency or sufficiency call.

### 5.3 SCR-A-L03 — Inspect a `CoverPaymentChain`

Objective: identify whether customer-payment linkage remains provable.

Evidence required: chain reference, linkage note, evidence conclusion.

### 5.4 SCR-A-L04 — Review a `CardAuthorisation`

Objective: handle card evidence without crossing the PCI boundary.

Evidence required: token reference, authorisation posture, PCI-boundary note.

### 5.5 SCR-A-L05 — Verify a `SettlementWindow`

Objective: determine the correct cutoff posture.

Evidence required: window identifier, timing note, settlement posture.

### 5.6 SCR-A-L06 — Inspect a `RailFailoverPlan`

Objective: record route and tariff consequences of alternate routing.

Evidence required: primary route, failover route, tariff consequence note.

### 5.7 SCR-A-L07 — Reconcile `NostroPosition` against `VostroLedger`

Objective: read both correspondent views before calling the case aligned.

Evidence required: nostro note, vostro note, reconciliation conclusion.

### 5.8 SCR-A-L08 — Review `SettlementFinality` evidence

Objective: distinguish finality from mere processing progress.

Evidence required: finality artefact, status comparison, conclusion.

### 5.9 SCR-A-L09 — Inspect a `ChargebackDossier`

Objective: test dispute sufficiency without relying on emotion or narrative.

Evidence required: dossier reference, missing-or-present proof list, conclusion.

### 5.10 SCR-A-L10 — Assemble the final settlement evidence envelope

Objective: package the required evidence cleanly and completely.

Evidence required: assembled envelope, index note, submission summary.

### 5.11 Exercise completion standard

Each exercise should end with:

1. The named governing artefact.
2. The decisive timing, route, or boundary issue.
3. The correct sufficiency conclusion.
4. The minimum retained evidence.

## 6. Advanced Exercises

Associate candidates read but do not sit advanced corridor drills unless placed
into Practitioner preparation:

1. Multi-rail failover during cutoff compression.
2. Chargeback escalation with weak authentication evidence.
3. RTGS and CBDC mixed-corridor settlement review.

## 7. Laboratory Invariants

1. Raw PAN must never appear in submissions.
2. Wire references must remain reproducible.
3. Cutoff statements must cite the relevant window.
4. Correspondent review must preserve both nostro and vostro views.
5. Finality claims must cite a finality artefact.
6. Invigilator countersignature is required at close.

## 8. Incident Doctrine

If the corridor misbehaves, the candidate pauses, records the last successful
message or token reference, timestamps the event, and alerts the invigilator.
No candidate may improvise tariff changes, dispute outcomes, or finality claims.

Candidates should also stop if a packet would require raw PAN handling to answer
the question; the correct response is to flag the PCI problem, not work around
it.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Wire and routing interpretation | 20% |
| Card-boundary discipline | 20% |
| Settlement and cutoff review | 20% |
| Reconciliation and finality review | 20% |
| Evidence packaging | 20% |

## 10. References

1. Handbook sections 4 through 9
2. Academy sandbox doctrine
3. Bond reaffirmation script

### 10.1 Automatic fail conditions

Automatic failure should be considered where the candidate:

1. Exposes or relies on raw PAN material.
2. Calls a post-cutoff event timely without evidence.
3. Treats one correspondent view as complete truth.
4. Claims finality from dashboard summary alone.
5. Ignores fee consequences during failover.

## 11. Closing Statement

The laboratory trains the candidate to handle real payment artefacts without
breaching PCI boundaries or inventing settlement truth. The Associate who
completes it can read and package sovereign rail evidence cleanly.