"""Audit which Sentinel/KRPT projects are genuinely gated by CI.

Solution membership is not this repository's build gate: `fail-closed-tests.yml`
states the per-csproj convention explicitly. Nor is an exact-path workflow match
sufficient, because a project is compiled whenever any project CI *does* build
transitively references it.

This computes the honest figure:

    entry points  = every .csproj / .sln named in .github/workflows/**
    (.sln expands to its member projects)
    gated set     = transitive closure of entry points over <ProjectReference>
    result        = Sentinel/KRPT projects inside vs outside that closure

Run from the repository root:  python Scripts/audit_sentinel_ci_coverage.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import deque
from pathlib import Path

SENTINEL_RE = re.compile(r"Sentinel|sentinel|KRPT|Krpt")
PROJREF_RE = re.compile(r'ProjectReference\s+Include="([^"]+)"', re.IGNORECASE)
SLN_PROJ_RE = re.compile(r'Project\("\{[^}]+\}"\)\s*=\s*"[^"]+",\s*"([^"]+\.csproj)"')


def norm(p: str) -> str:
    """Repo-relative POSIX path with . and .. resolved, no filesystem access."""
    parts: list[str] = []
    for seg in p.replace("\\", "/").split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts:
                parts.pop()
            continue
        parts.append(seg)
    return "/".join(parts)


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.splitlines()


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8", errors="replace")


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    files = tracked_files(root)

    csprojs = {f for f in files if f.endswith(".csproj")}
    slns = [f for f in files if f.endswith(".sln")]
    # Workflows are read from disk, not the git index: CI runs whatever is in the
    # directory, so an as-yet-uncommitted workflow still constitutes a real gate.
    wf_dir = root / ".github" / "workflows"
    workflows = sorted(
        p.relative_to(root).as_posix()
        for p in wf_dir.glob("*")
        if p.is_file() and p.suffix in (".yml", ".yaml")
    )

    # A .sln contributes all of its member projects.
    sln_members: dict[str, list[str]] = {}
    for s in slns:
        base = norm(str(Path(s).parent)) if "/" in s else ""
        members = []
        for m in SLN_PROJ_RE.finditer(read(root, s)):
            rel = m.group(1)
            members.append(norm(f"{base}/{rel}" if base else rel))
        sln_members[s] = members

    # Entry points: anything a workflow names by path.
    entries: set[str] = set()
    entry_reason: dict[str, set[str]] = {}
    for wf in workflows:
        text = read(root, wf).replace("\\", "/")
        name = Path(wf).name
        for proj in csprojs:
            if proj in text:
                entries.add(proj)
                entry_reason.setdefault(proj, set()).add(name)
        for s in slns:
            if s in text:
                for member in sln_members[s]:
                    if member in csprojs:
                        entries.add(member)
                        entry_reason.setdefault(member, set()).add(f"{name} via {Path(s).name}")

    # Transitive closure over ProjectReference across the whole repo.
    refs: dict[str, list[str]] = {}
    for proj in csprojs:
        base = norm(str(Path(proj).parent))
        targets = []
        for m in PROJREF_RE.finditer(read(root, proj)):
            targets.append(norm(f"{base}/{m.group(1)}"))
        refs[proj] = targets

    gated: set[str] = set()
    pulled_by: dict[str, str] = {}
    queue = deque(sorted(entries))
    while queue:
        cur = queue.popleft()
        if cur in gated:
            continue
        gated.add(cur)
        for tgt in refs.get(cur, []):
            if tgt in csprojs and tgt not in gated:
                pulled_by.setdefault(tgt, cur)
                queue.append(tgt)

    sentinel = sorted(p for p in csprojs if SENTINEL_RE.search(p))
    covered = [p for p in sentinel if p in gated]
    uncovered = [p for p in sentinel if p not in gated]

    print(f"Sentinel/KRPT projects : {len(sentinel)}")
    print(f"  CI-gated             : {len(covered)}")
    print(f"  NOT gated            : {len(uncovered)}")
    print()
    print("--- GATED ---")
    for p in covered:
        why = (
            "entry: " + ", ".join(sorted(entry_reason[p]))
            if p in entry_reason
            else f"transitive via {pulled_by.get(p, '?')}"
        )
        print(f"  {p}\n      {why}")
    print()
    print("--- NOT GATED ---")
    for p in uncovered:
        print(f"  {p}")

    report = {
        "schemaVersion": "1.0.0",
        "method": "workflow-named csproj/sln entry points, expanded through ProjectReference transitive closure",
        "totals": {
            "sentinelProjects": len(sentinel),
            "ciGated": len(covered),
            "notGated": len(uncovered),
            "workflowsScanned": len(workflows),
            "solutionsScanned": len(slns),
        },
        "gated": {
            p: (
                {"kind": "entry", "workflows": sorted(entry_reason[p])}
                if p in entry_reason
                else {"kind": "transitive", "pulledBy": pulled_by.get(p)}
            )
            for p in covered
        },
        "notGated": uncovered,
    }
    out = root / "docs" / "sentinel" / "SENTINEL_CI_COVERAGE.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {out.relative_to(root).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
