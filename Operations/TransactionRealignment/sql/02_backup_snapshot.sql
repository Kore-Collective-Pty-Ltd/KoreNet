

\echo '========================================='
\echo 'Creating Transaction Backup Snapshots'
\echo '========================================='
\echo ''

\echo '1. Backing up settlement_transactions...'

DO $$
DECLARE
    backup_table_name TEXT := 'settlement_transactions_backup_' || :'ts';
BEGIN
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I (LIKE settlement_transactions INCLUDING ALL)', backup_table_name);
    
    EXECUTE format('
        INSERT INTO %I
        SELECT * FROM settlement_transactions
        WHERE (
            status NOT IN (''SETTLED'', ''COMPLETED'', ''POSTED'', ''RECONCILED'')
            OR (status = ''SETTLED'' AND gl_posted = false)
            OR last_error IS NOT NULL
        )
        AND created_at >= NOW() - INTERVAL ''180 days''
    ', backup_table_name);
    
    RAISE NOTICE 'Created backup table: %', backup_table_name;
END $$;

\echo ''

\echo '2. Backing up StagedTransactions...'

DO $$
DECLARE
    backup_table_name TEXT := 'staged_transactions_backup_' || :'ts';
BEGIN
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I (LIKE "StagedTransactions" INCLUDING ALL)', backup_table_name);
    
    EXECUTE format('
        INSERT INTO %I
        SELECT * FROM "StagedTransactions"
        WHERE "State" = 0  -- Prepared state
        AND "PreparedAt" >= NOW() - INTERVAL ''180 days''
    ', backup_table_name);
    
    RAISE NOTICE 'Created backup table: %', backup_table_name;
END $$;

\echo ''

\echo '3. Backing up card_transactions...'

DO $$
DECLARE
    backup_table_name TEXT := 'card_transactions_backup_' || :'ts';
BEGIN
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I (LIKE card_transactions INCLUDING ALL)', backup_table_name);
    
    EXECUTE format('
        INSERT INTO %I
        SELECT * FROM card_transactions
        WHERE settlement_status IN (''PENDING'', ''FAILED'', NULL)
        AND created_at >= NOW() - INTERVAL ''180 days''
    ', backup_table_name);
    
    RAISE NOTICE 'Created backup table: %', backup_table_name;
END $$;

\echo ''

\echo '4. Backing up Vault records...'

DO $$
DECLARE
    backup_table_name TEXT := 'vaults_backup_' || :'ts';
BEGIN
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I (LIKE "Vaults" INCLUDING ALL)', backup_table_name);
    
    EXECUTE format('
        INSERT INTO %I
        SELECT * FROM "Vaults"
    ', backup_table_name);
    
    RAISE NOTICE 'Created backup table: %', backup_table_name;
END $$;

\echo ''

\echo '5. Creating backup metadata...'

CREATE TABLE IF NOT EXISTS realignment_backup_metadata (
    id SERIAL PRIMARY KEY,
    backup_timestamp TEXT NOT NULL,
    settlement_txn_count INTEGER,
    staged_txn_count INTEGER,
    card_txn_count INTEGER,
    vault_count INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    notes TEXT
);

DO $$
DECLARE
    settlement_count INTEGER;
    staged_count INTEGER;
    card_count INTEGER;
    vault_count INTEGER;
BEGIN
    EXECUTE format('SELECT COUNT(*) FROM settlement_transactions_backup_%s', :'ts') INTO settlement_count;
    EXECUTE format('SELECT COUNT(*) FROM staged_transactions_backup_%s', :'ts') INTO staged_count;
    EXECUTE format('SELECT COUNT(*) FROM card_transactions_backup_%s', :'ts') INTO card_count;
    EXECUTE format('SELECT COUNT(*) FROM vaults_backup_%s', :'ts') INTO vault_count;
    
    INSERT INTO realignment_backup_metadata (
        backup_timestamp,
        settlement_txn_count,
        staged_txn_count,
        card_txn_count,
        vault_count,
        notes
    ) VALUES (
        :'ts',
        settlement_count,
        staged_count,
        card_count,
        vault_count,
        'Pre-realignment backup snapshot'
    );
    
    RAISE NOTICE 'Backup metadata created:';
    RAISE NOTICE '  Settlement transactions: %', settlement_count;
    RAISE NOTICE '  Staged transactions: %', staged_count;
    RAISE NOTICE '  Card transactions: %', card_count;
    RAISE NOTICE '  Vaults: %', vault_count;
END $$;

\echo ''
\echo '========================================='
\echo 'Backup snapshot completed successfully'
\echo 'Timestamp: ' :'ts'
\echo '========================================='
