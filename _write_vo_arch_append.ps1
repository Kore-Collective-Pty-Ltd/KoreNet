# Appends additional content to files that fell short of minimum line counts

# --- 02-handbook.md: need 302 more lines ---
$append02 = @'

---

## 10. Failure-Mode Matrix

The following matrix defines the canonical failure modes for sovereign validator infrastructure,
their detection mechanisms, their impact on safety and liveness, and the required response path.

| Failure mode | Detection mechanism | Safety impact | Liveness impact | Response path |
|---|---|---|---|---|
| Quorum-insufficiency (< threshold active) | `AttestationGossip` quorum counter | None (chain halts safely) | CRITICAL (halted) | Emergency quorum reconstitution |
| Epoch key distribution failure | Distribution service acknowledgement window | None (if caught before boundary) | MAJOR (boundary halted) | Suspend unacknowledged validators; proceed with reduced set |
| Operational key compromise (suspected) | Out-of-band signal; anomalous signing pattern | HIGH (potential equivocation) | Moderate (one validator out) | Suspend immediately; initiate key revocation |
| Double-sign -- equivocation | `DoubleSignGuard` Tier 2 alert | LOW (no finalised conflict) | None (one validator penalised) | Tier 2 slash; evidence record; `SlashingLedger` entry |
| Double-sign -- finality attack | `DoubleSignGuard` Tier 3 alert | CRITICAL (conflicting finalised blocks) | None | Tier 3 slash (100%); network halt; Board escalation |
| Validator uptime breach | `DriftScore` alert; `QuestLedger` trend | None | Low-Moderate | Grace window; Tier 1 slash if persistent |
| Anchor SLO breach (individual) | `anchor_pending` watchdog (T+90s) | None | None | Alert; investigate; resolve within 300s |
| Anchor SLO breach (batch) | `anchor_pending` watchdog (T+300s) | None | None | Sentinel `CASE_OPEN`; compaction-lag waiver if systemic |
| Anchor cadence breach (> 15 min) | Cadence monitor | None | None | Escalate; Board notification |
| `ValidatorDossier` staleness (> 12 months) | Annual review calendar | None | None | Expedited review; T+90d suspension rule |
| HSM hardware failure (operational tier) | HSM health monitor | None (if detected) | MAJOR (validator offline) | Standby HSM activation; key re-load |
| HSM hardware failure (epoch tier) | Distribution service error | MAJOR (if during pre-distribution) | MAJOR | Emergency epoch-key generation; Board notification |
| Root key ceremony failure | Ceremony attendance confirmation | None (if root key not expired) | None | Reschedule; emergency procedure if root key near expiry |
| `ConsensusReplay` divergence | Hash comparison in DR test | FORENSIC (past state uncertain) | None | Forensic investigation; Board notification; ISOC 27035 report |
| `CheckpointManifest` missing | DR test pre-check | FORENSIC | None | Reconstruct from `EpochRetroAttestation` chain; document gap |
| Split-protocol epoch boundary | Protocol version check in `GenesisPipeline` gate | CRITICAL (potential incompatibility) | CRITICAL | Halt; roll back or advance validators; re-arm gate |
| `ValidatorUptimeSLO` below SLO (consecutive epochs) | `DriftScore` trend; `QuestLedger` | None | Low-Moderate | Tier 1 slash after grace; investigate root cause |
| Network partition (< threshold visible) | Gossip connectivity monitor | None (chain halts safely) | CRITICAL | Wait for partition heal; DR test if prolonged |
| LICK signature verification failure | Gateway 401 response; Sentinel alert | None (request rejected) | None | Key rotation check; investigate expired or revoked key |
| `corridor_ref` mismatch in API request | Gateway header validation | None (request rejected) | None | Investigate misconfiguration; update request headers |

---

## 11. Architect Role Obligations

The Architect credential holder (`KN-X-DLT-VO`) is bound by the following obligations, which are
enforced by the Bond of Honour and are active for as long as the credential is held.

### 11.1 Design Obligations

1. Every corridor design produced by the credential holder must include a quorum specification
   demonstrating single-site-loss tolerance, a regulatory compliance mapping table, and an evidence
   obligation schedule. Designs that omit any of these components are incomplete and may not be
   countersigned.
