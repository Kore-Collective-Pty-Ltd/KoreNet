#!/usr/bin/env python3
"""Validate GitHub Actions workflows against the KoreNet runner posture.

Read-only. Enforces the runner posture declared in
``config/fleet/benjii-prime-control-plane-integration.option3.yaml``
(``github.actions.runners.mode``). Owner decision 2026-09-22 changed that mode
from ``self-hosted-only`` to ``github-hosted-default``. The gate is NOT removed:
every job must still declare an explicit, statically-resolvable runner, and any
job retaining a self-hosted runner must be recorded in
``.github/runner-posture-exemptions.yml``. A runner nobody can determine
statically is a runner nobody is governing.

Usage:
    python Scripts/validate_self_hosted_runners.py            # report + exit code
    python Scripts/validate_self_hosted_runners.py --json     # machine-readable

Exit code 0 = compliant, 1 = violations found, 2 = usage/parse error.
This script NEVER mutates workflows; it only reports.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - fail closed on missing dep
    print("ERROR: PyYAML is required (pip install pyyaml)", file=sys.stderr)
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
CONTRACT = (
    REPO_ROOT
    / "config"
    / "fleet"
    / "benjii-prime-control-plane-integration.option3.yaml"
)
EXEMPTIONS_FILE = REPO_ROOT / ".github" / "runner-posture-exemptions.yml"

# GitHub-hosted runner label families. Any of these (as a whole token) means the
# job is NOT on a self-hosted runner and therefore violates the posture.
HOSTED_PATTERN = re.compile(
    r"^(ubuntu|windows|macos|macos-\d+|ubuntu-\d+|windows-\d+)"
    r"(-latest|-\d+\.\d+|-\d+|)$",
    re.IGNORECASE,
)
SELF_HOSTED_TOKEN = "self-hosted"


def _load_required_labels() -> list[str]:
    """Read the required runner labels from the control-plane contract."""
    try:
        contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
        return list(contract["github"]["actions"]["runners"]["labels"])
    except (OSError, KeyError, yaml.YAMLError):
        # Fail closed to the documented default label set.
        return [
            "ubuntu-latest",
        ]


def _load_exemptions() -> set[tuple[str, str]]:
    """Load sanctioned (file, job) exemptions. Missing file = no exemptions."""
    if not EXEMPTIONS_FILE.is_file():
        return set()
    try:
        doc = yaml.safe_load(EXEMPTIONS_FILE.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        # Fail closed: an unparseable exemptions file grants no exemptions.
        return set()
    out: set[tuple[str, str]] = set()
    for entry in doc.get("exemptions", []) or []:
        if isinstance(entry, dict) and entry.get("file") and entry.get("job"):
            path = str(entry["file"]).replace("\\", "/")
            if path.startswith("./"):
                path = path[2:]
            out.add((path, str(entry["job"])))
    return out


def _tokens(runs_on: Any) -> list[str]:
    """Normalise a runs-on value to a flat list of label tokens."""
    if runs_on is None:
        return []
    if isinstance(runs_on, str):
        return [runs_on]
    if isinstance(runs_on, list):
        out: list[str] = []
        for item in runs_on:
            out.extend(_tokens(item))
        return out
    if isinstance(runs_on, dict):
        # runs-on: { group: ..., labels: [...] }
        out = []
        labels = runs_on.get("labels")
        if labels is not None:
            out.extend(_tokens(labels))
        group = runs_on.get("group")
        if isinstance(group, str):
            out.append(group)
        return out
    return [str(runs_on)]


def _classify(runs_on: Any) -> tuple[bool, list[str], list[str]]:
    """Return (compliant, tokens, hosted_tokens) for a runs-on value.

    An expression (``${{ ... }}``) is treated as hosted-suspect if it references
    any hosted label literal, otherwise flagged for manual review.
    """
    tokens = _tokens(runs_on)
    hosted: list[str] = []
    has_self_hosted = False
    has_expression = False
    for tok in tokens:
        low = tok.strip().lower()
        if "${{" in low:
            has_expression = True
            for fam in ("ubuntu-", "windows-", "macos-"):
                if fam in low:
                    hosted.append(tok)
        elif low == SELF_HOSTED_TOKEN:
            has_self_hosted = True
        elif HOSTED_PATTERN.match(low):
            hosted.append(tok)
    if has_expression:
        # Unresolvable runner - cannot be governed statically, never compliant.
        return (False, tokens, [t for t in tokens if "${{" in t.lower()])
    if has_self_hosted:
        # Permitted only where declared; `scan` routes this through exemptions.
        return (
            False,
            tokens,
            [t for t in tokens if t.strip().lower() == SELF_HOSTED_TOKEN],
        )
    return (bool(hosted), tokens, [])


def scan() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Scan all workflows. Return (violations, exempted, parse_errors)."""
    exemptions = _load_exemptions()
    violations: list[dict[str, Any]] = []
    exempted: list[dict[str, Any]] = []
    parse_errors: list[dict[str, Any]] = []
    for wf in sorted(WORKFLOW_DIR.glob("*.y*ml")):
        rel = wf.relative_to(REPO_ROOT).as_posix()
        try:
            doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            parse_errors.append({"file": rel, "error": str(exc)})
            continue
        if not isinstance(doc, dict):
            continue
        jobs = doc.get("jobs")
        if not isinstance(jobs, dict):
            continue
        for job_name, job in jobs.items():
            if not isinstance(job, dict):
                continue
            if "runs-on" not in job:
                # Reusable-workflow callers (uses:) have no runs-on; skip.
                continue
            compliant, tokens, hosted = _classify(job["runs-on"])
            if compliant:
                continue
            record = {
                "file": rel,
                "job": job_name,
                "runs_on": tokens,
                "deviating_or_ambiguous": hosted,
            }
            if (rel, str(job_name)) in exemptions:
                exempted.append(record)
            else:
                violations.append(record)
    return violations, exempted, parse_errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()

    if not WORKFLOW_DIR.is_dir():
        print(f"ERROR: workflow dir not found: {WORKFLOW_DIR}", file=sys.stderr)
        return 2

    required_labels = _load_required_labels()
    violations, exempted, parse_errors = scan()

    if args.json:
        print(
            json.dumps(
                {
                    "posture": "github-hosted-default",
                    "requiredLabels": required_labels,
                    "violations": violations,
                    "exempted": exempted,
                    "parseErrors": parse_errors,
                    "compliant": not violations and not parse_errors,
                },
                indent=2,
            )
        )
        return 1 if (violations or parse_errors) else 0

    print("KoreNet runner posture check (github-hosted-default)")
    print(f"  contract:        {CONTRACT.relative_to(REPO_ROOT).as_posix()}")
    print(f"  required labels: {', '.join(required_labels)}")
    print(f"  workflows dir:   {WORKFLOW_DIR.relative_to(REPO_ROOT).as_posix()}")
    print()

    if exempted:
        print(
            f"EXEMPTED ({len(exempted)}) — sanctioned in runner-posture-exemptions.yml:"
        )
        for e in exempted:
            print(f"  ~ {e['file']} :: job '{e['job']}' runs-on={e['runs_on']}")
        print()

    if parse_errors:
        print(f"PARSE ERRORS ({len(parse_errors)}):")
        for pe in parse_errors:
            print(f"  ! {pe['file']}: {pe['error']}")
        print()

    if not violations:
        print("PASS: every non-exempt job declares an explicit GitHub-hosted runner.")
    else:
        print(f"FAIL: {len(violations)} job(s) deviate from the declared posture:")
        for v in violations:
            print(
                f"  - {v['file']} :: job '{v['job']}' "
                f"runs-on={v['runs_on']} deviating/ambiguous={v['deviating_or_ambiguous']}"
            )

    return 1 if (violations or parse_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
