-- 20260524000000_FixCreditLinesPrecision.sql
-- =========================================================================
-- Promote credit_lines.limit_amount and credit_lines.utilisation from REAL
-- to DOUBLE PRECISION on environments that were bootstrapped from the
-- inline _ENTITIES_SCHEMA in korenet_infrastructure/persistence/pg_database.py.
--
-- Mirrors:
--   korenet_infrastructure/persistence/migrations/v004_fix_credit_lines_precision.py
--
-- Idempotent: ALTER TABLE only fires if the existing column type is REAL.
-- =========================================================================

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'credit_lines'
          AND column_name = 'limit_amount'
          AND data_type = 'real'
    ) THEN
        ALTER TABLE credit_lines
            ALTER COLUMN limit_amount TYPE DOUBLE PRECISION
            USING limit_amount::double precision;
    END IF;
END
$$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'credit_lines'
          AND column_name = 'utilisation'
          AND data_type = 'real'
    ) THEN
        ALTER TABLE credit_lines
            ALTER COLUMN utilisation TYPE DOUBLE PRECISION
            USING utilisation::double precision;
    END IF;
END
$$;
