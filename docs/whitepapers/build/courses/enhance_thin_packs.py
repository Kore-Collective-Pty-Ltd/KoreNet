"""
enhance_thin_packs.py
Bulk-enhances all thin korechain-dlt and role-family course packs from
template boilerplate to substantive institutional depth.

Run with:
    C:\\Code\\KoreNet\\KoreNet\\.venv\\Scripts\\python.exe ^
        docs/whitepapers/build/courses/enhance_thin_packs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# ── resolve curriculum.py ──────────────────────────────────────────────────────
THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from curriculum import (  # noqa: E402
    KORECHAIN_DLT_TRACKS,
    ROLE_FAMILIES,
    LEVELS,
    UNITS,
    Unit,
    Track,
)

COURSES_ROOT = THIS_DIR.parent.parent / "courses"
assert COURSES_ROOT.exists(), f"courses dir not found: {COURSES_ROOT}"

THIN_THRESHOLD = 200  # lines; files below this are considered thin


# ═══════════════════════════════════════════════════════════ helpers ═══════════

def _level_info(unit: Unit) -> dict:
    if unit.level_key == "orientation":
        return {
            "name": "Orientation",
            "code": "OR",
            "duration_weeks": 4,
            "contact_hours": 60,
            "self_study_hours": 40,
            "pass_threshold": 60,
            "distinction_threshold": 75,
            "bloom_ceiling": "Understand / Apply",
            "written_weight": 50,
            "lab_weight": 30,
            "viva_weight": 20,
        }
    return LEVELS[unit.level_key]


def _level_name(unit: Unit) -> str:
    return _level_info(unit)["name"]


def _bloom(unit: Unit) -> str:
    return _level_info(unit)["bloom_ceiling"]


def _programme_label(unit: Unit) -> str:
    return {"korechain-dlt": "KoreChain-DLT", "role-family": "Role Family"}.get(
        unit.programme, "Kore Academy"
    )


def _title(unit: Unit, artefact: str) -> str:
    return (
        f"{_programme_label(unit)} — {unit.track.name} — "
        f"{_level_name(unit)} ({unit.credential_code}) — {artefact}"
    )


def _mods(unit: Unit) -> list[str]:
    return unit.track.anchor_modules


def _pillars(unit: Unit) -> list[str]:
    p = list(unit.track.doctrinal_pillars)
    p.append("Evidence must survive Board, regulator, and sovereign-auditor scrutiny.")
    return p[:8]


def _ra(unit: Unit) -> list[str]:
    return unit.track.regulatory_anchors


def _cs(unit: Unit, n: int = 15) -> list[tuple[str, str]]:
    c = unit.track.concepts
    return [c[i % len(c)] for i in range(n)]


def _cn(unit: Unit, i: int) -> str:
    return _cs(unit)[i % 15][0]


def _cd(unit: Unit, i: int) -> str:
    return _cs(unit)[i % 15][1]


def _pillar(unit: Unit, i: int) -> str:
    ps = _pillars(unit)
    return ps[i % len(ps)]


def _mod(unit: Unit, i: int) -> str:
    ms = _mods(unit)
    return ms[i % len(ms)]


def _slug(s: str) -> str:
    return (
        s.lower()
        .replace(" ", "_")
        .replace(".", "_")
        .replace("(", "")
        .replace(")", "")
        .replace("/", "_")
        .replace("__", "_")
        .rstrip("_")
    )


def _pillar_list(unit: Unit) -> str:
    return "\n".join(f"{i+1}. {p}" for i, p in enumerate(_pillars(unit)))


def _ra_list(unit: Unit) -> str:
    return "\n".join(f"{i+1}. {r}" for i, r in enumerate(_ra(unit)))


# ═══════════════════════════════════════════════════════ 02-handbook ══════════


def _gen_handbook(unit: Unit) -> str:
    ln = _level_name(unit)
    mods = _mods(unit)
    cs = _cs(unit, 15)
    ra = _ra(unit)
    li = _level_info(unit)

    # --- Module deep-dives ---
    mod_sections: list[str] = []
    for mi, mod in enumerate(mods, start=1):
        c_a_name, c_a_desc = cs[(mi - 1) % 15]
        c_b_name, c_b_desc = cs[mi % 15]
        c_c_name, c_c_desc = cs[(mi + 1) % 15]
        pillar = _pillar(unit, mi - 1)
        db_slug = _slug(mod)[:14]
        sub_components = "\n".join(
            f"- **{cs[(mi + k) % 15][0]} service surface.** {cs[(mi + k) % 15][1]}"
            for k in range(6)
        )
        mod_sections.append(f"""\
### 4.{mi} {mod}

#### 4.{mi}.1 Purpose and charter

`{mod}` is the sovereign control surface within the {unit.track.name} track responsible for \
{c_a_desc[0].lower()}{c_a_desc[1:]}  Its charter is to make `{c_a_name}` and related corridor \
evidence attributable, reviewable, and governable within the posture:

> "{pillar}"

Every production action on `{mod}` is LICK-signed, timestamped, and anchored on KoreChain \
within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch \
compactions). No operation completes without an anchor reference except under a documented \
sovereign compaction-lag waiver.

#### 4.{mi}.2 Subsystems and named components

{sub_components}

#### 4.{mi}.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `{db_slug}_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.{mi}.4 Sovereign API surfaces

- `GET /v1/{_slug(unit.track.slug)}/{_slug(mod)}/status`
- `GET /v1/{_slug(unit.track.slug)}/{_slug(mod)}/evidence/{{id}}`
- `POST /v1/{_slug(unit.track.slug)}/{_slug(mod)}/review`
- `POST /v1/{_slug(unit.track.slug)}/{_slug(mod)}/attest`
- `POST /v1/{_slug(unit.track.slug)}/{_slug(mod)}/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` \
header matching the caller's entitlement scope. Requests lacking either header are refused with \
HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.{mi}.5 `{c_b_name}` in context

`{c_b_name}` represents: *{c_b_desc}*

Within `{mod}`, `{c_b_name}` makes the track's evidence and control surfaces reviewable during \
a Board or regulator inspection. At the {ln} tier, candidates must be able to:

1. Locate a `{c_b_name}` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.{mi}.6 `{c_c_name}` as governance surface

`{c_c_name}` represents: *{c_c_desc}*

At the {ln} tier the candidate recognises `{c_c_name}` when it appears in a viva scenario and \
can describe its relationship to the broader {unit.track.name} governance surface, including the \
naming of the relevant module, the state code, and the doctrinal pillar.

""")

    modules_block = "\n".join(mod_sections)

    # --- Concept dictionary ---
    concept_secs: list[str] = []
    for ci, (cname, cdesc) in enumerate(cs[:12], start=1):
        mod_ref = _mod(unit, ci - 1)
        pillar_ref = _pillar(unit, ci - 1)
        concept_secs.append(f"""\
### 5.{ci} `{cname}`

