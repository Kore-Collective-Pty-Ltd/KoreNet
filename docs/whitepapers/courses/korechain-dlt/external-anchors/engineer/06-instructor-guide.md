# KoreChain-DLT — External Anchors — Engineer (KN-E-DLT-EA) — Instructor Guide

## Faculty Governance

**Credential:** KN-E-DLT-EA  
**Reference:** KN-CM-DLT-EA-E-001  
**Classification:** Faculty Restricted — Not for Candidate Distribution  
**Corridor:** `corridor:sandbox:external-anchors-e`

This guide is for use by faculty delivering the External Anchors Engineer credential. It covers faculty entitlements, delivery calendar, assessment preparation, rubric calibration, escalation procedures, and known anti-patterns. It is not to be distributed to candidates.

---

## 1. Faculty Entitlements

### 1.1 Faculty roles

| Role | Code | Description |
|---|---|---|
| Lead Instructor | `FAC-LEAD` | Full authority over curriculum delivery and assessment |
| Associate Instructor | `FAC-ASSOC` | Delivery authority; no assessment sign-off |
| Invigilator | `FAC-INV` | Examination supervision only; no delivery authority |
| Guest Lecturer | `FAC-GUEST` | Module-specific delivery only; no assessment access |
| Examiner | `FAC-EXAM` | Mark-scheme access and grading authority; no delivery |

### 1.2 Entitlements matrix

| Entitlement | FAC-LEAD | FAC-ASSOC | FAC-INV | FAC-GUEST | FAC-EXAM |
|---|---|---|---|---|---|
| Access to mark schemes (Sections A–D) | ✓ | ✗ | ✗ | ✗ | ✓ |
| Access to `06-instructor-guide.md` | ✓ | ✓ (§2–§5 only) | ✗ | ✗ | ✓ |
| Access to sandbox candidate persona console | ✓ | ✓ | ✗ | ✗ | ✗ |
| Delivery of curriculum modules | ✓ | ✓ | ✗ | §-specific | ✗ |
| Invigilation authority | ✓ | ✓ | ✓ | ✗ | ✗ |
| Grade submission authority | ✓ | ✗ | ✗ | ✗ | ✓ |
| Bond of Honour complaint escalation | ✓ | ✓ | ✓ | ✗ | ✓ |
| Corridor Chamber liaison | ✓ | ✗ | ✗ | ✗ | ✗ |
| Curriculum amendment authority | ✓ | ✗ | ✗ | ✗ | ✗ |
| Post-cohort review authorship | ✓ | ✓ | ✗ | ✗ | ✓ |

### 1.3 Access revocation

A faculty member's entitlement may be revoked by the Lead Instructor at any time. Revocation must be recorded in the Faculty Bond Ledger. If a faculty member's LICK certificate expires, their access to the sandbox persona console is automatically suspended pending renewal.

---

## 2. Ten-Week Delivery Calendar

The credential is designed for a ten-week cohort. The following schedule describes the recommended weekly focus, key activities, and faculty notes.

### Week 1 — Orientation and Doctrinal Foundation

**Topics:** Sovereign instrument doctrine; Bond of Honour orientation; seven sovereign pillars; credential structure; `ExternalAnchorPayload` introduction.  
**Activities:** Introductory lecture (2 hours); Bond of Honour signing ceremony; corridor sandbox onboarding.  
**Faculty notes:** The Bond signing ceremony must be completed before any candidate accesses the sandbox corridor. The Lead Instructor must witness each signature. The introductory lecture should emphasise that the External Anchors corridor is a sovereign instrument, not a commercial API. Candidates who approach it as a technical integration exercise only will struggle with Section D of the examination.

### Week 2 — KoreChain Module and BitcoinOpReturn

