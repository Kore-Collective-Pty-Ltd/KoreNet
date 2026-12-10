#!/usr/bin/env python3
"""Verify Deutsche vault rows in Azure SQL (KoreNetProd, [fabric] schema).

Read-only: two SELECTs, the transaction is rolled back, nothing is written.
PostgreSQL is retired (epic #7978); the connection resolves through
Scripts/_sql_env.py (KORENET_SQL_CONNECTION_STRING first), falling back to the
fabric-data deployment's ConnectionStrings__FabricDb. The connection string is
never printed. Balances are compared as exact Decimals.
"""
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts"))

VAULT_ID = "KORE-USDT-VAULT-20B-DEUTSCHE"
DATABASE = "KoreNetProd"
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
USDT_THRESHOLD = Decimal("10000")


def _load_conn() -> str:
    from _sql_env import try_sql_connection_string

    cs = try_sql_connection_string(SQL_ENV_VAR)
    if not cs:
        cs = subprocess.check_output(
            [
                "kubectl",
                "exec",
                "-n",
                "default",
                "deploy/fabric-data",
                "--",
                "printenv",
                "ConnectionStrings__FabricDb",
            ],
            text=True,
        ).strip()
    if not cs or re.match(r"(?i)^\s*postgres(ql)?://", cs) or re.search(
        r"(?i)(^|;)\s*host\s*=", cs
    ):
        raise SystemExit(
            "FAIL-CLOSED: no Azure SQL connection string resolvable; "
            "PostgreSQL is retired"
        )
    return cs


def main() -> int:
    from _sql_env import connect

    conn = connect(_load_conn(), autocommit=False, timeout=30, database=DATABASE)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT [Id], [Currency], [Balance] FROM [fabric].[Vaults] WHERE [Id] = ?",
            (VAULT_ID,),
        )
        vault = cur.fetchone()
        cur.execute(
            "SELECT [VaultId], [Currency], [AvailableBalance] "
            "FROM [fabric].[VaultBalances] WHERE [VaultId] = ?",
            (VAULT_ID,),
        )
        balance = cur.fetchone()
    finally:
        conn.rollback()
        conn.close()

    out = {
        "vaultId": VAULT_ID,
        "vaultsRow": {"id": vault[0], "currency": vault[1], "balance": str(Decimal(vault[2]))} if vault else None,
        "vaultBalancesRow": {
            "vaultId": balance[0],
            "currency": balance[1],
            "available": str(Decimal(balance[2])),
        }
        if balance
        else None,
        "usdtGte10000": bool(
            balance and balance[1] == "USDT" and Decimal(balance[2]) >= USDT_THRESHOLD
        ),
    }
    print(json.dumps(out, indent=2))
    return 0 if out["usdtGte10000"] else 1


if __name__ == "__main__":
    sys.exit(main())
