-- KoreNet Database Validation Script
-- Version: 7.7.7
-- Purpose: Validate append-only enforcement is working correctly
-- Run this script to verify triggers are blocking UPDATE/DELETE operations

-- ============================================================================
-- TEST SETUP
-- ============================================================================

SET NOCOUNT ON;
DECLARE @TestPassed BIT = 1;
DECLARE @ErrorMessage NVARCHAR(4000);

PRINT '============================================================';
PRINT 'KoreNet Append-Only Enforcement Validation';
PRINT 'Version: 7.7.7';
PRINT 'Timestamp: ' + CONVERT(VARCHAR, GETUTCDATE(), 120);
PRINT '============================================================';
PRINT '';

-- ============================================================================
-- TEST 1: Verify GenesisAnchors UPDATE is blocked
-- ============================================================================

PRINT 'TEST 1: GenesisAnchors UPDATE Prevention';
PRINT '----------------------------------------';

BEGIN TRY
    BEGIN TRANSACTION;
    
    -- Attempt to update a record (this should fail)
    UPDATE ledger.GenesisAnchors 
    SET AnchorType = 'MODIFIED'
    WHERE 1 = 0; -- No actual rows affected, but trigger should still fire if rows exist
    
    -- If we get here with actual rows, the trigger failed
    IF EXISTS (SELECT 1 FROM ledger.GenesisAnchors)
    BEGIN
        UPDATE ledger.GenesisAnchors 
        SET AnchorType = 'MODIFIED'
        WHERE Id = (SELECT TOP 1 Id FROM ledger.GenesisAnchors);
        
        -- If we reach here, trigger did not work
        SET @TestPassed = 0;
        PRINT 'FAIL: UPDATE was allowed on GenesisAnchors';
    END
    ELSE
    BEGIN
        PRINT 'SKIP: No records in GenesisAnchors to test UPDATE';
    END
    
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    SET @ErrorMessage = ERROR_MESSAGE();
    IF @ErrorMessage LIKE '%APPEND-ONLY VIOLATION%'
    BEGIN
        PRINT 'PASS: UPDATE correctly blocked with message: ' + @ErrorMessage;
    END
    ELSE
    BEGIN
        SET @TestPassed = 0;
        PRINT 'FAIL: Unexpected error: ' + @ErrorMessage;
    END
    
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
END CATCH

PRINT '';

-- ============================================================================
-- TEST 2: Verify GenesisAnchors DELETE is blocked
-- ============================================================================

PRINT 'TEST 2: GenesisAnchors DELETE Prevention';
PRINT '----------------------------------------';

BEGIN TRY
    BEGIN TRANSACTION;
    
    IF EXISTS (SELECT 1 FROM ledger.GenesisAnchors)
    BEGIN
        DELETE FROM ledger.GenesisAnchors 
        WHERE Id = (SELECT TOP 1 Id FROM ledger.GenesisAnchors);
        
        -- If we reach here, trigger did not work
        SET @TestPassed = 0;
        PRINT 'FAIL: DELETE was allowed on GenesisAnchors';
    END
    ELSE
    BEGIN
        PRINT 'SKIP: No records in GenesisAnchors to test DELETE';
    END
    
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    SET @ErrorMessage = ERROR_MESSAGE();
    IF @ErrorMessage LIKE '%APPEND-ONLY VIOLATION%'
    BEGIN
        PRINT 'PASS: DELETE correctly blocked with message: ' + @ErrorMessage;
    END
    ELSE
    BEGIN
        SET @TestPassed = 0;
        PRINT 'FAIL: Unexpected error: ' + @ErrorMessage;
    END
    
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
END CATCH

PRINT '';

-- ============================================================================
-- TEST 3: Verify ForensicEvents UPDATE is blocked
-- ============================================================================

PRINT 'TEST 3: ForensicEvents UPDATE Prevention';
PRINT '----------------------------------------';

