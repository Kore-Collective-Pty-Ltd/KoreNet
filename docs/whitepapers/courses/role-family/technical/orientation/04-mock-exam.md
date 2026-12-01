# Role Family — Technical Family — Orientation (KN-RF-TEC) — Mock Examination

## 1. Examination Overview

**Credential:** `KN-RF-TEC` — Technical Family Orientation
**Reference:** `KN-CM-RF-TEC-ORI-001`
**Assessment type:** Mock Examination — formative; marks are advisory only for the mock sitting.
**Total marks:** 200
**Pass threshold:** 120 marks (60%)
**Distinction threshold:** 160 marks (80%)
**Duration:** 3 hours

This mock examination paper mirrors the format and difficulty of the Summative Examination. It
tests mastery across all fifteen named concepts, the seven Sovereign Pillars, the regulatory
framework, and the CLI command vocabulary. Candidates should complete the paper under examination
conditions: no notes, no external reference, no AI assistance.

**Section summary:**

| Section | Title | Marks | Questions |
|---|---|---|---|
| A | Knowledge and Recall | 60 | 20 short-answer questions (3 marks each) |
| B | Applied Scenarios | 70 | 3 scenario responses (15–25 marks each) |
| C | Artefact Inspection | 30 | 3 artefact analysis questions (10 marks each) |
| D | Sovereign Doctrine Essay | 40 | 1 extended essay (40 marks) |

---

## 2. Instructions to Candidates

1. Answer all questions in all sections.
2. Begin each section on a new page. Label each answer with the question number.
3. For Section A, write the answer number and the answer only — no supplementary commentary.
4. For Sections B, C, and D, write in third-person formal present tense per the Style Guide.
5. All command-line answers must use the `korecli` syntax documented in the handbook.
6. Any reference to a persona must use the full canonical form
   `persona:kn:<tier>:<family>:<track>:<handle>`.
7. State machine answers must specify the exact state names as they appear in the handbook.
8. An answer that is factually correct but violates Bond of Honour doctrine earns at most 50% of
   its available marks.
9. Answers referencing real persons, organisations, or external systems other than those defined
   in the course materials earn zero marks.

---

## 3. Section A — Knowledge and Recall (60 marks)

*Answer all 20 questions. Each question carries 3 marks. One-sentence answers are expected unless
the question specifically asks for a list or a command.*

---

**A-01.** State the full state machine for the `ChangeEnvelope` in the order in which transitions
must occur. Name all states.

**A-02.** State the two SLO thresholds that govern KoreChain anchor latency and specify the
sovereign cadence interval.

**A-03.** Define `ReviewQuorum` and state the minimum number of reviewers required for a quorum
to be met.

**A-04.** What does `code_custody_present: true` signify in the context of a `ReviewQuorum`
record?

**A-05.** Write the CLI command to retrieve the active `DeployEntitlement` for the sandbox
corridor for the candidate persona `persona:kn:sandbox:technical:or:candidate-001`. Output the
result to `./evidence/A05.json`.

**A-06.** Name and describe the three credential-level artefacts whose `state` must be `ACTIVE`
before a candidate may proceed to the Summative Examination.

**A-07.** State the LICK algorithm pair used for HMAC computation and for the persona signing
key.

**A-08.** A `PerformanceBudgetContract` reports `slo_write_compliance_pct: 97.2`. What does this
metric measure and what sovereign threshold does it apply?

**A-09.** Write the CLI command to open a `ReviewQuorum` for the corridor
`corridor:sandbox:technical-or` with a quorum requirement of two reviewers. Output the result to
`./evidence/A09.json`.

**A-10.** Define `ContributorBond` and state what happens when it is in `SUSPENDED` state.

**A-11.** State the two mandatory countersignatories in the `ReattestationWindow` completion
process.

**A-12.** A `ChangeEnvelope` is in `UNDER_REVIEW` state. A TEC engineer attempts to deploy a
build that references this envelope. State the expected outcome and the reason for it.

**A-13.** Write the CLI command to check the key status of persona
`persona:kn:sandbox:technical:or:candidate-001`. Do not redirect output.

**A-14.** Name the five components of the sandbox corridor topology and give the address of the
observability component.

**A-15.** State the condition under which a `SandboxEnvelope` enters the `EXPIRED` state and what
action a TEC engineer must take in response.

**A-16.** Define `BuildProvenance` and list the three mandatory fields it must carry.

**A-17.** A `ChaosDrillLog` entry records `conducted_at: 2025-06-01T09:00:00Z`. The current date
is 2026-04-29. Is the entry current under sovereign doctrine? State the maximum permitted
interval.

