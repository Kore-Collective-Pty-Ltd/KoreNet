"""Regression guard for G-P2-002 — a test project must carry tests and be wired in.

The gap recorded KoreNet.API.BatchMigration.Tests and KoreNet.API.ComplianceDigest.Tests
as containing "ZERO test files". Both hold no ``.cs`` file of their own but link a real
test file from KoreNet.API.Tests via ``<Compile Include>``, so both compile genuine
tests. A guard that counted files on disk would reproduce that false reading, so these
tests pin the linked-compile behaviour as well as the ratchets.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = REPO_ROOT / "Scripts" / "validate_test_projects.py"

LINKING_PROJECTS = {
    "KoreNet.API.BatchMigration.Tests/KoreNet.API.BatchMigration.Tests.csproj",
    "KoreNet.API.ComplianceDigest.Tests/KoreNet.API.ComplianceDigest.Tests.csproj",
}


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_test_projects", VALIDATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def validator():
    assert VALIDATOR.is_file(), f"validator missing: {VALIDATOR}"
    return _load_validator()


@pytest.fixture(scope="module")
def report(validator):
    return validator.audit()


def test_validator_is_read_only():
    """The validator must never mutate a project."""
    source = VALIDATOR.read_text(encoding="utf-8")
    for forbidden in ("write_text(", "unlink(", "shutil.", "os.remove", "open("):
        assert forbidden not in source, f"validator performs I/O via {forbidden}"


def test_no_new_test_project_without_tests(report, validator):
    """A project declaring IsTestProject must compile at least one test."""
    offenders = set(report["withoutTests"]) - validator.WITHOUT_TESTS_BASELINE
    assert not offenders, (
        "new test project(s) declaring IsTestProject with zero compiled tests: "
        f"{sorted(offenders)}"
    )
    assert (
        len(report["withoutTests"]) <= validator.MAX_TEST_PROJECTS_WITHOUT_TESTS
    ), "the without-tests ratchet may only decrease"


def test_no_new_unreferenced_test_project(report, validator):
    """A project declaring IsTestProject must be reachable from something that runs it."""
    offenders = set(report["unreferenced"]) - validator.UNREFERENCED_BASELINE
    assert not offenders, (
        "new test project(s) not referenced by any solution, workflow, script or "
        f"project: {sorted(offenders)}"
    )
    assert (
        len(report["unreferenced"]) <= validator.MAX_UNREFERENCED_TEST_PROJECTS
    ), "the unreferenced ratchet may only decrease"


def test_baselines_are_not_stale(report):
    """A resolved baseline entry must be removed from the baseline, not left to rot."""
    assert not report["baselineResolved"], (
        "baseline entries no longer offend and must be deleted from the baseline "
        f"sets: {report['baselineResolved']}"
    )


@pytest.mark.parametrize("project", sorted(LINKING_PROJECTS), ids=["batch", "digest"])
def test_linked_compile_items_count_as_tests(report, project):
    """The false 'ZERO test files' reading came from ignoring <Compile Include> links."""
    entry = next((p for p in report["projects"] if p["project"] == project), None)
    assert entry is not None, f"{project} not discovered by the validator"
    assert entry["hasTests"], (
        f"{project} links a test file from KoreNet.API.Tests and must be counted as "
        "carrying tests"
    )
    assert entry["testCount"] > 0
    assert not any(
        Path(project).parent == p.parent
        for p in (REPO_ROOT / Path(project).parent).glob("*.cs")
    ), f"{project} is expected to hold no .cs file of its own"


def test_every_discovered_project_is_classified(report):
    """No project may be silently dropped from the audit."""
    assert report["testProjects"] > 0
    for entry in report["projects"]:
        assert isinstance(entry["hasTests"], bool)
        assert isinstance(entry["referenced"], bool)
        assert entry["testCount"] >= 0
