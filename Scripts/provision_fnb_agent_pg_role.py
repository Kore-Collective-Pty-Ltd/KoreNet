"""Provision a least-privilege SQL Server login/user for the FNB Agent.Node.

WHY NOT REUSE THE ADMIN CONNECTION STRING
-----------------------------------------
The node's whole design is least privilege: it observes what the bank reported,
reconciles it, and has no authority to post or move anything. Handing it the
admin login would make that a promise enforced only by application code. This
user makes it enforced by the database.

The grant is deliberately narrow:

  SELECT           dbo."Vaults", "VaultBalances", "ShadowLedgerEntries"
  SELECT           dbo."LedgerEntries", dbo.linked_bank_accounts
  SELECT, INSERT   railsync.bank_shadow_ledger, bank_ledger_sync,
                   bank_reconciliation, bank_node_readiness
  UPDATE (cols)    railsync.bank_shadow_ledger — ONLY the derived projection
                   columns. A column-level grant means the user cannot rewrite an
                   amount, currency, identifier or hash even if the append-only
                   TRIGGER were dropped. Defence in depth, not duplication.
  SELECT,INSERT,
  UPDATE           railsync.bank_agent_node (registration + heartbeat timestamps)
  SELECT           railsync.bank_vault_binding

NOT granted anywhere: DELETE, any DDL, and any access at all to the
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

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

DATABASE = "korenet_fabric"
ROLE = "fnb_agent_node"
KEY_VAULT = "koreconfigsa"
KV_SECRET = "FNB-AGENT-SQL-CONNECTION-STRING"

# Only these columns of the observation may ever move. Everything else the bank
# told us is immutable.
MUTABLE_SHADOW_COLUMNS = (
    "ledger_state",
    "reconciliation_state",
    "processing_attempts",
    "servicebus_message_id",
)

GRANTS: List[str] = [
    f'GRANT SELECT ON OBJECT::[dbo].[Vaults] TO [{ROLE}]',
    f'GRANT SELECT ON OBJECT::[dbo].[VaultBalances] TO [{ROLE}]',
    f'GRANT SELECT ON OBJECT::[dbo].[ShadowLedgerEntries] TO [{ROLE}]',
    f'GRANT SELECT ON OBJECT::[dbo].[LedgerEntries] TO [{ROLE}]',
    f"GRANT SELECT ON OBJECT::[dbo].[linked_bank_accounts] TO [{ROLE}]",
    f"GRANT SELECT, INSERT ON OBJECT::[railsync].[bank_shadow_ledger] TO [{ROLE}]",
    f"GRANT UPDATE ON OBJECT::[railsync].[bank_shadow_ledger] "
    f"({', '.join(MUTABLE_SHADOW_COLUMNS)}) TO [{ROLE}]",
    f"GRANT SELECT, INSERT ON OBJECT::[railsync].[bank_ledger_sync] TO [{ROLE}]",
    f"GRANT SELECT, INSERT ON OBJECT::[railsync].[bank_reconciliation] TO [{ROLE}]",
    f"GRANT SELECT, INSERT ON OBJECT::[railsync].[bank_node_readiness] TO [{ROLE}]",
    f"GRANT SELECT, INSERT, UPDATE ON OBJECT::[railsync].[bank_agent_node] TO [{ROLE}]",
    f"GRANT SELECT ON OBJECT::[railsync].[bank_vault_binding] TO [{ROLE}]",
]


def _split_ado(connstr: str) -> Dict[str, str]:
    parts: Dict[str, str] = {}
    for chunk in connstr.split(";"):
        if "=" not in chunk:
            continue
        key, _, value = chunk.partition("=")
        parts[key.strip().lower()] = value.strip()
    return parts


def admin_conn_string(db: str = DATABASE) -> str:
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "default",
            "get",
            "secret",
            "korenet-sql-connection",
            "-o",
            "jsonpath={.data.KORENET_SQL_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    if re.search(r"(?i)(database|initial catalog)\s*=", conn):
        return re.sub(
            r"(?i)(database|initial catalog)\s*=\s*[^;]*",
            f"Database={db}",
            conn,
            count=1,
        )
    return f"{conn};Database={db}"


def generate_password() -> str:
    # Excludes characters that would need escaping inside an ADO connection
    # string or a quoted T-SQL literal, so the projected value cannot be
    # silently mangled by a consumer that forgets to unquote it.
    alphabet = string.ascii_letters + string.digits + "-._~"
    return "".join(secrets.choice(alphabet) for _ in range(48))


def build_role_conn_string(admin: str, password: str) -> str:
    parts = _split_ado(admin)
    server = (
        parts.get("server") or parts.get("data source") or parts.get("address") or ""
    )
    server = re.sub(r"(?i)^tcp:", "", server)
    if not server:
        raise RuntimeError("admin connection string carries no Server=")
    return (
        f"Server={server};Database={DATABASE};User Id={ROLE};"
        f"Password={password};Encrypt=yes;TrustServerCertificate=no"
    )


def inspect(cur) -> Dict[str, object]:
    cur.execute(
        "SELECT 1 FROM sys.server_principals WHERE name = ? AND type = 'S'",
        (ROLE,),
    )
    login_exists = cur.fetchone() is not None
    cur.execute(
        "SELECT 1 FROM sys.database_principals WHERE name = ? AND type = 'S'",
        (ROLE,),
    )
    exists = cur.fetchone() is not None
    out: Dict[str, object] = {"loginExists": login_exists, "roleExists": exists}
    if not exists:
        return out

    cur.execute(
        """
        SELECT table_schema, table_name, privilege_type
        FROM information_schema.table_privileges
        WHERE grantee = ?
        ORDER BY 1, 2, 3
        """,
        (ROLE,),
    )
    out["tablePrivileges"] = [f"{s}.{t}:{p}" for s, t, p in cur.fetchall()]

    cur.execute(
        """
        SELECT table_schema, table_name, column_name, privilege_type
        FROM information_schema.column_privileges
        WHERE grantee = ?
        ORDER BY 1, 2, 3
        """,
        (ROLE,),
    )
    out["columnPrivileges"] = [f"{s}.{t}.{c}:{p}" for s, t, c, p in cur.fetchall()]
    return out


def verify_denials(role_conn: str) -> Tuple[Dict[str, str], bool]:
    """Inspect effective privileges without attempting financial or DDL writes."""
    results: Dict[str, str] = {}
    conn = _sql_connect(role_conn)
    conn.autocommit = False
    conn.set_session(readonly=True)  # advisory; the verification is SELECT-only
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT USER_NAME(), IS_SRVROLEMEMBER('sysadmin')"
        )
        identity = cur.fetchone()
        if (
            not identity
            or len(identity) != 2
            or identity[0] != ROLE
            or int(identity[1] or 0) != 0
        ):
            raise RuntimeError("Unexpected or privileged verification identity")

        def read_privilege(statement: str, parameters: tuple) -> bool:
            cur.execute(statement, parameters)
            row = cur.fetchone()
            if row is None or len(row) != 1 or not isinstance(row[0], int):
                raise RuntimeError("Effective privilege result unavailable")
            return bool(row[0])

        checks = [
            (
                "deleteShadowLedger",
                "railsync.bank_shadow_ledger",
                None,
                "DELETE",
                False,
            ),
            (
                "updateShadowAmount",
                "railsync.bank_shadow_ledger",
                "amount",
                "UPDATE",
                False,
            ),
            (
                "updateShadowUetr",
                "railsync.bank_shadow_ledger",
                "uetr",
                "UPDATE",
                False,
            ),
            ("insertVault", "dbo.Vaults", None, "INSERT", False),
            (
                "updateVaultBalance",
                "dbo.VaultBalances",
                "AvailableBalance",
                "UPDATE",
                False,
            ),
            (
                "insertCanonicalLedger",
                "dbo.ShadowLedgerEntries",
                None,
                "INSERT",
                False,
            ),
            (
                "deleteVaultBinding",
                "railsync.bank_vault_binding",
                None,
                "DELETE",
                False,
            ),
            ("readVaults", "dbo.Vaults", None, "SELECT", True),
            ("readShadowLedger", "railsync.bank_shadow_ledger", None, "SELECT", True),
            (
                "updateProjectionColumn",
                "railsync.bank_shadow_ledger",
                "ledger_state",
                "UPDATE",
                True,
            ),
            ("readVaultBinding", "railsync.bank_vault_binding", None, "SELECT", True),
            ("readCanonicalLedger", "dbo.LedgerEntries", None, "SELECT", True),
            (
                "readLinkedBankAccounts",
                "public.linked_bank_accounts",
                None,
                "SELECT",
                True,
            ),
            ("insertCanonicalEntry", "dbo.LedgerEntries", None, "INSERT", False),
            (
                "updateCanonicalEntry",
                "dbo.LedgerEntries",
                "Amount",
                "UPDATE",
                False,
            ),
            ("deleteCanonicalEntry", "dbo.LedgerEntries", None, "DELETE", False),
            (
                "insertLinkedBankAccount",
                "dbo.linked_bank_accounts",
                None,
                "INSERT",
                False,
            ),
            (
                "updateLinkedBankAccount",
                "dbo.linked_bank_accounts",
                "vault_id",
                "UPDATE",
                False,
            ),
            (
                "deleteLinkedBankAccount",
                "dbo.linked_bank_accounts",
                None,
                "DELETE",
                False,
            ),
        ]
        for name, relation, column, privilege, expected in checks:
            if column is not None:
                observed = read_privilege(
                    "SELECT HAS_PERMS_BY_NAME(?, 'OBJECT', ?, ?, 'COLUMN')",
                    (relation, privilege, column),
                )
            else:
                observed = read_privilege(
                    "SELECT HAS_PERMS_BY_NAME(?, 'OBJECT', ?)",
                    (relation, privilege),
                )
            if observed == expected:
                results[name] = (
                    "allowed" if expected else "denied (effective privilege)"
                )
            else:
                results[name] = (
                    "DENIED - TOO RESTRICTIVE"
                    if expected
                    else "ALLOWED - PRIVILEGE TOO BROAD"
                )
        can_create = read_privilege(
            "SELECT HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE')", ()
        )
        results["createTable"] = (
            "ALLOWED - PRIVILEGE TOO BROAD"
            if can_create
            else "denied (effective privilege)"
        )
        is_owner = read_privilege(
            "SELECT IS_MEMBER('db_owner')", ()
        )
        results["dropTrigger"] = (
            "ALLOWED - PRIVILEGE TOO BROAD" if is_owner else "denied (not owner)"
        )
    finally:
        try:
            conn.rollback()
        finally:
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

    with _sql_connect(admin) as c, c.cursor() as cur:
        before = inspect(cur)
    print("BEFORE:", json.dumps(before, indent=2))
    if args.check:
        return 0

    password = generate_password()

    with _sql_connect(admin) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            # CREATE/ALTER LOGIN do not accept parameters; the generated
            # alphabet contains no quote characters, but escape defensively.
            safe_password = password.replace("'", "''")
            if before["loginExists"]:
                cur.execute(
                    f"ALTER LOGIN [{ROLE}] WITH PASSWORD = N'{safe_password}'"
                )
            else:
                cur.execute(
                    f"CREATE LOGIN [{ROLE}] WITH PASSWORD = N'{safe_password}'"
                )
            if not before["roleExists"]:
                cur.execute(f"CREATE USER [{ROLE}] FOR LOGIN [{ROLE}]")

            # Assert rather than set: server-role membership can only be granted
            # by an administrator, and none is granted here. If a future edit
            # ever escalates this login, the run fails here instead of silently
            # shipping an over-privileged credential to Key Vault.
            cur.execute(
                "SELECT IS_SRVROLEMEMBER('sysadmin', ?), "
                "IS_SRVROLEMEMBER('dbcreator', ?), "
                "IS_SRVROLEMEMBER('securityadmin', ?), "
                "IS_SRVROLEMEMBER('serveradmin', ?), "
                "CASE WHEN is_disabled = 0 THEN 1 ELSE 0 END "
                "FROM sys.server_principals WHERE name = ? AND type = 'S'",
                (ROLE, ROLE, ROLE, ROLE, ROLE),
            )
            sup, createdb, createrole, bypassrls, canlogin = cur.fetchone()
            escalated = {
                "sysadmin": sup,
                "dbcreator": createdb,
                "securityadmin": createrole,
                "serveradmin": bypassrls,
            }
            if any(int(v or 0) for v in escalated.values()):
                raise SystemExit(
                    f"refusing to proceed: login has elevated attributes {escalated}"
                )
            if not canlogin:
                raise SystemExit("login is disabled; the node could never connect")

            for grant in GRANTS:
                cur.execute(grant)

    with _sql_connect(admin) as c, c.cursor() as cur:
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
            "application/x-sqlserver-connection-string",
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
