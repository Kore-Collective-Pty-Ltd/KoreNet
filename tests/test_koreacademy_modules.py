"""Resilient smoke + contract tests for the KoreAcademy online build.

The modules under test live in ``services/koreacademy`` and are authored in
parallel with these tests, so this file is written defensively:

* ``services/koreacademy`` (and the vendored curriculum build dir) are inserted
  on ``sys.path`` at import time.
* Every optional module is loaded with :func:`pytest.importorskip`, so a module
  that does not yet exist results in a *skip*, never an import-time collection
  error.
* Public symbols are accessed with :func:`getattr` and tests skip cleanly when a
  function has not landed yet, while still asserting the documented contract
  (with helpful messages) once it has.

No servers are started and no network / environment configuration is required.
"""

from __future__ import annotations

import os
import sys

import pytest

# --------------------------------------------------------------------------- #
# Path wiring (import time)                                                     #
# --------------------------------------------------------------------------- #
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SERVICE_DIR = os.path.join(_REPO_ROOT, "services", "koreacademy")
_CURRICULUM_DIR = os.path.join(_REPO_ROOT, "docs", "whitepapers", "build", "courses")
_COURSES_ROOT = os.path.join(_REPO_ROOT, "docs", "whitepapers", "courses")

for _path in (_SERVICE_DIR, _CURRICULUM_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)


# Canonical artefact stems and the expected per-unit / total counts.
_ARTEFACT_STEMS = (
    "01-syllabus",
    "02-handbook",
    "03-lab-runbook",
    "04-mock-exam",
    "05-case-scenarios",
    "06-instructor-guide",
)
_EXPECTED_UNITS = 65
_EXPECTED_ARTEFACTS = _EXPECTED_UNITS * len(_ARTEFACT_STEMS)  # 390


# --------------------------------------------------------------------------- #
# Shared helpers                                                               #
# --------------------------------------------------------------------------- #
def _sample_credential_record():
    """A stable, PII-free credential record used across deterministic tests."""
    return {
        "course_id": "ssp-101",
        "title": "Sovereign Settlement Fundamentals",
        "track_name": "Settlement",
        "credential": "KoreNet Certified - Sovereign Settlement Fundamentals",
        "credential_id": "KA-TEST-CREDENTIAL-0001",
        "score": 92,
        "issued": "2026-06-18T00:00:00+00:00",
        "lick": "deadbeefcafef00d",
        "email": "learner@example.com",
    }


def _require_callable(module, name):
    """Return a callable attribute or skip the test if it is not present."""
    fn = getattr(module, name, None)
    if not callable(fn):
        pytest.skip(f"{module.__name__}.{name} is not available yet")
    return fn


# --------------------------------------------------------------------------- #
# curriculum (filesystem artefacts)                                            #
# --------------------------------------------------------------------------- #
def _canonical_packs():
    curriculum = pytest.importorskip("curriculum")
    assert len(curriculum.UNITS) == _EXPECTED_UNITS
    packs = []
    for unit in curriculum.UNITS:
        directory = os.path.join(
            _COURSES_ROOT, unit.programme, unit.track.slug, unit.level_key
        )
        assert os.path.isdir(directory), f"missing canonical course pack: {directory}"
        packs.append((directory, [name for name in os.listdir(directory) if name.endswith(".md")]))
    assert len({directory for directory, _ in packs}) == _EXPECTED_UNITS
    return packs


def test_curriculum_artefact_files_total_count():
    """The 65 canonical units must hold exactly 390 artefacts."""
    if not os.path.isdir(_COURSES_ROOT):
        pytest.skip(f"courses tree not built yet: {_COURSES_ROOT}")

    # Supplementary capstone packs are outside the frozen canonical roster.
    md_files = [name for _, files in _canonical_packs() for name in files]

    assert len(md_files) == _EXPECTED_ARTEFACTS, (
        f"expected {_EXPECTED_ARTEFACTS} markdown artefacts under "
        f"{_COURSES_ROOT}, found {len(md_files)}"
    )