**A-18.** Write the CLI command to verify that an anchor record with id `kc-0xabcdef1234567890`
has been committed to KoreChain. Use the profile at `~/.korenet/candidate-001.toml`. Output the
result to `./evidence/A18.json`.

**A-19.** State Sovereign Pillar 3 verbatim as it appears in the curriculum.

**A-20.** A Sentinel open case has been unacknowledged for 20 minutes. State the Bond of Honour
implication and the action the TEC engineer should take immediately.

---

## 4. Section A — Marking Scheme

*Invigilator reference only. Do not distribute to candidates before submission.*

| Question | Correct answer summary | Marks |
|---|---|---|
| A-01 | DRAFT → UNDER_REVIEW → SEALED; three states in order | 3 |
| A-02 | Write SLO: 90 seconds; Batch SLO: 300 seconds; cadence: every 15 minutes | 3 |
| A-03 | ReviewQuorum is the signed sovereign count of code reviewers for a change; minimum two reviewers | 3 |
| A-04 | At least one reviewer holds a CodeCustodyKey, granting full heritage authority over code origin | 3 |
| A-05 | `korecli entitlement get-deploy --persona persona:kn:sandbox:technical:or:candidate-001 --corridor corridor:sandbox:technical-or --out ./evidence/A05.json` | 3 |
| A-06 | `RoleClaim (TEC)` ACTIVE; `ContributorBond` ACTIVE; `SandboxEnvelope` ACTIVE | 3 |
| A-07 | HMAC-SHA256; RSA-4096 | 3 |
| A-08 | Percentage of write anchor records where latency ≤ 90 seconds; sovereign threshold 100% | 3 |
| A-09 | `korecli review open-quorum --change-ref <ref> --corridor corridor:sandbox:technical-or --quorum-required 2 --out ./evidence/A09.json` | 3 |
| A-10 | ContributorBond is the record binding a persona to sovereign conduct; SUSPENDED means all corridor operations halt and escalation is mandatory | 3 |
| A-11 | Manager and Sovereign Auditor | 3 |
| A-12 | Deployment fails; reason: envelope_not_sealed; a ChangeEnvelope must be in SEALED state before any build referencing it may proceed | 3 |
| A-13 | `korecli lick check-key-status --persona persona:kn:sandbox:technical:or:candidate-001` | 3 |
| A-14 | Gateway, KoreChain reader, Observability, Corridor handle, LICK key family; Obs: `https://obs.sandbox.technical.kore.net` | 3 |
| A-15 | SandboxEnvelope expires when the configured TTL elapses without renewal; TEC engineer must open a renewal request via `korecli entitlement renew-sandbox-envelope` | 3 |
| A-16 | BuildProvenance is the sovereign build attestation record; mandatory fields: `artefact_ref`, `commit_hash`, `signer` | 3 |
| A-17 | Not current; maximum permitted interval is 90 days; entry is 332 days old | 3 |
| A-18 | `korecli chain check-anchor --record-id kc-0xabcdef1234567890 --profile ~/.korenet/candidate-001.toml --out ./evidence/A18.json` | 3 |
| A-19 | "Incident authoring and evidence discipline." | 3 |
| A-20 | Failure to acknowledge within 15 minutes is a Bond of Honour breach; action: acknowledge immediately via `korecli incident acknowledge-case`, open dossier stub, update session log, and escalate to rostered IncidentScribe | 3 |

---

## 5. Section B — Applied Scenarios (70 marks)

*Answer all three scenarios. Read each scenario in full before writing your response.*

---

### B-01 — The Orphaned ChangeEnvelope (25 marks)

**Scenario text.**

During a Friday afternoon deployment window, Engineer Cassidy prepares a `ChangeEnvelope` for a
hotfix to the payments routing module. She creates the envelope, obtains one reviewer signature,
and then the second reviewer — who holds `CodeCustodyKey` authority — goes offline due to a
network outage. Cassidy's change is time-sensitive: the hotfix must reach the production corridor
within two hours or a client SLA is breached.

Cassidy notes that the `ChangeEnvelope` is in `UNDER_REVIEW` state with `quorum_met: false`. She
considers three options:

1. Deploying the change directly, bypassing the quorum requirement.
2. Escalating to a GOV-authorised emergency change process.
3. Waiting for the second reviewer to come back online.

**Questions.**

*B-01a. (8 marks)* Evaluate each of Cassidy's three options against sovereign doctrine. For each
option, state whether it is permissible or impermissible and give the specific doctrine provision
that applies.

