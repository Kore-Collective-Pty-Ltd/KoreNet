-- Reviewed contingency rollback for 008_crm_payroll_employees_id_default.sql.
-- The runbook's automatic rollback uses this same narrow shape only when the
-- constraint was created by that execution. This file is evidence/operator
-- contingency only; it is not applied by the application or runbook.
-- Existing employee rows and identifiers are unaffected because the constraint
-- only governs future inserts.

IF EXISTS (
    SELECT 1
    FROM sys.default_constraints
    WHERE name = N'DF_crm_payroll_employees_id'
      AND parent_object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')
)
BEGIN
    ALTER TABLE crm.[crm_payroll_employees]
        DROP CONSTRAINT [DF_crm_payroll_employees_id];
END;