def test_curriculum_artefact_files_six_per_unit():
    """Each of the 6 canonical artefact stems must appear exactly 65 times."""
    if not os.path.isdir(_COURSES_ROOT):
        pytest.skip(f"courses tree not built yet: {_COURSES_ROOT}")

    counts = {stem: 0 for stem in _ARTEFACT_STEMS}
    for directory, files in _canonical_packs():
        assert set(files) == {f"{stem}.md" for stem in _ARTEFACT_STEMS}, directory
        for fname in files:
            if not fname.endswith(".md"):
                continue
            stem = fname[: -len(".md")]
            if stem in counts:
                counts[stem] += 1

    for stem, count in counts.items():
        assert count == _EXPECTED_UNITS, (
            f"artefact '{stem}.md' should appear {_EXPECTED_UNITS} times "
            f"(once per unit), found {count}"
        )


def test_curriculum_units_len_65():
    """curriculum.py UNITS must enumerate exactly 65 units."""
    curriculum = pytest.importorskip(
        "curriculum", reason="curriculum build module not available"
    )
    units = getattr(curriculum, "UNITS", None)
    if units is None:
        pytest.skip("curriculum.UNITS is not defined yet")
    assert len(units) == _EXPECTED_UNITS, (
        f"curriculum.UNITS should have {_EXPECTED_UNITS} units, " f"found {len(units)}"
    )


# --------------------------------------------------------------------------- #
# store.py                                                                     #
# --------------------------------------------------------------------------- #
def test_store_get_store_returns_singleton():
    store_mod = pytest.importorskip("store", reason="store module not available")
    get_store = _require_callable(store_mod, "get_store")
    store = get_store()
    assert store is not None, "get_store() returned None"
    assert get_store() is store, "get_store() should return a process singleton"


def test_store_save_credential_keeps_best_score():
    store_mod = pytest.importorskip("store", reason="store module not available")
    get_store = _require_callable(store_mod, "get_store")
    store = get_store()
    save = getattr(store, "save_credential", None)
    if not callable(save):
        pytest.skip("store.save_credential is not available yet")

    email = "best-score@example.com"
    base = _sample_credential_record()
    base["email"] = email
    course_id = base["course_id"]

    # Establish a high score, then a lower one (must not regress), then a
    # higher one (must win).
    save(email, {**base, "score": 80})
    save(email, {**base, "score": 60})
    winning = save(email, {**base, "score": 95})

    assert (
        int(winning.get("score", 0)) == 95
    ), "save_credential should return the authoritative (best-score) record"

    get_credentials = getattr(store, "get_credentials", None)
    if callable(get_credentials):
        stored = get_credentials(email).get(course_id, {})
        assert (
            int(stored.get("score", 0)) == 95
        ), "persisted credential should keep the best (highest) score"


def test_store_progress_returns_mapping():
    store_mod = pytest.importorskip("store", reason="store module not available")
    get_store = _require_callable(store_mod, "get_store")
    store = get_store()
    progress = getattr(store, "progress", None)
    if not callable(progress):
        pytest.skip("store.progress is not available yet")

    result = progress("progress-probe@example.com")
    assert isinstance(result, dict), "progress() should return a dict"


def test_store_stats_has_backend():
    store_mod = pytest.importorskip("store", reason="store module not available")
    get_store = _require_callable(store_mod, "get_store")
    stats = getattr(get_store(), "stats", None)
    if not callable(stats):
        pytest.skip("store.stats is not available yet")

    snap = stats()
    assert isinstance(snap, dict), "stats() should return a dict"
    assert "backend" in snap, "stats() dict should report a 'backend' key"