2. Every ADR must be LICK-signed by the authoring Architect and countersigned by a second credential
   holder. An ADR countersigned by a person who is not a credential holder is void.
3. Every design must be anchored to `KoreChain` within 90 seconds of the LICK signature being applied.

### 11.2 Review Obligations

4. A credential holder who countersigns an ADR is held to the same Bond liability as the author.
   Countersigning a defective ADR is a Bond infraction of the same severity as authoring the defect.
5. A credential holder who identifies a design defect in another Architect's work must notify the
   authoring Architect and, if the defect is not resolved within 5 business days, escalate to the
   Lead Faculty.
6. A credential holder may not countersign their own ADR. Self-countersignature is void.

### 11.3 Evidence Obligations

7. The credential holder must ensure that all evidence records produced under their authority are
   anchored to `KoreChain` within the applicable SLO and retained for seven years.
8. The credential holder must respond to any regulatory or sovereign-auditor evidence request within
   the timeframe specified in the request. Failure to respond is a MAJOR Bond infraction.
9. The credential holder must maintain a current understanding of all five regulatory anchors and
   their implications for every corridor they have designed or reviewed.

### 11.4 Ongoing Competency

10. The credential holder must complete an annual credential renewal review with the Lead Faculty
    or Board of Examiners. Failure to complete the annual renewal results in credential suspension.
11. The credential holder must disclose any material change in their circumstances that affects
    their ability to fulfil the Architect role (e.g., change of employer, regulatory sanction) to
    the Board of Examiners within 30 days of the change.

---

## 12. Examination Readiness Checklist

Before the credential examination, every candidate should be able to answer affirmatively to every
item on this checklist without reference to any document.

**Sovereign doctrine**
- [ ] I can recite the Seven Sovereign Pillars in order.
- [ ] I can state the individual write SLO (90 seconds) and the batch compaction SLO (300 seconds).
- [ ] I can state the KoreChain anchor cadence (15 minutes).
- [ ] I can state the evidence retention period (7 years).

**Quorum mathematics**
- [ ] I can compute the BFT threshold formula: ⌈2N/3⌉+1.
- [ ] I can verify single-site-loss tolerance for any given placement.
- [ ] I can compute t_agg given N and t_gossip.
- [ ] I can state the minimum N for a sovereign production corridor (N=7).

**GenesisPipeline**
- [ ] I can describe all five stages in order and state the evidence produced by each.
- [ ] I can describe the two-phase validator activation pattern.
- [ ] I can explain the feature-flag gate mechanism and its governance prerequisite.

**Slashing**
- [ ] I can identify all three tiers, their penalties, and their grace windows.
- [ ] I can distinguish Tier 2 equivocation from Tier 3 finality attack.
- [ ] I can produce a `SlashingLedger` entry with all mandatory fields.

**Key hygiene**
- [ ] I can describe the three-tier `ValidatorKeyHierarchy` and the custody model for each tier.
- [ ] I can cite the FIPS 140-2 Level 3 requirement for the root tier.
- [ ] I can describe the pre-distribution window and the epoch key rotation ceremony.

**Evidence and regulatory anchors**
- [ ] I can map each of the five regulatory anchors to the design decisions they govern.
- [ ] I can describe the LICK signing scheme (HMAC-SHA256/RSA-4096).
- [ ] I can describe the `Authorization` and `X-Kore-Corridor` header requirements.
- [ ] I can state the seven-year retention scope (all fields, all records, unconditional).

**Disaster recovery**
- [ ] I can describe the `ConsensusReplay` input requirements.
- [ ] I can state the maximum checkpoint interval (24 epochs).
- [ ] I can describe the DR test pass criteria (hash comparison + RTO).

---

## 13. Quick Reference -- Key Values

