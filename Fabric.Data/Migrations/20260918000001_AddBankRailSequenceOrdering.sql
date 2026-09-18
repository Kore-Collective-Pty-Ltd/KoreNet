-- ---------------------------------------------------------------------------
-- Bank rail: per-stream ordering for shadow-ledger observations.
--
-- DOCTRINE:
--   * stream_id + sequence_number are OPTIONAL. Events predating ordering stay
--     valid, and a bank that cannot supply a monotonic sequence is not blocked.
--   * The pair is all-or-nothing. A sequence with no stream cannot be ordered
--     against anything; a stream with no sequence orders nothing. A CHECK
--     enforces this rather than trusting producers.
--   * bank_shadow_ledger stays APPEND-ONLY. The consumer watermark is therefore
--     DERIVED (max sequence_number per stream), never stored and updated - an
--     UPDATE here is rejected by the existing trigger by design.
--   * A gap is reported, never closed by inference. Nothing in this migration
--     lets a later sequence imply the entries before it occurred.
--
-- Structural + idempotent. Creates no rows, moves no data, asserts no balance.
-- ---------------------------------------------------------------------------

ALTER TABLE railsync.bank_shadow_ledger
    ADD COLUMN IF NOT EXISTS stream_id       text,
    ADD COLUMN IF NOT EXISTS sequence_number bigint;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'bank_shadow_ledger_sequence_pairing_ck'
    ) THEN
        ALTER TABLE railsync.bank_shadow_ledger
            ADD CONSTRAINT bank_shadow_ledger_sequence_pairing_ck CHECK (
                (stream_id IS NULL AND sequence_number IS NULL)
                OR (stream_id IS NOT NULL AND sequence_number IS NOT NULL
                    AND sequence_number > 0)
            );
    END IF;
END $$;

-- Serves the watermark lookup (max per stream) and gap inspection.
CREATE INDEX IF NOT EXISTS bank_shadow_ledger_stream_sequence_idx
    ON railsync.bank_shadow_ledger (stream_id, sequence_number DESC)
    WHERE stream_id IS NOT NULL;

-- One observation per position in a stream. Without this a replayed producer
-- could write two different events claiming the same sequence, and the gap
-- detector would see a contiguous run that never happened.
CREATE UNIQUE INDEX IF NOT EXISTS bank_shadow_ledger_stream_position_uq
    ON railsync.bank_shadow_ledger (stream_id, sequence_number)
    WHERE stream_id IS NOT NULL;

COMMENT ON COLUMN railsync.bank_shadow_ledger.stream_id IS
    'Logical ordering stream. NULL means this observation is unordered, not that it is first.';
COMMENT ON COLUMN railsync.bank_shadow_ledger.sequence_number IS
    'Producer-assigned position within stream_id. Consumers derive the watermark as max() per stream; the table is append-only so it is never updated in place.';
COMMENT ON INDEX railsync.bank_shadow_ledger_stream_position_uq IS
    'Database-level guarantee that one position in a stream holds at most one observation.';
