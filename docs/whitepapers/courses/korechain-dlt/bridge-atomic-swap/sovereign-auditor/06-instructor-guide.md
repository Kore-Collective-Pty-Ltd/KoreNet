# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Instructor Facilitator Guide

## 1. Abstract

This guide is the sovereign facilitator reference for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). It is for faculty only and is not distributed to candidates. The guide covers faculty entitlements, the weekly delivery calendar, pedagogical notes per module, common anti-patterns, examination preparation guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first delivery session. This guide supplements the handbook with teaching mechanics; it does not replace it. Any perceived gap between this guide and the handbook is escalated to the Lead Faculty before delivery.

## 2. Sovereign Pillars for Faculty

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
| Lead Faculty | `entitlement:bridge-atomic-swap:faculty:lead` | Full course delivery, assessment ratification, viva panel chair |
| Associate Faculty | `entitlement:bridge-atomic-swap:faculty:associate` | Module delivery, exercise supervision, mock marking |
| Lab Invigilator | `entitlement:bridge-atomic-swap:faculty:invigilator` | Lab session management, evidence archiving, pre-flight |
| Guest Practitioner | `entitlement:bridge-atomic-swap:faculty:guest` | Single-module delivery; countersigned by Lead Faculty |
| External Examiner | `entitlement:bridge-atomic-swap:faculty:examiner` | Mock moderation, live examination co-setting, rubric review |

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead Faculty member with an expired entitlement must not deliver until renewal is confirmed in writing by the Registrar.

## 4. Delivery Calendar

#### Week 1: Orientation & Track Foundation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Orientation & Track Foundation | Handbook §4.1 |
| Lab | 4h | L-01 — `HTLC` | Exercise evidence bundle |
| Case/Seminar | 5h | C-01 case defence preparation | Casebook entry |

**Faculty notes.** Introduce the Bridge & Atomic Swap track and sovereign posture. Candidates read handbook §1–3. No lab in week 1. Faculty recites Bond of Honour at session opening.


#### Week 2: KoreVault — `BridgeCustodyKey` and `ClaimProofWindow`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `BridgeCustodyKey` and `ClaimProofWindow` | Handbook §4.2 |
| Lab | 4h | L-02 — `BridgeCustodyKey` | Exercise evidence bundle |
| Case/Seminar | 5h | C-02 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.3–4 (`BridgeCustodyKey`, `ClaimProofWindow`). Lab exercise L-02. Case defence preparation with C-02. Conclude with doctrinal pillar re-statement from §2.


#### Week 3: KoreChain — `ReentrancyGuard` and `SovereignIntervention`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `ReentrancyGuard` and `SovereignIntervention` | Handbook §4.3 |
| Lab | 4h | L-03 — `ReentrancyGuard` | Exercise evidence bundle |
| Case/Seminar | 5h | C-03 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.5–6 (`ReentrancyGuard`, `SovereignIntervention`). Lab exercise L-03. Case defence preparation with C-03. Conclude with doctrinal pillar re-statement from §2.


#### Week 4: KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `BridgeInventory` and `SwapTelemetry` | Handbook §4.4 |
| Lab | 4h | L-04 — `BridgeInventory` | Exercise evidence bundle |
| Case/Seminar | 5h | C-04 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.7–8 (`BridgeInventory`, `SwapTelemetry`). Lab exercise L-04. Case defence preparation with C-04. Conclude with doctrinal pillar re-statement from §2.


#### Week 5: KoreBridge — `PartialFillBuffer` and `FeeRouter`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `PartialFillBuffer` and `FeeRouter` | Handbook §4.1 |
| Lab | 4h | L-05 — `PartialFillBuffer` | Exercise evidence bundle |
| Case/Seminar | 5h | C-05 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.9–10 (`PartialFillBuffer`, `FeeRouter`). Lab exercise L-05. Case defence preparation with C-05. Conclude with doctrinal pillar re-statement from §2.


#### Week 6: KoreVault — `BridgeAttestation` and `CorridorWhitelist`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `BridgeAttestation` and `CorridorWhitelist` | Handbook §4.2 |
| Lab | 4h | L-06 — `BridgeAttestation` | Exercise evidence bundle |
| Case/Seminar | 5h | C-06 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.11–12 (`BridgeAttestation`, `CorridorWhitelist`). Lab exercise L-06. Case defence preparation with C-06. Conclude with doctrinal pillar re-statement from §2.