**Topics:** KoreChain anchor cycle; `ExternalAnchorPayload` data model fields; `BitcoinOpReturn` and `EvidenceRecoveryKit`; serialisation of OP_RETURN data.  
**Activities:** Handbook §4.1 self-study; sandbox exercise L-01 (`ExternalAnchorPayload` construction).  
**Faculty notes:** L-01 is a foundational exercise. If a candidate cannot construct a valid `ExternalAnchorPayload` with all eleven required fields populated correctly, they are unlikely to pass Sections B and C. The Associate Instructor should be available during L-01 for one-to-one support. Common error: candidates set `anchor_pending=true` but also set `state_code=3`. This is internally inconsistent and should be flagged in week-2 feedback.

### Week 3 — Bitcoin Adapter Module

**Topics:** `ConfirmationDepth`; `FeeMarketOracle` (Bitcoin variant); `AnchorRateLimit`; `SovereignBudgetBook`; Bitcoin anchor cycle.  
**Activities:** Handbook §4.2 self-study; sandbox exercises L-02 (Bitcoin anchor cycle) and L-07 (`AnchorRateLimit` exhaustion).  
**Faculty notes:** The distinction between `FeeMarketOracle` staleness and `AnchorRateLimit` exhaustion is frequently confused. The oracle staleness case involves a fee bid that is too low; the rate-limit case involves a submission count that has been exceeded. These produce different Sentinel case profiles. Introduce the `SovereignBudgetBook` concept early as candidates often underestimate its doctrinal weight (pillar 3).

### Week 4 — Ethereum Adapter Module

**Topics:** `EthereumAnchorContract`; `FeeMarketOracle` (EIP-1559 variant); `TronAnchorTx` overlap; circuit-breaker pattern; Ethereum confirmation depth.  
**Activities:** Handbook §4.3 self-study; sandbox exercises L-03 (Ethereum + `FeeMarketOracle`) and L-05 (circuit breaker).  
**Faculty notes:** The EIP-1559 fee model is the most technically demanding topic in the curriculum. Faculty must ensure candidates understand the relationship between `base_fee_gwei`, `max_priority_fee_gwei`, and `max_fee_gwei` before attempting L-03. The circuit-breaker exercise (L-05) is a good warm-up for Section B scenario B.01, as the fee-staleness and circuit-breaker scenarios share structural similarities.

### Week 5 — TRON Adapter Module

**Topics:** `ReorgWindow`; `TronAnchorTx`; `AnchorWallet` (TRON variant); `ChainSelectionMatrix`; TRON network characteristics.  
**Activities:** Handbook §4.4 self-study; sandbox exercise L-04 (TRON + `ReorgWindow` inject).  
**Faculty notes:** TRON's fast block time means that the re-org dynamics are different from Bitcoin and Ethereum. Candidates often underestimate the risk of a re-org exceeding `ReorgWindow` on TRON. Use historical TRON fork data (if available and approved for curriculum use) to illustrate the risk concretely. The `ChainSelectionMatrix` topic should be introduced here as a governance tool.

### Week 6 — AnchorWallet and Forensics

**Topics:** `AnchorWallet` threshold custody; key rotation; `EvidenceRecoveryKit` deep-dive; `ExternalChainObserver`; `ForensicLedger`.  
**Activities:** Handbook §§5.3, 5.5, 5.6 self-study; sandbox exercises L-06 (`AnchorWallet` quorum) and L-08 (`EvidenceRecoveryKit`).  
**Faculty notes:** The `AnchorWallet` topic has the highest Bond of Honour weight of any single topic in the curriculum. The key-rotation obligation in particular should be rehearsed as a practical scenario. The Examiner should note that Section B scenario B.03 covers key rotation — candidates who skip L-06 are at high risk of failing B.03.

### Week 7 — Integration Testing and Deployment Pipelines

**Topics:** Integration test pipeline; deployment pipeline; sandbox validation; `IExternalAnchorConnector` registry; connector design patterns.  
**Activities:** Handbook §§5.7, 5.8 self-study; sandbox exercises L-09 (integration test pipeline) and L-10 (deployment pipeline).  
**Faculty notes:** Weeks 7–8 bridge the pure doctrine content (weeks 1–6) and the examination preparation (weeks 9–10). The integration test exercise (L-09) is a good vehicle for reviewing all ten production concepts as they appear in test harness form. Encourage candidates to build a personal concept map from the test assertions they write.

