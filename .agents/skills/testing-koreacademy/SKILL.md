---
name: testing-koreacademy
description: Test the KoreAcademy online academy & certification platform — curriculum integrity, generator idempotency, catalogue build, portal module import smoke, unit tests, prospectus render, materials automation, lint, AI-tutor offline fallback, and LICK anchoring determinism.
---

# Testing KoreAcademy

## When to use this skill

Use this skill when verifying changes to the **KoreAcademy** online academy &
certification platform — the service tree under `services/koreacademy/`, the
canonical curriculum under `docs/whitepapers/build/courses/`, the academy
materials automation in `Scripts/`, or the `koreacademy-ci.yml` workflow. It
covers curriculum integrity, catalogue/portal build, module health, the AI
tutor's offline fallback, and deterministic LICK anchoring — the same surfaces
exercised by GitHub Actions CI plus a few that CI does not run.

## Overview

KoreAcademy publishes a sovereign certification curriculum (Kore Academy,
KoreChain-DLT, and Role-Family orientations) and serves it through a
zero-env, in-memory-capable FastAPI portal. The canonical matrix is **65 units
× 6 artefacts = 390 artefacts**. The portal reads a frozen JSON catalogue
(`services/koreacademy/data/curriculum_catalogue.json`) and never imports the
build-time curriculum module at runtime.

## Key paths

- Canonical curriculum: `docs/whitepapers/build/courses/curriculum.py`
- Generator (idempotent): `docs/whitepapers/build/courses/generate_remaining_materials.py`
- Catalogue freezer: `services/koreacademy/build_catalogue.py`
- Frozen catalogue (runtime input): `services/koreacademy/data/curriculum_catalogue.json`
- Portal modules: `services/koreacademy/{tutor,store,metrics,anchor,eventbus,catalogue_full}.py`
- Integration adapters: `services/koreacademy/integrations/{passport,onekore,korehq,quest,symbolic,aiml}.py`
- Prospectus renderer (PDF): `docs/whitepapers/build/prospectus.py`
- Materials orchestrator: `Scripts/build_academy_materials.py`
- CI workflow: `.github/workflows/koreacademy-ci.yml`
- Deploy manifest (no GHA deploy): `services/koreacademy/k8s.yaml`

## Prerequisites

- Python 3.11 (matches CI `setup-python`)
- Run all commands from the **repository root** (`c:\Code\KoreNetFinal\KoreNet`)
- Install portal deps once: `pip install -r services/koreacademy/requirements.txt`
- For unit tests: `pip install pytest`
- For lint: `pip install black isort`
- The PDF prospectus stage additionally needs `playwright` + Chromium and `pypdf`
  (frequently absent on a fresh checkout — use `--skip-pdf`)

## Test cases

### 1. Curriculum integrity (65 units / 390 artefacts)

```bash
python docs/whitepapers/build/courses/curriculum.py
```

Expect the self-check roster to report:
- `Total units: 65` (Kore Academy 35 + KoreChain-DLT 26 + Role Family 4)
- `Total artefacts per unit: 6`
- `Grand total PDFs: 390`

### 2. Generator idempotency (writes 0 files when complete)

```bash
python docs/whitepapers/build/courses/generate_remaining_materials.py
```

Expect the final line to read `wrote 0 artefact files across <N> units`. Any
non-zero count means the on-disk catalogue is incomplete and CI's
`curriculum-check` job will fail. Also confirm the generator left no
uncommitted changes:

```bash
git status --porcelain docs/whitepapers/courses
```

Expect **empty** output (clean tree).

### 3. Catalogue build (65 units in frozen JSON)

```bash
python services/koreacademy/build_catalogue.py
```

Expect `Wrote 65 units to services/koreacademy/data/curriculum_catalogue.json`.
Then verify the frozen catalogue:

```bash
python -c "import json; d=json.load(open('services/koreacademy/data/curriculum_catalogue.json', encoding='utf-8')); print(d['meta']['total_units'], len(d['units']))"
```

Expect `65 65`. The catalogue must stay in lock-step with `curriculum.py`;
rebuild after any curriculum change.

### 4. Portal module import smoke (status/health callables)

Mirror the CI `import-smoke` job: insert `services/koreacademy` on `sys.path`,
import each module, and call its readiness probe. Core modules (`store`,
`metrics`, `anchor`) must import; the rest report-only.

