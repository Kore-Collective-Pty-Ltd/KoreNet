$f = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\external-anchors\associate\04-mock-exam.md'
$extra = @'

---

## 15. Appendix E -- Section A Worked Examples (Examiner Calibration)

This appendix provides calibration examples for Section A marking. Examiners use these to ensure consistent application of the 3/2/1/0 scale across the examination cohort.

### E.1 — Calibration example for A.02 (ConfirmationDepth failure)

**Candidate response (3 marks awarded).** When a Bitcoin anchor fails to reach depth 6 within the ReorgWindow, the system transitions the record to STUCK (state_code=5). A Sentinel CASE_OPEN is opened on the operator persona. The operator halts downstream work, attempts re-confirmation, and if depth 6 is not reached after three attempts escalates to CASE_ELEVATED with Sovereign Auditor engagement. All re-attempt records are retained for seven years.

**Examiner note.** Full marks: correct state code, correct sentinel action, correct escalation path, retention cited. All four elements present.

**Candidate response (2 marks awarded).** When Bitcoin confirmation fails, the record becomes stuck and Sentinel opens a case. The operator must try to re-confirm and escalate if it does not work.

**Examiner note.** Two marks: correct concept, Sentinel action named, but state_code not cited, escalation threshold not specified (three attempts), retention not mentioned.

**Candidate response (1 mark awarded).** If Bitcoin does not confirm in time, the operator gets an alert and tries again.

**Examiner note.** One mark: identifies the concept; no enum, no Sentinel detail, no retention, no escalation path.

### E.2 — Calibration example for A.16 (ExternalChainObserver rejection)

**Candidate response (3 marks awarded).** The ExternalChainObserver rejects a co-signature when its independently observed depth is below the sovereign constant (6 Bitcoin, 12 Ethereum, 19 TRON), when the transaction hash does not match, or when its node is out of sync. The immediate consequence is a ForensicLedger rejection entry, the record is held at CONFIRMED=3 without advancing to FINALIZED=4, and a CASE_OPEN is raised on the adapter operator persona.

**Examiner note.** Full marks: all three rejection conditions named, correct state behaviour (held at CONFIRMED not FINALIZED), correct Sentinel action, ForensicLedger entry cited.

**Candidate response (2 marks awarded).** The observer rejects when the depth is not enough. The record stays at CONFIRMED and a case is opened.

**Examiner note.** Two marks: correct outcome (held at CONFIRMED), Sentinel action referenced, but only one rejection condition named (depth), no hash mismatch or sync condition, no ForensicLedger entry cited.

**Candidate response (1 mark awarded).** The observer says no if the transaction is not confirmed enough.

**Examiner note.** One mark: identifies the concept; no specifics on depth constants, no sovereign consequence described.

### E.3 — Common full-mark patterns for Section A

The following patterns, when present, reliably indicate a 3-mark answer:

1. State code cited by number and name (e.g., `CONFIRMED=3`, not just "confirmed").
2. SLO cited by value (90 seconds write, 300 seconds batch), not merely "within time".
3. Regulatory anchor cited by full name, not just "regulation" or "FATF".
4. Seven-year retention mentioned at least once per answer where evidence is discussed.
5. Sentinel action named (CASE_OPEN or CASE_ELEVATED), not merely "an alert is sent".

Examiners who are uncertain about a borderline 2/3 mark should ask: does the candidate demonstrate that they would know what to do in a production incident, or merely that they have read the concept name?

---

## 16. Appendix F -- Common Misconceptions and Anti-Patterns

This appendix lists misconceptions that recur across cohorts. Examiners should not penalise candidates for absence of these patterns, but should award reduced marks where these errors are present.

### F.1 — Confirmation depth misconceptions

**Misconception.** "The confirmation depth for all chains is the same and can be set by the operator."

