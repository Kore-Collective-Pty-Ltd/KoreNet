"""The executor build context must not reference paths that do not exist.

`stage-runbook-executor-context.ps1` aborts on the first missing required path, so a
`Copy-RepoPath` entry added before its content lands makes the runbook-executor image
unbuildable — and that only surfaces at build time, long after review. It has happened
twice: entries were added ahead of the branches carrying them, and a whole-file rewrite
silently dropped 23 entries whose files did exist.

A staging entry and the file it points at belong in the same commit. This enforces that.
"""

from __future__ import annotations

import os
import re
import subprocess
from fnmatch import fnmatch
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STAGER_PATH = "Scripts/deploy/stage-runbook-executor-context.ps1"
DOCKERFILE_PATH = "Tools/runbook-executor/Dockerfile"
# Override to audit a specific commit; CI evaluates the commit under test.
REF = os.environ.get("KORENET_STAGER_GUARD_REF", "HEAD")


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout


def _staged_paths() -> list[str]:
    # Read the stager from the commit, not the working tree. In a shared checkout the
    # two differ constantly, and the image is built from the commit.
    script = _git("show", f"{REF}:{STAGER_PATH}")
    literals = re.findall(r'Copy-RepoPath\s+"([^"]+)"', script)
    # Most entries are literal, but some are looped over an array variable, and missing
    # those would let a bad path through the very guard meant to catch it. Only harvest
    # a loop that stages its variable whole; one that interpolates it into a larger path
    # holds fragments, not repository paths.
    for loop_variable, array in re.findall(
        r"foreach\s*\(\s*\$(\w+)\s+in\s+\$(\w+)\s*\)\s*\{(?=[^}]*?"
        r"Copy-RepoPath\s+\$\1\b)",
        script,
        re.DOTALL,
    ):
        block = re.search(rf"\${array}\s*=\s*@\((.*?)\n\)", script, re.DOTALL)
        if block:
            literals.extend(re.findall(r'"([^"]+)"', block.group(1)))
    # Entries containing a PowerShell variable resolve at runtime, not to a literal path.
    return [path for path in literals if "$" not in path]


def _tracked() -> set[str]:
    listing = _git("ls-tree", "-r", "--name-only", REF)
    files = {line.strip() for line in listing.splitlines() if line.strip()}
    # git lists files only, so a directory entry needs its prefixes reconstructed.
    directories = {
        "/".join(parts[:index])
        for path in files
        for parts in [path.split("/")]
        for index in range(1, len(parts))
    }
    return files | directories


@pytest.fixture(scope="module")
def staged_paths() -> list[str]:
    if not _git("cat-file", "-t", f"{REF}:{STAGER_PATH}").strip():
        pytest.skip("executor stager not present in this commit")
    paths = _staged_paths()
    assert paths, "no Copy-RepoPath entries parsed; the guard would pass vacuously"
    return paths


def test_every_staged_path_exists_in_the_repository(staged_paths):
    known = _tracked()
    missing = sorted({path for path in staged_paths if path not in known})
    assert not missing, (
        "stage-runbook-executor-context.ps1 references paths that do not exist, so the "
        "runbook-executor image cannot be staged: " + ", ".join(missing)
    )


def test_dockerfile_copy_sources_are_staged(staged_paths):
    dockerfile = _git("show", f"{REF}:{DOCKERFILE_PATH}")
    if not dockerfile.strip():
        pytest.skip("executor Dockerfile not present in this commit")
    staged = set(staged_paths)
    sources = re.findall(r"^\s*COPY\s+(?!--from)(\S+)\s", dockerfile, re.MULTILINE)
    assert sources, "no COPY sources parsed; the guard would pass vacuously"

    def in_context(source: str) -> bool:
        # A file is also in the context when an ancestor directory is copied wholesale.
        if any(source == path or source.startswith(f"{path}/") for path in staged):
            return True
        # COPY accepts globs, so match them against what the stager puts in place.
        return any(fnmatch(path, source) for path in staged) if "*" in source else False

    unstaged = sorted(s for s in sources if s != "." and not in_context(s))
    assert not unstaged, (
        "the Dockerfile COPYs sources the stager never puts in the build context: "
        + ", ".join(unstaged)
    )
