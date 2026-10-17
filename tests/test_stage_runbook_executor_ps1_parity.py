"""The PowerShell stager hand-maintains its path list, so it silently drifts
whenever a Dockerfile COPY is added without updating it -- producing a
"COPY failed: file does not exist" ACR build. This guard fails instead.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = REPO_ROOT / "Tools" / "runbook-executor" / "Dockerfile"
STAGER = REPO_ROOT / "Scripts" / "deploy" / "stage-runbook-executor-context.ps1"


def _dockerfile_copy_sources(text: str) -> list[str]:
    sources: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.upper().startswith("COPY "):
            continue
        if "--from=" in stripped:
            continue
        tokens = [t for t in stripped.split()[1:] if not t.startswith("--")]
        if len(tokens) < 2:
            continue
        sources.extend(tokens[:-1])
    return sorted({s for s in sources if "*" not in s and "?" not in s})


def _staged_paths(text: str) -> set[str]:
    return {quoted.rstrip("/") for quoted in re.findall(r'"([^"]+)"', text)}


def _is_covered(source: str, staged: set[str]) -> bool:
    candidate = source.rstrip("/")
    if candidate in staged:
        return True
    parts = candidate.split("/")
    # A parent directory staged with -Recurse covers everything beneath it.
    return any("/".join(parts[:i]) in staged for i in range(len(parts) - 1, 0, -1))


def test_parser_still_finds_copy_sources() -> None:
    sources = _dockerfile_copy_sources(DOCKERFILE.read_text(encoding="utf-8"))
    assert len(sources) > 20, "COPY parsing broke; the parity guard would be vacuous"


def test_crypto_rollout_runtime_is_explicitly_staged() -> None:
    staged = _staged_paths(STAGER.read_text(encoding="utf-8"))
    sources = _dockerfile_copy_sources(DOCKERFILE.read_text(encoding="utf-8"))
    for source in (
        "Scripts/rb_crypto_browser_rollout_001.py",
        "config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml",
    ):
        assert source in sources
        assert source in staged
        assert (REPO_ROOT / source).is_file()


def test_sql_adapter_replaces_retired_postgres_adapter() -> None:
    staged = _staged_paths(STAGER.read_text(encoding="utf-8"))
    assert "korenet_infrastructure/persistence/sql_database.py" in staged
    assert "korenet_infrastructure/persistence/pg_database.py" not in staged


def test_every_dockerfile_copy_source_is_staged() -> None:
    staged = _staged_paths(STAGER.read_text(encoding="utf-8"))
    missing = [
        source
        for source in _dockerfile_copy_sources(DOCKERFILE.read_text(encoding="utf-8"))
        if not _is_covered(source, staged)
    ]
    assert not missing, (
        "stage-runbook-executor-context.ps1 omits Dockerfile COPY sources, so "
        "deploy-runbook-executor.ps1 will fail: " + ", ".join(missing)
    )


def test_staged_copy_sources_exist_in_repo() -> None:
    absent = [
        source
        for source in _dockerfile_copy_sources(DOCKERFILE.read_text(encoding="utf-8"))
        if not (REPO_ROOT / source).exists()
    ]
    assert not absent, "Dockerfile COPYs paths absent from the repo: " + ", ".join(
        absent
    )


def test_stager_never_sweeps_other_build_contexts() -> None:
    text = STAGER.read_text(encoding="utf-8")
    assert "Remove-Item" not in text
    assert "AddHours(-1)" not in text


def test_stager_does_not_copy_the_entire_historical_evidence_archive() -> None:
    text = STAGER.read_text(encoding="utf-8")
    assert 'Copy-RepoPath "deployments/sovereign_evidence" -Recurse' not in text
    assert (
        'Copy-RepoPath "deployments/sovereign_evidence/signoffs/'
        'ZAR-7777777-77-BATCH-20261007" -Recurse'
    ) in text


def test_existing_stage_root_is_rejected_without_changing_files(tmp_path: Path) -> None:
    powershell = shutil.which("pwsh")
    if powershell is None:
        pytest.skip("PowerShell 7 is required for the staging integration test")
    sentinel = tmp_path / "existing-build.txt"
    sentinel.write_text("preserve this build", encoding="utf-8")
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(STAGER),
            "-StageRoot",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0
    assert "Build context already exists" in result.stderr
    assert sentinel.read_text(encoding="utf-8") == "preserve this build"
    assert sorted(path.name for path in tmp_path.iterdir()) == [sentinel.name]
