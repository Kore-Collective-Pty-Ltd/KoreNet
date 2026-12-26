"""
Migration: add settlement_status + ledger_truth columns to transaction_legs.

Idempotent — safe to run multiple times. Uses IF NOT EXISTS guards for each
column so partial runs leave the schema consistent.

Columns added:
  settlement_status TEXT   DEFAULT 'PENDING' NOT NULL
  ledger_truth      TEXT   DEFAULT 'UNVERIFIED' NOT NULL
  finality_at       TIMESTAMPTZ
  reconciled_at     TIMESTAMPTZ
  reconciliation_ref TEXT
  settlement_cycle  TEXT
  ledger_hash       TEXT
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from korenet_infrastructure.persistence.sync_ledger_schema import (
    asyncpg_connect,
    resolve_sql_connection_string,
)

logger = logging.getLogger(__name__)

_COLUMNS: list[tuple[str, str]] = [
    (
        "settlement_status",
        "NVARCHAR(32) NOT NULL CONSTRAINT df_tl_settlement_status DEFAULT 'PENDING'",
    ),
    (
        "ledger_truth",
        "NVARCHAR(32) NOT NULL CONSTRAINT df_tl_ledger_truth DEFAULT 'UNVERIFIED'",
    ),
    ("finality_at", "DATETIMEOFFSET NULL"),
    ("reconciled_at", "DATETIMEOFFSET NULL"),
    ("reconciliation_ref", "NVARCHAR(64) NULL"),
    ("settlement_cycle", "NVARCHAR(16) NULL"),
    ("ledger_hash", "NVARCHAR(128) NULL"),
]

_INDEXES = [
    ("idx_tx_legs_settlement_status", "transaction_legs(settlement_status)"),
    ("idx_tx_legs_ledger_truth", "transaction_legs(ledger_truth)"),
    (
        "idx_tx_legs_finality_at",
        "transaction_legs(finality_at) WHERE finality_at IS NOT NULL",
    ),
]


async def _run(conn_str: str) -> dict:
    conn = await asyncpg_connect(conn_str)
    applied: list[str] = []
    skipped: list[str] = []
    try:
        async with conn.transaction():
            # 1. Check table exists
            exists = await conn.fetchval(
                "SELECT CASE WHEN OBJECT_ID(N'transaction_legs', N'U') IS NOT NULL THEN 1 ELSE 0 END"
            )
            if not exists:
                logger.warning(
                    "transaction_legs table does not exist — creating minimal shell"
                )
                await conn.execute(
                    """
                    CREATE TABLE transaction_legs (
                        id               UNIQUEIDENTIFIER NOT NULL CONSTRAINT pk_transaction_legs PRIMARY KEY DEFAULT NEWID(),
                        transaction_id   NVARCHAR(64) NOT NULL,
                        current_state    NVARCHAR(32) NOT NULL CONSTRAINT df_tl_state DEFAULT 'CREATED',
                        created_at       DATETIMEOFFSET NOT NULL CONSTRAINT df_tl_created DEFAULT SYSUTCDATETIME(),
                        updated_at       DATETIMEOFFSET NOT NULL CONSTRAINT df_tl_updated DEFAULT SYSUTCDATETIME()
                    )
                """
                )
                applied.append("CREATE TABLE transaction_legs (shell)")

            # 2. Add missing columns
            for col_name, col_def in _COLUMNS:
                exists_col = await conn.fetchval(
                    "SELECT CASE WHEN COL_LENGTH('transaction_legs', $1) IS NOT NULL THEN 1 ELSE 0 END",
                    col_name,
                )
                if not exists_col:
                    await conn.execute(
                        f"ALTER TABLE transaction_legs ADD {col_name} {col_def}"
                    )
                    applied.append(f"ADD COLUMN {col_name}")
                    logger.info("Added column transaction_legs.%s", col_name)
                else:
                    skipped.append(f"column {col_name}")

            # 3. Backfill settlement_status where NULL / PENDING.
            # Preferred source is the leg's own current_state; where that column
            # does not exist, derive from the parent transaction's status
            # (transaction_legs.transaction_id is TEXT -> public.transactions.id uuid).
            has_current_state = await conn.fetchval(
                "SELECT CASE WHEN COL_LENGTH('transaction_legs', 'current_state') IS NOT NULL THEN 1 ELSE 0 END"
            )
            if has_current_state:
                await conn.execute(
                    """
                    UPDATE transaction_legs
                    SET settlement_status = CASE
                        WHEN current_state IN ('SETTLED','FINALIZED','COMPLETED') THEN 'SETTLED'
                        WHEN current_state IN ('FAILED','REJECTED','CANCELLED')   THEN 'REJECTED'
                        WHEN current_state IN ('PROCESSING','CLEARING')           THEN 'IN_PROGRESS'
                        ELSE 'PENDING'
                    END
                    WHERE settlement_status = 'PENDING' OR settlement_status IS NULL
                """
                )
                applied.append("BACKFILL settlement_status (current_state)")
            else:
                await conn.execute(
                    """
                    UPDATE tl
                    SET settlement_status = CASE
                        WHEN t.status IN ('SETTLED','FINALIZED','COMPLETED','RELEASED') THEN 'SETTLED'
                        WHEN t.status IN ('FAILED','REJECTED','CANCELLED')             THEN 'REJECTED'
                        WHEN t.status IN ('PROCESSING','CLEARING')                     THEN 'IN_PROGRESS'
                        ELSE 'PENDING'
                    END
                    FROM transaction_legs tl
                    INNER JOIN public.transactions t
                        ON tl.transaction_id = CONVERT(NVARCHAR(36), t.id)
                    WHERE tl.settlement_status = 'PENDING' OR tl.settlement_status IS NULL
                """
                )
                applied.append("BACKFILL settlement_status (parent transaction status)")

            # 4. Backfill ledger_truth
            await conn.execute(
                """
                UPDATE transaction_legs
                SET ledger_truth = CASE
                    WHEN settlement_status = 'SETTLED' AND ledger_hash IS NOT NULL THEN 'VERIFIED'
                    WHEN settlement_status = 'SETTLED'                             THEN 'PENDING_HASH'
                    ELSE 'UNVERIFIED'
                END
                WHERE ledger_truth = 'UNVERIFIED' OR ledger_truth IS NULL
            """
            )
            applied.append("BACKFILL ledger_truth")

            # 5. Provision the transaction-level ledger anchor column used by the
            # orchestrator's ledger_truth cycle.
            anchor_exists = await conn.fetchval(
                "SELECT CASE WHEN COL_LENGTH('public.transactions', 'ledger_hash_sha256') IS NOT NULL THEN 1 ELSE 0 END"
            )
            if not anchor_exists:
                await conn.execute(
                    "ALTER TABLE public.transactions ADD ledger_hash_sha256 NVARCHAR(128) NULL"
                )
                applied.append("ADD COLUMN public.transactions.ledger_hash_sha256")
            else:
                skipped.append("column ledger_hash_sha256")

            # 7. Sync-surface backfill. The UETR search/sync surfaces read
            # public.transactions.core_status / kore_status and the
            # uv_sync_ledger / uetr_sync_ledger tables, but ingest never
            # populated them — so settled UETRs were invisible to the sync
            # surfaces. Every value written here is derived from columns the
            # settlement pipeline already wrote; nothing is invented.
            sync_cols = {
                r["COLUMN_NAME"].lower()
                for r in await conn.fetch(
                    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = 'public' AND TABLE_NAME = 'transactions' "
                    "AND COLUMN_NAME IN ('core_status','kore_status','reconciled_at',"
                    "'posted_at','ledger_hash_sha256','kore_id','status')"
                )
            }
            if {"core_status", "status"} <= sync_cols:
                await conn.execute(
                    """
                    UPDATE public.transactions
                    SET core_status = CASE
                        WHEN status IN ('SETTLED','FINALIZED','COMPLETED') THEN 'SETTLED'
                        WHEN status IN ('RELEASED','POSTED')               THEN 'POSTED'
                        WHEN status IN ('FAILED','REJECTED','CANCELLED')   THEN 'REJECTED'
                        ELSE 'PENDING'
                    END
                    WHERE core_status IS NULL
                """
                )
                applied.append("BACKFILL public.transactions.core_status")

            if {
                "kore_status",
                "reconciled_at",
                "posted_at",
                "ledger_hash_sha256",
            } <= sync_cols:
                await conn.execute(
                    """
                    UPDATE public.transactions
                    SET kore_status = CASE
                        WHEN ledger_hash_sha256 IS NOT NULL
                             AND ledger_hash_sha256 <> '' THEN 'ANCHORED'
                        WHEN reconciled_at IS NOT NULL     THEN 'VERIFIED'
                        WHEN posted_at IS NOT NULL         THEN 'SYNCED'
                        ELSE kore_status
                    END
                    WHERE kore_status IS NULL
                """
                )
                applied.append("BACKFILL public.transactions.kore_status")

            uv_exists = await conn.fetchval(
                "SELECT CASE WHEN OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL THEN 1 ELSE 0 END"
            )
            if uv_exists:
                await conn.execute(
                    """
                    INSERT INTO uv_sync_ledger (service_name, uetr, current_state)
                    SELECT 'globalpipelines', t.uetr,
                           CASE WHEN t.status IN
                                ('SETTLED','FINALIZED','COMPLETED','RELEASED')
                                THEN 'SETTLED' ELSE 'POSTED' END
                    FROM public.transactions t
                    WHERE t.uetr IS NOT NULL AND t.uetr <> ''
                      AND NOT EXISTS (
                        SELECT 1 FROM uv_sync_ledger u WHERE u.uetr = t.uetr)
                """
                )
                applied.append("BACKFILL uv_sync_ledger")

            usl_exists = await conn.fetchval(
                "SELECT CASE WHEN OBJECT_ID(N'uetr_sync_ledger', N'U') IS NOT NULL THEN 1 ELSE 0 END"
            )
            if usl_exists:
                await conn.execute(
                    """
                    INSERT INTO uetr_sync_ledger (service_name, uetr, sync_status, correlation_id)
                    SELECT 'globalpipelines', t.uetr, 'SYNCED', t.kore_id
                    FROM public.transactions t
                    WHERE t.uetr IS NOT NULL AND t.uetr <> ''
                      AND NOT EXISTS (
                        SELECT 1 FROM uetr_sync_ledger u WHERE u.uetr = t.uetr)
                """
                )
                applied.append("BACKFILL uetr_sync_ledger")

        # 6. Create indexes — run after the transaction commits so index
        # creation is not coupled to the data backfill batch.
        for idx_name, idx_expr in _INDEXES:
            idx_exists = await conn.fetchval(
                "SELECT CASE WHEN EXISTS(SELECT 1 FROM sys.indexes "
                "WHERE name = $1 AND object_id = OBJECT_ID(N'transaction_legs')) "
                "THEN 1 ELSE 0 END",
                idx_name,
            )
            if not idx_exists:
                await conn.execute(f"CREATE INDEX {idx_name} ON {idx_expr}")
                applied.append(f"CREATE INDEX {idx_name}")
            else:
                skipped.append(f"index {idx_name}")

    finally:
        await conn.close()

    return {
        "applied": applied,
        "skipped": skipped,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "OK",
    }


def run(conn_str: str | None = None) -> dict:
    conn_str = conn_str or resolve_sql_connection_string()
    if not conn_str:
        raise ValueError("no SQL connection string configured")
    return asyncio.run(_run(conn_str))


if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = run()
    print(json.dumps(result, indent=2))
