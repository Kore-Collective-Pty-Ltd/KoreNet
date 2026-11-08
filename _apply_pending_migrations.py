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
import sys
from pathlib import Path

import psycopg2

REPO_ROOT = Path(__file__).resolve().parent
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
STRUCTURAL_BACKFILL = [
    "20260107_AddDashboardSchema",
    "20260115_AddTeamsIntegrationSchema",
    "20260613000001_AddFabricCryptoRelayWithdrawals",
    "20260723021000_AddKoreIdForcedSettlementAttempts",
    "20260731000001_AddBusinessSuiteEventStoreIndexes",
    "20260813000001_AddVaultOwnershipStructure",
    "20260814000001_AddVaultOwnershipSnapshots",
    "CreateAuditLedgerReAnchorTable",
    "CreateAuditVisibilityRepairsTable",
    "CreateBeneficiariesTable",
    "CreateCardOperationsTables",
    "CreateKoreIdAnchorsTable",
    "CreateStagedTransactionsTable",
    "CreateULLSnapshotsTable",
    "CreateVaultForcedCreditsTable",
    "20261031_AddM365UniversalApprovalSchema",
    "20261101000001_AddCrmSchema",
    "20261101000002_AddQuestAttestationStore",
    "20261101000003_AddKmaDurableStore",
    "20261101000004_AddQgmIdentityRegistry",
    "20261101000005_AddSovereignGovernance",
    "20261101000006_AddTerritorialGovernance",
    "20261101000007_AddTreasuryGrantStores",
    "20261101000008_AddRecognitionStores",
    "20261101000009_AddIfichStateStores",
    "20261101000010_AddLiquidityRegistry",
]

MIGRATION_IDS = MIGRATION_IDS + STRUCTURAL_BACKFILL

# Every Fabric.Data .sql migration NOT in MIGRATION_IDS, with the reason it is held
# back. Nothing may sit outside both lists: assert_migration_coverage() fails when a
# script is neither applied nor deferred, so a new migration cannot be silently skipped.
DEFERRED_MIGRATIONS: dict[str, str] = {
    "20260918000001_AddBankRailSequenceOrdering": "adds bank shadow-ledger ordering constraints and uniqueness; requires base-schema, duplicate and writer compatibility review",
    "20260906000001_ExtendGenesisAnchorColumns": "ALTERs existing Genesis anchor/audit tables and defaults; requires compatibility and provenance review",
    "20260910000100_KoreIdDurableEntanglements": "adds entanglement mutation guards; requires writer and lifecycle review",
    "20260910000200_KoreIdEntanglementOutbox": "backfills outbox rows from existing entanglements; requires replay and delivery review",
    "20260914000001_AddBankRailAgentNode": "adds bank-rail ledger tables and mutation guards; requires bank writer and role review",
    "20260914_TeamsApprovalDurability": "adds approval uniqueness constraints, nonce and outbox persistence; requires duplicate and approval lifecycle review",
    "20260918000002_ShadowLedgerAmountNumeric": "converts monetary column types; LedgerEntryEntity already declares numeric(28,8) decimal and both writer and reader use decimal, so the live double precision column is the only half still unconverted and it rounds every write until this lands; held back because ledger DDL runs through the governed gate, not because the application is unready",
    "20260105_AddOpsControlPlaneSchema": "writes rows (2 DML)",
    "20260523000001_AddEntitiesSchema": "writes rows (1 DML); also STALE - indexes credit_lines.kore_id, live column is operation_kore_id",
    "20260523000002_AddCitibankNySovereignOverrideBackfill": "writes rows (2 DML) - sovereign override backfill",
    "20260524000000_FixCreditLinesPrecision": "unguarded ALTER on credit-line money precision",
    "20260525173000_Link4one7VirtualCardToBryanMaiden": "writes rows (4 DML) - card linkage",
    "20260607000001_SeedRoyalDragonVaults": "writes rows (3 DML) - vault balances",
    "20260608180000_ActivateKoreOneBlackCard": "writes rows (1 DML) - card activation",
    "20260608193000_ActivateInvestecDebitCard": "writes rows (1 DML) - card activation",
    "20260608200000_LinkBryanVaultsWalletsToBanking": "writes rows (4 DML, no DDL) - vault/wallet to banking linkage",
    "20260708000001_AddKoreIdRegistryTier2": "writes rows (10 DML) alongside its DDL",
    "AddKoreIdSupport": "STALE - T-SQL dialect (NVARCHAR, unquoted VaultRecords); no IF NOT EXISTS guard",
    "AddUETRGenerationFunctions": "STALE - MySQL dialect (DELIMITER //); writes rows (1 DML)",
    "CreateReAnchorBankAccountPairingsProcedure": "writes rows (2 DML)",
    "CreateReAnchorLedgerTransactionsProcedure": "writes rows (10 DML) - ledger re-anchoring",
    "CreateSettlementTransactionsTable": "STALE - indexes bank_id; live table has bank_swift and no bank_id",
    "20260115_AddTeamsIntegrationSchema.mssql": "SQL Server (T-SQL) twin of the Postgres Teams schema; consumed by the Teams R1 review release runbook, not this runner",
    "20260914_TeamsApprovalDurability.mssql": "SQL Server (T-SQL) twin of the Postgres Teams durability migration; consumed by the Teams R1 review release runbook, not this runner",
    "20261031_AddM365UniversalApprovalSchema.mssql": "SQL Server (T-SQL) twin of the Postgres migration; applied through the sqlserver path, not this runner",
}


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

    missing_structural_files = sorted(set(STRUCTURAL_BACKFILL) - on_disk)
    if missing_structural_files:
        raise RuntimeError(
            "Migration file gap - these STRUCTURAL_BACKFILL entries have no SQL file: "
            + ", ".join(missing_structural_files)
        )

    missing_deferred_files = sorted(set(DEFERRED_MIGRATIONS) - on_disk)
    if missing_deferred_files:
        raise RuntimeError(
            "Migration file gap - these DEFERRED_MIGRATIONS entries have no SQL file: "
            + ", ".join(missing_deferred_files)
        )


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


