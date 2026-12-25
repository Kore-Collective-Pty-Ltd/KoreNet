#!/usr/bin/env python3
"""Verify Deutsche vault rows in KoreNetProd (Azure SQL, [fabric] schema).

Ported off the retired Python pg driver in the PostgreSQL retirement (epic #7978): reads through
Scripts/_sql_env (pyodbc), binds with '?' markers, and keeps monetary values
as exact decimals end to end. Read-only: the transaction is rolled back, never
committed.
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts"))

VAULT_ID = "KORE-USDT-VAULT-20B-DEUTSCHE"


def _load_conn(env=None) -> str:
    import _sql_env

    cs = _sql_env.try_sql_connection_string(env)
    if not cs:
        print(
            "error: no Azure SQL connection string available in the environment",
            file=sys.stderr,
        )
        raise SystemExit(2)
    parts = {}
    for segment in cs.split(";"):
        if "=" in segment:
            key, value = segment.split("=", 1)
            parts[key.strip().lower()] = value.strip()
    if "host" in parts or "username" in parts:
        print(
            "error: refusing Host/Username-style connection string - a SQL Server "
            "connstring (Server=...;Database=...) is required",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return cs


def main() -> int:
    import _sql_env

    conn = _sql_env.connect(_load_conn())
    cur = conn.cursor()
    cur.execute(
        "SELECT [Id], [Currency], [Balance] FROM [fabric].[Vaults] WHERE [Id] = ?",
        (VAULT_ID,),
    )
    vault = cur.fetchone()
    cur.execute(
        "SELECT [VaultId], [Currency], [AvailableBalance] FROM [fabric].[VaultBalances] WHERE [VaultId] = ?",
        (VAULT_ID,),
    )
    balance = cur.fetchone()
    # read-only verifier: never commit; release the transaction with rollback.
    conn.rollback()
    conn.close()

    def _exact(value) -> str:
        return str(value if isinstance(value, Decimal) else Decimal(str(value)))

    out = {
        "vaultId": VAULT_ID,
        "vaultsRow": (
            {"id": vault[0], "currency": vault[1], "balance": _exact(vault[2])}
            if vault
            else None
        ),
        "vaultBalancesRow": (
            {
                "vaultId": balance[0],
                "currency": balance[1],
                "available": _exact(balance[2]),
            }
            if balance
            else None
        ),
        "usdtGte10000": bool(
            balance
            and balance[1] == "USDT"
            and Decimal(str(balance[2])) >= Decimal("10000")
        ),
    }
    print(json.dumps(out, indent=2))
    return 0 if out["usdtGte10000"] else 1


if __name__ == "__main__":
    sys.exit(main())