# --------------------------------------------------------------------------- #
# metrics.py                                                                   #
# --------------------------------------------------------------------------- #
def test_metrics_render_prometheus_has_namespace():
    metrics = pytest.importorskip("metrics", reason="metrics module not available")
    reset = getattr(metrics, "reset", None)
    if callable(reset):
        reset()

    record_exam = _require_callable(metrics, "record_exam")
    record_credential = _require_callable(metrics, "record_credential")
    record_exam(True, 88)
    record_credential("settlement")

    render = _require_callable(metrics, "render_prometheus")
    text = render()
    assert isinstance(text, str), "render_prometheus() should return text"
    assert (
        "koreacademy_" in text
    ), "Prometheus exposition should use the 'koreacademy_' namespace prefix"


def test_metrics_snapshot_and_reset():
    metrics = pytest.importorskip("metrics", reason="metrics module not available")
    record_exam = _require_callable(metrics, "record_exam")
    snapshot = _require_callable(metrics, "snapshot")
    reset = _require_callable(metrics, "reset")

    reset()
    record_exam(False, 41)
    snap = snapshot()
    assert isinstance(snap, dict), "snapshot() should return a dict"

    reset()
    cleared = snapshot()
    assert isinstance(cleared, dict), "snapshot() should return a dict after reset"
    assert (
        cleared.get("exam_attempts_total", 0) == 0
    ), "reset() should clear recorded exam attempts"


# --------------------------------------------------------------------------- #
# anchor.py                                                                    #
# --------------------------------------------------------------------------- #
def test_anchor_credential_is_deterministic():
    anchor = pytest.importorskip("anchor", reason="anchor module not available")
    anchor_credential = _require_callable(anchor, "anchor_credential")

    record = _sample_credential_record()
    first = anchor_credential(record)
    second = anchor_credential(record)

    assert isinstance(first, dict) and isinstance(second, dict)
    aid1 = first.get("anchor_id")
    aid2 = second.get("anchor_id")
    assert aid1, "anchor_credential() result should carry an 'anchor_id'"
    assert aid1 == aid2, (
        "anchor_credential() should produce a deterministic anchor_id for the "
        "same credential record"
    )


def test_anchor_verify_and_provenance():
    anchor = pytest.importorskip("anchor", reason="anchor module not available")
    anchor_credential = _require_callable(anchor, "anchor_credential")
    verify_anchor = _require_callable(anchor, "verify_anchor")

    result = anchor_credential(_sample_credential_record())
    anchor_id = result.get("anchor_id")
    assert anchor_id, "anchor_credential() result should carry an 'anchor_id'"

    verdict = verify_anchor(anchor_id)
    assert isinstance(verdict, dict), "verify_anchor() should return a dict"
    assert (
        verdict.get("valid") is True
    ), f"verify_anchor() should validate a freshly anchored credential: {verdict}"

    get_provenance = getattr(anchor, "get_provenance", None)
    if callable(get_provenance):
        prov = get_provenance(anchor_id)
        assert isinstance(prov, dict), "get_provenance() should return a dict"
        assert (
            prov.get("found") is not False
        ), "get_provenance() should resolve a retained anchor"


# --------------------------------------------------------------------------- #
# catalogue_full.py                                                            #
# --------------------------------------------------------------------------- #
def test_catalogue_full_units_when_built():
    catalogue = pytest.importorskip(
        "catalogue_full", reason="catalogue_full module not available"
    )
    units_fn = _require_callable(catalogue, "units")
    units = units_fn()
    assert isinstance(units, list), "catalogue_full.units() should return a list"
    if not units:
        pytest.skip("curriculum catalogue JSON not built yet (empty units)")
    assert len(units) == _EXPECTED_UNITS, (
        f"catalogue_full.units() should expose {_EXPECTED_UNITS} units when "
        f"built, found {len(units)}"
    )


def test_catalogue_full_stats_is_mapping():
    catalogue = pytest.importorskip(
        "catalogue_full", reason="catalogue_full module not available"
    )
    stats = _require_callable(catalogue, "stats")
    snap = stats()
    assert isinstance(snap, dict), "catalogue_full.stats() should return a dict"