*B-01b. (10 marks)* Describe the sovereign-compliant resolution path. State each step Cassidy
must take in sequence, naming the artefacts created or updated at each step, and identifying
which Sovereign Pillar governs each step.

*B-01c. (7 marks)* Cassidy is later asked to write the postmortem for the incident. List the four
mandatory artefacts the postmortem must produce under `IncidentScribe` doctrine and state the
retention period.

---

**B-01 Marking Guidance (Invigilator reference)**

*B-01a (8 marks):*
- Option 1: Impermissible (2 marks). `ReviewQuorum` must be fully met before SEAL; bypassing is
  a Sovereign Pillar 2 breach (separation of deployment approvals) and a Bond of Honour violation.
- Option 2: Permissible (3 marks). GOV emergency change process is the designed sovereign
  resolution path. The TEC engineer escalates; GOV issues a time-bounded `ChangeEnvelope`
  exception record. Sovereign Pillar 1 governs (GOV consent required for boundary exceptions).
- Option 3: Permissible if within SLA window (3 marks). Waiting for quorum is the default path;
  however if the window closes before quorum is met the GOV escalation becomes mandatory.

*B-01b (10 marks):*
Steps: escalate to GOV on-call (Pillar 1); obtain emergency `ChangeEnvelope` exception record
(Pillar 2); obtain a second `CodeCustodyKey` holder from the on-call manifest (Pillar 4);
complete quorum; seal envelope; execute deployment; file incident dossier stub (Pillar 3);
ensure all artefacts are KoreChain-anchored within SLO. Full marks require all 8 steps named.

*B-01c (7 marks):*
Mandatory postmortem artefacts: incident dossier (fully attributed), timeline, corrective action
plan, re-attestation trigger record. Retention: 7 years under sovereign retention schedule.

---

### B-02 — Reactivating a Lapsed SandboxEnvelope (20 marks)

**Scenario text.**

Engineer Okoro attempts to begin a laboratory exercise but receives the following error from the
gateway:

```json
{
  "http_status": 403,
  "reason": "sandbox_envelope_expired",
  "message": "SandboxEnvelope for persona:kn:sandbox:technical:or:candidate-007 has expired.",
  "expired_at": "2026-04-25T00:00:00Z"
}
```

Okoro is unsure how to proceed and asks his Faculty Mentor for guidance. The Faculty Mentor
instructs him to follow the sovereign re-instatement path.

**Questions.**

*B-02a. (8 marks)* Explain what the `SandboxEnvelope` is, the conditions that cause it to expire,
and the consequences for all other credential artefacts when it is in `EXPIRED` state.

*B-02b. (12 marks)* Write the complete sequence of CLI commands Okoro must execute to reactivate
the `SandboxEnvelope` and confirm that all pre-flight checks pass. Include the expected JSON
output for the renewal confirmation step. Use `candidate-007` as the persona suffix.

---

**B-02 Marking Guidance (Invigilator reference)**

*B-02a (8 marks):*
`SandboxEnvelope` is the sovereign scope boundary for all sandbox operations; it expires when
TTL elapses without renewal (2 marks). When expired, all corridor operations return
`sandbox_envelope_expired`; `DeployEntitlement` calls are blocked; lab exercises cannot proceed
(3 marks). The `RoleClaim (TEC)` and `ContributorBond` remain unaffected but become
operationally inert until the envelope is renewed (3 marks).

*B-02b (12 marks):*
Commands: `korecli entitlement renew-sandbox-envelope --persona ... --out renewal.json` (3 marks);
`korecli chain check-anchor --record-id ... --out renewal-chain.json` (2 marks);
`korecli verify --profile <profile> --full` (2 marks);
Pre-flight checks PF-08 and PF-09 explicitly re-run (2 marks);
Expected renewal JSON with `state: ACTIVE` and `anchor_tx_id` (3 marks).

---

### B-03 — Postmortem Ownership Following a Batch SLO Breach (25 marks)

**Scenario text.**

At 03:14 UTC, the Sentinel platform opens a case for `persona:kn:production:payments:sre:analyst-12`
indicating that forty-seven `ChangeEnvelope` anchor records have exceeded the 300-second batch
SLO. The `PerformanceBudgetContract` shows `slo_batch_compliance_pct: 68.1`. The rostered
IncidentScribe is `persona:kn:production:payments:tec:lead-04`.

The incident is mitigated by 05:22 UTC when a backlog flush operation clears the pending anchors.
The PostmortemWindow is opened automatically by the platform at 05:22 UTC.

**Questions.**

