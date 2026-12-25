# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
# Azure SQL port (pg2sql wave 2). Targets the [fabric] sync-status tables that
# db/azure-sql/010_consolidated.sql owns:
#   fabric.uetr_sync_ledger, fabric.uv_sync_ledger,
#   fabric.rail_sync_ledger, fabric.ledger_sync_status
# This script no longer runs DDL. The tables must already exist, and the W19
# nullable relaxation of ledger_sync_status must already be applied
# (db/azure-sql/185_root_writers_migrations.sql). Fail-closed preflight below.
# The id columns have no IDENTITY on Azure SQL, so each insert allocates
# MAX(id)+1 under UPDLOCK/HOLDLOCK inside one transaction.
import sys
from pathlib import Path

# W24/W26 credential hygiene: no inline host/user/password. The connection
# string comes from the environment / Key Vault via _sql_env
# (KORENET_SQL_CONNECTION_STRING), fail-closed when unset.
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

SERVICES = [
    "KoreOracle",
    "KorePulse",
    "KoreValues",
    "KoreID",
    "KoreRouter",
    "KoreNow",
    "KoreOrchestrator",
    "KorePay",
    "KoreVault",
    "KoreBridge",
    "KoreCard",
    "KoreExchange",
    "KoreSettlement",
    "KoreLedger",
    "KoreMesh",
    "Sentinel",
    "Watchdog",
    "KoreISO",
    "Treasury",
    "KORS",
    "KoreNation",
    "KoreTunnel",
    "KoreGlobal",
    "KoreAudit",
    "KoreQuantum",
    "KoreSafe",
    "GlobalMesh",
    "LICK",
    "PaymentReconciliation",
    "PaymentFinality",
    "RailSync",
    "KorePassport",
    "KoreGuard",
    "Escrow",
    "ULL",
    "KoreSwiftNet",
    "SmartContracts",
    "Stablecoin",
    "OmniView",
    "KoreOrch",
    "FX",
    "OnOffRamp",
    "GSSC",
    "PayBlockX",
    "PayLocksX",
    "Sahara",
    "KorePayX",
    "KoreTradeX",
    "KoreDex",
    "KoreNext",
    "KoreTreasury",
    "KoreOps",
    "KoreChain",
    "GBCC",
    "SatelliteMesh",
    "KoreReconcile",
    "KoreRecognition",
    "KESF",
    "engines_router",
]
RAILS = ["SWIFT", "SEPA", "FEDWIRE", "ACH", "RTGS", "SADC", "CHAPS", "TARGETS2"]

SCHEMA = "fabric"
SYNC_TABLES = (
    "uetr_sync_ledger",
    "uv_sync_ledger",
    "rail_sync_ledger",
    "ledger_sync_status",
)

# ---------------------------------------------------------------------------
# W19-MICRO truthNote: ledger_sync_status.drift_score / unreconciled_count
# were seeded as literal 0/0 — asserting "zero drift, fully reconciled" for
# every service with no measurement ever taken. NULL now means "never
# measured" (fail-closed); consumers must treat NULL as not-synced.
# Columns are made nullable (db/azure-sql/185_root_writers_migrations.sql)
# and the seed writes NULL. Prior fabricated 0/0 rows for the seeded services
# are corrected to NULL — no drift-measurement writer exists for this table.
# ---------------------------------------------------------------------------

INSERT_UETR = (
    "INSERT INTO fabric.uetr_sync_ledger (id, service_name, uetr, sync_status, updated_at, created_at) "
    "SELECT ISNULL(MAX(id), 0) + 1, ?, ?, 'UNVERIFIED', SYSUTCDATETIME(), SYSUTCDATETIME() "
    "FROM fabric.uetr_sync_ledger WITH (UPDLOCK, HOLDLOCK)"
)
INSERT_UV = (
    "INSERT INTO fabric.uv_sync_ledger (id, service_name, current_state, transition_count, updated_at, created_at) "
    "SELECT ISNULL(MAX(id), 0) + 1, ?, 'UNVERIFIED', 0, SYSUTCDATETIME(), SYSUTCDATETIME() "
    "FROM fabric.uv_sync_ledger WITH (UPDLOCK, HOLDLOCK)"
)
INSERT_RAIL = (
    "INSERT INTO fabric.rail_sync_ledger (id, service_name, rail_name, is_synced, updated_at, created_at) "
    "SELECT ISNULL(MAX(id), 0) + 1, ?, ?, 0, SYSUTCDATETIME(), SYSUTCDATETIME() "
    "FROM fabric.rail_sync_ledger WITH (UPDLOCK, HOLDLOCK)"
)
# W19-MICRO: NULL = never measured (was fabricated 0/0 = "perfectly
# reconciled"). drift_score/unreconciled_count have no measurement
# writer — honest absence, not a fake clean bill.
INSERT_LEDGER_STATUS = (
    "INSERT INTO fabric.ledger_sync_status (id, service_name, drift_score, unreconciled_count, updated_at, created_at) "
    "SELECT ISNULL(MAX(id), 0) + 1, ?, NULL, NULL, SYSUTCDATETIME(), SYSUTCDATETIME() "
    "FROM fabric.ledger_sync_status WITH (UPDLOCK, HOLDLOCK)"
)


def preflight(cur):
    """Fail closed unless the Azure SQL tables and the W19 relaxation exist."""
    placeholders = ", ".join("?" for _ in SYNC_TABLES)
    cur.execute(
        "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
        f"WHERE TABLE_SCHEMA = ? AND TABLE_NAME IN ({placeholders})",
        (SCHEMA, *SYNC_TABLES),
    )
    present = {r[0] for r in cur.fetchall()}
    missing = [t for t in SYNC_TABLES if t not in present]
    if missing:
        raise RuntimeError(
            f"FAIL-CLOSED: missing Azure SQL tables {[f'{SCHEMA}.{t}' for t in missing]} — "
            "apply db/azure-sql/010_consolidated.sql first (this script runs no DDL)."
        )
    cur.execute(
        "SELECT COLUMN_NAME, IS_NULLABLE FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = 'ledger_sync_status' "
        "AND COLUMN_NAME IN ('drift_score', 'unreconciled_count')",
        (SCHEMA,),
    )
    not_null = [r[0] for r in cur.fetchall() if str(r[1]).upper() != "YES"]
    if not_null:
        raise RuntimeError(
            f"FAIL-CLOSED: fabric.ledger_sync_status columns {not_null} are NOT NULL — "
            "apply db/azure-sql/185_root_writers_migrations.sql first. Refusing to "
            "seed fabricated 0/0 drift values (W19-MICRO)."
        )


def seed(conn):
    cur = conn.cursor()
    preflight(cur)
    print("Tables verified")

    for svc in SERVICES:
        cur.execute(INSERT_UETR, (svc, f"BOOT-{svc}"))
        cur.execute(INSERT_UV, (svc,))
        for rail in RAILS:
            cur.execute(INSERT_RAIL, (svc, rail))
        cur.execute(INSERT_LEDGER_STATUS, (svc,))

    # Correct previously seeded fabricated 0/0 rows for these services.
    placeholders = ", ".join("?" for _ in SERVICES)
    cur.execute(
        "UPDATE fabric.ledger_sync_status SET drift_score = NULL, unreconciled_count = NULL "
        f"WHERE service_name IN ({placeholders}) AND drift_score = 0 AND unreconciled_count = 0",
        tuple(SERVICES),
    )
    cur.close()


def main(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = connect(autocommit=False)
    try:
        seed(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if own_conn:
            conn.close()
    print(f"Seeded {len(SERVICES)} services x 4 tables")


if __name__ == "__main__":
    main()
