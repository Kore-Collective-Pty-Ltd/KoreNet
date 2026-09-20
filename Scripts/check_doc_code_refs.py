#!/usr/bin/env python3
"""Validate ``filename.cs:N-M`` (and similar) code references in markdown docs.

The KoreNet docs in ``docs/`` frequently cite specific line ranges in source
files (e.g. ``EventHubMirroringMessageBus.cs:60-69``). Those citations drift
silently when a ``using`` import is added above or when a method moves. This
has already bitten us twice in the EventHub fan-out PR stack (line drift on
#4433; merge-resolution regression fixed in #4435).

This script catches the drift at PR time.

What it checks
--------------
For every ``*.md`` under ``docs/``:

* Find references of the form ``<name>.cs:<start>`` or
  ``<name>.cs:<start>-<end>``. Extension set: ``cs``, ``csproj``, ``py``,
  ``ts``, ``tsx``, ``js``, ``yaml``, ``yml``, ``json``, ``md``, ``sh``.
* Resolve ``<name>`` to a single file in the repo (or skip with a warning
  if ambiguous / not found).
* Check that ``start`` (and ``end`` if present) are within the file's line
  count, and that ``start <= end``.

The script fails (exit 1) on any out-of-range or inverted reference, and
reports every violation. Ambiguous / missing filenames are reported as
warnings (exit 0) — docs often reference files that may live outside this
repo or behind a submodule.

Usage
-----
::

    python scripts/check_doc_code_refs.py          # scan the whole repo
    python scripts/check_doc_code_refs.py --strict # also fail on warnings

Wired into ``.github/workflows/docs-check-code-refs.yml`` so every PR
that touches ``docs/**/*.md`` runs this check.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_EXT = "cs|csproj|py|ts|tsx|js|yaml|yml|json|md|sh"
# Match either `name.ext:start-end` or `name.ext:start` anywhere in a line.
# Filename part allows letters, digits, dot, dash, underscore, and forward slash
# (so `Common.Fabric/Messaging/EventHubMirroringMessageBus.cs:60-69` matches
# as one reference rather than two).
_REF_RE = re.compile(
    r"(?P<path>[A-Za-z0-9_./\\-]+\.(?:" + _EXT + r")):(?P<start>\d+)(?:-(?P<end>\d+))?"
)


def _repo_root(start: Path) -> Path:
    cur = start.resolve()
    while cur != cur.parent:
        if (cur / ".git").exists():
            return cur
        cur = cur.parent
    return start.resolve()


_INDEXED_EXTS = frozenset(
    "." + ext
    for ext in (
        "cs",
        "csproj",
        "py",
        "ts",
        "tsx",
        "js",
        "yaml",
        "yml",
        "json",
        "md",
        "sh",
    )
)


def _index_repo_files(root: Path) -> Dict[str, List[Path]]:
    """Index every file whose extension is in ``_INDEXED_EXTS`` by each trailing path suffix.

    This lets a doc cite either ``EventHubMirroringMessageBus.cs`` (basename)
    or ``Common.Fabric/Messaging/EventHubMirroringMessageBus.cs`` (relative
    path) and still resolve to the same file.

    Restricts the index to the same extensions the regex recognises so the
    index size stays linear in the number of *citable* files rather than the
    full repo file count. Addresses Devin Review #3106805321 on #4436.
    """
    skip_dirs = {".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "venv"}
    index: Dict[str, List[Path]] = {}

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in filenames:
            # Only index files whose extension can actually be cited.
            if Path(name).suffix.lower() not in _INDEXED_EXTS:
                continue
            full = Path(dirpath) / name
            rel = full.relative_to(root)
            parts = rel.parts
            # Register every trailing suffix (e.g. `a/b/c.cs`, `b/c.cs`, `c.cs`).
            for i in range(len(parts)):
                key = "/".join(parts[i:])
                index.setdefault(key, []).append(full)

    return index


def _resolve(path_ref: str, index: Dict[str, List[Path]]) -> Tuple[Optional[Path], str]:
    """Return (resolved_path, status). status ∈ {ok, missing, ambiguous}."""
    # Normalise Windows-style backslashes the markdown may contain.
    key = path_ref.replace("\\", "/")
    candidates = index.get(key)
    if not candidates:
        # Try basename as a last resort.
        base = key.rsplit("/", 1)[-1]
        candidates = index.get(base)
        if not candidates:
            return None, "missing"

    if len(candidates) > 1:
        return None, "ambiguous"
    return candidates[0], "ok"


def _file_line_count(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def _check_doc(
    md_path: Path,
    index: Dict[str, List[Path]],
    root: Path,
) -> Tuple[List[str], List[str]]:
    """Return (errors, warnings) for a single markdown doc."""
    errors: List[str] = []
    warnings: List[str] = []

    try:
        text = md_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        errors.append(f"{md_path}: unreadable ({exc})")
        return errors, warnings

    for m in _REF_RE.finditer(text):
        path_ref = m.group("path")
        start = int(m.group("start"))
        end_str = m.group("end")
        end = int(end_str) if end_str else start

        # Skip obvious URLs / non-file refs — the regex is permissive and
        # the `:` is not in the capturing character class, so `path_ref`
        # from `https://example.com/foo.cs:10` looks like
        # `//example.com/foo.cs`. Detect that via the leading `//` rather
        # than a `http:` / `https:` prefix that can never appear here.
        if path_ref.startswith("//") or "://" in path_ref:
            continue

        resolved, status = _resolve(path_ref, index)
        line_no = text.count("\n", 0, m.start()) + 1
        where = f"{md_path.relative_to(root)}:{line_no}"

        if status == "missing":
            # Many docs cite files in sibling repos / submodules. Warn, don't fail.
            warnings.append(
                f"{where}: reference {path_ref}:{start}"
                f"{'-' + end_str if end_str else ''} — file not found in repo"
            )
            continue

        if status == "ambiguous":
            warnings.append(
                f"{where}: reference {path_ref}:{start}"
                f"{'-' + end_str if end_str else ''} — ambiguous (multiple matches)"
            )
            continue

        assert resolved is not None
        lines = _file_line_count(resolved)
        if lines == 0:
            warnings.append(f"{where}: reference {path_ref} — file empty or unreadable")
            continue

        if start < 1 or start > lines:
            errors.append(
                f"{where}: {path_ref}:{start}"
                f"{'-' + end_str if end_str else ''} — start line {start} "
                f"out of range (file has {lines} lines)"
            )
        elif end < start:
            errors.append(
                f"{where}: {path_ref}:{start}-{end} — inverted range "
                f"(end {end} < start {start})"
            )
        elif end > lines:
            errors.append(
                f"{where}: {path_ref}:{start}-{end} — end line {end} "
                f"out of range (file has {lines} lines)"
            )

    return errors, warnings


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--docs-dir",
        default="docs",
        help="Directory to scan (default: docs).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on warnings too (missing / ambiguous references).",
    )
    args = parser.parse_args(argv)

    root = _repo_root(Path.cwd())
    docs_dir = (root / args.docs_dir).resolve()
    if not docs_dir.is_dir():
        print(f"docs directory not found: {docs_dir}", file=sys.stderr)
        return 2

    index = _index_repo_files(root)

    all_errors: List[str] = []
    all_warnings: List[str] = []
    scanned = 0

    for md in sorted(docs_dir.rglob("*.md")):
        scanned += 1
        errs, warns = _check_doc(md, index, root)
        all_errors.extend(errs)
        all_warnings.extend(warns)

    print(f"Scanned {scanned} markdown file(s) under {docs_dir.relative_to(root)}")

    if all_warnings:
        print("\nWarnings:")
        for w in all_warnings:
            print(f"  W {w}")

    if all_errors:
        print("\nErrors:")
        for e in all_errors:
            print(f"  E {e}")
        print(f"\nFAIL: {len(all_errors)} code-reference drift issue(s) detected")
        return 1

    if args.strict and all_warnings:
        print(f"\nFAIL (strict): {len(all_warnings)} warning(s) treated as errors")
        return 1

    print("OK: no code-reference drift detected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
