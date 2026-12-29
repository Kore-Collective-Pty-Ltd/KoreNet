-- Additive, opt-in simulation-review inbox. No GRANTs, identities, or live
-- promotion rights are installed by this migration. Approve mappings separately.
IF SCHEMA_ID(N'kalef') IS NULL THROW 51000, 'Apply 130_kalef.sql first', 1;
GO
IF OBJECT_ID(N'kalef.essl_bindings', N'U') IS NULL
CREATE TABLE kalef.essl_bindings (
    principalSid varbinary(85) NOT NULL,
    bindingRole varchar(8) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (bindingRole IN ('PRODUCER','REVIEWER','WORKER')),
    profile varchar(10) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (profile IN ('standalone','saas','sovereign','hybrid')),
    tenantId varchar(96) COLLATE Latin1_General_100_BIN2 NOT NULL,
    compartmentId varchar(96) COLLATE Latin1_General_100_BIN2 NOT NULL,
    engine varchar(4) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (engine IN ('ESSL','ALIE','RCE')),
    CONSTRAINT PK_essl_bindings PRIMARY KEY
        (principalSid,bindingRole,profile,tenantId,compartmentId,engine)
);
GO
IF OBJECT_ID(N'kalef.essl_jobs', N'U') IS NULL
CREATE TABLE kalef.essl_jobs (
    digest varchar(71) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    profile varchar(10) COLLATE Latin1_General_100_BIN2 NOT NULL,
    tenantId varchar(96) COLLATE Latin1_General_100_BIN2 NOT NULL,
    compartmentId varchar(96) COLLATE Latin1_General_100_BIN2 NOT NULL,
    engine varchar(4) COLLATE Latin1_General_100_BIN2 NOT NULL,
    bundle nvarchar(max) NOT NULL CHECK (ISJSON(bundle)=1 AND DATALENGTH(bundle)<=262144),
    producerSid varbinary(85) NOT NULL,
    reviewerSid varbinary(85) NULL,
    state varchar(20) NOT NULL CHECK (state IN
        ('PENDING_REVIEW','READY','LEASED','RECORDED','REJECTED','DEAD_LETTER')),
    attempts int NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    leaseToken uniqueidentifier NULL,
    workerSid varbinary(85) NULL,
    leaseUntil datetime2(3) NULL,
    availableAt datetime2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
    createdAt datetime2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
    result nvarchar(max) NULL CHECK (result IS NULL OR ISJSON(result)=1),
    failureCode varchar(24) NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'kalef.essl_jobs')
    AND name=N'IX_essl_jobs_claim')
CREATE INDEX IX_essl_jobs_claim ON kalef.essl_jobs
    (profile,tenantId,compartmentId,state,availableAt,createdAt);
