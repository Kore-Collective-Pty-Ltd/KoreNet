# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT External Anchors Associate credential (`KN-A-DLT-EA`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the ten-week delivery calendar, detailed pedagogical notes per week, assessment preparation guidance, rubric calibration, Bond of Honour escalation procedures, guest practitioner policy, re-attestation governance, and corridor escalation paths.

Faculty are required to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

The credential covered is `KN-A-DLT-EA` (reference `KN-CM-DLT-EA-A-001`). The track mission is: Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence. Faculty must be able to recite that mission, and its seven sovereign pillars, without reference to notes before every delivery session. Candidates who observe faculty consulting notes for the pillars will lose confidence; faculty who cannot recite them are not ready to deliver.

This guide is itself a sovereign artefact. It is retained for seven years, moderated by the External Examiner, and reviewed before each new cohort. Corrections or updates are submitted to the Lead Faculty and, if they affect assessment standards, to the Board of Examiners before implementation.

## 2. Sovereign Pillars for Faculty

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally. Faculty who delay, minimise, or conceal a Bond of Honour infraction are themselves subject to Bond proceedings.

Every session opens with the Bond of Honour recitation by the Lead Faculty or the senior faculty member present. This recitation is recorded in the session attendance register as a sovereign evidence event. Failure to conduct the recitation is a session infraction requiring an addendum to the session record.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope | Notes |
|---|---|---|---|
| Lead Faculty | `entitlement:external-anchors:faculty:lead` | Full course delivery, assessment ratification, viva panel chair, cohort escalation authority | Must hold a minimum of Practitioner tier in at least one adjacent track |
| Associate Faculty | `entitlement:external-anchors:faculty:associate` | Module delivery, exercise supervision, mock marking, case practice facilitation | Must hold Associate tier or above in the External Anchors track |
| Lab Invigilator | `entitlement:external-anchors:faculty:invigilator` | Lab session management, evidence archiving, sandbox pre-flight, artefact verification | Must be familiar with all fifteen governing concepts at Associate level |
| Guest Practitioner | `entitlement:external-anchors:faculty:guest` | Single-module delivery only; countersigned by Lead Faculty; does not hold examination authority | Guest sessions require advance Lead Faculty approval and a countersigned session plan |
| External Examiner | `entitlement:external-anchors:faculty:examiner` | Mock moderation, live examination co-setting, rubric review, appeal adjudication | Must hold no active delivery role in the current cohort to preserve independence |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar. Any faculty member who delivers under an expired entitlement, or without a current entitlement, has committed a sovereign corridor infraction reportable to the Board of Examiners.

The five-role model is not a hierarchy in the sense that higher roles supersede lower ones in all matters. The External Examiner has independent authority over rubric standards regardless of what the Lead Faculty prefers. The Lab Invigilator has absolute authority to halt a lab session if they detect a Bond of Honour infraction, regardless of who else is present. Entitlement scope defines the boundary of legitimate action, not the boundary of accountability.

## 4. Ten-Week Delivery Calendar

The ten-week calendar covers pre-delivery preparation (Week 0), the six core delivery weeks (Weeks 1–6), viva practice and evidence review (Week 7), mock examination and debrief (Week 8), final candidate preparation and remediation (Week 9), and live examination with moderation (Week 10). The six core delivery weeks correspond to the syllabus duration; the surrounding four weeks are faculty-managed preparation, assessment, and quality-assurance activities.

### Week 0 — Faculty Preparation (Pre-Cohort)

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Faculty briefing | 3h | Cohort profile review, handbook walkthrough, sandbox verification | Faculty briefing record |
| Sandbox pre-flight | 2h | Verify all lab exercises produce machine-verifiable artefacts | Pre-flight sign-off record |
| Rubric calibration | 2h | Calibration against model answers with External Examiner | Calibration record |

**Faculty notes.** Week 0 is mandatory for all faculty. The Lead Faculty chairs the briefing. The sandbox pre-flight is conducted by the Lab Invigilator and must confirm that all fifteen exercise scenarios produce correct sovereign evidence artefacts before any candidate accesses the environment. Rubric calibration with the External Examiner in Week 0 prevents mark drift; faculty who skip this step produce inconsistent marks that may require re-marking at the Board of Examiners stage. The cohort profile review identifies any candidates who hold adjacent credentials and may claim a credit ceiling: these candidates sit the same assessment but their prior credential is noted in the mark book. Faculty must also confirm that all five entitlement handles are active before Week 0 concludes; an entitlement gap found during delivery is harder to resolve than one found in Week 0.

### Week 1 — Orientation and Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Credential identification, sovereign pillars, Bond of Honour, track mission | Handbook §1–3 |
| Lab | 5h | L-01 — `ExternalAnchorPayload` sandbox exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry C-01 |

**Faculty notes.** Week 1 sets the doctrinal tone for the entire course; faculty must not treat it as administrative orientation. The opening lecture should begin with the full Bond of Honour recitation, followed by the credential identification and the seven sovereign pillars. Candidates should be able to recite all seven pillars from memory by the end of Week 1; this is a non-negotiable competency that gates all subsequent learning. The `ExternalAnchorPayload` lab exercise in L-01 is deliberately chosen as the first lab because it is the foundational concept of the track — the candidate who understands what a chain-specific payload embedding a KoreChain root means, and can produce one in the sandbox, has grasped the essential sovereign logic of the corridor. The C-01 case defence preparation introduces the Associate case defence format; faculty should walk through the case structure with candidates before expecting them to prepare independently. Close the week by asking each candidate to state one thing they are uncertain about and recording it in the cohort uncertainty register — this register is a teaching tool, not an assessment instrument, and candidates must feel safe adding to it.

### Week 2 — Bitcoin Adapter: `ConfirmationDepth` and `EthereumAnchorContract`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Bitcoin adapter module, NBitcoin overview, OP_RETURN mechanics, confirmation depth discipline | Handbook §4.2 |
| Lab | 5h | L-02 — `ConfirmationDepth` Bitcoin confirmation state machine exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry C-02 |

