"""The per-bank krptTriggers vocabulary is not the KRPT escalation registry.

39 bank profiles declare a `krptTriggers` list of compliance risk conditions
(PEP_TRANSACTION, SANCTIONS_NEAR_MATCH, CTR_THRESHOLD). The Sentinel KRPT service
loads a different file, config/krpt/triggers.yaml, whose entries are event/action/tier
objects describing escalation state transitions (LEDGER.POSTED, ACK.RECEIVED,
TIMER.NO_RESPONSE). The shared name invites someone to connect them; the shapes are
incompatible and the vocabularies are disjoint.

This pins the separation so a future change has to be deliberate:

  - the two vocabularies stay disjoint
  - the bank list stays a list of plain strings, not escalation objects
  - the KRPT registry keeps the event/action shape the loader expects

Read-only. Run: python Scripts/check_krpt_trigger_vocabularies.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
KRPT_REGISTRY = REPO_ROOT / "config" / "krpt" / "triggers.yaml"

BANK_TRIGGER_BLOCK = re.compile(r"^\s*krptTriggers:\s*\n((?:\s*-\s*.+\n)+)", re.MULTILINE)
REGISTRY_EVENT = re.compile(r"^\s*-\s*event:\s*[\"']?([A-Z0-9_.]+)", re.MULTILINE)

problems: list[str] = []


def tracked(pattern: str) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--", pattern],
        capture_output=True,
        check=True,
    )
    names = result.stdout.decode("utf-8", "surrogateescape").split("\0")
    return [REPO_ROOT / n for n in names if n]


def bank_trigger_values() -> dict[str, set[str]]:
    """Per-bank declared trigger strings, keyed by profile filename."""
    out: dict[str, set[str]] = {}
    for path in tracked("config/banks/*.yaml"):
        if path.name.startswith("_"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        match = BANK_TRIGGER_BLOCK.search(text)
        if not match:
            continue
        values = set()
        for line in match.group(1).splitlines():
            value = line.strip().lstrip("-").strip().strip("\"'")
            if value:
                values.add(value)
        if values:
            out[path.name] = values
    return out


def main() -> int:
    if not KRPT_REGISTRY.is_file():
        print(f"FAIL  KRPT registry missing: {KRPT_REGISTRY}")
        return 1

    registry_text = KRPT_REGISTRY.read_text(encoding="utf-8", errors="replace")
    registry_events = set(REGISTRY_EVENT.findall(registry_text))
    banks = bank_trigger_values()
    declared: set[str] = set()
    for values in banks.values():
        declared |= values

    print(f"  bank profiles declaring krptTriggers : {len(banks)}")
    print(f"  distinct declared values             : {len(declared)}")
    print(f"  KRPT registry events                 : {len(registry_events)}")

    if not registry_events:
        problems.append("KRPT registry parsed zero events - the registry shape changed")

    overlap = declared & registry_events
    if overlap:
        problems.append(
            "bank krptTriggers now share values with the KRPT registry: "
            + ", ".join(sorted(overlap))
            + ". These are separate vocabularies; if they are being unified, that is a "
            "deliberate change and this check should be updated to express the new contract."
        )

    # A bank entry that starts looking like a registry entry means someone began wiring
    # the two together in the bank profile, where nothing will read it.
    for name, values in sorted(banks.items()):
        for value in sorted(values):
            if ":" in value or value.startswith("event"):
                problems.append(
                    f"{name}: krptTriggers entry {value!r} looks like an escalation rule, "
                    "but this list is declarative and no consumer reads it"
                )

    for problem in problems:
        print(f"  FAIL  {problem}")

    if problems:
        print(f"\n  {len(problems)} problem(s).")
        return 1

    print("\n  PASS  vocabularies are disjoint and both keep their expected shape.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
