"""
Partition the 65-unit course roster across 50 parallel authoring workers.

Prints a JSON map of `worker_id -> [unit_slug, ...]` for orchestration.
"""

from __future__ import annotations

import json
from pathlib import Path

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from courses.curriculum import UNITS  # type: ignore  # noqa: E402


def partition(n_workers: int = 50) -> dict[str, list[str]]:
    units = [u.slug for u in UNITS]
    n = len(units)
    # Round-robin balanced chunks — every worker gets ⌈n/k⌉ or ⌊n/k⌋ units.
    chunks: list[list[str]] = [[] for _ in range(n_workers)]
    for i, slug in enumerate(units):
        chunks[i % n_workers].append(slug)
    # Emit as dict with zero-padded IDs so strings sort lexicographically.
    width = len(str(n_workers))
    out: dict[str, list[str]] = {}
    for i, c in enumerate(chunks):
        if not c:
            continue
        out[f"w{i+1:0{width}d}"] = c
    return out


if __name__ == "__main__":
    print(json.dumps(partition(50), indent=2))