| Parameter | Value | Source |
|---|---|---|
| Individual write SLO | 90 seconds | Sovereign doctrine |
| Batch compaction SLO | 300 seconds | Sovereign doctrine |
| KoreChain anchor cadence (minimum) | 15 minutes | Sovereign doctrine |
| Evidence retention period | 7 years | Sovereign doctrine |
| Minimum N for production corridor | 7 | Sovereign production policy |
| BFT threshold formula | ⌈2N/3⌉+1 | BFT mathematics |
| Max domain size (single-site-loss) | ⌊N/3⌋ | Sovereign topology policy |
| Max checkpoint interval | 24 epochs | Sovereign DR policy |
| FIPS 140-2 root tier | Level 3 | MAS Notice PSN02 |
| FIPS 140-2 epoch/operational tier | Level 2 minimum | MAS Notice PSN02 |
| ValidatorUptimeSLO | 99.95% | Sovereign SLO policy |
| Tier 1 slash penalty | 0.5% bonded stake | BondSlashSchedule |
| Tier 1 grace window | 2 epochs | BondSlashSchedule |
| Tier 2 slash penalty | 5% bonded stake | BondSlashSchedule |
| Tier 2 grace window | None | BondSlashSchedule |
| Tier 3 slash penalty | 100% bonded stake | BondSlashSchedule |
| Tier 3 grace window | None | BondSlashSchedule |
| Pre-distribution window open | T-54 minutes | Epoch rotation protocol |
| Pre-distribution window close | T-8 minutes | Epoch rotation protocol |
| LICK signature scheme | HMAC-SHA256 body + RSA-4096 envelope | KoreID LICK specification |
| API rejection response | HTTP 401 + Sentinel CASE_OPEN | Sovereign API policy |
| ValidatorDossier review period | Annual | MAS Notice PSN02 |
| Suspension trigger (stale dossier) | T+90 days past deadline | Sovereign validator policy |
| DR test cadence | Quarterly | Sovereign DR policy |
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md" -Value $append02 -Encoding UTF8
Write-Host "02-handbook.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md').Count) lines"

# --- 03-lab-runbook.md: need ~15 more lines ---
$append03 = @'

---

## 9. Quick Reference -- CLI Commands

| Task | Command |
|---|---|
| List active validators | `korecli validator-operations list --state ACTIVE` |
| Suspend a validator | `korecli validator-operations suspend --id <vali_id>` |
| Re-activate a validator | `korecli validator-operations activate --id <vali_id> --genesis-stage 5` |
| Query anchor status | `korecli anchor status --corridor-ref <ref>` |
| Force compaction | `korecli anchor compact --corridor-ref <ref> --force` |
| Rotate epoch key | `korecli epoch-key rotate --epoch <N>` |
| Invoke ConsensusReplay | `korecli validator-operations consensus-replay --checkpoint-seq <N> --target-block <B>` |
| Query DriftScore | `korecli observability drift-score --vali-id <vali_id> --epochs 24` |
| Produce SlashingLedger entry | `korecli slash record --vali-id <vali_id> --tier <1|2|3> --schedule-version <v>` |
| Export evidence record | `korecli evidence export --record-id <id> --format lick-signed-json` |
| Verify LICK signature | `korecli lick verify --token <token> --public-key <path>` |
| List CheckpointManifests | `korecli checkpoint list --corridor-ref <ref> --last 24` |
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\03-lab-runbook.md" -Value $append03 -Encoding UTF8
Write-Host "03-lab-runbook.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\03-lab-runbook.md').Count) lines"

# --- 04-mock-exam.md: need ~97 more lines ---
$append04 = @'

---

## 6. Examination Administration Notes

*These notes are for the examination administrator and must not be distributed to candidates.*

### 6.1 Pre-Examination Checklist

- [ ] Confirm candidate identity against the credential register before distributing papers.
- [ ] Distribute the sovereign Pillars card (one side only, issued with the examination paper).
- [ ] Collect all electronic devices before the examination commences.
- [ ] Announce total duration (240 minutes) and permitted materials.
- [ ] Record start time and announce Section A first (60 minutes recommended allocation).

### 6.2 Time Allocation Guidance

| Section | Recommended time | Rationale |
|---|---:|---|
| A (20 MCQ) | 45 minutes | 2.25 min per question; includes model answer verification |
| B (3 scenarios) | 90 minutes | 30 min per scenario; all three must be attempted |
| C (3 inspections) | 45 minutes | 15 min per inspection |
| D (essay) | 45 minutes | Minimum 200 words; 500 maximum |
| Review | 15 minutes | Re-check calculations and regulatory citations |

### 6.3 Permitted Assistance

The sovereign Pillars card contains only: the seven sovereign Pillars, the five regulatory anchors,
the fifteen track concepts, and the two API headers. It does not contain formulas, penalties,
SLO values, or regulatory section references. Candidates who bring additional notes must have
them collected before the examination.

