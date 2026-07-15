from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
CANONICAL_PREFIX = "Infrastructure/helm/korenet-umbrella/"


def _tracked_umbrella_paths() -> list[str]:
    result = subprocess.run(
        # safe.directory=* keeps `git ls-files` working on CI runners where the
        # checkout tree is owned by a different user than the test process
        # (git otherwise aborts with "detected dubious ownership", exit 128).
        ["git", "-c", "safe.directory=*", "-c", "core.ignorecase=false", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    )
    return [
        line
        for line in result.stdout.splitlines()
        if line.lower().startswith("infrastructure/helm/korenet-umbrella/")
    ]


def test_umbrella_chart_paths_use_single_canonical_casing() -> None:
    """The umbrella chart tree must be tracked under exactly one casing.

    A case-divergent duplicate (e.g. ``KoreNet-umbrella`` or a lower-case
    ``infrastructure`` leading segment) renders as a separate directory on a
    case-sensitive Linux CI/AKS checkout, which silently drops templates such as
    the KoreTradeX fail-closed service account. Enforce the canonical casing so
    the divergence cannot regress.
    """
    tracked = _tracked_umbrella_paths()
    assert tracked, "expected the umbrella chart tree to be tracked"

    divergent = [path for path in tracked if not path.startswith(CANONICAL_PREFIX)]

    assert divergent == [], (
        "umbrella chart paths must use the canonical casing "
        f"'{CANONICAL_PREFIX}'; divergent tracked paths: {divergent}"
    )
