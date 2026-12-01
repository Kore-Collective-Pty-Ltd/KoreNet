# Kore Academy — Master Architect Capstone — Assessor & Instructor Guide

## 1. Role of the Board of Examiners

The capstone is assessed by a standing Board of Examiners, not by course
faculty. Composition per defence:

- Chair — Sovereign Auditor credential or equivalent seniority.
- Two domain examiners — Architect-tier, covering the candidate's scenario
  families.
- One adversarial examiner — assigned to probe seams and failure reasoning.
- One recording secretary — produces the scored record for the credential
  file.

A Board member with any supervisory relationship to the candidate recuses.

## 2. Assessment Structure

| Component | Weight | Assessed by |
|---|---|---|
| Design dossier | 30% | Two examiners independently, reconciled |
| Evidence slice | 30% | Evidence auditor + one examiner re-run |
| Board defence | 40% | Full Board, scored live |

Pass ≥75; distinction ≥90. Any single component below 40% of its weight
caps the total at 74 regardless of other scores — the credential certifies
a whole architect, not a strong dossier with a weak defence.

## 3. Dossier Marking Guide

Independent marking on four axes:

- **Completeness** (25%): all mandatory sections, all topic domains touched.
- **Correctness** (30%): doctrine accuracy — fail-closed, gating, evidence
  ordering. Mark against AGENTS.md and the module registry, not opinion.
- **Evidence discipline** (25%): registry citations resolve; truth states
  quoted honestly; no unverifiable claims.
- **Judgement** (20%): trade-offs are explicit, costed, and defensible.

Divergence >10 points between markers → Chair arbitrates with both markers
present.

## 4. Evidence-Slice Audit

Before the defence, the evidence auditor must:

1. Re-run the slice from the candidate's runbook, cold.
2. Verify the `manifest.json` hashes against the submitted artefacts.
3. Confirm sandbox isolation: no production hosts, keys, or counterparties
   in any artefact — check configs, not assertions.
4. Confirm the slice cannot move value — review the execution path for
   financial-execution capability.
5. Write a one-page audit note (PASS / PASS-WITH-COMMENTS / FAIL) that
   becomes part of the credential record.

A FAIL on isolation or value-movement checks terminates the candidacy
regardless of other marks.

## 5. Defence Conduct

- Keep to the segment timings; a defence that runs over rewards stamina,
  not architecture.
- The adversarial examiner leads the failure and seam rounds. Their job is
  to find the claim the candidate hoped would not be tested.
- Live evidence retrieval is mandatory in the evidence round — ask for a
  specific artefact, not "tell me about your evidence".
- Scoring is done individually before deliberation; the Chair normalises.
- The scored record (per-question marks + notes) is filed to the candidate's
  credential record via korecert.

## 6. Remediation Design

Failed candidates receive a remediation plan, not just a score:

- **Dossier <40% weight**: 8-week revision cycle; same Board on re-defence.
- **Slice <40% weight**: return to Station guidance; new evidence pack
  required.
- **Defence <40% weight**: two additional mock boards with faculty
  observers before re-defence.
- Evidence violations: no remediation — re-nomination required.

Passed components persist 12 months; a candidate re-defends only the failed
components within that window.

## 7. Integrity Safeguards

- Examiners must not coach candidates they will assess; a faculty mentor
  and an examiner are different people.
- Mock-board questions may be reused; live-board injections must not be
  shared with candidates in advance.
- All records (dossier, manifest hashes, re-run logs, scored sheets) are
  retained for 7 years as audit evidence.
- Appeals: to the Chair of a *different* capstone board, on process grounds
  only — never on doctrine.

## 8. Scheduling and Logistics

- Mock boards: self-scheduled, faculty observer recommended.
- Live boards: monthly windows; dossier + evidence audit must clear 10
  working days before the defence slot.
- Remote defence permitted with camera-on and a second invigilation feed.
- Results: Board communicates within 5 working days; credential issuance
  via korecert with LICK-stamped record and anchoring.
