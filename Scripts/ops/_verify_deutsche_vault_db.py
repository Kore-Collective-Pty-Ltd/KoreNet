#!/usr/bin/env python3
"""Verify Deutsche vault rows in korenet_fabric (uses fabric-data connection)."""
import json
import subprocess
import sys
from pathlib import Path

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
VAULT_ID = "KORE-USDT-VAULT-20B-DEUTSCHE"


def _load_conn() -> dict:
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
    parts = {}
    for segment in cs.split(";"):
        if "=" in segment:
            k, v = segment.split("=", 1)
            parts[k.strip().lower()] = v.strip()
    return parts


def main() -> int:
    parts = _load_conn()
    conn = _sql_connect(
        host=parts.get("host"),
        dbname=parts.get("database", "korenet_fabric"),
        user=parts.get("username"),
        password=parts.get("password"),
        port=parts.get("port", "5432"),
        sslmode="require",
    )
    cur = conn.cursor()
    cur.execute(
        'SELECT "Id", "Currency", "Balance" FROM "Vaults" WHERE "Id" = ?',
        (VAULT_ID,),
    )
    vault = cur.fetchone()
    cur.execute(
        'SELECT "VaultId", "Currency", "AvailableBalance" FROM "VaultBalances" WHERE "VaultId" = ?',
        (VAULT_ID,),
    )
    balance = cur.fetchone()
    conn.close()

    out = {
        "vaultId": VAULT_ID,
        "vaultsRow": {"id": vault[0], "currency": vault[1], "balance": float(vault[2])} if vault else None,
        "vaultBalancesRow": {
            "vaultId": balance[0],
            "currency": balance[1],
            "available": float(balance[2]),
        }
        if balance
        else None,
        "usdtGte10000": bool(balance and balance[1] == "USDT" and float(balance[2]) >= 10000),
    }
    print(json.dumps(out, indent=2))
    return 0 if out["usdtGte10000"] else 1


if __name__ == "__main__":
    sys.exit(main())
