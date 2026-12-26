import decimal
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).
# T-SQL sorts NULLs first ascending / last descending, matching DESC NULLS LAST.


def ser(v):
    if isinstance(v, decimal.Decimal):
        return str(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def q():
    conn = connect(timeout=30)
    try:
        tables = conn.fetch(
            "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='crm' AND TABLE_NAME LIKE 'crm[_]%' ORDER BY TABLE_NAME"
        )
        print("TABLES:", [r["table_name"] for r in tables])
        try:
            cols = conn.fetch(
                "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_nostro_accounts' ORDER BY ORDINAL_POSITION"
            )
            print("NOSTRO COLS:", [r["column_name"] for r in cols])
            rows = conn.fetch(
                "SELECT TOP (5) * FROM [crm].[crm_nostro_accounts] ORDER BY balance DESC"
            )
            for r in rows:
                print(json.dumps({k: ser(v) for k, v in dict(r).items()}))
        except Exception as e:
            print("nostro:", e)
        try:
            cols = conn.fetch(
                "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_liquidity_positions' ORDER BY ORDINAL_POSITION"
            )
            print("LIQ COLS:", [r["column_name"] for r in cols])
            rows = conn.fetch(
                "SELECT TOP (10) currency, position_type, nostro_balance, vostro_balance, available_credit FROM [crm].[crm_liquidity_positions] ORDER BY nostro_balance DESC"
            )
            for r in rows:
                print(json.dumps({k: ser(v) for k, v in dict(r).items()}))
        except Exception as e:
            print("liq:", e)
    finally:
        conn.close()


q()
