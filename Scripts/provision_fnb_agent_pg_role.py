"""Provision a least-privilege PostgreSQL role for the FNB Agent.Node.

WHY NOT REUSE THE ADMIN CONNECTION STRING
-----------------------------------------
The node's whole design is least privilege: it observes what the bank reported,
reconciles it, and has no authority to post or move anything. Handing it
`bryanadmin` would make that a promise enforced only by application code. This
role makes it enforced by the database.

The grant is deliberately narrow:

  SELECT           public."Vaults", "VaultBalances", "ShadowLedgerEntries"
  SELECT, INSERT   railsync.bank_shadow_ledger, bank_ledger_sync,
                   bank_reconciliation, bank_node_readiness
  UPDATE (cols)    railsync.bank_shadow_ledger — ONLY the derived projection
                   columns. A column-level grant means the role cannot rewrite an
                   amount, currency, identifier or hash even if the append-only
                   TRIGGER were dropped. Defence in depth, not duplication.
  SELECT,INSERT,
  UPDATE           railsync.bank_agent_node (registration + heartbeat timestamps)
  SELECT           railsync.bank_vault_binding

NOT granted anywhere: DELETE, TRUNCATE, any DDL, and any access at all to the
payment, settlement, treasury or vault-mutation tables.

The password is generated here, written straight to Key Vault, and never printed,
logged or returned.

  python Scripts/provision_fnb_agent_pg_role.py --check
  python Scripts/provision_fnb_agent_pg_role.py --apply
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import secrets
import string
import subprocess
import sys
from typing import Dict, List, Tuple
from urllib.parse import urlsplit

import psycopg2

DATABASE = "korenet_fabric"
ROLE = "fnb_agent_node"
KEY_VAULT = "koreconfigsa"
KV_SECRET = "FNB-AGENT-PG-CONNECTION-STRING"

# Only these columns of the observation may ever move. Everything else the bank
# told us is immutable.
MUTABLE_SHADOW_COLUMNS = (
    "ledger_state",
    "reconciliation_state",
    "processing_attempts",
    "servicebus_message_id",
)

GRANTS: List[str] = [
    f"GRANT CONNECT ON DATABASE {DATABASE} TO {ROLE}",
    f"GRANT USAGE ON SCHEMA public TO {ROLE}",
    f"GRANT USAGE ON SCHEMA railsync TO {ROLE}",
    f'GRANT SELECT ON public."Vaults" TO {ROLE}',
    f'GRANT SELECT ON public."VaultBalances" TO {ROLE}',
    f'GRANT SELECT ON public."ShadowLedgerEntries" TO {ROLE}',
    f"GRANT SELECT, INSERT ON railsync.bank_shadow_ledger TO {ROLE}",
    f"GRANT UPDATE ({', '.join(MUTABLE_SHADOW_COLUMNS)}) "
    f"ON railsync.bank_shadow_ledger TO {ROLE}",
    f"GRANT SELECT, INSERT ON railsync.bank_ledger_sync TO {ROLE}",
    f"GRANT SELECT, INSERT ON railsync.bank_reconciliation TO {ROLE}",
    f"GRANT SELECT, INSERT ON railsync.bank_node_readiness TO {ROLE}",
    f"GRANT SELECT, INSERT, UPDATE ON railsync.bank_agent_node TO {ROLE}",
    f"GRANT SELECT ON railsync.bank_vault_binding TO {ROLE}",
]


def admin_conn_string(db: str = DATABASE) -> str:
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{db}\\2", conn, count=1)


def generate_password() -> str:
    # Excludes characters that need URL-escaping in a connection string, so the
    # projected value cannot be silently mangled by a consumer that forgets to
    # unquote it.
    alphabet = string.ascii_letters + string.digits + "-._~"
    return "".join(secrets.choice(alphabet) for _ in range(48))


def build_role_conn_string(admin: str, password: str) -> str:
    parts = urlsplit(admin)
    host = parts.hostname
    port = parts.port or 5432
    query = f"?{parts.query}" if parts.query else "?sslmode=require"
    return f"postgresql://{ROLE}:{password}@{host}:{port}/{DATABASE}{query}"


def inspect(cur) -> Dict[str, object]:
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,))
    exists = cur.fetchone() is not None
    out: Dict[str, object] = {"roleExists": exists}
    if not exists:
        return out

    cur.execute(
        """
        SELECT table_schema, table_name, privilege_type
        FROM information_schema.table_privileges
        WHERE grantee = %s
        ORDER BY 1, 2, 3
        """,
        (ROLE,),
    )
    out["tablePrivileges"] = [f"{s}.{t}:{p}" for s, t, p in cur.fetchall()]

    cur.execute(
        """
        SELECT table_schema, table_name, column_name, privilege_type
        FROM information_schema.column_privileges
        WHERE grantee = %s
        ORDER BY 1, 2, 3
        """,
        (ROLE,),
    )
    out["columnPrivileges"] = [f"{s}.{t}.{c}:{p}" for s, t, c, p in cur.fetchall()]
    return out


def verify_denials(role_conn: str) -> Tuple[Dict[str, str], bool]:
    """Prove the role CANNOT do the forbidden things. Rolled back regardless."""
    results: Dict[str, str] = {}
    conn = psycopg2.connect(role_conn)
    conn.autocommit = False
    try:
        cur = conn.cursor()

        checks = [
            (
                "deleteShadowLedger",
                "DELETE FROM railsync.bank_shadow_ledger WHERE false",
            ),
            (
                "updateShadowAmount",
                "UPDATE railsync.bank_shadow_ledger SET amount = 1 WHERE false",
            ),
            (
                "updateShadowUetr",
                "UPDATE railsync.bank_shadow_ledger SET uetr = 'x' WHERE false",
            ),
            ("insertVault", 'INSERT INTO public."Vaults" ("Id") VALUES (\'x\')'),
            (
                "updateVaultBalance",
                'UPDATE public."VaultBalances" SET "AvailableBalance" = 1 WHERE false',
            ),
            (
                "insertCanonicalLedger",
                'INSERT INTO public."ShadowLedgerEntries" ("EntryId") VALUES (\'x\')',
            ),
            (
                "deleteVaultBinding",
                "DELETE FROM railsync.bank_vault_binding WHERE false",
            ),
            ("createTable", "CREATE TABLE railsync.should_not_exist (x int)"),
            (
                "dropTrigger",
                "DROP TRIGGER bank_shadow_ledger_no_delete ON railsync.bank_shadow_ledger",
            ),
        ]
        for name, sql in checks:
            cur.execute("SAVEPOINT sp")
            try:
                cur.execute(sql)
                results[name] = "ALLOWED - PRIVILEGE TOO BROAD"
            except psycopg2.Error as exc:
                results[name] = f"denied ({type(exc).__name__})"
            cur.execute("ROLLBACK TO SAVEPOINT sp")

        # And prove it CAN do what it legitimately needs.
        allowed = [
            ("readVaults", 'SELECT count(*) FROM public."Vaults"'),
            ("readShadowLedger", "SELECT count(*) FROM railsync.bank_shadow_ledger"),
            (
                "updateProjectionColumn",
                "UPDATE railsync.bank_shadow_ledger SET ledger_state = 'SYNCED' WHERE false",
            ),
            ("readVaultBinding", "SELECT count(*) FROM railsync.bank_vault_binding"),
        ]
        for name, sql in allowed:
            cur.execute("SAVEPOINT sp2")
            try:
                cur.execute(sql)
                results[name] = "allowed"
            except psycopg2.Error as exc:
                results[name] = f"DENIED - TOO RESTRICTIVE ({type(exc).__name__})"
            cur.execute("ROLLBACK TO SAVEPOINT sp2")
    finally:
        conn.rollback()
        conn.close()

    broken = [
        k for k, v in results.items() if "TOO BROAD" in v or "TOO RESTRICTIVE" in v
    ]
    return results, not broken


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (args.apply or args.check):
        parser.error("specify --check or --apply")

    admin = admin_conn_string()

    with psycopg2.connect(admin) as c, c.cursor() as cur:
        before = inspect(cur)
    print("BEFORE:", json.dumps(before, indent=2))
    if args.check:
        return 0

    password = generate_password()

    with psycopg2.connect(admin) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            if before["roleExists"]:
                cur.execute(f"ALTER ROLE {ROLE} WITH LOGIN PASSWORD %s", (password,))
            else:
                cur.execute(f"CREATE ROLE {ROLE} WITH LOGIN PASSWORD %s", (password,))

            # Assert rather than set: NOSUPERUSER/NOBYPASSRLS can only be altered
            # by a superuser, and they are already the CREATE ROLE defaults. If a
            # future edit ever escalates this role, the run fails here instead of
            # silently shipping an over-privileged credential to Key Vault.
            cur.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolcanlogin "
                "FROM pg_roles WHERE rolname = %s",
                (ROLE,),
            )
            sup, createdb, createrole, bypassrls, canlogin = cur.fetchone()
            escalated = {
                "superuser": sup,
                "createdb": createdb,
                "createrole": createrole,
                "bypassrls": bypassrls,
            }
            if any(escalated.values()):
                raise SystemExit(
                    f"refusing to proceed: role has elevated attributes {escalated}"
                )
            if not canlogin:
                raise SystemExit("role cannot log in; the node could never connect")

            for grant in GRANTS:
                cur.execute(grant)

    with psycopg2.connect(admin) as c, c.cursor() as cur:
        after = inspect(cur)
    print("AFTER:", json.dumps(after, indent=2))

    role_conn = build_role_conn_string(admin, password)
    denials, ok = verify_denials(role_conn)
    print("PRIVILEGE VERIFICATION:", json.dumps(denials, indent=2))
    if not ok:
        print(
            "FAILED: privilege set is wrong; not writing to Key Vault", file=sys.stderr
        )
        return 1

    # Straight to Key Vault. The value never touches stdout, a log or a file.
    result = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "set",
            "--vault-name",
            KEY_VAULT,
            "--name",
            KV_SECRET,
            "--value",
            role_conn,
            "--content-type",
            "application/x-postgresql-connection-string",
            "--output",
            "none",
        ],
        capture_output=True,
        text=True,
        shell=(sys.platform == "win32"),
    )
    if result.returncode != 0:
        print(f"FAILED writing to Key Vault: {result.stderr[:400]}", file=sys.stderr)
        return 1

    print(
        f"\nOK: role {ROLE} provisioned; connection string stored as {KEY_VAULT}/{KV_SECRET}"
    )
    print("The password was never printed and exists only in Key Vault.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
