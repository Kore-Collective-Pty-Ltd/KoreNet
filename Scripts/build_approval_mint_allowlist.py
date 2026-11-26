#!/usr/bin/env python3
"""Regenerate config/runbooks/approval-mint-allowlist.txt.

Source of truth: the runbook registry in config/runbooks/*.yaml.

A runbook is included when its YAML marks it executable/ACTIVE, i.e. any of:
  - status or registrationStatus contains EXECUTABLE or ACTIVE
  - executable: true
and it is NOT excluded by any of:
  - disabledForExecution: true / disabledForExecutionByDefault: true
  - executable: false
  - registrationOnly: true
  - executablePosture starting with "blocked"
  - status/registrationStatus containing DRAFT, SUPERSEDED, DEFERRED,
    PENDING, CANDIDATE, NOT_REGISTERED, or IMPLEMENTATION

The list is intentionally conservative: membership means "eligible to be
considered for an approval-envelope mint", not "approved". Money-moving and
execution-disabled flags are re-checked at mint time by
Scripts/mint_approval_envelope.py against the runbook YAML itself.

Usage: python Scripts/build_approval_mint_allowlist.py
"""
from __future__ import annotations

import glob
import os

import yaml

REGISTRY_GLOB = "config/runbooks/*.yaml"
OUT_PATH = "config/runbooks/approval-mint-allowlist.txt"

BAD_STATUS = (
    "DRAFT",
    "SUPERSEDED",
    "DEFERRED",
    "PENDING",
    "CANDIDATE",
    "NOT_REGISTERED",
    "IMPLEMENTATION",
    "PREPARED",
)


def _walk(o, acc):
    """Collect scalar fields; first (outermost) occurrence wins."""
    if isinstance(o, dict):
        for k, v in o.items():
            acc.setdefault(k.lower(), v)
            _walk(v, acc)
    elif isinstance(o, list):
        for v in o:
            _walk(v, acc)


def _truthy(v) -> bool:
    return v is True or (isinstance(v, str) and v.lower() == "true")


def evaluate(path: str):
    """Return (runbook_id, include, flags) for one registry file."""
    with open(path, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    acc = {}
    _walk(doc, acc)

    rid = acc.get("runbookid")
    if not isinstance(rid, str):
        rid = os.path.splitext(os.path.basename(path))[0]
    rid = rid.strip().upper()
    if not rid.startswith(("RB-", "EPR-")):
        return None

    status = "|".join(
        str(acc.get(k, "")) for k in ("status", "registrationstatus")
    ).upper()
    posture = str(acc.get("executableposture", "")).lower()

    disabled = _truthy(acc.get("disabledforexecution")) or _truthy(
        acc.get("disabledforexecutionbydefault")
    )
    blocked = (
        disabled
        or acc.get("executable") is False
        or acc.get("registrationonly") is True
        or posture.startswith("blocked")
    )
    bad_status = any(b in status for b in BAD_STATUS)
    active = (
        "EXECUTABLE" in status
        or "ACTIVE" in status
        or acc.get("executable") is True
    )

    flags = {
        "disabledForExecution": disabled,
        "movesMoney": _truthy(acc.get("movesmoney")),
    }
    return rid, (active and not blocked and not bad_status), flags


def main() -> int:
    entries = []
    for path in sorted(glob.glob(REGISTRY_GLOB)):
        try:
            result = evaluate(path)
        except Exception as exc:  # fail closed: unparseable files are skipped
            print(f"skip {path}: {exc}")
            continue
        if result and result[1]:
            entries.append(result[0])

    header = (
        "# Approval-envelope mint allowlist for Scripts/mint_approval_envelope.py\n"
        "#\n"
        "# Derived from config/runbooks/*.yaml (the runbook registry): runbooks\n"
        "# marked executable/ACTIVE and not disabledForExecution, not\n"
        "# registrationOnly, not executable:false, not blocked-posture, and not\n"
        "# in a non-active status (DRAFT/SUPERSEDED/DEFERRED/PENDING/CANDIDATE/\n"
        "# NOT_REGISTERED/IMPLEMENTATION). Regenerate with\n"
        "#   python Scripts/build_approval_mint_allowlist.py\n"
        "#\n"
        "# Membership means eligible to REQUEST an approval envelope; it is not\n"
        "# itself an approval. Money-moving runbooks additionally require\n"
        "# --i-understand-money-movement at mint time.\n"
        "#\n"
    )
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header)
        for rid in sorted(set(entries)):
            fh.write(rid + "\n")
    print(f"wrote {len(set(entries))} runbook ids to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
