-- 008_crm_payroll_employees_id_default.sql
-- Production defect repair: crm.crm_payroll_employees.id is the primary key and
-- the reviewed application insert path deliberately omits it, relying on the
-- database default present in 001_main_sqlserver.sql. KoreNetProd drifted from
-- that contract and has no default, so employee loading fails with SQL Server
-- error 515 (cannot insert NULL into id).
--
-- This migration is additive and idempotent. It does not read, rewrite, delete,
-- or re-key any employee row; it only adds the missing DEFAULT NEWID() constraint
-- for future inserts. If a different default is present the migration fails
-- closed instead of replacing it. Run only through RB-CRM-SQL-SCHEMA-ALIGN-001.

SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'crm.crm_payroll_employees', N'U') IS NULL
        THROW 50010, N'crm.crm_payroll_employees does not exist', 1;

    DECLARE @id_type nvarchar(128);
    DECLARE @id_nullable bit;
    DECLARE @id_identity bit;
    DECLARE @default_name sysname;
    DECLARE @default_definition nvarchar(max);

    SELECT
        @id_type = ty.name,
        @id_nullable = c.is_nullable,
        @id_identity = c.is_identity
    FROM sys.columns AS c
    JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
    WHERE c.object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')
      AND c.name = N'id';

    IF @id_type IS NULL
        THROW 50011, N'crm.crm_payroll_employees.id does not exist', 1;

    IF @id_type <> N'uniqueidentifier' OR @id_nullable = 1 OR @id_identity = 1
        THROW 50012, N'crm.crm_payroll_employees.id is not the reviewed uniqueidentifier NOT NULL non-identity key', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes AS i
        JOIN sys.index_columns AS ic
          ON ic.object_id = i.object_id AND ic.index_id = i.index_id
        JOIN sys.columns AS c
          ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        WHERE i.object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')
          AND i.is_primary_key = 1
          AND c.name = N'id'
    )
        THROW 50013, N'crm.crm_payroll_employees.id is not part of the primary key', 1;

    SELECT
        @default_name = dc.name,
        @default_definition = dc.definition
    FROM sys.default_constraints AS dc
    JOIN sys.columns AS c
      ON c.object_id = dc.parent_object_id
     AND c.column_id = dc.parent_column_id
    WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')
      AND c.name = N'id';

    IF @default_name IS NOT NULL
       AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(@default_definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        THROW 50014, N'crm.crm_payroll_employees.id already has an unreviewed default constraint', 1;

    IF @default_name IS NULL
    BEGIN
        ALTER TABLE crm.[crm_payroll_employees]
            ADD CONSTRAINT [DF_crm_payroll_employees_id]
            DEFAULT (NEWID()) FOR [id];
    END;

    SELECT @default_name = dc.name, @default_definition = dc.definition
    FROM sys.default_constraints AS dc
    JOIN sys.columns AS c
      ON c.object_id = dc.parent_object_id
     AND c.column_id = dc.parent_column_id
    WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')
      AND c.name = N'id';

    IF @default_name IS NULL
       OR UPPER(REPLACE(REPLACE(REPLACE(REPLACE(@default_definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        THROW 50015, N'crm.crm_payroll_employees.id NEWID default verification failed', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
