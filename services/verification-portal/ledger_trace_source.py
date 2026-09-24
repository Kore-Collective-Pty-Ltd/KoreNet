"""Real KoreLedger-backed trace source for the verification portal.

Replaces the previously fabricated `/api/trace/ledger` sample data with live
queries against the canonical KoreLedger API
(`GET /api/KoreLedger/account/{reference}/entries` and `/entry/{reference}`).

Fail-closed: if `KORENET_API_URL` is unset, the ledger API is unreachable, or
authorization is refused, this raises `LedgerSourceUnavailable` and the route
returns a 503 with NO fabricated entries. If the reference has no real ledger
entries, it raises `LedgerEntriesNotFound` (404). It never invents amounts,
accounts, block heights or transaction hashes.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional


class LedgerSourceUnavailable(RuntimeError):
    """The real ledger source is not configured or not reachable."""


class LedgerEntriesNotFound(RuntimeError):
    """The reference has no real ledger entries."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _auth_headers() -> Dict[str, str]:
    headers = {"Accept": "application/json"}
    token = os.getenv("KORENET_API_TOKEN") or os.getenv("KORENET_SERVICE_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_ledger_entries(
    base: Optional[str],
    reference: str,
    *,
    http_get: Callable[..., Any],
    timeout: float = 10.0,
) -> List[Dict[str, Any]]:
    """Fetch real ledger entries for a reference. Fail-closed.

    `http_get` is injectable for testing; production passes `requests.get`.
    """
    if not base:
        raise LedgerSourceUnavailable(
            "KORENET_API_URL is not configured; refusing to return fabricated "
            "ledger data."
        )
    root = base.rstrip("/")
    urls = [
        f"{root}/api/KoreLedger/account/{reference}/entries",
        f"{root}/api/KoreLedger/entry/{reference}",
    ]
    last_err: Optional[Exception] = None
    for url in urls:
        try:
            resp = http_get(url, headers=_auth_headers(), timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - network failure -> fail-closed
            last_err = exc
            continue
        code = getattr(resp, "status_code", None)
        if code in (401, 403):
            raise LedgerSourceUnavailable(
                f"Unauthorized to query the ledger API (HTTP {code})."
            )
        if code == 200:
            try:
                data = resp.json()
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue
            entries = data.get("entries") if isinstance(data, dict) else data
            if isinstance(entries, dict):
                entries = [entries]
            if entries:
                return list(entries)
    if last_err is not None:
        raise LedgerSourceUnavailable(f"Ledger API unreachable: {last_err}")
    return []


def build_ledger_trace(
    reference: str,
    levels: List[str],
    *,
    base: Optional[str] = None,
    http_get: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Build a ledger trace from REAL ledger entries only. Fail-closed."""
    if http_get is None:
        import requests

        http_get = requests.get
    if base is None:
        base = os.getenv("KORENET_API_URL")
    entries = fetch_ledger_entries(base, reference, http_get=http_get)
    if not entries:
        raise LedgerEntriesNotFound(
            f"No real ledger entries found for reference '{reference}'."
        )
    return {
        "success": True,
        "trace_type": "ledger",
        "reference": reference,
        "levels": levels,
        "data_provenance": "korenet-ledger-api",
        "authoritative": True,
        "ledger_entries": entries,
        "timestamp": _utc_now(),
    }
