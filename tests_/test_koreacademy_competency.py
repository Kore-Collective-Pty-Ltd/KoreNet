"""Tests for the Kore Academy agent competency evaluation (OMP-W013).

Covers: agent-manifest parsing/scanning, deterministic scoring, gap and
recommendation generation, fleet report aggregation over the frozen
artefacts, and the read-only ``/api/academy/competency`` endpoints.  The
evaluator is propose-only — it must never assign training or certify.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SERVICE_DIR = os.path.join(_REPO_ROOT, "services", "koreacademy")
_DATA_DIR = os.path.join(_SERVICE_DIR, "data")
_AGENTS_DIR = os.path.join(_REPO_ROOT, ".github", "agents")
if _SERVICE_DIR not in sys.path:
    sys.path.insert(0, _SERVICE_DIR)

from factory import competency as comp  # noqa: E402


def _load(name: str):
    path = os.path.join(_DATA_DIR, name)
    if not os.path.isfile(path):
        pytest.skip(f"frozen artefact not built: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# --------------------------------------------------------------------------- #
# Manifest parsing / scanning                                                    #
# --------------------------------------------------------------------------- #
def test_parse_real_agent_manifest():
    path = os.path.join(_AGENTS_DIR, "admiral-togo.agent.md")
    if not os.path.isfile(path):
        pytest.skip("agent manifest not present")
    entry = comp.parse_agent_manifest(path)
    assert entry["exists"] is True
    assert entry["name"] == "Admiral Togo"
    assert "Fleet commander" in entry["description"]


def test_parse_missing_manifest_is_safe():
    entry = comp.parse_agent_manifest("does/not/exist.agent.md")
    assert entry["exists"] is False
    assert entry["name"] is None


def test_scan_agent_manifests_finds_repo_manifests():
    if not os.path.isdir(_AGENTS_DIR):
        pytest.skip("no .github/agents directory")
    manifests = comp.scan_agent_manifests(_AGENTS_DIR)
    assert manifests
    for m in manifests:
        assert m["source_location"].startswith(".github/agents/")
        assert m["source_location"].endswith(".agent.md")
        assert m["agent"] == os.path.basename(m["source_location"])[: -len(".agent.md")]
        assert m["exists"] is True
    # Sorted, deterministic ordering.
    locs = [m["source_location"] for m in manifests]
    assert locs == sorted(locs)


# --------------------------------------------------------------------------- #
# Scoring                                                                      #
# --------------------------------------------------------------------------- #
def test_score_agent_full_coverage_scores_100():
    scored = comp.score_agent(
        training_coverage="covered",
        questions=comp.EXAM_TARGET_QUESTIONS,
        certifications=["A", "B", "C"],
        competencies=["s:l", "s:p", "s:a", "s:x"],
    )
    assert scored["score"] == 100.0
    assert scored["breakdown"] == {
        "training": 40.0,
        "examination": 30.0,
        "certification": 20.0,
        "competency_breadth": 10.0,
    }


def test_score_agent_zero_evidence_scores_zero():
    scored = comp.score_agent(
        training_coverage="none", questions=0, certifications=[], competencies=[]
    )
    assert scored["score"] == 0.0


def test_score_agent_is_capped_and_deterministic():
    kwargs = dict(
        training_coverage="covered",
        questions=10_000,
        certifications=["A"] * 50,
        competencies=["x"] * 50,
    )
    a = comp.score_agent(**kwargs)
    b = comp.score_agent(**kwargs)
    assert a == b
    assert a["score"] <= 100.0
    # Exam component saturates at EXAM_TARGET questions.
    capped = comp.score_agent(
        training_coverage="none",
        questions=comp.EXAM_TARGET_QUESTIONS,
        certifications=[],
        competencies=[],
    )
    assert capped["breakdown"]["examination"] == comp.W_EXAMINATION


# --------------------------------------------------------------------------- #
# Gap evaluation                                                               #
# --------------------------------------------------------------------------- #
def _module(**over):
    base = {
        "module_id": "KOREACADEMY-MODULE-AGT-TEST0000001",
        "canonical_name": "Test Agent",
        "source_location": ".github/agents/test-agent.agent.md",
        "status": "active",
        "school": "agent-systems",
        "operational_maturity": "declared",
        "competencies": ["agent-systems:agent"],
        "training_coverage": "covered",
        "certification_coverage": ["KCA"],
        "examination_coverage": 8,
    }
    base.update(over)
    return base


def _manifest(**over):
    base = {
        "agent": "test-agent",
        "name": "Test Agent",
        "path": ".github/agents/test-agent.agent.md",
        "source_location": ".github/agents/test-agent.agent.md",
        "exists": True,
    }
    base.update(over)
    return base


def test_evaluate_agent_clean_module_has_no_gaps():
    module = _module(
        examination_coverage=comp.EXAM_TARGET_QUESTIONS,
        certification_coverage=["KCA", "KCB", "KCC"],
        competencies=["a:1", "a:2", "a:3", "a:4"],
    )
    entry = comp.evaluate_agent(module, _manifest(), {"courses": {"KA-X"}})
    assert entry["gaps"] == []
    assert entry["authority"] == "read-only-evaluation"
    assert entry["coverage"]["course_count"] == 1
    assert entry["recommendations"] == []
    assert entry["score"] == 100.0


def test_evaluate_agent_reports_every_gap_code():
    module = _module(
        status="retired",
        training_coverage="none",
        certification_coverage=[],
        examination_coverage=0,
        competencies=[],
    )
    entry = comp.evaluate_agent(module, None, {})
    codes = {g["code"] for g in entry["gaps"]}
    assert codes == {
        "manifest_missing",
        "module_retired",
        "no_training_coverage",
        "no_assessment_items",
        "no_certification_mapped",
        "below_proficiency",
    }
    assert all(r["recommendation"] for r in entry["recommendations"])
    assert len(entry["recommendations"]) == len(entry["gaps"])


def test_evaluate_agent_below_floor_gap():
    # Covered training + one cert but thin exam evidence still lands under
    # the floor only when evidence is very weak; verify the code path via a
    # minimal module.
    module = _module(
        examination_coverage=0,
        training_coverage="none",
        certification_coverage=[],
        competencies=[],
    )
    entry = comp.evaluate_agent(module, _manifest(), {})
    assert "below_proficiency" in {g["code"] for g in entry["gaps"]}
    assert entry["score"] < comp.PROFICIENCY_FLOOR


# --------------------------------------------------------------------------- #
# Fleet report                                                                 #
# --------------------------------------------------------------------------- #
def test_build_report_dedupes_retired_duplicates():
    modules = [
        _module(module_id="OLD", status="retired"),
        _module(module_id="NEW", status="active", examination_coverage=30),
    ]
    manifests = [_manifest()]
    report = comp.build_competency_report(
        registry_modules=modules,
        coverage_relations=[],
        manifests=manifests,
    )
    assert report["meta"]["agents_evaluated"] == 1
    agent = report["agents"][0]
    assert agent["module_id"] == "NEW"
    assert agent["status"] == "active"


def test_build_report_surfaces_unregistered_manifest():
    report = comp.build_competency_report(
        registry_modules=[],
        coverage_relations=[],
        manifests=[_manifest()],
    )
    assert report["meta"]["agents_evaluated"] == 0
    assert report["meta"]["unregistered_manifests"] == 1
    unreg = report["unregistered_manifests"][0]
    assert unreg["agent"] == "test-agent"
    assert unreg["gap"]["code"] == "unregistered_manifest"
    assert "Propose" in unreg["recommendation"]


def test_build_report_coverage_index_groups_relations():
    relations = [
        {
            "module_id": "M1",
            "course_code": "KA-A",
            "lesson_id": "KA-A:L1",
            "assessment": {"lesson_questions": 3},
        },
        {
            "module_id": "M1",
            "course_code": "KA-A",
            "lesson_id": "KA-A:L2",
            "assessment": {"lesson_questions": 4},
        },
        {
            "module_id": "M1",
            "course_code": "KA-B",
            "lesson_id": "KA-B:L1",
            "assessment": {"lesson_questions": 2},
        },
    ]
    idx = comp.index_coverage(relations)
    assert idx["M1"]["courses"] == {"KA-A", "KA-B"}
    assert idx["M1"]["lessons"] == {"KA-A:L1", "KA-A:L2", "KA-B:L1"}
    assert idx["M1"]["questions"] == 9


# --------------------------------------------------------------------------- #
# Frozen artefacts — real estate                                               #
# --------------------------------------------------------------------------- #
def test_frozen_artefacts_produce_sane_fleet_report():
    reg = _load("module_registry.json")
    cov = _load("coverage_report.json")
    cur = _load("generated_curriculum.json")
    manifests = comp.scan_agent_manifests(_AGENTS_DIR)
    if not manifests:
        pytest.skip("no agent manifests on disk")
    report = comp.build_competency_report(
        registry_modules=reg["modules"],
        coverage_relations=cov["relations"],
        manifests=manifests,
        curriculum_version=cur["meta"]["curriculum_version"],
    )
    meta = report["meta"]
    assert meta["agents_evaluated"] >= 1
    assert meta["curriculum_version"] == cur["meta"]["curriculum_version"]
    assert meta["authority"] == "read-only-evaluation"
    # Every evaluated agent has a bounded score, valid gap codes and the
    # propose-only marker.
    valid_codes = set(comp.GAP_CODES) | {"unregistered_manifest"}
    for agent in report["agents"]:
        assert 0.0 <= agent["score"] <= 100.0
        assert agent["authority"] == "read-only-evaluation"
        assert {g["code"] for g in agent["gaps"]} <= valid_codes
        assert agent["manifest"].endswith(".agent.md")
    # Every scanned manifest is either evaluated or reported unregistered.
    evaluated = {a["manifest"] for a in report["agents"]}
    unregistered = {u["manifest"] for u in report["unregistered_manifests"]}
    scanned = {m["source_location"] for m in manifests}
    assert scanned == evaluated | unregistered
    # Summary is internally consistent.
    assert meta["agents_with_gaps"] == sum(1 for a in report["agents"] if a["gaps"])


# --------------------------------------------------------------------------- #
# API endpoints                                                                #
# --------------------------------------------------------------------------- #
def _client():
    flask = pytest.importorskip("flask")
    from factory_api import create_blueprint

    app = flask.Flask("competency_test")
    app.register_blueprint(
        create_blueprint(
            current_email=lambda: "test@example.invalid",
            current_user=lambda: {},
            is_admin=lambda: True,
            correlation_id=lambda: "test-corr",
            lick_key=b"test-key",
            credentials_for=lambda email: {},
            all_credentials=lambda: [],
            issue_credential=lambda *a: {},
            publish_event=None,
            data_dir=_DATA_DIR,
            agents_dir=_AGENTS_DIR,
        )
    )
    return app.test_client()


def test_competency_fleet_endpoint():
    if not os.path.isdir(_AGENTS_DIR):
        pytest.skip("no agent manifests on disk")
    client = _client()
    resp = client.get("/api/academy/competency")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["meta"]["authority"] == "read-only-evaluation"
    assert body["meta"]["agents_evaluated"] >= 1
    assert isinstance(body["agents"], list)
    assert body["summary"]["by_school"]


def test_competency_agent_endpoint_and_404():
    if not os.path.isfile(os.path.join(_AGENTS_DIR, "admiral-togo.agent.md")):
        pytest.skip("admiral-togo manifest not present")
    client = _client()
    resp = client.get("/api/academy/competency/admiral-togo")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["agent"] == "admiral-togo"
    assert body["name"] == "Admiral Togo"
    assert "score" in body and "gaps" in body
    # Lookup by display name also works.
    resp2 = client.get("/api/academy/competency/Admiral%20Togo")
    assert resp2.status_code == 200
    assert client.get("/api/academy/competency/no-such-agent").status_code == 404
