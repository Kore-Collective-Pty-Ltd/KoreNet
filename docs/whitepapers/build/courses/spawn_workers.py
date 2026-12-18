"""
Generate a prompt per worker for the 50-parallel child-session fan-out.

For each worker in `partition.partition(50)`, this module produces a prompt
text suitable for devin_session_create. Writes prompts to ./_worker_prompts/<worker_id>.txt
and also emits a JSON index at ./_worker_prompts/index.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "_worker_prompts"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE.parent))

from courses.curriculum import ARTEFACTS, LEVELS, UNITS  # type: ignore  # noqa: E402
from courses.partition import partition  # type: ignore  # noqa: E402

BY_SLUG = {u.slug: u for u in UNITS}

BASE_BRANCH = "devin/1776688083-certification-courses-full-material"


def _unit_brief(unit) -> str:
    t = unit.track
    lvl_key = unit.level_key
    lvl = (
        LEVELS.get(lvl_key, {})
        if lvl_key != "orientation"
        else {
            "name": "Orientation",
            "duration_weeks": 2,
            "contact_hours": 30,
            "self_study_hours": 60,
            "prerequisites": ["KoreID enrolment (CitizenOnly or higher)"],
            "bloom_ceiling": "Understand",
            "written_weight": 55,
            "lab_weight": 30,
            "viva_weight": 15,
            "pass_threshold": 60,
            "distinction_threshold": 80,
        }
    )
    prereqs = "\n".join(f"      - {p}" for p in lvl.get("prerequisites", []))
    pillars = "\n".join(f"      - {p}" for p in t.doctrinal_pillars)
    anchors = "\n".join(f"      - {a}" for a in t.regulatory_anchors)
    concepts = "\n".join(f"      - **{c[0]}** — {c[1]}" for c in t.concepts)
    modules = ", ".join(t.anchor_modules)
    return f"""
---
### Unit: `{unit.slug}` ({unit.credential_code}) — {t.name} — {lvl.get('name','Orientation')}

- Programme: `{unit.programme}`
- Track slug: `{t.slug}` (code `{t.code}`)
- Level key: `{lvl_key}`
- Reference: `{unit.reference}`
- Title: `{unit.title}`
- Contact hours: {lvl.get('contact_hours','n/a')}; self-study hours: {lvl.get('self_study_hours','n/a')}; duration weeks: {lvl.get('duration_weeks','n/a')}
- Bloom ceiling: {lvl.get('bloom_ceiling','Understand / Apply')}
- Written/Lab/Viva weighting: {lvl.get('written_weight','?')}% / {lvl.get('lab_weight','?')}% / {lvl.get('viva_weight','?')}%
- Pass: {lvl.get('pass_threshold','?')}% · Distinction: {lvl.get('distinction_threshold','?')}%
- Anchor modules: {modules}
- Track tagline: _{t.tagline}_
- Prerequisites:
{prereqs}
- Doctrinal pillars the track enforces:
{pillars}
- Regulatory & standards anchors authors must weave in:
{anchors}
- Canonical concept catalogue (minimum to cover in handbook §7; use freely across all artefacts):
{concepts}
""".rstrip()


HEADER = """\
You are a sovereign-institutional course-material author for the Kore Nation
certification programme. Your assignment is to author the full course-material
pack (six artefacts per unit) for the units listed below and push the
resulting markdown to a worker sub-branch so the parent session can collect
and render PDFs.

## 1. Environment

- Repository: `Kore-Collective-Pty-Ltd/KoreNet` (already cloned on your VM).
- Parent branch (base for your worker branch):
  `{base_branch}`
- Your worker ID: `{worker_id}`
- Your worker branch (create and push to this exact name):
  `devin/courses-{worker_id}`

Start by running:
```
cd /home/ubuntu/repos/KoreNet
git fetch origin
git checkout {base_branch}
git pull origin {base_branch}
git checkout -b devin/courses-{worker_id}
```

Read the authoring brief **first** — it is the hard contract for what you
must author:
```
docs/whitepapers/build/courses/AUTHORING_BRIEF.md
```

