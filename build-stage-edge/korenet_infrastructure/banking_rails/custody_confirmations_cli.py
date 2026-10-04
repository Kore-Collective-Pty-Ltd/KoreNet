"""CLI: build a KORE_CUSTODY_CONFIRMATIONS file from live CSD lookups.

Bridges the custody-confirmation connector (live external-CSD registration
lookup) to the custody guard (services/shared/custody_registration_guard.py):
only ISINs a CSD affirmatively confirms are written; unregistered ISINs are
omitted so the guard stays fail-closed for them. Configuration / auth / transport
errors abort the whole run (fail-closed) — a partial or fabricated file is never
written.

Usage:
    python -m banking_rails.custody_confirmations_cli \
        --requests requests.json --out confirmations.json

``requests.json`` is either:
  * a JSON object mapping "<SYSTEM>:<ISIN>" -> "<ISIN>", or
  * a JSON array of {"system": "CLEARSTREAM", "isin": "XS..."} objects.

The connector reads its endpoint + credentials from the environment (see
custody_confirmation_connector). Point KORE_CUSTODY_CONFIRMATIONS_FILE at the
``--out`` path so guarded generators run against genuinely attested data.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict

try:
    from .custody_confirmation_connector import (
        CustodyConfirmationError,
        build_custody_confirmations,
    )
except ImportError:  # pragma: no cover - direct-script execution
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from banking_rails.custody_confirmation_connector import (
        CustodyConfirmationError,
        build_custody_confirmations,
    )


def _load_requests(path: str) -> Dict[str, str]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()}
    if isinstance(data, list):
        out: Dict[str, str] = {}
        for item in data:
            system = str(item["system"]).strip().upper()
            isin = str(item["isin"]).strip()
            out[f"{system}:{isin}"] = isin
        return out
    raise ValueError("requests file must be a JSON object or array")


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(
        prog="custody_confirmations_cli",
        description="Build a KORE_CUSTODY_CONFIRMATIONS file from live CSD lookups.",
    )
    parser.add_argument("--requests", required=True, help="path to requests JSON")
    parser.add_argument(
        "--out", required=True, help="path to write the confirmations JSON"
    )
    args = parser.parse_args(argv)

    requests = _load_requests(args.requests)
    if not requests:
        print("no requests to process", file=sys.stderr)
        return 2

    try:
        confirmations = build_custody_confirmations(requests)
    except CustodyConfirmationError as exc:
        # Fail-closed: never write a partial/fabricated file on a config/transport error.
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        return 1

    tmp = f"{args.out}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(confirmations, fh, indent=2, sort_keys=True)
    os.replace(tmp, args.out)

    confirmed = len(confirmations)
    total = len(requests)
    print(
        json.dumps(
            {
                "requested": total,
                "confirmed": confirmed,
                "unconfirmed": total - confirmed,
                "out": args.out,
                "keys": sorted(confirmations.keys()),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
