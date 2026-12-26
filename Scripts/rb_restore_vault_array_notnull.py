#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Restore NOT NULL + DEFAULT on the Vaults text[] columns (RB-FABRIC-VAULT-ARRAY-NOTNULL-001).

Migration 20251205041500_FixVaultArrayColumnTypes set DEFAULT + NOT NULL on the four
Vaults array columns; 20251206220352_AddAuditVisibilityRepairs recreated the table with
nullable: true and dropped both. VaultRecord maps them as non-nullable string[], so one
NULL row fails EF materialisation and takes down GET /api/v1/vaults for every vault.

Dry-run by default: --execute is required to write. Idempotent - re-running after a
successful apply is a no-op.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.


from __future__ import annotations

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)

import argparse
import json
import os
import sys
from datetime import datetime, timezone

import psycopg2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from korenet_infrastructure.gates.autonomy_latch import (  # noqa: E402
    AutonomyHaltedError,
    require_autonomy,
)

MIGRATION_ID = "20260914000001_RestoreVaultArrayNotNull"
PRODUCT_VERSION = "10.0.3"

COLUMNS = ("AuthorizedSigners", "PairedWallets", "IssuedCards", "IntegrationTags")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _null_counts(cur) -> dict[str, int]:
    counts = {}
    for col in COLUMNS:
        cur.execute(f'SELECT COUNT(*) FROM "Vaults" WHERE "{col}" IS NULL')
        counts[col] = cur.fetchone()[0]
    return counts


def _nullability(cur) -> dict[str, str]:
    cur.execute(
        """
        SELECT column_name, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'Vaults' AND column_name = ANY(%s)
        """,
        (list(COLUMNS),),
    )
    return {name: nullable for name, nullable in cur.fetchall()}


def _already_applied(cur) -> bool:
    cur.execute(
        'SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = %s',
        (MIGRATION_ID,),
    )
    return cur.fetchone() is not None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Restore Vaults array NOT NULL + DEFAULT"
    )
    parser.add_argument(
        "--execute", action="store_true", help="Apply changes (default: dry run)"
    )
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    raw = os.environ.get("FABRIC_DB_CONN", "")
    if not raw:
        print("ERROR: FABRIC_DB_CONN not set", file=sys.stderr)
        return 2

    report: dict[str, object] = {
        "runbookId": "RB-FABRIC-VAULT-ARRAY-NOTNULL-001",
        "migrationId": MIGRATION_ID,
        "correlationId": args.correlation_id,
        "executed": bool(args.execute),
        "startedUtc": _utc(),
    }

    conn = psycopg2.connect(raw, connect_timeout=15)
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM "Vaults"')
            report["vaultRowCount"] = cur.fetchone()[0]
            report["alreadyApplied"] = _already_applied(cur)
            report["before"] = {
                "nullCounts": _null_counts(cur),
                "isNullable": _nullability(cur),
            }

            if not args.execute:
                report["result"] = "DRY_RUN"
                report["wouldBackfill"] = {
                    c: n for c, n in report["before"]["nullCounts"].items() if n
                }
                conn.rollback()
            else:
                # Same cursor as the writes, so the latch cannot be read from a
                # transaction that differs from the one doing the mutation.
                require_autonomy(cur, "fabric_vault_array_notnull_repair")
                for col in COLUMNS:
                    cur.execute(
                        f'UPDATE "Vaults" SET "{col}" = ARRAY[]::text[] WHERE "{col}" IS NULL'
                    )
                for col in COLUMNS:
                    cur.execute(
                        f'ALTER TABLE "Vaults" ALTER COLUMN "{col}" SET DEFAULT ARRAY[]::text[]'
                    )
                for col in COLUMNS:
                    cur.execute(
                        f'ALTER TABLE "Vaults" ALTER COLUMN "{col}" SET NOT NULL'
                    )

                if not report["alreadyApplied"]:
                    cur.execute(
                        'INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion") '
                        "VALUES (%s, %s)",
                        (MIGRATION_ID, PRODUCT_VERSION),
                    )

                after_nulls = _null_counts(cur)
                after_nullable = _nullability(cur)
                remaining = {c: n for c, n in after_nulls.items() if n}
                still_nullable = {c: v for c, v in after_nullable.items() if v != "NO"}

                # Fail closed: only commit when every column is non-nullable and NULL-free.
                if remaining or still_nullable:
                    conn.rollback()
                    report["result"] = "FAILED_VERIFICATION"
                    report["remainingNulls"] = remaining
                    report["stillNullable"] = still_nullable
                    print(json.dumps(report, indent=2))
                    return 1

                conn.commit()
                report["result"] = "APPLIED"
                report["after"] = {
                    "nullCounts": after_nulls,
                    "isNullable": after_nullable,
                }
    except AutonomyHaltedError as exc:
        conn.rollback()
        report["result"] = "HALTED"
        report["halt"] = str(exc)
        print(json.dumps(report, indent=2))
        return 1
    finally:
        conn.close()

    report["finishedUtc"] = _utc()
    payload = json.dumps(report, indent=2)
    print(payload)
    if args.output_json:
        with open(args.output_json, "w", encoding="utf-8") as handle:
            handle.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