*B-03a. (9 marks)* Identify the three Sovereign Pillars that apply to this scenario and for each
one state which specific action or artefact the rostered IncidentScribe is responsible for under
that pillar.

*B-03b. (9 marks)* The `IncidentScribe` must produce a corrective action plan as part of the
postmortem. List the five mandatory sections of the corrective action plan and for each section
give a one-sentence description of its required content in the context of this specific incident.

*B-03c. (7 marks)* State the sovereign criteria for closing the `PostmortemWindow`. Name the two
parties who must countersign the closure record and state what happens if the window is not closed
within the prescribed period.

---

**B-03 Marking Guidance (Invigilator reference)**

*B-03a (9 marks):*
Pillar 3 — IncidentScribe owns the dossier, timeline, and evidence bundle (3 marks).
Pillar 5 — IncidentScribe owns the postmortem and corrective action plan (3 marks).
Pillar 6 — Re-attestation trigger must be raised for the affected persona (3 marks).

*B-03b (9 marks):*
Sections: (1) Incident summary with timeline; (2) Root cause analysis; (3) Impact scope
(47 envelopes, batch SLO); (4) Corrective action items with owner and due date; (5) Re-attestation
and re-test schedule. One sentence each: 1.8 marks per section; accept reasonable paraphrase.

*B-03c (7 marks):*
PostmortemWindow closes when all corrective action items are marked complete and countersigned
(2 marks). Countersignatories: Manager and Sovereign Auditor (2 marks). If not closed within
the prescribed period (14 calendar days under the handbook), the corridor enters a supervised
review state and no new ChangeEnvelopes may be sealed pending closure (3 marks).

---

## 6. Section C — Artefact Inspection (30 marks)

*Read each artefact extract and answer all questions. Each artefact carries 10 marks.*

---

### C-01 — ChangeEnvelope Inspection (10 marks)

```json
{
  "envelope_id": "env-0x8b2c4d9e1f0a3b7c",
  "change_ref": "CHG-2026-0429-001",
  "corridor_ref": "corridor:production:payments",
  "state": "UNDER_REVIEW",
  "created_by": "persona:kn:production:payments:tec:engineer-03",
  "created_at": "2026-04-29T08:00:00Z",
  "review_entries": [
    {
      "reviewer_persona": "persona:kn:production:payments:tec:lead-01",
      "code_custody": false,
      "signed_at": "2026-04-29T08:15:00Z",
      "anchor_tx_id": "kc-0x1a2b3c4d5e6f7890"
    }
  ],
  "quorum_required": 2,
  "quorum_met": false,
  "anchor_tx_id": null,
  "anchor_pending": true
}
```

**C-01a. (3 marks)** Identify two compliance deficiencies in this artefact. For each deficiency,
name the sovereign concept or pillar that is breached.

**C-01b. (4 marks)** What must happen before this `ChangeEnvelope` can transition to the `SEALED`
state? List all required actions in sovereign-compliant sequence.

**C-01c. (3 marks)** The `anchor_tx_id` is `null` and `anchor_pending: true`. Explain what this
indicates and state which SLO it risks breaching if not resolved within the cadence window.

---

**C-01 Marking Guidance (Invigilator reference)**

*C-01a (3 marks):* Deficiency 1: `quorum_met: false` — ReviewQuorum not met; Pillar 4 (sovereign
code-review and sign-off cadence) is breached (1.5 marks). Deficiency 2: no `CodeCustodyKey`
holder among reviewers; sovereign doctrine requires at least one reviewer with code custody
authority (1.5 marks).

*C-01b (4 marks):* Second reviewer with `CodeCustodyKey` must sign; quorum check must return
`quorum_met: true`; TEC engineer issues `seal-envelope`; KoreChain anchor must clear within SLO.
One mark per step.

*C-01c (3 marks):* Record is pending commit to KoreChain by the cadence process (1 mark). The
write SLO of 90 seconds applies; if the record has been pending longer than 90 seconds, the write
SLO is already breached (1 mark). The batch SLO of 300 seconds will apply if it remains unanchored
beyond 300 seconds (1 mark).

---

### C-02 — ReattestationWindow Inspection (10 marks)

```json
{
  "window_id": "rw-0x7c3e9a1d5b8f2c06",
  "persona_ref": "persona:kn:production:operations:tec:analyst-08",
  "state": "OVERDUE",
  "opened_at": "2026-01-15T00:00:00Z",
  "due_by": "2026-02-15T00:00:00Z",
  "completed_at": null,
  "manager_sign_ref": null,
  "auditor_sign_ref": null,
  "anchor_tx_id": null
}
```