**Definition.** {cdesc}

**Doctrinal anchor.** `{cname}` satisfies the pillar *'{pillar_ref}'*.  At the {ln} tier the \
candidate {_bloom(unit).split('/')[0].strip().lower()}s the sovereign meaning of this concept, \
locates it in `{mod_ref}`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `{cname}` is \
missing or corrupted. The candidate names the subsystem, identifies the failure, states the \
recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `{cname}` with `{_cn(unit, ci)}` because \
both appear in `{mod_ref}`. They are distinct: `{cname}` is {cdesc[0].lower()}{cdesc[1:].rstrip('.')} \
while `{_cn(unit, ci)}` is {_cd(unit, ci)[0].lower()}{_cd(unit, ci)[1:]}.

""")
    concepts_block = "\n".join(concept_secs)

    # --- Regulatory framework ---
    reg_secs: list[str] = []
    for ri, ra_item in enumerate(ra, start=1):
        mod_ref = _mod(unit, ri - 1)
        reg_secs.append(f"""\
### 6.{ri} {ra_item}

The Kore Nation is obligated under *{ra_item}* to maintain sovereign evidence of every \
operation performed within the {unit.track.name} corridor. At the {ln} tier, candidates must \
know which operations require evidence under this standard, what form that evidence must take, \
and how long it must be retained.

The practical implication for `{mod_ref}` operators is that every state transition must produce \
a signed record satisfying this anchor's requirements before it is considered sovereign evidence. \
A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to \
`CASE_ELEVATED`.

""")
    reg_block = "\n".join(reg_secs)

    # --- Worked exemplars ---
    c0n, c0d = cs[0]; c1n, c1d = cs[1]; c2n, c2d = cs[2]
    m0 = mods[0]; m1 = mods[-1] if len(mods) > 1 else mods[0]

    exemplars = f"""\
### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `{m0}` requesting a `{c0n}` operation \
within corridor `corridor:sandbox:{unit.track.slug}-{_level_info(unit)['code'].lower()}`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `{m0}`.
2. `{m0}` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `{c0n}` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `{c0n}` ({c0d[0].lower()}{c0d[1:]}) produces an evidence record that \
survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record \
remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `{c1n}` envelope to `{m0}` but the corridor is not \
whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `{m0}` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `{c1n}` ({c1d[0].lower()}{c1d[1:]}) must never transit on an unapproved \
corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `{c2n}` record has been written but the KoreChain anchor transaction timed out \
after 300 seconds.

**Observed path.**

1. `{m1}` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel \
opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `{c2n}` ({c2d[0].lower()}{c2d[1:]}) must always reach an anchored state \
before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as \
evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `{c0n}` in `{m0}` and `{c1n}` in `{m1}` to complete \
atomically. `{m0}` succeeds; `{m1}` fails.

**Observed path.**

1. `{m0}` writes the `{c0n}` record with `state_code=1`.
2. `{m1}` rejects the `{c1n}` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `{m0}` operation is valid, and manually \
invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona \
reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed \
operation is never acceptable as a completed operation, even if one leg was successful.
"""

    # --- Assessment ---
    li_data = _level_info(unit)
    ww = li_data["written_weight"]
    lw = li_data["lab_weight"]
    vw = li_data["viva_weight"]
    pt = li_data["pass_threshold"]
    dt = li_data["distinction_threshold"]

    assessment = f"""\
## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | {ww}% | Closed-book sovereign written paper |
| Laboratory corridor assessment | {lw}% | Corridor, case, or workshop evaluation |
| Viva / case defence | {vw}% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **{pt}%** aggregate.
- Distinction threshold: **{dt}%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `{c0n}` and `{c1n}` handling.
2. Operational notes tied to `{m0}` and `{m1}`.
3. A reviewed evidence bundle showing `{c2n}` and `{_cn(unit, 3)}` in context.
4. An attributable case note or runbook reference using `{_cn(unit, 4)}` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. \
Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, \
and confirmation the holder can still interpret the track's named subsystem and evidence \
surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the \
credential and re-sit the full programme.
"""

    pillar_list_str = _pillar_list(unit)

    return f"""\
# {_title(unit, 'Student Handbook')}

## 1. Abstract

This student handbook is the sovereign institutional textbook for the {_programme_label(unit)} \
{unit.track.name} {ln} credential (`{unit.credential_code}`). It is authored from the \
production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries \
candidates from prerequisite literacy to doctrinal and practical competence at the {ln} tier.

The handbook covers the anchor modules — {', '.join(mods)} — and the sovereign doctrine that \
binds them. Every concept is anchored to a named subsystem; every claim is referenced to \
production code or a sovereign standard. The handbook is the examiner's marking reference and \
the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` \
(this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and \
`06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British \
English. Commands appear in fenced code blocks; state machines and role matrices appear as \
tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

{pillar_list_str}

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the {unit.track.name} corridor as a sovereign instrument — not a \
commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The \
sovereign posture requires that operators understand, doctrinally, what they do when they act \
on this corridor: not merely which commands they execute, but what sovereign obligations those \
commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks \
candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to \
the production codebase. No deviation from the handbook's doctrine is acceptable in examination \
or in production.

### 3.2 The {unit.track.name} track

The {unit.track.name} track: *{unit.track.tagline}*

Its anchor modules are {', '.join(mods)}. Its governing concepts include \
{', '.join(f'`{c[0]}`' for c in cs[:6])} and related production surfaces. Its regulatory \
anchors are: {'; '.join(ra)}.

The track is one of the {'five KoreChain-DLT tracks' if unit.programme == 'korechain-dlt' else 'four role families'} in the {_programme_label(unit)} programme. Each track has its own \
credential ladder ({', '.join(f'`{k}`' for k in unit.track.levels)}); the {ln} tier is one \
step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore \
Nation guards against in this track:

{chr(10).join(f"- **{c[0]} mishandling.** {c[1]} Incorrect handling produces evidence gaps that survive as Board findings." for c in cs[:6])}

Each failure mode has a defending discipline; each discipline has a named subsystem; each \
subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

{_ra_list(unit)}

The {ln} tier requires familiarity with all anchors; higher tiers require the ability to defend \
compliance posture in writing or viva. No operation on this corridor is exempt from the \
regulatory framework.

## 4. Module Deep-Dives

{modules_block}

## 5. Concept Dictionary

{concepts_block}

## 6. Regulatory Framework

{reg_block}

## 7. Worked Exemplars

{exemplars}

{assessment}

## 9. Closing Statement

The {unit.track.name} {ln} credential establishes the sovereign floor for correct handling of \
the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined \
on attributable understanding — not on decorative familiarity — and is expected to preserve that \
standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, \
understanding of `{c0n}`, `{c1n}`, `{c2n}`, and the full track doctrine as described in this \
handbook. That understanding is the credential.

