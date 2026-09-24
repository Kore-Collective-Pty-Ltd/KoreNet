# Kore Nation Certification Course Material — Authoring Brief

**Audience:** content authors (human or LLM) producing the markdown source for
the full course-material pack referenced by
`docs/whitepapers/build/courses/curriculum.py`.

**Doctrine:** every artefact is sovereign institutional regulatory grade. No
placeholder text, no "TBD", no lorem ipsum, no "for illustrative purposes only"
hand-waves. Every concept must be anchored to a real KoreNet subsystem, a real
enum / class / endpoint, a real regulatory standard, or a real sovereign
operating doctrine from the 24 module whitepapers on `main`.

---

## 1. Directory layout

Markdown is authored under:

```
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/<artefact-id>.md
```

- `programme` ∈ `kore-academy | korechain-dlt | role-family`
- `track-slug` — from `Track.slug` in `curriculum.py` (e.g. `core-platform`)
- `level-key` ∈ `associate | practitioner | engineer | architect | sovereign-auditor | orientation`
- `artefact-id` — one of the six IDs below.

PDFs land at the mirrored path under `docs/whitepapers/courses_pdf/…/<artefact-id>.pdf`
once `docs/whitepapers/build/courses/build_courses.py` is run.

## 2. Canonical artefact IDs

| ID | Long name | Target length | Cover label |
|----|-----------|---------------|-------------|
| `01-syllabus` | Syllabus | 8–14 pp | SYLLABUS |
| `02-handbook` | Student Handbook | 40–80 pp | STUDENT HANDBOOK |
| `03-lab-runbook` | Laboratory Corridor Runbook | 18–32 pp | LAB CORRIDOR RUNBOOK |
| `04-mock-exam` | Mock Examination Bank | 18–28 pp | MOCK EXAM |
| `05-case-scenarios` | Case Defence Scenarios | 16–26 pp | CASE SCENARIOS |
| `06-instructor-guide` | Instructor Facilitator Guide | 14–24 pp | INSTRUCTOR GUIDE |

## 3. Markdown structure (per artefact)

All artefacts follow the shared sovereign-whitepaper shell:

```
# <Title — Programme — Track — Level>

## 1. Abstract
<2–4 paragraphs summarising the artefact. Extracted to the cover hero.>

## 2. Sovereign Pillars
<5–8 numbered sovereign doctrinal pillars unique to this artefact.>

<…artefact-specific sections, §3 onward, numbered…>

## N. Closing Statement
<1–2 paragraphs reaffirming sovereign intent.>
```

The build pipeline extracts `# …` as the cover title and the `## … Abstract`
section as the cover hero; both are stripped from the body so they do not
render twice.

## 4. Artefact contracts

### 4.1 `01-syllabus` — Syllabus

Required sections:

1. Abstract
2. Sovereign Pillars
3. Credential Identification (credential code, reference, programme, track,
   level, granting body, validity window, re-attestation cadence).
4. Positioning & Prerequisites (list prerequisites from `curriculum.py`; add
   role-family cross-walks where applicable).
5. Learning Outcomes — at least **15** outcomes. Each outcome has an ID
   (e.g. `LO-CP-A-01`), a Bloom-level tag (Remember/Understand/Apply/Analyse/
   Evaluate/Create), and a one-paragraph description anchored to a real
   KoreNet subsystem.
6. Topic Canon — numbered list of **8–12 topics**, each with 3–5
   sub-topics, each sub-topic one sentence minimum. Every topic must cite a
   concrete KoreNet module, class, enum, or workflow.
7. Assessment Architecture — written / lab / viva weighting (see `curriculum.py`
   `LEVELS` for canonical percentages), pass threshold, distinction threshold,
   appeal process.
8. Evidence Envelope — what evidence the candidate must deposit (runbook
   excerpts, signed postmortems, chain anchors, etc.) with retention rules.
9. Re-attestation Cadence — cadence from the level spec, triggers, honour
   breach escalation path.
10. References — standards, RFCs, module whitepapers, regulatory texts
    (minimum 10 entries, all real).
11. Closing Statement.

### 4.2 `02-handbook` — Student Handbook

The deep institutional textbook. Required sections:

1. Abstract
2. Sovereign Pillars
3. Historical & Doctrinal Context — at least 3 subsections covering why the
   Kore Nation authored the subsystem, the sovereign posture, and the failure
   modes it guards against.
4. Module Deep-Dive — for every anchor module (per `Track.anchor_modules`):
   4.x.1 Purpose & charter
   4.x.2 Subsystems and named components (minimum 6 named components per module)
   4.x.3 Data model with concrete field/column inventory and retention rules
   4.x.4 Public interfaces — REST/gRPC/event schemas with real paths or message
         names
   4.x.5 State machines — show actual enums from the production codebase; for
         Sentinel always reference `TransactionState` (0–12) from
         `Sentinel.Module/Enums/SentinelEnums.cs` and `SentinelState` (tier
         escalation) from `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`;
         for RailSync/KoreVault always reference `ApoState` (4-state,
         `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`) from
         `RailSync.Module/Services/UniversalVisibilityService.cs`.
   4.x.6 Security posture — crypto primitives, threat model (STRIDE), regulatory
         anchors.
   4.x.7 Operational posture — SLAs, runbooks, observability.