**Faculty notes.** The Bitcoin adapter lecture must cover the complete confirmation depth state machine: PENDING (0 confirmations), ACCEPTED (1 confirmation), CONFIRMED (6 confirmations), FINALIZED (re-org window elapsed), STUCK (operational window exceeded). Candidates who can only say "six confirmations" are inadequately prepared; they must explain what happens at each state transition and what evidence is usable at each state. The L-02 lab exercise gives candidates direct experience of watching a Bitcoin transaction progress through state transitions in the sandbox; faculty should ensure the sandbox Bitcoin node produces confirmations at a realistic simulated cadence so candidates experience the full wait from PENDING to FINALIZED. The `EthereumAnchorContract` appears in Week 2 because its primary appearance in the `Bitcoin adapter` module is as a recovery surface (pillar 6); this framing helps candidates understand why cross-chain bridge concepts appear in the Bitcoin module. The C-02 case covers anchor gap remediation and introduces the corrective action plan format; faculty should emphasise that a 24-hour deadline for a corrective action plan in a real operation is tight and requires the candidate to know the escalation path before the incident occurs. Close Week 2 with a quick oral spot-check: ask five candidates to state the sovereign Bitcoin confirmation depth and the STUCK state consequence.

### Week 3 — Ethereum Adapter: `FeeMarketOracle` and `TronAnchorTx`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Ethereum adapter module, EIP-1559 mechanics, FeeMarketOracle discipline, CrossChainBridgePosture | Handbook §4.3 |
| Lab | 5h | L-03 — `FeeMarketOracle` fee market simulation exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry C-03 |

**Faculty notes.** The `FeeMarketOracle` lecture must cover three scenarios: normal operation (base_fee × 1.25 + 2 gwei), fee ceiling breach (base_fee > 200 gwei), and TRON fallback routing triggered by the `CrossChainBridgePosture`. Candidates who have not studied EIP-1559 previously may be confused by the distinction between `base_fee` and `priority_fee`; faculty should use a numerical worked example at the board — the worked example in §4.3.5 of the handbook uses `base_fee=45 gwei` and is recommended. The L-03 lab exercise simulates both a normal fee market submission and a fee ceiling breach triggering TRON fallback; both paths must produce correct evidence artefacts with populated `anchor_tx_id` for the lab marks to be awarded. The `TronAnchorTx` concept is introduced here as a fallback target, not as the primary TRON module treatment; candidates will see it again in Week 4. The C-03 case covers corridor onboarding gate and the ratification requirement; faculty should use this case to reinforce the principle that no corridor configuration takes effect without Corridor Chamber ratification. Close Week 3 with the sovereign constants test: candidates must state the EIP-1559 multiplier (1.25), the priority fee minimum (2 gwei), and the fee ceiling (200 gwei) from memory.

### Week 4 — TRON Adapter: `ReorgWindow` and `AnchorWallet`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | TRON adapter module, TRON block mechanics, ReorgWindow discipline, AnchorWallet threshold custody | Handbook §4.4 |
| Lab | 5h | L-04 — `ReorgWindow` TRON confirmation and re-org simulation exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry C-04 |

**Faculty notes.** The TRON adapter lecture must explain why the TRON confirmation depth is 19 blocks despite TRON having a 3-second block time — the answer is that 19 blocks ≈ 57 seconds, calibrated to achieve a comparable chronological window to Bitcoin and Ethereum. Candidates who argue that "TRON is faster so we need fewer confirmations" have misunderstood the sovereign calibration logic; faculty must correct this directly. The `AnchorWallet` threshold-custody model (3-of-5 signing) is an important concept for candidates with no prior custody governance background; faculty should spend at least 30 minutes on the quorum unavailability scenario and its operational consequence. The L-04 lab exercise introduces a TRON re-org simulation; candidates must recognise that a record at CONFIRMED (state_code=3) can revert to PENDING if a re-org invalidates the anchor block, and must record this event as a sovereign evidence gap. The C-04 case covers a sequence anomaly where `ReorgWindow` and `BitcoinOpReturn` events arrive out of order; use this case to reinforce that sovereign state machines have strict sequential dependencies, and that an out-of-order event is an anomaly requiring immediate investigation, not a timing curiosity to be ignored. Close Week 4 by asking the cohort to write the three sovereign confirmation depths (6, 12, 19) and their chain assignments on a blank sheet without prompting; collect the sheets and use them to identify candidates who need individual coaching.

### Week 5 — KoreChain: `BitcoinOpReturn` and `EvidenceRecoveryKit`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | KoreChain forensic surfaces, BitcoinOpReturn OP_RETURN mechanics, EvidenceRecoveryKit runbook | Handbook §4.1 |
| Lab | 5h | L-05 — `BitcoinOpReturn` forensic retrieval exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry C-05 |

**Faculty notes.** Week 5 revisits KoreChain but shifts the focus from the topology surface (covered in Week 1) to the forensic and recovery surfaces. The `BitcoinOpReturn` lecture must cover the full forensic retrieval path: `ForensicLedger` lookup by root hash → `btc_tx_hash` retrieval → raw transaction extraction via `bitcoin-cli getrawtransaction` → OP_RETURN payload verification → HMAC cross-check against KoreChain record. Candidates must understand this path at Associate level (able to describe it; not yet required to execute it without supervision). The `EvidenceRecoveryKit` lecture must be honest about scope: Associates do not invoke the kit themselves; they recognise the conditions for invocation and escalate to Practitioner. A common weak answer in examination is "I would run the EvidenceRecoveryKit" — this is incorrect at the Associate tier, and faculty should flag it explicitly in the pre-examination briefing. The L-05 lab exercise walks candidates through a forensic retrieval using the sandbox ForensicLedger and a simulated Bitcoin full node; the purpose is not to certify Bitcoin CLI proficiency but to give candidates the visceral understanding of what forensic retrieval actually involves. The C-05 case covers a re-attestation gap; faculty should use it to reinforce that operating on an expired re-attestation is not a procedural technicality but a Bond of Honour matter. Close Week 5 with a one-page written exercise: describe the `EvidenceRecoveryKit` invocation conditions and the escalation path for each. This exercise is formative, not graded, and provides faculty with a clear view of each candidate's readiness.

### Week 6 — Regulatory Anchors and Cross-Module Integration

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 5h | Five regulatory anchors, retention obligations, cross-module failure modes, Associate tier scope | Handbook §5–6 |
| Lab | 5h | L-06 — `ExternalChainObserver` and `ForensicLedger` cross-module exercise | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 and C-07 case defence preparation | Casebook entries C-06, C-07 |

