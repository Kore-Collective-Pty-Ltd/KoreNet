"""CLI verifier for the KoreNet Bank Root RACI configuration.

Implements verificationCommand.expectedResult from
config/governance/korenet-bank-root-raci.json.

Usage:
    python governance/bank-root/verify_bank_root_raci.py [path-to-raci.json]

Exit code 0 when every expected result holds, 1 otherwise.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bank_root_raci import (  # noqa: E402
    BankRootRac,
    RacConfigError,
    load_raci,
    validate_raci,
    verification_result,
)


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else None
    try:
        cfg = load_raci(path)
    except RacConfigError as exc:
        print(json.dumps({"raciLoaded": False, "error": str(exc)}, indent=2))
        return 1

    errors = validate_raci(cfg)
    if errors:
        print(json.dumps({"raciLoaded": False, "validationErrors": errors}, indent=2))
        return 1

    rac = BankRootRac(cfg)
    actual = verification_result(rac)
    expected = (cfg.get("verificationCommand") or {}).get("expectedResult") or {}

    mismatches = {
        k: {"expected": v, "actual": actual.get(k)}
        for k, v in expected.items()
        if actual.get(k) != v
    }

    print(json.dumps({"actual": actual, "expected": expected, "mismatches": mismatches}, indent=2))
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
