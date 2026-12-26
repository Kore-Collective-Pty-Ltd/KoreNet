"""Extract CRM bank accounts -> bank-ledger registry config.

Reads the CRM ``crm.crm_accounts`` table on Azure SQL (joined with beneficiaries
and bank entities) and emits a JSON array suitable for the puller's
``CRM_ACCOUNTS_JSON`` ConfigMap entry, which the account registry merges in.

The connection string is taken from ``--dsn`` or the
``KORENET_CRM_SQL_CONNECTION_STRING`` env var, else the shared
``Scripts/_sql_env.py`` resolution (``KORENET_SQL_CONNECTION_STRING`` ...;
sourced from Key Vault in production). **No credential is hardcoded here.** The query is
strictly read-only (a single SELECT); this script never writes to the CRM.

Usage
-----
    export KORENET_SQL_CONNECTION_STRING="Server=tcp:<server>.database.windows.net,1433;Database=<db>;Authentication=Active Directory Default;Encrypt=yes"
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
import asyncio
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402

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
FROM crm.crm_accounts a
LEFT JOIN crm.crm_beneficiaries b  ON a.beneficiary_id = b.id
LEFT JOIN crm.crm_bank_entities be ON a.bank_entity_id = be.id
"""


def _dsn(arg_dsn: str | None) -> str:
    dsn = (
        arg_dsn
        or os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING")
        or try_sql_connection_string()
        or ""
    ).strip()
    if not dsn:
        raise SystemExit(
            "CRM connection string required: pass --dsn or set "
            "KORENET_CRM_SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING "
            "(sourced from Key Vault). No credential is hardcoded."
        )
    return dsn


def _row_to_entry(row: dict) -> dict:
    account = (row.get("account_number") or "").strip()
    iban = (row.get("iban") or "").strip()
    bic = (
        row.get("account_bic")
        or row.get("bank_bic")
        or row.get("beneficiary_bic")
        or ""
    ).strip()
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


async def _extract(dsn: str, status: str | None) -> list[dict]:
    conn = sql_connect(dsn, timeout=30)
    try:
        sql = _QUERY
        args: list = []
        if status:
            sql += " WHERE a.status = ?"
            args.append(status)
        # Sort NULL names after non-NULL names (T-SQL sorts NULL first by default).
        sql += (
            " ORDER BY CASE WHEN be.name IS NULL THEN 1 ELSE 0 END, be.name,"
            " CASE WHEN b.name IS NULL THEN 1 ELSE 0 END, b.name"
        )
        rows = conn.fetch(sql, *args)
    finally:
        conn.close()
    return [_row_to_entry(dict(r)) for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Extract CRM accounts -> ledger registry JSON"
    )
    ap.add_argument(
        "--dsn",
        default=None,
        help="CRM Azure SQL connection string (else KORENET_CRM_SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING)",
    )
    ap.add_argument(
        "--status",
        default="ACTIVE",
        help="filter crm_accounts.status (default ACTIVE; '' for all)",
    )
    ap.add_argument(
        "--min-len",
        type=int,
        default=4,
        help="drop accounts whose id is shorter than this",
    )
    ap.add_argument(
        "-o", "--output", default=None, help="write JSON array to file (else stdout)"
    )
    args = ap.parse_args()

    dsn = _dsn(args.dsn)
    status = args.status or None
    entries = asyncio.run(_extract(dsn, status))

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