**Faculty notes.** Week 6 integrates the regulatory dimension that has been building throughout the course. The lecture must cover all five regulatory anchors in sequence — FATF Rec 15, EU MiCAR, UK FCA regime, MAS PS-N02, US FinCEN 31 CFR 1010 — and for each one, require candidates to produce: its name, its geographic or institutional scope, its applicability to External Anchors operations, and its minimum retention obligation. The cross-module failure mode material is the most challenging content of the entire course; faculty should use the failure-mode matrix from §8 of the handbook as a teaching reference and ask candidates to complete a blank version from memory. The L-06 lab exercise is cross-module: it requires candidates to retrieve evidence from both the `ExternalChainObserver` API and the `ForensicLedger` API and cross-verify the results. This exercise is harder than the single-module exercises in Weeks 1–5 and some candidates will require Lab Invigilator support; the invigilator should be briefed before the session on the common failure points. Cases C-06 and C-07 are both regulatory in nature; C-06 covers evidence chain corruption (FATF Rec 15) and C-07 covers a regulator audit trail request (EU MiCAR). Faculty should run C-07 as a timed practice to introduce candidates to the 72-hour regulatory response window. Close Week 6 by reminding candidates that the mock examination sits in Week 8 and that Weeks 7–8 are assessment-focused; encourage them to re-read all six artefacts of the credential pack over the coming week.

### Week 7 — Viva Practice and Evidence Bundle Review

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Viva practice | 6h | Individual or paired viva practice using C-08, C-09, C-10 | Practice session records |
| Evidence bundle surgery | 4h | Per-candidate evidence bundle review; faculty feedback on artefact quality | Evidence bundle review notes |
| Self-study cases briefing | 2h | Faculty walkthrough of C-11–C-20 model notes | Self-study review record |

**Faculty notes.** Week 7 has no new material. Its sole purpose is assessment preparation. The viva practice sessions in Week 7 are the most valuable feedback candidates receive; faculty should treat them as high-intensity coaching, not as rehearsals. Use the panel questions from C-08, C-09, and C-10 without advance notice — if a candidate is told which case will be used, the session loses its diagnostic value. The evidence bundle review is an individual exercise: each candidate brings their assembled evidence bundle from Weeks 1–6, and an Associate Faculty or Lead Faculty member reviews it against the sovereign evidence standard. Common gaps at this stage are: records with `anchor_tx_id=null` that were never remediated, missing LICK signatures, and lab artefacts produced outside the sandbox (which are unverifiable and must be rejected). Any candidate who has not produced a complete and verifiable evidence bundle from all six labs is at risk of failing the mandatory artefact submission requirement; they should be counselled on remediation paths immediately. The self-study case briefing at the end of Week 7 walks candidates through the model notes for C-11 through C-20; faculty should not simply read the notes aloud but should ask candidates to compare their self-prepared paths with the models. Flag any candidate who has not completed the self-study cases; they will be significantly underprepared for the live viva.

### Week 8 — Mock Examination and Debrief

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Mock examination sitting | 3h | Full mock: Sections A–D under invigilated conditions | Completed mock script |
| Faculty marking | 3h | Faculty marks mock scripts against model answers | Marked mock scripts |
| Candidate debrief | 2h | Written and oral feedback; remediation referrals | Feedback records |

**Faculty notes.** The mock examination must be conducted under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited before commencement. Faculty marking must use the model answers in `04-mock-exam.md` without deviation; faculty who apply their own interpretations of correct answers undermine the calibration exercise and expose the Academy to challenge at moderation. Written feedback is returned to candidates within five working days; the feedback must identify specific conceptual gaps, not general statements. Candidates who score below 60% on the mock are referred to the Lead Faculty for a mandatory remediation meeting; the remediation meeting is documented in the candidate record and its occurrence is reported to the Board of Examiners as evidence that the faculty took appropriate action. Section B is the section candidates struggle with most at the Associate tier; faculty should specifically address whether candidates are identifying the correct sovereign pillars in tension, the correct regulatory anchors, and the correct escalation paths. A candidate who fails Section B gate (below 50% of Section B marks) should be given dedicated coaching on the scenario-analysis method before the live sitting. The External Examiner should be sent a sample of marked scripts from the mock — a minimum of five, including the highest, lowest, and three borderline scripts — within three working days of marking completion.

### Week 9 — Final Preparation and Remediation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Remediation sessions | 4h | Individual sessions for candidates referred after mock | Remediation records |
| Concept consolidation | 3h | Rapid-fire revision covering all 15 governing concepts | Session attendance record |
| Evidence bundle finalisation | 3h | Final evidence bundle check before live examination | Final bundle checklist |

**Faculty notes.** Week 9 is the final preparation week. Remediation sessions are conducted individually or in groups of no more than three; group remediation is acceptable only if the candidates share the same conceptual gap, which should have been identified from mock feedback. The concept consolidation session should not introduce new material; it should use timed self-testing — candidates write definitions of all 15 concepts under timed conditions, then compare against the handbook. Any candidate who cannot define all 15 concepts within three minutes at the start of Week 9 is at serious risk in the live examination; faculty should note this in the candidate record and advise the candidate to postpone if the gap cannot be closed in the week available. The evidence bundle finalisation is the last opportunity to identify incomplete or unverifiable artefacts; the Lab Invigilator conducts a formal artefact review against the evidence envelope defined in the syllabus §8. Any artefact that cannot be machine-verified from the sandbox KoreChain is rejected; the candidate must produce a replacement within 24 hours or the mandatory artefact requirement will not be satisfied. Faculty should communicate clearly that failing the mandatory artefact requirement is not the same as failing the examination — the examination mark stands — but the credential cannot be issued until the artefact requirement is satisfied, regardless of examination score.

### Week 10 — Live Examination and Moderation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Live written examination | 3h | Sections A–D under live invigilated conditions | Completed examination scripts |
| Viva examination | Variable (20–30 min per candidate) | Individual oral defence using cases from C-01–C-10 | Viva records and rubric sheets |
| Faculty marking and moderation | 4h | Script marking, viva mark collation, moderation review | Mark book, moderation record |
| External Examiner review | 2h | External Examiner reviews sample and borderline scripts | External Examiner report |

**Faculty notes.** Week 10 is the live examination. The Lead Faculty has overall authority for the examination sitting. The written examination and viva must be conducted on separate days where operationally possible; back-to-back written and oral examination on the same day is permitted under exceptional circumstances only, with a minimum two-hour rest period between sessions. The invigilator record from the examination sitting is a sovereign artefact and must be retained for seven years. Viva panel composition: minimum two panel members, one of whom must hold `entitlement:external-anchors:faculty:lead` or `entitlement:external-anchors:faculty:associate`; the External Examiner may attend as an observer but does not hold a marking role in the live viva unless the Lead Faculty requests co-marking. Marking of written scripts must be completed within five working days of the sitting. Moderation: the Lead Faculty and External Examiner jointly review all scripts at the boundary of each mark band (53–67% and 75–85%), all scripts with a Section B gate failure, and all scripts where the written mark and the viva mark diverge by more than 15 percentage points. The External Examiner report is submitted to the Board of Examiners before results are released. Results must not be communicated to candidates until the Board of Examiners has accepted the External Examiner report and approved the mark book.

