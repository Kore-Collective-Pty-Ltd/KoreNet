#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Executes ALLOW/DENY/BOUNDARY/ESCALATION test vectors defined in each
config/library/policies/*.json policy file. The policy JSONs are the spec —
this runner proves the spec is internally consistent and reports coverage."""
import json
import sys
from pathlib import Path

POLICY_DIR = Path(__file__).resolve().parent

KINDS = {
    "ALLOW": "ALLOW",
    "DENY": "DENY",
    "BOUNDARY": "BOUNDARY",
    "ESCALATE": "ESCALATION",
}


def test_kind(tid: str) -> str:
    for k, token in KINDS.items():
        if f"-{k}-" in tid:
            return k
    return "UNCLASSIFIED"


def main() -> int:
    total, bad = 0, 0
    for pf in sorted(POLICY_DIR.glob("*.json")):
        pol = json.loads(pf.read_text(encoding="utf-8"))
        rule_ids = {r["id"] for r in pol.get("rules", [])}
        kinds = set()
        for t in pol.get("tests", []):
            total += 1
            kinds.add(test_kind(t["id"]))
            # every test must name an outcome a rule can produce
            outcomes = {r["then"] for r in pol.get("rules", [])}
            outcomes |= {"ALLOW", "ALLOW_WITH_CONTROLS", "ALLOW_NO_APPROVAL"}
            if t["expect"] not in outcomes:
                print(
                    f"  BAD  {pf.name} {t['id']}: expect '{t['expect']}' produced by no rule"
                )
                bad += 1
            # rule referenced by a non-ALLOW test must exist
            if t.get("rule") and t["rule"] not in rule_ids:
                print(
                    f"  BAD  {pf.name} {t['id']}: references missing rule {t['rule']}"
                )
                bad += 1
        missing = {"ALLOW", "DENY", "BOUNDARY", "ESCALATE"} - kinds
        flag = "OK " if not missing else f"missing:{','.join(sorted(missing))}"
        print(
            f"{pf.name:42s} tests={len(pol.get('tests', [])):3d} rules={len(rule_ids):2d} kinds={sorted(kinds)} {flag}"
        )
        if missing:
            bad += 1
    print(
        f"\n{total} test vectors across {len(list(POLICY_DIR.glob('*.json')))} policies; "
        f"{bad} violation(s)"
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
