SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
DECLARE @lock_result int;
EXEC @lock_result = sys.sp_getapplock @Resource = N'UniversalBankerMigration050',
    @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 10000;
IF @lock_result < 0
    THROW 51001, 'Universal Banker migration lock unavailable.', 1;
IF OBJECT_ID(N'onboarding.banker_credentials', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_credentials) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_licences', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_licences) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_competencies', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_competencies) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_mandates', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_mandates) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_missions', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_missions) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_mandate_scopes', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_mandate_scopes) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
IF OBJECT_ID(N'onboarding.banker_institution_acceptances', N'U') IS NOT NULL
    IF EXISTS (SELECT 1 FROM onboarding.banker_institution_acceptances) THROW 51002, 'Preserve populated banker records; rollback refused.', 1;
DROP TABLE IF EXISTS onboarding.banker_mandate_scopes;
DROP TABLE IF EXISTS onboarding.banker_competencies;
DROP TABLE IF EXISTS onboarding.banker_mandates;
DROP TABLE IF EXISTS onboarding.banker_institution_acceptances;
DROP TABLE IF EXISTS onboarding.banker_missions;
DROP TABLE IF EXISTS onboarding.banker_licences;
DROP TABLE IF EXISTS onboarding.banker_credentials;
COMMIT TRANSACTION;