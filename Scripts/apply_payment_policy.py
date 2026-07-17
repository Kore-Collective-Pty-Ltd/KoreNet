#!/usr/bin/env python3
"""Back-apply the global KoreNet payment policy to existing payment artifacts.

Applies the same policy enforced going-forward in
``korenet_infrastructure/payment/policy_normalizer.py`` to payment artifacts
already on disk:

  * MT (FIN) messages  -> :71A:OUR, :32A: value date = today, field :86: ensured
  * ISO 20022 pacs.008 -> <ChrgBr>DEBT, <IntrBkSttlmDt> = today, RmtInf kept

Scans ``*.txt``, ``*.fin``, ``*.xml``, ``*.json`` artifacts. JSON files are
walked recursively and any embedded MT/pacs.008 string values are normalized.

Source code (``*.py``) and throwaway build contexts (``.acr``, ``.git``,
virtualenvs, caches) are never touched.

Usage:
    python Scripts/apply_payment_policy.py            # REPORT only (no writes)
    python Scripts/apply_payment_policy.py --apply    # write changes in place
    python Scripts/apply_payment_policy.py --apply --root some/subdir

This tool never alters monetary amounts or currencies.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from korenet_infrastructure.payment import policy_normalizer as P  # noqa: E402

EXCLUDE_DIRS = {
    ".git", ".acr", "node_modules", ".venv", "venv", "env",
    "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "bin", "obj",
}
SCAN_EXTS = {".txt", ".fin", ".xml", ".json", ".mt", ".sta", ".msg"}

_MT_MARK = re.compile(r":32A:\d{6}[A-Z]{3}")
_RE_20 = re.compile(r"^:20:(.+)$", re.MULTILINE)
_RE_70 = re.compile(r"^:70:(.+)$", re.MULTILINE)


def looks_like_mt(text: str) -> bool:
    return ":20:" in text and _MT_MARK.search(text) is not None


def looks_like_pacs(text: str) -> bool:
    return "FIToFICstmrCdtTrf" in text or "<ChrgBr>" in text


def _mt_ref_rmt(text: str) -> tuple[str, str]:
    m20 = _RE_20.search(text)
    m70 = _RE_70.search(text)
    ref = m20.group(1).strip() if m20 else ""
    rmt = m70.group(1).strip() if m70 else ""
    return ref, rmt


def normalize_string(s: str) -> str:
    """Normalize a single string that may be an MT or pacs.008 payload."""
    new = s
    if looks_like_mt(new):
        ref, rmt = _mt_ref_rmt(new)
        new = P.normalize_mt_text(new, reference=ref, remittance=rmt)
    if looks_like_pacs(new):
        new = P.normalize_pacs008_xml(new)
    return new


def _walk_json(obj: Any) -> tuple[Any, int]:
    """Recursively normalize string values inside a JSON structure."""
    changes = 0
    if isinstance(obj, dict):
        for k, v in obj.items():
            nv, c = _walk_json(v)
            obj[k] = nv
            changes += c
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            nv, c = _walk_json(v)
            obj[i] = nv
            changes += c
    elif isinstance(obj, str):
        if looks_like_mt(obj) or looks_like_pacs(obj):
            nv = normalize_string(obj)
            if nv != obj:
                return nv, 1
    return obj, changes


def process_file(path: Path, apply: bool) -> int:
    """Return 1 if the file changed (or would change), else 0."""
    try:
        raw = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return 0

    if path.suffix.lower() == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # Not structured JSON we can safely rewrite; treat as text.
            if not (looks_like_mt(raw) or looks_like_pacs(raw)):
                return 0
            new = normalize_string(raw)
            if new == raw:
                return 0
            if apply:
                path.write_text(new, encoding="utf-8")
            return 1
        new_data, changes = _walk_json(data)
        if changes == 0:
            return 0
        if apply:
            path.write_text(
                json.dumps(new_data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        return 1

    # Plain text / FIN / XML
    if not (looks_like_mt(raw) or looks_like_pacs(raw)):
        return 0
    new = normalize_string(raw)
    if new == raw:
        return 0
    if apply:
        path.write_text(new, encoding="utf-8")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="write changes in place")
    ap.add_argument("--root", default=".", help="root directory to scan")
    args = ap.parse_args()

    root = (Path.cwd() / args.root).resolve()
    scanned = 0
    changed = 0
    changed_paths: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in SCAN_EXTS:
                continue
            p = Path(dirpath) / fn
            scanned += 1
            if process_file(p, args.apply):
                changed += 1
                changed_paths.append(str(p.relative_to(root)))

    mode = "APPLIED" if args.apply else "REPORT (no writes)"
    print(f"=== payment policy back-application: {mode} ===")
    print(f"root: {root}")
    print(f"scanned artifacts: {scanned}")
    print(f"{'changed' if args.apply else 'would change'}: {changed}")
    for rel in changed_paths[:40]:
        print(f"  - {rel}")
    if len(changed_paths) > 40:
        print(f"  ... and {len(changed_paths) - 40} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