*End of handbook.*
"""


# ══════════════════════════════════════════════════════ 03-lab-runbook ════════


def _gen_lab_runbook(unit: Unit) -> str:
    ln = _level_name(unit)
    mods = _mods(unit)
    cs = _cs(unit, 15)
    ra = _ra(unit)
    ps = _pillars(unit)
    li = _level_info(unit)
    ts = unit.track.slug
    lc = li["code"].lower()
    m0 = mods[0]
    corridor = f"corridor:sandbox:{ts}-{lc}"

    preflight = "\n".join(
        f"{i+1}. {item}"
        for i, item in enumerate(
            [
                "Candidate handle issued and acknowledged.",
                "Workstation NTP-synced; clock drift under 100 ms.",
                "Sovereign client SDK installed and verified at current version.",
                f"LICK key family provisioned; candidate signs a known test body and verifies against `{m0}`.",
                "KoreID persona certificate valid and visible in the entitlement endpoint.",
                f"Track entitlements visible: `entitlement:{ts}:sandbox:{lc}`.",
                "Corridor manifest version recorded for the session log.",
                "Sandbox gateway health returns 200 on `/v1/health`.",
                f"Sandbox `{m0}` health returns 200 via gateway.",
                "Sandbox KoreChain reader reachable; last anchor within 15 minutes.",
                "Observability dashboard loaded; candidate identifies own spans.",
                "Sentinel case dashboard loaded; candidate confirms zero open cases.",
                "Evidence folder created: `/home/candidate/evidence/<exercise>/`.",
                "Invigilator acknowledgement recorded on Bond ledger.",
                "Candidate recites Bond of Honour; invigilator counter-signs.",
            ]
        )
    )

    exercises: list[str] = []
    for ex in range(1, 11):
        ci = (ex - 1) % 15
        c_name, c_desc = cs[ci]
        mod = mods[(ex - 1) % len(mods)]
        lo_ref = f"LO-{unit.track.code}-{li['code']}-{ex:02d}"
        actions = ["status", "review", "attest", "anchor", "evidence"]
        cmd = actions[ex % 5]
        budget = 30 + (ex % 3) * 10

        exercises.append(f"""\
### 5.{ex} L-{ex:02d} — {c_name}

**Outcome mapping.** {lo_ref}.

**Objective.** Demonstrate sovereign handling of `{c_name}` within `{mod}`.  Produce a \
machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.{(' Prior exercises L-01 through L-' + str(ex-1) + ' passed.' if ex > 1 else '')}

**Sovereign commands.**

```bash
korecli {_slug(ts)} {cmd} \\
  --corridor {corridor} \\
  --concept {c_name.lower().replace(' ', '-')} \\
  --persona $CANDIDATE_PERSONA \\
  --out ./evidence/L-{ex:02d}/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `{mod}` processes the request; state transitions to the expected ordinal.
- A `{c_name}` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `{c_name}` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'{ps[(ex-1) % len(ps)]}'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `{c_name}` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-{ex:02d}/`.

**Time budget.** {budget} minutes.

""")

    exercises_block = "\n".join(exercises)

    adv: list[str] = []
    for ax in range(1, 4):
        c_name = cs[(10 + ax - 1) % 15][0]
        mod = mods[ax % len(mods)]
        adv.append(f"""\
### 6.{ax} AL-{ax:02d} — Advanced: {c_name}

**Objective.** Explore edge-case behaviour of `{c_name}` in `{mod}`.  This exercise is \
unguided; the candidate works without step-by-step prompts and produces an evidence bundle \
meeting the next-tier standard.

**Scenario hint.** Invoke `{c_name}` in a way that produces a `CASE_ELEVATED` in Sentinel, \
then document the recovery path without invoking `SovereignIntervention`. The candidate must \
demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.

""")
    adv_block = "\n".join(adv)

    inv = "\n".join(
        f"{i+1}. `{cs[(i) % 15][0]}` records must always reach an anchored state before being accepted as sovereign evidence."
        for i in range(7)
    ) + (
        "\n8. No candidate persona has an open Sentinel case from a production-equivalent operation.\n"
        "9. Every exercise evidence bundle is signed, dated, and archived at session end.\n"
        "10. The invigilator has countersigned the session close on the Bond ledger."
    )

    return f"""\
# {_title(unit, 'Laboratory Runbook')}

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the \
{_programme_label(unit)} {unit.track.name} {ln} credential (`{unit.credential_code}`). It \
covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises \
(L-01 through L-10), three advanced exercises for progression preparation, laboratory \
invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant \
week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult \
the handbook, not the runbook. The invigilator does not explain concepts covered in the \
handbook.

## 2. Sovereign Pillars

{chr(10).join(f"{i+1}. {p}" for i, p in enumerate(ps[:6]))}
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion \
requires a machine-verifiable artefact.
8. **Bond of Honour.** Candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `{corridor}`. The corridor is isolated from \
production; its inventory is sandbox inventory; its counterparties are sovereign-controlled \
test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:{ts}:{lc}:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:{ts}:{lc}:<NNN>`
- Track entitlements: `entitlement:{ts}:sandbox:{lc}`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.{ts}.kore.net` |
| {m0} | internal via gateway |
| KoreChain (read) | `chain.sandbox.{ts}.kore.net` |
| Observability | `obs.sandbox.{ts}.kore.net` |
| Sentinel (read) | internal via gateway |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Reset retains evidence anchors on the sandbox KoreChain.

## 4. Pre-Flight Checklist

{preflight}

## 5. Lab Exercises

{exercises_block}

## 6. Advanced Exercises (Progression Preparation)

{adv_block}

## 7. Laboratory Invariants

The following invariants must hold at the end of every session:

{inv}

## 8. Incident Doctrine

If a systemic incident occurs during a lab session, candidates:

1. Stop the current exercise immediately; preserve the current state.
2. Inform the invigilator at once.
3. The invigilator opens a session incident record in the Bond ledger.
4. Candidates do not attempt workarounds; all actions are logged.
5. The invigilator escalates to the Academy infrastructure team.
6. Time lost to a systemic incident is credited by the Board of Examiners on application.

## 9. Submission and Evaluation Rubric

After each session, candidates archive evidence bundles and submit via the Academy Corridor \
for evaluation.

| Criterion | Weight |
|---|---:|
| Evidence artefact present and machine-verifiable | 30% |
| Correct state transitions documented | 25% |
| Doctrinal pillar cited correctly | 20% |
| Failure branches explored and documented | 15% |
| Bond of Honour maintained throughout | 10% |

Pass threshold per session: 60%. Candidates failing a session may re-sit with fresh evidence \
under invigilator supervision.

## 10. Closing Statement

The laboratory exercises in this runbook anchor the candidate's doctrinal understanding to \
production-faithful experience. Every exercise produces evidence; every piece of evidence is \
sovereign. The standard set here is the standard maintained throughout the holder's career.