```bash
python - <<'PY'
import sys
sys.path.insert(0, "services/koreacademy")

import tutor, store, metrics, anchor, eventbus, catalogue_full
from integrations import passport, onekore, korehq, quest, symbolic, aiml

# Module-level readiness probes (each returns a dict)
print("tutor      ", tutor.tutor_status())
print("eventbus   ", eventbus.eventbus_status())
print("anchor     ", anchor.anchor_status())
print("catalogue  ", catalogue_full.stats())
print("passport   ", passport.passport_status())
print("onekore    ", onekore.onekore_status())
print("korehq     ", korehq.korehq_status())
print("quest      ", quest.quest_status())
print("symbolic   ", symbolic.symbolic_status())
print("aiml       ", aiml.aiml_status())

# store / metrics expose instance .health(); construct and probe
print("store ok   ", callable(getattr(store, "health", None)) or "instance.health()")
PY
```

Notes on actual callables (do not assume a uniform name):
- `tutor.tutor_status()`, `eventbus.eventbus_status()`, `anchor.anchor_status()`
- `integrations.*` expose `<name>_status()` (`passport_status`, `onekore_status`,
  `korehq_status`, `quest_status`, `symbolic_status`, `aiml_status`)
- `catalogue_full` exposes `stats()`/`load()` (no `*_status()`); expect
  `stats()["total_units"] == 65`
