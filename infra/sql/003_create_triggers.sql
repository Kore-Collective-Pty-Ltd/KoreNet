-- KoreNet Authoritative SQL Data Model - Triggers
-- Azure SQL Compatible
-- Version: 7.7.7
-- Purpose: Enforce immutability on append-only tables (GenesisAnchors, ForensicEvents)

-- ============================================================================
-- TRIGGER: Prevent UPDATE on GenesisAnchors (APPEND-ONLY)
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_GenesisAnchors_PreventUpdate
ON ledger.GenesisAnchors
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Log the attempted violation
    DECLARE @AttemptedCount INT = (SELECT COUNT(*) FROM inserted);
    DECLARE @ErrorMessage NVARCHAR(500) = CONCAT(
        'IMMUTABILITY VIOLATION: Attempted to UPDATE ', 
        @AttemptedCount, 
        ' record(s) in ledger.GenesisAnchors. This table is APPEND-ONLY and does not permit modifications.'
    );
    
    -- Raise error and rollback
    RAISERROR(@ErrorMessage, 16, 1);
    RETURN;
END;
GO

-- ============================================================================
-- TRIGGER: Prevent DELETE on GenesisAnchors (APPEND-ONLY)
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_GenesisAnchors_PreventDelete
ON ledger.GenesisAnchors
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Log the attempted violation
    DECLARE @AttemptedCount INT = (SELECT COUNT(*) FROM deleted);
    DECLARE @ErrorMessage NVARCHAR(500) = CONCAT(
        'IMMUTABILITY VIOLATION: Attempted to DELETE ', 
        @AttemptedCount, 
        ' record(s) from ledger.GenesisAnchors. This table is APPEND-ONLY and does not permit deletions.'
    );
    
    -- Raise error and rollback
    RAISERROR(@ErrorMessage, 16, 1);
    RETURN;
END;
GO

-- ============================================================================
-- TRIGGER: Prevent UPDATE on ForensicEvents (APPEND-ONLY)
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_ForensicEvents_PreventUpdate
ON ledger.ForensicEvents
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Log the attempted violation
    DECLARE @AttemptedCount INT = (SELECT COUNT(*) FROM inserted);
    DECLARE @ErrorMessage NVARCHAR(500) = CONCAT(
        'IMMUTABILITY VIOLATION: Attempted to UPDATE ', 
        @AttemptedCount, 
        ' record(s) in ledger.ForensicEvents. This table is APPEND-ONLY and does not permit modifications.'
    );
    
    -- Raise error and rollback
    RAISERROR(@ErrorMessage, 16, 1);
    RETURN;
END;
GO

-- ============================================================================
-- TRIGGER: Prevent DELETE on ForensicEvents (APPEND-ONLY)
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_ForensicEvents_PreventDelete
ON ledger.ForensicEvents
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Log the attempted violation
    DECLARE @AttemptedCount INT = (SELECT COUNT(*) FROM deleted);
    DECLARE @ErrorMessage NVARCHAR(500) = CONCAT(
        'IMMUTABILITY VIOLATION: Attempted to DELETE ', 
        @AttemptedCount, 
        ' record(s) from ledger.ForensicEvents. This table is APPEND-ONLY and does not permit deletions.'
    );
    
    -- Raise error and rollback
    RAISERROR(@ErrorMessage, 16, 1);
    RETURN;
END;
GO

-- ============================================================================
-- TRIGGER: Auto-update UpdatedAt timestamp on LedgerAccounts
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_LedgerAccounts_UpdateTimestamp
ON ledger.LedgerAccounts
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    UPDATE la
    SET UpdatedAt = SYSUTCDATETIME()
    FROM ledger.LedgerAccounts la
    INNER JOIN inserted i ON la.Id = i.Id;
END;
GO

-- ============================================================================
-- TRIGGER: Auto-update UpdatedAt timestamp on LedgerEntries
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_LedgerEntries_UpdateTimestamp
ON ledger.LedgerEntries
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    UPDATE le
    SET UpdatedAt = SYSUTCDATETIME()
    FROM ledger.LedgerEntries le
    INNER JOIN inserted i ON le.Id = i.Id;
END;
GO

-- ============================================================================
-- TRIGGER: Auto-update UpdatedAt timestamp on AccountBalances
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_AccountBalances_UpdateTimestamp
ON ledger.AccountBalances
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    UPDATE ab
    SET UpdatedAt = SYSUTCDATETIME()
    FROM ledger.AccountBalances ab
    INNER JOIN inserted i ON ab.Id = i.Id;
END;
GO

-- ============================================================================
-- TRIGGER: Auto-update UpdatedAt timestamp on LiquidityStates
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_LiquidityStates_UpdateTimestamp
ON ledger.LiquidityStates
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    UPDATE ls
    SET UpdatedAt = SYSUTCDATETIME()
    FROM ledger.LiquidityStates ls
    INNER JOIN inserted i ON ls.Id = i.Id;
END;
GO

-- ============================================================================
-- TRIGGER: Auto-update UpdatedAt timestamp on EvidenceBundles
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_EvidenceBundles_UpdateTimestamp
ON ledger.EvidenceBundles
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    
    UPDATE eb
    SET UpdatedAt = SYSUTCDATETIME()
    FROM ledger.EvidenceBundles eb
    INNER JOIN inserted i ON eb.Id = i.Id;
END;
GO

-- ============================================================================
-- TRIGGER: Validate LedgerEntry balance integrity
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_LedgerEntries_ValidateAccounts
ON ledger.LedgerEntries
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Verify debit account exists and is active
    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE NOT EXISTS (
            SELECT 1 FROM ledger.LedgerAccounts la 
            WHERE la.AccountId = i.DebitAccountId 
            AND la.AccountStatus = 'ACTIVE'
        )
    )
    BEGIN
        RAISERROR('VALIDATION ERROR: Debit account does not exist or is not active.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END
    
    -- Verify credit account exists and is active
    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE NOT EXISTS (
            SELECT 1 FROM ledger.LedgerAccounts la 
            WHERE la.AccountId = i.CreditAccountId 
            AND la.AccountStatus = 'ACTIVE'
        )
    )
    BEGIN
        RAISERROR('VALIDATION ERROR: Credit account does not exist or is not active.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END
END;
GO

-- ============================================================================
-- TRIGGER: Prevent duplicate UETR in LedgerEntries
-- ============================================================================
CREATE OR ALTER TRIGGER ledger.TR_LedgerEntries_PreventDuplicateUetr
ON ledger.LedgerEntries
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;
    
    -- Check for duplicate UETR with POSTED status
    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE i.Uetr IS NOT NULL
        AND i.EntryStatus = 'POSTED'
        AND EXISTS (
            SELECT 1 FROM ledger.LedgerEntries le
            WHERE le.Uetr = i.Uetr
            AND le.EntryStatus = 'POSTED'
            AND le.Id != i.Id
        )
    )
    BEGIN
        RAISERROR('DUPLICATION ERROR: A POSTED entry with this UETR already exists.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END
END;
GO

PRINT 'Trigger creation completed successfully.';
GO