### Week 8 — Advanced Exercises and Regulatory Posture

**Topics:** Cross-chain correlation; `ForensicLedger` audit; `ChainSelectionMatrix` governance; regulatory anchors deep-dive (FATF Rec 15, EU MiCAR, UK FCA, MAS PS-N02, US FinCEN).  
**Activities:** Advanced exercises A-01 (cross-chain correlation), A-02 (`ForensicLedger` audit), A-03 (`ChainSelectionMatrix` governance); handbook §6 compliance self-study.  
**Faculty notes:** Advanced exercises A-01 through A-03 are optional but strongly recommended. Candidates who complete them typically score higher on Section B. The regulatory posture deep-dive should be delivered as a lecture, not self-study — candidates need to hear the regulatory obligations narrated in sovereign institutional prose to internalise the register.

### Week 9 — Mock Examination Preparation

**Topics:** Full review of `04-mock-exam.md`; artefact inspection practice (Section C); essay scaffolding (Section D); Sentinel case-drafting drills.  
**Activities:** Section A rapid-fire drilling; Section B scenario-pair simulations; Section C artefact inspection workshops; Section D essay scaffolding sessions.  
**Faculty notes:** Section A drilling should be done under timed conditions (2 minutes per question). Section B simulations should be done in pairs: one candidate plays the engineer, the other plays the auditor. Section C workshops should use the three artefacts from `04-mock-exam.md` plus at least two additional artefacts prepared by the faculty. Section D essay scaffolding should begin with outline construction before full prose writing.

### Week 10 — Examination and Debrief

**Topics:** Formal examination; post-examination debrief; grade release; credential issuance.  
**Activities:** Formal examination (3 hours); post-examination debrief (1 hour); grade release (within 5 business days).  
**Faculty notes:** The invigilator must verify each candidate's Bond of Honour signature before the examination begins. The Lead Instructor must be available during the examination for Bond of Honour concerns. Post-examination debrief should cover common errors observed in marking, not individual grades. Grade release must be countersigned by the Examiner before publication.

---

## 3. Assessment Preparation

### 3.1 Section A — Rapid-fire drilling

Section A tests recall of definitions, values, and doctrine constants. The most effective preparation method is timed drilling. Faculty should prepare a flashcard set covering at minimum:

- All ten production concepts with their home modules
- Seven sovereign pillars (exact wording)
- SLO values (write: 90s; batch: 300s)
- State code table (0 through 9)
- LICK floor and ceiling algorithms
- Five regulatory anchors with specific obligations
- `ConfirmationDepth` values for Bitcoin, Ethereum, and TRON
- `AnchorWallet` quorum configuration for each chain
- `EvidenceRecoveryKit` minimum runbook steps
- Sentinel case types and escalation conditions

Candidates who can answer all flashcard items in under 2 minutes per item are well-prepared for Section A.

### 3.2 Section B — Scenario simulation

Section B scenarios are designed to assess sovereign reasoning under pressure. The most effective preparation is pair simulation: one candidate presents the scenario, the other responds as the on-call engineer. Faculty should design additional scenarios beyond those in `04-mock-exam.md` to prevent candidates from memorising answers rather than developing reasoning skills.

Key scenario types to rehearse:
- Oracle staleness (fee oracle down or stale)
- Re-organisation exceeding `ReorgWindow`
- Key rotation or quorum failure
- Circuit breaker stuck in OPEN
- SLO breach cascade (multiple records affected)

For each scenario, the candidate must be able to identify the pillar, cite the regulatory anchor, and draft the Sentinel case summary within the time budget.

### 3.3 Section C — Artefact inspection workshops

Section C requires candidates to read a JSON artefact and identify every compliance concern. The most effective preparation is workshops using a range of artefacts with varying density of defects. Faculty should prepare at least five additional artefacts beyond those in `04-mock-exam.md`:

- An `ExternalAnchorPayload` with a missing `lick_signature`
- A Bitcoin adapter record with a confirmation count equal to the depth requirement (exactly at threshold — test whether the candidate accepts it or questions it)
- An Ethereum adapter record with `max_fee_gwei` only 2% above `base_fee_gwei`
- A TRON adapter record where the `reorg_window_depth` in the record header does not match the corridor configuration
- A complete anchor batch record where one of fifteen records has a null `persona_ref`

