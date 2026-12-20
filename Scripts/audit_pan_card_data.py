#!/usr/bin/env python3
"""PCI-scope guard: no file may carry a real-looking payment card number.

Detection: 13-19 digit runs are extracted with ripgrep, then kept only when
they pass the Luhn check AND sit near card context (card_number/pan/cvv/expiry/
brand/bin). Requiring context is deliberate: a bare issuer-prefix match alone
flags ~10% of random Luhn-valid data (economic series etc.) - context is what
makes a number a PAN. All-zero runs and standard test fixtures are excluded.

--baseline <path> carries the burn-down list: files leave it by redaction or
deletion, never by addition. CI fails on any NEW offender. --json emits a
masked manifest (BIN+last4 only) for the redaction runbook.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(os.environ.get("PAN_SCAN_ROOT", ".")).resolve()

CARD_CONTEXT = re.compile(
    r"card[_\s-]?(number|num|no|pan|type|holder|brand|network|scheme)"
    r"|\bcvv\b|\bcvc\b|\bexpiry|\bexp_date|\"pan\"|'pan'|\bbin\b.{0,10}[:=]",
    re.IGNORECASE,
)
ISSUER_PREFIX = re.compile(r"^(4\d{5}|5[1-5]\d{4}|2[2-7]\d{4}|3[47]\d{4}|6011|65\d{4})")
TEST_FIXTURES = {
    "4111111111111111",
    "4242424242424242",
    "5555555555554444",
    "4000000000000002",
    "4000000000000000",
}
_GLOBS = [
    "--glob",
    "*.py",
    "--glob",
    "*.json",
    "--glob",
    "*.txt",
    "--glob",
    "*.md",
    "--glob",
    "*.ts",
    "--glob",
    "*.tsx",
    "--glob",
    "*.cs",
    "--glob",
    "*.yaml",
    "--glob",
    "*.yml",
    "--glob",
    "*.sql",
    "--glob",
    "*.js",
    "--glob",
    "*.csv",
    "--glob",
    "*.ps1",
    "--glob",
    "*.sh",
    "--glob",
    "*.env",
    "--glob",
    "!node_modules/**",
    "--glob",
    "!docs/**",
    "--glob",
    "!bin/**",
    "--glob",
    "!obj/**",
    "--glob",
    "!dist/**",
    "--glob",
    "!*.pdf",
    "--glob",
    "!.devin-tmp/**",
    "--glob",
    "!_kapi-ctx/**",
    "--glob",
    "!AFRA_GLOBAL/**",
]
_SELF = {"audit_pan_card_data.py"}


def _luhn(n: str) -> bool:
    s, alt = 0, False
    for d in reversed(n):
        x = int(d)
        if alt:
            x *= 2
            x = x - 9 if x > 9 else x
        s += x
        alt = not alt
    return s % 10 == 0


def _candidates() -> dict[str, set[str]]:
    """file -> 13-19 digit runs (ripgrep extraction)."""
    r = subprocess.run(
        ["rg", "-o", "--no-messages", *_GLOBS, r"\b\d{13,19}\b", "."],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    cands: dict[str, set[str]] = {}
    for line in r.stdout.splitlines():
        if ":" not in line:
            continue
        f, num = line.rsplit(":", 1)
        num = num.strip()
        if num.isdigit():
            cands.setdefault(f, set()).add(num)
    return cands


def offenders() -> dict[str, list[str]]:
    found: dict[str, set[str]] = {}
    for rel, nums in _candidates().items():
        if Path(rel).name in _SELF:
            continue
        path = REPO_ROOT / rel
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for n in nums:
            if n in TEST_FIXTURES or set(n) == {"0"} or not _luhn(n):
                continue
            i = text.find(n)
            while i >= 0:
                if CARD_CONTEXT.search(text[max(0, i - 160) : i + len(n) + 160]):
                    found.setdefault(rel.replace(os.sep, "/"), set()).add(n)
                    break
                i = text.find(n, i + 1)
    return {k: sorted(v) for k, v in sorted(found.items())}


def main() -> int:
    baseline: list[str] = []
    if "--baseline" in sys.argv:
        bp = Path(sys.argv[sys.argv.index("--baseline") + 1])
        if bp.exists():
            baseline = json.loads(bp.read_text()).get("unremediated_files", [])
    found = offenders()
    if "--json" in sys.argv:
        out = {f: [n[:6] + "***" + n[-4:] for n in nums] for f, nums in found.items()}
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0
    new = sorted(set(found) - set(baseline))
    stale = sorted(set(baseline) - set(found))
    fail = False
    if new:
        fail = True
        print(
            "FAIL new card-data offenders (fix by redaction/deletion, never by listing):"
        )
        for f in new:
            print(f"  {f}: {[n[:6]+'***'+n[-4:] for n in found[f]]}")
    if stale:
        print(
            "NOTE burn-down entries no longer offending - remove them from pan_baseline.json:"
        )
        for f in stale:
            print(f"  {f}")
    print(
        f"scan: {len(found)} offending files ({len(baseline)} in baseline, {len(new)} new)"
    )
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