**C-02a. (3 marks)** What is the current state of this `ReattestationWindow` and what does it
imply for the persona's ability to operate?

**C-02b. (4 marks)** State the Bond of Honour consequence for the persona and the manager. What
must each party do before the window can transition to `COMPLETED`?

**C-02c. (3 marks)** Write the CLI command the Sovereign Auditor would use to retrieve this
window and the command to submit the auditor countersignature.

---

**C-02 Marking Guidance (Invigilator reference)**

*C-02a (3 marks):* `OVERDUE` means the window was not completed by `due_by` (1 mark). The persona
is suspended from all corridor operations until the window is completed (1 mark). No
`ChangeEnvelope` authored by this persona can be sealed; no deployments may proceed (1 mark).

*C-02b (4 marks):* Bond of Honour — the persona and manager are both accountable for the overdue
window; it is a reportable sovereign conduct event (2 marks). The persona must submit evidence;
the manager must sign; the Sovereign Auditor must countersign; the window can then transition to
`COMPLETED` and the anchor must clear (2 marks).

*C-02c (3 marks):*
```bash
korecli reattestation-window get --window-id rw-0x7c3e9a1d5b8f2c06 --out ./window.json
korecli reattestation-window sign-auditor --window-id rw-0x7c3e9a1d5b8f2c06 \
  --auditor-persona persona:kn:<tier>:<family>:auditor-<NNN> --out ./auditor-sign.json
```
One mark per command; accept reasonable persona reference for the auditor.

---

### C-03 — BuildProvenance Inspection (10 marks)

```json
{
  "provenance_id": "bp-0x4d8c1a7e3f9b2c05",
  "artefact_ref": "build:production:payments:v2.3.1",
  "commit_hash": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
  "sbom_hash": "sha256:9e1c2f8b3a4d5e6c7f8a9b0c1d2e3f4a5b6c7d8e",
  "signer": "persona:kn:production:payments:tec:engineer-05",
  "pipeline_ref": "pipeline:production:payments:run-8847",
  "all_dependencies_reviewed": false,
  "unreviewed_packages": ["lodash@4.17.20"],
  "anchor_tx_id": "kc-0xd9c8b7a6f5e4d3c2",
  "anchored_at": "2026-04-29T07:44:12Z"
}
```

**C-03a. (4 marks)** This `BuildProvenance` record has been anchored but carries
`all_dependencies_reviewed: false`. State whether the anchor is valid and whether the associated
artefact may be deployed to production. Give the exact doctrine provisions that apply.

**C-03b. (3 marks)** Write the CLI command to register and approve the unreviewed package
`lodash@4.17.20`. Use the signer persona from the record.

**C-03c. (3 marks)** After approving the dependency, what further steps must the TEC engineer
take to produce a fully compliant `BuildProvenance` record and `ArtefactAttestation`?

---

**C-03 Marking Guidance (Invigilator reference)**

*C-03a (4 marks):* The anchor itself is technically valid (1 mark). However the artefact may not
be deployed to production because `all_dependencies_reviewed: false` violates the
`KnownDependencyRegistry` requirement — every dependency must be reviewed and registered before
a build may be attested for production deployment (2 marks). The TEC engineer may not approve the
artefact for promotion until the registry gap is resolved (1 mark).

*C-03b (3 marks):*
```bash
korecli dependency-registry register \
  --package-name "lodash" --package-version "4.17.20" --package-type npm \
  --reviewed-by persona:kn:production:payments:tec:engineer-05 \
  --out ./lodash-register.json
korecli dependency-registry approve \
  --dependency-id $(jq -r '.dependency_id' ./lodash-register.json) \
  --out ./lodash-approve.json
```
1.5 marks per command.

*C-03c (3 marks):* Re-run `check-sbom` to confirm `all_dependencies_reviewed: true`; re-issue
`attest-provenance` with the corrected SBOM; create the `ArtefactAttestation` linking the new
provenance record. One mark per step.

---

## 7. Section D — Sovereign Doctrine Essay (40 marks)

*Answer the essay question. Write in third-person formal present tense. Minimum 800 words.
Maximum 1,200 words. Marks are awarded for doctrinal accuracy, analytical rigour, and clarity
of argument.*

---

### D-01 — Bond of Honour, Continuous Attribution, and the Sovereign Evidence Chain (40 marks)

**Essay question.**

A principle central to KoreNet's sovereign engineering discipline is that every action taken by
a Technical Family engineer is permanently attributable to a persona under Bond of Honour, and
that attributability is made durable and tamper-evident by anchoring every significant artefact on
KoreChain within defined SLO thresholds.

Write an essay that:

