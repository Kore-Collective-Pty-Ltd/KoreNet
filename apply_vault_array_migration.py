#!/usr/bin/env python3
"""
Apply Vault Array Column Migration
===================================
Applies the migration to fix vault array column types from text to text[]
directly to the production PostgreSQL database.

This resolves the error:
"Reading as 'System.String[]' is not supported for fields having DataTypeName 'text'"
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)


import os
from datetime import datetime, timezone

import psycopg2

# Database connection - using production credentials
# Format: postgresql://korenet:password@postgresql:5432/korenet_fabric
DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_HOST = os.getenv(
    "DATABASE_HOST", "korenet-postgresql.postgres.database.azure.com"
)
DATABASE_PORT = os.getenv("DATABASE_PORT", "5432")
DATABASE_NAME = os.getenv("DATABASE_NAME", "korenet_fabric")
DATABASE_USER = os.getenv("DATABASE_USER", "korenet")
DATABASE_PASSWORD = os.getenv("DATABASE_PASSWORD")

# Migration SQL statements
MIGRATION_SQL = [
    # Fix AuthorizedSigners column from text to text[]
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "AuthorizedSigners" TYPE text[]
    USING CASE
        WHEN "AuthorizedSigners" IS NULL OR "AuthorizedSigners" = '' THEN ARRAY[]::text[]
        ELSE string_to_array("AuthorizedSigners", ',')
    END;
    """,
    # Fix PairedWallets column from text to text[]
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "PairedWallets" TYPE text[]
    USING CASE
        WHEN "PairedWallets" IS NULL OR "PairedWallets" = '' THEN ARRAY[]::text[]
        ELSE string_to_array("PairedWallets", ',')
    END;
    """,
    # Fix IssuedCards column from text to text[]
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "IssuedCards" TYPE text[]
    USING CASE
        WHEN "IssuedCards" IS NULL OR "IssuedCards" = '' THEN ARRAY[]::text[]
        ELSE string_to_array("IssuedCards", ',')
    END;
    """,
    # Set NOT NULL constraint with default empty array for AuthorizedSigners
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "AuthorizedSigners" SET DEFAULT ARRAY[]::text[];
    """,
    """
    UPDATE "Vaults" SET "AuthorizedSigners" = ARRAY[]::text[] WHERE "AuthorizedSigners" IS NULL;
    """,
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "AuthorizedSigners" SET NOT NULL;
    """,
    # Set NOT NULL constraint with default empty array for PairedWallets
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "PairedWallets" SET DEFAULT ARRAY[]::text[];
    """,
    """
    UPDATE "Vaults" SET "PairedWallets" = ARRAY[]::text[] WHERE "PairedWallets" IS NULL;
    """,
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "PairedWallets" SET NOT NULL;
    """,
    # Set NOT NULL constraint with default empty array for IssuedCards
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "IssuedCards" SET DEFAULT ARRAY[]::text[];
    """,
    """
    UPDATE "Vaults" SET "IssuedCards" = ARRAY[]::text[] WHERE "IssuedCards" IS NULL;
    """,
    """
    ALTER TABLE "Vaults"
    ALTER COLUMN "IssuedCards" SET NOT NULL;
    """,
    # Record migration in __EFMigrationsHistory
    """
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251205041500_FixVaultArrayColumnTypes', '9.0.0')
    ON CONFLICT ("MigrationId") DO NOTHING;
    """,
]


def apply_migration():
    """Apply the vault array column migration"""
    print("=" * 70)
    print("KORENET VAULT ARRAY COLUMN MIGRATION")
    print("=" * 70)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Database Host: {DATABASE_HOST}")
    print(f"Database Name: {DATABASE_NAME}")
    print("=" * 70)

    # Build connection string
    if DATABASE_URL:
        conn_string = DATABASE_URL
    else:
        conn_string = f"host={DATABASE_HOST} port={DATABASE_PORT} dbname={DATABASE_NAME} user={DATABASE_USER} password={DATABASE_PASSWORD} sslmode=require"

    try:
        print("\n[1/3] Connecting to database...")
        conn = psycopg2.connect(conn_string)
        conn.autocommit = False
        cursor = conn.cursor()
        print("  [OK] Connected successfully")

        print("\n[2/3] Checking current column types...")
        cursor.execute(
            """
            SELECT column_name, data_type, udt_name
            FROM information_schema.columns
            WHERE table_name = 'Vaults'
            AND column_name IN ('AuthorizedSigners', 'PairedWallets', 'IssuedCards')
            ORDER BY column_name;
        """
        )
        columns = cursor.fetchall()
        for col in columns:
            print(f"  {col[0]}: {col[1]} ({col[2]})")

        # Check if migration already applied
        cursor.execute(
            """
            SELECT COUNT(*) FROM "__EFMigrationsHistory"
            WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes';
        """
        )
        already_applied = cursor.fetchone()[0] > 0

        if already_applied:
            print("\n  [SKIP] Migration already applied")
            conn.close()
            return {
                "status": "ALREADY_APPLIED",
                "message": "Migration was already applied",
            }

        print("\n[3/3] Applying migration...")
        for i, sql in enumerate(MIGRATION_SQL):
            try:
                cursor.execute(sql)
                print(f"  [OK] Statement {i+1}/{len(MIGRATION_SQL)} executed")
            except Exception as e:
                # Some statements might fail if column is already correct type
                if (
                    "already exists" in str(e).lower()
                    or "cannot alter" in str(e).lower()
                ):
                    print(
                        f"  [SKIP] Statement {i+1}/{len(MIGRATION_SQL)}: {str(e)[:50]}..."
                    )
                else:
                    raise e

        conn.commit()
        print("\n  [OK] Migration committed successfully")

        # Verify the changes
        print("\n[VERIFY] Checking updated column types...")
        cursor.execute(
            """
            SELECT column_name, data_type, udt_name
            FROM information_schema.columns
            WHERE table_name = 'Vaults'
            AND column_name IN ('AuthorizedSigners', 'PairedWallets', 'IssuedCards')
            ORDER BY column_name;
        """
        )
        columns = cursor.fetchall()
        for col in columns:
            status = "[OK]" if col[2] == "_text" else "[--]"
            print(f"  {status} {col[0]}: {col[1]} ({col[2]})")

        conn.close()

        print("\n" + "=" * 70)
        print("MIGRATION COMPLETE")
        print("=" * 70)

        return {
            "status": "SUCCESS",
            "message": "Migration applied successfully",
            "columns_updated": ["AuthorizedSigners", "PairedWallets", "IssuedCards"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except Exception as e:
        print(f"\n  [ERROR] Migration failed: {e}")
        return {
            "status": "ERROR",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


if __name__ == "__main__":
    result = apply_migration()
    print(f"\nResult: {result}")
