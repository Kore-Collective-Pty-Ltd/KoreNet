"""Read-only: does the FNB vault referenced by the agent-node binding actually exist?

Writing a vault id into a secret makes the node's vault readiness check pass. If
the id resolves to nothing, that is a false green — the exact orphan-reference
defect class that RB-VAULT-CANONICAL-IMPORT-001 was built to clear.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess

import psycopg2

DATABASE = "korenet_fabric"
CLAIMED = "FNB-ZAR-VAULT-TREASURY-627921"


def conn_string() -> str:
    raw = subprocess.run(
        [
            "kubectl", "--context", "akskoreneet", "-n", "korenet-copilot",
            "get", "secret", "mcp-postgres-db",
            "-o", "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
        ],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)


def main() -> int:
    out: dict = {"claimedVaultId": CLAIMED}
    with psycopg2.connect(conn_string()) as c, c.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")

        for table in ("Vaults", "VaultBalances"):
            cur.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
                (table,),
            )
            out[f"columns:{table}"] = [r[0] for r in cur.fetchall()]

        id_col = "VaultId" if "VaultId" in out["columns:Vaults"] else out["columns:Vaults"][0]
        out["vaultIdColumn"] = id_col

        cur.execute(f'SELECT count(*) FROM "Vaults" WHERE "{id_col}" = %s', (CLAIMED,))
        out["existsInCanonicalVaults"] = cur.fetchone()[0] == 1

        cur.execute(
            f'SELECT * FROM "Vaults" WHERE "{id_col}" ILIKE %s OR "{id_col}" ILIKE %s '
            f'ORDER BY "{id_col}"',
            ("%FNB%", "%FIRN%"),
        )
        cols = [d[0] for d in cur.description]
        out["fnbVaultsInCanonical"] = [dict(zip(cols, r)) for r in cur.fetchall()]

        cur.execute(
            "SELECT node_id, vault_id, currency, permissions "
            "FROM railsync.bank_vault_binding WHERE bank_id = 'FNB'"
        )
        cols = [d[0] for d in cur.description]
        out["railsyncBinding"] = [dict(zip(cols, r)) for r in cur.fetchall()]

        cur.execute(
            'SELECT "VaultId","BankName","SwiftCode","AccountNumber","LedgerSyncEnabled" '
            'FROM "BankAccountPairings" WHERE "BankName" ILIKE %s OR "SwiftCode" ILIKE %s',
            ("%first national%", "FIRN%"),
        )
        cols = [d[0] for d in cur.description]
        out["fnbAccountPairings"] = [dict(zip(cols, r)) for r in cur.fetchall()]

    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
