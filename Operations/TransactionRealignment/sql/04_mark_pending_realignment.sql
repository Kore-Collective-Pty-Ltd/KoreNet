
\echo '========================================='
\echo 'Marking Transactions for Realignment'
\echo '========================================='
\echo ''

\echo '1. Ensuring realignment tracking columns exist...'

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'settlement_transactions' 
        AND column_name = 'realignment_status'
    ) THEN
        ALTER TABLE settlement_transactions 
        ADD COLUMN realignment_status TEXT;
        RAISE NOTICE 'Added realignment_status column';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'settlement_transactions' 
        AND column_name = 'realignment_requested_at'
    ) THEN
        ALTER TABLE settlement_transactions 
        ADD COLUMN realignment_requested_at TIMESTAMP;
        RAISE NOTICE 'Added realignment_requested_at column';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'settlement_transactions' 
        AND column_name = 'realignment_completed_at'
    ) THEN
        ALTER TABLE settlement_transactions 
        ADD COLUMN realignment_completed_at TIMESTAMP;
        RAISE NOTICE 'Added realignment_completed_at column';
    END IF;
END $$;

\echo ''

\echo '2. Creating realignment queue table...'

CREATE TABLE IF NOT EXISTS realignment_queue (
    id SERIAL PRIMARY KEY,
    transaction_id UUID NOT NULL,
    transaction_type TEXT NOT NULL, -- 'settlement', 'staged', 'card'
    priority INTEGER DEFAULT 5, -- 1=highest, 10=lowest
    status TEXT DEFAULT 'pending', -- 'pending', 'processing', 'completed', 'failed'
    reason TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    metadata JSONB
);

CREATE INDEX IF NOT EXISTS idx_realignment_queue_status ON realignment_queue(status);
CREATE INDEX IF NOT EXISTS idx_realignment_queue_priority ON realignment_queue(priority, created_at);
CREATE INDEX IF NOT EXISTS idx_realignment_queue_txn ON realignment_queue(transaction_id, transaction_type);

\echo 'Realignment queue table created'
\echo ''

\echo '3. Marking settlement transactions for realignment...'

BEGIN;

WITH candidates AS (
    SELECT id, payment_id, status, last_error
    FROM settlement_transactions
    WHERE (
        status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
        OR 
        (status = 'SETTLED' AND gl_posted = false)
        OR
        last_error IS NOT NULL
    )
    AND created_at >= NOW() - INTERVAL '180 days'
    AND (realignment_status IS NULL OR realignment_status != 'pending_realignment')
)
UPDATE settlement_transactions st
SET 
    realignment_status = 'pending_realignment',
    realignment_requested_at = NOW(),
    last_error = CASE 
        WHEN st.last_error IS NOT NULL 
        THEN st.last_error || ' [Marked for realignment]'
        ELSE 'Marked for realignment'
    END
FROM candidates c
WHERE st.id = c.id;

DO $$
DECLARE
    updated_count INTEGER;
BEGIN
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Marked % settlement transactions for realignment', updated_count;
END $$;

INSERT INTO realignment_queue (transaction_id, transaction_type, priority, reason, metadata)
SELECT 
    id,
    'settlement',
    CASE 
        WHEN last_error IS NOT NULL THEN 2 -- High priority for errors
        WHEN status = 'SETTLED' AND gl_posted = false THEN 3 -- Medium-high for unposted
        ELSE 5 -- Normal priority
    END,
    CASE 
        WHEN last_error IS NOT NULL THEN 'Has error: ' || SUBSTRING(last_error, 1, 100)
        WHEN status = 'SETTLED' AND gl_posted = false THEN 'Settled but not GL posted'
        ELSE 'Pending settlement'
    END,
    jsonb_build_object(
        'payment_id', payment_id,
        'status', status,
        'amount', amount,
        'currency', currency,
        'vault_id', vault_id,
        'uetr', uetr
    )
