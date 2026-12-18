#!/usr/bin/env python3
"""Authoritative audit of Apex Elite Master Control Plane integration across all
KoreNet portals/services.

For every service whose app.py imports ``apex_elite_control_plane`` this script
determines, purely from source, whether the module will actually be importable
inside the built container image (i.e. whether Apex Elite truly ACTIVATES) or
whether it is silently disabled / hard-crashes.

Resolution model per portal:
  1. Parse app.py: is the import guarded by try/except, and what path(s) get
     inserted onto sys.path before the import (the ``_shared`` pattern)?
  2. Parse Dockerfile: WORKDIR + every COPY <src> <dst>, resolve where the
     apex module (if anywhere) lands in the image filesystem.
  3. Compute the effective sys.path inside the image (WORKDIR + inserted paths)
     and decide whether apex_elite_control_plane.py is on it.

Verdicts:
  ACTIVE           module reachable on sys.path -> Apex Elite activates
  SILENT_DISABLED  import guarded but module NOT reachable -> apex silently off
  HARD_CRASH       import NOT guarded and module NOT reachable -> boot crash
  NO_DOCKERFILE    importer has no Dockerfile (not independently deployable)
"""

from __future__ import annotations

import os
import re
import sys

SERVICES = os.path.join(sys.argv[1] if len(sys.argv) > 1 else ".", "services")
MODULE = "apex_elite_control_plane.py"


def _read(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def _imports_apex(app_src: str) -> bool:
    return bool(re.search(r"(from|import)\s+apex_elite_control_plane", app_src))


def _import_is_guarded(app_src: str) -> bool:
    """True if the apex import sits inside a try: block."""
    lines = app_src.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"(from|import)\s+apex_elite_control_plane", line):
            indent = len(line) - len(line.lstrip())
            # walk upward for a `try:` at a lower indent that owns this line
            for j in range(i - 1, max(i - 25, -1), -1):
                prev = lines[j]
                if not prev.strip():
                    continue
                pind = len(prev) - len(prev.lstrip())
                if pind < indent and prev.strip().rstrip().endswith("try:"):
                    return True
                if pind < indent:
                    break
    return False


def _shared_targets(app_src: str) -> list[str]:
    """Extract path expressions inserted onto sys.path (the _shared pattern)."""
    targets = []
    for m in re.finditer(
        r"""_?shared\w*\s*=\s*(?:_?os\w*\.)?path\.join\(([^)]*)\)""", app_src
    ):
        targets.append("join(" + m.group(1).strip() + ")")
    # explicit string inserts e.g. sys.path.insert(0, "/shared")
    for m in re.finditer(
        r"""sys\w*\.path\.insert\(\s*0\s*,\s*['"]([^'"]+)['"]\s*\)""", app_src
    ):
        targets.append(m.group(1))
    return targets


def _copy_pairs(dockerfile: str) -> list[tuple[str, str]]:
    pairs = []
    for raw in dockerfile.splitlines():
        line = raw.strip()
        if not line.upper().startswith("COPY"):
            continue
        # strip flags like --chown=a:b
        toks = [t for t in line.split()[1:] if not t.startswith("--")]
        if len(toks) >= 2:
            pairs.append((toks[0], toks[-1]))
    return pairs


def _workdir(dockerfile: str) -> str:
    wd = "/"
    for raw in dockerfile.splitlines():
        line = raw.strip()
        if line.upper().startswith("WORKDIR"):
            wd = line.split(None, 1)[1].strip()
    return wd


