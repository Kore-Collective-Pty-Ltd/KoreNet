"""
Applies pending EF migrations directly to the production FabricDb.
Reads connection string from FABRIC_DB_CONN environment variable.

Migrations applied:
  20260508000010_AddMovementOrchestratorFieldsToTransfers
  20260509000001_AddSettlementStatusToPaymentStatusView
"""
import os
import sys
import psycopg2


def parse_conn(raw: str) -> dict:
    d = {}
    for part in raw.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            d[k.strip().lower()] = v.strip()
    return d


def main():
    raw = os.environ.get("FABRIC_DB_CONN", "")
    if not raw:
        print("ERROR: FABRIC_DB_CONN not set", file=sys.stderr)
        sys.exit(1)

    p = parse_conn(raw)
    conn = psycopg2.connect(
        host=p["host"],
        port=int(p.get("port", "5432")),
        dbname=p["database"],
        user=p["username"],
        password=p["password"],
        sslmode="require",
    )
    conn.autocommit = False
    cur = conn.cursor()

    # ── Check which migrations are already recorded ───────────────────────────
    migration_ids = [
        "20260508000010_AddMovementOrchestratorFieldsToTransfers",
        "20260509000001_AddSettlementStatusToPaymentStatusView",
    ]
    cur.execute(
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s)',
        (migration_ids,),
    )
    already_applied = {r[0] for r in cur.fetchall()}
    print("Already in history:", already_applied or "(none)")

    # ── Migration 1: AddMovementOrchestratorFieldsToTransfers ─────────────────
    mid1 = "20260508000010_AddMovementOrchestratorFieldsToTransfers"
    if mid1 not in already_applied:
        print(f"\n=== Applying {mid1} ===")

        cur.execute(
            """
            ALTER TABLE "TreasuryTransfers"
                ADD COLUMN IF NOT EXISTS "Uetr"                character varying(36),
                ADD COLUMN IF NOT EXISTS "FailedAt"             timestamp with time zone,
                ADD COLUMN IF NOT EXISTS "LastError"            text,
                ADD COLUMN IF NOT EXISTS "AttemptCount"         integer NOT NULL DEFAULT 0,
                ADD COLUMN IF NOT EXISTS "ProcessingLeaseUntil" timestamp with time zone,
                ADD COLUMN IF NOT EXISTS "MovementStatus"       character varying(20)
            """
        )
        print("  Columns confirmed (IF NOT EXISTS)")

        cur.execute(
            """
            UPDATE "TreasuryTransfers"
               SET "MovementStatus" = 'PENDING',
                   "AttemptCount"   = 0
             WHERE "MovementStatus" IS NULL
               AND ("ProviderReference" IS NULL OR "ProviderReference" LIKE 'DEVIN-%%')
            """
        )
        print(f"  Seeded PENDING rows: {cur.rowcount}")

        cur.execute(
            """
            UPDATE "TreasuryTransfers"
               SET "MovementStatus" = 'DISPATCHED'
             WHERE "MovementStatus" IS NULL
               AND "ProviderReference" IS NOT NULL
               AND "ProviderReference" NOT LIKE 'DEVIN-%%'
            """
        )
        print(f"  Seeded DISPATCHED rows: {cur.rowcount}")

        cur.execute(
            'INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion") '
            "VALUES (%s, %s) ON CONFLICT (\"MigrationId\") DO NOTHING",
            (mid1, "10.0.3"),
        )
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid1}: already applied, skipping")

    # ── Migration 2: AddSettlementStatusToPaymentStatusView ───────────────────
    mid2 = "20260509000001_AddSettlementStatusToPaymentStatusView"
    if mid2 not in already_applied:
        print(f"\n=== Applying {mid2} ===")

        cur.execute(
            "ALTER TABLE settlement.payment_status_view "
            "    ADD COLUMN IF NOT EXISTS settlement_status character varying(30),"
            "    ADD COLUMN IF NOT EXISTS latest_ack_status character varying(30),"
            "    ADD COLUMN IF NOT EXISTS hold_code         character varying(50),"
            "    ADD COLUMN IF NOT EXISTS customer_visible  boolean NOT NULL DEFAULT FALSE,"
            "    ADD COLUMN IF NOT EXISTS funds_available   boolean NOT NULL DEFAULT FALSE"
        )
        print("  Columns confirmed (IF NOT EXISTS)")

        cur.execute(
            'INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion") '
            "VALUES (%s, %s) ON CONFLICT (\"MigrationId\") DO NOTHING",
            (mid2, "10.0.3"),
        )
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid2}: already applied, skipping")

    # ── Commit ────────────────────────────────────────────────────────────────
    conn.commit()
    print("\n=== All migrations committed ===")

    # ── Verify ────────────────────────────────────────────────────────────────
    cur.execute(
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s) ORDER BY "MigrationId"',
        (migration_ids,),
    )
    applied = [r[0] for r in cur.fetchall()]
    print("Verified in history:", applied)

    conn.close()


if __name__ == "__main__":
    main()
