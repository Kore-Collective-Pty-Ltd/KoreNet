-- Ephemeral database only. The fixture deliberately uses SQL impersonation to
-- exercise the same database-principal checks without any production identity.
IF DB_NAME() <> 'KalefInboxTest' THROW 51999, 'Disposable test database required', 1;
SET NOCOUNT ON;
CREATE USER test_essl_producer WITHOUT LOGIN;
CREATE USER test_essl_reviewer WITHOUT LOGIN;
CREATE USER test_essl_worker WITHOUT LOGIN;
GRANT EXECUTE ON kalef.essl_enqueue TO test_essl_producer;
GRANT EXECUTE ON kalef.essl_review TO test_essl_reviewer;
GRANT EXECUTE ON kalef.essl_claim TO test_essl_worker;
GRANT EXECUTE ON kalef.essl_finish TO test_essl_worker;
GRANT EXECUTE ON kalef.essl_status TO test_essl_producer;
INSERT kalef.essl_bindings(principalSid,bindingRole,profile,tenantId,compartmentId,engine)
SELECT sid,'PRODUCER','standalone','test','lab','ESSL'
FROM sys.database_principals WHERE name='test_essl_producer';
INSERT kalef.essl_bindings(principalSid,bindingRole,profile,tenantId,compartmentId,engine)
SELECT sid,'REVIEWER','standalone','test','lab','ESSL'
FROM sys.database_principals WHERE name='test_essl_reviewer';
INSERT kalef.essl_bindings(principalSid,bindingRole,profile,tenantId,compartmentId,engine)
SELECT sid,'WORKER','standalone','test','lab','ESSL'
FROM sys.database_principals WHERE name='test_essl_worker';
GO
DECLARE @digest varchar(71)='sha256:'+REPLICATE('a',64),
    @bundle nvarchar(max)=N'{"classification":"SIMULATED","schema":"essl/kalef-paired-artifacts/v1","engine":"ESSL","scope":{"profile":"standalone","tenantId":"test","compartmentId":"lab"}}';
EXECUTE AS USER='test_essl_producer';
BEGIN TRY
    EXEC kalef.essl_enqueue 'standalone','test','lab','ALIE',@digest,@bundle;
    THROW 51999, 'Cross-engine denial failed', 1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER()<>51001 THROW;
END CATCH;
EXEC kalef.essl_enqueue 'standalone','test','lab','ESSL',@digest,@bundle;
EXEC kalef.essl_enqueue 'standalone','test','lab','ESSL',@digest,@bundle;
REVERT;
IF (SELECT COUNT(*) FROM kalef.essl_jobs WHERE digest=@digest)<>1
    THROW 51999, 'Idempotent enqueue failed', 1;
IF (SELECT COUNT(*) FROM kalef.essl_history WHERE digest=@digest AND action='ENQUEUED')<>1
    THROW 51999, 'Duplicate enqueue history', 1;
EXECUTE AS USER='test_essl_worker';
EXEC kalef.essl_claim 'standalone','test','lab';
REVERT;
IF EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest AND state<>'PENDING_REVIEW')
    THROW 51999, 'Unreviewed job was claimed', 1;
EXECUTE AS USER='test_essl_reviewer';
EXEC kalef.essl_review 'standalone','test','lab','ESSL',@digest,1;
REVERT;
EXECUTE AS USER='test_essl_worker';
EXEC kalef.essl_claim 'standalone','test','lab';
EXEC kalef.essl_claim 'standalone','test','lab';
REVERT;
DECLARE @first uniqueidentifier=(SELECT leaseToken FROM kalef.essl_jobs WHERE digest=@digest);
IF @first IS NULL OR NOT EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest AND attempts=1 AND state='LEASED')
    THROW 51999, 'First claim failed or duplicated', 1;
-- Test-only clock manipulation models a dead worker.
UPDATE kalef.essl_jobs SET leaseUntil=DATEADD(second,-1,SYSUTCDATETIME()) WHERE digest=@digest;
EXECUTE AS USER='test_essl_worker';
EXEC kalef.essl_claim 'standalone','test','lab';
REVERT;
DECLARE @next uniqueidentifier=(SELECT leaseToken FROM kalef.essl_jobs WHERE digest=@digest);
IF @next IS NULL OR @next=@first OR NOT EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest AND attempts=2)
    THROW 51999, 'Expired lease not recovered', 1;
EXECUTE AS USER='test_essl_worker';
BEGIN TRY
    EXEC kalef.essl_finish 'standalone','test','lab',@digest,@first,NULL,'RETRYABLE';
    THROW 51999, 'Stale lease accepted', 1;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT>0 ROLLBACK;
    IF ERROR_NUMBER()<>51005 THROW;
END CATCH;
DECLARE @result nvarchar(max)=N'{"status":"DURABLE_SIMULATION_REVIEW","classification":"SIMULATED","productionPromotionAllowed":false,"externalSubmissionAllowed":false,"receiptDigest":"'+@digest+N'"}';
EXEC kalef.essl_finish 'standalone','test','lab',@digest,@next,@result,NULL;
REVERT;
IF NOT EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest AND state='RECORDED' AND result=@result)
    THROW 51999, 'Durable result not recorded', 1;
IF (SELECT COUNT(*) FROM kalef.essl_history WHERE digest=@digest AND action='RECORDED')<>1
    THROW 51999, 'Completion history not atomic', 1;
EXECUTE AS USER='test_essl_producer';
EXEC kalef.essl_status 'standalone','test','lab','ESSL',@digest;
REVERT;
PRINT 'K-ALEF SQL inbox contract passed';
GO