GO
IF OBJECT_ID(N'kalef.essl_history', N'U') IS NULL
CREATE TABLE kalef.essl_history (
    seq bigint IDENTITY PRIMARY KEY,
    digest varchar(71) COLLATE Latin1_General_100_BIN2 NOT NULL
        REFERENCES kalef.essl_jobs(digest),
    action varchar(24) NOT NULL,
    actorSid varbinary(85) NOT NULL,
    attempt int NOT NULL,
    atUtc datetime2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO
-- The caller must be an exact database principal, not an asserted HTTP actor.
-- Direct table writes must not be granted to these callers.
CREATE OR ALTER PROCEDURE kalef.essl_enqueue
    @profile varchar(10), @tenant varchar(96), @compartment varchar(96),
    @engine varchar(4), @digest varchar(71), @bundle nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @sid varbinary(85) = (SELECT sid FROM sys.database_principals
        WHERE principal_id=DATABASE_PRINCIPAL_ID());
    IF NOT EXISTS (SELECT 1 FROM kalef.essl_bindings
        WHERE principalSid=@sid AND bindingRole='PRODUCER' AND profile=@profile
        AND tenantId=@tenant AND compartmentId=@compartment AND engine=@engine)
        THROW 51001, 'No exact producer binding', 1;
    IF @bundle IS NULL OR ISJSON(@bundle)<>1 OR DATALENGTH(@bundle)>262144
        OR @digest IS NULL OR LEN(@digest)<>71
        OR LEFT(@digest,7) COLLATE Latin1_General_100_BIN2<>'sha256:'
        OR SUBSTRING(@digest,8,64) COLLATE Latin1_General_100_BIN2 LIKE '%[^0-9a-f]%'
        THROW 51002, 'Invalid artifact envelope', 1;
    IF ISNULL(JSON_VALUE(@bundle,'$.classification'),'') COLLATE Latin1_General_100_BIN2<>'SIMULATED'
        OR ISNULL(JSON_VALUE(@bundle,'$.schema'),'') COLLATE Latin1_General_100_BIN2<>'essl/kalef-paired-artifacts/v1'
        OR ISNULL(JSON_VALUE(@bundle,'$.engine'),'') COLLATE Latin1_General_100_BIN2<>@engine
        OR ISNULL(JSON_VALUE(@bundle,'$.scope.profile'),'') COLLATE Latin1_General_100_BIN2<>@profile
        OR ISNULL(JSON_VALUE(@bundle,'$.scope.tenantId'),'') COLLATE Latin1_General_100_BIN2<>@tenant
        OR ISNULL(JSON_VALUE(@bundle,'$.scope.compartmentId'),'') COLLATE Latin1_General_100_BIN2<>@compartment
        THROW 51002, 'Artifact scope or classification mismatch', 1;
    BEGIN TRAN;
    IF EXISTS (SELECT 1 FROM kalef.essl_jobs WITH (UPDLOCK,HOLDLOCK)
        WHERE digest=@digest)
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest
            AND producerSid=@sid AND profile=@profile AND tenantId=@tenant
            AND compartmentId=@compartment AND engine=@engine
            AND bundle COLLATE Latin1_General_100_BIN2=@bundle COLLATE Latin1_General_100_BIN2
            AND DATALENGTH(bundle)=DATALENGTH(@bundle))
            THROW 51003, 'Conflicting idempotency key', 1;
    END
    ELSE
    BEGIN
        INSERT kalef.essl_jobs(digest,profile,tenantId,compartmentId,engine,bundle,producerSid,state)
        VALUES(@digest,@profile,@tenant,@compartment,@engine,@bundle,@sid,'PENDING_REVIEW');
        INSERT kalef.essl_history(digest,action,actorSid,attempt)
        VALUES(@digest,'ENQUEUED',@sid,0);
    END
    COMMIT;
    SELECT digest,state FROM kalef.essl_jobs WHERE digest=@digest;
END;
GO
CREATE OR ALTER PROCEDURE kalef.essl_review
    @profile varchar(10), @tenant varchar(96), @compartment varchar(96),
    @engine varchar(4), @digest varchar(71), @approve bit
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @sid varbinary(85) = (SELECT sid FROM sys.database_principals
        WHERE principal_id=DATABASE_PRINCIPAL_ID());
    IF @approve IS NULL OR NOT EXISTS (SELECT 1 FROM kalef.essl_bindings
        WHERE principalSid=@sid AND bindingRole='REVIEWER' AND profile=@profile
        AND tenantId=@tenant AND compartmentId=@compartment AND engine=@engine)
        THROW 51001, 'No exact reviewer binding', 1;
    DECLARE @state varchar(20)=CASE WHEN @approve=1 THEN 'READY' ELSE 'REJECTED' END;
    BEGIN TRAN;
    UPDATE kalef.essl_jobs SET state=@state,reviewerSid=@sid
        WHERE digest=@digest AND profile=@profile AND tenantId=@tenant
        AND compartmentId=@compartment AND engine=@engine AND producerSid<>@sid
        AND state='PENDING_REVIEW';
    IF @@ROWCOUNT=1
        INSERT kalef.essl_history(digest,action,actorSid,attempt)
        VALUES(@digest,@state,@sid,0);
    ELSE IF NOT EXISTS (SELECT 1 FROM kalef.essl_jobs WHERE digest=@digest
        AND profile=@profile AND tenantId=@tenant AND compartmentId=@compartment
        AND engine=@engine AND reviewerSid=@sid AND state=@state)
        THROW 51004, 'Review not available or already decided', 1;
    COMMIT;
    SELECT digest,state FROM kalef.essl_jobs WHERE digest=@digest;