## 5. Pedagogical Notes — Module by Module

### 5.1 KoreChain

The teaching emphasis for KoreChain is on `ExternalAnchorPayload` and `BitcoinOpReturn`. Candidates at the Associate tier must leave this module able to name both concepts without prompting, explain their relationship to pillars 1 and 5, produce a machine-verifiable evidence artefact in the lab, and describe the consequence of a malformed payload. The common confusion is between `ExternalAnchorPayload` (the generic chain-specific payload) and `BitcoinOpReturn` (the Bitcoin-specific realisation of that payload in an OP_RETURN script); faculty should use the side-by-side comparison in handbook §4.1.5 and §4.1.6 to make the distinction concrete. The `ChainSelectionMatrix` and `EvidenceRecoveryKit` are supporting concepts in this module; they should be taught after the payload concepts are solid, not before.

**Recommended discussion prompt.** "What goes wrong if `ExternalAnchorPayload` is constructed with the wrong root hash?" A strong answer names the verification failure mode, explains why the anchor cannot be proved by an independent observer, identifies the Board-finding consequence, and cites pillar 7.

**Common confusion.** Candidates conflate `ExternalAnchorPayload` with `ConfirmationDepth` because both appear in the KoreChain subsystems table. `ExternalAnchorPayload` is: chain-specific payload embedding a KoreChain root. `ConfirmationDepth` is: sovereign confirmation depth per external chain. A side-by-side comparison using the data model from handbook §4.1.3 resolves this efficiently.

**Lab integration.** Exercise L-01 directly tests `ExternalAnchorPayload`. Faculty should reference the lab evidence during the lecture to pre-orient candidates before they enter the sandbox.

### 5.2 Bitcoin Adapter (Nethereum/NBitcoin Variants)

The teaching emphasis for the Bitcoin adapter is on `ConfirmationDepth` and the complete confirmation state machine. Candidates must be able to state the sovereign depth (6 blocks), name every state in the machine, explain what makes evidence "provisional" versus "sovereign", and describe the STUCK state and its Sentinel consequence. The `FeeMarketOracle`, `AnchorRateLimit`, and `SovereignBudgetBook` are supporting concepts that Faculty often spend too little time on; candidates who cannot explain a budget book overrun as a Board-reportable event will lose marks in Section A and Section B.

**Recommended discussion prompt.** "A Bitcoin anchor transaction has been in the mempool for 90 minutes. What do you do?" A strong answer names the STUCK state, identifies the `FeeMarketOracle` check as the first diagnostic step, describes the replace-by-fee option, and opens a Sentinel case.

**Common confusion.** Candidates conflate `ConfirmationDepth` with `ReorgWindow`. Both are numeric block-based thresholds. `ConfirmationDepth` is: how many blocks must follow the anchor block before the record is CONFIRMED. `ReorgWindow` is: how many blocks the corridor monitors after CONFIRMED to ensure no invalidating re-org occurs before transitioning to FINALIZED. They are sequential, not synonymous.

**Lab integration.** Exercise L-02 tests `ConfirmationDepth`. Faculty should pre-brief candidates that the lab sandbox produces block confirmations at a simulated cadence and that real-world confirmation times may differ.

### 5.3 Ethereum Adapter (Nethereum)

The teaching emphasis for the Ethereum adapter is on `FeeMarketOracle` EIP-1559 mechanics and `ExternalChainObserver` independence. Candidates must be able to compute a `max_fee` given a `base_fee`, explain the fee ceiling breach procedure, and state that the observer is mandatory for FINALIZED status. The `CrossChainBridgePosture` is a frequently missed concept at examination; faculty should spend at least one hour on it explicitly and test candidates on the distinction between a staged and a ratified bridge posture document.

**Recommended discussion prompt.** "The Ethereum `base_fee` has risen to 210 gwei. What happens?" A strong answer identifies the fee ceiling breach (200 gwei sovereign ceiling), describes the oracle `FEE_CEILING_BREACH` event, names the two resolution options (emergency ceiling waiver or TRON fallback via `CrossChainBridgePosture`), and notes that both are evidence-generating events.

**Common confusion.** Candidates conflate `FeeMarketOracle` with `SovereignBudgetBook`. The oracle produces the fee recommendation; the budget book records the fee debit. They serve different purposes: the oracle is a prospective control (setting the fee before submission); the budget book is a detective control (tracking spend after submission).

**Lab integration.** Exercise L-03 simulates both normal fee market operation and a fee ceiling breach. Faculty must ensure both paths are exercised in the lab; a candidate who only experiences the normal path will not recognise the breach scenario in examination.

### 5.4 TRON Adapter

The teaching emphasis for the TRON adapter is on `ReorgWindow` and `AnchorWallet` threshold-custody governance. Candidates must state the sovereign re-org window (19 blocks), explain the state transition from CONFIRMED to FINALIZED, and describe the wallet quorum unavailability consequence. The `ForensicLedger` in the TRON context is often neglected; faculty should include at least one worked example of a TRON forensic retrieval using the `ForensicLedger` search API.

**Recommended discussion prompt.** "Two of the five `AnchorWallet` key custodians are offline. A TRON anchor needs to be submitted. What do you do?" A strong answer confirms that quorum cannot be achieved (minimum 3-of-5), states that no anchor can be submitted, describes the emergency contact protocol for offline custodians, and names the corridor suspension protocol if quorum cannot be reached within the SLO.

**Common confusion.** Candidates confuse the TRON `ReorgWindow` with the TRON `ConfirmationDepth`; both are 19 blocks for TRON but they serve different purposes. The confirmation depth governs when a record becomes CONFIRMED; the re-org window governs how long after CONFIRMED the corridor monitors before declaring FINALIZED. Explain that for TRON, these happen to be the same value but are tracked separately in the data model.

**Lab integration.** Exercise L-04 introduces a simulated TRON re-org. Candidates must recognise that a CONFIRMED record can become invalid and must know the escalation procedure.

## 6. Common Anti-Patterns and Remediation

**1. Confusing `ExternalAnchorPayload` with `ConfirmationDepth`.** Both appear in KoreChain. Present a side-by-side using handbook §4.1.3. Require candidates to define each in one sentence before moving on.

**2. Treating regulatory anchors as best practice rather than sovereign obligations.** Every anchor cited in the curriculum is a binding obligation. Faculty must use the word "obligation" deliberately and correct "best practice" usage whenever it appears.