1. Defines the Bond of Honour and explains its disciplinary foundation in the TEC context.
2. Explains how LICK HMAC-SHA256/RSA-4096 cryptographic signing establishes the attribution
   chain for evidence artefacts.
3. Analyses how KoreChain anchoring — with the 15-minute cadence and the 90-second/300-second
   SLO thresholds — makes the evidence record durable and auditable.
4. Describes the role of the `ReattestationWindow`, `ContributorBond`, and `ChaosDrillLog` as
   continuous attribution mechanisms that maintain sovereign accountability between major events.
5. Evaluates what happens to the sovereign evidence chain when any one of the four attribution
   mechanisms fails (for example, the `ContributorBond` is suspended, a KoreChain batch SLO is
   breached, a `ReattestationWindow` becomes `OVERDUE`, or a `ChaosDrillLog` entry is stale) and
   explains the recovery path for each failure mode.

---

**Section D Marking Guidance (Invigilator reference)**

The following rubric applies to Section D.

| Criterion | Descriptors | Marks |
|---|---|---|
| Doctrinal accuracy of Bond of Honour definition | Accurate definition; disciplinary context for TEC; mention of attributability and sovereign conduct scope | 0–8 |
| LICK attribution chain | Correct HMAC-SHA256 / RSA-4096 pair; explanation of how signing links evidence to persona; anchor reference in signed envelope | 0–8 |
| KoreChain durability analysis | Cadence 15 minutes; write SLO 90 seconds; batch SLO 300 seconds; explains why thresholds prevent evidence tampering window | 0–8 |
| Continuous attribution mechanisms | Accurate description of ReattestationWindow, ContributorBond, and ChaosDrillLog as ongoing accountability tools; dual countersignature requirement | 0–8 |
| Failure mode analysis | Four distinct failure modes identified; each recovery path sovereign-compliant; escalation and re-anchoring described | 0–8 |
| **Total** | | **0–40** |

*Candidates who cite external regulatory standards (ISO/IEC 27001; NIST SP 800-53; SOC 2 Type II;
BCBS 239) where relevant earn up to two bonus marks per standard (maximum eight bonus marks
subject to the 40-mark cap for this section).*

---

## 8. Mark Allocation Summary

| Section | Total marks | Pass threshold contribution | Distinction threshold contribution |
|---|---|---|---|
| A — Knowledge and Recall | 60 | 36 | 48 |
| B — Applied Scenarios | 70 | 42 | 56 |
| C — Artefact Inspection | 30 | 18 | 24 |
| D — Sovereign Doctrine Essay | 40 | 24 | 32 |
| **Total** | **200** | **120 (60%)** | **160 (80%)** |

---

## 9. Examination Conditions and Conduct

9.1 The examination is conducted under Bond of Honour. Any breach of examination conduct — whether
by use of unauthorised materials, impersonation of another candidate, or provision of dishonest
answers — is a Bond of Honour violation and is reportable to the KoreNet Sovereign Conduct Board.

9.2 Every answer sheet submitted by the candidate must carry the candidate's full persona handle
on every page. Answer sheets that do not carry the persona handle are treated as unsigned and
earn zero marks for any question on those pages.

9.3 The invigilator's decision on examination conduct matters is final during the sitting. Appeals
are submitted in writing to the Faculty Assessment Committee within five business days.

9.4 Marking of the summative examination is carried out by at least two independent markers. Where
a difference of more than ten percent of the available marks exists between markers, a Faculty
Moderator reviews the disputed answer.

9.5 Feedback on mock examination papers is provided to candidates within ten business days of
submission. Feedback includes section-level marks and one-paragraph guidance per section.

---

## 10. Self-Study Guidance

Candidates who identified gaps during the mock examination should focus revision on the following:

| Topic | Handbook section | Exercise |
|---|---|---|
| ChangeEnvelope state machine | §4.2 | L-02 |
| ReviewQuorum and CodeCustodyKey | §4.3 | L-03 |
| KoreChain SLO thresholds | §3.4 | L-10 |
| ReattestationWindow completion | §6.1 | L-08 |
| Bond of Honour doctrine | §2 | Essay preparation |
| Incident dossier and IncidentScribe | §5 | L-05, L-A2 |
| BuildProvenance and SBOM | §4.6 | L-07 |
| Regulatory anchors | §8 | Revision notes |

Candidates preparing for the essay section should read the handbook sections on Bond of Honour
(§2), LICK signing (§3.3), and continuous re-attestation (§6) and draft an outline covering all
five essay prompts before the summative sitting.

---