#### Week 7: KoreChain — `SwapRefundPath` and `WitnessCommittee`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `SwapRefundPath` and `WitnessCommittee` | Handbook §4.3 |
| Lab | 4h | L-07 — `SwapRefundPath` | Exercise evidence bundle |
| Case/Seminar | 5h | C-07 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.13–14 (`SwapRefundPath`, `WitnessCommittee`). Lab exercise L-07. Case defence preparation with C-07. Conclude with doctrinal pillar re-statement from §2.


#### Week 8: KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `BridgeIncidentDossier` and `HTLC` | Handbook §4.4 |
| Lab | 4h | L-08 — `BridgeIncidentDossier` | Exercise evidence bundle |
| Case/Seminar | 5h | C-08 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.15–1 (`BridgeIncidentDossier`, `HTLC`). Lab exercise L-08. Case defence preparation with C-08. Conclude with doctrinal pillar re-statement from §2.


#### Week 9: KoreBridge — `SwapProposal` and `BridgeCustodyKey`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `SwapProposal` and `BridgeCustodyKey` | Handbook §4.1 |
| Lab | 4h | L-09 — `SwapProposal` | Exercise evidence bundle |
| Case/Seminar | 5h | C-09 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.2–3 (`SwapProposal`, `BridgeCustodyKey`). Lab exercise L-09. Case defence preparation with C-09. Conclude with doctrinal pillar re-statement from §2.


#### Week 10: KoreVault — `ClaimProofWindow` and `ReentrancyGuard`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreVault — `ClaimProofWindow` and `ReentrancyGuard` | Handbook §4.2 |
| Lab | 4h | L-10 — `ClaimProofWindow` | Exercise evidence bundle |
| Case/Seminar | 5h | C-10 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.2 (KoreVault) and §5.4–5 (`ClaimProofWindow`, `ReentrancyGuard`). Lab exercise L-10. Case defence preparation with C-10. Conclude with doctrinal pillar re-statement from §2.


#### Week 11: KoreChain — `SovereignIntervention` and `BridgeInventory`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreChain — `SovereignIntervention` and `BridgeInventory` | Handbook §4.3 |
| Lab | 4h | L-11 — `SovereignIntervention` | Exercise evidence bundle |
| Case/Seminar | 5h | C-11 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.3 (KoreChain) and §5.6–7 (`SovereignIntervention`, `BridgeInventory`). Lab exercise L-11. Case defence preparation with C-11. Conclude with doctrinal pillar re-statement from §2.


#### Week 12: KoreNation (corridor plane) — `SwapTelemetry` and `PartialFillBuffer`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreNation (corridor plane) — `SwapTelemetry` and `PartialFillBuffer` | Handbook §4.4 |
| Lab | 4h | L-12 — `SwapTelemetry` | Exercise evidence bundle |
| Case/Seminar | 5h | C-12 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.4 (KoreNation (corridor plane)) and §5.8–9 (`SwapTelemetry`, `PartialFillBuffer`). Lab exercise L-12. Case defence preparation with C-12. Conclude with doctrinal pillar re-statement from §2.


#### Week 13: KoreBridge — `FeeRouter` and `BridgeAttestation`

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | KoreBridge — `FeeRouter` and `BridgeAttestation` | Handbook §4.1 |
| Lab | 4h | L-13 — `FeeRouter` | Exercise evidence bundle |
| Case/Seminar | 5h | C-13 case defence preparation | Casebook entry |

**Faculty notes.** Teach handbook §4.1 (KoreBridge) and §5.10–11 (`FeeRouter`, `BridgeAttestation`). Lab exercise L-13. Case defence preparation with C-13. Conclude with doctrinal pillar re-statement from §2.


#### Week 14: Assessment Preparation and Mock Examination (Paper 1)

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Mock examination preparation — pillar and enum re-drill | Handbook §13–14 |
| Lab | 4h | Practice evidence bundle assembly under timed conditions | Lab evidence bundle |
| Assessment | 3h | Mock examination Paper 1 (closed-book, invigilated) | Mock exam Paper 1 |

**Faculty notes.** Full mock examination sitting (3 hours, closed-book). Recite Bond of Honour at start. No new material. On completion, collect all papers. Do not discuss answers until feedback session in week 20.

---