**3. Citing the module without naming the specific concept.** "Handled by KoreChain" is not an acceptable answer. Train candidates always to name the concept and its sovereign role.

**4. Treating `anchor_tx_id=null` as acceptable evidence.** Evidence is sovereign only when anchored on KoreChain with a populated `anchor_tx_id`. Candidates who argue the record is "there" have not understood pillar 7.

**5. Conflating the escalation path with the recovery path.** Escalation is immediate. Recovery may take hours or days. These are distinct sovereign acts with distinct evidence obligations. Use C-01 to illustrate.

**6. Using placeholder evidence in the laboratory.** The Lab Invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction with immediate escalation consequences.

**7. Treating re-attestation as form-filling.** Re-attestation is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation regardless of administrative completeness.

**8. Describing `ReorgWindow` without its operational consequence.** Definition without consequence earns partial marks. Candidates must explain what happens when the re-org window is breached or mis-applied.

**9. Treating all state codes as equivalent.** Require canonical enum names (`REJECTED`, `ACCEPTED`, `PENDING`, `CONFIRMED`, `FINALIZED`, `STUCK`) and their sovereign implications in all answers.

**10. Omitting Bond of Honour from closing statements.** Every substantial examination answer and every sovereign corridor act is under Bond of Honour. Faculty should insist candidates close every substantial answer with a Bond-aware statement.

**11. Asserting `EvidenceRecoveryKit` invocation as an Associate action.** The Associate tier recognises invocation conditions and escalates to Practitioner; invocation itself is a Practitioner-and-above action. Candidates who say "I would run the kit" have asserted out-of-scope authority.

**12. Conflating CONFIRMED and FINALIZED.** CONFIRMED means sovereign confirmation depth achieved. FINALIZED means the re-org window has elapsed without an invalidating re-org. Only FINALIZED evidence is sovereign for regulatory purposes; provisional (CONFIRMED but not FINALIZED) evidence requires an explicit Corridor Chamber waiver to be used in a regulatory submission.

## 7. Assessment Preparation

### 7.1 Mock Examination Guidance

The mock examination (sat in Week 8) is the primary calibration tool before the live sitting. Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Refer candidates scoring below 60% to a mandatory remediation meeting with the Lead Faculty.
5. Report mock outcomes to the External Examiner within one week of marking completion.

### 7.2 Viva Preparation

Candidates prepare for the viva using cases C-01 to C-10 from the casebook. Faculty should run at least two unannounced practice viva sessions per candidate, use the panel questions without warning, record sessions for candidate review (not for assessment), and flag any candidate who cannot defend C-01 through C-05 fluently for additional coaching.

### 7.3 Rubric Calibration

Faculty calibrate marking against the following examples before the live sitting. External Examiner confirmation of calibration is required before live scripts are marked.

| Concept | Response type | Mark band | Rationale |
|---|---|---|---|
| `ExternalAnchorPayload` | Names concept, states definition, cites pillar and regulatory anchor | Distinction (≥80%) | All sovereign elements present |
| `ExternalAnchorPayload` | Names concept, states definition, cites pillar or regulatory anchor but not both | Pass (≥60%) | Core present; one element missing |
| `ExternalAnchorPayload` | Names concept but conflates with another | Marginal (55–59%) | Partial; fails on precision |
| `ExternalAnchorPayload` | Does not name concept or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |
| `ConfirmationDepth` | States 6/12/19 blocks, names state machine, explains FINALIZED requirement | Distinction (≥80%) | Production-faithful depth |
| `ConfirmationDepth` | States 6/12/19 blocks, names states but omits FINALIZED nuance | Pass (≥60%) | Adequate for Associate tier |
| `FeeMarketOracle` | Computes max_fee correctly, names ceiling breach procedure | Distinction (≥80%) | Quantitative precision |
| `FeeMarketOracle` | Describes oracle in words only without computation | Pass (≥60%) | Adequate but not distinction |
| `AnchorWallet` | States 3-of-5, explains quorum unavailability consequence | Distinction (≥80%) | Governance precision |
| `AnchorWallet` | Names threshold custody but cannot state quorum | Pass (≥60%) | Conceptual understanding present |

### 7.4 Section B Marking Guidance

Section B scenarios are marked holistically against three sub-questions per scenario. Faculty must:

1. Mark each sub-question independently before awarding a scenario total.
2. Award zero marks for a sub-question that identifies the wrong sovereign pillars, even if the escalation path described is otherwise correct.
3. Award full marks only when all three sovereign elements are present: correct doctrinal identification, correct escalation procedure, and correct regulatory anchor.
4. Apply the Section B gate: 35 of 70 marks is the minimum regardless of aggregate. A candidate who scores 119/200 but only 34/70 in Section B does not pass.

## 8. Bond Escalation Procedures

The following procedures govern all Bond of Honour escalation events during course delivery, examination, and moderation.

| Event | Triggering condition | Immediate action | Escalation target | Timeframe |
|---|---|---|---|---|
| Candidate impersonation | Candidate identity cannot be verified against KoreID | Halt session; do not allow candidate to continue | Academy Registrar → Board of Examiners | Immediate |
| Evidence fabrication | Lab artefact cannot be machine-verified from sandbox KoreChain | Preserve all artefacts; do not modify or delete | Academy Registrar → Sovereign Auditor | Within 1 hour of detection |
| Rubric manipulation | Faculty alters model answers or applies non-standard marking | Document all marks; escalate to Lead Faculty | Board of Examiners | Same working day |
| Examination collusion | Two or more candidates produce substantially identical non-trivial answers | Preserve all scripts; do not release marks | Lead Faculty → Board of Examiners | Before marks are released |
| External Examiner conflict of interest | External Examiner has a prior relationship with a candidate | External Examiner recuses from that candidate's script | Lead Faculty → Academy Registrar | Before moderation |
| Bond Court referral | A matter cannot be resolved at the Faculty or Registrar level | Complete escalation dossier; submit to Bond Court | Bond Court | Within 5 working days |
| Faculty entitlement expired | A faculty member delivers without a current entitlement | Halt further delivery; document sessions delivered | Academy Registrar | Same working day |
| Cohort pass rate below 50% | Live examination results show fewer than 50% of candidates passing | Convene emergency review; do not release results | Lead Faculty → Board of Examiners | Before results are released |

All Bond escalation events are recorded in the cohort incident register, which is a sovereign artefact retained for seven years. The incident register is reviewed by the External Examiner during moderation.

## 9. Guest Practitioner Policy

A guest practitioner may deliver a single module within the track under the following conditions:

1. The guest holds `entitlement:external-anchors:faculty:guest` issued by the Academy Registrar for the specific cohort.
2. The guest session is countersigned by the Lead Faculty: the Lead Faculty attends the session, does not deliver the content, and countersigns the session record at its conclusion.
3. The guest practitioner has received the Faculty Briefing Pack (this guide and the handbook) at least five working days before the session.
4. The guest practitioner has confirmed in writing that they are under Bond of Honour for the session.
5. The guest practitioner does not hold any examination or assessment authority: they may not mark scripts, sit on viva panels, or contribute to rubric decisions.
6. The Lead Faculty reviews and approves the guest practitioner session plan before delivery.
7. Guest practitioner sessions are recorded in the cohort delivery record and reviewed by the External Examiner as part of the moderation process.

A guest practitioner who is observed to deviate from the sovereign doctrine of the track — for example, by introducing concepts not in the syllabus, contradicting the handbook, or making claims the Lead Faculty cannot verify — is halted by the Lead Faculty immediately. The Lead Faculty documents the deviation and submits it to the Academy Registrar. A guest practitioner who commits a Bond of Honour infraction is subject to the same escalation procedures as any other faculty member.

Guest practitioners are typically subject matter experts in a specific module (for example, a Bitcoin protocol specialist or a TRON ecosystem engineer). Their value is in providing production-flavoured depth on specific topics; their limitation is that they may not share the sovereign vocabulary and evidence discipline of the Kore Nation. The Lead Faculty role during a guest session is specifically to intervene if the guest uses non-sovereign vocabulary or makes claims that would misdirect candidates in examination.

## 10. Re-attestation Governance for Faculty

Faculty credential requirements are reviewed quarterly by the Academy Registrar. The following re-attestation obligations apply to all faculty holding active entitlement handles for the External Anchors track:

| Role | Re-attestation requirement | Period |
|---|---|---|
| Lead Faculty | Full re-attestation including live delivery observation by the External Examiner | Annual |
| Associate Faculty | Abbreviated re-attestation: role history and recent marking sample | Annual |
| Lab Invigilator | Sandbox pre-flight competency test confirming artefact verification skills | Annual |
| Guest Practitioner | Entitlement is cohort-specific; re-issued per cohort | Per cohort |
| External Examiner | Independent review of one cohort's complete assessment cycle | Annual |

A faculty member who fails re-attestation has their entitlement suspended. They may not deliver, invigilate, or examine until re-attestation is satisfactorily completed. The suspension is recorded in the faculty entitlement register and disclosed to the Board of Examiners. A Lead Faculty suspension triggers an emergency review to appoint an interim Lead Faculty for any active cohort.

## 11. Escalation Paths

| Event | Faculty action | Escalation target |
|---|---|---|
| Candidate Bond of Honour breach | Halt session; document; escalate immediately | Academy Registrar → Board of Examiners |
| Evidence fabrication in lab | Preserve state; document; escalate | Academy Registrar → Sovereign Auditor |
| Faculty entitlement gap | Halt delivery until renewed | Academy Registrar |
| Systemic lab failure | Open session incident; credit lost time to cohort | Academy Infrastructure Team |
| Candidate medical or personal emergency | Pause session; escalate | Academy Welfare Officer → Registrar |
| External Examiner rubric disagreement | Document disagreement; escalate | Board of Examiners |
| Cohort pass rate below 50% | Convene emergency faculty review | Lead Faculty → Board of Examiners |
| Guest practitioner doctrinal deviation | Lead Faculty intervenes; documents; escalates | Academy Registrar |
| External network SLO breach affecting sandbox | Document; provide alternative evidence path; notify Registrar | Academy Infrastructure Team → Lead Faculty |
| Candidate re-attestation gap discovered | Document; notify; defer credential to completion of gap remediation | Academy Registrar |

## 12. Closing Statement

The External Anchors Associate credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

The candidate who earns this credential has demonstrated foundational, attributable sovereignty over the track concepts. The faculty member who delivers this credential has accepted responsibility for the sovereign standard under which that demonstration is made. The two obligations are inseparable and both are held under Bond of Honour.

*End of instructor facilitator guide.*

## 13. Assessment Integrity Standards

Faculty are required to maintain the following standards at every assessment event — mock, live written, or live viva:

**Written examination standards.**
1. The examination room is physically or digitally configured so no candidate can see another candidate's script.
2. The invigilator circulates every 15 minutes throughout the examination sitting.
3. All scripts are serialised with a candidate reference number, not a name, before marking begins.
4. Marked scripts are stored securely and are not returned to candidates until moderation is complete.
5. Any anomaly observed during marking — including substantially identical answers, unexpected vocabulary (possible memorisation of model answers), or suspicious corrections — is flagged to the Lead Faculty before marks are finalised.
6. The mark book is a sovereign artefact: once finalised after moderation, it may not be altered without a co-signed correction approved by the Lead Faculty and External Examiner.

**Viva examination standards.**
1. The viva is conducted from the published rubric without exception.
2. Panel members do not coach or prompt the candidate after asking a question.
3. The rubric score is agreed between panel members immediately after the candidate leaves the room; retrospective score changes require documented justification.
4. The candidate is informed of their rubric score — not the rationale for each criterion — within 24 hours of the viva.
5. A candidate who requests their viva record must receive it within five working days; the record includes the rubric sheet and the aggregate score only.

**Artefact submission standards.**
Every artefact submitted as part of the mandatory evidence bundle must:
- Be machine-verifiable from the sandbox KoreChain at the time of submission.
- Carry a populated `anchor_tx_id` that corresponds to a record in the KoreChain sandbox with a `state_code` of 4 (FINALIZED) or above.
- Be accompanied by a signed statement from the candidate that the artefact is their own work produced within the sandbox environment during the designated lab session.

Faculty who receive an artefact that fails these standards must return it to the candidate with a written rejection notice within two working days. The candidate has five working days to produce a compliant replacement. If no compliant replacement is produced, the candidate does not satisfy the mandatory artefact requirement and the credential cannot be issued regardless of examination score.

**Records retention.**
All assessment records — scripts, rubric sheets, artefacts, mark book, External Examiner report, moderation record — are sovereign artefacts retained for seven years from the date of the examination sitting. Faculty are not authorised to delete, modify, or redact assessment records without written authorisation from the Board of Examiners.

## 14. Cohort Management and Candidate Welfare

**Candidate progression monitoring.** Faculty must actively monitor candidate progression from Week 1 and identify at-risk candidates before Week 5. An at-risk candidate is one who: has missed two or more lab sessions without an approved absence; has not produced machine-verifiable artefacts from at least three of the first four labs; has self-reported significant uncertainty across more than five governing concepts in the cohort uncertainty register; or has scored below 50% in any ungraded in-session assessment exercise. At-risk candidates are offered a support meeting with the Lead Faculty no later than Week 5, and the outcome of that meeting is recorded in the candidate record.

