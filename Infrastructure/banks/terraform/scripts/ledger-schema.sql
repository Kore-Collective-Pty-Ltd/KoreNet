-- KoreNet per-bank ledger schema bootstrap (Azure SQL / T-SQL).
--
-- Applied once per per-bank schema inside the regional KoreNetProd database.
-- Produces a tamper-evident, append-only ledger using a hash-chain on each
-- row, plus triggers that refuse UPDATE / DELETE.
--
-- Invoked by Scripts/deploy_global.sh after `terraform apply` of a shard.
-- Run with: sqlcmd -b (ON_ERROR_STOP equivalent).

SET XACT_ABORT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'korenet_ledger')
    EXEC(N'CREATE SCHEMA korenet_ledger');
GO

-- ---------------------------------------------------------------------------
-- journal: append-only hash-chained ledger.
-- Each row carries:
--   prev_hash : sha256 of previous row's row_hash (chain anchor)
--   payload   : JSON operational record (transaction, audit event, etc.)
--   row_hash  : sha256(prev_hash || id || ts || actor || op || payload)
--
-- id is drawn from a SEQUENCE (not IDENTITY) so the INSTEAD OF INSERT trigger
-- can know the value before the row is stored — matching the PG bigserial +
-- BEFORE INSERT semantics.
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.sequences WHERE name = N'journal_seq' AND schema_id = SCHEMA_ID(N'korenet_ledger'))
    EXEC(N'CREATE SEQUENCE korenet_ledger.journal_seq AS bigint START WITH 1');
GO

IF OBJECT_ID(N'korenet_ledger.journal', N'U') IS NULL
BEGIN
    CREATE TABLE korenet_ledger.journal (
        id              bigint            NOT NULL PRIMARY KEY,
        ts              datetime2(7)      NOT NULL CONSTRAINT DF_journal_ts DEFAULT SYSUTCDATETIME(),
        actor           nvarchar(400)     NOT NULL,
        op              nvarchar(100)     NOT NULL,
        payload         nvarchar(max)     NOT NULL,
        prev_hash       varbinary(32)     NOT NULL,
        row_hash        varbinary(32)     NOT NULL,
        correlation_id  uniqueidentifier  NOT NULL CONSTRAINT DF_journal_corr DEFAULT NEWID()
    );

    CREATE INDEX journal_ts_idx          ON korenet_ledger.journal (ts);
    CREATE INDEX journal_actor_idx       ON korenet_ledger.journal (actor);
    CREATE INDEX journal_op_idx          ON korenet_ledger.journal (op);
    CREATE INDEX journal_correlation_idx ON korenet_ledger.journal (correlation_id);
END
GO

