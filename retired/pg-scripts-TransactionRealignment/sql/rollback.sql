<<<<<<< origin/main

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_name = 'settlement_transactions_backup_{{TS}}'
    ) THEN
        RAISE EXCEPTION 'Backup table settlement_transactions_backup_{{TS}} does not exist!';
    END IF;

    RAISE NOTICE 'Backup table verified. Proceeding with rollback...';
END $$;

CREATE TABLE IF NOT EXISTS settlement_transactions_pre_rollback_{{TS}} AS
SELECT * FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

BEGIN;

DELETE FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

INSERT INTO settlement_transactions
SELECT * FROM settlement_transactions_backup_{{TS}};

SELECT
    'Settlement Transactions Rollback' AS operation,
    COUNT(*) AS restored_records,
    SUM(amount) AS total_amount
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

COMMIT;

SELECT
    'Verification' AS check_type,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}}) AS backup_count,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})) AS current_count,
    CASE
        WHEN (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}}) =
             (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}))
        THEN 'SUCCESS'
        ELSE 'MISMATCH'
    END AS rollback_status;

DO $$
BEGIN
    RAISE NOTICE 'Rollback completed at: %', NOW();
    RAISE NOTICE 'Restored from backup: {{TS}}';
    RAISE NOTICE 'Pre-rollback snapshot saved as: settlement_transactions_pre_rollback_{{TS}}';
END $$;
=======

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_name = 'settlement_transactions_backup_{{TS}}'
    ) THEN
        RAISE EXCEPTION 'Backup table settlement_transactions_backup_{{TS}} does not exist!';
    END IF;

    RAISE NOTICE 'Backup table verified. Proceeding with rollback...';
END $$;

CREATE TABLE IF NOT EXISTS settlement_transactions_pre_rollback_{{TS}} AS
SELECT * FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

BEGIN;

DELETE FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

INSERT INTO settlement_transactions
SELECT * FROM settlement_transactions_backup_{{TS}};

SELECT
    'Settlement Transactions Rollback' AS operation,
    COUNT(*) AS restored_records,
    SUM(amount) AS total_amount
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}});

COMMIT;

SELECT
    'Verification' AS check_type,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}}) AS backup_count,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})) AS current_count,
    CASE
        WHEN (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}}) =
             (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}))
        THEN 'SUCCESS'
        ELSE 'MISMATCH'
    END AS rollback_status;

DO $$
BEGIN
    RAISE NOTICE 'Rollback completed at: %', NOW();
    RAISE NOTICE 'Restored from backup: {{TS}}';
    RAISE NOTICE 'Pre-rollback snapshot saved as: settlement_transactions_pre_rollback_{{TS}}';
END $$;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
