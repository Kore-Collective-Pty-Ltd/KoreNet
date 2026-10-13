"""Read-only watcher for bank-side acknowledgement of CSRB instructions.

Runs INSIDE the executor pod (has KORENET_SQL_CONNECTION_STRING + psycopg2):

  kubectl --context akskoreneet -n korenet-copilot exec deploy/mcp-runbook-executor -- \
      python3 /work/watch_alloc193_ack.py          # if copied in
  # or:  kubectl exec -i ... -- python3 - < Scripts/watch_alloc193_ack.py

Sweeps settlement.bank_ack / inward_confirmations / inward_statements +
entries for evidence tied to:

  ALLOC-193  ZAR 1.1T -> Ibutho Defence, Standard Bank acct 420929371
             UETR 4e16f4e5-dd90-59e3-a990-a5fee01f07ba
  ALLOC-169-USD  USD 250M -> JPMorgan
             UETR db4c684e-7e4e-5ea8-bd4a-74beea131c5b

READ-ONLY. No writes. Exit 0 = ack found, 2 = no ack yet, 1 = error.
"""

import os
import sys

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

TARGETS = {
    "uetrs": (
        "4e16f4e5-dd90-59e3-a990-a5fee01f07ba",
        "db4c684e-7e4e-5ea8-bd4a-74beea131c5b",
    ),
    "account": "420929371",
    "amount_zar": "1100000000000",
}


def q(cur, sql, params=None):
    cur.execute(sql, params or None)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def main():
    conn = _sql_connect(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))
    cur = conn.cursor()
    found = False

    sections = [
        (
            "settlement.bank_ack (by UETR)",
            "SELECT * FROM settlement.bank_ack WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id) = ANY(?)",
            [list(TARGETS["uetrs"])],
        ),
        (
            "settlement.bank_ack (Standard Bank, last 48h)",
            "SELECT * FROM settlement.bank_ack WHERE created_at > SYSUTCDATETIME() - interval '48 hours' "
            "AND (bank_name ILIKE '%%standard%%' OR swift ILIKE 'SBZA%%')",
            [],
        ),
        (
            "settlement.inward_confirmations (by UETR)",
            "SELECT * FROM settlement.inward_confirmations WHERE TRY_CONVERT(NVARCHAR(MAX), uetr) = ANY(?)",
            [list(TARGETS["uetrs"])],
        ),
        (
            "settlement.inward_confirmations (Standard Bank / acct, last 48h)",
            "SELECT * FROM settlement.inward_confirmations WHERE captured_at > SYSUTCDATETIME() - interval '48 hours' "
            "AND (bank_name ILIKE '%%standard%%' OR swift ILIKE 'SBZA%%' OR bank_reference ILIKE %s)",
            ["%420929371%"],
        ),
        (
            "settlement.inward_statements (acct 420929371)",
            "SELECT id, statement_reference, account, bank_name, swift, closing_balance, "
            "closing_balance_date, currency, captured_at FROM settlement.inward_statements "
            "WHERE account LIKE ? ORDER BY captured_at DESC ",
            ["%420929371%"],
        ),
        (
            "settlement.inward_statement_entries (acct 420929371, R1.1T credits)",
            "SELECT e.* FROM settlement.inward_statement_entries e "
            "JOIN settlement.inward_statements s ON s.id = e.statement_id "
            "WHERE s.account LIKE ? AND e.credit_debit = 'C' "
            "ORDER BY e.created_at DESC ",
            ["%420929371%"],
        ),
        (
            "settlement.settlement_confirmation (by payment UETR)",
            "SELECT * FROM settlement.settlement_confirmation WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id) = ANY(?)",
            [list(TARGETS["uetrs"])],
        ),
        (
            "railsync.canonical_payment (current instruction state)",
            "SELECT kore_id, uetr, currency, expected_gross_amount, classification, "
            "finality_state, rail_sync_state, updated_at FROM railsync.canonical_payment "
            "WHERE TRY_CONVERT(NVARCHAR(MAX), uetr) = ANY(?)",
            [list(TARGETS["uetrs"])],
        ),
    ]

    for title, sql, params in sections:
        rows = q(cur, sql, params)
        print(f"\n=== {title}: {len(rows)} row(s)")
        for r in rows[:10]:
            print(
                "   ",
                {
                    k: str(v)[:80]
                    for k, v in r.items()
                    if k != "raw_payload" and v is not None
                },
            )
        if rows and "canonical_payment" not in title:
            found = True

    cur.close()
    conn.close()
    print("\nRESULT:", "ACK EVIDENCE FOUND" if found else "NO BANK ACK YET")
    sys.exit(0 if found else 2)


if __name__ == "__main__":
    main()