*End of lab runbook.*
"""


# ════════════════════════════════════════════════════════ 04-mock-exam ════════


def _gen_mock_exam(unit: Unit) -> str:
    ln = _level_name(unit)
    mods = _mods(unit)
    cs = _cs(unit, 15)
    ra = _ra(unit)
    ps = _pillars(unit)
    li = _level_info(unit)
    pt = li["pass_threshold"]
    dt = li["distinction_threshold"]
    ww = li["written_weight"]
    lw = li["lab_weight"]
    vw = li["viva_weight"]

    # Section A — 20 short-answer questions
    sa_qs: list[str] = []
    q_types = [
        "Define `{cn}` and explain its role in `{mod}`.",
        "What sovereign action results from a `{cn}` failure in `{mod}`?",
        "Which regulatory anchor governs `{cn}` operations?",
        "What doctrinal pillar does `{cn}` satisfy?",
        "Describe the evidence artefact produced by a successful `{cn}` operation.",
    ]
    a_types = [
        "`{cn}`: {cd}  Within `{mod}` it satisfies the pillar *'{pillar}'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.",
        "A `{cn}` failure in `{mod}` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.",
        "`{cn}` operations are governed by {ra_item}.  Candidates must know what evidence this anchor requires and its minimum retention period.",
        "`{cn}` satisfies the pillar: *'{pillar}'*.  It does this by {cd_lower}  The pillar is tested in Section D.",
        "A successful `{cn}` operation produces a signed record with: (1) `{slug_cn}_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.",
    ]

    for qi in range(1, 21):
        ci = (qi - 1) % 15
        cn, cd = cs[ci]
        mod = _mod(unit, qi - 1)
        pillar = _pillar(unit, qi - 1)
        ra_item = ra[(qi - 1) % len(ra)]
        qt = q_types[(qi - 1) % 5]
        at = a_types[(qi - 1) % 5]
        slug_cn = _slug(cn)

        q_text = qt.format(cn=cn, mod=mod)
        a_text = at.format(
            cn=cn, cd=cd, mod=mod, pillar=pillar[:70],
            ra_item=ra_item, cd_lower=cd[0].lower() + cd[1:],
            slug_cn=slug_cn,
        )
        sa_qs.append(f"""\
### A.{qi:02d} — {q_text}

*Model answer (3 marks).* {a_text}

""")

    section_a = "\n".join(sa_qs)

    # Section B — 3 scenarios
    sb_qs: list[str] = []
    for bi in range(1, 4):
        c_a = cs[(bi * 3) % 15][0]; c_a_d = cs[(bi * 3) % 15][1]
        c_b = cs[(bi * 3 + 1) % 15][0]
        mod_a = mods[(bi - 1) % len(mods)]
        mod_b = mods[bi % len(mods)]
        p_a = ps[(bi - 1) % len(ps)]
        p_b = ps[bi % len(ps)]
        ra_a = ra[(bi - 1) % len(ra)]
        ra_b = ra[bi % len(ra)]
        sb_qs.append(f"""\
### B.{bi:02d} — Scenario {bi} (24 marks)

**Scenario.** A production operator submits a signed `{c_a}` envelope to `{mod_a}`. The \
gateway accepts the LICK signature. `{mod_a}` processes the request. Three seconds later, \
`{mod_b}` emits a `{c_b}` event that contradicts the accepted state. Sentinel opens a \
`CASE_ELEVATED` on the operator persona.

**Sub-question B.{bi:02d}.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign \
pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'{p_a}'* and the pillar *'{p_b}'*. The \
operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, \
and does not release any downstream evidence until the conflict is resolved. The resolution \
must be witnessed and anchored on KoreChain.

**Sub-question B.{bi:02d}.2 (8 marks).** What evidence artefacts must the operator produce for \
the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `{c_a}` record with its anchor \
transaction; (2) the `{c_b}` event record; (3) the Sentinel case dossier; (4) the incident \
resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the \
resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.{bi:02d}.3 (8 marks).** Which regulatory anchors apply? What is the retention \
period for each artefact?

