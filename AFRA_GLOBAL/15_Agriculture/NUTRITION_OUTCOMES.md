# Nutrition Outcomes Framework

| Field | Value |
|---|---|
| Title | AFRA Global / KoreNation - Nutrition Outcomes Framework |
| Document ID | AFRA-15-NUTRITION-OUTCOMES |
| Version | 0.1.0 |
| Status | DRAFT - proposed measurement protocol awaiting adoption; no health findings |
| Prepared | 2026-09-08 |
| Owner | Agriculture Director with Health Director and Research Lead (roles; appointments UNSET) |
| Assurance | Independent clinical/research review and Audit Branch; PENDING |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5, 6.2, 7 and 9.3 |
| Review trigger | Before adoption, collection/reuse, instrument change and publication |

## PURPOSE

Determine whether observed food-system changes are associated with meaningful nutrition outcomes without misrepresenting agricultural output as health improvement. `INTERNAL`: the agriculture standard requires nutrition outcomes measured against a stated baseline; HLTH-02/06 reserves clinical practice to providers and prohibits unsupported health claims. `ASSUMPTION`: this measurement design awaits adoption. Baselines, sample sizes, clinical cutoffs, effect sizes and outcomes are UNSET here, not zero or evidence of malnutrition.

## SCOPE

### Questions, boundaries and professional ownership

Distinguish programme activities, household food access, dietary observations and clinical outcomes. More produce sold, more training or a completed storage facility does not demonstrate better nutrition. Specify the population, age/life-stage relevance, geography, reference period, season and decision question before choosing indicators.

Qualified local health/nutrition and research professionals select appropriate validated instruments and current guideline sources, verify permissions/translations and define any clinical measurement or referral criteria. This framework supplies no diagnostic thresholds, anthropometric instructions, supplement regimen or treatment protocol. Programme enumerators cannot diagnose or prescribe; clinical assessment and care remain under licensed providers and applicable national rules.

### Indicator specification

| Dimension | Evidence needed | Claim limitation |
|---|---|---|
| Delivery exposure | Verified service/input participation with dates and scope | Attendance or receipt is activity, not behavioural or health change |
| Food access | Adopted lawful instrument, source population, recall period and season | Self-report remains attributed; no inference to unobserved households |
| Dietary observation | Professionally selected instrument, validated translation and collection competence | A diet score cannot automatically become a diagnosis or clinical benefit |
| Clinical nutrition outcome, if justified | Licensed-provider records, approved definition, consent/lawful basis and comparable baseline | Only qualified professionals interpret clinical significance |
| Adverse effects and equity | Safe reporting, access/exclusion evidence, attrition and distribution of observations | Low reporting is not absence of harm; do not publish identifying small groups |

Adopt indicators, analysis plan, follow-up timing, sample design, stopping rules and any targets before collection. Values remain UNSET until source-supported and approved; no convenient target is introduced after results. National survey evidence may contextualise but cannot substitute for a matched local baseline without a justified permitted design.

### Collection-to-publication workflow

1. Research lead frames the decision and distinguishes service monitoring from research. Obtain a written ethics determination and any required independent/national approvals before study collection or secondary reuse.
2. Build a licensed source/frame register and document exclusions, seasonal comparability and instrument validity. A convenience sample of successful producers cannot represent all participants.
3. Obtain informed participant-language consent, with locally reviewed capacity/guardian and assent arrangements where relevant. Service access is independent of research participation; no compulsory measurements to retain agricultural or UBI benefits.
4. Verify collector competence, safe privacy, calibrated equipment where required, referral cover and instrument version. Rehearse without real participant data before field use.
5. Collect only approved necessary fields. Retain source timestamps/reference periods, instrument responses, quality flags and missing reasons; preserve original values and corrections separately.
6. Prepare a versioned de-identified extract with documented identity links, exclusions and transformations. Distinguish people, households, visits and repeat measurements.
7. Analyse against preregistered definitions in SQL/Python, including attrition, seasonal/external changes and adverse/null results. Independently reconstruct key results from authorised originals, not just rerun the same extract.
8. Qualified clinical/research reviewers and privacy/assurance reviewers approve only supported publication scope. Where validation fails, withhold the finding and return cannot determine.

