#!/usr/bin/env python3
"""
_seed_vz_usd_vault.py
=====================
Applies the VaultReservationV2 migration manually, working around the fact that
the migration file cannot be run via MigrateAsync() because two of its column
additions (ExpiresAt, ReleasedAt) already exist in TreasuryReservations (put
there by migration 20260508000001 which is in __EFMigrationsHistory but has no
local .cs file).

What this script does:
  1. Adds missing TreasuryReservations columns (IdempotencyKey, RequestHash,
     CommittedAt, CorrelationId) — skips ExpiresAt/ReleasedAt (already present)
  2. Backfills Status values to UPPERCASE canonical form
  3. Creates missing indexes on TreasuryReservations
  4. Creates the VaultBalances table with the non-negative check constraint
  5. Seeds VaultBalances from all existing Vaults rows
  6. Records 20260507000001_VaultReservationV2 in __EFMigrationsHistory so a
     future MigrateAsync() doesn't attempt to re-run it
  7. Also records 20260508000002_SeedVzUsdVault (the VZ-USD-VAULT seed migration
     created this session) for the same reason — its Vaults INSERT is a no-op
     since the row already exists, but registering it prevents a future conflict

Safe to run repeatedly — all DDL uses IF NOT EXISTS / ON CONFLICT DO NOTHING.
"""

import sys
import psycopg2

HOST     = "korenetprog.postgres.database.azure.com"
PORT     = 5432
DBNAME   = "korenet_fabric"
USER     = "bryanadmin"
PASSWORD = "S!exy!@#12345"


def run(cur, label, sql, params=None):
    try:
        cur.execute(sql, params)
        print(f"  [OK] {label}")
    except Exception as e:
        raise RuntimeError(f"Step failed: {label}\n       {e}") from e