**Reasonable adjustments.** Candidates who hold a confirmed accessibility or health condition that affects their ability to sit a timed written examination must contact the Academy Registrar before Week 2. The Registrar determines the reasonable adjustment in consultation with the Lead Faculty; common adjustments include additional reading time (up to 25%) and the use of an amanuensis. Reasonable adjustments do not include access to notes, the handbook, or any external resources during the closed-book examination.

**Candidate withdrawal.** A candidate who withdraws from the cohort after Week 3 has completed at least half the delivery; they may apply to the Registrar for a deferred sitting within twelve months without re-commencing the full delivery programme. Evidence artefacts produced from completed labs are retained in the candidate portfolio and accepted for the deferred sitting without repetition. A candidate who withdraws before Week 3 must recommence the full delivery programme.

**Candidate absence from lab.** A lab absence must be notified to the Lead Faculty before the session where possible. An absent candidate may make up a lab session during the Week 7 evidence bundle surgery slot if lab resources are available; the makeup is recorded as a late submission in the evidence bundle. No more than two makeup sessions are permitted per cohort; a candidate who has missed more than two labs must produce a justification accepted by the Lead Faculty before their evidence bundle can be counted as complete.

**Post-result support.** Candidates who fail the live examination are offered a debrief meeting with the Lead Faculty within five working days of results release. The debrief identifies specific conceptual gaps and recommends a study path. Candidates may request a resit after a minimum remediation period of four weeks; the resit covers the same assessment architecture (written and viva) and is marked against the same rubric.

## 15. Faculty Professional Development

Lead Faculty and Associate Faculty are expected to maintain technical currency in the domains covered by the External Anchors track. The following professional development activities are recommended annually:

| Activity | Recommended frequency | Rationale |
|---|---|---|
| Review Bitcoin protocol update releases | Quarterly | ConfirmationDepth and OP_RETURN mechanics evolve with protocol updates |
| Review EIP updates affecting EIP-1559 fee mechanics | Quarterly | FeeMarketOracle constants may require recalibration |
| Review FATF, MiCAR, and FCA guidance updates | Bi-annually | Regulatory anchor obligations change with policy cycles |
| Participate in a live Bitcoin, Ethereum, or TRON anchor transaction | Annually | Production-level familiarity is essential for authentic teaching |
| Attend at least one KoreChain governance briefing per cycle | Annually | Sovereign doctrine constants are managed through governance; faculty must be current |
| Conduct a sovereign evidence forensic retrieval exercise in the sandbox | Bi-annually | ForensicLedger mechanics require regular practice to teach at Associate depth |

Faculty who cannot demonstrate currency in the above activities at their annual re-attestation may have their entitlement reviewed. The Lead Faculty is responsible for maintaining a faculty professional development log and submitting it to the Academy Registrar at the start of each academic year.

## 16. Continuous Improvement

The following continuous improvement log items are open for the current credential version. Faculty are encouraged to add observations from each cohort to this register.

| Observation | Status | Owner |
|---|---|---|
| Week 2 lab candidates consistently confused by Bitcoin mempool simulation latency | Under review | Lead Faculty |
| Section B model answers should include an explicit worked computation for FeeMarketOracle scenarios | Proposed update to 04-mock-exam.md | External Examiner |
| Guest practitioner session on TRON network mechanics well-received; recommend for every cohort | Accepted; add to delivery calendar notes | Lead Faculty |
| Rubric calibration example for AnchorWallet threshold-custody scenarios lacking | Proposed addition to Section 7.3 | Associate Faculty |
| Re-attestation period should specify minimum credit hours for adjacent track holders | Referred to Board of Examiners | Academy Registrar |

Observations are submitted to the Lead Faculty at the end of each cohort delivery. The External Examiner reviews the log before each new cohort and determines which items require action before delivery commences. Approved updates to any course artefact are co-signed by the Lead Faculty and External Examiner and submitted to the Board of Examiners for ratification before implementation.

*End of instructor facilitator guide — updated with assessment integrity, cohort management, professional development, and continuous improvement appendices.*

## 17. Examination Moderation Standards

Moderation is conducted by the Lead Faculty and External Examiner jointly after the marking stage is complete. The moderation process is not a re-marking exercise; it is a standards-assurance process. The following standards apply:

**Double-marking threshold.** All scripts at the boundary between mark bands — specifically, scripts within five marks of the 60% pass threshold, within five marks of the 80% distinction threshold, and all Section B gate failures — are double-marked. Double-marking is conducted blind: the second marker does not see the first marker score. Where scores diverge by more than 10 percentage points, the External Examiner adjudicates.

**Sample review.** In addition to boundary scripts, the External Examiner reviews a minimum 20% sample of all remaining scripts. The sample is drawn to include a cross-section of mark bands and a representative distribution of cohort candidates.

**Mark amendment procedure.** Any mark amendment arising from moderation is co-signed by the Lead Faculty and External Examiner, with a written rationale. The mark book is updated before results are released; amendments after results release require Board of Examiners authorisation.

**Viva moderation.** Where a candidate performance at viva diverges significantly from the written examination result, the moderation panel reviews the viva rubric sheet. A candidate who passes the written examination but fails the viva (or vice versa) is considered at the discretion of the moderation panel; the panel may require an additional brief viva interview before the final result is confirmed.

## 18. Frequently Asked Assessment Questions (Faculty Reference)

The following questions are frequently raised by candidates and should be addressed in faculty pre-examination briefings.

**Q: Can I use the sovereign constants from the handbook in the examination?**
A: The written examination is closed-book. Candidates must know the sovereign constants from memory. The constants tested are: Bitcoin confirmation depth (6), Ethereum confirmation depth (12), TRON confirmation depth (19), KoreChain cadence (15 minutes), write SLO (90 seconds), batch SLO (300 seconds), retention period (7 years), AnchorWallet quorum (3-of-5), fee multiplier (1.25), priority fee (2 gwei), fee ceiling (200 gwei), LICK algorithm (HMAC-SHA256/RSA-4096).

**Q: Are all Section A questions equal weight?**
A: Yes. Section A consists of 20 questions each worth 3 marks, for a total of 60 marks. No Section A question is weighted differently from another.

**Q: What happens if I name the correct regulatory anchor but describe the wrong obligation?**
A: Naming the regulatory anchor correctly earns partial marks for identification. Describing the wrong obligation loses the marks allocated to obligation accuracy. Section A model answers require both the name and the relevant obligation; answer-marking guidance specifies exactly which elements earn which sub-marks.

