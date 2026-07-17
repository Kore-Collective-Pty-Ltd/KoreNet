-- KoreNet Database Migration Script
-- Version: 7.7.7
-- Purpose: Create append-only enforcement triggers for GenesisAnchors and ForensicEvents tables
-- These tables are immutable audit trails - NO UPDATE or DELETE operations are permitted

-- ============================================================================
-- GENESIS ANCHORS - APPEND ONLY ENFORCEMENT
-- ============================================================================

-- Create schema if not exists
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'ledger')
BEGIN
    EXEC('CREATE SCHEMA ledger')
END
GO

-- Drop existing trigger if exists
IF EXISTS (SELECT * FROM sys.triggers WHERE name = 'TR_GenesisAnchors_PreventUpdate')
BEGIN
    DROP TRIGGER ledger.TR_GenesisAnchors_PreventUpdate
END
GO

-- Create trigger to prevent UPDATE on GenesisAnchors
CREATE TRIGGER ledger.TR_GenesisAnchors_PreventUpdate
ON ledger.GenesisAnchors
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    RAISERROR('APPEND-ONLY VIOLATION: UPDATE operations are not permitted on GenesisAnchors table. This table is immutable for audit compliance.', 16, 1);
    ROLLBACK TRANSACTION;
    RETURN;
END
GO

-- Drop existing trigger if exists
IF EXISTS (SELECT * FROM sys.triggers WHERE name = 'TR_GenesisAnchors_PreventDelete')
BEGIN
    DROP TRIGGER ledger.TR_GenesisAnchors_PreventDelete
END
GO

-- Create trigger to prevent DELETE on GenesisAnchors
CREATE TRIGGER ledger.TR_GenesisAnchors_PreventDelete
ON ledger.GenesisAnchors
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    
    RAISERROR('APPEND-ONLY VIOLATION: DELETE operations are not permitted on GenesisAnchors table. This table is immutable for audit compliance.', 16, 1);
    ROLLBACK TRANSACTION;
    RETURN;
END
GO

-- ============================================================================
-- FORENSIC EVENTS - APPEND ONLY ENFORCEMENT
-- ============================================================================

-- Drop existing trigger if exists
IF EXISTS (SELECT * FROM sys.triggers WHERE name = 'TR_ForensicEvents_PreventUpdate')
BEGIN
    DROP TRIGGER ledger.TR_ForensicEvents_PreventUpdate
END
GO

-- Create trigger to prevent UPDATE on ForensicEvents
CREATE TRIGGER ledger.TR_ForensicEvents_PreventUpdate
ON ledger.ForensicEvents
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    RAISERROR('APPEND-ONLY VIOLATION: UPDATE operations are not permitted on ForensicEvents table. This table is immutable for audit compliance.', 16, 1);
    ROLLBACK TRANSACTION;
    RETURN;
END
GO

-- Drop existing trigger if exists
IF EXISTS (SELECT * FROM sys.triggers WHERE name = 'TR_ForensicEvents_PreventDelete')
BEGIN
    DROP TRIGGER ledger.TR_ForensicEvents_PreventDelete
END
GO

-- Create trigger to prevent DELETE on ForensicEvents
CREATE TRIGGER ledger.TR_ForensicEvents_PreventDelete
ON ledger.ForensicEvents
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    
    RAISERROR('APPEND-ONLY VIOLATION: DELETE operations are not permitted on ForensicEvents table. This table is immutable for audit compliance.', 16, 1);
    ROLLBACK TRANSACTION;
    RETURN;
END
GO

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- Verify triggers are created
SELECT 
    t.name AS TriggerName,
    OBJECT_NAME(t.parent_id) AS TableName,
    SCHEMA_NAME(o.schema_id) AS SchemaName,
    t.is_disabled AS IsDisabled,
    t.create_date AS CreatedDate
FROM sys.triggers t
INNER JOIN sys.objects o ON t.parent_id = o.object_id
WHERE OBJECT_NAME(t.parent_id) IN ('GenesisAnchors', 'ForensicEvents')
ORDER BY TableName, TriggerName;

PRINT 'Append-only triggers created successfully for GenesisAnchors and ForensicEvents tables.';
GO
