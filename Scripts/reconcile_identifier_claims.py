"""Reconcile stored identifier claims against the registries. Dry-run by default.

``ncd_issuances`` and ``tbill_issuances`` carry boolean columns asserting that
their identifiers were validated and registered — ``cusip_valid``, ``isin_valid``,
``isin_validated``, ``anna_registered``, ``sovereign_certified``,
``globally_searchable``. Nothing external ever set them; our own code did.

Measured 2026-09-08 against OpenFIGI::

    ncd_issuances    225 rows, all six-ish flags TRUE, 225 unknown to the registry
    tbill_issuances  213 rows, all six flags TRUE,     213 unknown to the registry

This tool re-measures and reports the drift. With ``--apply`` it writes the
measured truth back.

Two rules it will not break:

* A flag is only ever set TRUE when the registry positively confirmed that
  identifier in this run. Confirmation is never inferred from a stored value.
* If the registry is unreachable the run ABORTS without writing. An outage must
  not be able to mark an entire register false, which is the mirror of the
  failure that produced these flags in the first place.

Identifiers themselves are never modified — only the claims made about them.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Iterable

OPENFIGI_URL = "https://api.openfigi.com/v3/mapping"
CONFIRMATION = "CORRECT IDENTIFIER CLAIMS"

# Columns that assert an external validation these rows never received.
CLAIM_COLUMNS = {
    "ncd_issuances": ("cusip_valid", "isin_valid", "isin_validated"),
    "tbill_issuances": (
        "cusip_valid",
        "isin_valid",
        "isin_validated",
        "anna_registered",
        "sovereign_certified",
        "globally_searchable",
    ),
}


class RegistryUnavailable(RuntimeError):
    """Raised when the registry could not be consulted. Never a verdict."""


def _batch_size() -> int:
    return 100 if os.environ.get("KORE_OPENFIGI_API_KEY", "").strip() else 10


def _pause_s() -> float:
    return 0.5 if os.environ.get("KORE_OPENFIGI_API_KEY", "").strip() else 2.6


def _post(jobs: list[dict]) -> list[dict]:
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("KORE_OPENFIGI_API_KEY", "").strip()
    if api_key:
        headers["X-OPENFIGI-APIKEY"] = api_key
    request = urllib.request.Request(
        OPENFIGI_URL, data=json.dumps(jobs).encode(), headers=headers
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status != 200:
                    raise RegistryUnavailable(f"registry HTTP {response.status}")
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 3:
                time.sleep(8 * (attempt + 1))
                continue
            raise RegistryUnavailable(f"registry HTTP {exc.code}") from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise RegistryUnavailable(f"registry unreachable: {exc}") from exc
        except (ValueError, TypeError) as exc:
            raise RegistryUnavailable("registry returned an unparseable body") from exc
    raise RegistryUnavailable("registry retries exhausted")


def confirm_known(pairs: Iterable[tuple[str, str]]) -> dict[tuple[str, str], bool]:
    """Map (kind, value) -> confirmed present in reference data."""
    id_type = {"ISIN": "ID_ISIN", "CUSIP": "ID_CUSIP"}
    unique = sorted({(k, v.strip().upper()) for k, v in pairs if (v or "").strip()})
    confirmed: dict[tuple[str, str], bool] = {}
    size = _batch_size()
    for start in range(0, len(unique), size):
        chunk = unique[start : start + size]
        results = _post([{"idType": id_type[k], "idValue": v} for k, v in chunk])
        if len(results) != len(chunk):
            raise RegistryUnavailable("registry returned a mismatched batch")
        for pair, result in zip(chunk, results):
            confirmed[pair] = bool(isinstance(result, dict) and result.get("data"))
        if start + size < len(unique):
            time.sleep(_pause_s())
    return confirmed


def _connect():
    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    sys.path.insert(0, "/app")
    from pcr.config import Settings
    from pcr.pg_source import _normalize_conn

    args = _normalize_conn(Settings().pg_connection_string)
    return (
        _sql_connect(**args, connect_timeout=30)
        if isinstance(args, dict)
        else _sql_connect(args, connect_timeout=30)
    )


def reconcile(apply: bool, confirmation: str | None) -> int:
    if apply and confirmation != CONFIRMATION:
        print(f"refusing to write without --confirm {CONFIRMATION!r}")
        return 2

    connection = _connect()
    total_corrected = 0
    with connection:
        for table, columns in CLAIM_COLUMNS.items():
            with connection.cursor() as cur:
                cur.execute(f"SELECT id, isin, cusip FROM public.{table}")
                rows = cur.fetchall()

            pairs: list[tuple[str, str]] = []
            for _, isin, cusip in rows:
                pairs.append(("ISIN", (isin or "").strip().upper()))
                pairs.append(("CUSIP", (cusip or "").strip().upper()))

            # Raises on any registry problem, before a single row is written.
            confirmed = confirm_known(pairs)

            corrections = []
            for row_id, isin, cusip in rows:
                isin_ok = confirmed.get(("ISIN", (isin or "").strip().upper()), False)
                cusip_ok = confirmed.get(
                    ("CUSIP", (cusip or "").strip().upper()), False
                )
                truth = {
                    "isin_valid": isin_ok,
                    "isin_validated": isin_ok,
                    "cusip_valid": cusip_ok,
                    # Presence in reference data is not agency registration, and
                    # neither is it a certification we are entitled to assert.
                    "anna_registered": False,
                    "sovereign_certified": False,
                    "globally_searchable": isin_ok or cusip_ok,
                }
                corrections.append((row_id, {c: truth[c] for c in columns}))

            claimed_true = sum(
                1 for _, values in corrections if not all(values.values())
            )
            print(
                f"{table}: {len(rows)} rows, {claimed_true} carry at least one false claim"
            )

            if not apply:
                continue

            with connection.cursor() as cur:
                assignments = ", ".join(f'"{c}" = %s' for c in columns)
                for row_id, values in corrections:
                    cur.execute(
                        f"UPDATE public.{table} SET {assignments} WHERE id = %s",
                        [values[c] for c in columns] + [row_id],
                    )
            total_corrected += len(corrections)

    print("applied" if apply else "dry run — nothing written")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the measured truth")
    parser.add_argument("--confirm", help=f"required with --apply: {CONFIRMATION!r}")
    args = parser.parse_args(argv)
    try:
        return reconcile(args.apply, args.confirm)
    except RegistryUnavailable as exc:
        print(f"ABORTED, nothing written: {exc}")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
