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

1. Read a `Pacs008Envelope` and identify required settlement references.
2. Read `Mt103Framing` and identify field-76 doctrine implications.
3. Inspect a `CoverPaymentChain` and identify customer-payment linkage.
4. Review a `CardAuthorisation` using token-safe handling only.
5. Verify a `SettlementWindow` and determine cutoff posture.
6. Inspect a `RailFailoverPlan` and record tariff effects.
7. Reconcile `NostroPosition` against `VostroLedger`.
8. Review `SettlementFinality` evidence.
9. Inspect a `ChargebackDossier` for forensic sufficiency.
10. Assemble the final settlement evidence envelope.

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

## 11. Closing Statement

The laboratory trains the candidate to handle real payment artefacts without
breaching PCI boundaries or inventing settlement truth. The Associate who
completes it can read and package sovereign rail evidence cleanly.