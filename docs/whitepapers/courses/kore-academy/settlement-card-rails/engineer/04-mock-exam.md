# Kore Academy — Settlement, Card & Rails — Engineer (KN-E-SCR) — Mock Examination

## 1. Abstract

The Engineer mock tests system design, hardening judgment, route and fee
correctness, token safety, finality engineering, and dispute tooling.

## 2. Sovereign Pillars

1. Design precision.
2. PCI and message integrity.
3. Tariff-aware failover.
4. Explicit finality.
5. Attributable postmortems.

## 3. Examination Instructions

Closed-book, 3 hours, 200 marks with heavier scenario and artefact weighting.

Candidates should answer with explicit design reasoning. Marks are awarded for
showing how a redesign preserves message truth, fee truth, finality clarity,
boundary discipline, and postmortem legibility under failure.

Candidates lose marks when they diagnose correctly but never name the proving
test or the rollback note. At engineer tier, hardening without validation is an
incomplete answer.

## 4. Section A — Short Answers

Twenty-five questions on wire design, token boundaries, settlement-window
controls, failover algorithms, finality services, and dispute tooling.

Sample short-answer themes include:

1. Why source-message truth outranks dashboard status.
2. How failover must remain tariff-aware.
3. Why token boundaries are also evidence boundaries.
4. Why finality services must remain state-exact.
5. Why dispute chronology is an engineering concern.

## 5. Section B — Scenario Questions

Ten scenarios covering weak message linkage, route-cost concealment, finality
ambiguity, PAN contamination, balance drift, and thin dispute evidence systems.

Candidates should state the root defect, redesign principle, proving test, and
rollback path for each scenario.

### 5.1 Extended scenario additions

Higher-mark answers should also:

1. Name the single disqualifying defect first.
2. State the evidence surface that will prove the redesign.
3. Explain the hidden fee, finality, or evidence harm if the defect persists.

## 6. Section C — Artefact Inspection

Five inspections: weak regression test, bad fee logic, malformed finality
certificate, poor token-boundary audit, and thin postmortem.

For each artefact, candidates should explain whether the defect is structural,
evidentiary, or both.

## 7. Section D — Doctrinal Essays

1. Why source message truth is an engineering responsibility.
2. Why failover must remain tariff-aware.
3. Why explicit finality is a constitutional engineering concern.

### 7.1 Extended Essay Option

4. Why dispute tooling quality determines whether sovereign payment claims can
	survive hostile review.

## 8. Marking Matrix

| Section | Marks |
|---|---:|
| A | 50 |
| B | 80 |
| C | 30 |
| D | 40 |

## 9. Oral Follow-Up Bank

Examiners may ask candidates to:

1. Identify the disqualifying defect in one sentence.
2. Name the exact proving test needed after redesign.
3. Explain the route or fee harm hidden by a weak design.
4. Distinguish processing success from finality truth.
5. State the rollback path if the redesign fails under load.

## 10. Appeals Doctrine

Engineering appeals must identify a misread design or artefact argument.

## 11. Marking Guidance

Top scripts read like usable engineering review notes. They reject weak designs
cleanly, define the hardening principle, and specify exactly what test or trace
would prove the redesign works.

## 12. Closing Statement

The Engineer written paper rewards candidates who can diagnose and redesign the
payments plane coherently.