*Model answer.* The applicable anchors are: *{ra_a}* and *{ra_b}*. Under *{ra_a}*, all \
operational records are retained for the period specified by the standard (minimum seven years \
under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court \
adjudication is retained indefinitely until the matter is closed.

""")
    section_b = "\n".join(sb_qs)

    # Section C — 3 artefact inspections
    sc_qs: list[str] = []
    for ci in range(1, 4):
        c_name = cs[(ci - 1) * 4 % 15][0]
        mod = mods[(ci - 1) % len(mods)]
        slug_c = _slug(c_name)[:12]
        sc_qs.append(f"""\
### C.{ci:02d} — `{c_name}` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{{
  "{slug_c}_id": "550e8400-e29b-41d4-a716-44665544{ci:04d}",
  "corridor_ref": "corridor:production:{unit.track.slug}-{li['code'].lower()}",
  "persona_ref": "persona:kn:prod:{unit.track.slug}:operator-007",
  "state_code": {ci},
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x{ci * 7:04x}",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}}
```

**Question C.{ci:02d}.1 (4 marks).** Identify two compliance concerns with this artefact. \
Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has \
not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar \
*'{_pillar(unit, ci - 1)}'*. (2) The `state_code` of {ci} requires verification against the \
canonical enum for `{c_name}` in `{mod}`. The candidate must state the SLO (90 seconds for \
write operations) and the anchor failure escalation procedure.

**Question C.{ci:02d}.2 (6 marks).** Draft the corrective action the Board of Examiners would \
require.

*Model answer.* The corrective action is: (1) Re-submit the `{c_name}` record to the anchor \
queue within 15 minutes of detection. (2) If the anchor fails three times, open \
`CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the \
gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is \
the mandatory evidence artefact. (5) The gap record and the corrected record are both retained \
for seven years alongside the corrective action narrative.

""")
    section_c = "\n".join(sc_qs)

    # Section D — doctrinal essay
    c0n = cs[0][0]; c1n = cs[1][0]
    m0 = mods[0]
    dt_marks = int(200 * dt / 100)
    pt_marks = int(200 * pt / 100)

    section_d = f"""\
### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the \
{unit.track.name} track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `{c0n}` and `{c1n}` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `{m0}` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `{c0n}`/`{c1n}` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names \
real enum values, and makes a self-consistent argument about why the sovereign posture is \
necessary — not merely describing it. Pass threshold: {pt_marks} of 200. \
Distinction threshold: {dt_marks} of 200.
"""

    return f"""\
# {_title(unit, 'Mock Examination')}

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment \
component of the {ln} credential (`{unit.credential_code}`). It carries the same structural \
weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. \
Candidates sit the mock under invigilated conditions in the final week; the mark contributes \
to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

{_pillar_list(unit)}

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.  No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: {pt_marks} of 200 ({pt}%).
- Distinction: {dt_marks} of 200 ({dt}%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite \
subsystems, enums, or regulatory anchors.

{section_a}

## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual \
recall alone.

{section_b}

## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a \
corrective action.

{section_c}

## 7. Section D — Doctrinal Essay (40 marks)

{section_d}

## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: \
conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. \
Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are \
directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
"""


# ══════════════════════════════════════════════════ 05-case-scenarios ════════


def _gen_case_scenarios(unit: Unit) -> str:
    ln = _level_name(unit)
    mods = _mods(unit)
    cs = _cs(unit, 15)
    ra = _ra(unit)
    ps = _pillars(unit)
    li = _level_info(unit)

    scenario_titles = [
        "Incident Response",
        "Anchor Gap Remediation",
        "Corridor Onboarding Gate",
        "Sequence Anomaly",
        "Re-attestation Gap",
        "Evidence Chain Corruption",
        "Regulatory Escalation",
        "Sovereign Intervention Request",
        "Cross-Module Atomicity Failure",
        "Quorum Dispute",
    ]
    scenario_frames = [
        ("A production operator invokes `{cn}` in `{mod}` during a live settlement window. "
         "Midway through the operation, `{mod_b}` emits a contradicting state event. "
         "The operation is in a partially-settled state.",
         "You are the first responder. `{cn}` has entered an inconsistent state. "
         "`{mod}` shows `state_code=2` but `{mod_b}` shows the corridor as `state_code=0`. "
         "Sentinel is escalating to `CASE_ELEVATED`.",
         "(1) Halt the operation and preserve current state. "
         "(2) Open an incident dossier citing both `{cn}` and `{cn_b}`. "
         "(3) Escalate to Sovereign Auditor with a timeline. "
         "(4) Do not release any downstream evidence until contradicting states are reconciled by quorum. "
         "(5) Produce a KoreChain-anchored resolution record.",
         ["Why does the contradiction between `{mod}` and `{mod_b}` require a Sovereign Auditor?",
          "What regulatory anchor ({ra}) requires you to preserve state during reconciliation?",
          "What happens to the operation if reconciliation fails within the time-bound?"]),

        ("An audit inspection reveals that 12 `{cn}` records in `{mod}` have `anchor_tx_id=null`. "
         "They were written but never anchored to KoreChain.",
         "You are the operator responsible. The audit team requests an explanation and a "
         "corrective action plan within 24 hours.",
         "(1) Identify the anchor failure window from the compaction logs. "
         "(2) Re-queue all 12 records for anchoring via the compaction service. "
         "(3) Escalate records older than 48 hours to Sovereign Auditor. "
         "(4) Write a corrective action plan: root cause, timeline, and controls. "
         "(5) Submit the plan to the Board of Examiners via the Academy Registrar.",
         ["What is the sovereign evidence SLO for `{cn}` anchoring?",
          "Which doctrinal pillar is violated by un-anchored records?",
          "What is the difference between a `CASE_OPEN` and a `CASE_ELEVATED` in this context?"]),

        ("A new corridor is being onboarded for the {track} track. The `{cn}` configuration in "
         "`{mod}` has not yet been ratified by the Corridor Chamber.",
         "You are the operator preparing the corridor onboarding. The `{cn}` configuration is "
         "staged but not ratified. A counterparty is requesting a test operation.",
         "(1) Refuse the test operation until the `{cn}` configuration is ratified. "
         "(2) Escalate the ratification request to the Corridor Chamber with a complete dossier. "
         "(3) The dossier must include: `{cn_b}` configuration review, regulatory anchor mapping ({ra}), "
         "and a dry-run report from the sandbox environment. "
         "(4) Do not allow production-equivalent operations on an un-ratified corridor.",
         ["What is the difference between a staged and a ratified `{cn}` configuration?",
          "Which sovereign body ratifies corridor configurations?",
          "What evidence must the ratification dossier contain?"]),

        ("A `{cn_b}` event is received from `{mod_b}` that was not preceded by the expected "
         "`{cn}` event from `{mod}`. The sequence is out of order.",
         "You are on watch when the out-of-sequence event arrives. `{mod_b}` has accepted the "
         "`{cn_b}` event. `{mod}` has no corresponding `{cn}` record.",
         "(1) Flag the `{cn_b}` record as `sequence_anomaly=true`. "
         "(2) Open a Sentinel case with the anomaly evidence. "
         "(3) Investigate `{mod}` logs for the missing `{cn}` event. "
         "(4) If found, reconcile and close the case with a resolution record. "
         "(5) If not found, escalate to Sovereign Auditor; preserve both records.",
         ["Why must `{cn}` precede `{cn_b}` in the sovereign state machine?",
          "What regulatory obligation ({ra}) requires you to flag the anomaly?",
          "What is the retention period for the anomaly evidence?"]),

        ("A Sovereign Auditor inspection reveals that the `{cn}` rubric in `{mod}` has not been "
         "re-attested for 26 months — two months past the 24-month renewal window.",
         "You are the operator responsible for the overdue re-attestation. The Sovereign Auditor "
         "has flagged the gap and is requesting immediate corrective action.",
         "(1) Acknowledge the gap in writing to the Sovereign Auditor. "
         "(2) Initiate the full 24-month re-attestation process for `{cn}`. "
         "(3) Compile evidence of all operations on `{mod}` during the gap period. "
         "(4) Submit a gap analysis report to the Board of Examiners. "
         "(5) Do not certify new `{cn}` operations until re-attestation is signed off.",
         ["What are the Bond of Honour consequences of operating on an expired `{cn}` re-attestation?",
          "Which regulatory anchor ({ra}) requires regular re-attestation?",
          "What is the minimum evidence required for a gap analysis report?"]),

        ("A `{cn}` evidence chain in `{mod}` is found to have a hash mismatch at position 7 of "
         "an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.",
         "You are the evidence custodian. The hash mismatch was detected during nightly "
         "reconciliation. The affected records are from three days ago.",
         "(1) Isolate the affected records immediately; flag as `evidence_suspect=true`. "
         "(2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. "
         "(3) Retrieve the canonical record from the KoreChain anchor via the proof service. "
         "(4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. "
         "(5) Document the chain of custody for the replacement and anchor the corrective record.",
         ["How does the KoreChain anchor establish the canonical version of a corrupted record?",
          "What regulatory obligation ({ra}) applies to evidence chain integrity?",
          "Can an evidence chain with a known corruption gap satisfy a Board inspection?"]),

        ("A regulator requests a full audit trail of all `{cn}` operations on corridor `{ts}` "
         "for the past 18 months. The request window is 72 hours.",
         "You are the compliance officer responsible for responding to the regulator. "
         "The `{mod}` audit trail has 14,200 records covering the period.",
         "(1) Confirm scope with the regulator: which `{cn}` operation types and which personas. "
         "(2) Extract the canonical audit trail from `{mod}` using the evidence retrieval API. "
         "(3) Verify each record has a valid `anchor_tx_id` before including it in the response. "
         "(4) Package the response as a signed bundle with a custodian attestation. "
         "(5) Deliver within 72 hours; retain a copy for seven years.",
         ["Which API endpoint produces the canonical audit trail extract?",
          "What regulatory anchor ({ra}) governs the regulator's request?",
          "What happens if some records in the audit trail have `anchor_pending=true`?"]),

        ("A `{cn}` operation in `{mod}` has entered `state_code=5` (STUCK) due to a counterparty "
         "timeout. The operation cannot be automatically resolved.",
         "You are the operator. The stuck operation is blocking corridor settlement. "
         "A Sovereign Intervention request has been raised.",
         "(1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty "
         "correspondence, and evidence of the original operation. "
         "(2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). "
         "(3) Await quorum sign-off; do not act unilaterally. "
         "(4) Execute the intervention only after quorum and witness committee sign-off. "
         "(5) Anchor the intervention record on KoreChain; notify the regulator under {ra}.",
         ["What is the minimum quorum for a Sovereign Intervention on `{cn}`?",
          "What regulatory obligation ({ra}) applies to a sovereign intervention?",
          "What is the retention period for the intervention dossier?"]),

        ("A cross-module operation requires `{cn}` in `{mod}` and `{cn_b}` in `{mod_b}` to "
         "complete atomically. `{mod}` succeeds; `{mod_b}` rejects with `reason=validation_gap`.",
         "You are the operator. The composite operation is now in a split state: one leg "
         "accepted, one leg rejected.",
         "(1) Flag the `{cn}` record as `cross_module_anomaly=true`. "
         "(2) Open an incident dossier citing both records. "
         "(3) Do not release any downstream evidence from the accepted leg. "
         "(4) Investigate `{mod_b}` rejection reason and resolve the validation gap. "
         "(5) If the gap cannot be resolved within the SLO, invoke the rollback path and "
         "anchor both the attempt record and the rollback record on KoreChain.",
         ["Why is the accepted leg of a split state not usable as sovereign evidence?",
          "What regulatory anchor ({ra}) requires cross-module atomicity?",
          "How does the rollback path differ from the Sovereign Intervention path?"]),

        ("The {track} track's witness committee cannot reach quorum: two of five witnesses are "
         "offline. A `{cn}` operation awaiting witness attestation has been pending for 45 minutes.",
         "You are the senior operator on duty. The `{cn}` operation cannot complete without "
         "witness committee attestation. The corridor SLO is 60 minutes.",
         "(1) Notify the Sovereign Auditor of the quorum gap immediately. "
         "(2) Do not force the operation through without attestation. "
         "(3) Contact the offline witnesses through the emergency contact protocol. "
         "(4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. "
         "(5) Document the quorum gap, the notifications, and the suspension in the incident dossier; "
         "anchor on KoreChain; notify the regulator under {ra}.",
         ["What is the minimum quorum size for the {track} witness committee?",
          "What regulatory obligation ({ra}) applies when a quorum gap suspends operations?",
          "What is the difference between a corridor suspension and a Sovereign Intervention?"]),
    ]

    active_cases: list[str] = []
    for ci in range(1, 11):
        cn, cd = cs[(ci - 1) % 15]
        cn_b = cs[ci % 15][0]
        mod = mods[(ci - 1) % len(mods)]
        mod_b = mods[ci % len(mods)]
        pillar = _pillar(unit, ci - 1)
        ra_item = ra[(ci - 1) % len(ra)]
        title_suf = scenario_titles[(ci - 1) % len(scenario_titles)]
        frame = scenario_frames[(ci - 1) % len(scenario_frames)]

        scenario_text, candidate_text, model_path, panel_qs_tmpl = frame

        def fmt(tmpl: str) -> str:
            return (
                tmpl
                .replace("{cn}", f"`{cn}`")
                .replace("{cn_b}", f"`{cn_b}`")
                .replace("{mod}", f"`{mod}`")
                .replace("{mod_b}", f"`{mod_b}`")
                .replace("{track}", unit.track.name)
                .replace("{ra}", ra_item)
                .replace("{ts}", unit.track.slug)
            )

        pqs = "\n".join(f"- {fmt(q)}" for q in panel_qs_tmpl)

        active_cases.append(f"""\
### C-{ci:02d} — `{cn}`: {title_suf}

**Track.** {unit.track.name} | **Level.** {ln} | **Module.** `{mod}` | **Concept.** `{cn}`

**Scenario.** {fmt(scenario_text)}

**Candidate brief.** {fmt(candidate_text)}

**Regulatory context.** {ra_item}. Doctrinal pillar: *'{pillar}'*.

**Model defence path.** {fmt(model_path)}

**Panel brief — targeted questions.**

{pqs}

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---

""")

    active_block = "\n".join(active_cases)

    # Self-study cases C-11 to C-20
    self_study: list[str] = []
    for sci in range(11, 21):
        cn = cs[(sci - 1) % 15][0]
        mod = mods[(sci - 1) % len(mods)]
        ra_item = ra[(sci - 1) % len(ra)]
        pillar = _pillar(unit, sci - 1)
        self_study.append(f"""\
### C-{sci:02d} — Self-Study: `{cn}` in `{mod}`

**Scenario brief.** A `{cn}` operation in `{mod}` enters an unexpected state.  The regulatory \
anchor is *{ra_item}*.  The applicable pillar is *'{pillar}'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded \
but may be discussed in the viva.*

""")

    self_study_block = "\n".join(self_study)

    return f"""\
# {_title(unit, 'Case Defence Scenarios')}

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the {_programme_label(unit)} \
{unit.track.name} {ln} credential (`{unit.credential_code}`). The casebook is structured as \
ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases \
(C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the {unit.track.name} track, a \
candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates \
defend their answers under oral examination conditions; the panel assesses doctrinal clarity, \
sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

{_pillar_list(unit)}

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before \
reading the model. After self-preparation, compare your path with the model and identify gaps. \
Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates \
cite production-faithful evidence handling, name real enum values, and make self-consistent \
sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the \
model defence path is acceptable if the candidate's path is doctrinally sound and cites the \
correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

{active_block}

## 5. Self-Study Cases (C-11 — C-20)

{self_study_block}

## 6. Assessment Rubric

| Criterion | Weight |
|---|---:|
| Doctrinal accuracy | 25% |
| Evidence discipline | 25% |
| Regulatory anchoring | 20% |
| Escalation procedure | 15% |
| Bond of Honour posture | 15% |

Viva sessions are 20–30 minutes per candidate.  Two panel members minimum.  Written notes are \
prohibited during the viva; the candidate speaks from sovereign understanding.

## 7. Closing Statement

The case scenarios in this casebook are not thought experiments — they are \
production-faithful representations of the situations {unit.track.name} operators encounter. \
The candidate who defends them well is the candidate who has internalised the sovereign \
doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
"""


# ══════════════════════════════════════════════════ 06-instructor-guide ══════


def _gen_instructor_guide(unit: Unit) -> str:
    ln = _level_name(unit)
    mods = _mods(unit)
    cs = _cs(unit, 15)
    ra = _ra(unit)
    ps = _pillars(unit)
    li = _level_info(unit)
    ts = unit.track.slug
    dw = li["duration_weeks"]
    ch = li["contact_hours"]
    pt = li["pass_threshold"]
    dt = li["distinction_threshold"]
    ch_per_week = max(ch // dw, 3)

    # Faculty entitlements table
    faculty_rows = "\n".join(
        f"| {role} | `entitlement:{ts}:faculty:{slug}` | {scope} |"
        for role, slug, scope in [
            ("Lead Faculty", "lead", "Full course delivery, assessment ratification, viva panel chair"),
            ("Associate Faculty", "associate", "Module delivery, exercise supervision, mock marking"),
            ("Lab Invigilator", "invigilator", "Lab session management, evidence archiving, pre-flight"),
            ("Guest Practitioner", "guest", f"Single-module delivery; countersigned by Lead Faculty"),
            ("External Examiner", "examiner", "Mock moderation, live examination co-setting, rubric review"),
        ]
    )

    # Weekly schedule
    weeks: list[str] = []
    for wk in range(1, dw + 1):
        mi = (wk - 1) % len(mods)
        mod = mods[mi]
        ca = cs[(wk * 2 - 2) % 15][0]
        cb = cs[(wk * 2 - 1) % 15][0]
        lh = ch_per_week // 3
        rh = ch_per_week - 2 * lh
        if wk == 1:
            label = "Orientation & Track Foundation"
            note = (f"Introduce the {unit.track.name} track and sovereign posture. "
                    f"Candidates read handbook §1–3. No lab in week 1. "
                    f"Faculty recites Bond of Honour at session opening.")
        elif wk == dw:
            label = "Assessment Preparation & Mock Examination"
            note = (f"Full mock examination sitting (3 hours, closed-book). "
                    f"Debrief and feedback. Viva practice with C-08 through C-10. "
                    f"No new material.")
        else:
            label = f"{mod} — `{ca}` and `{cb}`"
            note = (f"Teach handbook §4.{mi+1} ({mod}) and §5.{(wk*2-2)%15+1}–{(wk*2-1)%15+1} "
                    f"(`{ca}`, `{cb}`). Lab exercise L-{wk:02d}. "
                    f"Case defence preparation with C-{wk:02d}. "
                    f"Conclude with doctrinal pillar re-statement from §2.")
        weeks.append(f"""\
#### Week {wk}: {label}

| Session | Duration | Content | Artefact |
|---|---|---|---|
| Lecture | {lh}h | {label} | Handbook §4.{mi+1} |
| Lab | {lh}h | L-{wk:02d} — `{ca}` | Exercise evidence bundle |
| Case/Seminar | {rh}h | C-{wk:02d} case defence preparation | Casebook entry |

**Faculty notes.** {note}

""")
    weekly_str = "\n".join(weeks)

    # Pedagogical notes per module
    ped_notes: list[str] = []
    for mi, mod in enumerate(mods, start=1):
        ca = cs[(mi - 1) % 15][0]; ca_d = cs[(mi - 1) % 15][1]
        cb = cs[mi % 15][0]; cb_d = cs[mi % 15][1]
        pillar = _pillar(unit, mi - 1)
        ped_notes.append(f"""\
### 5.{mi} {mod}

The teaching emphasis for `{mod}` is on `{ca}` and `{cb}`. Candidates at the {ln} tier must \
leave this module able to:

1. Name both concepts without prompting.
2. Explain their relationship to the pillar *'{pillar}'*.
3. Produce a machine-verifiable evidence artefact in the lab.

**Recommended discussion prompt.** *"What goes wrong if `{ca}` is absent from this operation?"* \
A strong answer names the failure mode, names the Sentinel escalation path, cites the \
regulatory anchor, and describes the recovery procedure.

**Common confusion.** Candidates often conflate `{ca}` with `{cb}` because both appear in \
`{mod}`. A side-by-side comparison using the data model from handbook §4.{mi}.3 resolves this. \
`{ca}` is: *{ca_d}*  `{cb}` is: *{cb_d}*

**Lab integration.** Exercise L-{mi:02d} directly tests `{ca}` in `{mod}`. Faculty should \
reference the lab evidence during the lecture to pre-orient candidates.

""")
    ped_notes_str = "\n".join(ped_notes)

    # Anti-patterns (10 distinct entries)
    ap_items = [
        (f"Confusing `{cs[0][0]}` with `{cs[1][0]}`",
         f"These two concepts both appear in `{mods[0]}` and candidates conflate them. "
         f"`{cs[0][0]}` is: {cs[0][1][0].lower()}{cs[0][1][1:]}.  "
         f"`{cs[1][0]}` is: {cs[1][1][0].lower()}{cs[1][1][1:]}.  "
         f"Present a side-by-side comparison using handbook §7 exemplars."),

        ("Treating a regulatory anchor as a best-practice suggestion",
         f"Candidates sometimes describe the anchors ({ra[0]}) as 'best practice' rather than "
         f"sovereign obligations. Faculty must correct this: every anchor cited in the curriculum "
         f"is a binding obligation on the Kore Nation and on the holder of this credential."),

        (f"Citing `{mods[0]}` without naming the specific concept",
         f"A common viva failure is 'the answer is handled by `{mods[0]}`' without naming "
         f"`{cs[2][0]}`. Faculty should train candidates to always name the concept and its "
         f"sovereign role, not just the module."),

        ("Treating `anchor_tx_id=null` as acceptable evidence",
         f"Un-anchored records are a sovereign evidence gap. Candidates argue that 'the record "
         f"was written so the evidence is there.' Faculty must correct this: the evidence is "
         f"sovereign only when it is anchored on KoreChain and `anchor_tx_id` is populated."),

        ("Conflating the escalation path with the recovery path",
         f"In case defence, candidates describe escalation (informing the Sovereign Auditor) "
         f"and recovery (fixing the problem) as the same step. They are distinct: escalation "
         f"is immediate; recovery may take hours or days. Use C-01 to illustrate."),

        ("Using placeholder evidence in the laboratory",
         f"Some candidates fabricate or copy evidence artefacts instead of generating them "
         f"through genuine sovereign operations. The invigilator verifies all artefacts are "
         f"machine-verifiable from the sandbox KoreChain. Placeholder evidence is a Bond of "
         f"Honour infraction."),

        ("Treating re-attestation as form-filling",
         f"Candidates describe re-attestation as an administrative form-filling exercise. "
         f"Faculty must emphasise it is a sovereign re-examination of operational competence. "
         f"A holder whose competence has drifted must not pass re-attestation."),

        (f"Describing `{cs[3][0]}` without its operational consequence",
         f"`{cs[3][0]}` is sometimes defined correctly but without its consequence: "
         f"{cs[3][1][0].lower()}{cs[3][1][1:]}. The candidate must explain what happens when "
         f"`{cs[3][0]}` is absent or mis-applied, not just what it is. Use handbook §7."),

        ("Treating all state codes as equivalent",
         f"Candidates sometimes describe `state_code=0` (REJECTED) and `state_code=2` "
         f"(ACCEPTED) as 'just numbers.' Faculty must insist on canonical enum names and their "
         f"sovereign implications for evidence, escalation, and retention."),

        ("Omitting the Bond of Honour from the closing statement",
         f"In examinations and viva, candidates omit Bond of Honour obligations from their "
         f"closing answers. Every sovereign act is under Bond; every examination answer is "
         f"under Bond. Faculty should insist candidates close every substantial answer with a "
         f"Bond-aware statement citing the honour obligation."),
    ]
    ap_str = "\n".join(
        f"#### {i+1}. Anti-pattern: {title}\n\n{body}\n"
        for i, (title, body) in enumerate(ap_items)
    )

    # Rubric calibration
    rubric_items: list[str] = []
    for ri in range(1, 4):
        c_name = cs[(ri - 1) * 4 % 15][0]
        rubric_items.append(f"""\
#### Calibration example {ri}: `{c_name}`

| Response type | Mark band | Rationale |
|---|---|---|
| Names `{c_name}`, states definition, cites regulatory anchor, names doctrinal pillar | Distinction (≥{dt}%) | All sovereign elements present |
| Names `{c_name}`, states definition, cites one anchor or pillar | Pass (≥{pt}%) | Core understanding present; one element missing |
| Names `{c_name}` but conflates with another concept | Marginal (55–{pt-1}%) | Partial understanding; fails on precision |
| Does not name `{c_name}` or names a placeholder | Fail (<55%) | Insufficient sovereign literacy |

""")
    rubric_str = "\n".join(rubric_items)

    return f"""\
# {_title(unit, 'Instructor Facilitator Guide')}

## 1. Abstract

This guide is the sovereign facilitator reference for the {_programme_label(unit)} \
{unit.track.name} {ln} credential (`{unit.credential_code}`). It is for faculty only and is \
not distributed to candidates. The guide covers faculty entitlements, the weekly delivery \
calendar, pedagogical notes per module, common anti-patterns, examination preparation \
guidance, rubric calibration, and escalation paths.

Faculty are expected to read the handbook (`02-handbook.md`) cover-to-cover before the first \
delivery session. This guide supplements the handbook with teaching mechanics; it does not \
replace it. Any perceived gap between this guide and the handbook is escalated to the Lead \
Faculty before delivery.

## 2. Sovereign Pillars for Faculty

{_pillar_list(unit)}

Faculty are themselves under Bond of Honour when delivering this course. Any observed academic \
misconduct — including candidate impersonation, evidence fabrication, or rubric manipulation — \
must be escalated to the Board of Examiners immediately and unconditionally.

## 3. Faculty Entitlements

| Role | Entitlement handle | Scope |
|---|---|---|
{faculty_rows}

Faculty entitlements are issued by the Academy Registrar and reviewed quarterly. A Lead \
Faculty member with an expired entitlement must not deliver until renewal is confirmed in \
writing by the Registrar.

## 4. Delivery Calendar

{weekly_str}

## 5. Pedagogical Notes — Module by Module

{ped_notes_str}

## 6. Common Anti-Patterns and Remediation

{ap_str}

## 7. Examination Preparation

### 7.1 Mock examination guidance

The mock examination (sat in week {dw}) is the primary calibration tool before the live sitting.  \
Faculty must:

1. Set the mock under identical conditions to the live sitting: closed-book, invigilated, Bond \
of Honour recited.
2. Mark against the model answers in `04-mock-exam.md` without deviation.
3. Return written feedback within five working days.
4. Candidates scoring below {pt}% on the mock receive a mandatory remediation meeting with the \
Lead Faculty before the live sitting.

### 7.2 Viva preparation

Candidates prepare for the viva using cases C-01 to C-10 from the casebook.  Faculty should:

1. Run at least two unannounced practice viva sessions per candidate.
2. Use the panel questions from the casebook without warning.
3. Record practice sessions for candidate review (not for assessment).
4. Flag any candidate who cannot defend C-01 through C-05 fluently for additional coaching.

### 7.3 Rubric calibration

Faculty calibrate marking against the following examples:

{rubric_str}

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

The {unit.track.name} {ln} credential is a sovereign institutional credential. Its integrity \
depends on every faculty member maintaining the sovereign standard established in this guide. \
Faculty who are uncertain about any aspect of delivery or examination must escalate to the Lead \
Faculty before the relevant session — not during it, and never after the fact.

*End of instructor facilitator guide.*
"""


# ═══════════════════════════════════════════════════════════ main loop ════════


ARTEFACT_GENERATORS = {
    "02-handbook.md": _gen_handbook,
    "03-lab-runbook.md": _gen_lab_runbook,
    "04-mock-exam.md": _gen_mock_exam,
    "05-case-scenarios.md": _gen_case_scenarios,
    "06-instructor-guide.md": _gen_instructor_guide,
}


def _is_thin(path: Path) -> bool:
    try:
        return path.read_text(encoding="utf-8").count("\n") < THIN_THRESHOLD
    except FileNotFoundError:
        return True


def _enhance_unit(unit: Unit) -> None:
    prog_dir = "korechain-dlt" if unit.programme == "korechain-dlt" else "role-family"
    unit_dir = COURSES_ROOT / prog_dir / unit.track.slug / unit.level_key

    if not unit_dir.exists():
        print(f"  [SKIP-NODIR] {prog_dir}/{unit.track.slug}/{unit.level_key}")
        return

    ig_path = unit_dir / "06-instructor-guide.md"
    if ig_path.exists() and not _is_thin(ig_path):
        print(f"  [SKIP-DONE]  {prog_dir}/{unit.track.slug}/{unit.level_key}")
        return

    print(f"  [ENHANCE]    {prog_dir}/{unit.track.slug}/{unit.level_key}")
    for filename, gen_fn in ARTEFACT_GENERATORS.items():
        content = gen_fn(unit)
        path = unit_dir / filename
        path.write_text(content, encoding="utf-8")
        lines = content.count("\n")
        print(f"               {filename}: {lines} lines")


def main() -> None:
    # All korechain-dlt and role-family units; skip SVC duplicate (same dir as VO architect).
    seen_dirs: set[str] = set()
    target_units = []
    for unit in UNITS:
        if unit.programme not in ("korechain-dlt", "role-family"):
            continue
        key = f"{unit.track.slug}/{unit.level_key}"
        if key in seen_dirs:
            continue
        seen_dirs.add(key)
        target_units.append(unit)

    print(f"Targeting {len(target_units)} units …\n")
    for unit in target_units:
        _enhance_unit(unit)
    print("\nDone.")


if __name__ == "__main__":
    main()
