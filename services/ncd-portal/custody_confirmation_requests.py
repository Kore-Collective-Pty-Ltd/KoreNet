"""Build the custody-confirmation request set for the NCD registry.

Bridges the NCD instrument registry to
``korenet_infrastructure.banking_rails.custody_confirmations_cli``: emits the
``{"<SYSTEM>:<ISIN>": "<ISIN>"}`` request map that the CLI then resolves against
the live external CSD.

Anti-fabrication contract: this module only decides *which instruments to ask
about*. It never emits a confirmation, a reference, or a registration status —
only the CSD lookup may do that. An instrument is asked about solely because it
claims ``include_euroclear``; that claim is an input to the question, never an
answer to it.

Usage:
    python custody_confirmation_requests.py --snapshot snapshot.json --out requests.json
    python custody_confirmation_requests.py --snapshot-url http://host:8080/... --out requests.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from typing import Any, Dict, Iterable, List, Mapping, Tuple

try:
    from identifier_registry import isin_validation_error
except ImportError:  # pragma: no cover - direct-script execution outside /app
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from identifier_registry import isin_validation_error

# Only CSDs the custody guard recognises as external.
SYSTEM = "EUROCLEAR"
_FLAG = "include_euroclear"


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _instruments(snapshot: Any) -> List[Mapping[str, Any]]:
    if isinstance(snapshot, Mapping):
        for key in ("instruments", "records", "items"):
            value = snapshot.get(key)
            if isinstance(value, list):
                return [r for r in value if isinstance(r, Mapping)]
        raise ValueError("snapshot object has no instruments list")
    if isinstance(snapshot, list):
        return [r for r in snapshot if isinstance(r, Mapping)]
    raise ValueError("snapshot must be a JSON object or array")


def build_requests(snapshot: Any) -> Tuple[Dict[str, str], Dict[str, int]]:
    """Return (requests, stats). Instruments with an invalid ISIN are skipped.

    Skipping is safe: an unasked instrument simply has no confirmation, and the
    custody guard already fails closed for anything unconfirmed.
    """
    requests: Dict[str, str] = {}
    stats = {"total": 0, "claimed": 0, "invalid_isin": 0, "requested": 0}
    for record in _instruments(snapshot):
        stats["total"] += 1
        if not _truthy(record.get(_FLAG)):
            continue
        stats["claimed"] += 1
        isin = str(record.get("isin") or "").strip().upper()
        if isin_validation_error(isin):
            stats["invalid_isin"] += 1
            continue
        requests[f"{SYSTEM}:{isin}"] = isin
    stats["requested"] = len(requests)
    return requests, stats


def _read_snapshot(path: str | None, url: str | None, token: str) -> Any:
    if path:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Portal-Migration-Token"] = token
    request = urllib.request.Request(url or "", headers=headers, method="GET")
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="custody_confirmation_requests",
        description="Build a custody-confirmation request map from the NCD registry.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot", help="path to a registry snapshot JSON")
    source.add_argument("--snapshot-url", help="URL of the registry snapshot endpoint")
    parser.add_argument("--out", required=True, help="path to write the request map")
    args = parser.parse_args(list(argv) if argv is not None else None)

    snapshot = _read_snapshot(
        args.snapshot,
        args.snapshot_url,
        os.environ.get("PORTAL_MIGRATION_INTERNAL_TOKEN", "").strip(),
    )
    requests, stats = build_requests(snapshot)
    if not requests:
        print(
            json.dumps({"error": "no confirmable instruments", **stats}),
            file=sys.stderr,
        )
        return 2

    tmp = f"{args.out}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(requests, handle, indent=2, sort_keys=True)
    os.replace(tmp, args.out)
    print(json.dumps({"out": args.out, **stats}, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