def audit_portal(name: str) -> dict:
    pdir = os.path.join(SERVICES, name)
    app_src = _read(os.path.join(pdir, "app.py"))
    if app_src is None or not _imports_apex(app_src):
        return {}
    df = _read(os.path.join(pdir, "Dockerfile"))
    has_local = os.path.exists(os.path.join(pdir, MODULE))
    guarded = _import_is_guarded(app_src)
    targets = _shared_targets(app_src)

    if df is None:
        return {
            "portal": name,
            "guarded": guarded,
            "verdict": "NO_DOCKERFILE",
            "reason": "importer has no Dockerfile",
        }

    workdir = _workdir(df)
    pairs = _copy_pairs(df)

    # Does any COPY bring the apex module (local file OR services/shared or shared)
    # into the image, and does it land on the effective sys.path?
    module_locations: list[str] = []
    for src, dst in pairs:
        s = src.replace("\\", "/").rstrip("/")
        d = dst.replace("\\", "/")
        # normalise destination to an absolute-ish dir
        if d in (".", "./"):
            d = workdir
        elif not d.startswith("/"):
            d = workdir.rstrip("/") + "/" + d
        # whole-dir copy of the portal itself -> local module if present
        if s in (".", "..") or s.endswith(name):
            if has_local:
                module_locations.append(d.rstrip("/"))
        # copy of a shared tree that contains the module
        if s.endswith("shared") or s == "shared" or "shared" in s.split("/")[-1:]:
            # module lands at <dst>/apex_elite_control_plane.py
            module_locations.append(d.rstrip("/"))
        # explicit copy of the module file itself
        if s.endswith(MODULE):
            module_locations.append(os.path.dirname(d.rstrip("/")) or workdir)
        # single-file copies of just app.py never bring the module
    # effective sys.path = WORKDIR + resolved _shared targets
    syspath = {workdir.rstrip("/") or "/"}
    for t in targets:
        if t.startswith("/"):
            syspath.add(t.rstrip("/"))
        elif t.startswith("join("):
            # heuristics: dirname(__file__)/../shared -> WORKDIR/../shared
            if ".." in t and "shared" in t:
                parent = os.path.dirname(workdir.rstrip("/"))
                syspath.add((parent.rstrip("/") + "/shared"))
            elif "shared" in t:
                syspath.add(workdir.rstrip("/") + "/shared")
    # local module always sits at WORKDIR when COPY . . used
    reachable = False
    for loc in module_locations:
        if loc in syspath or loc.rstrip("/") in syspath:
            reachable = True
            break
    # local file + workdir on path
    if has_local and (workdir.rstrip("/") or "/") in syspath:
        reachable = True

    if reachable:
        verdict = "ACTIVE"
        reason = "module on sys.path"
    elif guarded:
        verdict = "SILENT_DISABLED"
        reason = "guarded import, module not reachable in image"
    else:
        verdict = "HARD_CRASH"
        reason = "unguarded import, module not reachable in image"

    return {
        "portal": name,
        "guarded": guarded,
        "has_local_module": has_local,
        "workdir": workdir,
        "syspath": sorted(syspath),
        "module_locations": sorted(set(module_locations)),
        "verdict": verdict,
        "reason": reason,
    }


def main() -> int:
    if not os.path.isdir(SERVICES):
        print(f"services dir not found: {SERVICES}", file=sys.stderr)
        return 2
    rows = []
    for name in sorted(os.listdir(SERVICES)):
        if not os.path.isdir(os.path.join(SERVICES, name)):
            continue
        r = audit_portal(name)
        if r:
            rows.append(r)

    buckets: dict[str, list[str]] = {}
    for r in rows:
        buckets.setdefault(r["verdict"], []).append(r["portal"])

    print("=" * 72)
    print("APEX ELITE INTEGRATION AUDIT")
    print("=" * 72)
    print(f"importers: {len(rows)}")
    for v in ("ACTIVE", "SILENT_DISABLED", "HARD_CRASH", "NO_DOCKERFILE"):
        names = buckets.get(v, [])
        print(f"\n[{v}] ({len(names)})")
        for n in names:
            print(f"  - {n}")

    print("\n" + "-" * 72)
    print("DETAIL")
    print("-" * 72)
    for r in rows:
        print(
            f"{r['portal']:<26} {r['verdict']:<16} "
            f"guarded={r.get('guarded')} local={r.get('has_local_module')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
