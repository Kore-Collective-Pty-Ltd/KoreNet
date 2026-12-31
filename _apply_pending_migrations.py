"""
Applies pending EF migrations directly to the production FabricDb.
Reads connection string from FABRIC_DB_CONN environment variable.

End-to-end orchestration (preflight, apply, verify, optional probe):
  python Scripts/run_migration_orchestration.py

Migrations applied (idempotent, dependency order):
  20251226015500_AddIsClientFacingToBankAccountPairing  (history sync)
  20260114045300_FoundationalInvariantsSchema           (history sync)
  20260114063900_AddSentinelShadowModeTables            (history sync)
  20260114064600_AddSentinelLiveFireTables              (history sync)
  20260206223700_SeedJpmUsaFedOfacRestrictions          (history sync)
  20260206231300_ClearAllListedEntityAndAfricanRestrictions (history sync)
  20260128022000_AddRailSyncSchema                      (history sync if railsync live)
  20260507000001_VaultReservationV2
  20260507000002_AddBlackscreenAttestations
  20260508000001_AddAllInMemoryToEFPersistence
  20260508000002_SeedVzUsdVault
  20260508000003_AddTreasuryReservationAuditColumns     (history sync)
  20260508000010_AddMovementOrchestratorFieldsToTransfers
  20260509000001_AddSettlementStatusToPaymentStatusView
  20260521000001_AddGenesisAnchors
  20260521000001_SeedKrakenVaultDataPlane
  20260521000002_SeedDeutscheVaultDataPlane
  20260524000001_SeedBankingPortalLinkedAccounts
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from _sql_env import connect  # noqa: E402

MIGRATIONS_DIR = REPO_ROOT / "Fabric.Data" / "Migrations"
PRODUCT_VERSION = "10.0.3"

MIGRATION_IDS = [
    "20260801000001_EnsureFabricSchemas",
    "20251226015500_AddIsClientFacingToBankAccountPairing",
    "20260114045300_FoundationalInvariantsSchema",
    "20260114063900_AddSentinelShadowModeTables",
    "20260114064600_AddSentinelLiveFireTables",
    "20260206223700_SeedJpmUsaFedOfacRestrictions",
    "20260206231300_ClearAllListedEntityAndAfricanRestrictions",
    "20260128022000_AddRailSyncSchema",
    "20260507000001_VaultReservationV2",
    "20260507000002_AddBlackscreenAttestations",
    "20260508000001_AddAllInMemoryToEFPersistence",
    "20260508000002_SeedVzUsdVault",
    "20260508000003_AddTreasuryReservationAuditColumns",
    "20260508000010_AddMovementOrchestratorFieldsToTransfers",
    "20260509000001_AddSettlementStatusToPaymentStatusView",
    "20260521000001_AddGenesisAnchors",
    "20260521000001_SeedKrakenVaultDataPlane",
    "20260521000002_SeedDeutscheVaultDataPlane",
    "20260524000001_SeedBankingPortalLinkedAccounts",
    "20260713000000_LinkBryanKmaUmaToBanking",
    "20260713010000_LinkBryanKcsaVaultsToBanking",
]

# Structural DDL backfill: every remaining Fabric.Data migration whose script is
# pure CREATE ... IF NOT EXISTS. Applying these closes the gap between the repo
# and the live database without creating a single row.
#
# Everything held back is listed in DEFERRED_MIGRATIONS below, each with its reason.
# PostgreSQL-only artifacts (retired/pg-fabric-migrations and the live mirrors in
# db/postgres/migrations) are deliberately outside this SQL Server applier.
STRUCTURAL_BACKFILL = [
    "20260115_AddTeamsIntegrationSchema",
    "20260115_AddTeamsIntegrationSchema.mssql",
    "20260613000001_AddFabricCryptoRelayWithdrawals",
    "20260731000001_AddBusinessSuiteEventStoreIndexes",
    "20260813000001_AddVaultOwnershipStructure",
    "20260814000001_AddVaultOwnershipSnapshots",
    "CreateCardOperationsTables",
]

MIGRATION_IDS = MIGRATION_IDS + STRUCTURAL_BACKFILL

# Every Fabric.Data .sql migration NOT in MIGRATION_IDS, with the reason it is held
# back. Nothing may sit outside both lists: assert_migration_coverage() fails when a
# script is neither applied nor deferred, so a new migration cannot be silently skipped.
DEFERRED_MIGRATIONS: dict[str, str] = {
    "20260914000001_AddBankRailAgentNode": "targets korenet_fabric explicitly and adds bank evidence immutability triggers and binding permission validation; requires target-database, compatibility-level and writer review",
    "20261011000001_WidenTreasuryTransferId.mssql": "widens live treasury transfer identifiers and drops/recreates the primary key; requires foreign-key/index dependency, locking and rollback review",
    "20261213_TeamsCardProgramEvidenceRegister.mssql": "adds the card-program evidence register and guarded index; release with the matching human-approval gate schema after evidence-writer and schema compatibility review",
    "20261213_TeamsCardProgramGates.mssql": "adds production card approval/execution state and a unique gate/program index; requires duplicate, approval lifecycle and paired evidence-register review",
    "20260918000001_AddBankRailSequenceOrdering": "adds bank shadow-ledger ordering constraints and uniqueness; requires base-schema, duplicate and writer compatibility review",
    "20260910000100_KoreIdDurableEntanglements.mssql": "adds entanglement mutation guards; requires writer and lifecycle review",
    "20260910000200_KoreIdEntanglementOutbox.mssql": "backfills outbox rows from existing entanglements; requires replay and delivery review",
    "20260914_TeamsApprovalDurability": "adds approval uniqueness constraints, nonce and outbox persistence; requires duplicate and approval lifecycle review",
    "20260914_TeamsApprovalDurability.mssql": "adds approval uniqueness constraints, nonce and outbox persistence (Azure SQL twin); requires duplicate and approval lifecycle review",
    "20260918000002_ShadowLedgerAmountNumeric": "converts monetary column types; LedgerEntryEntity already declares numeric(28,8) decimal and both writer and reader use decimal, so the live double precision column is the only half still unconverted and it rounds every write until this lands; held back because ledger DDL runs through the governed gate, not because the application is unready",
    "20260608180000_ActivateKoreOneBlackCard": "writes rows (1 DML) - card activation",
    "20260608193000_ActivateInvestecDebitCard": "writes rows (1 DML) - card activation",
    "AddKoreIdSupport": "STALE - T-SQL dialect (NVARCHAR, unquoted VaultRecords); no IF NOT EXISTS guard",
    "20261101000001_AddCrmSchema": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000002_AddQuestAttestationStore": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000003_AddKmaDurableStore": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000004_AddQgmIdentityRegistry": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000005_AddSovereignGovernance": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000006_AddTerritorialGovernance": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000007_AddTreasuryGrantStores": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000008_AddRecognitionStores": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000009_AddIfichStateStores": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261101000010_AddLiquidityRegistry": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261031_AddM365UniversalApprovalSchema.mssql": "adds approval request/stage/decision tables with uniqueness constraints; requires duplicate and approval lifecycle review",
    "20261122_TeamsApprovalOutboxPendingIndexes": "STALE - PostgreSQL dialect; superseded by the .mssql variant for Azure SQL",
    "20261122_TeamsApprovalOutboxPendingIndexes.mssql": "adds filtered pending indexes on teams.teams_approval_outbox (ONLINE build on a live table); requires owner-approved apply on KoreNetProd",
    "20261126000001_AddPayLocksXStore": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261126000003_AddAtomicSwapStore": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261218000001_AddGlAccountMappings": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20261218000002_WidenSettlementGlAccount": "STALE - PostgreSQL dialect; the T-SQL translation lives under Migrations/SqlServer/",
    "20260105_AddOpsControlPlaneSchema": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "20260107_AddDashboardSchema": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "20260523000001_AddEntitiesSchema": "STALE - PostgreSQL dialect (writes rows); no SQL Server translation exists; inert on Azure SQL",
    "20260523000002_AddCitibankNySovereignOverrideBackfill": "STALE - PostgreSQL dialect (backfill DML); no SQL Server translation exists; inert on Azure SQL",
    "20260524000000_FixCreditLinesPrecision": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "20260525173000_Link4one7VirtualCardToBryanMaiden": "STALE - PostgreSQL dialect (writes rows); no SQL Server translation exists; inert on Azure SQL",
    "20260607000001_SeedRoyalDragonVaults": "STALE - PostgreSQL dialect (seed DML); no SQL Server translation exists; inert on Azure SQL",
    "20260608200000_LinkBryanVaultsWalletsToBanking": "STALE - PostgreSQL dialect (writes rows); no SQL Server translation exists; inert on Azure SQL",
    "20260708000001_AddKoreIdRegistryTier2": "STALE - PostgreSQL dialect (writes rows); no SQL Server translation exists; inert on Azure SQL",
    "20260723021000_AddKoreIdForcedSettlementAttempts": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "20260906000001_ExtendGenesisAnchorColumns": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "20260910000100_KoreIdDurableEntanglements": "STALE - PostgreSQL dialect; the governed .mssql twin is separately deferred pending writer and lifecycle review",
    "20260910000200_KoreIdEntanglementOutbox": "STALE - PostgreSQL dialect; the governed .mssql twin is separately deferred pending replay and delivery review",
    "20261031_AddM365UniversalApprovalSchema": "STALE - PostgreSQL dialect; the governed .mssql twin is separately deferred pending approval lifecycle review",
    "20261220000001_RailsyncBankRailSchemaReconciliation": "already applied directly to KoreNetProd on 2026-12-20 outside EF history (see script header); non-idempotent ALTER reconciliation - recording in __EFMigrationsHistory needs a reviewed history-sync step",
    "AddUETRGenerationFunctions": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateAuditLedgerReAnchorTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateAuditVisibilityRepairsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateBeneficiariesTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateKoreIdAnchorsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateReAnchorBankAccountPairingsProcedure": "STALE - PostgreSQL dialect (procedure writes rows); no SQL Server translation exists; inert on Azure SQL",
    "CreateReAnchorLedgerTransactionsProcedure": "STALE - PostgreSQL dialect (procedure writes rows); no SQL Server translation exists; inert on Azure SQL",
    "CreateSettlementTransactionsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateStagedTransactionsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateULLSnapshotsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
    "CreateVaultForcedCreditsTable": "STALE - PostgreSQL dialect; no SQL Server translation exists; inert on Azure SQL",
}


def migration_sql_path(migration_id: str) -> Path | None:
    """Resolve a migration's SQL Server artifact.

    Most loose artifacts live directly in ``Fabric.Data/Migrations``; reviewed
    T-SQL ports may live in its ``SqlServer`` subdirectory under the original
    migration id (for example ShadowLedgerAmountNumeric).
    """
    for path in (
        MIGRATIONS_DIR / f"{migration_id}.sql",
        MIGRATIONS_DIR / "SqlServer" / f"{migration_id}.sql",
    ):
        if path.is_file():
            return path
    return None


def assert_migration_coverage() -> None:
    """Fail when a Fabric.Data .sql migration is neither applied nor explicitly deferred."""
    on_disk = {path.stem for path in MIGRATIONS_DIR.glob("*.sql")}
    accounted = set(MIGRATION_IDS) | set(DEFERRED_MIGRATIONS)
    unaccounted = sorted(on_disk - accounted)
    if unaccounted:
        raise RuntimeError(
            "Migration coverage gap - these Fabric.Data scripts are in neither "
            "MIGRATION_IDS nor DEFERRED_MIGRATIONS: "
            + ", ".join(unaccounted)
            + ". Add each to MIGRATION_IDS (pure guarded DDL) or to DEFERRED_MIGRATIONS with a reason."
        )

    missing_structural_files = sorted(
        migration_id
        for migration_id in STRUCTURAL_BACKFILL
        if migration_sql_path(migration_id) is None
    )
    if missing_structural_files:
        raise RuntimeError(
            "Migration file gap - these STRUCTURAL_BACKFILL entries have no SQL file: "
            + ", ".join(missing_structural_files)
        )

    missing_deferred_files = sorted(
        migration_id
        for migration_id in DEFERRED_MIGRATIONS
        if migration_sql_path(migration_id) is None
    )
    if missing_deferred_files:
        raise RuntimeError(
            "Migration file gap - these DEFERRED_MIGRATIONS entries have no SQL file: "
            + ", ".join(missing_deferred_files)
        )


def record_migration(cur, migration_id: str) -> None:
    cur.execute(
        "IF NOT EXISTS (SELECT 1 FROM [__EFMigrationsHistory] "
        "WHERE [MigrationId] = ?) "
        "INSERT INTO [__EFMigrationsHistory] ([MigrationId], [ProductVersion]) "
        "VALUES (?, ?)",
        (migration_id, migration_id, PRODUCT_VERSION),
    )


def table_exists(cur, table: str, schema: str = "dbo") -> bool:
    cur.execute(
        "SELECT CASE WHEN OBJECT_ID(?, 'U') IS NULL THEN 0 ELSE 1 END",
        (f"{schema}.{table}",),
    )
    return bool(cur.fetchone()[0])


def _split_batches(body: str) -> list[str]:
    """Split a T-SQL script on GO batch separators."""
    return [b.strip() for b in re.split(r"(?im)^\s*GO\s*$", body) if b.strip()]


def _execute_sql_script(cur, sql: str) -> int:
    """Execute a T-SQL script — pyodbc runs each GO batch in one execute."""
    batches = _split_batches(sql)
    for batch in batches:
        # The applier owns the transaction; a script that commits mid-run breaks
        # rollback-on-failure and escapes savepoint-based trial runs.
        head = batch.lstrip().split(None, 1)[0].upper() if batch.strip() else ""
        if head in {"COMMIT", "ROLLBACK", "BEGIN", "START", "SAVEPOINT"}:
            raise RuntimeError(
                f"migration contains transaction-control statement: {head}"
            )
        cur.execute(batch)
    return len(batches)


def apply_sql_file(cur, migration_id: str) -> None:
    path = migration_sql_path(migration_id)
    if path is None:
        raise FileNotFoundError(
            f"Missing SQL file for {migration_id}: {MIGRATIONS_DIR / f'{migration_id}.sql'}"
        )
    sql = path.read_text(encoding="utf-8")
    count = _execute_sql_script(cur, sql)
    print(f"  Executed SQL file: {path.name} ({count} statements)")


def apply_or_skip(
    cur, migration_id: str, already_applied: set[str], *, apply_fn
) -> None:
    if migration_id in already_applied:
        print(f"\n  {migration_id}: already applied, skipping")
        return
    print(f"\n=== Applying {migration_id} ===")
    apply_fn()
    record_migration(cur, migration_id)
    print("  Recorded in __EFMigrationsHistory")


def _ids_in(ids) -> str:
    return (
        "SELECT [MigrationId] FROM [__EFMigrationsHistory] "
        "WHERE [MigrationId] IN "
        "(SELECT CAST(value AS nvarchar(250)) FROM STRING_SPLIT(?, ','))"
    )


def main():
    assert_migration_coverage()

    conn_str = os.environ.get("FABRIC_DB_CONN", "").strip()
    if not conn_str:
        print("ERROR: FABRIC_DB_CONN not set", file=sys.stderr)
        sys.exit(1)
    conn = connect(conn_str, autocommit=False)
    cur = conn.cursor()

    cur.execute(_ids_in(MIGRATION_IDS), (",".join(MIGRATION_IDS),))
    already_applied = {r[0] for r in cur.fetchall()}
    print("Already in history:", already_applied or "(none)")

    # Schemas must exist before any migration that targets a non-public schema.
    apply_or_skip(
        cur,
        "20260801000001_EnsureFabricSchemas",
        already_applied,
        apply_fn=lambda: apply_sql_file(cur, "20260801000001_EnsureFabricSchemas"),
    )

    for structural_id in STRUCTURAL_BACKFILL:
        apply_or_skip(
            cur,
            structural_id,
            already_applied,
            apply_fn=lambda sid=structural_id: apply_sql_file(cur, sid),
        )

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

    # ── RailSync: history sync when full schema already live via EF ───────────
    mid_rail = "20260128022000_AddRailSyncSchema"
    if mid_rail not in already_applied:
        if table_exists(cur, "external_event", "railsync"):
            print(f"\n=== Recording {mid_rail} (railsync schema already present) ===")
            record_migration(cur, mid_rail)
            print("  Recorded in __EFMigrationsHistory")
        else:
            apply_or_skip(
                cur,
                mid_rail,
                already_applied,
                apply_fn=lambda: apply_sql_file(cur, mid_rail),
            )
    else:
        print(f"\n  {mid_rail}: already applied, skipping")

    # ── VaultReservationV2 ────────────────────────────────────────────────────
    apply_or_skip(
        cur,
        "20260507000001_VaultReservationV2",
        already_applied,
        apply_fn=lambda: apply_sql_file(cur, "20260507000001_VaultReservationV2"),
    )

    # ── AddBlackscreenAttestations ────────────────────────────────────────────
    mid0 = "20260507000002_AddBlackscreenAttestations"
    if mid0 not in already_applied:
        print(f"\n=== Applying {mid0} ===")
        apply_sql_file(cur, mid0)
    else:
        print(f"\n  {mid0}: already applied, skipping")

    # ── AddAllInMemoryToEFPersistence ─────────────────────────────────────────
    apply_or_skip(
        cur,
        "20260508000001_AddAllInMemoryToEFPersistence",
        already_applied,
        apply_fn=lambda: apply_sql_file(
            cur, "20260508000001_AddAllInMemoryToEFPersistence"
        ),
    )

    # ── SeedVzUsdVault ────────────────────────────────────────────────────────
    apply_or_skip(
        cur,
        "20260508000002_SeedVzUsdVault",
        already_applied,
        apply_fn=lambda: apply_sql_file(cur, "20260508000002_SeedVzUsdVault"),
    )

    # ── AddMovementOrchestratorFieldsToTransfers ──────────────────────────────
    mid1 = "20260508000010_AddMovementOrchestratorFieldsToTransfers"
    if mid1 not in already_applied:
        print(f"\n=== Applying {mid1} ===")
        cur.execute(
            """
            IF COL_LENGTH('TreasuryTransfers', 'Uetr') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [Uetr] nvarchar(36) NULL;
            IF COL_LENGTH('TreasuryTransfers', 'FailedAt') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [FailedAt] datetimeoffset NULL;
            IF COL_LENGTH('TreasuryTransfers', 'LastError') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [LastError] nvarchar(max) NULL;
            IF COL_LENGTH('TreasuryTransfers', 'AttemptCount') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [AttemptCount] int NOT NULL CONSTRAINT [DF_TreasuryTransfers_AttemptCount] DEFAULT 0;
            IF COL_LENGTH('TreasuryTransfers', 'ProcessingLeaseUntil') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [ProcessingLeaseUntil] datetimeoffset NULL;
            IF COL_LENGTH('TreasuryTransfers', 'MovementStatus') IS NULL
                ALTER TABLE [TreasuryTransfers] ADD [MovementStatus] nvarchar(20) NULL;
            """
        )
        print("  Columns confirmed (guarded ALTER)")
        cur.execute(
            """
            UPDATE [TreasuryTransfers]
               SET [MovementStatus] = 'PENDING',
                   [AttemptCount]   = 0
             WHERE [MovementStatus] IS NULL
               AND ([ProviderReference] IS NULL OR [ProviderReference] LIKE 'DEVIN-%')
            """
        )
        print(f"  Seeded PENDING rows: {cur.rowcount}")
        cur.execute(
            """
            UPDATE [TreasuryTransfers]
               SET [MovementStatus] = 'DISPATCHED'
             WHERE [MovementStatus] IS NULL
               AND [ProviderReference] IS NOT NULL
               AND [ProviderReference] NOT LIKE 'DEVIN-%'
            """
        )
        print(f"  Seeded DISPATCHED rows: {cur.rowcount}")
        record_migration(cur, mid1)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid1}: already applied, skipping")

    # ── AddSettlementStatusToPaymentStatusView ────────────────────────────────
    mid2 = "20260509000001_AddSettlementStatusToPaymentStatusView"
    if mid2 not in already_applied:
        print(f"\n=== Applying {mid2} ===")
        cur.execute(
            """
            IF COL_LENGTH('settlement.payment_status_view', 'settlement_status') IS NULL
                ALTER TABLE settlement.payment_status_view ADD settlement_status nvarchar(30) NULL;
            IF COL_LENGTH('settlement.payment_status_view', 'latest_ack_status') IS NULL
                ALTER TABLE settlement.payment_status_view ADD latest_ack_status nvarchar(30) NULL;
            IF COL_LENGTH('settlement.payment_status_view', 'hold_code') IS NULL
                ALTER TABLE settlement.payment_status_view ADD hold_code nvarchar(50) NULL;
            IF COL_LENGTH('settlement.payment_status_view', 'customer_visible') IS NULL
                ALTER TABLE settlement.payment_status_view ADD customer_visible bit NOT NULL CONSTRAINT [DF_psv_customer_visible] DEFAULT 0;
            IF COL_LENGTH('settlement.payment_status_view', 'funds_available') IS NULL
                ALTER TABLE settlement.payment_status_view ADD funds_available bit NOT NULL CONSTRAINT [DF_psv_funds_available] DEFAULT 0;
            """
        )
        print("  Columns confirmed (guarded ALTER)")
        record_migration(cur, mid2)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid2}: already applied, skipping")

    # ── AddGenesisAnchors ─────────────────────────────────────────────────────
    mid3 = "20260521000001_AddGenesisAnchors"
    if mid3 not in already_applied:
        print(f"\n=== Applying {mid3} ===")
        apply_sql_file(cur, mid3)
        record_migration(cur, mid3)
        print("  Recorded in __EFMigrationsHistory")
    else:
        print(f"\n  {mid3}: already applied, skipping")

    # ── Vault / banking portal data-plane seeds (SQL, idempotent) ─────────────
    for seed_id in (
        "20260521000001_SeedKrakenVaultDataPlane",
        "20260521000002_SeedDeutscheVaultDataPlane",
        "20260524000001_SeedBankingPortalLinkedAccounts",
        "20260713000000_LinkBryanKmaUmaToBanking",
        "20260713010000_LinkBryanKcsaVaultsToBanking",
    ):
        apply_or_skip(
            cur,
            seed_id,
            already_applied,
            apply_fn=lambda sid=seed_id: apply_sql_file(cur, sid),
        )

    conn.commit()
    print("\n=== All migrations committed ===")

    cur.execute(
        _ids_in(MIGRATION_IDS) + " ORDER BY [MigrationId]",
        (",".join(MIGRATION_IDS),),
    )
    applied = [r[0] for r in cur.fetchall()]
    print("Verified in history:", applied)
    missing = [m for m in MIGRATION_IDS if m not in applied]
    if missing:
        print("WARNING: still missing from history:", missing, file=sys.stderr)
        sys.exit(1)

    conn.close()


if __name__ == "__main__":
    main()