**Correction.** Confirmation depths are sovereign constants: Bitcoin 6, Ethereum 12, TRON 19. They are not configurable by operator discretion. An operator who claims to have reduced a confirmation depth without sovereign authorisation has committed a sovereign doctrine violation.

**Misconception.** "FINALIZED can be set as soon as the transaction appears on-chain."

**Correction.** FINALIZED (state_code=4) requires both the sovereign confirmation depth AND the ExternalChainObserver co-signature. A record advanced to FINALIZED without both requirements is inadmissible before the Board of Examiners.

### F.2 — Fee oracle misconceptions

**Misconception.** "The fee oracle sets the fee to whatever the market charges."

**Correction.** The FeeMarketOracle applies a sovereign formula: 1.25 x base_fee + 2 gwei priority, with a hard ceiling of 200 gwei. Any fee quote above 200 gwei triggers a suspension and requires Sovereign Treasurer authorisation. The oracle does not pass through the raw market fee.

**Misconception.** "The fee ceiling can be waived by the operator."

**Correction.** Only the Sovereign Treasurer may authorise a fee ceiling waiver. The waiver must be recorded as a governance event, anchored on KoreChain, and each transaction executed under the waiver must reference the waiver in the ForensicLedger. An operator-level waiver is a sovereign doctrine violation.

### F.3 -- Evidence and retention misconceptions

**Misconception.** "Corrected records replace the original records."

**Correction.** Corrected records are additive. The original record, the error entry, the corrective entry, and the corrective action narrative are all retained for seven years. The Board of Examiners requires the full history, not just the final state.

**Misconception.** "The seven-year retention period starts from when the record is corrected."

**Correction.** The seven-year retention period starts from the date of the original event, not from the date of correction. A corrected record created in year 3 is retained until year 10 from the original event.

### F.4 -- AnchorRateLimit misconceptions

**Misconception.** "The rate limit resets when the operator submits a new corridor."

**Correction.** The AnchorRateLimit is per-corridor per KoreChain cycle (15 minutes). Each corridor has its own limit. The limit resets at the KoreChain cycle boundary, not on the operator's schedule. A corridor that has exhausted its limit must wait for the next cycle; there is no manual reset.

### F.5 -- Bond of Honour misconceptions

**Misconception.** "The Bond of Honour is only relevant during examinations."

**Correction.** The Bond of Honour is a continuous obligation. A holder of the KN-A-DLT-EA credential is under Bond of Honour at all times while exercising credential-scope authority. Any sovereign evidence gap, unexplained delay, or unauthorised modification of an anchor record is a potential Bond of Honour matter, not merely an operational incident.

---

## 17. Appendix G -- Examination Preparation Self-Assessment

Candidates preparing for the live sitting may use the following self-assessment checklist. Each item maps to a pillar or section of this mock examination.

### G.1 -- Conceptual readiness

| Item | Confident | Needs review |
|---|---|---|
| Can state all 7 sovereign pillars from memory | | |
| Can state all 15 governing concept names and definitions | | |
| Can state confirmation depths for Bitcoin, Ethereum, TRON | | |
| Can state the FeeMarketOracle formula and fee ceiling | | |
| Can state the write SLO and batch SLO values | | |
| Can state all 5 regulatory anchors by full name | | |
| Can state the TransactionState enum values and names | | |
| Can state the AnchorWallet custody model (3-of-5) | | |
| Can state the KoreChain cycle interval | | |
| Can state the retention period | | |

### G.2 -- Applied readiness

| Item | Confident | Needs review |
|---|---|---|
| Can identify a sovereign evidence gap from an artefact | | |
| Can identify a premature FINALIZED record | | |
| Can identify an AnchorRateLimit breach | | |
| Can identify a fee ceiling breach and state the correct action | | |
| Can describe the ExternalChainObserver co-signing process | | |
| Can describe the ForensicLedger gap-fill procedure | | |
| Can describe the EvidenceRecoveryKit activation conditions | | |
| Can apply a regulatory anchor to a specific scenario | | |
| Can draft a corrective action statement under Bond of Honour | | |
| Can describe the Section B gate threshold and its consequence | | |