Also read (for anchoring and doctrine — do NOT copy-paste from these, but your
content must be consistent with them):
- `docs/whitepapers/koreacademy.md`
- `docs/whitepapers/korechain-certification.md`
- `docs/whitepapers/korenet-certification-roles.md`
- The relevant module whitepaper(s) for each anchor module (e.g.
  `docs/whitepapers/korevault.md`, `docs/whitepapers/sentinel.md`,
  `docs/whitepapers/korenet-api.md`, `docs/whitepapers/korechain.md`).

## 2. Quality bar (hard — no exceptions)

- Sovereign institutional regulatory grade. No placeholder text of any kind.
- No "TBD", no lorem ipsum, no "for illustrative purposes only" hand-waves.
- No generic HR/PM course content.
- Everything anchored to a real KoreNet subsystem, enum, endpoint, crypto
  primitive, or sovereign operating doctrine. Concrete named components; real
  regulatory standards; real message shapes.
- Honour the canonical facts in AUTHORING_BRIEF.md §5. In particular:
  - APO pipeline is `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` (4 states).
  - Sentinel has two real enums — `TransactionState` (0..12, `CREATED..FROZEN`)
    and `SentinelState` (tier escalation). No fabricated `LEGAL_HOLD` member.
  - Use "authored from the production codebase and sovereign operating doctrine"
    framing; do NOT say "verbatim from codebase".
- Honour the depth floors in AUTHORING_BRIEF.md §7. In particular, handbooks
  must be at least 2000 authored lines. If you fall short, expand — add more
  named components, more real fields, more worked exemplars.

## 3. Files you must author

For each unit below, author exactly these six markdown files:

```
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/01-syllabus.md
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/02-handbook.md
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/03-lab-runbook.md
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/04-mock-exam.md
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/05-case-scenarios.md
docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/06-instructor-guide.md
```

The programme / track-slug / level-key values are listed in the unit block(s)
below. The exact structure of each artefact is specified in AUTHORING_BRIEF.md
§4.1–§4.6 — follow it section-for-section. Each file starts with a single
`#` H1 title, followed by `## 1. Abstract`, then the rest of the numbered
sections.

**Do NOT** run the PDF build — the parent session renders PDFs once all
worker branches have merged. Your deliverable is markdown only.

## 4. Your assigned units

{units_block}

## 5. Commit + push protocol

1. Author all 6 files per unit assigned above.
2. `git add docs/whitepapers/courses/` then commit with message:
   `docs(courses): author {worker_id} — <comma-separated unit slugs>`
   (substitute a comma-separated list of the unit slugs you authored).
3. `git push -u origin devin/courses-{worker_id}`
4. Report the branch name in your final message to the operator via
   `message_user`, so the parent session can collect.

## 6. Disallowed actions

- Do NOT merge to main or to the parent base branch.
- Do NOT open a PR — the parent session opens the unified PR.
- Do NOT touch files outside `docs/whitepapers/courses/`.
- Do NOT render PDFs.
- Do NOT modify curriculum.py, build_courses.py, partition.py, or the brief.
- Do NOT use emojis in your authored markdown.
- Do NOT include secrets, tokens, PANs, or PII (even fictional).

## 7. Completion criteria

- All 6 markdown files per assigned unit exist and meet the depth floors in
  AUTHORING_BRIEF.md §7.
- `git push` of `devin/courses-{worker_id}` succeeds.
- You have called `message_user` once at the end reporting the branch name
  and the unit slugs authored.

Begin now.
"""


def build_prompts() -> dict[str, str]:
    mapping = partition(50)
    prompts: dict[str, str] = {}
    for worker_id, unit_slugs in mapping.items():
        units_block = "\n".join(_unit_brief(BY_SLUG[s]) for s in unit_slugs)
        prompt = HEADER.format(
            base_branch=BASE_BRANCH,
            worker_id=worker_id,
            units_block=units_block,
        )
        prompts[worker_id] = prompt
    return prompts


if __name__ == "__main__":
    prompts = build_prompts()
    index: dict[str, dict] = {}
    for wid, text in prompts.items():
        path = OUT / f"{wid}.txt"
        path.write_text(text, encoding="utf-8")
        index[wid] = {"path": str(path), "lines": text.count("\n") + 1}
    (OUT / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"Wrote {len(prompts)} worker prompts to {OUT}")