BEGIN TRY
    BEGIN TRANSACTION;
    
    IF EXISTS (SELECT 1 FROM ledger.ForensicEvents)
    BEGIN
        UPDATE ledger.ForensicEvents 
        SET EventType = 'MODIFIED'
        WHERE Id = (SELECT TOP 1 Id FROM ledger.ForensicEvents);
        
        -- If we reach here, trigger did not work
        SET @TestPassed = 0;
        PRINT 'FAIL: UPDATE was allowed on ForensicEvents';
    END
    ELSE
    BEGIN
        PRINT 'SKIP: No records in ForensicEvents to test UPDATE';
    END
    
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    SET @ErrorMessage = ERROR_MESSAGE();
    IF @ErrorMessage LIKE '%APPEND-ONLY VIOLATION%'
    BEGIN
        PRINT 'PASS: UPDATE correctly blocked with message: ' + @ErrorMessage;
    END
    ELSE
    BEGIN
        SET @TestPassed = 0;
        PRINT 'FAIL: Unexpected error: ' + @ErrorMessage;
    END
    
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
END CATCH

PRINT '';

-- ============================================================================
-- TEST 4: Verify ForensicEvents DELETE is blocked
-- ============================================================================

PRINT 'TEST 4: ForensicEvents DELETE Prevention';
PRINT '----------------------------------------';

BEGIN TRY
    BEGIN TRANSACTION;
    
    IF EXISTS (SELECT 1 FROM ledger.ForensicEvents)
    BEGIN
        DELETE FROM ledger.ForensicEvents 
        WHERE Id = (SELECT TOP 1 Id FROM ledger.ForensicEvents);
        
        -- If we reach here, trigger did not work
        SET @TestPassed = 0;
        PRINT 'FAIL: DELETE was allowed on ForensicEvents';
    END
    ELSE
    BEGIN
        PRINT 'SKIP: No records in ForensicEvents to test DELETE';
    END
    
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    SET @ErrorMessage = ERROR_MESSAGE();
    IF @ErrorMessage LIKE '%APPEND-ONLY VIOLATION%'
    BEGIN
        PRINT 'PASS: DELETE correctly blocked with message: ' + @ErrorMessage;
    END
    ELSE
    BEGIN
        SET @TestPassed = 0;
        PRINT 'FAIL: Unexpected error: ' + @ErrorMessage;
    END
    
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
END CATCH

PRINT '';

-- ============================================================================
-- TEST 5: Verify INSERT still works (append-only means INSERT is allowed)
-- ============================================================================

PRINT 'TEST 5: GenesisAnchors INSERT Allowed';
PRINT '-------------------------------------';

BEGIN TRY
    BEGIN TRANSACTION;
    
    INSERT INTO ledger.GenesisAnchors (
        Id, AnchorId, AnchorType, AnchorHash, GenesisTimestamp, 
        GenesisBlock, GenesisSequence, SignatureAlgorithm, 
        Signature, SignerIdentity, SignerPublicKeyHash,
        PayloadType, PayloadHash, CreatedAt, CreatedBy
    )
    VALUES (
        NEWID(), 'TEST-' + CONVERT(VARCHAR(36), NEWID()), 'CHECKPOINT',
        'SHA256:' + CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', CONVERT(VARBINARY, NEWID())), 2),
        GETUTCDATE(), 0, 1, 'SHA256',
        'TEST_SIGNATURE', 'VALIDATION_TEST', 'TEST_KEY_HASH',
        'VALIDATION', 'TEST_PAYLOAD_HASH', GETUTCDATE(), 'SYSTEM'
    );
    
    PRINT 'PASS: INSERT operation succeeded on GenesisAnchors';
    
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    SET @ErrorMessage = ERROR_MESSAGE();
    SET @TestPassed = 0;
    PRINT 'FAIL: INSERT was blocked unexpectedly: ' + @ErrorMessage;
    
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
END CATCH

PRINT '';

-- ============================================================================
-- SUMMARY
-- ============================================================================

PRINT '============================================================';
PRINT 'VALIDATION SUMMARY';
PRINT '============================================================';

IF @TestPassed = 1
BEGIN
    PRINT 'STATUS: ALL TESTS PASSED';
    PRINT 'Append-only enforcement is working correctly.';
END
ELSE
BEGIN
    PRINT 'STATUS: SOME TESTS FAILED';
    PRINT 'Please review the test results above and fix any issues.';
END

PRINT '';
PRINT 'Validation completed at: ' + CONVERT(VARCHAR, GETUTCDATE(), 120);
GO