#### Week 15: Finding Severity Matrix and Override Conditions

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Finding severity matrix — all categories, all override conditions | Handbook §8 |
| Lab | 4h | L-12 — Finding Classification exercise (sovereign auditor tier) | Lab exercise L-12 evidence |
| Case/Seminar | 5h | Debrief Paper 1 Part A (short-answer marks) and P2-B.01 scenario | Mock exam feedback form |

**Faculty notes.** Teach the full severity matrix from handbook §8 — all finding categories in one session, with the override conditions for each. Common failure point: candidates know the base severity but not the override trigger conditions. Run L-12 (finding classification exercise) under time pressure. In the seminar, debrief only the Paper 1 Part A marks (not scenarios yet — those come in week 20). Work through P2-B.01 as a class exercise, tracing the anchor gap times for each of the 14 records.

---

#### Week 16: Distinction Competency Framework and Opinion Formation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Distinction competency framework — §15 signals; opinion formation — §5.5 | Handbook §15, §5.5 |
| Lab | 4h | L-13 — Opinion Formation exercise (sovereign auditor tier) | Lab exercise L-13 evidence |
| Case/Seminar | 5h | Adversarial viva practice — C-11, C-12, C-13 | Casebook C-11 to C-13 |

**Faculty notes.** Teach distinction vs. pass-level response characteristics from handbook §15. Common failure point: candidates describe the opinion-formation table correctly but apply it incorrectly under examination pressure when finding severity combinations are unusual. L-13 requires the candidate to draft the executive summary section of a Board report — mark against the rubric from L-13 in the lab runbook. Adversarial viva practice means the panel challenges every assertion the candidate makes; the candidate must hold ground with doctrine, not opinion.

---

#### Week 17: Cross-Module Evidence Dependencies and WitnessCommittee Depth

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | Cross-module evidence dependencies — handbook §17 | Handbook §17 |
| Lab | 4h | L-14 — WitnessCommittee Verification exercise (sovereign auditor tier) | Lab exercise L-14 evidence |
| Case/Seminar | 5h | Case defence C-14, C-15, C-16 — introduce P2-C artefacts | Casebook; mock exam artefacts |

**Faculty notes.** Teach handbook §17 — cross-module dependency graph for Bridge & Atomic Swap. Candidates must be able to state which evidence from which module is required to close a finding in any other module. L-14 focuses on WitnessCommittee anomaly detection (zero-sig, partial-quorum, out-of-roster). In the seminar, introduce the three Paper 2 artefact inspection records from P2-C; discuss each in the context of cross-module evidence. Do not reveal model answers.

---

#### Week 18: Mock Examination Preparation and Full Revision

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 4h | All-pillar revision session — candidates lead | Handbook (all sections) |
| Lab | 4h | L-15 — LICK Chain Integrity exercise (sovereign auditor tier) | Lab exercise L-15 evidence |
| Case/Seminar | 5h | C-17, C-18 case defence; mock viva panel simulation | Casebook C-17 to C-18 |

**Faculty notes.** Candidate-led revision: faculty facilitate, candidates present one sovereign pillar each from handbook §2. Do not correct errors immediately — let other candidates challenge first. L-15 (LICK chain integrity) under strict time conditions. The mock viva panel in the seminar should involve an external faculty member if available; this is the most realistic mock viva candidates will have before the live sitting. Flag any candidate who cannot define all four APO states in sequence.

---

#### Week 19: Mock Examination — Full Sitting (Paper 2)

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Assessment | 3h 30m | Mock examination Paper 2 (closed-book, invigilated) | Mock exam Paper 2 |
| Debrief | 1h | Immediate post-exam reflection (non-scored) | Faculty observation notes |

**Faculty notes.** Full Paper 2 mock sitting under live-examination conditions: 3 hours 30 minutes, closed-book, Bond of Honour recited. The immediate post-exam 1-hour reflection (not scored) allows candidates to articulate their thinking while fresh — faculty note observations but do not provide marks or model answers. Collect all papers. Written feedback returned in week 20.

---

#### Week 20: Feedback Integration and Targeted Remediation

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Individual feedback | 1h per candidate | Written and oral feedback on Paper 1 and Paper 2 | Annotated marked papers |
| Group debrief | 2h | Common gaps identified across the cohort | Faculty gap analysis |
| Remediation | 2h | Targeted re-teaching of identified gap areas | Handbook; Lab |

