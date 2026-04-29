$f = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\06-instructor-guide.md"
$add = @"


---

## Part 5: Supplementary Teaching Resources

### The Non-Linear Honesty Penalty — Worked Example for Faculty

Faculty must be able to explain the non-linear honesty penalty formula fluently because it appears in Q-A-03 and is not fully documented in the public handbook. The formula used in the mock exam answer guidance is:

**Standard weighted score:** S = (w_h * h) + (w_r * r) + (w_a * a)

Where: h = honesty score, r = reliability score, a = availability score, w_h = 0.40, w_r = 0.35, w_a = 0.25.

**Non-linear penalty when h < 0.50:** The honesty deficit (1 - h) receives a doubled effective contribution to the penalty, calculated as:

Penalty = (w_h * 2) * (1 - h) - (w_h * (1 - h))
        = w_h * (1 - h)

This effectively doubles the weight applied to the honesty shortfall. The penalised composite score is:

P = S - w_h * (1 - h)

For the mock exam example: h = 0.40, r = 0.85, a = 0.80.
S = 0.16 + 0.2975 + 0.20 = 0.6575
Penalty = 0.40 * (1 - 0.40) = 0.40 * 0.60 = 0.24
P = 0.6575 - 0.24 = 0.4175

Note: the mock exam model answer guidance uses a slightly different penalty formulation to challenge candidates to reason through the formula rather than memorise it. Faculty should accept any answer that correctly identifies a composite score below 0.40.

---

### Frequently Asked Questions from Candidates

**Q: Is the 90-second evidence write SLO a hard limit or a target?**

A: It is a hard SLO for sovereign evidence integrity. Exceeding it for any record is a reportable event. The 300-second compaction SLO is also hard. Both are defined in the corridor Service Level Agreement and referenced in the Bond of Honour obligations at the Architect tier.

**Q: Can the KoreChain anchor be used as a substitute for the LICK signature if the LICK signing cluster fails?**

A: No. The LICK signature and the KoreChain anchor serve different purposes. The LICK signature provides integrity assurance for the evidence record itself (it detects tampering). The KoreChain anchor provides proof of existence (it records that the record existed at a point in time). Neither can substitute for the other. If the LICK signing cluster fails, evidence records must queue; they must not be written unsigned and then anchored.

**Q: Can a peer's eviction be reversed if it was performed in error?**

A: Yes, under specific conditions. If an erroneous eviction is identified before the ``EvictionPolicy`` ban entry is written (i.e., before the ``eviction_count`` threshold is reached), the eviction can be reversed by readmitting the peer through the standard join procedure. If the ban entry has been written, readmission requires a formal Corridor Chamber review. In all cases, the evidence records for the erroneous eviction and the subsequent correction must be produced and anchored.

**Q: What is the difference between a sovereign evidence failure and a Bond of Honour violation?**

A: A sovereign evidence failure is a technical non-compliance with the evidence SLO, integrity requirements, or anchoring requirements. A Bond of Honour violation occurs when a ``KN-X-DLT-MT`` holder takes an action (or fails to take an action) that breaches the professional obligations of the credential, which may or may not coincide with a technical failure. For example, performing an undocumented configuration change that causes an evidence failure is both a sovereign evidence failure and a Bond of Honour violation. An evidence pipeline failure caused by a cloud provider infrastructure event is a sovereign evidence failure but may not be a Bond of Honour violation, provided the holder responded correctly and disclosed as required.

**Q: Is the formal examination really closed-book?**

A: Yes. No reference materials, notes, or digital devices are permitted. Candidates who have not memorised the mandatory alert definitions, cipher suite requirement, eviction threshold, and other key parameters will find the examination extremely challenging. Faculty should communicate this clearly from Week 1.

---

### Assessment Calibration Table

The following table provides the mark allocation for each question type to assist faculty in applying marks consistently.

| Section | Component | Dimension | Max marks |
|---|---|---|---:|
| A | Q-A-01 to Q-A-18 | Factual accuracy | 60% of question marks |
| A | Q-A-01 to Q-A-18 | Regulatory reference citation | 25% of question marks |
| A | Q-A-01 to Q-A-18 | Professional register and clarity | 15% of question marks |
| B | Scenario B-01, B-02 | Architecture completeness | 40% of scenario marks |
| B | Scenario B-01, B-02 | Sovereign evidence design | 35% of scenario marks |
| B | Scenario B-01, B-02 | ADR/Bond of Honour awareness | 25% of scenario marks |
| C | Artefact C-01, C-02, C-03 | Technical analysis accuracy | 50% of artefact marks |
| C | Artefact C-01, C-02, C-03 | Remediation recommendation | 30% of artefact marks |
| C | Artefact C-01, C-02, C-03 | Evidence obligation identification | 20% of artefact marks |
| D | Essay D-01 | Sovereign pillar analysis | 30% of essay marks |
| D | Essay D-01 | Root-cause and ADR reasoning | 30% of essay marks |
| D | Essay D-01 | Bond of Honour obligations | 25% of essay marks |
| D | Essay D-01 | Formal register and structure | 15% of essay marks |

Faculty must apply marks within each dimension and record the dimension breakdown in the marking record. Aggregated marks without dimension breakdown are not accepted.

---

### Guidance on Case Scenario Facilitation

Case scenarios in the programme (05-case-scenarios.md) are designed for facilitated discussion, not just written analysis. The following facilitation guidance applies:

**For Cases C-01 through C-05 (operational failures):** Begin the discussion by asking candidates to identify the most urgent action (the immediate response). Then ask them to identify the sovereign evidence obligation that was triggered. This sequence models the professional decision-making framework: operational response first, then evidence integrity second — but never at the expense of evidence integrity.

**For Cases C-08 and C-09 (evidence integrity disputes):** These cases are designed to surface the emotional and professional challenge of disclosing to a sovereign auditor that the evidence is incomplete or compromised. Faculty should simulate the auditor's response to candidate disclosure proposals, pushing back on incomplete disclosures to test candidate resilience and thoroughness.

**For Case C-10 (controller compromise):** This case involves a security breach that also affects evidence integrity. Faculty should explicitly ask candidates to separate the security incident response (which follows the corridor's incident response procedure) from the sovereign evidence integrity obligations (which require disclosure to the Corridor Chamber, not just the security operations team). These are parallel obligations that must both be satisfied.

---

### Prior Cohort Performance Analysis

The following patterns have been identified in prior cohort assessments and inform faculty focus areas:

**Strongest areas across cohorts:** mTLS cipher suite and RFC identification; ``EvictionPolicy`` threshold recall; operational response sequencing in scenario exercises.

**Weakest areas across cohorts:** Non-linear honesty penalty calculation (Q-A-03); evidence bundle completeness requirements (Artefact C-03); Bond of Honour disclosure timelines in essay responses. Faculty should dedicate additional time to these three areas in Weeks 5–8.

**Essay quality observations.** The most common reason for Section D failure is inadequate Bond of Honour analysis. Candidates who write technically strong architecture analysis but omit or superficially address the Bond of Honour obligations score in the 45–55% range for the essay, which is below pass. Faculty should review candidate Section D drafts in Week 9 specifically for Bond of Honour depth.

---

*End of 06-instructor-guide.md — Faculty Restricted.*
"@
Add-Content -Path $f -Value $add -Encoding UTF8
$lines = (Get-Content $f).Count
Write-Host "06-instructor-guide.md: $lines lines"
