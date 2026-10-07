-- 040_seed_ef_history.sql
-- PD-9 resolution (owner decision 2026-10-05): seed, do not replay.
--
-- For databases where tables were created by hand-SQL (010_consolidated.sql /
-- 020_supplementary.sql / spec-generated scripts) BEFORE the EF SqlServer
-- baselines existed, replaying the baseline would collide on CREATE TABLE.
-- This script aligns EF's migration history with reality instead: for each
-- context, when its probe table already exists AND its baseline row is absent
-- from the history table, the baseline MigrationId is inserted as applied.
--
-- Semantics:
--   * Probe table exists + history row absent  -> insert baseline row.
--     (Schema is real; mark the baseline applied so `database update`
--      resumes AFTER it rather than replaying it.)
--   * Probe table absent                       -> skip. Greenfield path:
--     EF must apply the baseline itself (it will create the history row).
--   * History row already present              -> skip. Idempotent; safe
--     to re-apply any number of times.
--   * History table/schema absent but probe table exists -> create the
--     history table first (EF will not create it for us on a seeded row,
--     and its absence would make the next `database update` re-run the
--     baseline anyway).
--
-- Context coverage: all 17 SqlServerBaseline contexts per WO-2026-1004 /
-- PD-7/PD-8. ProductVersion 10.0.3 matches the EF Core version recorded
-- by the managed-Azure-SQL rehearsal (korenet-mssql-rehearsal-20261005).

SET NOCOUNT ON;
DECLARE @productVersion nvarchar(32) = N'10.0.3';

-- Scratch map: history target -> probe -> migration id.
IF OBJECT_ID('tempdb..#seed_map', 'U') IS NOT NULL DROP TABLE #seed_map;
CREATE TABLE #seed_map (
    history_schema  sysname        NOT NULL,
    history_table   sysname        NOT NULL,
    probe_schema    sysname        NOT NULL,
    probe_table     sysname        NOT NULL,
    migration_id    nvarchar(150)  NOT NULL
);

INSERT INTO #seed_map (history_schema, history_table, probe_schema, probe_table, migration_id) VALUES
-- CorrespondentBanking
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'AlieRouteResults',               N'20261004230254_SqlServerBaseline'),
-- Approvals
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'approval_steps',                N'20261004230807_SqlServerBaseline'),
-- Bankserv.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'bankserv_batches',              N'20261004230817_SqlServerBaseline'),
-- Cases
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'case_events',                   N'20261004230827_SqlServerBaseline'),
-- Channel.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_balance_snapshots',          N'20261004230838_SqlServerBaseline'),
-- Clearing.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_clearing_reconciliation_log',N'20261004230848_SqlServerBaseline'),
-- Compliance.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_compliance_basis',           N'20261004230858_SqlServerBaseline'),
-- GLControl.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_gl_balance_runs',            N'20261004230908_SqlServerBaseline'),
-- GenesisFinalization
(N'dbo', N'__EFMigrationsHistory', N'genesis_finalization', N'account_records', N'20261004230919_SqlServerBaseline'),
-- Payments.SA  (PD-9 primary collision: payments_sa.* created by
-- 010_consolidated.sql; probe on outbox_messages, the canonical EF-owned table)
(N'dbo', N'__EFMigrationsHistory', N'payments_sa', N'outbox_messages',       N'20261004230932_SqlServerBaseline'),
-- PostGenesisVerification (history schema-pinned)
(N'verification_core', N'__ef_migrations_history', N'verification_audit', N'verification_audit_entries', N'20261004230943_SqlServerBaseline'),
-- PreGenesisReadiness (history schema-pinned)
(N'readiness_core', N'__ef_migrations_history', N'readiness_core', N'domain_readiness_results', N'20261004230954_SqlServerBaseline'),
-- Treasury.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_liquidity_state',            N'20261004231004_SqlServerBaseline'),
-- VisibilityEngine.SA
(N'dbo', N'__EFMigrationsHistory', N'dbo', N'sa_apo_visibility',             N'20261004231014_SqlServerBaseline'),
-- KoreNet.API / KoreNetDbContext
(N'dbo', N'__EFMigrationsHistory', N'fabric', N'bank_deployments',           N'20261005065017_SqlServerBaseline'),
-- KoreNet.Data / KoreNetLedgerDbContext (history schema-pinned)
(N'ledger', N'__EFMigrationsHistory', N'ledger', N'AccountBalances',         N'20261005091714_SqlServerBaseline'),
-- Fabric.Data / FabricDbContext
(N'dbo', N'__EFMigrationsHistory', N'invariants', N'acknowledgement_events', N'20261005092932_SqlServerBaseline');

DECLARE @history_schema sysname, @history_table sysname,
        @probe_schema sysname,   @probe_table sysname,
        @migration_id nvarchar(150), @sql nvarchar(max);

DECLARE cur CURSOR LOCAL FAST_FORWARD FOR
    SELECT history_schema, history_table, probe_schema, probe_table, migration_id
    FROM #seed_map;
OPEN cur;
FETCH NEXT FROM cur INTO @history_schema, @history_table, @probe_schema, @probe_table, @migration_id;

WHILE @@FETCH_STATUS = 0
BEGIN
    -- Probe: does this context's schema already exist?
    IF OBJECT_ID(QUOTENAME(@probe_schema) + N'.' + QUOTENAME(@probe_table), 'U') IS NULL
    BEGIN
        PRINT 'SKIP (probe absent, greenfield path): ' + @migration_id
            + '  probe=' + @probe_schema + '.' + @probe_table;
        FETCH NEXT FROM cur INTO @history_schema, @history_table, @probe_schema, @probe_table, @migration_id;
        CONTINUE;
    END

    -- Ensure history schema + table exist.
    IF SCHEMA_ID(@history_schema) IS NULL
    BEGIN
        SET @sql = N'CREATE SCHEMA ' + QUOTENAME(@history_schema);
        EXEC sp_executesql @sql;
        PRINT 'created schema ' + @history_schema;
    END
    IF OBJECT_ID(QUOTENAME(@history_schema) + N'.' + QUOTENAME(@history_table), 'U') IS NULL
    BEGIN
        SET @sql = N'CREATE TABLE ' + QUOTENAME(@history_schema) + N'.' + QUOTENAME(@history_table)
                 + N' ([MigrationId] nvarchar(150) NOT NULL PRIMARY KEY,'
                 + N' [ProductVersion] nvarchar(32) NOT NULL)';
        EXEC sp_executesql @sql;
        PRINT 'created history table ' + @history_schema + '.' + @history_table;
    END

    -- Seed the baseline row if absent.
    SET @sql = N'IF NOT EXISTS (SELECT 1 FROM ' + QUOTENAME(@history_schema) + N'.' + QUOTENAME(@history_table)
             + N' WHERE [MigrationId] = @mid)'
             + N' INSERT INTO ' + QUOTENAME(@history_schema) + N'.' + QUOTENAME(@history_table)
             + N' ([MigrationId], [ProductVersion]) VALUES (@mid, @pv);'
             + N' SELECT @@ROWCOUNT;';
    EXEC sp_executesql @sql, N'@mid nvarchar(150), @pv nvarchar(32)',
         @mid = @migration_id, @pv = @productVersion;

    PRINT 'SEEDED (or already present): ' + @migration_id
        + '  -> ' + @history_schema + '.' + @history_table;

    FETCH NEXT FROM cur INTO @history_schema, @history_table, @probe_schema, @probe_table, @migration_id;
END
CLOSE cur; DEALLOCATE cur;
DROP TABLE #seed_map;
PRINT '040_seed_ef_history complete';
GO