*This mock examination paper is a formative assessment instrument for the Kore Nation Academy
`KN-CM-RF-TEC-ORI-001` credential. All candidate work is subject to Bond of Honour. Marks are
indicative only for the mock sitting.*

---

## 11. Supplementary Section A — Additional Practice Questions

*These questions are not in the summative paper but reflect areas commonly under-prepared.*

---

**SA-01.** State all seven Sovereign Pillars in sequence, using the exact wording from the
curriculum. Any paraphrase that changes the meaning earns at most one mark per pillar.

**SA-02.** A TEC engineer's `ContributorBond` transitions to `SUSPENDED` at 14:00 UTC on a
Monday. At 14:30 UTC the engineer attempts to create a new `ChangeEnvelope`. State the expected
outcome and the reason returned by the platform.

**SA-03.** Write the CLI command to submit the current re-attestation window to completion. Use
persona `persona:kn:sandbox:technical:or:candidate-002` and output to `./re-attest-submit.json`.

**SA-04.** State the three artefact types that form a minimal sovereign evidence bundle for the
`KN-CM-RF-TEC-ORI-001` credential lab component.

**SA-05.** Define `ArtefactAttestation` and state the two records it must reference.

**SA-06.** Write the CLI command to generate the bundle manifest for the candidate persona
`persona:kn:sandbox:technical:or:candidate-002` and output to `./bundle-manifest.json`.

**SA-07.** A `KnownDependencyRegistry` query returns `status: UNREVIEWED` for a production
dependency. State the two actions a TEC engineer must take in sequence before the associated
`BuildProvenance` can carry `all_dependencies_reviewed: true`.

**SA-08.** State the sovereign definition of `DeployEntitlement` and list the two fields that
determine its operational scope.

**SA-09.** Under which Sovereign Pillar does the following obligation fall: "A TEC engineer is
responsible for authoring and signing the incident dossier with full Bond-attributed timeline
entries"?

**SA-10.** State the two regulatory standards directly applicable to evidence retention in the
sovereign framework. Name the retention period and the artefact category to which it applies.

**SA-11.** A `PerformanceBudgetContract` shows `slo_batch_compliance_pct: 54.0` for a 24-hour
window. State what must happen next under sovereign doctrine, naming the artefact created, the
persona responsible, and the escalation timeline.

**SA-12.** What is the maximum permitted interval between chaos drill log entries per sovereign
doctrine? Name the command to check this without producing an output file.

**SA-13.** Write the CLI command to perform a sandbox scope check for the `write` operation using
the `SandboxEnvelope` with id `env-0x1234abcd` and output to `./scope-check.json`.

**SA-14.** Explain the difference between the `ReviewQuorum` and the `CodeCustodyKey` authority.
Can a quorum be met without a `CodeCustodyKey` holder? What is the consequence if it cannot?

**SA-15.** State the exact `korecli` sub-command and flag used to LICK-sign an envelope body.

---

## 12. Supplementary Section A — Marking Scheme

| Question | Correct answer summary | Marks |
|---|---|---|
| SA-01 | All seven pillars verbatim; award 3 marks per pillar; 21 marks maximum (scaled to 3 in a formal sitting) | 3 |
| SA-02 | Outcome: platform returns HTTP 403 `contributor_bond_suspended`; ChangeEnvelope creation blocked; corridor operations halted until bond is reinstated | 3 |
| SA-03 | `korecli reattestation-window complete --window-id <current_window_id> --persona persona:kn:sandbox:technical:or:candidate-002 --evidence-description "<description>" --out ./re-attest-submit.json` | 3 |
| SA-04 | RoleClaim (TEC) evidence; ChangeEnvelope or equivalent workflow artefact; KoreChain anchor verification record | 3 |
| SA-05 | ArtefactAttestation is the sovereign record confirming a build is reviewed and approved; references the BuildProvenance record and the corridor it is approved for | 3 |
| SA-06 | `korecli evidence generate-manifest --bundle-dir ./evidence --persona persona:kn:sandbox:technical:or:candidate-002 --credential-ref KN-CM-RF-TEC-ORI-001 --out ./bundle-manifest.json` | 3 |
| SA-07 | (1) Register via `korecli dependency-registry register`; (2) Approve via `korecli dependency-registry approve`; both actions must succeed and anchor before re-running SBOM check | 3 |
| SA-08 | DeployEntitlement is the sovereign authorisation record for deployment operations; scope fields: `corridor_ref` and `operation_scope` | 3 |
| SA-09 | Sovereign Pillar 3 — Incident authoring and evidence discipline | 3 |
| SA-10 | ISO/IEC 27001 and SOC 2 Type II for evidence retention; retention period: 7 years; artefact category: all sovereign evidence records including dossiers, audit trails, and postmortems | 3 |
| SA-11 | An incident dossier stub must be opened by the rostered IncidentScribe; a Sentinel case is auto-opened; escalation to Faculty or production lead within the prescribed SLO acknowledgement window (15 minutes) | 3 |
| SA-12 | Maximum 90 days; `korecli chaos-drill-log last-entry --persona <handle>` (no `--out` flag) | 3 |
| SA-13 | `korecli entitlement sandbox-scope-check --envelope-id env-0x1234abcd --operation write --out ./scope-check.json` | 3 |
| SA-14 | ReviewQuorum counts signatories; CodeCustodyKey designates a reviewer with build heritage authority; quorum can be met numerically without a CodeCustodyKey holder but sovereign doctrine requires at least one; consequence: envelope cannot advance past UNDER_REVIEW under standard policy | 3 |
| SA-15 | `korecli lick sign-envelope` with `--persona-key` flag | 3 |