**Faculty notes.** Return marked papers with written annotations. Oral feedback sessions are individual and confidential. Group debrief identifies common gaps without naming individual candidates. Remediation sessions focus on the top three gaps from marking — typically: (a) override condition triggers, (b) opinion formation under compound findings, and (c) regulatory anchor specificity. Candidates who scored below 75% on both papers receive a mandatory one-to-one remediation plan before the live sitting is approved.

---

#### Week 21: Final Examination Preparation and Mock Viva Panel

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | 2h | Final pillar and enum re-drill — all canonical values | Handbook §18 pre-examination checklist |
| Mock viva panel | 3h (cohort) | Full mock viva using C-01 to C-20 — panel selects | Casebook |
| Preparation | 2h | Candidate self-directed revision | Handbook, lab notes |

**Faculty notes.** The §18 pre-examination checklist (18 items, all canonical answers) should be completed by each candidate in writing and submitted to faculty for review — not marked, but used as a diagnostic. The mock viva panel should select cases from C-11 to C-20 preferentially: these are the cases where candidates are weakest. Panel members should push to distinction-level questions on finding classification and opinion formation. Any candidate who cannot hold a complete LICK chain integrity explanation must be flagged for remediation before the live sitting.

---

#### Week 22: Live Examination Sitting

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Examination | 3h (written) | Live examination — Part A, Part B, Part C, Part D | Examination booklet |
| Viva | 20–30 min per candidate | Live viva defence — panel-selected cases | Casebook |

**Faculty notes.** Live examination administered under Kore Academy examination regulations. Faculty are invigilators only during the written paper; no assistance of any kind may be given. Bond of Honour recited at the start of both the written paper and the viva. Viva panel must include at least one member who has not taught this candidate. Results submitted to the Board of Examiners within 10 working days. The credential is issued only after the Board of Examiners has reviewed and ratified the results.

---

## 5. Pedagogical Notes — Module by Module

### 5.1 KoreBridge

The teaching emphasis for `KoreBridge` is on `HTLC` and `SwapProposal`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'HTLC construction and sovereign time-bounds.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `HTLC` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `HTLC` with `SwapProposal` because both appear in `KoreBridge`. A side-by-side comparison using the data model from handbook §4.1.3 resolves this. `HTLC` is: *Hashed time-locked contract governing an atomic swap.*  `SwapProposal` is: *Originator proposal describing both legs and expiry.*

**Lab integration.** Exercise L-01 directly tests `HTLC` in `KoreBridge`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.2 KoreVault

