SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'korenet_graph')
    EXEC(N'CREATE SCHEMA korenet_graph');

IF OBJECT_ID(N'ledger.ledger_accounts', N'U') IS NULL
    THROW 51001, 'LedgerGraph prerequisite relation ledger.ledger_accounts is missing', 1;
IF OBJECT_ID(N'ledger.ledger_entries', N'U') IS NULL
    THROW 51001, 'LedgerGraph prerequisite relation ledger.ledger_entries is missing', 1;

EXEC(N'CREATE OR ALTER FUNCTION korenet_graph.stable_uuid(@p_value varchar(4000))
RETURNS uniqueidentifier
AS
BEGIN
    DECLARE @h char(32) = CONVERT(char(32), HASHBYTES(''MD5'', @p_value), 2);
    RETURN CONVERT(uniqueidentifier,
        SUBSTRING(@h, 1, 8) + ''-'' +
        SUBSTRING(@h, 9, 4) + ''-'' +
        SUBSTRING(@h, 13, 4) + ''-'' +
        SUBSTRING(@h, 17, 4) + ''-'' +
        SUBSTRING(@h, 21, 12));
END');

EXEC(N'CREATE OR ALTER VIEW korenet_graph.v_nodes_account AS
SELECT
    korenet_graph.stable_uuid(CONCAT(''ACCOUNT|'', a.account_id)) AS node_id,
    ''ACCOUNT'' AS node_type,
    a.account_id AS natural_key,
    (
        SELECT
            a.account_id,
            a.account_type,
            a.account_name,
            a.currency,
            a.status,
            a.balance_cents,
            a.available_balance_cents,
            a.pending_balance_cents,
            a.created_at,
            a.updated_at
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
    ) AS props
FROM ledger.ledger_accounts a');

EXEC(N'CREATE OR ALTER VIEW korenet_graph.v_nodes_tx AS
SELECT
    korenet_graph.stable_uuid(CONCAT(''TX|'', g.transaction_id)) AS node_id,
    ''TX'' AS node_type,
    g.transaction_id AS natural_key,
    (
        SELECT
            g.transaction_id,
            g.occurred_at,
            g.entry_count,
            JSON_QUERY(g.currencies_json) AS currencies
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
    ) AS props
FROM (
    SELECT
        e.transaction_id,
        MIN(e.created_at) AS occurred_at,
        COUNT_BIG(*) AS entry_count,
        (
            SELECT ''['' + STRING_AGG(''"'' + CONVERT(nvarchar(4000), d.currency) + ''"'', '','')
                    WITHIN GROUP (ORDER BY d.currency) + '']''
            FROM (
                SELECT DISTINCT e2.currency
                FROM ledger.ledger_entries e2
                WHERE e2.transaction_id = e.transaction_id
            ) d
        ) AS currencies_json
    FROM ledger.ledger_entries e
    WHERE e.transaction_id IS NOT NULL
    GROUP BY e.transaction_id
) g');

EXEC(N'CREATE OR ALTER VIEW korenet_graph.v_nodes_posting AS
SELECT
    korenet_graph.stable_uuid(CONCAT(''POSTING|'', e.entry_id)) AS node_id,
    ''POSTING'' AS node_type,
    e.entry_id AS natural_key,
    (
        SELECT
            e.entry_id,
            e.transaction_id,
            e.account_id,
            e.entry_type,
            e.amount_cents,
            e.currency,
            e.balance_after_cents,
            e.created_at AS occurred_at
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
    ) AS props
FROM ledger.ledger_entries e');

EXEC(N'CREATE OR ALTER VIEW korenet_graph.v_edges_tx_posting AS
SELECT
    korenet_graph.stable_uuid(
        CONCAT(''TX|'', e.transaction_id, ''|HAS_POSTING|POSTING|'', e.entry_id)
    ) AS edge_id,
    ''HAS_POSTING'' AS edge_type,
    ''TX'' AS from_type,
    e.transaction_id AS from_key,
    ''POSTING'' AS to_type,
    e.entry_id AS to_key,
    (
        SELECT
            e.account_id,
            e.created_at AS occurred_at
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
    ) AS props
FROM ledger.ledger_entries e
WHERE e.transaction_id IS NOT NULL');

EXEC(N'CREATE OR ALTER VIEW korenet_graph.v_edges_posting_account AS
SELECT
    korenet_graph.stable_uuid(
        CONCAT(''POSTING|'', e.entry_id, ''|POSTED_TO|ACCOUNT|'', e.account_id)
    ) AS edge_id,
    ''POSTED_TO'' AS edge_type,
    ''POSTING'' AS from_type,
    e.entry_id AS from_key,
    ''ACCOUNT'' AS to_type,
    e.account_id AS to_key,
    (
        SELECT
            e.entry_type,
            e.amount_cents,
            e.currency,
            e.account_id,
            e.created_at AS occurred_at
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
    ) AS props
FROM ledger.ledger_entries e');

COMMIT TRANSACTION;