Workshop format: candidates should inspect each artefact silently for 3 minutes, then present their findings to the group for discussion.

### 3.4 Section D — Essay scaffolding

Section D requires 600 words of sovereign institutional prose. Candidates who have not practised writing in this register will struggle. Faculty should conduct two essay scaffolding sessions:

1. **Outline construction.** The candidate writes a bullet-point outline for the essay (8–10 points) in 5 minutes, without writing any prose. The faculty reviews the outline for doctrinal completeness.

2. **Full prose draft.** The candidate writes the full essay in 30 minutes under timed conditions. The faculty marks it against the D.01 rubric and provides written feedback.

The most common Section D failure modes are:
- Citing only one regulatory anchor (minimum three required)
- Writing in the first person throughout (third person required in formal analysis; first person acceptable only in the Bond closing statement)
- Describing components technically without anchoring them to sovereign obligations
- Omitting the Bond closing statement (automatic loss of 2 marks)

---

## 4. Rubric Calibration

### 4.1 Section A calibration

Section A is marked against the model answers provided in `04-mock-exam.md`. Faculty markers should note:

- Full 3 marks: answer is complete, specific, and uses correct terminology
- 1 mark (partial): answer is directionally correct but omits key specifics (e.g., names the pillar but not the specific failure; names the regulatory regime but not the obligation)
- 0 marks: answer is incorrect or empty

Calibration exercise: before marking, each marker should independently mark five pre-selected questions from the previous cohort's scripts. The Lead Instructor reviews the independent marks and resolves any spread greater than 1 mark by convening a calibration discussion.

### 4.2 Section B calibration

Section B sub-questions have variable mark allocations. Markers must apply the mark scheme strictly:

- Sub-questions allocating 6 marks: 2 marks per distinct and correct point, up to 3 points; partial credit of 1 mark for a point that is directionally correct but incomplete
- Sub-questions allocating 4 marks: 2 marks per point, up to 2 points
- Sub-questions allocating 3 marks: 1 mark per point, up to 3 points
- Bonus marks (where applicable): only for answers that demonstrate exceptional sovereign reasoning beyond the model answer; the Lead Instructor must approve all bonus-mark awards

Calibration exercise: markers must discuss at minimum the first occurrence of each sub-question type before marking the full cohort.

### 4.3 Section C calibration

Section C artefact inspection is marked holistically per concern identified:

- 3 marks per concern: correctly identified, correctly cited to the relevant data model field or doctrine, and correctly stated the corrective action
- 2 marks per concern: correctly identified and correctly cited, but corrective action is incomplete or imprecise
- 1 mark per concern: correctly identified but field citation or corrective action is missing
- 0 marks: concern not identified or incorrectly identified

Maximum per artefact: 10 marks. If the candidate identifies concerns beyond those in the mark scheme that are genuine and well-reasoned, the Lead Instructor may award up to 2 additional marks per artefact (capped at 10).

### 4.4 Section D calibration

Section D is marked using the eight-criterion rubric in `04-mock-exam.md`. Calibration requires:

- All D.01 scripts to be marked independently by two markers
- Any spread greater than 4 marks in the total to be resolved by the Lead Instructor
- Bond closing statements to be marked on a 0/1/2 scale: 0 = absent or not under Bond; 1 = present but formulaic; 2 = present, substantive, and consistent with the essay content
- Minimum-length deduction: count to the nearest 50 words; deduct 1 mark per 50 words below 600 (minimum deduction 0)

---

## 5. Escalation Paths

### 5.1 Bond of Honour concerns raised by candidates

A candidate may raise a Bond of Honour concern at any point during the cohort. The Lead Instructor must respond within 24 hours. Procedure:

1. The Lead Instructor interviews the candidate privately.
2. If the concern is about the faculty, the Corridor Chamber liaison is notified.
3. If the concern is about another candidate, the Lead Instructor investigates and, if substantiated, opens a faculty Bond case.
4. All Bond concerns are recorded in the Faculty Bond Ledger, regardless of outcome.
5. A substantiated Bond case against a candidate may result in disqualification from the examination or voiding of a submitted grade.

### 5.2 Bond of Honour concerns raised by faculty

If a faculty member observes conduct that may constitute a Bond violation (fabrication, impersonation, evidence tampering in sandbox), the procedure is:

1. Preserve the evidence (sandbox logs, submission records, timestamps).
2. Notify the Lead Instructor immediately.
3. Do not confront the candidate without the Lead Instructor present.
4. The Lead Instructor decides whether to proceed to formal Bond Court referral or to resolve the matter within the cohort.

### 5.3 Examination irregularities

If an irregularity is observed during the examination (candidate accessing prohibited materials, communicating with another candidate, sandbox console access beyond the permitted scope):

1. The invigilator records the time, nature, and evidence of the irregularity.
2. The invigilator notifies the Lead Instructor immediately (without disrupting the examination).
3. At the end of the examination, the irregularity is reported in the Examination Incident Record.
4. The candidate's script is held pending investigation.
5. The Lead Instructor decides on the grade outcome after investigation.

### 5.4 Technical failures during sandbox exercises

If the sandbox corridor becomes unavailable during a lab exercise:

1. The assessor pauses the exercise clock and records the downtime.
2. The candidate is given compensating time equal to the downtime plus 5 minutes.
3. If the downtime exceeds 30 minutes, the exercise is rescheduled.
4. The Lead Instructor files a corridor downtime incident report with the Corridor Chamber.

---

## 6. Anti-Patterns in Candidate Responses

The following ten anti-patterns have been observed across cohorts. Faculty should actively address these during delivery.

### Anti-pattern 1: Treating `state_code=3` as final and immutable

Candidates who have not fully absorbed the `ReorgWindow` doctrine assume that `state_code=3` (CONFIRMED) cannot be reversed. They do not understand that a re-organisation at depth greater than `ConfirmationDepth` can retroactively invalidate a confirmed record and force a transition to `state_code=9`. **Faculty intervention:** Introduce a re-org simulation in week 5 where a confirmed record is forcibly moved to `state_code=9`. Require candidates to explain the mechanism in writing.

### Anti-pattern 2: Citing `FeeMarketOracle` staleness as a connectivity issue

Candidates conflate oracle staleness (the oracle source has failed) with oracle unavailability (the oracle service itself is unreachable). These produce different corrective actions: staleness may require a fee-bump; unavailability requires a failover. **Faculty intervention:** Present both scenarios side by side in week 4 and require candidates to articulate the difference.

### Anti-pattern 3: Omitting `persona_ref` from artefact inspection findings

In Section C, candidates frequently identify the obvious structural defects (null `anchor_tx_id`, zero fee) but miss the `persona_ref` absence or mismatch. The FATF Rec 15 obligation is the least intuitive of the regulatory anchors for candidates with a purely technical background. **Faculty intervention:** Run a dedicated FATF Rec 15 session in week 8. Use the C.01 artefact from `04-mock-exam.md` as the primary example.

### Anti-pattern 4: Writing Section D essays that describe components technically without sovereign framing

The most common Section D failure is a technically competent but doctrinally thin essay: the candidate explains what `ConfirmationDepth` does but does not explain why it is a sovereign obligation, what the Bond consequence is of violating it, or which regulatory anchor mandates the confirmation requirement. **Faculty intervention:** Mark the outline before the full prose draft and return outlines that lack sovereign framing before the candidate writes the prose.

### Anti-pattern 5: Conflating `CASE_OPEN` and `CASE_ELEVATED`

Candidates use these interchangeably. `CASE_OPEN` is the initial case opened when a violation is detected. `CASE_ELEVATED` is the escalation state when the violation is unresolved beyond the prescribed threshold. **Faculty intervention:** Require candidates to state the exact Sentinel case type and the escalation trigger in every scenario response.

### Anti-pattern 6: Treating AnchorRateLimit as a purely technical throttle