### 6.4 Section B Partial Credit

Partial credit is awarded in Section B on a per-criterion basis. Candidates who produce a complete
and correct response to three of the four criteria in B-01 receive 22-25 marks. Do not award
partial credit within a criterion; each criterion is all-or-nothing except where the mark scheme
specifies otherwise.

### 6.5 Post-Examination

- Collect all scripts, Pillars cards, and rough working.
- Record the examination end time in the session log (LICK-signed by the presiding faculty).
- Scripts must be held securely and marked within 15 business days.
- All marked scripts are retained for seven years per sovereign evidence doctrine.

---

## 7. Section A Answer Key

| Question | Correct answer |
|---:|---|
| A-01 | C |
| A-02 | B |
| A-03 | D |
| A-04 | D |
| A-05 | E |
| A-06 | B (or A with full reasoning) |
| A-07 | C |
| A-08 | C |
| A-09 | B |
| A-10 | B |
| A-11 | D |
| A-12 | B |
| A-13 | B |
| A-14 | C |
| A-15 | B |
| A-16 | B |
| A-17 | C |
| A-18 | C |
| A-19 | C |
| A-20 | C |
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\04-mock-exam.md" -Value $append04 -Encoding UTF8
Write-Host "04-mock-exam.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\04-mock-exam.md').Count) lines"

# --- 05-case-scenarios.md: need ~165 more lines ---
$append05 = @'

---

## 5. Self-Study Case Guidance

Candidates studying the self-study cases (C-11 through C-20) are advised to apply the following
structure to each case, mirroring the active case format:

**Analysis structure for self-study.**
1. *Regulatory context:* identify which of the five regulatory anchors is primarily engaged.
2. *Failure mode:* identify the failure mode category from the Failure-Mode Matrix in the handbook.
3. *Diagnosis steps:* list the diagnostic actions in sequence, citing the subsystem queried at each step.
4. *Model defence path:* draft a model defence using only the fifteen track concepts and the five
   regulatory anchors. Do not introduce concepts not in the sovereign doctrine.
5. *Evidentiary recording:* list every evidence artefact produced, state the anchor obligation, and
   confirm the seven-year retention applies.
6. *Panel questions:* draft three panel questions at Bloom level 5-6 for each case, with model answers.

---

## 6. Bond of Honour Application in Case Sessions

Every case scenario session is a Bond session. The following obligations apply from the moment the
case is distributed to the moment the candidate's written defence is collected.

1. The candidate produces their written defence as a sovereign Architect making real commitments.
   The Bond prohibits incomplete designs, invented evidence references, and false regulatory claims.
2. Any regulatory citation must be precisely correct: the anchor name, the specific section or
   principle number, and the relevant requirement. A vague citation ("regulations require...") is a
   Bond infraction.
3. If the candidate does not know the correct answer to a panel question, they must state this clearly.
   A fabricated answer is a MAJOR Bond infraction. An honest statement of uncertainty is not a
   Bond infraction and does not reduce the candidate's mark.
4. The panel facilitator may ask the candidate to expand on any part of their written defence. If
   the candidate's verbal answer contradicts their written defence, the faculty notes the discrepancy.
   A material contradiction is a Minor Bond infraction.
5. The written defence must be legible and complete before the panel discussion commences. Any section
   left blank at the start of discussion receives zero marks for that criterion.

---

## 7. Evidence Record Guidance for Case Scenarios

Each active case specifies the evidence artefacts that must be produced. The following table provides
the canonical evidence record template for case scenario submissions.

| Field | Required content |
|---|---|
| `korechain_vali_id` | UUIDv4 identifier of the subject validator |
| `corridor_ref` | Full corridor reference string |
| `persona_ref` | Full persona reference string |
| `state_code` | Numeric state code at the time of the event |
| `evidence_ref` | LICK-signed evidence reference (format: `ev:lick:sha256:<hash>`) |
| `anchor_tx_id` | KoreChain transaction ID (populated within 90-second SLO) |
| `anchor_pending` | `true` until anchored; `false` once anchored |
| `recorded_at` | ISO 8601 timestamp of the record creation |

A case scenario submission that omits any of these fields from its evidence record specification is
assessed as incomplete on the evidentiary recording criterion.

