BEGIN TRANSACTION;
IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_capabilities] (
        [capability_pk] bigint NOT NULL IDENTITY,
        [capability_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [name] nvarchar(128) NOT NULL,
        [scope] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [certification_scope] nvarchar(512) NOT NULL,
        [version] nvarchar(64) NOT NULL,
        [implementation_owner] nvarchar(256) NOT NULL,
        [implemented_by] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [source_repositories] nvarchar(max) NOT NULL,
        [service_dependencies] nvarchar(max) NOT NULL,
        [infrastructure_dependencies] nvarchar(max) NOT NULL,
        [api_contracts] nvarchar(max) NOT NULL,
        [event_contracts] nvarchar(max) NOT NULL,
        [database_dependencies] nvarchar(max) NOT NULL,
        [security_requirements] nvarchar(max) NOT NULL,
        [operational_requirements] nvarchar(max) NOT NULL,
        [required_test_suites] nvarchar(max) NOT NULL,
        [required_audit_controls] nvarchar(max) NOT NULL,
        [current_status] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [quality_score] decimal(6,2) NULL,
        [dimensions_passing] int NOT NULL DEFAULT 0,
        [gates_passing] int NOT NULL DEFAULT 0,
        [last_evaluated_at] datetimeoffset NULL,
        [next_evaluation_due] datetimeoffset NULL,
        [created_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [updated_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        CONSTRAINT [PK_omega_capabilities] PRIMARY KEY ([capability_pk]),
        CONSTRAINT [CK_omega_capabilities_counts] CHECK ([dimensions_passing] BETWEEN 0 AND 16 AND [gates_passing] BETWEEN 0 AND 8),
        CONSTRAINT [CK_omega_capabilities_scope] CHECK ([scope] IN ('OMEGA','ABIF','SERVICE')),
        CONSTRAINT [CK_omega_capabilities_status] CHECK ([current_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED'))
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_scorecard_weights] (
        [weight_pk] bigint NOT NULL IDENTITY,
        [weight_set] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [group] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [weight] decimal(5,4) NOT NULL,
        [dimensions] nvarchar(max) NOT NULL,
        [updated_by] nvarchar(256) NOT NULL,
        [updated_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        CONSTRAINT [PK_omega_scorecard_weights] PRIMARY KEY ([weight_pk]),
        CONSTRAINT [CK_omega_weights_range] CHECK ([weight] > 0 AND [weight] <= 1)
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_dimension_assessments] (
        [assessment_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [dimension] nvarchar(4) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [outcome] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [evidence_root_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [evaluated_by] nvarchar(256) NOT NULL,
        [evaluated_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_dimension_assessments] PRIMARY KEY ([assessment_pk]),
        CONSTRAINT [CK_omega_assessments_dimension] CHECK ([dimension] IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11','C12','C13','C14','C15','C16')),
        CONSTRAINT [CK_omega_assessments_outcome] CHECK ([outcome] IN ('PASS','FAIL','NOT_EVALUATED','BLOCKED')),
        CONSTRAINT [CK_omega_assessments_pass_has_evidence] CHECK ([outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL),
        CONSTRAINT [FK_omega_dimension_assessments_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_drift_signals] (
        [drift_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [signal_type] nvarchar(40) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [severity] nvarchar(8) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [source] nvarchar(256) NOT NULL,
        [detected_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [resolved_at] datetimeoffset NULL,
        [resolution] nvarchar(1024) NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_drift_signals] PRIMARY KEY ([drift_pk]),
        CONSTRAINT [CK_omega_drift_resolution_paired] CHECK (CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END),
        CONSTRAINT [CK_omega_drift_severity] CHECK ([severity] IN ('CRITICAL','HIGH','MEDIUM','LOW')),
        CONSTRAINT [CK_omega_drift_type] CHECK ([signal_type] IN ('SOURCE_CHANGE','DEPLOYMENT_CHANGE','CONFIGURATION_DRIFT','SECURITY_VULNERABILITY','CERTIFICATE_EXPIRY','SECRET_ROTATION','API_CONTRACT_CHANGE','EVENT_SCHEMA_CHANGE','DATABASE_MIGRATION','DEPENDENCY_FAILURE','RUNTIME_FAILURE','PERFORMANCE_DEGRADATION','AUDIT_CONTROL_FAILURE','MISSING_FINANCIAL_EVIDENCE','INSTITUTIONAL_PERMISSION_CHANGE','EVIDENCE_EXPIRY')),
        CONSTRAINT [FK_omega_drift_signals_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_evidence_items] (
        [evidence_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [evidence_type] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [dimension] nvarchar(4) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [provenance] nvarchar(24) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [artefact_pk] bigint NULL,
        [uri] nvarchar(1024) NULL,
        [scope] nvarchar(256) NOT NULL,
        [producer] nvarchar(256) NOT NULL,
        [valid] bit NOT NULL DEFAULT CAST(1 AS bit),
        [retention_policy] nvarchar(64) NOT NULL,
        [issued_at] datetimeoffset NOT NULL,
        [expires_at] datetimeoffset NULL,
        [recorded_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_evidence_items] PRIMARY KEY ([evidence_pk]),
        CONSTRAINT [CK_omega_evidence_dimension] CHECK ([dimension] IS NULL OR [dimension] IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11','C12','C13','C14','C15','C16')),
        CONSTRAINT [CK_omega_evidence_located] CHECK ([artefact_pk] IS NOT NULL OR [uri] IS NOT NULL),
        CONSTRAINT [CK_omega_evidence_provenance] CHECK ([provenance] IN ('EXTERNAL_BANK','EXTERNAL_PROVIDER','INTERNAL_GENERATED','DERIVED')),
        CONSTRAINT [CK_omega_evidence_sha256_length] CHECK (LEN([sha256]) = 64),
        CONSTRAINT [CK_omega_evidence_type] CHECK ([evidence_type] IN ('SOURCE_CODE','BUILD','TEST_RESULT','SECURITY_SCAN','DEPLOYMENT_RECORD','RUNTIME_HEALTH','INTEGRATION_TEST','FINANCIAL_CONTROL','RECONCILIATION','PERFORMANCE_BENCHMARK','AUDIT_FINDING','OPERATIONAL_MONITORING','APPROVAL_RECORD')),
        CONSTRAINT [FK_omega_evidence_items_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_gate_results] (
        [gate_result_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [gate] nvarchar(4) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [outcome] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [evidence_root_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [certification_record_pk] bigint NULL,
        [evaluated_by] nvarchar(256) NOT NULL,
        [evaluated_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_gate_results] PRIMARY KEY ([gate_result_pk]),
        CONSTRAINT [CK_omega_gates_gate] CHECK ([gate] IN ('G1','G2','G3','G4','G5','G6','G7','G8')),
        CONSTRAINT [CK_omega_gates_outcome] CHECK ([outcome] IN ('PASS','FAIL','NOT_EVALUATED','BLOCKED')),
        CONSTRAINT [CK_omega_gates_pass_has_evidence] CHECK ([outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL OR [certification_record_pk] IS NOT NULL),
        CONSTRAINT [FK_omega_gate_results_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_remediation_work_items] (
        [work_item_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [failure_ref] nvarchar(8) NOT NULL,
        [component] nvarchar(256) NOT NULL,
        [root_cause] nvarchar(1024) NULL,
        [status] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [assignee] nvarchar(256) NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [created_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [updated_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_remediation_work_items] PRIMARY KEY ([work_item_pk]),
        CONSTRAINT [CK_omega_work_root_cause] CHECK ([status] = 'OPEN' OR [root_cause] IS NOT NULL),
        CONSTRAINT [CK_omega_work_status] CHECK ([status] IN ('OPEN','IN_PROGRESS','UNDER_REVIEW','DEPLOYED','VERIFIED','CLOSED')),
        CONSTRAINT [FK_omega_remediation_work_items_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_seals] (
        [seal_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [payload] nvarchar(max) NOT NULL,
        [payload_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [signature] nvarchar(max) NOT NULL,
        [algorithm] nvarchar(8) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [signer] nvarchar(256) NOT NULL,
        [anchor_reference] nvarchar(256) NULL,
        [issued_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [expires_at] datetimeoffset NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        CONSTRAINT [PK_omega_seals] PRIMARY KEY ([seal_pk]),
        CONSTRAINT [CK_omega_seals_algorithm] CHECK ([algorithm] IN ('RS256','ES256','HS256')),
        CONSTRAINT [CK_omega_seals_sha256_length] CHECK (LEN([payload_sha256]) = 64),
        CONSTRAINT [CK_omega_seals_signer_present] CHECK (LEN(LTRIM([signer])) > 0),
        CONSTRAINT [FK_omega_seals_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_status_history] (
        [history_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [from_status] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [to_status] nvarchar(32) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [reason] nvarchar(1024) NOT NULL,
        [actor] nvarchar(256) NOT NULL,
        [evidence_root_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [occurred_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        CONSTRAINT [PK_omega_status_history] PRIMARY KEY ([history_pk]),
        CONSTRAINT [CK_omega_history_actor_present] CHECK (LEN(LTRIM([actor])) > 0),
        CONSTRAINT [CK_omega_history_from_status] CHECK ([from_status] IS NULL OR [from_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED')),
        CONSTRAINT [CK_omega_history_to_status] CHECK ([to_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED')),
        CONSTRAINT [FK_omega_status_history_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE TABLE [certification].[omega_certification_records] (
        [record_pk] bigint NOT NULL IDENTITY,
        [capability_pk] bigint NOT NULL,
        [decision] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [decided_by] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [implemented_by] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [evidence_root_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [seal_pk] bigint NULL,
        [reassessment_due] datetimeoffset NULL,
        [decided_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_omega_certification_records] PRIMARY KEY ([record_pk]),
        CONSTRAINT [CK_omega_records_certified_has_seal] CHECK ([decision] <> 'CERTIFIED' OR [seal_pk] IS NOT NULL),
        CONSTRAINT [CK_omega_records_decision] CHECK ([decision] IN ('CERTIFIED','REJECTED','SUSPENDED','REVOKED')),
        CONSTRAINT [CK_omega_records_no_self_cert] CHECK ([decided_by] <> [implemented_by]),
        CONSTRAINT [CK_omega_records_root_length] CHECK (LEN([evidence_root_sha256]) = 64),
        CONSTRAINT [FK_omega_certification_records_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE,
        CONSTRAINT [FK_omega_certification_records_omega_seals_seal_pk] FOREIGN KEY ([seal_pk]) REFERENCES [certification].[omega_seals] ([seal_pk]) ON DELETE NO ACTION
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_capabilities_status] ON [certification].[omega_capabilities] ([scope], [current_status]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE UNIQUE INDEX [UX_omega_capabilities_id] ON [certification].[omega_capabilities] ([capability_id]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_certification_records_seal_pk] ON [certification].[omega_certification_records] ([seal_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_records_capability] ON [certification].[omega_certification_records] ([capability_pk], [decided_at] DESC);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE UNIQUE INDEX [UX_omega_assessments_dimension] ON [certification].[omega_dimension_assessments] ([capability_pk], [dimension]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_drift_open] ON [certification].[omega_drift_signals] ([capability_pk], [resolved_at]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_drift_severity] ON [certification].[omega_drift_signals] ([severity], [detected_at] DESC);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_evidence_capability] ON [certification].[omega_evidence_items] ([capability_pk], [dimension], [evidence_type]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    EXEC(N'CREATE INDEX [IX_omega_evidence_expiry] ON [certification].[omega_evidence_items] ([expires_at]) WHERE [expires_at] IS NOT NULL AND [valid] = 1');
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE UNIQUE INDEX [UX_omega_gates_gate] ON [certification].[omega_gate_results] ([capability_pk], [gate]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_work_capability] ON [certification].[omega_remediation_work_items] ([capability_pk], [status]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE UNIQUE INDEX [UX_omega_weights_set_group] ON [certification].[omega_scorecard_weights] ([weight_set], [group]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_seals_capability_pk] ON [certification].[omega_seals] ([capability_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_seals_payload] ON [certification].[omega_seals] ([payload_sha256]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    CREATE INDEX [IX_omega_history_capability] ON [certification].[omega_status_history] ([capability_pk], [occurred_at] DESC);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029055200_OmegaCertificationMatrix'
)
BEGIN
    INSERT INTO [operations].[__EFMigrationsHistory] ([MigrationId], [ProductVersion])
    VALUES (N'20261029055200_OmegaCertificationMatrix', N'10.0.3');
END;

COMMIT;
GO

