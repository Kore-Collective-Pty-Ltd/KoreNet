"""
Applies pending EF migrations directly to the production FabricDb.
Reads connection string from FABRIC_DB_CONN environment variable.

End-to-end orchestration (preflight, apply, verify, optional probe):
  python Scripts/run_migration_orchestration.py

Migrations applied (idempotent):
  20251226015500_AddIsClientFacingToBankAccountPairing  (history sync)
  20260114045300_FoundationalInvariantsSchema           (history sync)
  20260114063900_AddSentinelShadowModeTables            (history sync)
  20260114064600_AddSentinelLiveFireTables              (history sync)
  20260206223700_SeedJpmUsaFedOfacRestrictions          (history sync)
  20260206231300_ClearAllListedEntityAndAfricanRestrictions (history sync)
  20260507000002_AddBlackscreenAttestations
  20260508000003_AddTreasuryReservationAuditColumns     (history sync)
  20260508000010_AddMovementOrchestratorFieldsToTransfers
  20260509000001_AddSettlementStatusToPaymentStatusView
  20260521000001_AddGenesisAnchors
"""
import os
import sys
import psycopg2

PRODUCT_VERSION = "10.0.3"


def parse_conn(raw: str) -> dict:
    d = {}
    for part in raw.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            d[k.strip().lower()] = v.strip()
    return d


def record_migration(cur, migration_id: str) -> None:
    cur.execute(
        'INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion") '
        'VALUES (%s, %s) ON CONFLICT ("MigrationId") DO NOTHING',
        (migration_id, PRODUCT_VERSION),
    )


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
        "20251226015500_AddIsClientFacingToBankAccountPairing",
        "20260114045300_FoundationalInvariantsSchema",
        "20260114063900_AddSentinelShadowModeTables",
        "20260114064600_AddSentinelLiveFireTables",
        "20260206223700_SeedJpmUsaFedOfacRestrictions",
        "20260206231300_ClearAllListedEntityAndAfricanRestrictions",
        "20260507000002_AddBlackscreenAttestations",
        "20260508000003_AddTreasuryReservationAuditColumns",
        "20260508000010_AddMovementOrchestratorFieldsToTransfers",
        "20260509000001_AddSettlementStatusToPaymentStatusView",
        "20260521000001_AddGenesisAnchors",
    ]
    cur.execute(
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s)',
        (migration_ids,),
    )
    already_applied = {r[0] for r in cur.fetchall()}
    print("Already in history:", already_applied or "(none)")

    # ── History sync: schema already live via hotfix / manual apply ─────────────
    history_only = [
        "20251226015500_AddIsClientFacingToBankAccountPairing",
        "20260114045300_FoundationalInvariantsSchema",
        "20260114063900_AddSentinelShadowModeTables",
        "20260114064600_AddSentinelLiveFireTables",
        "20260206223700_SeedJpmUsaFedOfacRestrictions",
        "20260206231300_ClearAllListedEntityAndAfricanRestrictions",
        "20260508000003_AddTreasuryReservationAuditColumns",
    ]
    for mid in history_only:
        if mid not in already_applied:
            print(f"\n=== Recording {mid} (schema already present) ===")
            record_migration(cur, mid)
            print("  Recorded in __EFMigrationsHistory")
        else:
            print(f"\n  {mid}: already applied, skipping")

    # ── Migration: AddBlackscreenAttestations ─────────────────────────────────
    mid0 = "20260507000002_AddBlackscreenAttestations"
    if mid0 not in already_applied:
        print(f"\n=== Applying {mid0} ===")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS "BlackscreenAttestations" (
                "AttestationId"           character varying(100)  NOT NULL,
                "KoreId"                  character varying(200)  NOT NULL,
                "Uetr"                    character varying(50)   NOT NULL DEFAULT '',
                "Trn"                     character varying(100)  NOT NULL DEFAULT '',
                "SourceModule"            character varying(100)  NOT NULL DEFAULT '',
                "Environment"             character varying(20)   NOT NULL DEFAULT '',
                "CanonicalHash"           character varying(200)  NOT NULL,
                "ArtifactHash"            character varying(200)  NOT NULL DEFAULT '',
                "Signature"               character varying(1000) NOT NULL DEFAULT '',
                "SignatureKeyId"          character varying(100)  NOT NULL DEFAULT '',
                "GeneratedAt"             timestamp with time zone NOT NULL,
                "RegisteredAt"            timestamp with time zone NOT NULL,
                "KipAnchorId"             character varying(100),
                "UllAnchorId"             character varying(100),
                "KesfContractId"          character varying(100),
                "EscrowContractId"        character varying(100),
                "OrchestratorWorkflowId"  character varying(100),
                "AccountContextJson"      text,
                "LayoutVersion"           character varying(20)   NOT NULL DEFAULT 'v1',
                "TrustProfile"            character varying(50)   NOT NULL DEFAULT 'kore',
                CONSTRAINT "PK_BlackscreenAttestations" PRIMARY KEY ("AttestationId")
            )
            """
        )
        print("  Table confirmed (IF NOT EXISTS)")

        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_KoreId"
                ON "BlackscreenAttestations" ("KoreId")
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_Uetr"
                ON "BlackscreenAttestations" ("Uetr")
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_BlackscreenAttestations_RegisteredAt"
                ON "BlackscreenAttestations" ("RegisteredAt")
            """
        )
        print("  Indexes confirmed (IF NOT EXISTS)")

        record_migration(cur, mid0)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid0}: already applied, skipping")

    # ── Migration: AddMovementOrchestratorFieldsToTransfers ───────────────────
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

        record_migration(cur, mid1)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid1}: already applied, skipping")

    # ── Migration: AddSettlementStatusToPaymentStatusView ─────────────────────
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

        record_migration(cur, mid2)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid2}: already applied, skipping")

    # ── Migration: AddGenesisAnchors ──────────────────────────────────────────
    mid3 = "20260521000001_AddGenesisAnchors"
    if mid3 not in already_applied:
        print(f"\n=== Applying {mid3} ===")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS genesis_anchors (
                id              bigserial PRIMARY KEY,
                epoch_id        character varying(64)  NOT NULL,
                state           character varying(32)  NOT NULL,
                anchored_at_utc timestamp with time zone NOT NULL,
                anchor_json     text                   NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS "IX_genesis_anchors_epoch_id"
                ON genesis_anchors (epoch_id)
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_genesis_anchors_state_anchored_at"
                ON genesis_anchors (state, anchored_at_utc DESC)
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS genesis_audit_logs (
                id            bigserial PRIMARY KEY,
                epoch_id      character varying(64)  NOT NULL,
                timestamp_utc timestamp with time zone NOT NULL,
                entry_json    text                   NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_genesis_audit_logs_epoch_id"
                ON genesis_audit_logs (epoch_id)
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS "IX_genesis_audit_logs_timestamp_utc"
                ON genesis_audit_logs (timestamp_utc)
            """
        )
        print("  Tables confirmed (IF NOT EXISTS)")

        record_migration(cur, mid3)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid3}: already applied, skipping")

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
