"""Read-only: what can the current Postgres principal do, and what exists already?

Never prints the connection string or any password.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess

import psycopg2

DATABASE = "korenet_fabric"


def conn_string(db: str = DATABASE) -> str:
    raw = subprocess.run(
        [
            "kubectl", "--context", "akskoreneet", "-n", "korenet-copilot",
            "get", "secret", "mcp-postgres-db",
            "-o", "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
        ],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{db}\\2", conn, count=1)


def main() -> int:
    out = {}
    with psycopg2.connect(conn_string()) as c, c.cursor() as cur:
        cur.execute("SELECT current_user, current_database(), version()")
        user, db, version = cur.fetchone()
        out["currentUser"] = user
        out["database"] = db
        out["serverVersion"] = version.split(" on ")[0]

        cur.execute(
            "SELECT rolsuper, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = current_user"
        )
        sup, createrole, createdb = cur.fetchone()
        out["canCreateRole"] = createrole
        out["isSuperuser"] = sup

        cur.execute(
            "SELECT rolname FROM pg_roles WHERE rolname LIKE %s OR rolname LIKE %s ORDER BY 1",
            ("fnb%", "%agent%"),
        )
        out["existingCandidateRoles"] = [r[0] for r in cur.fetchall()]

        # Is this a managed Azure PG (affects how roles must be created)?
        cur.execute(
            "SELECT rolname FROM pg_roles WHERE rolname IN "
            "('azure_pg_admin','azuresu','azure_superuser') ORDER BY 1"
        )
        out["azureManagedRoles"] = [r[0] for r in cur.fetchall()]

        cur.execute("SELECT count(*) FROM pg_roles")
        out["totalRoles"] = cur.fetchone()[0]

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
