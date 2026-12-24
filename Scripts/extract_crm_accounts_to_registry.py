"""Extract CRM bank accounts -> bank-ledger registry config.

Reads the CRM SQL Server ``crm_accounts`` table (joined with beneficiaries and
bank entities) and emits a JSON array suitable for the puller's
``CRM_ACCOUNTS_JSON`` ConfigMap entry, which the account registry merges in.

Connection string is taken from ``--dsn`` or the ``KORENET_CRM_CONNECTION``
env var (sourced from Key Vault in production), falling back to the standard
``_sql_env`` resolution chain. **No credential is hardcoded here.** The query is
strictly read-only (a single SELECT); this script never writes to the CRM.

Usage
-----
    export KORENET_CRM_CONNECTION="Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=korenet_crm;..."
    python Scripts/extract_crm_accounts_to_registry.py            # -> stdout JSON
    python Scripts/extract_crm_accounts_to_registry.py -o crm_accounts.json
    python Scripts/extract_crm_accounts_to_registry.py --status ACTIVE --min-len 6

The output array can be set as the ``CRM_ACCOUNTS_JSON`` ConfigMap value:
    kubectl create configmap bank-ledger-puller-config -n korenet \
        --from-literal=CRM_ACCOUNTS_JSON="$(cat crm_accounts.json)" \
        --dry-run=client -o yaml | kubectl apply -f -
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      sql_errors as _sql_errors)  # noqa: E402

# A real account number / IBAN looks like digits (optionally with a country IBAN
# prefix). Used only to flag likely-synthetic or empty rows in the summary; the
# rows are still emitted so the operator decides.
_DIGITS = re.compile(r"^[A-Z0-9]{4,34}$")

_QUERY = """
SELECT
    a.account_number,
    a.iban,
    a.currency,
    a.bic            AS account_bic,
    a.account_type,
    a.status,
    a.is_primary,
    b.name           AS beneficiary,
    b.bic            AS beneficiary_bic,
    be.name          AS bank_name,
    be.swift_bic     AS bank_bic,
    be.country       AS bank_country
FROM crm_accounts a
LEFT JOIN crm_beneficiaries b  ON a.beneficiary_id = b.id
LEFT JOIN crm_bank_entities be ON a.bank_entity_id = be.id
"""


def _dsn(arg_dsn: str | None) -> str:
    try:
        return _sql_connstr(arg_dsn or "KORENET_CRM_CONNECTION")
    except RuntimeError:
        raise SystemExit(
            "CRM connection string required: pass --dsn or set "
            "KORENET_CRM_CONNECTION (sourced from Key Vault) or one of the "
            "standard SQL connection env vars. No credential is hardcoded."
        )


def _row_to_entry(row: dict) -> dict:
    account = (row.get("account_number") or "").strip()
    iban = (row.get("iban") or "").strip()
    bic = (row.get("account_bic") or row.get("bank_bic") or row.get("beneficiary_bic") or "").strip()
    holder = (row.get("beneficiary") or "").strip()
    currency = (row.get("currency") or "ZAR").strip() or "ZAR"
    country = (row.get("bank_country") or (bic[:2] if len(bic) >= 2 else "ZA")).strip()
    return {
        "holder": holder,
        "bank": (row.get("bank_name") or "").strip(),
        "bic": bic.upper(),
        "country": country.upper(),
        "currency": currency.upper(),
        "account": account,
        "iban": iban,
        "rail": "OPEN_BANKING_SA" if country.upper() == "ZA" else "",
        # credential_secret intentionally blank — wire per-bank KV secret separately.
    }


def _extract(connstr: str, status: str | None) -> list[dict]:
    conn = _sql_connect(connstr)
    try:
        cur = conn.dict_cursor()
        sql = _QUERY
        args: list = []
        if status:
            sql += " WHERE a.status = ?"
            args.append(status)
        sql += (
            " ORDER BY CASE WHEN be.name IS NULL THEN 1 ELSE 0 END, be.name,"
            " CASE WHEN b.name IS NULL THEN 1 ELSE 0 END, b.name"
        )
        cur.execute(sql, tuple(args) if args else None)
        rows = cur.fetchall()
    finally:
        conn.close()
    return [_row_to_entry(dict(r)) for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract CRM accounts -> ledger registry JSON")
    ap.add_argument("--dsn", default=None, help="CRM SQL connection string (else KORENET_CRM_CONNECTION)")
    ap.add_argument("--status", default="ACTIVE", help="filter crm_accounts.status (default ACTIVE; '' for all)")
    ap.add_argument("--min-len", type=int, default=4, help="drop accounts whose id is shorter than this")
    ap.add_argument("-o", "--output", default=None, help="write JSON array to file (else stdout)")
    args = ap.parse_args()

    dsn = _dsn(args.dsn)
    status = args.status or None
    entries = _extract(dsn, status)

    kept: list[dict] = []
    dropped_empty = 0
    for e in entries:
        acct_id = e["account"] or e["iban"]
        if not acct_id or len(acct_id) < args.min_len:
            dropped_empty += 1
            continue
        kept.append(e)

    payload = json.dumps(kept, separators=(",", ":"), ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(payload)
        print(
            f"wrote {len(kept)} accounts to {args.output} "
            f"(dropped {dropped_empty} empty/short)",
            file=sys.stderr,
        )
    else:
        print(payload)
        print(
            f"# {len(kept)} accounts ({dropped_empty} dropped empty/short)",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
