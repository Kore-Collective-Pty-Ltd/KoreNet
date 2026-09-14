"""The PowerShell stager hand-maintains its path list, so it silently drifts
whenever a Dockerfile COPY is added without updating it -- producing a
"COPY failed: file does not exist" ACR build. This guard fails instead.
"""

import re
from pathlib import Path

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


def _staged_repo_paths(text: str) -> list[str]:
    # Only literal Copy-RepoPath arguments; "$" entries are runtime-interpolated.
    return sorted(
        {
            path.rstrip("/")
            for path in re.findall(r'Copy-RepoPath\s+"([^"]+)"', text)
            if "$" not in path
        }
    )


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


def test_dockerfile_copy_sources_exist_in_repo() -> None:
    absent = [
        source
        for source in _dockerfile_copy_sources(DOCKERFILE.read_text(encoding="utf-8"))
        if not (REPO_ROOT / source).exists()
    ]
    assert not absent, "Dockerfile COPYs paths absent from the repo: " + ", ".join(
        absent
    )


def test_parser_still_finds_staged_repo_paths() -> None:
    staged = _staged_repo_paths(STAGER.read_text(encoding="utf-8"))
    assert len(staged) > 20, "Copy-RepoPath parsing broke; the guard would be vacuous"


def test_every_staged_path_exists_in_repo() -> None:
    absent = [
        path
        for path in _staged_repo_paths(STAGER.read_text(encoding="utf-8"))
        if not (REPO_ROOT / path).exists()
    ]
    assert not absent, (
        "stage-runbook-executor-context.ps1 stages paths absent from the repo, so "
        "it throws before any image can be built: " + ", ".join(absent)
    )
