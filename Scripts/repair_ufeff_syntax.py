"""Repair U+FEFF (BOM / zero-width no-break space) syntax failures.

Mechanical repair for files in the estate gap register whose only compile
failure is 'invalid non-printable character U+FEFF': detect the real encoding,
strip every U+FEFF, rewrite as clean UTF-8 (no BOM), then re-verify with
compile(). Files that still fail are reported unresolved — never force-written.

Usage: python Scripts/repair_ufeff_syntax.py [--dry-run]
"""

import json
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DRY = "--dry-run" in sys.argv


def decode_bytes(raw):
    """Return text decoded with the right codec for the file's real encoding."""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace")


def compiles(src, name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            compile(src, name, "exec")
            return True, None
        except SyntaxError as exc:
            return False, f"SyntaxError: {exc.msg} line {exc.lineno}"


def repair(path):
    full = os.path.join(ROOT, path)
    try:
        raw = open(full, "rb").read()
    except OSError as exc:
        return path, "unreadable", str(exc)
    text = decode_bytes(raw)
    stripped = text.replace("\ufeff", "")
    ok, err = compiles(stripped, path)
    if not ok:
        return path, "unresolved", err
    needs_write = stripped.encode("utf-8") != raw  # UTF-16 -> UTF-8 rewrites too
    if needs_write and not DRY:
        try:
            with open(full, "w", encoding="utf-8", newline="") as f:
                f.write(stripped)
        except OSError as exc:
            return path, "write-failed", str(exc)
    return path, ("repaired" if needs_write else "already-clean"), \
        f"removed {text.count(chr(0xFEFF))} U+FEFF"


def main():
    gaps = json.load(open(os.path.join(ROOT, "estate", "estate_gap_register.json")))
    targets = sorted({
        d["file"]
        for i in gaps["items"] if i["gap"] == "syntax-error"
        for d in i.get("detail", [])
        if "U+FEFF" in d["error"]
    })
    print(f"targets: {len(targets)} (dry-run={DRY})")
    results = {}
    with ThreadPoolExecutor(max_workers=50) as pool:
        for path, status, detail in pool.map(repair, targets):
            results[path] = {"status": status, "detail": detail}
    from collections import Counter
    print(json.dumps(Counter(v["status"] for v in results.values()), indent=1))
    unresolved = {k: v for k, v in results.items()
                  if v["status"] not in ("repaired", "already-clean")}
    if unresolved:
        print("unresolved sample:", list(unresolved.items())[:10])
    out = os.path.join(ROOT, "estate", "remediation_ufeff_repair.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"dryRun": DRY, "targets": len(targets),
                   "results": results}, f, indent=1)
    print("report:", out)


if __name__ == "__main__":
    main()