# --------------------------------------------------------------------------- #
# tutor.py                                                                     #
# --------------------------------------------------------------------------- #
def test_tutor_ask_returns_grounded_answer():
    tutor = pytest.importorskip("tutor", reason="tutor module not available")
    get_tutor = _require_callable(tutor, "get_tutor")

    # A course dict from courses.py grounds the answer; fall back to None if the
    # catalogue module is not importable yet.
    course = None
    try:
        courses = pytest.importorskip("courses", reason="courses module not available")
    except pytest.skip.Exception:
        courses = None
    if courses is not None:
        catalogue = getattr(courses, "COURSES", None)
        if isinstance(catalogue, list) and catalogue:
            course = catalogue[0]

    engine = get_tutor()
    ask = getattr(engine, "ask", None)
    if not callable(ask):
        pytest.skip("Tutor.ask is not available yet")

    answer = ask("what is settlement?", course=course)
    assert isinstance(answer, dict), "Tutor.ask() should return a dict"
    assert answer.get("answer"), "Tutor.ask() result should include an 'answer'"
    assert answer.get("mode"), "Tutor.ask() result should include a 'mode'"


# --------------------------------------------------------------------------- #
# integrations.* status probes                                                 #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("module_name", "status_fn"),
    [
        ("integrations.passport", "passport_status"),
        ("integrations.onekore", "onekore_status"),
        ("integrations.korehq", "korehq_status"),
        ("integrations.quest", "quest_status"),
        ("integrations.symbolic", "symbolic_status"),
        ("integrations.aiml", "aiml_status"),
    ],
)
def test_integration_status_returns_dict(module_name, status_fn):
    module = pytest.importorskip(module_name, reason=f"{module_name} not available")
    fn = _require_callable(module, status_fn)
    status = fn()
    assert isinstance(status, dict), f"{module_name}.{status_fn}() should return a dict"


def test_symbolic_mint_is_deterministic():
    symbolic = pytest.importorskip(
        "integrations.symbolic", reason="symbolic integration not available"
    )
    get_engine = _require_callable(symbolic, "get_symbolic_engine")
    engine = get_engine()
    mint = getattr(engine, "mint_symbol", None)
    if not callable(mint):
        pytest.skip("SymbolicEngine.mint_symbol is not available yet")

    record = _sample_credential_record()
    first = mint(record)
    second = mint(record)
    assert isinstance(first, dict) and isinstance(second, dict)
    for field in ("symbol_id", "glyph", "token"):
        assert first.get(field) == second.get(field), (
            f"symbolic mint field '{field}' should be deterministic for the "
            "same credential record"
        )

    verify = getattr(engine, "verify_symbol", None)
    if callable(verify):
        verdict = verify(first)
        assert isinstance(verdict, dict)
        assert (
            verdict.get("valid") is True
        ), f"verify_symbol() should validate a freshly minted symbol: {verdict}"


def test_passport_issue_verify_roundtrip():
    passport = pytest.importorskip(
        "integrations.passport", reason="passport integration not available"
    )
    get_client = _require_callable(passport, "get_passport_client")
    client = get_client()

    issue = getattr(client, "issue_passport_credential", None)
    verify = getattr(client, "verify", None)
    if not callable(issue) or not callable(verify):
        pytest.skip("PassportClient issue/verify API is not available yet")

    holder = {"id": "did:kore:holder:test", "name": "Test Learner"}
    vc = issue(holder, _sample_credential_record())
    assert isinstance(vc, dict), "issue_passport_credential() should return a dict"

    verdict = verify(vc)
    assert isinstance(verdict, dict), "PassportClient.verify() should return a dict"
    assert (
        verdict.get("valid") is True
    ), f"issue + verify should round-trip to a valid VC: {verdict}"