### G.3 -- Examination technique readiness

| Item | Confident | Needs review |
|---|---|---|
| Can write a 3-6 sentence answer that cites an enum by number and name | | |
| Can structure a scenario answer with doctrinal conflict identification | | |
| Can list evidence artefacts in numbered form | | |
| Can write 1,200 words on a doctrinal topic with five required components | | |
| Can manage time across four sections in three hours | | |

---

## 18. Appendix H -- Section B and C Rubric Cross-Reference

This cross-reference maps each Section B sub-question and Section C question to the doctrinal pillars and sovereign constants it primarily tests.

| Question | Primary pillar | Secondary pillar | Key constants |
|---|---|---|---|
| B.01.1 | Pillar 4 (Re-org tolerance) | Pillar 5 (Forensics) | Bitcoin depth 6, STUCK=5 |
| B.01.2 | Pillar 7 (Evidence scrutiny) | Pillar 2 (Lifecycle) | 7-year retention |
| B.01.3 | Pillar 7 (Evidence scrutiny) | Pillar 5 (Forensics) | FATF Rec 15, EU MiCAR, UK FCA |
| B.02.1 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | 200 gwei ceiling, PENDING=1 |
| B.02.2 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | KoreChain anchor, ForensicLedger |
| B.02.3 | Pillar 3 (Fee posture) | Pillar 5 (Forensics) | EU MiCAR, FATF Rec 15 |
| B.03.1 | Pillar 4 (Re-org tolerance) | Pillar 5 (Forensics) | TRON depth 19, CONFIRMED=3 |
| B.03.2 | Pillar 3 (Fee posture) | Pillar 2 (Lifecycle) | AnchorRateLimit, 15-min cycle |
| B.03.3 | Pillar 5 (Forensics) | Pillar 7 (Evidence scrutiny) | FATF Rec 15, observer independence |
| C.01.1 | Pillar 2 (Lifecycle) | Pillar 7 (Evidence scrutiny) | 90s SLO, null anchor_tx_id |
| C.01.2 | Pillar 2 (Lifecycle) | Pillar 7 (Evidence scrutiny) | CASE_ELEVATED, 7-year retention |
| C.02.1 | Pillar 4 (Re-org tolerance) | Pillar 7 (Evidence scrutiny) | TRON depth 19, observer_cosigned |
| C.02.2 | Pillar 4 (Re-org tolerance) | Pillar 2 (Lifecycle) | CONFIRMED=3, FINALIZED=4 |
| C.03.1 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | AnchorRateLimit, 100% suspension |
| C.03.2 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | CASE_ELEVATED, MAS PS-N02 |

---

## 19. Corrigenda and Document Information

### 19.1 Document information

| Field | Value |
|---|---|
| Document reference | KN-CM-DLT-EA-A-001 / 04-mock-exam.md |
| Credential | KN-A-DLT-EA -- External Anchors -- Associate |
| Version | 1.0 |
| Status | Active |
| Issuing authority | KoreNet Academy Board of Examiners |
| Sovereign constants version | See Appendix A |
| Retention | 7 years from date of first sitting |

### 19.2 Corrigenda

No corrigenda are recorded against this version. Corrections to sovereign constants are issued by the Board of Examiners and take effect from the date of issue. Candidates are notified by their Faculty Principal of any correction that affects a scheduled sitting.

### 19.3 Acknowledgement

This examination was produced under Bond of Honour by credentialled Faculty. The model answers reflect doctrine in force at the time of production. Any Faculty member who identifies a doctrinal error must raise it with the Board of Examiners before the sitting date; no correction may be communicated to candidates informally.

*End of document.*
'@
Add-Content -Path $f -Value $extra -Encoding UTF8
(Get-Content $f).Count