5. Cross-Module Flows — at least **3** narrated end-to-end flows crossing
   module boundaries, with timing diagrams (as markdown tables) and failure
   modes.
6. Regulatory & Standards Anchors — explicit mapping of each pillar to the
   regulatory framework entries from `Track.regulatory_anchors`; expand each
   anchor into a one-paragraph sovereign interpretation.
7. Concept Catalogue — full expanded treatment (one paragraph each) of every
   concept in `Track.concepts`; add any additional concepts the handbook
   introduces.
8. Worked Exemplars — **5** full worked exemplars covering canonical flows.
   Each exemplar has: scenario, actors, pre-conditions, step-by-step narrative,
   expected UV/state/ledger outcomes, failure branches, and evidentiary
   artefacts.
9. Common Pitfalls & Corrective Doctrine — minimum 10 entries, each with the
   pitfall, the sovereign cost, and the corrective doctrine.
10. Exam Preparation Map — tie each topic back to the syllabus learning
    outcomes and the mock-exam section numbers.
11. Reading List — minimum 25 entries.
12. Closing Statement.

Handbook depth floor: **40 markdown pages** at ~50 lines/page, i.e. roughly
**2000 non-trivial lines** of authored content; handbooks at Engineer+ levels
must exceed **60 pages**. Do not pad with filler — expand by adding more named
components, more real data-model fields, more worked exemplars, more cross-
module flows.

### 4.3 `03-lab-runbook` — Laboratory Corridor Runbook

Required sections:

1. Abstract
2. Sovereign Pillars
3. Corridor Topology — what the candidate is issued (sandbox corridor, sandbox
   KoreID persona, sandbox LICK signing key handle, sandbox KoreVault
   compartment, sandbox KoreChain validator if applicable). Include a port map,
   credentials handling policy, and reset discipline.
4. Pre-Flight Checklist — at least 15 checks the candidate must complete before
   starting lab work.
5. Lab Exercises — at least **10 exercises** numbered `L-01 … L-0N`. Each
   exercise has: credential outcome ID mapping, pre-conditions, sovereign
   commands/endpoints, expected observable state (UV tier, enum value, ledger
   hash presence), pass criteria, failure branches with corrective doctrine,
   evidentiary artefacts to deposit, and estimated time budget.
6. Advanced Exercises — at least **3 advanced exercises** (Engineer+ only;
   Associate-level labs may mark these as out-of-scope but must reference
   them).
7. Laboratory Invariants — invariants the corridor must preserve across every
   exercise (e.g. no LICK re-use, no cross-corridor bleed, audit chain
   unbroken).
8. Incident Doctrine — how to pause / escalate / capture evidence if the lab
   corridor mis-behaves.
9. Submission & Evaluation Rubric — rubric with scoring bands (per-exercise
   weight, rubric dimensions, rounding rules).
10. References.
11. Closing Statement.

### 4.4 `04-mock-exam` — Mock Examination Bank

Required sections:

1. Abstract
2. Sovereign Pillars
3. Examination Instructions (sitting rules, allowed reference material,
   identification requirements, mark allocation, time budget).
4. Section A — Short-Answer Questions — at least **25 questions**, each with
   a model answer of 3–6 sentences. Each question must cite a concrete
   KoreNet module, class, enum, or workflow.
5. Section B — Scenario Questions — at least **10 scenarios**, each 150–300
   words describing a sovereign situation, with 3–5 sub-questions and a
   full model answer.
6. Section C — Artefact Inspection — at least **5 artefact inspection
   questions** where the candidate is given a real-shaped envelope
   (ISO 20022 PACS.008 fragment, LICK signing header, evidence envelope,
   Sentinel TierEscalation event, etc.) and asked to identify errors,
   missing fields, or sovereign anti-patterns. Model answers included.
7. Section D — Doctrinal Essay — at least **3 essay prompts** with model
   paragraph outlines.
8. Marking Matrix — per-section weight and pass threshold.
9. Appeals Doctrine.
10. Closing Statement.

### 4.5 `05-case-scenarios` — Case Defence Scenarios

Required sections:

1. Abstract
2. Sovereign Pillars
3. Case Defence Format (structure of the viva, role of examiner, role of
   candidate, evidence expected).
4. Cases — **6–10 cases**, each:
   - Case ID (`C-<track>-<level>-<n>`)
   - Scenario (400–800 words) — must describe a plausible sovereign crisis,
     novel corridor event, or novel regulatory intervention anchored to real
     subsystems.
   - Candidate Brief (what the candidate is told at the start)
   - Panel Brief (what the examining panel privately holds — rubric and
     expected manoeuvres)
   - Model Defence Path (step-by-step the gold-standard response)
   - Failure Modes & Pitfalls
   - Rubric (minimum 6 rubric dimensions with weights)
   - Escalation Path to Sovereign Auditor
5. Composite Defence Drill — a cross-case drill combining 2–3 cases for
   Architect+ candidates.