def table_exists(cur, table: str, schema: str = "public") -> bool:
    cur.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
        )
        """,
        (schema, table),
    )
    return bool(cur.fetchone()[0])


def _split_statements(body: str) -> list[str]:
    """Split on semicolons that are not inside a string or a $tag$-quoted block."""
    statements: list[str] = []
    buf: list[str] = []
    i, n = 0, len(body)
    quote: str | None = None  # "'" or a full dollar tag such as "$$" or "$fn$"
    while i < n:
        ch = body[i]
        if quote is None:
            if ch == "'":
                quote = "'"
            elif ch == "$":
                end = body.find("$", i + 1)
                tag = body[i : end + 1] if end != -1 else ""
                if tag and all(c.isalnum() or c == "_" for c in tag[1:-1]):
                    quote = tag
                    buf.append(tag)
                    i += len(tag)
                    continue
            elif ch == ";":
                statements.append("".join(buf).strip())
                buf = []
                i += 1
                continue
        elif quote == "'":
            if ch == "'":
                quote = None
        elif body.startswith(quote, i):
            buf.append(quote)
            i += len(quote)
            quote = None
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return [s for s in statements if s]


def _execute_sql_script(cur, sql: str) -> int:
    """Execute a multi-statement SQL script (psycopg2 runs one statement per execute)."""
    lines = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        lines.append(line)
    statements = _split_statements("\n".join(lines))
    for stmt in statements:
        # The applier owns the transaction; a script that commits mid-run breaks
        # rollback-on-failure and escapes savepoint-based trial runs.
        head = stmt.lstrip().split(None, 1)[0].upper() if stmt.strip() else ""
        if head in {"COMMIT", "ROLLBACK", "BEGIN", "START", "SAVEPOINT"}:
            raise RuntimeError(
                f"migration contains transaction-control statement: {head}"
            )
        cur.execute(stmt)
    return len(statements)


def apply_sql_file(cur, migration_id: str) -> None:
    path = MIGRATIONS_DIR / f"{migration_id}.sql"
    if not path.exists():
        raise FileNotFoundError(f"Missing SQL file for {migration_id}: {path}")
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


def main():
    assert_migration_coverage()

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

    cur.execute(
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s)',
        (MIGRATION_IDS,),
    )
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

    # ── AddSettlementStatusToPaymentStatusView ────────────────────────────────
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
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s) ORDER BY "MigrationId"',
        (MIGRATION_IDS,),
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
