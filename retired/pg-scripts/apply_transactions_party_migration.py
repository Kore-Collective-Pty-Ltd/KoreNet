<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply db/migrations/20260617_transaction_party_references.sql to korenet_persistence."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
)

MIGRATION_SQL = (
    REPO_ROOT / "db" / "migrations" / "20260617_transaction_party_references.sql"
)
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")
_PG_SECRET_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)


def _load_pg_connection_string() -> str:
    existing = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if existing:
        return existing
    try:
        import base64

        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in _PG_SECRET_KEYS:
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                return base64.b64decode(out).decode("utf-8").strip()
    except Exception:
        pass
    for name in (
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
        "ADO-PG-CONNECTION-STRING",
    ):
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                VAULT,
                "--name",
                name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    raise RuntimeError(
        "Set KORENET_PG_CONNECTION_STRING or ensure kubectl/az keyvault access"
    )


def apply(*, use_file: bool = True, backfill: bool = False) -> dict:
    from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

    conn_str = _load_pg_connection_string()
    os.environ["KORENET_PG_CONNECTION_STRING"] = conn_str
    db = os.environ.get("KORENET_DB_PERSISTENCE") or None
    conn = pyodbc_connect(conn_str, database=db)
    conn.autocommit = False
    cur = conn.cursor()
    try:
        if use_file and MIGRATION_SQL.is_file():
            cur.execute(MIGRATION_SQL.read_text(encoding="utf-8"))
        else:
            cur.execute(TRANSACTIONS_PARTY_REFERENCE_ALTER)
            cur.execute(
                """INSERT INTO persistence_schema_migrations (migration_id, description)
                   VALUES (%s, %s) ON CONFLICT (migration_id) DO NOTHING""",
                (
                    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
                    "Applied via apply_transactions_party_migration.py",
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    result = {
        "migrationId": TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
        "applied": True,
        "source": str(MIGRATION_SQL) if use_file else "sync_ledger_schema.py",
    }
    if backfill:
        from backfill_gfo36_transaction_parties import backfill as run_backfill

        result["backfill"] = run_backfill(dry_run=False)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply transaction party/reference migration"
    )
    parser.add_argument(
        "--backfill", action="store_true", help="Backfill GFO-36 rows after migrate"
    )
    parser.add_argument(
        "--inline-ddl", action="store_true", help="Use Python DDL instead of SQL file"
    )
    args = parser.parse_args()
    result = apply(use_file=not args.inline_ddl, backfill=args.backfill)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Apply db/migrations/20260617_transaction_party_references.sql to korenet_persistence."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
)

MIGRATION_SQL = (
    REPO_ROOT / "db" / "migrations" / "20260617_transaction_party_references.sql"
)
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")
_PG_SECRET_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)


def _load_pg_connection_string() -> str:
    existing = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if existing:
        return existing
    try:
        import base64

        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in _PG_SECRET_KEYS:
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                return base64.b64decode(out).decode("utf-8").strip()
    except Exception:
        pass
    for name in (
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
        "ADO-PG-CONNECTION-STRING",
    ):
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                VAULT,
                "--name",
                name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    raise RuntimeError(
        "Set KORENET_PG_CONNECTION_STRING or ensure kubectl/az keyvault access"
    )


def apply(*, use_file: bool = True, backfill: bool = False) -> dict:
    from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

    conn_str = _load_pg_connection_string()
    os.environ["KORENET_PG_CONNECTION_STRING"] = conn_str
    db = os.environ.get("KORENET_DB_PERSISTENCE") or None
    conn = pyodbc_connect(conn_str, database=db)
    conn.autocommit = False
    cur = conn.cursor()
    try:
        if use_file and MIGRATION_SQL.is_file():
            cur.execute(MIGRATION_SQL.read_text(encoding="utf-8"))
        else:
            cur.execute(TRANSACTIONS_PARTY_REFERENCE_ALTER)
            cur.execute(
                """INSERT INTO persistence_schema_migrations (migration_id, description)
                   VALUES (%s, %s) ON CONFLICT (migration_id) DO NOTHING""",
                (
                    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
                    "Applied via apply_transactions_party_migration.py",
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    result = {
        "migrationId": TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
        "applied": True,
        "source": str(MIGRATION_SQL) if use_file else "sync_ledger_schema.py",
    }
    if backfill:
        from backfill_gfo36_transaction_parties import backfill as run_backfill

        result["backfill"] = run_backfill(dry_run=False)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply transaction party/reference migration"
    )
    parser.add_argument(
        "--backfill", action="store_true", help="Backfill GFO-36 rows after migrate"
    )
    parser.add_argument(
        "--inline-ddl", action="store_true", help="Use Python DDL instead of SQL file"
    )
    args = parser.parse_args()
    result = apply(use_file=not args.inline_ddl, backfill=args.backfill)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
