"""Tracked paths must not collide case-insensitively.

Two index entries that differ only by case (``Receipts/x`` vs ``receipts/x``)
are distinct files on Linux CI/AKS checkouts but the same file on Windows and
macOS, where editing one dirties both and checkouts silently pick a winner.
This replaces the old ``/scripts/`` gitignore guard, which case-folded onto the
canonical ``Scripts/`` tree on case-insensitive filesystems.
"""

from __future__ import annotations

import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parents[1]


def _tracked_paths() -> list[str]:
    result = subprocess.run(
        ["git", "-c", "safe.directory=*", "-c", "core.ignorecase=false", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout.splitlines()


def test_no_case_insensitive_file_collisions() -> None:
    groups: dict[str, list[str]] = defaultdict(list)
    for path in _tracked_paths():
        groups[path.lower()].append(path)
    collisions = sorted(v for v in groups.values() if len(v) > 1)
    assert collisions == [], (
        f"{len(collisions)} tracked files collide case-insensitively; keep one "
        f"casing per path. First collisions: {collisions[:10]}"
    )


def test_no_lowercase_scripts_tree() -> None:
    lowercase = [p for p in _tracked_paths() if p.startswith("scripts/")]
    assert lowercase == [], (
        "lowercase scripts/ duplicates the canonical Scripts/ tree: "
        f"{lowercase[:10]}"
    )
