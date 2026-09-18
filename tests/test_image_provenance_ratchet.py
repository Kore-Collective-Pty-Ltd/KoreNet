"""New KoreNet image references must be traceable to a commit.

A mutable tag can be repointed in ACR, so a manifest naming one cannot be tied
to a build. That is why governed rollbacks refuse: RB-NCD-PORTAL-STATEFULSET-
ROLLOUT-001 could not act on `ncd-portal:cins-isin-fix-20260913` until the
reference was re-pointed to the digest it already ran.

This is a ratchet over the pre-existing estate, not an approval of it.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASELINE = REPO / "config" / "provenance" / "image-provenance-baseline.txt"

# POSIX ERE, as used by `git grep -E`: no non-capturing groups.
REFERENCE_ERE = (
    r"korenetsacr\.azurecr\.io/[A-Za-z0-9._/-]+(@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)?"
)
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")
COMMIT_TAG = re.compile(r":[0-9a-f]{40}$")


def _is_traceable(reference: str) -> bool:
    return bool(DIGEST.search(reference) or COMMIT_TAG.search(reference))


def _baseline() -> set[str]:
    lines = BASELINE.read_text(encoding="utf-8").splitlines()
    return {l.strip() for l in lines if l.strip() and not l.startswith("#")}


def _references_with_location() -> dict[str, set[str]]:
    """Every KoreNet image reference in tracked YAML, mapped to the files naming it."""
    out = subprocess.run(
        ["git", "grep", "-noE", REFERENCE_ERE, "HEAD", "--", "*.yaml", "*.yml"],
        cwd=REPO, capture_output=True, text=True,
    ).stdout.splitlines()
    found: dict[str, set[str]] = {}
    for line in out:
        # HEAD:path/to/file.yaml:123:korenetsacr.azurecr.io/...
        parts = line.split(":", 3)
        if len(parts) < 4:
            continue
        path, reference = parts[1], parts[3].strip()
        found.setdefault(reference, set()).add(path)
    return found


def test_baseline_is_present_and_nonempty():
    """Without this the ratchet could pass by reading an empty or missing file."""
    assert BASELINE.exists(), f"missing provenance baseline at {BASELINE}"
    entries = _baseline()
    assert entries, "baseline is empty - the ratchet would accept anything"
    assert all(not _is_traceable(e) for e in entries), (
        "baseline must list only untraceable references; a traceable one has been pinned "
        "and its entry should be removed"
    )


def test_scanner_still_finds_references():
    """Guards against a silent pass when the scan matches nothing at all."""
    found = _references_with_location()
    assert len(found) > 100, (
        f"only {len(found)} KoreNet image references found; the scan has probably broken"
    )


def test_no_new_untraceable_image_references():
    found = _references_with_location()
    baseline = _baseline()

    offenders = {
        reference: sorted(paths)
        for reference, paths in found.items()
        if not _is_traceable(reference) and reference not in baseline
    }

    assert not offenders, (
        "new image references that cannot be traced to a commit:\n  "
        + "\n  ".join(
            f"{reference}  <- {', '.join(paths[:3])}"
            for reference, paths in sorted(offenders.items())
        )
        + "\n\nPin to @sha256:<digest> or a 40-hex commit tag. Do not add to the "
        "baseline to silence this."
    )