END;
GO
CREATE OR ALTER PROCEDURE kalef.essl_claim
    @profile varchar(10), @tenant varchar(96), @compartment varchar(96)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @sid varbinary(85) = (SELECT sid FROM sys.database_principals
        WHERE principal_id=DATABASE_PRINCIPAL_ID());
    IF NOT EXISTS (SELECT 1 FROM kalef.essl_bindings WHERE principalSid=@sid
        AND bindingRole='WORKER' AND profile=@profile AND tenantId=@tenant
        AND compartmentId=@compartment)
        THROW 51001, 'No exact worker binding', 1;
    DECLARE @now datetime2(3)=SYSUTCDATETIME(), @digest varchar(71),
        @token uniqueidentifier=NEWID();
    BEGIN TRAN;
    -- Expired fifth lease is terminal; log each abandoned job atomically.
    DECLARE @expired TABLE (digest varchar(71),attempt int);
    UPDATE j SET state='DEAD_LETTER', failureCode='LEASE_EXHAUSTED',
        leaseToken=NULL,leaseUntil=NULL
    OUTPUT inserted.digest,inserted.attempts INTO @expired(digest,attempt)
    FROM kalef.essl_jobs j WHERE j.profile=@profile AND j.tenantId=@tenant
        AND j.compartmentId=@compartment AND j.state='LEASED'
        AND j.leaseUntil<=@now AND j.attempts=5
        AND EXISTS (SELECT 1 FROM kalef.essl_bindings b WHERE b.principalSid=@sid
            AND b.bindingRole='WORKER' AND b.profile=j.profile AND b.tenantId=j.tenantId
            AND b.compartmentId=j.compartmentId AND b.engine=j.engine);
    INSERT kalef.essl_history(digest,action,actorSid,attempt)
        SELECT digest,'LEASE_EXHAUSTED',@sid,attempt FROM @expired;
    SELECT TOP (1) @digest=j.digest FROM kalef.essl_jobs j WITH (UPDLOCK,ROWLOCK)
        WHERE j.profile=@profile AND j.tenantId=@tenant AND j.compartmentId=@compartment
        AND j.producerSid<>@sid AND j.reviewerSid<>@sid AND j.attempts<5
        AND ((j.state='READY' AND j.availableAt<=@now)
            OR (j.state='LEASED' AND j.leaseUntil<=@now))
        AND EXISTS (SELECT 1 FROM kalef.essl_bindings b WHERE b.principalSid=@sid
            AND b.bindingRole='WORKER' AND b.profile=j.profile AND b.tenantId=j.tenantId
            AND b.compartmentId=j.compartmentId AND b.engine=j.engine)
        ORDER BY j.createdAt,j.digest;
    IF @digest IS NOT NULL
    BEGIN
        UPDATE kalef.essl_jobs SET state='LEASED',attempts=attempts+1,
            leaseToken=@token,workerSid=@sid,leaseUntil=DATEADD(second,120,SYSUTCDATETIME())
            WHERE digest=@digest;
        INSERT kalef.essl_history(digest,action,actorSid,attempt)
            SELECT digest,'CLAIMED',@sid,attempts FROM kalef.essl_jobs WHERE digest=@digest;
    END
    COMMIT;
    SELECT digest,engine,bundle,attempts,
        CONVERT(varchar(36),leaseToken) AS leaseToken,
        'sql:' + LOWER(CONVERT(varchar(64),HASHBYTES('SHA2_256',reviewerSid),2)) AS reviewerRef
        FROM kalef.essl_jobs WHERE digest=@digest AND leaseToken=@token AND workerSid=@sid;