### Analysis and causation controls

Within-person change requires a valid matched person and comparable instrument/time basis. Report baseline and follow-up populations, response coverage and whether comparisons include the same people. Do not replace missing follow-up with successful neighbours, zero or a recalled national average. A zero denominator produces no valid rate.

A before/after change alone cannot establish programme effect. Independent evaluators must select a defensible comparison design before collection, address confounding and spillovers, and never withhold an entitled benefit for research convenience. Without a credible causal design, report descriptive observations or explicitly labelled contribution hypotheses with alternative explanations. Statistical parameters and significance rules require specialist justification, not generic values invented here.

### Safety, exceptions and records

If a participant discloses an urgent health concern, use verified qualified clinical referral without waiting for research approval or a committee meeting. Record the administrative handoff and acknowledgement, not an invented diagnosis. Safeguarding disclosures use the supplied independent/national-authority routes; do not promise absolute secrecy or automatically notify an implicated guardian.

Pause affected collection for untrained collectors, unsafe privacy, invalid consent, equipment failure, unapproved instrument changes or unestablished referral cover. Resume only after competent/ethics review and retest. Withdrawal or licence change triggers lawful retention/disposal review and analysis/publication reassessment. Keep health records separate from farm/commercial records and dashboards; safe access, residency and retention require local review.

### Measures of the measurement process

Monitor consent/collection completeness, instrument-version conformity, referral acknowledgement, missing follow-up and independently reproducible findings. These are proposed quality measures, not nutrition outcomes. Report under REP-01 as applicable and the approved study schedule. Rehearse an unpaired follow-up, wrong-age instrument, guardian implicated in a disclosure and failed referral; expected outcomes are held analysis/collection and protected competent referral, not a favourable result.

## DEPENDENCIES

[FOOD_SECURITY_STRATEGY.md](FOOD_SECURITY_STRATEGY.md) supplies the intervention hypothesis; [clinical governance](../10_Healthcare/CLINICAL_GOVERNANCE.md) supplies provider-led accountability; [HEALTH_DATA_POLICY.md](../10_Healthcare/HEALTH_DATA_POLICY.md) supplies restricted health evidence; [RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md) and [EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md) supply prior review and evaluation design.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3, HLTH-01..08, P1/P2/P5/P7, REP and S4; [SCOPE.md](SCOPE.md), [QUALITY_STANDARD.md](QUALITY_STANDARD.md); [value-chain analysis](../12_Economic_Development/VALUE_CHAIN_ANALYSIS.md), sampling and independent validation; [education safeguarding](../11_Education/SAFEGUARDING_POLICY.md), consent and safe referral. INTERNAL programme sources, not clinical evidence or a validated instrument supplied here.

## APPROVALS

Qualified local clinical/nutrition and research reviewers, independent ethics authority, Health/Agriculture Directors, privacy/counsel and Audit Branch reviews are PENDING. Programme Owner adoption is PENDING. Appointments, study approvals, sources and dates are UNSET. No collection or clinical intervention is authorised.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1.0 | 2026-09-08 | GitHub Copilot | Proposed nutrition measurement, professional boundaries and evidence-release protocol |

## CROSS REFERENCES

[SMALLHOLDER_PROGRAMME.md](SMALLHOLDER_PROGRAMME.md) separates service from research; [MARKET_ACCESS.md](MARKET_ACCESS.md) supplies verified commercial observations, not health outcomes; [Dashboards](../35_Dashboards/README.md) receives only approved aggregates and limitations.

## APPENDIX A - INDICATOR AND FINDING RELEASE CARD

Fields: question; population/period/season; indicator definition and authoritative source; instrument/version/licence; professional/ethics approval; sample/frame; baseline source; numerator/denominator; missingness/attrition; analysis version; independent recomputation; clinical interpretation owner; alternative explanations; evidence classification; confidence/limitations; disclosure review; approved wording and decision date. Without supporting evidence, record cannot determine rather than populate an outcome.