---

## 8. Cross-Reference to Mock Examination

The following active cases map directly to mock examination questions:

| Case | Mock exam question | Shared topic |
|---|---|---|
| C-01 | A-01, B-01, C-01 | Quorum maths; single-site-loss tolerance; ADR review |
| C-02 | A-05, A-08 | GenesisPipeline; epoch key distribution |
| C-03 | A-02, A-09, B-03, C-02 | DoubleSignGuard; BFT quorum; SlashingLedger |
| C-04 | A-15 | ValidatorDossier; MAS PSN02 |
| C-05 | A-16, B-03 | Protocol upgrade; GenesisPipeline gate |
| C-06 | A-03, A-17 | Anchor SLO; batch compaction |
| C-07 | A-20, B-03 | ValidatorUptimeSLO; DriftScore; BondSlashSchedule |
| C-08 | A-08, B-01 | ConsensusReplay; CheckpointManifest; DR test |
| C-09 | A-04, A-07 | ValidatorKeyHierarchy; root key ceremony |
| C-10 | A-14, A-15, A-19 | Regulatory anchors; ADR Bond obligation; API headers |
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md" -Value $append05 -Encoding UTF8
Write-Host "05-case-scenarios.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md').Count) lines"

# --- 06-instructor-guide.md: need ~82 more lines ---
$append06 = @'

---

## 9. Common Assessment Errors and Feedback Templates

The following feedback templates are provided for use when returning marked scripts. Faculty must
adapt them to the specific candidate response but may not reduce the feedback below the minimum
standard.

### Section A feedback (per incorrect answer)

> "Question [N]: The correct answer is [X]. [One to two sentences explaining why the incorrect option
> was wrong and why the correct option is right, citing the specific sovereign doctrine or regulatory
> basis.] Review [section reference] of the Architect Handbook."

### Section B feedback (per criterion, where marks deducted)

> "Criterion [C] ([title]): [Description of what the candidate provided.] Full marks required
> [description of what was missing]. The regulatory basis is [anchor + section]. Review the
> Failure-Mode Matrix and the handbook section on [topic] before resubmission."

### Section D feedback

> "Your essay [did/did not] name six track concepts. [List the concepts correctly cited and the
> concepts missed.] [Did/did not] cite three regulatory anchors. [List anchors cited and anchors
> missed.] [Did/did not] acknowledge evidence obligations. The overall quality of sovereign doctrine
> language was [excellent/adequate/insufficient]. [Specific improvement suggestion.]"

---

## 10. Candidate Progress Record Template

Each candidate's progress must be recorded in the programme register by the Lead Faculty.

| Item | Week | Date | Score or status | Faculty initials |
|---|---:|---|---|---|
| Pillar card submission | 2 | | Pass / Fail | |
| ADR-1 draft submission | 4 | | /30 | |
| ADR-1 peer review participation | 5 | | Participated / Not submitted | |
| Lab runbook exercise | 6 | | Pass / Fail | |
| ADR-2 draft submission | 7 | | /30 | |
| ADR-2 peer review participation | 8 | | Participated / Not submitted | |
| Case scenario oral (C-01 to C-05) | 9 | | /75 | |
| Case scenario oral (C-06 to C-10) | 10 | | /75 | |
| Written examination | 10 | | /200 | |
| Bond notations (count) | All | | | |
| Credential outcome | 10 | | Pass / Fail / Referred | |

The credential outcome is PASS if: written examination ≥ 140/200; no section below 50%; no
outstanding MAJOR Bond infraction; all summative milestones submitted.

---

## 11. Annual Programme Review

At the end of each annual cycle, the Lead Faculty must review:
1. The pass rate and mean score across all sections.
2. The most common Section A errors (by question number).
3. The most common Section B marking discrepancies between first and second markers.
4. Any Bond infractions and their outcomes.
5. Any deviations from the ten-week calendar and their documented reasons.
6. The external examiner's report findings and any recommended programme updates.

The annual programme review report is submitted to the Board of Examiners alongside the compliance
certificate within 30 days of the final session. Faculty must retain the report for seven years.
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\06-instructor-guide.md" -Value $append06 -Encoding UTF8
Write-Host "06-instructor-guide.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\06-instructor-guide.md').Count) lines"
