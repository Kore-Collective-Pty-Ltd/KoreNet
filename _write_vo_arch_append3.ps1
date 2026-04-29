# Third append pass: 02 (+27), 04 (+6), 05 (+29)

$append02c = @'

---

## 17. Examination Readiness Summary

The Architect credential (`KN-X-DLT-VO`, Reference `KN-CM-DLT-VO-X-001`) is awarded to candidates
who demonstrate sovereign-level mastery of validator operations architecture. The examination tests
this mastery across four sections: knowledge recall (Section A), applied architectural judgement
(Section B), evidence inspection (Section C), and integrated doctrine (Section D).

The mark scheme rewards precision. A candidate who correctly names a regulatory anchor but
attributes the wrong principle fails that criterion. A candidate who correctly computes the BFT
threshold but states the wrong minimum N for a production corridor fails that criterion. Sovereign
infrastructure does not tolerate approximation; neither does the examination.

Candidates are advised that the Bond of Honour applies in the examination room. Every regulatory
citation is an attestation. Every evidence record specification is a commitment. The Bond is not
a formality; it is the sovereign doctrine in miniature, applied to the candidate themselves.

A candidate who achieves 140/200 with no section below 50% and no outstanding MAJOR Bond
infraction is awarded the credential. The credential is held for life subject to annual renewal.
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md" -Value $append02c -Encoding UTF8
Write-Host "02-handbook.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md').Count) lines"

$append04c = @'

---

## 9. Credential Award Criteria

The credential is awarded where all of the following are satisfied:
- Written examination total: at least 140 out of 200 marks.
- No section below 50% of available marks.
- No outstanding MAJOR Bond infraction at the date of award.
- All summative milestones submitted (ADR-1, ADR-2, lab runbook, case scenarios).
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\04-mock-exam.md" -Value $append04c -Encoding UTF8
Write-Host "04-mock-exam.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\04-mock-exam.md').Count) lines"

$append05c = @'

---

## 11. Scenario Design Principles

The case scenarios in this module were designed according to the following principles, which are
published here to assist future scenario authors in maintaining consistency.

1. Every active case must be rooted in a failure mode from the Failure-Mode Matrix (Handbook, §10).
2. Every active case must engage at least one regulatory anchor. Cases C-01, C-08, and C-10 engage
   multiple anchors to reflect the cross-regulator nature of sovereign corridor governance.
3. The model defence path for every active case must be expressible entirely in terms of the fifteen
   track concepts and the five regulatory anchors. No case should require domain knowledge outside
   the sovereign doctrine as defined in the Architect Handbook.
4. The rubric for each active case must allocate marks to all four criteria: diagnosis steps,
   regulatory grounding, evidence record specification, and risk mitigation design. No criterion
   may receive more than 35% of the total marks for that case.
5. Panel questions must be at Bloom Taxonomy levels 5 (Evaluation) or 6 (Creation). Questions at
   levels 1-4 are not permitted in the panel discussion.
6. Self-study cases may be less prescriptive but must still be solvable using sovereign doctrine
   alone. A self-study case that requires external regulatory knowledge not in the Architect Handbook
   is not a valid sovereign case scenario.
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md" -Value $append05c -Encoding UTF8
Write-Host "05-case-scenarios.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md').Count) lines"