- `store` / `metrics` expose a `.health()` method on their store/metrics
  classes rather than a module-level function — instantiate the class (or use
  the module's accessor) before calling `.health()`

> Windows PowerShell: the `python - <<'PY'` heredoc is a bash construct. On
> PowerShell, save the snippet to a temp `.py` and run it, or run the import
> smoke in a bash shell / WSL. The logic is identical.

### 5. Unit tests

```bash
python -m pytest tests/test_koreacademy_modules.py -q
```

Expect all tests to pass. The CI `tests` job guards this with
`if [ -f tests/test_koreacademy_modules.py ]`, so if the file is not yet
present the job prints `... not present yet; skipping` and passes. If you get a
"file or directory not found" locally, treat the module import smoke (test 4)
as the active substitute and note the test file is absent.

### 6. Online prospectus render

The committed renderer is the branded PDF prospectus, driven directly off
`curriculum.py`:

```bash
python docs/whitepapers/build/prospectus.py
```

Expect output at `docs/whitepapers/prospectus/korenation-prospectus.pdf`
(requires `playwright` + Chromium and `pypdf`). The card matrix must total
**65 units** (35 + 26 + 4). If a dedicated online HTML variant
(`docs/whitepapers/build/courses/online_prospectus.py` ?
`docs/whitepapers/prospectus/online/index.html`) has been added, run it the
same way and verify the rendered `index.html` lists 65 units; if that file is
absent, report it as not-present rather than fabricating output.

### 7. Materials automation (PDF-skipped, CI-friendly)

```bash
python Scripts/build_academy_materials.py --skip-pdf
```

This orchestrator chains stage 1 (`generate_remaining_materials.py`) and stage 2
(`build_catalogue.py`), skips the Playwright PDF stage, prints a structured JSON
summary, and exits `0`. Expect the JSON summary to show the generator wrote 0
new artefact files and the catalogue froze 65 units. Use `--require-pdf` only
when Playwright/Chromium are installed and you intend the PDF stage to be a hard
gate.

### 8. Lint (black + isort, profile black)

```bash
black --check services/koreacademy
isort --check-only --profile black services/koreacademy
```

Mirrors the CI `lint` job. Note CI runs both with `continue-on-error: true`, so
lint findings are advisory and do not block CI — but fix any new findings you
introduce. To auto-format before committing:

```bash
black services/koreacademy
isort --profile black services/koreacademy
```

### 9. AI tutor offline-fallback verification

The tutor degrades to a deterministic offline retriever whenever no LLM is
configured, the optional `requests` library is missing, or a remote call
fails/times out. Verify the fallback without any Azure/OpenAI config:

```bash
python - <<'PY'
import os, sys
sys.path.insert(0, "services/koreacademy")
# Ensure no LLM config is present so the offline path is exercised
for k in list(os.environ):
    if k.startswith(("AZURE_OPENAI", "OPENAI")):
        os.environ.pop(k, None)
import tutor
st = tutor.tutor_status()
print("status:", st)
assert st.get("mode") == "offline", f"expected offline mode, got {st}"
print("PASS: tutor reports offline mode with no LLM configured")
PY
```

Expect `mode == "offline"` and `model == "koreacademy-offline-retriever"` on
answers. Determinism check: asking the **same question against the same course**
twice must return byte-identical offline answer text (the offline retriever is
keyword-deterministic, citing at most the configured number of lessons). Any
divergence is a regression.

### 10. LICK anchoring determinism

`anchor.py` signs an HMAC-SHA256 LICK envelope over a **stable core that
deliberately excludes timestamps**, so the same credential inputs must yield the
same `anchor_id` and the same `lick`. With no LICK key env set it uses a
non-secret dev key (`anchor_status()["keyed"] == False`).

```bash
python - <<'PY'
import sys
sys.path.insert(0, "services/koreacademy")
import anchor
print("anchor_status:", anchor.anchor_status())
# Determinism: identical inputs -> identical signed core (anchor_id + lick).
# Use the module's documented sign/canonical helpers over a fixed record.
core = {"email": "a@b.io", "course_id": "KN-A-CP", "title": "t", "score": 90, "issued": "2026-01-01"}
sig1 = anchor._sign(anchor._canonical(core))
sig2 = anchor._sign(anchor._canonical(core))
assert sig1 == sig2, "LICK signature is non-deterministic for identical inputs"
print("PASS: LICK signature deterministic ->", sig1[:16], "...")
PY
```

Pass criteria:
- `anchor_status()` returns `{keyed, chain_configured, anchors}`
- Re-signing identical core inputs is byte-identical (timestamps excluded)
- `keyed=False` and `chain_configured=False` are expected with no env wiring
  (`KORENET_LICK_HMAC_KEY` / `UNIVERSAL_LICK_HMAC_KEY` / `KORENET_SIGNING_KEY`
  and `KORECHAIN_URL` unset) — this is dev posture, not a failure

## Deploy posture

- **CI only** via GitHub Actions: `.github/workflows/koreacademy-ci.yml`
  (jobs: `lint`, `import-smoke`, `curriculum-check`, `tests`). It triggers on
  changes to `services/koreacademy/**`, `docs/whitepapers/build/courses/**`,
  `tests/**`, and the workflow file itself.
- **Deploy is intentionally disabled.** Per `AGENTS.md`, GitHub Actions deploy
  workflows are archived under `.github/workflows/_archived-deploy/`; do not add
  a deploy job to the KoreAcademy CI workflow.
- The service is intended to run at **`academy.korenet.cloud`** via
  `services/koreacademy/k8s.yaml` (Kubernetes manifest). Verify manifest
  metadata read-only (image, ingress host, service/port). Do not read secret
  values, run `kubectl exec`, or trigger live deploys from this skill.

## Pass criteria checklist

1. `curriculum.py` self-check reports 65 units / 6 artefacts each / 390 total
2. `generate_remaining_materials.py` prints `wrote 0 artefact files ...`
3. `git status --porcelain docs/whitepapers/courses` is empty after the generator
4. `build_catalogue.py` writes 65 units; `curriculum_catalogue.json` has
   `meta.total_units == 65` and `len(units) == 65`
5. All listed portal/integration modules import; core (`store`, `metrics`,
   `anchor`) import cleanly and each module's status/health probe returns a dict;
   `catalogue_full.stats()["total_units"] == 65`
6. `pytest tests/test_koreacademy_modules.py -q` passes (or is CI-guarded absent)
7. Prospectus renders the 65-unit matrix (PDF present, or online HTML lists 65
   units when that variant exists)
8. `build_academy_materials.py --skip-pdf` exits 0 with a JSON summary (0 new
   artefacts, 65 units frozen)
9. `black --check` / `isort --check-only --profile black` on
   `services/koreacademy` report no new findings (advisory in CI)
10. Tutor reports `mode == "offline"` with no LLM configured and returns
    identical text for identical question+course (deterministic offline fallback)
11. LICK anchoring is deterministic: identical core inputs produce identical
    `anchor_id` + `lick`; `anchor_status()` returns the expected dev posture

## Common pitfalls

- **Run from repo root.** `build_catalogue.py`, the generator, and the prospectus
  resolve paths relative to the repo; running from a subdirectory misplaces
  `sys.path` inserts and output.
- **Catalogue drift.** The portal reads the frozen JSON, not `curriculum.py`.
  After any curriculum edit, re-run `build_catalogue.py` or the catalogue count
  (65) and the runtime will diverge.
- **PDF deps.** Playwright/Chromium and `pypdf` are usually absent on a fresh
  checkout/CI; use `--skip-pdf` for the orchestrator and expect the standalone
  prospectus PDF command to fail without them — that is environmental, not a
  curriculum defect.
- **PowerShell heredocs.** `python - <<'PY' ... PY` is bash-only. On Windows
  PowerShell, save snippets to a temp `.py` file or use a bash/WSL shell.
- **Don't fabricate missing artefacts.** If `tests/test_koreacademy_modules.py`
  or an online HTML prospectus is not present, report it as absent and fall back
  to the import smoke / committed PDF prospectus rather than inventing output.
- **No deploy from this skill.** KoreAcademy CI is test/lint only; deploy is
  archived per `AGENTS.md`.
