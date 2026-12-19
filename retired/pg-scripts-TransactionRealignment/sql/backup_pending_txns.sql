<<<<<<< origin/main

CREATE TABLE IF NOT EXISTS settlement_transactions_backup_{{TS}} (LIKE settlement_transactions INCLUDING ALL);

INSERT INTO settlement_transactions_backup_{{TS}}
SELECT * FROM settlement_transactions
WHERE (
    status NOT IN ('posted', 'completed', 'settled')
    OR gl_posted = false
    OR error_message IS NOT NULL
)
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'settlement_transactions_backup_{{TS}}' AS backup_table,
    COUNT(*) AS backed_up_records,
    MIN(created_at) AS earliest_record,
    MAX(created_at) AS latest_record,
    SUM(amount) AS total_amount
FROM settlement_transactions_backup_{{TS}};

DO $$
BEGIN
    RAISE NOTICE 'Backup completed at: %', NOW();
    RAISE NOTICE 'Backup timestamp: {{TS}}';
    RAISE NOTICE 'Tables created: settlement_transactions_backup_{{TS}}';
END $$;
=======

CREATE TABLE IF NOT EXISTS settlement_transactions_backup_{{TS}} (LIKE settlement_transactions INCLUDING ALL);

INSERT INTO settlement_transactions_backup_{{TS}}
SELECT * FROM settlement_transactions
WHERE (
    status NOT IN ('posted', 'completed', 'settled')
    OR gl_posted = false
    OR error_message IS NOT NULL
)
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'settlement_transactions_backup_{{TS}}' AS backup_table,
    COUNT(*) AS backed_up_records,
    MIN(created_at) AS earliest_record,
    MAX(created_at) AS latest_record,
    SUM(amount) AS total_amount
FROM settlement_transactions_backup_{{TS}};

DO $$
BEGIN
    RAISE NOTICE 'Backup completed at: %', NOW();
    RAISE NOTICE 'Backup timestamp: {{TS}}';
    RAISE NOTICE 'Tables created: settlement_transactions_backup_{{TS}}';
END $$;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