FROM settlement_transactions
WHERE realignment_status = 'pending_realignment'
AND realignment_requested_at >= NOW() - INTERVAL '5 minutes'
ON CONFLICT DO NOTHING;

COMMIT;

\echo ''

\echo '4. Marking staged transactions for realignment...'

BEGIN;

INSERT INTO realignment_queue (transaction_id, transaction_type, priority, reason, metadata)
SELECT 
    "Id",
    'staged',
    CASE 
        WHEN "ExpiresAt" < NOW() THEN 1 -- Highest priority for expired
        ELSE 4 -- Medium priority
    END,
    CASE 
        WHEN "ExpiresAt" < NOW() THEN 'Expired in Prepared state'
        ELSE 'Stuck in Prepared state'
    END,
    jsonb_build_object(
        'vault_id', "VaultId",
        'type', "Type",
        'amount', "Amount",
        'currency', "Currency",
        'prepared_at', "PreparedAt",
        'expires_at', "ExpiresAt"
    )
FROM "StagedTransactions"
WHERE "State" = 0  -- Prepared
AND "PreparedAt" >= NOW() - INTERVAL '180 days'
AND "Id" NOT IN (SELECT transaction_id FROM realignment_queue WHERE transaction_type = 'staged')
ON CONFLICT DO NOTHING;

DO $$
DECLARE
    inserted_count INTEGER;
BEGIN
    GET DIAGNOSTICS inserted_count = ROW_COUNT;
    RAISE NOTICE 'Added % staged transactions to realignment queue', inserted_count;
END $$;

COMMIT;

\echo ''

\echo '5. Marking card transactions for realignment...'

BEGIN;

INSERT INTO realignment_queue (transaction_id, transaction_type, priority, reason, metadata)
SELECT 
    id::UUID,
    'card',
    CASE 
        WHEN settlement_status = 'FAILED' THEN 2 -- High priority for failed
        ELSE 6 -- Lower priority for pending
    END,
    CASE 
        WHEN settlement_status = 'FAILED' THEN 'Settlement failed'
        ELSE 'Pending settlement'
    END,
    jsonb_build_object(
        'card_id', card_id,
        'vault_id', vault_id,
        'transaction_type', transaction_type,
        'amount', amount,
        'currency', currency,
        'settlement_status', settlement_status,
        'transaction_status', transaction_status
    )
FROM card_transactions
WHERE settlement_status IN ('PENDING', 'FAILED', NULL)
AND created_at >= NOW() - INTERVAL '180 days'
AND id::TEXT NOT IN (SELECT transaction_id::TEXT FROM realignment_queue WHERE transaction_type = 'card')
ON CONFLICT DO NOTHING;

DO $$
DECLARE
    inserted_count INTEGER;
BEGIN
    GET DIAGNOSTICS inserted_count = ROW_COUNT;
    RAISE NOTICE 'Added % card transactions to realignment queue', inserted_count;
END $$;

COMMIT;

\echo ''

\echo '6. Realignment Queue Summary'
\echo '----------------------------'

SELECT 
    transaction_type,
    status,
    priority,
    COUNT(*) AS count,
    MIN(created_at) AS oldest,
    MAX(created_at) AS newest
FROM realignment_queue
GROUP BY transaction_type, status, priority
ORDER BY priority, transaction_type;

\echo ''

\echo '7. Top Priority Realignment Items (Next 20)'
\echo '-------------------------------------------'

SELECT 
    id AS queue_id,
    transaction_id,
    transaction_type,
    priority,
    reason,
    created_at,
    metadata->>'payment_id' AS payment_id,
    metadata->>'amount' AS amount,
    metadata->>'currency' AS currency
FROM realignment_queue
WHERE status = 'pending'
ORDER BY priority ASC, created_at ASC
LIMIT 20;

\echo ''
\echo '========================================='
\echo 'Transactions marked for realignment'
\echo 'Ready to trigger realignment job'
\echo '========================================='
