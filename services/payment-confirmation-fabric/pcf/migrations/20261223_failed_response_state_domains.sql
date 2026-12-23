SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- Omega 7.7.7 v1.4 failed-payment response handling persists coverage matrix
-- and incident records in the generic PCF operational-state store. The original
-- StateRecords check constraint admitted only the twin/case domains, so widen it
-- without weakening payload/history integrity controls.
DECLARE @name nvarchar(256);
DECLARE constraint_names CURSOR LOCAL FAST_FORWARD FOR
    SELECT cc.name
    FROM sys.check_constraints cc
    JOIN sys.columns c
      ON c.object_id = cc.parent_object_id
     AND c.column_id = cc.parent_column_id
    WHERE cc.parent_object_id = OBJECT_ID(N'pcf.StateRecords')
      AND c.name = N'Domain';
OPEN constraint_names;
FETCH NEXT FROM constraint_names INTO @name;
WHILE @@FETCH_STATUS = 0
BEGIN
    EXEC(N'ALTER TABLE pcf.StateRecords DROP CONSTRAINT ' + QUOTENAME(@name));
    FETCH NEXT FROM constraint_names INTO @name;
END
CLOSE constraint_names;
DEALLOCATE constraint_names;

IF NOT EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE name = N'CK_pcf_StateRecords_Domain'
      AND parent_object_id = OBJECT_ID(N'pcf.StateRecords')
)
ALTER TABLE pcf.StateRecords WITH CHECK ADD CONSTRAINT CK_pcf_StateRecords_Domain
CHECK (Domain IN ('TRANSACTION_TWIN','CASE_STATE','PAYMENT_COVERAGE','FAILED_RESPONSE_INCIDENT'));

ALTER TABLE pcf.StateRecords CHECK CONSTRAINT CK_pcf_StateRecords_Domain;
COMMIT TRANSACTION;
