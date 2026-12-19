#!/usr/bin/env python3
"""RB-SETTLEMENT-IDENTITY-REPAIR-001 - restore UETRs that historical_import buried.

64 settlement rows carry a real UETR and a named beneficiary, but the importer
wrote them into a nested JSON string in ``metadata`` instead of the ``uetr``
column. Reconciliation keys on the column, so these payments are invisible to it
while simultaneously being marked SETTLED. If any is a genuine obligation it is
both unpaid and unchased, which is the worst of the available states.

This restores the identifier and nothing else.

    IT DOES NOT touch amount, status, settlement_status, gl_posted or settled_at.

That restraint is the point. Marking a row settled asserts money moved; it
instructs no bank and discharges no debt. Restoring the UETR makes the row
traceable so the obligation can be verified against bank evidence and honoured
properly. Repair identity, never assert payment.

Only the UETR is written. ``to_recipient`` mixes banks (Barclays Bank PLC) with
non-banks (A1 Diamonds, DR LI STRYDOM), and the table has no beneficiary column,
so putting those names in ``bank_name`` or ``customer_name`` would trade one data
defect for another. The beneficiary is reported for the human, not written.

    python rb_settlement_identity_repair_001.py                 # plan, read-only
    python rb_settlement_identity_repair_001.py --execute       # gated
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
<<<<<<< origin/main
=======
from contextlib import closing
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
from dataclasses import dataclass

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from korenet_infrastructure.gates.autonomy_latch import (  # noqa: E402
    AutonomyHaltedError,
    require_autonomy,
)

RUNBOOK_ID = "RB-SETTLEMENT-IDENTITY-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
<<<<<<< origin/main
DATABASE = "korenet_fabric"
=======

# Azure SQL (PostgreSQL is retired). The database is pinned exactly as the
# legacy path pinned korenet_fabric, so a connection string that points at any
# other catalogue cannot silently redirect the write.
DATABASE = "KoreNetProd"
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
SECRET_NAMESPACE = "default"
SECRET_NAME = "korenet-secrets"
SECRET_KEY = "sql-connection-string"

# PostgreSQL text comparison is case-sensitive; the Azure SQL default collation
# is not. A binary collation keeps UETR matching exactly as strict as it was.
_BIN = "COLLATE Latin1_General_100_BIN2"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

_UETR = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I
)
_BENEFICIARY_KEYS = (
    "to_recipient",
    "recipient",
    "beneficiary",
    "beneficiary_name",
    "to_name",
    "creditor",
    "payee",
)

# Only rows with no identifier at all are candidates; a populated uetr is never
# overwritten, because a wrong identifier is worse than a missing one.
<<<<<<< origin/main
_UNIDENTIFIED = "(uetr IS NULL OR btrim(uetr) = '')"
=======
_UNIDENTIFIED = "(uetr IS NULL OR TRIM(uetr) = '')"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


class RunbookError(RuntimeError):
    """Any inconsistency aborts. A half-repaired ledger is worse than none."""


@dataclass(frozen=True)
class Repair:
    row_id: str
    currency: str
    amount: object
    payment_id: str | None
    uetr: str
    beneficiary: str


def _connection_string() -> str:
<<<<<<< origin/main
    out = subprocess.run(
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
            "json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    raw = json.loads(out)["data"]["POSTGRES_CONNECTION_STRING"]
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)
=======
    """Resolve the Azure SQL connection string, fail closed. Never printed.

    The shared helper's environment resolution (``KORENET_SQL_CONNECTION_STRING``
    first) wins; otherwise the Key Vault-backed cluster secret is read.
    """
    from Scripts._sql_env import try_sql_connection_string

    conn = try_sql_connection_string(SQL_ENV_VAR)
    if not conn:
        out = subprocess.run(
            [
                "kubectl",
                "--context",
                "akskoreneet",
                "-n",
                SECRET_NAMESPACE,
                "get",
                "secret",
                SECRET_NAME,
                "-o",
                "json",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout
        encoded = (json.loads(out).get("data") or {}).get(SECRET_KEY)
        if not encoded:
            raise RuntimeError(
                f"FAIL-CLOSED: secret {SECRET_NAMESPACE}/{SECRET_NAME} has no "
                f"'{SECRET_KEY}' key"
            )
        conn = base64.b64decode(encoded).decode().strip()
    if not conn or re.match(r"(?i)^\s*postgres(ql)?://", conn):
        raise RuntimeError(
            "FAIL-CLOSED: resolved connection string is not an Azure SQL "
            "connection string; PostgreSQL is retired."
        )
    return conn


def _connect():
    """Open a transactional (autocommit off) Azure SQL connection."""
    from Scripts._sql_env import connect, to_pyodbc

    return connect(to_pyodbc(_connection_string()), timeout=30, database=DATABASE)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def extract(metadata: str | None) -> tuple[str, str] | None:
    """Pull (uetr, beneficiary) out of an import blob, or None if not both."""
    if not metadata:
        return None
    found = _UETR.search(metadata)
    if not found:
        return None

    beneficiary = None
    try:
        parsed = json.loads(metadata)
        if isinstance(parsed, dict):
            for key in _BENEFICIARY_KEYS:
                value = parsed.get(key)
                if isinstance(value, str) and value.strip():
                    beneficiary = value.strip()
                    break
    except (ValueError, TypeError):
        pass
    if beneficiary is None:
        for key in _BENEFICIARY_KEYS:
            m = re.search(rf'"{key}"\s*:\s*"([^"]+)"', metadata)
            if m and m.group(1).strip():
                beneficiary = m.group(1).strip()
                break
    if beneficiary is None:
        return None
    return found.group(0), beneficiary


def plan(cursor) -> list[Repair]:
    cursor.execute(
        f"SELECT id, currency, amount, payment_id, metadata "
<<<<<<< origin/main
        f"FROM settlement_transactions WHERE {_UNIDENTIFIED}"
=======
        f"FROM fabric.settlement_transactions WHERE {_UNIDENTIFIED}"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )
    repairs: list[Repair] = []
    for row_id, currency, amount, payment_id, metadata in cursor.fetchall():
        got = extract(metadata)
        if got is None:
            continue
        uetr, beneficiary = got
        repairs.append(
            Repair(str(row_id), currency, amount, payment_id, uetr, beneficiary)
        )
    return repairs


def assert_identifiers_are_unique(cursor, repairs: list[Repair]) -> None:
    """A UETR identifies one payment. Two rows claiming one is unresolvable.

    Reused inside the transaction as well as during planning, because another
    writer may take an identifier between the plan and the write.
    """
    seen: dict[str, str] = {}
    for r in repairs:
        if r.uetr in seen:
            raise RunbookError(
                f"two rows would take UETR {r.uetr} ({seen[r.uetr]} and {r.row_id}). "
                "Refusing - a duplicated identifier cannot be reconciled."
            )
        seen[r.uetr] = r.row_id

<<<<<<< origin/main
    cursor.execute(
        "SELECT uetr FROM settlement_transactions "
        "WHERE uetr = ANY(%s) AND uetr IS NOT NULL AND btrim(uetr) <> ''",
        (list(seen),),
=======
    # One JSON array parameter replaces PostgreSQL's text[]. An empty array
    # matches nothing, exactly as ``= ANY('{}')`` did.
    cursor.execute(
        "SELECT uetr FROM fabric.settlement_transactions "
        f"WHERE uetr {_BIN} IN (SELECT [value] FROM OPENJSON(?)) "
        "AND uetr IS NOT NULL AND TRIM(uetr) <> ''",
        (json.dumps(list(seen)),),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )
    clash = [r[0] for r in cursor.fetchall()]
    if clash:
        raise RunbookError(
            f"{len(clash)} UETR(s) are already held by other rows, e.g. {clash[:3]}. "
            "Refusing - these may be duplicate records of payments already tracked."
        )


def report(repairs: list[Repair]) -> None:
    print(f"=== {RUNBOOK_ID} :: plan (read-only) ===\n")
    if not repairs:
        print("  nothing to repair.")
        return
    totals: dict[str, list] = {}
    for r in repairs:
        bucket = totals.setdefault(r.currency, [0, 0])
        bucket[0] += 1
        bucket[1] += r.amount
    print(f"  rows whose UETR can be restored: {len(repairs)}")
    for currency, (count, total) in sorted(totals.items(), key=lambda kv: -kv[1][1]):
        print(f"    {currency:5} n={count:3} {total:>22,}")
    print(f"\n  distinct beneficiaries: {len({r.beneficiary for r in repairs})}")
    for name in sorted({r.beneficiary for r in repairs})[:10]:
        print(f"    {name[:56]}")
    print("\n  amount, status, gl_posted and settled_at are NOT modified.")


def execute(cursor, repairs: list[Repair]) -> int:
<<<<<<< origin/main
    require_autonomy(cursor, "settlement_identity_repair")
=======
    require_autonomy(cursor, "settlement_identity_repair", dialect="mssql")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    assert_identifiers_are_unique(cursor, repairs)

    updated = 0
    for r in repairs:
        cursor.execute(
<<<<<<< origin/main
            "UPDATE settlement_transactions SET uetr = %s "
            f"WHERE id = %s AND {_UNIDENTIFIED}",
=======
            "UPDATE fabric.settlement_transactions SET uetr = ? "
            f"WHERE id = ? AND {_UNIDENTIFIED}",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            (r.uetr, r.row_id),
        )
        updated += cursor.rowcount
    if updated != len(repairs):
        raise RunbookError(
            f"planned {len(repairs)} repairs but {updated} rows matched. "
            "The table changed underneath us; rolling back."
        )
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)

<<<<<<< origin/main
    import psycopg

    try:
        with psycopg.connect(_connection_string(), connect_timeout=30) as conn:
=======
    try:
        # closing() releases the connection; the inner ``with conn`` commits on
        # a clean exit and rolls back on any exception (legacy driver semantics).
        with closing(_connect()) as conn, conn:
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            with conn.cursor() as cursor:
                repairs = plan(cursor)
                report(repairs)
                if not args.execute:
                    print(
                        f"\n  DRY RUN. To apply:\n    --execute --confirm '{CONFIRMATION}'"
                    )
                    return 0
                if args.confirm != CONFIRMATION:
                    raise RunbookError(
                        "confirmation phrase absent or incorrect. Required exactly:\n"
                        f"  {CONFIRMATION}"
                    )
                assert_identifiers_are_unique(cursor, repairs)
                updated = execute(cursor, repairs)
                conn.commit()
                print(
                    f"\n  restored {updated} UETR(s). No amount or status was changed."
                )
    except AutonomyHaltedError as exc:
        print(f"HALTED: autonomy latch is not armed: {exc}", file=sys.stderr)
        return 1
    except RunbookError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