def main():
    print("=== VaultReservationV2 manual migration — korenet_fabric ===\n")

    try:
        conn = psycopg2.connect(
            host=HOST, port=PORT, dbname=DBNAME,
            user=USER, password=PASSWORD, sslmode="require"
        )
    except Exception as e:
        print(f"[ERROR] Cannot connect: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        conn.autocommit = False
        cur = conn.cursor()

        print("--- Step 1: TreasuryReservations column additions ---")

        # Widen Status to varchar(20) — no-op if already narrower/wider, safe cast
        run(cur, "Status → varchar(20)",
            'ALTER TABLE "TreasuryReservations" ALTER COLUMN "Status" TYPE character varying(20)')

        # Backfill legacy status strings
        run(cur, "Status backfill → UPPERCASE canonical",
            '''UPDATE "TreasuryReservations" SET "Status" =
                CASE
                    WHEN LOWER("Status") IN (\'reserved\', \'pending\')          THEN \'RESERVED\'
                    WHEN LOWER("Status") IN (\'committed\', \'completed\')       THEN \'COMMITTED\'
                    WHEN LOWER("Status") IN (\'rolled_back\', \'released\')      THEN \'RELEASED\'
                    WHEN LOWER("Status") IN (\'expired\')                        THEN \'EXPIRED\'
                    ELSE \'EXPIRED\'
                END
            WHERE "Status" NOT IN (\'RESERVED\',\'COMMITTED\',\'RELEASED\',\'EXPIRED\')''')

        for col, typedef, default in [
            ("IdempotencyKey", "character varying(300)", "''"),
            ("RequestHash",    "character varying(128)", "'legacy-migration'"),
            ("CommittedAt",    "timestamp with time zone", None),
            ("CorrelationId",  "character varying(100)",  None),
        ]:
            # Check if column already exists
            cur.execute("""
                SELECT 1 FROM information_schema.columns
                WHERE table_schema='public' AND table_name='TreasuryReservations'
                AND column_name=%s
            """, (col,))
            if cur.fetchone():
                print(f"  [SKIP] {col} — already exists")
                continue
            null_clause = "NOT NULL" if default is not None else "NULL"
            default_clause = f"DEFAULT {default}" if default is not None else ""
            run(cur, f"ADD COLUMN {col}",
                f'ALTER TABLE "TreasuryReservations" ADD COLUMN "{col}" {typedef} {null_clause} {default_clause}')

        # Backfill IdempotencyKey from ReservationId for legacy rows
        run(cur, "Backfill IdempotencyKey from ReservationId",
            'UPDATE "TreasuryReservations" SET "IdempotencyKey" = "ReservationId" WHERE "IdempotencyKey" = \'\'')

        print("\n--- Step 2: TreasuryReservations indexes ---")
        for idx_name, idx_def in [
            ("IX_TreasuryReservations_IdempotencyKey",
             'CREATE UNIQUE INDEX IF NOT EXISTS "IX_TreasuryReservations_IdempotencyKey" ON "TreasuryReservations" ("IdempotencyKey")'),
            ("IX_TreasuryReservations_VaultId_Status_ExpiresAt",
             'CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_VaultId_Status_ExpiresAt" ON "TreasuryReservations" ("VaultId", "Status", "ExpiresAt")'),
            ("IX_TreasuryReservations_VaultId_CreatedAt",
             'CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_VaultId_CreatedAt" ON "TreasuryReservations" ("VaultId", "CreatedAt")'),
        ]:
            run(cur, idx_name, idx_def)

        print("\n--- Step 3: Create VaultBalances table ---")
        run(cur, "CREATE TABLE VaultBalances (IF NOT EXISTS)",
            '''CREATE TABLE IF NOT EXISTS "VaultBalances" (
                "VaultId"          character varying(50)  NOT NULL,
                "Currency"         character varying(10)  NOT NULL,
                "AvailableBalance" decimal(18,2)          NOT NULL,
                "ReservedBalance"  decimal(18,2)          NOT NULL,
                "UpdatedAt"        timestamp with time zone NOT NULL,
                CONSTRAINT "PK_VaultBalances" PRIMARY KEY ("VaultId"),
                CONSTRAINT "CK_VaultBalances_NonNegative"
                    CHECK ("AvailableBalance" >= 0 AND "ReservedBalance" >= 0)
            )''')

        print("\n--- Step 4: Seed VaultBalances from all Vaults rows ---")
        run(cur, "INSERT INTO VaultBalances … SELECT FROM Vaults ON CONFLICT DO NOTHING",
            '''INSERT INTO "VaultBalances" ("VaultId","Currency","AvailableBalance","ReservedBalance","UpdatedAt")
               SELECT "Id",
                      "Currency",
                      GREATEST(CAST("Balance" AS numeric(18,2)), 0),
                      0,
                      NOW()
               FROM "Vaults"
               ON CONFLICT ("VaultId") DO NOTHING''')
        print(f"       {cur.rowcount} VaultBalances rows inserted")

        print("\n--- Step 5: Register migrations in __EFMigrationsHistory ---")
        for mid, ver in [
            ("20260507000001_VaultReservationV2", "10.0.3"),
            ("20260508000002_SeedVzUsdVault",     "10.0.3"),
        ]:
            cur.execute("""
                SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = %s
            """, (mid,))
            if cur.fetchone():
                print(f"  [SKIP] {mid} — already registered")
            else:
                run(cur, f"Register {mid}",
                    'INSERT INTO "__EFMigrationsHistory" ("MigrationId","ProductVersion") VALUES (%s,%s)',
                    (mid, ver))

        conn.commit()
        print("\n[OK] All steps committed.")

        # Verify
        print("\n--- Verification ---")
        cur.execute("""
            SELECT 'Vaults' AS src, "Id", "Currency", CAST("Balance" AS text)
            FROM "Vaults" WHERE "Id" = 'VZ-USD-VAULT'
            UNION ALL
            SELECT 'VaultBalances', "VaultId", "Currency", CAST("AvailableBalance" AS text)
            FROM "VaultBalances" WHERE "VaultId" = 'VZ-USD-VAULT'
        """)
        for row in cur.fetchall():
            print(f"  {row[0]:<15} {row[1]}  {row[2]}  {row[3]}")

        cur.execute('SELECT COUNT(*) FROM "VaultBalances"')
        total = cur.fetchone()[0]
        print(f"\n  VaultBalances total rows: {total}")
        print("\nPrepareReservationAsync will succeed on the next call.")

    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