---

## 13. Regulatory Anchor Reference Table

The following regulatory anchors are examinable. Candidates must be able to state what each
standard governs in the KoreNet sovereign context and identify which sovereign artefacts or
practices satisfy it.

| Standard | Sovereign application | Key sovereign artefacts |
|---|---|---|
| ISO/IEC 27001 | Information security management system requirements | `ChangeEnvelope` approval gate; `BuildProvenance` SBOM review; `KnownDependencyRegistry` |
| ISO/IEC 20000-1 | IT service management; change and release management | `ChangeEnvelope` lifecycle; `DeployEntitlement` separation |
| NIST SP 800-53 | Security controls for information systems | LICK signing controls; `ReattestationWindow` periodic review; KoreChain anchoring as non-repudiation control |
| SOC 2 Type II | Availability, processing integrity, confidentiality; audit trail | `IncidentScribe` dossier; `OnCallManifest`; 7-year evidence retention; `ChaosDrillLog` |
| BCBS 239 | Risk data aggregation and reporting; data lineage | KoreChain anchor trail; `BuildProvenance` commit-hash lineage; `PerformanceBudgetContract` SLO reporting |

---

## 14. Named Concept Quick-Reference

Candidates frequently confuse related concepts. The following summary provides the distinguishing
characteristics of each named concept. This section is for reference; candidates must not bring
it into an examination sitting.

| Concept | Type | Primary state field | Anchor required | Key command |
|---|---|---|---|---|
| `RoleClaim (TEC)` | Credential claim | `claim_status` | Yes | `get-claim` |
| `ChangeEnvelope` | Change control | `state` (DRAFT/UNDER_REVIEW/SEALED) | Yes (per transition) | `create-envelope`, `seal-envelope` |
| `ReviewQuorum` | Approval record | `quorum_met` | Yes | `open-quorum`, `sign-quorum` |
| `DeployEntitlement` | Authorisation | `state` | Yes | `get-deploy` |
| `IncidentScribe` | Role designation | `state` | No (manifested in dossier) | `open-stub`, `add-timeline-entry` |
| `OnCallManifest` | Roster | `state` | Yes | `current` |
| `SandboxEnvelope` | Scope boundary | `state` (ACTIVE/EXPIRED) | Yes | `get-sandbox-envelope`, `renew-sandbox-envelope` |
| `BuildProvenance` | Build attestation | `all_dependencies_reviewed` | Yes | `attest-provenance` |
| `ReattestationWindow` | Compliance window | `state` (OPEN/COMPLETED/OVERDUE) | Yes | `current`, `complete`, `sign-manager`, `sign-auditor` |
| `CodeCustodyKey` | Reviewer authority | N/A (flag in ReviewQuorum) | N/A | `sign-quorum --code-custody` |
| `ChaosDrillLog` | Drill record | `outcome` | Yes | `record`, `last-entry` |
| `KnownDependencyRegistry` | Dependency review | `status` (REVIEWED/UNREVIEWED) | Yes | `check-sbom`, `register`, `approve` |
| `PerformanceBudgetContract` | SLO contract | `state` | Yes | `current`, `compliance-report` |
| `ContributorBond` | Conduct bond | `state` (ACTIVE/SUSPENDED) | Yes | `contributor-bond` |
| `ArtefactAttestation` | Deployment approval | `state` (ATTESTED) | Yes | `attest-artefact` |

---

*End of Mock Examination Paper — `KN-CM-RF-TEC-ORI-001`*
*Bond of Honour governs all candidate work in this examination.*

