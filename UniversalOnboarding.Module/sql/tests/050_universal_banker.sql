SET NOCOUNT ON;
IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id = SCHEMA_ID(N'onboarding') AND name IN
    (N'banker_credentials',N'banker_licences',N'banker_competencies',N'banker_missions',
     N'banker_mandates',N'banker_mandate_scopes',N'banker_institution_acceptances')) <> 7
    THROW 51100, 'Expected seven Universal Banker tables.', 1;

DECLARE @credential uniqueidentifier = NEWID();
INSERT onboarding.banker_credentials
    (Id,TenantId,KoreId,Designation,Status,AssessmentEvidenceRef,ValidFrom,ExpiresAt)
VALUES (@credential,N'tenant-a',N'person',N'IKUB',N'Certified',N'evidence:assessment',
    '2026-10-01','2027-10-01');
BEGIN TRY
    INSERT onboarding.banker_competencies (Id,CredentialId,Endorsement,Proficiency,ValidatedAt,ExpiresAt,EvidenceRef)
    VALUES (NEWID(),@credential,N'ISO 20022',7,'2026-10-01','2027-10-01',N'evidence:assessment');
    THROW 51101, 'Invalid proficiency was accepted.', 1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() <> 547 THROW;
END CATCH;

BEGIN TRY
    INSERT onboarding.banker_licences (Id,TenantId,KoreId,Status,RevalidationEvidenceRef,ValidFrom,ExpiresAt)
    VALUES (NEWID(),N'tenant-a',N'person',N'UniversalAccess',N'evidence:licence','2026-10-01','2027-10-01');
    THROW 51102, 'Invalid licence status was accepted.', 1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() <> 547 THROW;
END CATCH;

DECLARE @mission uniqueidentifier = NEWID();
INSERT onboarding.banker_missions (Id,TenantId,IncidentRef,CommanderKoreId,State,Objective,ApprovalEvidenceRef,StartsAt,ExpiresAt)
VALUES (@mission,N'tenant-a',N'incident',N'commander',N'Active',N'investigate',N'evidence:approval','2026-10-01','2027-10-01');
BEGIN TRY
    INSERT onboarding.banker_mandates
        (Id,TenantId,KoreId,InstitutionRef,Jurisdiction,Role,Purpose,Status,ApprovalEvidenceRef,MissionId,StartsAt,ExpiresAt)
    VALUES (NEWID(),N'tenant-b',N'person',N'bank',N'ZA',N'investigator',N'investigate',N'Active',
        N'evidence:approval',@mission,'2026-10-01','2027-10-01');
    THROW 51103, 'Cross-tenant mission foreign key was accepted.', 1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() <> 547 THROW;
END CATCH;

IF EXISTS (SELECT 1 FROM onboarding.banker_credentials WHERE KoreId = N'PERSON')
    THROW 51104, 'Identity comparisons must be exact.', 1;

DECLARE @version binary(8) = (SELECT RowVersion FROM onboarding.banker_credentials WHERE Id = @credential);
UPDATE onboarding.banker_credentials SET Status = N'Suspended' WHERE Id = @credential;
UPDATE onboarding.banker_credentials SET Status = N'Certified' WHERE Id = @credential AND RowVersion = @version;
IF @@ROWCOUNT <> 0 THROW 51105, 'Stale row-version update succeeded.', 1;
SELECT N'PASS: seven tables, rerunnable schema, proficiency, licence states, tenant FK, exact identity, rowversion' AS result;