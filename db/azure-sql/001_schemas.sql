-- KoreNet Azure SQL — schema namespaces (PLANE 08, architecture §3B.5).
--
-- SCOPE: this script owns SCHEMAS ONLY. It must never create, alter or drop a
-- table, column, index or constraint. Tables inside these schemas are owned
-- exclusively by EF Core migrations.
--
-- This boundary is the fix for the §0.8 defect, where hand-written SQL and an EF
-- migration both claimed the `ops` tables under incompatible idempotency models
-- (EF guards on __EFMigrationsHistory, raw SQL guards on object existence;
-- neither detects the other) and left columns that do not match the entities.
--
-- Idempotent: safe to re-run.

SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @schemas TABLE (name sysname PRIMARY KEY);

INSERT INTO @schemas (name) VALUES
    (N'identity'),        -- principals, KoreID, credentials, delegated authority
    (N'core'),            -- shared reference data, parties, institutions
    (N'vault'),           -- vault registry, custody, balances
    (N'payments'),        -- instructions, ISO 20022 MX payloads, rail state
    (N'settlement'),      -- settlement lifecycle, bank acknowledgement
    (N'ledger'),          -- authoritative double-entry journal (§5.0)
    (N'shadow_ledger'),   -- observed/derived positions, never authoritative
    (N'reconciliation'),  -- matching rules, breaks, nostro variance
    (N'topology'),        -- fleet, corridor, rail and route registry
    (N'krpt'),            -- KRPT records (currently an in-memory store, §0.6)
    (N'evidence'),        -- immutable evidence artefacts and provenance
    (N'certification'),   -- evidence-derived certification state
    (N'attestation'),     -- signed attestations, LICK anchors
    (N'operations'),      -- control plane, runbooks, operational audit
    (N'fabric'),          -- ported KoreNet.API direct-ADO compatibility surface
    (N'railsync');        -- rail synchronization projections and canonical payment state

DECLARE @name sysname, @sql nvarchar(max), @created int = 0, @existing int = 0;

DECLARE c CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @schemas ORDER BY name;
OPEN c;
FETCH NEXT FROM c INTO @name;

WHILE @@FETCH_STATUS = 0
BEGIN
    IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = @name)
    BEGIN
        -- QUOTENAME guards the dynamic SQL; CREATE SCHEMA must be its own batch.
        SET @sql = N'CREATE SCHEMA ' + QUOTENAME(@name) + N' AUTHORIZATION [dbo];';
        EXEC sys.sp_executesql @sql;
        SET @created += 1;
    END
    ELSE
    BEGIN
        SET @existing += 1;
    END

    FETCH NEXT FROM c INTO @name;
END

CLOSE c;
DEALLOCATE c;

PRINT CONCAT(N'schemas created: ', @created, N', already present: ', @existing);
GO