**Q: Is the viva mandatory?**
A: Yes. The viva is 10% of the total mark allocation. A candidate who does not attend the viva without a documented acceptable reason receives zero for that component. An acceptable reason is submitted to the Lead Faculty before the scheduled viva date; post-hoc justifications for absence are not accepted.

**Q: Can I defer my evidence bundle submission?**
A: A candidate may request a deferral of up to ten working days before the evidence bundle submission deadline. The deferral is granted at the Lead Faculty discretion. A candidate who has not submitted a complete, verifiable evidence bundle within ten working days of the deferral deadline does not satisfy the mandatory artefact requirement and the credential cannot be issued.

**Q: What does it mean for evidence to be machine-verifiable?**
A: Machine-verifiable means that a LICK-signed KoreChain record exists in the sandbox KoreChain with `anchor_tx_id` populated, `state_code=4` (FINALIZED), and the record can be retrieved via the `GET /v1/korechain/anchor/{korechain_id}` endpoint. Evidence that exists only as a text file, screenshot, or export is not machine-verifiable and is not accepted as sovereign evidence.

**Q: If I fail one section, do I fail the whole examination?**
A: The examination has one gating rule: Section B gate (minimum 35 of 70 marks in Section B). A candidate who fails the Section B gate does not pass, regardless of aggregate score. The aggregate pass threshold is 120 of 200 marks. A candidate may fail Section A, C, or D individually and still pass overall if their aggregate reaches 120 and their Section B score is at or above 35.

**Q: How many times can I resit?**
A: The Academy does not currently cap the number of resit attempts. Each resit requires the same preparation as the original sitting and is subject to the same assessment architecture. A candidate who has failed three times is strongly advised to undertake a full-cohort remediation before their fourth sitting.

## 19. Sovereign Evidence Artefact Checklist (Faculty Reference)

Faculty and invigilators use the following checklist when reviewing candidate evidence bundles before submission:

| Artefact | Required fields | Verification method | Acceptable state |
|---|---|---|---|
| KoreChain anchor record | `korechain_id`, `root_hash`, `anchor_tx_id`, `state_code`, `lick_signature` | GET /v1/korechain/anchor/{korechain_id} | state_code=4 (FINALIZED) |
| Bitcoin adapter anchor record | `bitcoin_adapte_id`, `btc_tx_hash`, `btc_block_height`, `confirmation_depth`, `state_code` | GET /v1/external-anchors/bitcoin.../transactions/{id} | state_code=4 (FINALIZED) |
| Ethereum adapter anchor record | `ethereum_adapt_id`, `eth_tx_hash`, `eth_block_number`, `confirmation_depth`, `state_code` | GET /v1/external-anchors/ethereum.../transactions/{id} | state_code=4 (FINALIZED) |
| TRON adapter anchor record | `tron_adapter_id`, `tron_tx_hash`, `tron_block_number`, `reorg_window_blocks`, `state_code` | GET /v1/external-anchors/tron.../transactions/{id} | state_code=4 (FINALIZED) |
| ForensicLedger search result | `root_hash`, `external_tx_hash`, `chain_type`, `block_number`, `state_code` | GET /v1/external-anchors/bitcoin.../forensic-ledger/search | state_code=4 or 5 |

A bundle that is missing any mandatory field for any artefact is returned to the candidate with a rejection notice. The candidate has five working days to produce a compliant replacement.

*Faculty reference guide complete. Version controlled by the Academy Registrar.*

## 20. Faculty Quick Reference Card

The following reference card summarises the sovereign constants and key facts that faculty must be able to confirm without reference to source material during delivery.

**Credential identification.** KN-A-DLT-EA, reference KN-CM-DLT-EA-A-001, Associate tier, External Anchors track, KoreChain-DLT programme.

**Fifteen governing concepts.** ExternalAnchorPayload, ConfirmationDepth, FeeMarketOracle, ReorgWindow, BitcoinOpReturn, EthereumAnchorContract, TronAnchorTx, AnchorWallet, EvidenceRecoveryKit, AnchorRateLimit, ExternalChainObserver, ForensicLedger, ChainSelectionMatrix, SovereignBudgetBook, CrossChainBridgePosture.

**Confirmation depths.** Bitcoin: 6 blocks. Ethereum: 12 blocks. TRON: 19 blocks.

**SLO values.** Write path: 90 seconds. Batch: 300 seconds. KoreChain cadence: 15 minutes.

**Fee oracle formula.** max_fee = base_fee * 1.25 + 2 gwei priority_fee. Sovereign ceiling: 200 gwei.

**AnchorWallet custody.** 3-of-5 threshold signing. Quorum unavailable: anchor submission suspended; emergency custodian contact initiated.

**LICK standard.** HMAC-SHA256 integrity layer; RSA-4096 non-repudiation layer.

**Retention obligation.** Seven years from production of the artefact for all sovereign evidence.

**Assessment architecture.** 60% written (Section A 30% + Section B 35% + Section C 15% + Section D 20%), 30% lab, 10% viva. Pass threshold: 120/200 written. Distinction: 160/200 written. Section B gate: 35/70 minimum.

**Five regulatory anchors.** FATF Recommendation 15; EU MiCAR; UK FCA Cryptoasset Financial Promotions Regime; MAS PS-N02; US FinCEN 31 CFR Part 1010.

**Sovereign states.** FROZEN=12, REJECTED=0, PENDING=1, ACCEPTED=2, CONFIRMED=3, FINALIZED=4, STUCK=5 (Bitcoin/TRON variants). For Bitcoin APO: VISIBLE=100, DEPENDABLE=200, AVAILABLE=300, SPENDABLE=400.

**Re-attestation cadence.** Annual for all credential holders. Evidence bundle and Bond of Honour recitation required. Lapsed credential: holder may not exercise corridor entitlements until re-attestation is complete.

**Bond of Honour obligation.** Continuous from credential issuance. Every examination, lab session, and corridor act is under Bond of Honour. Faculty misconduct is subject to the same Bond escalation procedures as candidate misconduct.

*End of quick reference card. Deliver from memory; do not read aloud from this document during candidate sessions.*

---

*This instructor guide is version-controlled by the Academy Registrar. The current version governs all active cohorts until superseded by a ratified replacement. Faculty are responsible for ensuring they hold the current version; accessing an outdated version during delivery or examination is a faculty infraction requiring documentation.*

*Document classification: Faculty Only. Not for distribution to candidates. Retention: seven years from the date of the most recent cohort completion.*

