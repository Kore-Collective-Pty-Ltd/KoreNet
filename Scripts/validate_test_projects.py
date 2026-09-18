#!/usr/bin/env python3
"""Validate that every project declaring IsTestProject carries tests and is wired in.

Read-only. Closes gap G-P2-002 ("a build manifest with no source"). Two properties
are asserted for every git-tracked ``*.csproj`` that declares
``<IsTestProject>true</IsTestProject>``:

1. HAS_TESTS   — at least one compiled ``.cs`` file declares a test attribute
                 (``[Fact]``, ``[Theory]``, ``[Test]``, ``[TestMethod]``).
2. REFERENCED  — the project is reachable from a solution, a workflow, a script,
                 or another project's ``<ProjectReference>``.

A project can carry tests it does not physically contain: MSBuild
``<Compile Include="..\\Other\\X.cs" Link="X.cs" />`` links a sibling file in.
Counting files on disk alone therefore under-reports and produced the stale
"contains ZERO test files" reading this validator replaces.

Usage:
    python Scripts/validate_test_projects.py            # report + exit code
    python Scripts/validate_test_projects.py --json     # machine-readable

Exit code 0 = compliant, 1 = violations outside the baseline, 2 = usage error.
This script NEVER mutates any project; it only reports.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]

IS_TEST_PROJECT = re.compile(
    r"<IsTestProject>\s*true\s*</IsTestProject>", re.IGNORECASE
)
DEFAULT_COMPILE_DISABLED = re.compile(
    r"<EnableDefaultCompileItems>\s*false\s*</EnableDefaultCompileItems>",
    re.IGNORECASE,
)
COMPILE_INCLUDE = re.compile(r"<Compile\s+[^>]*?Include\s*=\s*\"([^\"]+)\"", re.IGNORECASE)
COMPILE_REMOVE = re.compile(r"<Compile\s+[^>]*?Remove\s*=\s*\"([^\"]+)\"", re.IGNORECASE)
PROJECT_REFERENCE = re.compile(
    r"<ProjectReference\s+[^>]*?Include\s*=\s*\"([^\"]+)\"", re.IGNORECASE
)
TEST_ATTRIBUTE = re.compile(
    r"^\s*\[\s*(?:Xunit\.)?(?:Fact|Theory|Test|TestMethod)\b", re.MULTILINE
)
MSBUILD_PROPERTY = re.compile(r"\$\([^)]*\)")

# Files that reference a project by path/name and therefore make it reachable.
REFERENCE_SUFFIXES = (".sln", ".yml", ".yaml", ".ps1", ".sh", ".py", ".props", ".targets")

# ---------------------------------------------------------------------------
# BASELINE — G-P2-002, measured 2026-09-13. Both sets may only SHRINK.
#
# WITHOUT_TESTS_BASELINE: a .csproj declaring IsTestProject with no compiled
# source at all — the literal "build manifest with no source" this gap names.
# Every current entry is a KoreEcoSystem scaffold; resolving one means adding
# a real test or removing the project, and removal is an owner decision
# (G-P2-002 is brownfield-mode DEPRECATE).
#
# UNREFERENCED_BASELINE: declares IsTestProject and carries real tests, but is
# reachable from no solution, workflow, script or project reference, so nothing
# runs it. 66 of 85 test projects are in this state; only 19 are wired in.
# Wiring one in means editing KoreNet.Solution.sln or a workflow, which is
# outside this gap's file scope.
#
# KoreNet.API.{BatchMigration,ComplianceDigest}.Tests appear ONLY here, not in
# WITHOUT_TESTS_BASELINE: each links a real test file from KoreNet.API.Tests
# via <Compile Include>, so each compiles genuine tests despite holding no .cs
# file of its own.
# ---------------------------------------------------------------------------
WITHOUT_TESTS_BASELINE: frozenset[str] = frozenset(
    {
        "KoreEcoSystem/repos/CoreBankingAdapters/tests/CoreBankingAdapters.IntegrationTests/CoreBankingAdapters.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreAudit/tests/KoreAudit.IntegrationTests/KoreAudit.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreMessages/tests/KoreMessages.IntegrationTests/KoreMessages.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Shared/tests/KoreNet.Shared.IntegrationTests/KoreNet.Shared.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreToggles/tests/KoreToggles.IntegrationTests/KoreToggles.IntegrationTests.csproj",
        "KoreEcoSystem/repos/LICK.KoreNet/tests/LICK.KoreNet.IntegrationTests/LICK.KoreNet.IntegrationTests.csproj",
        "KoreEcoSystem/repos/Modules/tests/Modules.IntegrationTests/Modules.IntegrationTests.csproj",
        "KoreEcoSystem/repos/UetrAnchorService/tests/UetrAnchorService.IntegrationTests/UetrAnchorService.IntegrationTests.csproj",
    }
)

UNREFERENCED_BASELINE: frozenset[str] = frozenset(
    {
        ".tmp/crm-insurance-tests/Insurance.Tests.csproj",
        "Hummingbird.Module.Tests/Hummingbird.Module.Tests.csproj",
        "KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj",
        "KoreBridge.Module.Tests/KoreBridge.Module.Tests.csproj",
        "KoreChain.Validators.Tests/KoreChain.Validators.Tests.csproj",
        "KoreEcoSystem/repos/CoreBankingAdapters/tests/CoreBankingAdapters.IntegrationTests/CoreBankingAdapters.IntegrationTests.csproj",
        "KoreEcoSystem/repos/CoreBankingAdapters/tests/CoreBankingAdapters.UnitTests/CoreBankingAdapters.UnitTests.csproj",
        "KoreEcoSystem/repos/GBCC/tests/GBCC.IntegrationTests/GBCC.IntegrationTests.csproj",
        "KoreEcoSystem/repos/GBCC/tests/GBCC.UnitTests/GBCC.UnitTests.csproj",
        "KoreEcoSystem/repos/KORS/tests/KORS.IntegrationTests/KORS.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KORS/tests/KORS.UnitTests/KORS.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreAudit/tests/KoreAudit.IntegrationTests/KoreAudit.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreAudit/tests/KoreAudit.UnitTests/KoreAudit.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreCorridors/tests/KoreCorridors.IntegrationTests/KoreCorridors.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreCorridors/tests/KoreCorridors.UnitTests/KoreCorridors.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreLedger/tests/KoreLedger.IntegrationTests/KoreLedger.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreLedger/tests/KoreLedger.UnitTests/KoreLedger.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreMessages/tests/KoreMessages.IntegrationTests/KoreMessages.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreMessages/tests/KoreMessages.UnitTests/KoreMessages.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Common/tests/KoreNet.Common.IntegrationTests/KoreNet.Common.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Common/tests/KoreNet.Common.UnitTests/KoreNet.Common.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Config/tests/KoreNet.Config.IntegrationTests/KoreNet.Config.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Config/tests/KoreNet.Config.UnitTests/KoreNet.Config.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Shared/tests/KoreNet.Shared.IntegrationTests/KoreNet.Shared.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreNet.Shared/tests/KoreNet.Shared.UnitTests/KoreNet.Shared.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreToggles/tests/KoreToggles.IntegrationTests/KoreToggles.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreToggles/tests/KoreToggles.UnitTests/KoreToggles.UnitTests.csproj",
        "KoreEcoSystem/repos/KoreVaults/tests/KoreVaults.IntegrationTests/KoreVaults.IntegrationTests.csproj",
        "KoreEcoSystem/repos/KoreVaults/tests/KoreVaults.UnitTests/KoreVaults.UnitTests.csproj",
        "KoreEcoSystem/repos/LICK.KoreNet/tests/LICK.KoreNet.IntegrationTests/LICK.KoreNet.IntegrationTests.csproj",
        "KoreEcoSystem/repos/LICK.KoreNet/tests/LICK.KoreNet.UnitTests/LICK.KoreNet.UnitTests.csproj",
        "KoreEcoSystem/repos/LogicApps/tests/LogicApps.IntegrationTests/LogicApps.IntegrationTests.csproj",
        "KoreEcoSystem/repos/LogicApps/tests/LogicApps.UnitTests/LogicApps.UnitTests.csproj",
        "KoreEcoSystem/repos/Modules/tests/Modules.IntegrationTests/Modules.IntegrationTests.csproj",
        "KoreEcoSystem/repos/Modules/tests/Modules.UnitTests/Modules.UnitTests.csproj",
        "KoreEcoSystem/repos/Portals/tests/Portals.IntegrationTests/Portals.IntegrationTests.csproj",
        "KoreEcoSystem/repos/Portals/tests/Portals.UnitTests/Portals.UnitTests.csproj",
        "KoreEcoSystem/repos/RegulatorPacks/tests/RegulatorPacks.IntegrationTests/RegulatorPacks.IntegrationTests.csproj",
        "KoreEcoSystem/repos/RegulatorPacks/tests/RegulatorPacks.UnitTests/RegulatorPacks.UnitTests.csproj",
        "KoreEcoSystem/repos/Scripts/tests/Scripts.IntegrationTests/Scripts.IntegrationTests.csproj",
        "KoreEcoSystem/repos/Scripts/tests/Scripts.UnitTests/Scripts.UnitTests.csproj",
        "KoreEcoSystem/repos/Sentinel/tests/Sentinel.IntegrationTests/Sentinel.IntegrationTests.csproj",
        "KoreEcoSystem/repos/Sentinel/tests/Sentinel.UnitTests/Sentinel.UnitTests.csproj",
        "KoreEcoSystem/repos/UetrAnchorService/tests/UetrAnchorService.IntegrationTests/UetrAnchorService.IntegrationTests.csproj",
        "KoreEcoSystem/repos/UetrAnchorService/tests/UetrAnchorService.UnitTests/UetrAnchorService.UnitTests.csproj",
        "KoreEcoSystem/repos/VerificationPortal/tests/VerificationPortal.IntegrationTests/VerificationPortal.IntegrationTests.csproj",
        "KoreEcoSystem/repos/VerificationPortal/tests/VerificationPortal.UnitTests/VerificationPortal.UnitTests.csproj",
        "KoreNet.API.BatchMigration.Tests/KoreNet.API.BatchMigration.Tests.csproj",
        "KoreNet.API.ComplianceDigest.Tests/KoreNet.API.ComplianceDigest.Tests.csproj",
        "KoreNet.Data.Migrator.Tests/KoreNet.Data.Migrator.Tests.csproj",
        "KoreNet.Governance.Tests/KoreNet.Governance.Tests.csproj",
        "KoreNet.JPM.Totality/JPMHandlers.Tests/JPMHandlers.Tests.csproj",
        "KoreNet.Ledger.Core.Tests/KoreNet.Ledger.Core.Tests.csproj",
        "KoreNet.Platform.Tests/KoreNet.Platform.Tests.csproj",
        "KoreNet.Sovereign.Core.Tests/KoreNet.Sovereign.Core.Tests.csproj",
        "KoreNet.Teams.Tests/KoreNet.Teams.Tests.csproj",
        "KoreSwiftNet.Module.Tests/KoreSwiftNet.Module.Tests.csproj",
        "KoreVault.Master.Tests/KoreVault.Master.Tests.csproj",
        "KoreVaultDAO.Module.Tests/KoreVaultDAO.Module.Tests.csproj",
        "MSTeamsNotification.Module.Tests/MSTeamsNotification.Module.Tests.csproj",
        "MicrosoftFabric.Integration.Module.Tests/MicrosoftFabric.Integration.Module.Tests.csproj",
        "Quest.Module.Tests/Quest.Module.Tests.csproj",
        "RTGSConnector.Module.Tests/RTGSConnector.Module.Tests.csproj",
        "RailSync.Module.Tests/RailSync.Module.Tests.csproj",
        "UniversalBridges.Module.Tests/UniversalBridges.Module.Tests.csproj",
        "tests/CardManagementPortal.Module.Tests/CardManagementPortal.Module.Tests.csproj",
    }
)

# Ratchets. Both may only decrease; CI fails if a new offender appears.
MAX_TEST_PROJECTS_WITHOUT_TESTS = len(WITHOUT_TESTS_BASELINE)
MAX_UNREFERENCED_TEST_PROJECTS = len(UNREFERENCED_BASELINE)


def _tracked_files() -> list[str]:
    """Git-tracked paths only. Keeps untracked scratch (.tmp/) out of the result."""
    proc = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    )
    return [p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p]


def _read(path: Path) -> str:
    # Sources here are a mix of CRLF/LF and some are not valid UTF-8.
    return path.read_text(encoding="utf-8", errors="replace")


def _resolve_globs(project_dir: Path, pattern: str) -> list[Path]:
    """Resolve an MSBuild Include/Remove pattern to existing files."""
    if MSBUILD_PROPERTY.search(pattern):
        return []
    normalized = pattern.replace("\\", "/")
    try:
        if any(ch in normalized for ch in "*?"):
            return [p for p in project_dir.glob(normalized) if p.is_file()]
        candidate = (project_dir / normalized).resolve()
        return [candidate] if candidate.is_file() else []
    except (OSError, ValueError):
        return []


def _compiled_sources(project: Path, text: str) -> list[Path]:
    """Every .cs file the project actually compiles, globbed plus explicitly linked."""
    project_dir = project.parent
    sources: list[Path] = []

    if not DEFAULT_COMPILE_DISABLED.search(text):
        sources.extend(
            source
            for source in project_dir.rglob("*.cs")
            if source.is_file()
            and source.relative_to(project_dir).parts[0].lower() not in {"bin", "obj"}
        )

    for pattern in COMPILE_INCLUDE.findall(text):
        sources.extend(_resolve_globs(project_dir, pattern))

    removed = {
        p.resolve()
        for pattern in COMPILE_REMOVE.findall(text)
        for p in _resolve_globs(project_dir, pattern)
    }

    unique: dict[Path, None] = {}
    for source in sources:
        resolved = source.resolve()
        if resolved not in removed:
            unique[resolved] = None
    return list(unique)


def _count_tests(sources: list[Path]) -> tuple[int, int]:
    """(files declaring at least one test, total test attributes found)."""
    files = 0
    total = 0
    for source in sources:
        try:
            hits = len(TEST_ATTRIBUTE.findall(_read(source)))
        except OSError:
            continue
        if hits:
            files += 1
            total += hits
    return files, total


def _build_reference_index(tracked: list[str]) -> str:
    """One lowercase blob of every file that can reference a project."""
    chunks: list[str] = []
    for rel in tracked:
        if not rel.lower().endswith(REFERENCE_SUFFIXES):
            continue
        path = REPO_ROOT / rel
        if path.resolve() == Path(__file__).resolve() or (
            path.suffix.lower() == ".py"
            and (path.name.startswith("test_") or path.name.endswith("_test.py"))
        ):
            continue
        try:
            chunks.append(_read(path).replace("\\", "/").lower())
        except OSError:
            continue
    return "\n".join(chunks)


def _project_reference_targets(tracked: list[str]) -> set[str]:
    """Repo-relative paths of every project referenced by another project."""
    targets: set[str] = set()
    for rel in tracked:
        if not rel.lower().endswith(".csproj"):
            continue
        path = REPO_ROOT / rel
        try:
            text = _read(path)
        except OSError:
            continue
        for include in PROJECT_REFERENCE.findall(text):
            if MSBUILD_PROPERTY.search(include):
                continue
            try:
                resolved = (path.parent / include.replace("\\", "/")).resolve()
                targets.add(resolved.relative_to(REPO_ROOT).as_posix().lower())
            except (OSError, ValueError):
                continue
    return targets


def audit() -> dict[str, Any]:
    tracked = _tracked_files()
    reference_index = _build_reference_index(tracked)
    referenced_projects = _project_reference_targets(tracked)

    projects: list[dict[str, Any]] = []
    for rel in sorted(tracked):
        if not rel.lower().endswith(".csproj"):
            continue
        path = REPO_ROOT / rel
        try:
            text = _read(path)
        except OSError:
            continue
        if not IS_TEST_PROJECT.search(text):
            continue

        sources = _compiled_sources(path, text)
        test_files, test_count = _count_tests(sources)

        rel_posix = Path(rel).as_posix()
        lowered = rel_posix.lower()
        # A reference can name the project file or just its directory.
        referenced = (
            lowered in referenced_projects
            or lowered in reference_index
            or Path(rel_posix).name.lower() in reference_index
        )

        projects.append(
            {
                "project": rel_posix,
                "compiledSources": len(sources),
                "filesWithTests": test_files,
                "testCount": test_count,
                "hasTests": test_files > 0,
                "referenced": referenced,
            }
        )

    without_tests = [p for p in projects if not p["hasTests"]]
    unreferenced = [p for p in projects if not p["referenced"]]
    unexpected_without_tests = [
        p for p in without_tests if p["project"] not in WITHOUT_TESTS_BASELINE
    ]
    unexpected_unreferenced = [
        p for p in unreferenced if p["project"] not in UNREFERENCED_BASELINE
    ]
    without_tests_names = {p["project"] for p in without_tests}
    unreferenced_names = {p["project"] for p in unreferenced}
    resolved_baseline = sorted(
        [e for e in WITHOUT_TESTS_BASELINE if e not in without_tests_names]
        + [e for e in UNREFERENCED_BASELINE if e not in unreferenced_names]
    )

    violations: list[str] = []
    for project in unexpected_without_tests:
        violations.append(
            f"{project['project']}: declares IsTestProject but compiles zero tests "
            f"({project['compiledSources']} source file(s))"
        )
    for project in unexpected_unreferenced:
        violations.append(
            f"{project['project']}: declares IsTestProject but is referenced by no "
            "solution, workflow, script or project"
        )
    if len(without_tests) > MAX_TEST_PROJECTS_WITHOUT_TESTS:
        violations.append(
            f"test projects without tests {len(without_tests)} exceeds baseline "
            f"{MAX_TEST_PROJECTS_WITHOUT_TESTS}"
        )
    if len(unreferenced) > MAX_UNREFERENCED_TEST_PROJECTS:
        violations.append(
            f"unreferenced test projects {len(unreferenced)} exceeds baseline "
            f"{MAX_UNREFERENCED_TEST_PROJECTS}"
        )

    return {
        "testProjects": len(projects),
        "withoutTests": sorted(without_tests_names),
        "unreferenced": sorted(unreferenced_names),
        "baselineResolved": resolved_baseline,
        "violations": violations,
        "compliant": not violations,
        "projects": projects,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    try:
        report = audit()
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: git ls-files failed: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["compliant"] else 1

    print(f"Test projects declaring IsTestProject: {report['testProjects']}")
    print(
        f"  compiling zero tests: {len(report['withoutTests'])} "
        f"(baseline {MAX_TEST_PROJECTS_WITHOUT_TESTS})"
    )
    print(
        f"  unreferenced: {len(report['unreferenced'])} "
        f"(baseline {MAX_UNREFERENCED_TEST_PROJECTS})"
    )
    if report["baselineResolved"]:
        print("  baseline entries now resolved (shrink the baseline set):")
        for entry in report["baselineResolved"]:
            print(f"    {entry}")
    for violation in report["violations"]:
        print(f"VIOLATION: {violation}")
    print("COMPLIANT" if report["compliant"] else "NON-COMPLIANT")
    return 0 if report["compliant"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
