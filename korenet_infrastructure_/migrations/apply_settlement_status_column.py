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

import asyncpg

logger = logging.getLogger(__name__)

_COLUMNS: list[tuple[str, str]] = [
    ("settlement_status",   "TEXT NOT NULL DEFAULT 'PENDING'"),
    ("ledger_truth",        "TEXT NOT NULL DEFAULT 'UNVERIFIED'"),
    ("finality_at",         "TIMESTAMPTZ"),
    ("reconciled_at",       "TIMESTAMPTZ"),
    ("reconciliation_ref",  "TEXT"),
    ("settlement_cycle",    "TEXT"),
    ("ledger_hash",         "TEXT"),
]

_INDEXES = [
    ("idx_tx_legs_settlement_status", "transaction_legs(settlement_status)"),
    ("idx_tx_legs_ledger_truth",      "transaction_legs(ledger_truth)"),
    ("idx_tx_legs_finality_at",       "transaction_legs(finality_at) WHERE finality_at IS NOT NULL"),
]


async def _run(conn_str: str) -> dict:
    conn = await asyncpg.connect(conn_str)
    applied: list[str] = []
    skipped: list[str] = []
    try:
        async with conn.transaction():
            # 1. Check table exists
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
                "WHERE table_name = 'transaction_legs')"
            )
            if not exists:
                logger.warning("transaction_legs table does not exist — creating minimal shell")
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS transaction_legs (
                        id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        transaction_id   UUID NOT NULL,
                        current_state    TEXT NOT NULL DEFAULT 'CREATED',
                        created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
                applied.append("CREATE TABLE transaction_legs (shell)")

            # 2. Add missing columns
            for col_name, col_def in _COLUMNS:
                exists_col = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                    "WHERE table_name = 'transaction_legs' AND column_name = $1)",
                    col_name,
                )
                if not exists_col:
                    await conn.execute(
                        f"ALTER TABLE transaction_legs ADD COLUMN {col_name} {col_def}"
                    )
                    applied.append(f"ADD COLUMN {col_name}")
                    logger.info("Added column transaction_legs.%s", col_name)
                else:
                    skipped.append(f"column {col_name}")

            # 3. Backfill settlement_status from current_state where NULL / PENDING
            await conn.execute("""
                UPDATE transaction_legs
                SET settlement_status = CASE
                    WHEN current_state IN ('SETTLED','FINALIZED','COMPLETED') THEN 'SETTLED'
                    WHEN current_state IN ('FAILED','REJECTED','CANCELLED')   THEN 'REJECTED'
                    WHEN current_state IN ('PROCESSING','CLEARING')           THEN 'IN_PROGRESS'
                    ELSE 'PENDING'
                END
                WHERE settlement_status = 'PENDING' OR settlement_status IS NULL
            """)
            applied.append("BACKFILL settlement_status")

            # 4. Backfill ledger_truth
            await conn.execute("""
                UPDATE transaction_legs
                SET ledger_truth = CASE
                    WHEN settlement_status = 'SETTLED' AND ledger_hash IS NOT NULL THEN 'VERIFIED'
                    WHEN settlement_status = 'SETTLED'                             THEN 'PENDING_HASH'
                    ELSE 'UNVERIFIED'
                END
                WHERE ledger_truth = 'UNVERIFIED' OR ledger_truth IS NULL
            """)
            applied.append("BACKFILL ledger_truth")

            # 5. Create indexes
            for idx_name, idx_expr in _INDEXES:
                idx_exists = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM pg_indexes WHERE indexname = $1)", idx_name
                )
                if not idx_exists:
                    await conn.execute(
                        f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {idx_name} ON {idx_expr}"
                    )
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
    conn_str = conn_str or os.environ.get("KORENET_PG_CONNECTION_STRING", "")
    if not conn_str:
        raise ValueError("KORENET_PG_CONNECTION_STRING not set")
    return asyncio.run(_run(conn_str))


if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = run()
    print(json.dumps(result, indent=2))