Candidates describe `AnchorRateLimit` as a rate-limiting mechanism to prevent API overuse, which misses the sovereign significance: the rate limit is a component of the `SovereignBudgetBook`. Exhausting the limit before the anchor cycle fires is a pillar-3 violation, not merely a technical inconvenience. **Faculty intervention:** Introduce the `SovereignBudgetBook` doctrine in week 3 and require candidates to explain the relationship between `AnchorRateLimit` and the sovereign budget.

### Anti-pattern 7: Using informal register in examination responses

Candidates who write "the system broke" or "you need to fix the fee" in Section B responses lose marks on the prose-quality criterion. The examination requires sovereign institutional prose throughout. **Faculty intervention:** During week 9 drilling, mark a sample response using the prose-quality criterion explicitly and show candidates the difference between acceptable and unacceptable register.

### Anti-pattern 8: Confusing `EvidenceRecoveryKit` and `ForensicLedger`

The `EvidenceRecoveryKit` is a runbook for reconstructing evidence from raw chain data. The `ForensicLedger` is an append-only event log. They are frequently confused in examination responses. **Faculty intervention:** In week 6, require candidates to explain when they would use each tool and what the output of each is.

### Anti-pattern 9: Not citing the regulatory anchor for Bitcoin retention

Candidates who correctly identify the 7-year retention obligation often fail to name the regulatory anchor (US FinCEN 31 CFR 1010). They state the retention period as "sovereign doctrine" rather than identifying the regulatory basis. **Faculty intervention:** In week 8, run a regulatory anchor matching exercise requiring candidates to match each retention obligation to the correct regulatory regime.

### Anti-pattern 10: Providing a Bond closing statement that is formulaic or insincere

Section D requires a Bond closing statement. Some candidates write a single generic sentence that does not engage with the content of the essay. The Examiner marks this at 1/2. A sincere Bond statement names the subject of the essay, references the candidate's own sovereign obligations, and is written as if the candidate genuinely submits it as evidence. **Faculty intervention:** Show examples of sincere and formulaic Bond statements in week 9 and explain the marking distinction.

---

## 7. Pedagogical Notes

### 7.1 Engineer versus Practitioner tier differentiation

The External Anchors track has two credential tiers: Practitioner (`KN-P-DLT-EA`) and Engineer (`KN-E-DLT-EA`). Faculty delivering the Engineer tier must be aware of the following differences:

| Aspect | Practitioner | Engineer |
|---|---|---|
| Examination depth | Recognition and understanding | Design, implementation, and diagnosis |
| Section B type | Operational scenarios | Technical failure scenarios requiring code-level analysis |
| Section C focus | Identifying surface defects | Root-cause analysis of defects and code-level corrective action |
| Section D essay | 400 words | 600 words; engineer-specific components (`IExternalAnchorConnector`, `FeeMarketOracle` polling, circuit-breaker design) |
| Lab exercises | L-01 through L-05 | L-01 through L-10 plus A-01 through A-03 |
| Regulatory anchors tested | 3 of 5 | All 5 |

Faculty who have previously delivered the Practitioner tier must recalibrate their delivery for the Engineer tier. The most common mistake is under-challenging Engineer cohorts on Section C artefact root-cause analysis.

### 7.2 Sandbox corridor administration

The Lead Instructor administers the sandbox corridor `corridor:sandbox:external-anchors-e`. All candidate personas (`persona:kn:sandbox:external-anchors:e:candidate-<NNN>`) are provisioned by the Lead Instructor before week 1. The persona numbering is sequential within each cohort. The Lead Instructor must revoke all candidate personas within 30 days of grade release.

### 7.3 Guest lecturer integration

Guest lecturers (`FAC-GUEST`) may be invited to deliver module-specific content in weeks 3–5. They must be briefed on the Bond of Honour requirement before their session. They do not have access to candidate records or mark schemes. Their contribution should be coordinated with the Lead Instructor at least one week in advance.

---

*This guide is Faculty Restricted. Distribution outside the credentialled faculty team constitutes a Bond violation.*
