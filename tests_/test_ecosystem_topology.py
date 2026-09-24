from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ecosystem_topology", ROOT / "Scripts/validate_ecosystem_topology.py"
)
assert SPEC and SPEC.loader
topology = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(topology)


@pytest.fixture
def document():
    return {
        "version": 1,
        "phase": 0,
        "evidenceScope": "REPOSITORY_DECLARATIONS_ONLY",
        **{collection: [] for collection in topology.COLLECTIONS},
        "domains": [{"id": "identity", "state": "CODE_DEFINED", "sources": ["AGENTS.md"]}],
    }


def test_repository_definition_is_not_runtime_certification(document):
    assert topology.validate(document, ROOT) == []


@pytest.mark.parametrize("state", ["RESOURCE_DISCOVERED", "RESOURCE_PROVISIONED", "RESOURCE_HEALTHY", "RESOURCE_CERTIFIED", "DONE", "PASS"])
def test_rejects_unverified_promotions(document, state):
    document["domains"][0]["state"] = state
    assert topology.validate(document, ROOT)


def test_rejects_duplicate_and_dangling_identity(document):
    document["services"] = [dict(document["domains"][0])]
    document["relationships"] = [{"id": "link", "from": "identity", "to": "absent", "basis": "DECLARED"}]
    errors = topology.validate(document, ROOT)
    assert any("duplicate" in error for error in errors)
    assert any("dangling" in error for error in errors)


@pytest.mark.parametrize("source", ["missing.file", "../outside.txt", "C:/outside.txt"])
def test_rejects_missing_or_escaping_sources(document, source):
    document["domains"][0]["sources"] = [source]
    assert topology.validate(document, ROOT)


def test_requires_actionable_blocker(document):
    document["domains"][0]["state"] = "BLOCKED_BY_EXTERNAL_DEPENDENCY"
    assert topology.validate(document, ROOT)
    document["domains"][0]["dependencyIds"] = ["bank-evidence"]
    document["dependencies"] = [{"id": "bank-evidence"}]
    assert any("missing dependency field owner" in error for error in topology.validate(document, ROOT))


def test_never_certifies_from_repository_configuration(document):
    document["certifications"] = [{"id": "cert", "subject": "identity", "status": "PASS"}]
    assert any("cannot issue certification" in error for error in topology.validate(document, ROOT))


def test_canonical_topology_resolves_existing_catalogs_without_promotion(tmp_path):
    document = topology.load_topology(ROOT / topology.TOPOLOGY)
    resolved = topology.resolve(document, ROOT)
    assert topology.validate(resolved, ROOT) == []
    assert resolved["agents"]
    assert resolved["services"]
    assert all(entry["state"] == "CODE_DEFINED" for entry in resolved["agents"])
    assert len(resolved["views"]) == 15
    first = topology.generate(document, ROOT, tmp_path)
    second = topology.generate(document, ROOT, tmp_path)
    assert first == second
    assert "NOT_EVALUATED" in first["architecture.md"]


def test_source_drift_invalidates_snapshot(document, tmp_path):
    document["domains"][0]["sources"] = ["source.txt"]
    (tmp_path / "source.txt").write_text("original", encoding="utf-8")
    resolved = topology.resolve(document, tmp_path)
    assert topology.validate(resolved, tmp_path) == []
    (tmp_path / "source.txt").write_text("changed", encoding="utf-8")
    assert any("hash mismatch" in error for error in topology.validate(resolved, tmp_path))


def test_rejects_unknown_catalog_adapter(document):
    document["catalogs"] = [{"adapter": "untrusted"}]
    with pytest.raises(ValueError, match="Unsupported"):
        topology.resolve(document, ROOT)