6. Evidentiary Recording & Retention.
7. Closing Statement.

### 4.6 `06-instructor-guide` — Instructor Facilitator Guide

Required sections:

1. Abstract
2. Sovereign Pillars
3. Faculty Roster (example roles and entitlements).
4. Delivery Cadence — week-by-week schedule aligned to `LEVELS.<level>.duration_weeks`.
5. Contact-Hour Agenda — at least one full week's agenda expanded hour-by-hour.
6. Pedagogical Notes — minimum 10 teaching anti-patterns and corrections.
7. Rubric Calibration — how to calibrate between instructors, with worked
   examples.
8. Escalation Paths (broken link in corridor, candidate welfare, regulator
   observer presence, sovereign crisis mid-sitting).
9. Bond of Honour Re-affirmation Script (verbatim script plus annotated
   commentary).
10. Resource Pack — references to handbook sections, lab numbers, mock-exam
    sections, case IDs. Must cross-reference every major section of the other
    five artefacts.
11. Audit & Regulatory Observer Protocol.
12. Closing Statement.

---

## 5. Content anchoring — the canonical facts authors must honour

- **APO state machine** is `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`
  (4 states). There is no `ACCEPTED`, `POSTED`, `INVISIBLE`, `LOCKED`, or
  `SETTLED` state in APO. Source: `RailSync.Module/Services/UniversalVisibilityService.cs`.
- **Sentinel dual-enum model:**
  - `TransactionState` (0..12) lives in `Sentinel.Module/Enums/SentinelEnums.cs`.
    `CREATED=0 … FROZEN=12`. `FROZEN` is the sole frozen terminal; there is no
    `LEGAL_HOLD` member. Lift requires external authority (see "FROZEN-with-
    external-authority lift pattern").
  - `SentinelState` is the tier-based escalation enum in
    `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` —
    `CASE_OPEN … ERROR_REQUIRES_HUMAN`.
- **LICK** — HMAC-SHA256 signing envelope. Keys are HSM-backed (Azure Key
  Vault RSA-4096 + HMAC key families). LICK is never stored plaintext.
- **UETR** — UUIDv4 used as the canonical End-to-End Transaction Reference.
  Propagates across every sovereign hop; duplicates are rejected by
  `IdempotencyTicket`.
- **KoreChain** — double anchoring binds a PostgreSQL write to a KoreChain
  hash as one receipt; external anchors land on Bitcoin (`OP_RETURN`),
  Ethereum (`AnchorContract`), and TRON (`AnchorTx`).
- **Kore Collective registration number** — `2020/118214/07`. Use this in
  every sovereign-letterhead or notarial framing.
- **Bond of Honour** — real sovereign undertaking countersigned at enrolment.
  Breaches land in the Honour Ledger and may trigger credential revocation
  via a Bond Court dossier.
- **KORS.GoLive** — 19-section autonomous activation pipeline (canonical
  section count).
- **Framing language** — content is authored "from the production codebase
  and sovereign operating doctrine"; do not write "verbatim from codebase"
  (that framing was retired in PR #4451).

## 6. Style & tone

- Sovereign institutional prose. Third person. Formal present tense.
- British English spelling (authorise, organisation, programme).
- Numbered section/subsection headings (`## 4.2 …`). Never use ATX H1 except
  at the very top of the file.
- Use markdown tables freely for state machines, role matrices, rubric
  weights, fee matrices, and corridor topologies.
- Use fenced code blocks for JSON envelopes, enum listings, event schemas,
  `curl` commands, and runbook steps.
- Never emit mermaid diagrams (the pipeline does not render them).
- Pull quotes are emitted as markdown blockquotes.
- When citing a module or file, use the real file path as it appears in the
  repository tree.

## 7. Depth floors (hard minimums — anything short is rejected)

| Artefact | Min lines authored | Min distinct cited subsystems/enums/endpoints |
|----------|--------------------|-----------------------------------------------|
| `01-syllabus`          |  500 | 15 |
| `02-handbook`          | 2000 | 40 |
| `03-lab-runbook`       |  900 | 25 |
| `04-mock-exam`         |  900 | 30 |
| `05-case-scenarios`    |  900 | 25 |
| `06-instructor-guide`  |  700 | 20 |

Authors should treat these floors as the bottom; richer is welcome.

## 8. Non-negotiables

- No placeholder text of any kind.
- No "for illustrative purposes only" disclaimer. Every shape shown must be
  rooted in either a real production file, a documented whitepaper, or a
  published regulatory standard.
- No generic HR/PM course content. This is a sovereign regulatory programme.
- No emojis, no coloured-ink markers, no markdown HTML that does not render
  in the existing pipeline.
- No secrets, keys, tokens, PII, or account numbers — not even fictional ones
  that resemble real formats.

## 9. Build verification

After authoring, run:

```
python3 docs/whitepapers/build/courses/build_courses.py --unit <unit-slug>
```

to render the six PDFs for that unit. The pipeline strips the abstract into
the cover hero and applies the sovereign branding (crest, wordmark, seal,
watermark, running header/footer, navy-gold palette). Nothing in the markdown
needs to handle branding directly — keep the source clean markdown.
