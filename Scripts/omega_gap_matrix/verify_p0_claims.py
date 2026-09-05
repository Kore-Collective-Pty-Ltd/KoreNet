"""Re-verify headline P0 claims directly against current source (read-only)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def ls(pattern: str) -> list[Path]:
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--", pattern],
        capture_output=True, check=True,
    ).stdout.decode("utf-8", "replace")
    return [REPO / line for line in out.splitlines() if line.strip()]


def read(p: Path) -> str:
    # several controllers are not valid UTF-8; latin-1 is byte-exact for ASCII patterns
    return p.read_bytes().decode("latin-1")


controllers = ls("KoreNet.API/Controllers/*.cs")
print(f"controller files: {len(controllers)}")

class_level = re.compile(r"\[ApiController\][\s\S]{0,400}?\[AllowAnonymous\]|\[AllowAnonymous\][\s\S]{0,400}?\[ApiController\]")
cls_hits, any_hits, action_hits = [], 0, 0
for c in controllers:
    t = read(c)
    if "[AllowAnonymous]" in t:
        any_hits += 1
        action_hits += t.count("[AllowAnonymous]")
    if class_level.search(t):
        cls_hits.append(c.relative_to(REPO).as_posix())

print(f"files containing [AllowAnonymous]      : {any_hits}")
print(f"total [AllowAnonymous] occurrences     : {action_hits}")
print(f"files with CLASS-LEVEL [AllowAnonymous]: {len(cls_hits)}")
print("sample class-level:", cls_hits[:10])

print()
print("--- TreasuryReservationService call sites (non-test, non-DI) ---")
for f in ls("*.cs"):
    rel = f.relative_to(REPO).as_posix()
    if "Tests" in rel or rel.endswith("ITreasuryReservationService.cs") or rel.endswith("TreasuryReservationService.cs"):
        continue
    t = read(f)
    if "ITreasuryReservationService" in t:
        calls = re.findall(r"_?\w*[Rr]eservation\w*\.(Prepare|Commit|Release|Expire)\w*Async", t)
        print(f"  {rel:<70} calls={sorted(set(calls))}")

print()
print("--- Genesis finalization executors present ---")
for p in sorted((REPO / "src/modules/KoreNet.GenesisFinalization").rglob("*Executor*.cs")):
    print("  ", p.relative_to(REPO).as_posix())