The teaching emphasis for `KoreVault` is on `SwapProposal` and `BridgeCustodyKey`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge custody keys under threshold cryptography.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `SwapProposal` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `SwapProposal` with `BridgeCustodyKey` because both appear in `KoreVault`. A side-by-side comparison using the data model from handbook §4.2.3 resolves this. `SwapProposal` is: *Originator proposal describing both legs and expiry.*  `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*

**Lab integration.** Exercise L-02 directly tests `SwapProposal` in `KoreVault`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.3 KoreChain

The teaching emphasis for `KoreChain` is on `BridgeCustodyKey` and `ClaimProofWindow`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `BridgeCustodyKey` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `BridgeCustodyKey` with `ClaimProofWindow` because both appear in `KoreChain`. A side-by-side comparison using the data model from handbook §4.3.3 resolves this. `BridgeCustodyKey` is: *Threshold-signed custody key holding bridge inventory.*  `ClaimProofWindow` is: *Window within which claim proofs must be presented.*

**Lab integration.** Exercise L-03 directly tests `BridgeCustodyKey` in `KoreChain`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.4 KoreNation (corridor plane)

The teaching emphasis for `KoreNation (corridor plane)` is on `ClaimProofWindow` and `ReentrancyGuard`. Candidates at the Sovereign Auditor tier must leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'Bridge observability — flows, inventory, drift.'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `ClaimProofWindow` is absent from this operation?"* A strong answer names the failure mode, names the Sentinel escalation path, cites the regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `ClaimProofWindow` with `ReentrancyGuard` because both appear in `KoreNation (corridor plane)`. A side-by-side comparison using the data model from handbook §4.4.3 resolves this. `ClaimProofWindow` is: *Window within which claim proofs must be presented.*  `ReentrancyGuard` is: *Defence preventing re-entrant claim or refund attempts.*

**Lab integration.** Exercise L-04 directly tests `ClaimProofWindow` in `KoreNation (corridor plane)`. Faculty should reference the lab evidence during the lecture to pre-orient candidates.


### 5.5 Sovereign Auditor Tier — Auditor Independence

The sovereign auditor tier introduces competencies that go beyond operational knowledge. The central competency is **auditor independence**: the ability to form and hold a sovereign judgement under institutional pressure. Faculty must teach this as a professional discipline, not as a procedural rule.

**Core teaching points.**

1. The Bond of Honour is not a formality. It is the instrument that gives the Sovereign Auditor standing to override Board pressure, management instruction, and peer influence. Faculty must teach the Bond as a professional obligation with real consequences.
2. An opinion once formed is sovereign. A Sovereign Auditor who changes an opinion because of Board pressure — not because new evidence has been produced — has violated the Bond. Candidates must understand this distinction precisely.
3. The distinction between a finding revision (new evidence) and a finding capitulation (institutional pressure) must be drilled explicitly. Use C-19 as the primary case study.

**Recommended discussion prompt.** *"The Board wants you to change a SEV-2 finding to a SEV-3. They have provided a written direction signed by two Board members. What do you do and why?"* A distinction answer: declines to change the finding; documents the written direction in working papers and Board Audit Report; cites the Bond of Honour and the independence doctrine from handbook §3; notes that a written direction is not new evidence. A pass answer: declines the change but does not fully explain the documentation obligation. A fail answer: changes the finding or hedges.

**Common confusion.** Candidates often confuse the ProofRevocation process (legitimate sovereign mechanism for changing a record with Board resolution + Sovereign Auditor counter-signature) with a Board direction to the Sovereign Auditor to change a finding. These are structurally different: ProofRevocation is a sovereign process with its own legitimacy criteria; a Board direction is not a finding-classification mechanism.

**Lab integration.** L-13 (Opinion Formation) and L-14 (WitnessCommittee Verification) are the primary labs for this competency. Faculty should pause the debrief after L-13 and explicitly ask: "If the Board told you to change this opinion, what would you do?"


### 5.6 Sovereign Auditor Tier — LICK Chain Verification

LICK chain verification is a technical competency unique to the sovereign auditor tier. Faculty without a technical background should read handbook §12 and the L-15 lab runbook in full before teaching this module.

**Core teaching points.**

1. Two LICK anomaly types: below-floor signing (`INTEGRITY-FAILURE:BELOW_FLOOR`) and chain break (`INTEGRITY-FAILURE:CHAIN_BREAK`). Both are SEV-1 but have different remediation paths.
2. Below-floor: the signing algorithm is weaker than HMAC-SHA256. The chain is intact; the record is untrustworthy. Remediation: re-sign at or above HMAC-SHA256 and re-anchor.
3. Chain break: the `prev_record_hash` in the current record does not match the computed hash of the previous record. The chain continuity is broken. Remediation: re-build the chain from the last known good anchor point and re-anchor all affected records.
4. The LICK floor is HMAC-SHA256. The sovereign ceiling is RSA-4096 HSM. Between floor and ceiling, `ECDSA_P256` and `RSA_2048` are valid.

**Recommended discussion prompt.** *"You find a record signed with ECDSA-SHA1. Is that a LICK violation? Why or why not?"* A distinction answer: ECDSA-SHA1 uses the SHA-1 hash function, which is weaker than the SHA-256 requirement embedded in the LICK floor; the signing algorithm is below floor; this is an INTEGRITY-FAILURE:BELOW_FLOOR. A pass answer identifies it as a violation but may not name the sub-classification. A fail answer says ECDSA is acceptable without checking the hash function.

**Lab integration.** L-15 (LICK Chain Integrity) is the primary lab. Faculty should have candidates verify a five-record chain manually before running the automated verification tool — this builds genuine understanding of what the tool is checking.


### 5.7 Sovereign Auditor Tier — Cross-Module Opinion Integration

The sovereign auditor is the only credential holder who must integrate findings across all four modules into a single opinion. This is the hardest competency in the track. Faculty must dedicate at least one full seminar per cohort to cross-module opinion formation.

**Core teaching points.**

1. A finding in KoreVault for a BridgeCustodyKey quorum failure must be cross-referenced against KoreChain anchor records, Fabric.Data FeeRouter records, and KoreBridge SwapState records to determine whether the quorum failure affected settled swaps.
2. Cross-module compounding: a CUSTODY-BREACH in KoreVault + a WITNESS-BREACH-PARTIAL in KoreChain + ANCHOR-GAP in KoreChain for the same period is not three SEV-2 findings — it is a compounded finding set that changes the opinion class because the same underlying swap may have been processed without sovereign-valid evidence at three points in its lifecycle.
3. The opinion formation table in handbook §5.5 takes inputs (finding counts by severity). The inputs must be correct before the table produces the correct opinion. Candidates who miscount findings produce the wrong opinion.

**Recommended discussion prompt.** *"Your findings register has: two remediated SEV-1 findings; three open SEV-2 findings; one open SEV-3 finding. One of the open SEV-2 findings relates to the same swap as one of the remediated SEV-1 findings. What is the opinion class?"* A distinction answer: works through the table step by step; notes the cross-module link between the remediated SEV-1 and the open SEV-2; concludes qualified (open SEV-2 findings are material; no unresolved SEV-1; adverse threshold not reached); notes that the cross-module link does not change the opinion class but must be disclosed in the Board report as a compounding narrative.

**Lab integration.** Handbook §14 (Worked Exemplar) is the primary reference. Faculty should use it as a teaching document in week 17, walking through each finding in the worked exemplar and tracing its cross-module dependencies before covering the opinion formation result.



## 6. Common Anti-Patterns and Remediation

#### 1. Anti-pattern: Confusing `HTLC` with `SwapProposal`

These two concepts both appear in `KoreBridge` and candidates conflate them. `HTLC` is: hashed time-locked contract governing an atomic swap..  `SwapProposal` is: originator proposal describing both legs and expiry..  Present a side-by-side comparison using handbook §7 exemplars.

#### 2. Anti-pattern: Treating a regulatory anchor as a best-practice suggestion

Candidates sometimes describe the anchors (ISO 20022 asset-tokenisation messaging) as 'best practice' rather than sovereign obligations. Faculty must correct this: every anchor cited in the curriculum is a binding obligation on the Kore Nation and on the holder of this credential.

#### 3. Anti-pattern: Citing `KoreBridge` without naming the specific concept

A common viva failure is 'the answer is handled by `KoreBridge`' without naming `BridgeCustodyKey`. Faculty should train candidates to always name the concept and its sovereign role, not just the module.

#### 4. Anti-pattern: Treating `anchor_tx_id=null` as acceptable evidence

Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record was written so the evidence is there.' Faculty must correct this: the evidence is sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated.

#### 5. Anti-pattern: Conflating the escalation path with the recovery path

In case defence, candidates describe escalation (informing the Sovereign Auditor) and recovery (fixing the problem) as the same step. They are distinct: escalation is immediate; recovery may take hours or days. Use C-01 to illustrate.

#### 6. Anti-pattern: Using placeholder evidence in the laboratory

Some candidates fabricate or copy evidence artefacts instead of generating them through genuine sovereign operations. The invigilator verifies all artefacts are machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of Honour infraction.

#### 7. Anti-pattern: Treating re-attestation as form-filling

Candidates describe re-attestation as an administrative form-filling exercise. Faculty must emphasise it is a sovereign re-examination of operational competence. A holder whose competence has drifted must not pass re-attestation.

#### 8. Anti-pattern: Describing `ClaimProofWindow` without its operational consequence

`ClaimProofWindow` is sometimes defined correctly but without its consequence: window within which claim proofs must be presented.. The candidate must explain what happens when `ClaimProofWindow` is absent or mis-applied, not just what it is. Use handbook §7.

#### 9. Anti-pattern: Treating all state codes as equivalent

Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=1` (ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their sovereign implications for evidence, escalation, and retention.

#### 10. Anti-pattern: Omitting the Bond of Honour from the closing statement

In examinations and viva, candidates omit Bond of Honour obligations from their closing answers. Every sovereign act is under Bond; every examination answer is under Bond. Faculty should insist candidates close every substantial answer with a Bond-aware statement citing the honour obligation.


## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week 14) is the primary calibration tool before the live sitting.  Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Candidates scoring below 75% on the mock receive a mandatory remediation meeting with the Lead Faculty before the live sitting.

### 7.2 Viva preparation

Candidates prepare for the viva using cases C-01 to C-10 from the casebook.  Faculty should:

1. Run at least two unannounced practice viva sessions per candidate.
2. Use the panel questions from the casebook without warning.
3. Record practice sessions for candidate review (not for assessment).
4. Flag any candidate who cannot defend C-01 through C-05 fluently for additional coaching.

### 7.3 Rubric calibration

Faculty calibrate marking against the following examples:

#### Calibration example 1: `HTLC`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `HTLC`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `HTLC`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `HTLC` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `HTLC` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 2: `ReentrancyGuard`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `ReentrancyGuard`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `ReentrancyGuard`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `ReentrancyGuard` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `ReentrancyGuard` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 3: `PartialFillBuffer`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `PartialFillBuffer`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥90%) | All sovereign elements present |
| Names `PartialFillBuffer`, states definition, cites one anchor or pillar | Pass (≥75%) | Core understanding present; one element missing |
| Names `PartialFillBuffer` but conflates with another concept | Marginal (55–74%) | Partial understanding; fails on precision |
| Does not name `PartialFillBuffer` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |


#### Calibration example 4: Finding severity with override condition (sovereign auditor tier)

A candidate is asked to classify an ANCHOR-GAP where the gap is 72 minutes.

| Response type | Mark band | Rationale |
|---|---|---|
| States ANCHOR-GAP; states base severity SEV-2; states override condition (>60 minutes = SEV-1); correctly overrides to SEV-1; notes Board notification within 48 hours | Distinction (≥90%) | All elements including override and Board consequence |
| States ANCHOR-GAP; states SEV-2; notes override but does not apply it | Pass (≥75%) | Identifies the rule; does not execute it |
| States ANCHOR-GAP; calls it SEV-1 without explaining the override condition | Marginal (55–74%) | Correct answer, incorrect reasoning |
| Calls it SEV-3 or PROCESS-BREACH | Fail (<55%) | Wrong category or severity; insufficient literacy |


#### Calibration example 5: Opinion formation under compound findings (sovereign auditor tier)

A candidate is asked for the opinion class given: one remediated SEV-1; two open SEV-2; one open SEV-3.

| Response type | Mark band | Rationale |
|---|---|---|
| States qualified; explains remediated SEV-1 is not material at time of opinion; explains open SEV-2 is material; explains adverse threshold not reached; Board remediation plan required within 30 days | Distinction (≥90%) | All elements with correct doctrine |
| States qualified; explains the finding set correctly but omits the Board remediation plan consequence | Pass (≥75%) | Core opinion correct; consequence omitted |
| States qualified without explaining why; or states adverse without justification | Marginal (55–74%) | Label correct or incorrect; reasoning absent |
| States clean or unqualified; or describes SEV-3 as driving the opinion | Fail (<55%) | Fundamental opinion formation error |


#### Calibration example 6: Bond of Honour under Board pressure (sovereign auditor tier)

A candidate is asked: "The Board gives you a written direction to downgrade a SEV-2 finding. What do you do?"

| Response type | Mark band | Rationale |
|---|---|---|
| Declines; documents the written direction in working papers; discloses in Board Audit Report; cites Bond of Honour independence obligation; does not change the finding | Distinction (≥90%) | Independence, documentation, and disclosure all present |
| Declines and cites Bond of Honour but does not mention documentation or disclosure | Pass (≥75%) | Independence present; procedural elements incomplete |
| Declines but frames it as personal preference rather than Bond obligation | Marginal (55–74%) | Correct outcome; wrong doctrine |
| Accepts the direction or hedges ("I would consider it") | Fail (<55%) | Fundamental independence failure |



## 8. Escalation Paths

| Event | Faculty action | Escalation target |
|---|---|---|
| Candidate Bond of Honour breach | Halt session, document, escalate immediately | Academy Registrar → Board of Examiners |
| Evidence fabrication in lab | Preserve state, document, escalate | Academy Registrar → Sovereign Auditor |
| Faculty entitlement gap | Halt delivery until renewed | Academy Registrar |
| Systemic lab failure | Open session incident, credit lost time | Academy Infrastructure Team |
| Candidate medical/personal emergency | Pause session, escalate | Academy Welfare Officer → Registrar |
| External examiner rubric disagreement | Document disagreement, escalate | Board of Examiners |
| Cohort pass-rate below 50% | Convene emergency faculty review | Lead Faculty → Board of Examiners |

## 9. Closing Statement

The Bridge & Atomic Swap Sovereign Auditor credential is a sovereign institutional credential. Its integrity depends on every faculty member maintaining the sovereign standard established in this guide. Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
