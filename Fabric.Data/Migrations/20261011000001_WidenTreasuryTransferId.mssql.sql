-- KoreNet TreasuryTransfer TransferId widen (Azure SQL / SQL Server)
-- Generated: 2026-10-11
-- Description: widens fabric.TreasuryTransfers.TransferId and the matching
-- TransferId columns on the transfer child tables from nvarchar(50) to
-- nvarchar(100). RTN transfer registration fails closed when bank-agent
-- instructionIds exceed 50 chars (SQL error 2628 -> HTTP 500 -> unmatched
-- terminal evidence 404). Idempotent: every ALTER is guarded on current
-- max_length; the PK is dropped and re-created only when required.
-- Single batch: no GO separators (the mssql facade sends the artifact as one request).

-- sys.columns.max_length is BYTES for nvarchar: 50 chars = 100, 100 chars = 200.
-- Each ALTER is guarded on max_length = 100 (i.e. still nvarchar(50)).

-- =====================================================
-- Child tables (no PK on TransferId)
-- =====================================================
IF EXISTS (SELECT 1 FROM sys.columns c
           JOIN sys.tables t ON c.object_id = t.object_id
           JOIN sys.schemas s ON t.schema_id = s.schema_id
           WHERE s.name = 'fabric' AND t.name = 'TreasuryTransferInstructions'
             AND c.name = 'TransferId' AND c.max_length = 100)
    ALTER TABLE fabric.TreasuryTransferInstructions ALTER COLUMN TransferId nvarchar(100) NOT NULL;

IF EXISTS (SELECT 1 FROM sys.columns c
           JOIN sys.tables t ON c.object_id = t.object_id
           JOIN sys.schemas s ON t.schema_id = s.schema_id
           WHERE s.name = 'fabric' AND t.name = 'TreasuryTransferEvents'
             AND c.name = 'TransferId' AND c.max_length = 100)
    ALTER TABLE fabric.TreasuryTransferEvents ALTER COLUMN TransferId nvarchar(100) NOT NULL;

IF EXISTS (SELECT 1 FROM sys.columns c
           JOIN sys.tables t ON c.object_id = t.object_id
           JOIN sys.schemas s ON t.schema_id = s.schema_id
           WHERE s.name = 'fabric' AND t.name = 'TreasuryTransferAuditArtifacts'
             AND c.name = 'TransferId' AND c.max_length = 100)
    ALTER TABLE fabric.TreasuryTransferAuditArtifacts ALTER COLUMN TransferId nvarchar(100) NOT NULL;

-- =====================================================
-- TreasuryTransfers (TransferId is the PK)
-- =====================================================
IF EXISTS (SELECT 1 FROM sys.columns c
           JOIN sys.tables t ON c.object_id = t.object_id
           JOIN sys.schemas s ON t.schema_id = s.schema_id
           WHERE s.name = 'fabric' AND t.name = 'TreasuryTransfers'
             AND c.name = 'TransferId' AND c.max_length = 100)
BEGIN
    IF EXISTS (SELECT 1 FROM sys.key_constraints kc
               JOIN sys.tables t ON kc.parent_object_id = t.object_id
               JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.name = 'fabric' AND t.name = 'TreasuryTransfers'
                 AND kc.name = 'PK_TreasuryTransfers' AND kc.type = 'PK')
        ALTER TABLE fabric.TreasuryTransfers DROP CONSTRAINT PK_TreasuryTransfers;

    ALTER TABLE fabric.TreasuryTransfers ALTER COLUMN TransferId nvarchar(100) NOT NULL;

    IF NOT EXISTS (SELECT 1 FROM sys.key_constraints kc
                   JOIN sys.tables t ON kc.parent_object_id = t.object_id
                   JOIN sys.schemas s ON t.schema_id = s.schema_id
                   WHERE s.name = 'fabric' AND t.name = 'TreasuryTransfers'
                     AND kc.name = 'PK_TreasuryTransfers' AND kc.type = 'PK')
        ALTER TABLE fabric.TreasuryTransfers ADD CONSTRAINT PK_TreasuryTransfers PRIMARY KEY (TransferId);
END