-- ---------------------------------------------------------------------------
-- journal chain-write trigger: serializes inserts via an application lock,
-- stamps prev_hash + row_hash, and refuses a forked predecessor.
-- ---------------------------------------------------------------------------
CREATE OR ALTER TRIGGER korenet_ledger.journal_chain_insert_trg
ON korenet_ledger.journal
INSTEAD OF INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Serialize hash-chain writes for this schema. Concurrent inserts would
    -- otherwise see the same predecessor row_hash and produce a forked chain.
    DECLARE @rc int;
    EXEC @rc = sys.sp_getapplock
        @Resource  = N'korenet_ledger_journal_chain',
        @LockMode  = 'Exclusive',
        @LockOwner = 'Transaction',
        @LockTimeout = 30000;
    IF @rc < 0
        THROW 50002, 'korenet_ledger.journal chain lock could not be acquired', 1;

    DECLARE @prev_hash varbinary(32) = (
        SELECT TOP 1 row_hash FROM korenet_ledger.journal ORDER BY id DESC);
    IF @prev_hash IS NULL
        SET @prev_hash = 0x0000000000000000000000000000000000000000000000000000000000000000;

    -- Chain rows in arrival order; multi-row batches stay linked.
    DECLARE @id bigint, @ts datetime2(7), @actor nvarchar(400), @op nvarchar(100),
            @payload nvarchar(max), @corr uniqueidentifier;

    DECLARE cur CURSOR LOCAL FAST_FORWARD FOR
        SELECT ts, actor, op, payload, correlation_id FROM inserted;
    OPEN cur;
    FETCH NEXT FROM cur INTO @ts, @actor, @op, @payload, @corr;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @id = NEXT VALUE FOR korenet_ledger.journal_seq;

        INSERT INTO korenet_ledger.journal
            (id, ts, actor, op, payload, prev_hash, row_hash, correlation_id)
        VALUES (
            @id, @ts, @actor, @op, @payload,
            @prev_hash,
            HASHBYTES('SHA2_256',
                @prev_hash
                + CONVERT(varbinary(max), CONVERT(varchar(30), @id))
                + CONVERT(varbinary(max), CONVERT(varchar(33), @ts, 126))
                + CONVERT(varbinary(max), @actor)
                + CONVERT(varbinary(max), @op)
                + CONVERT(varbinary(max), @payload)),
            @corr);

        SET @prev_hash = (SELECT row_hash FROM korenet_ledger.journal WHERE id = @id);
        FETCH NEXT FROM cur INTO @ts, @actor, @op, @payload, @corr;
    END
    CLOSE cur;
    DEALLOCATE cur;
END;
GO

-- ---------------------------------------------------------------------------
-- Refuse UPDATE / DELETE on journal — ledger is append-only.
-- (TRUNCATE is denied via ALTER permission policy on the app principal; SQL
-- Server has no TRUNCATE trigger.)
-- ---------------------------------------------------------------------------
CREATE OR ALTER TRIGGER korenet_ledger.journal_refuse_update_trg
ON korenet_ledger.journal
INSTEAD OF UPDATE
AS
BEGIN
    THROW 50001, 'korenet_ledger.journal is append-only (op=UPDATE)', 1;
END;
GO

CREATE OR ALTER TRIGGER korenet_ledger.journal_refuse_delete_trg
ON korenet_ledger.journal
INSTEAD OF DELETE
AS
BEGIN
    THROW 50001, 'korenet_ledger.journal is append-only (op=DELETE)', 1;
END;
GO

-- ---------------------------------------------------------------------------
-- ledger_verify_chain: integrity verification — confirms every row's
-- prev_hash matches the preceding row's row_hash, and that each row_hash is
-- the correct derivation. Returns the first inconsistent id, or NULL.
-- ---------------------------------------------------------------------------
CREATE OR ALTER FUNCTION korenet_ledger.ledger_verify_chain()
RETURNS bigint
AS
BEGIN
    DECLARE @bad bigint;

    -- 1) chain-anchor integrity: prev_hash must equal predecessor row_hash.
    SELECT TOP 1 @bad = j.id
    FROM korenet_ledger.journal j
    OUTER APPLY (
        SELECT TOP 1 p.row_hash
        FROM korenet_ledger.journal p
        WHERE p.id < j.id
        ORDER BY p.id DESC
    ) prev
    WHERE j.prev_hash <> ISNULL(prev.row_hash,
        0x0000000000000000000000000000000000000000000000000000000000000000)
    ORDER BY j.id;

    IF @bad IS NOT NULL
        RETURN @bad;

    -- 2) row-hash integrity: stored hash must equal the derivation.
    SELECT TOP 1 @bad = j.id
    FROM korenet_ledger.journal j
    WHERE j.row_hash <> HASHBYTES('SHA2_256',
            j.prev_hash
            + CONVERT(varbinary(max), CONVERT(varchar(30), j.id))
            + CONVERT(varbinary(max), CONVERT(varchar(33), j.ts, 126))
            + CONVERT(varbinary(max), j.actor)
            + CONVERT(varbinary(max), j.op)
            + CONVERT(varbinary(max), j.payload))
    ORDER BY j.id;

    RETURN @bad;
END;
GO