END;
GO
CREATE OR ALTER PROCEDURE kalef.essl_finish
    @profile varchar(10), @tenant varchar(96), @compartment varchar(96),
    @digest varchar(71), @token uniqueidentifier, @result nvarchar(max)=NULL,
    @failure varchar(24)=NULL
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @sid varbinary(85) = (SELECT sid FROM sys.database_principals
        WHERE principal_id=DATABASE_PRINCIPAL_ID());
    IF (@result IS NULL AND (@failure IS NULL OR @failure NOT IN ('INVALID_ARTIFACT','RETRYABLE')))
        OR (@result IS NOT NULL AND @failure IS NOT NULL)
        THROW 51002, 'Invalid completion envelope', 1;
    IF @result IS NOT NULL
    BEGIN
        IF ISJSON(@result)<>1 OR DATALENGTH(@result)>262144
            THROW 51002, 'Invalid result JSON', 1;
        IF ISNULL(JSON_VALUE(@result,'$.receiptDigest'),'') COLLATE Latin1_General_100_BIN2<>@digest
            OR ISNULL(JSON_VALUE(@result,'$.status'),'')<>'DURABLE_SIMULATION_REVIEW'
            OR ISNULL(JSON_VALUE(@result,'$.productionPromotionAllowed'),'')<>'false'
            OR ISNULL(JSON_VALUE(@result,'$.externalSubmissionAllowed'),'')<>'false'
            OR ISNULL(JSON_VALUE(@result,'$.classification'),'')<>'SIMULATED'
            THROW 51002, 'Only neutral simulation review can be completed', 1;
    END
    BEGIN TRAN;
    UPDATE j SET state=CASE WHEN @result IS NOT NULL THEN 'RECORDED'
            WHEN @failure='INVALID_ARTIFACT' OR attempts=5 THEN 'DEAD_LETTER' ELSE 'READY' END,
        result=@result,failureCode=@failure,leaseToken=NULL,leaseUntil=NULL,
        availableAt=DATEADD(second,30*attempts,SYSUTCDATETIME())
    FROM kalef.essl_jobs j WHERE j.digest=@digest AND j.profile=@profile
        AND j.tenantId=@tenant AND j.compartmentId=@compartment
        AND j.state='LEASED' AND j.workerSid=@sid AND j.leaseToken=@token
        AND j.leaseUntil>SYSUTCDATETIME()
        AND EXISTS (SELECT 1 FROM kalef.essl_bindings b WHERE b.principalSid=@sid
            AND b.bindingRole='WORKER' AND b.profile=j.profile AND b.tenantId=j.tenantId
            AND b.compartmentId=j.compartmentId AND b.engine=j.engine);
    IF @@ROWCOUNT<>1 THROW 51005, 'No active matching lease; reconcile before retry', 1;
    INSERT kalef.essl_history(digest,action,actorSid,attempt)
        SELECT digest,state,@sid,attempts FROM kalef.essl_jobs WHERE digest=@digest;
    COMMIT;
    SELECT digest,state,attempts FROM kalef.essl_jobs WHERE digest=@digest;
END;
GO
CREATE OR ALTER PROCEDURE kalef.essl_status
    @profile varchar(10), @tenant varchar(96), @compartment varchar(96),
    @engine varchar(4), @digest varchar(71)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sid varbinary(85) = (SELECT sid FROM sys.database_principals
        WHERE principal_id=DATABASE_PRINCIPAL_ID());
    IF NOT EXISTS (SELECT 1 FROM kalef.essl_bindings WHERE principalSid=@sid
        AND profile=@profile AND tenantId=@tenant AND compartmentId=@compartment
        AND engine=@engine)
        THROW 51001, 'No exact status binding', 1;
    SELECT digest,engine,state,attempts,createdAt,availableAt,leaseUntil,failureCode,result
        FROM kalef.essl_jobs WHERE digest=@digest AND profile=@profile
        AND tenantId=@tenant AND compartmentId=@compartment AND engine=@engine;
END;
GO
