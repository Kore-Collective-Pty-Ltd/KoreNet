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


def test_redis_verifier_project_runs_in_executor_ci():
    import yaml

    workflow = yaml.safe_load(
        (REPO_ROOT / ".github/workflows/runbook-executor-ci.yml").read_text(
            encoding="utf-8"
        )
    )
    job = workflow["jobs"]["redis-verifier-tests"]
    assert job["runs-on"] == ["self-hosted", "linux", "x64"]
    assert not job.get("continue-on-error")
    assert "if" not in job
    setup = next(
        step for step in job["steps"] if step.get("uses") == "actions/setup-dotnet@v4"
    )
    assert setup["with"]["dotnet-version"] == "10.0.100"
    commands = [step["run"] for step in job["steps"] if "run" in step]
    assert commands == [
        "dotnet test Tools/runbook-executor/runtime/RedisVerifier.Tests/RedisVerifier.Tests.csproj --configuration Release --nologo"
    ]
    assert all(
        not step.get("continue-on-error") and "if" not in step for step in job["steps"]
    )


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


def test_validator_baseline_is_not_an_execution_reference(validator):
    assert (
        validator._build_reference_index(
            [
                "Scripts/validate_test_projects.py",
                "tests/test_validate_test_projects.py",
            ]
        )
        == ""
    )


@pytest.mark.parametrize("output_dir", ["bin", "obj"])
def test_default_compile_ignores_build_output_tests(validator, tmp_path, output_dir):
    project = tmp_path / "Empty.Tests.csproj"
    text = "<Project Sdk='Microsoft.NET.Sdk'><PropertyGroup><IsTestProject>true</IsTestProject></PropertyGroup></Project>"
    project.write_text(text, encoding="utf-8")
    generated = tmp_path / output_dir / "Debug" / "net10.0" / "GeneratedTests.cs"
    generated.parent.mkdir(parents=True)
    generated.write_text("[Fact]\npublic void GeneratedTest() {}", encoding="utf-8")

    sources = validator._compiled_sources(project, text)

    assert sources == []
    assert validator._count_tests(sources) == (0, 0)


@pytest.mark.parametrize("source_dir", ["Tests", "Tests/bin", "Tests/obj"])
def test_default_compile_keeps_non_output_sources(validator, tmp_path, source_dir):
    project = tmp_path / "Real.Tests.csproj"
    source = tmp_path / source_dir / "RealTests.cs"
    source.parent.mkdir(parents=True)
    source.write_text("[Fact]\npublic void RealTest() {}", encoding="utf-8")

    sources = validator._compiled_sources(project, "<Project />")

    assert sources == [source.resolve()]
    assert validator._count_tests(sources) == (1, 1)


@pytest.mark.parametrize("default_compile", ["true", "false"])
def test_explicit_compile_keeps_output_and_linked_tests(
    validator, tmp_path, default_compile
):
    project_dir = tmp_path / "Project"
    generated = project_dir / "obj" / "ExplicitTests.cs"
    generated.parent.mkdir(parents=True)
    generated.write_text("[Theory]\npublic void ExplicitTest() {}", encoding="utf-8")
    linked = tmp_path / "LinkedTests.cs"
    linked.write_text("[Fact]\npublic void LinkedTest() {}", encoding="utf-8")
    text = (
        "<Project><PropertyGroup>"
        f"<EnableDefaultCompileItems>{default_compile}</EnableDefaultCompileItems>"
        "</PropertyGroup><ItemGroup>"
        '<Compile Include="obj/ExplicitTests.cs" />'
        '<Compile Include="../LinkedTests.cs" Link="LinkedTests.cs" />'
        "</ItemGroup></Project>"
    )

    sources = validator._compiled_sources(project_dir / "Real.Tests.csproj", text)

    assert set(sources) == {generated.resolve(), linked.resolve()}
    assert validator._count_tests(sources) == (2, 2)


def test_compile_remove_excludes_default_test_source(validator, tmp_path):
    source = tmp_path / "RemovedTests.cs"
    source.write_text("[Fact]\npublic void RemovedTest() {}", encoding="utf-8")
    text = (
        '<Project><ItemGroup><Compile Remove="RemovedTests.cs" /></ItemGroup></Project>'
    )

    sources = validator._compiled_sources(tmp_path / "Empty.Tests.csproj", text)

    assert sources == []
    assert validator._count_tests(sources) == (0, 0)
