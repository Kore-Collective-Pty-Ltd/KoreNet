BEGIN TRANSACTION;
IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE TABLE [certification].[mqsga_engagements] (
        [engagement_pk] bigint NOT NULL IDENTITY,
        [engagement_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [capability_pk] bigint NOT NULL,
        [auditor] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [implemented_by] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [scope] nvarchar(64) NOT NULL,
        [status] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [opened_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [concluded_at] datetimeoffset NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_mqsga_engagements] PRIMARY KEY ([engagement_pk]),
        CONSTRAINT [CK_mqsga_engagements_independence] CHECK ([auditor] <> [implemented_by]),
        CONSTRAINT [CK_mqsga_engagements_status] CHECK ([status] IN ('OPEN','IN_REVIEW','CONCLUDED','SUSPENDED')),
        CONSTRAINT [FK_mqsga_engagements_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE TABLE [certification].[mqsga_attestations] (
        [attestation_pk] bigint NOT NULL IDENTITY,
        [engagement_pk] bigint NOT NULL,
        [capability_pk] bigint NOT NULL,
        [verdict] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [auditor] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [implemented_by] nvarchar(256) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [package] nvarchar(max) NOT NULL,
        [package_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [signature] nvarchar(max) NOT NULL,
        [algorithm] nvarchar(8) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [anchor_reference] nvarchar(256) NULL,
        [issued_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [expires_at] datetimeoffset NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_mqsga_attestations] PRIMARY KEY ([attestation_pk]),
        CONSTRAINT [CK_mqsga_attestations_algorithm] CHECK ([algorithm] IN ('RS256','ES256','HS256')),
        CONSTRAINT [CK_mqsga_attestations_independence] CHECK ([auditor] <> [implemented_by]),
        CONSTRAINT [CK_mqsga_attestations_sha256_length] CHECK (LEN([package_sha256]) = 64),
        CONSTRAINT [CK_mqsga_attestations_verdict] CHECK ([verdict] IN ('ASSURED','QUALIFIED','DISCLAIMED','ADVERSE')),
        CONSTRAINT [FK_mqsga_attestations_mqsga_engagements_engagement_pk] FOREIGN KEY ([engagement_pk]) REFERENCES [certification].[mqsga_engagements] ([engagement_pk]) ON DELETE CASCADE,
        CONSTRAINT [FK_mqsga_attestations_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE NO ACTION
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE TABLE [certification].[mqsga_evidence_reviews] (
        [review_pk] bigint NOT NULL IDENTITY,
        [engagement_pk] bigint NOT NULL,
        [evidence_pk] bigint NOT NULL,
        [outcome] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [reviewer_sha256] char(64) COLLATE SQL_Latin1_General_CP1_CS_AS NULL,
        [reviewer] nvarchar(256) NOT NULL,
        [reviewed_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [detail] nvarchar(max) NULL,
        CONSTRAINT [PK_mqsga_evidence_reviews] PRIMARY KEY ([review_pk]),
        CONSTRAINT [CK_mqsga_reviews_outcome] CHECK ([outcome] IN ('VERIFIED','REJECTED','INSUFFICIENT')),
        CONSTRAINT [CK_mqsga_reviews_reviewer_present] CHECK (LEN(LTRIM([reviewer])) > 0),
        CONSTRAINT [CK_mqsga_reviews_sha256_length] CHECK ([reviewer_sha256] IS NULL OR LEN([reviewer_sha256]) = 64),
        CONSTRAINT [FK_mqsga_evidence_reviews_mqsga_engagements_engagement_pk] FOREIGN KEY ([engagement_pk]) REFERENCES [certification].[mqsga_engagements] ([engagement_pk]) ON DELETE CASCADE,
        CONSTRAINT [FK_mqsga_evidence_reviews_omega_evidence_items_evidence_pk] FOREIGN KEY ([evidence_pk]) REFERENCES [certification].[omega_evidence_items] ([evidence_pk]) ON DELETE NO ACTION
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE TABLE [certification].[mqsga_findings] (
        [finding_pk] bigint NOT NULL IDENTITY,
        [engagement_pk] bigint NOT NULL,
        [capability_pk] bigint NOT NULL,
        [subject_ref] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [severity] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [status] nvarchar(16) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        [title] nvarchar(512) NOT NULL,
        [detail] nvarchar(max) NULL,
        [raised_by] nvarchar(256) NOT NULL,
        [raised_at] datetimeoffset NOT NULL DEFAULT (SYSDATETIMEOFFSET()),
        [resolved_at] datetimeoffset NULL,
        [resolution] nvarchar(1024) NULL,
        [correlation_id] nvarchar(64) COLLATE SQL_Latin1_General_CP1_CS_AS NOT NULL,
        CONSTRAINT [PK_mqsga_findings] PRIMARY KEY ([finding_pk]),
        CONSTRAINT [CK_mqsga_findings_resolution_paired] CHECK (CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END),
        CONSTRAINT [CK_mqsga_findings_severity] CHECK ([severity] IN ('BLOCKER','HIGH','MEDIUM','LOW','OBSERVATION')),
        CONSTRAINT [CK_mqsga_findings_status] CHECK ([status] IN ('OPEN','ACKNOWLEDGED','REMEDIATED','WAIVED')),
        CONSTRAINT [FK_mqsga_findings_mqsga_engagements_engagement_pk] FOREIGN KEY ([engagement_pk]) REFERENCES [certification].[mqsga_engagements] ([engagement_pk]) ON DELETE CASCADE,
        CONSTRAINT [FK_mqsga_findings_omega_capabilities_capability_pk] FOREIGN KEY ([capability_pk]) REFERENCES [certification].[omega_capabilities] ([capability_pk]) ON DELETE NO ACTION
    );
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_attestations_capability] ON [certification].[mqsga_attestations] ([capability_pk], [issued_at] DESC);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_attestations_engagement_pk] ON [certification].[mqsga_attestations] ([engagement_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_engagements_capability] ON [certification].[mqsga_engagements] ([capability_pk], [status]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE UNIQUE INDEX [UX_mqsga_engagements_id] ON [certification].[mqsga_engagements] ([engagement_id]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_evidence_reviews_evidence_pk] ON [certification].[mqsga_evidence_reviews] ([evidence_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE UNIQUE INDEX [UX_mqsga_reviews_evidence] ON [certification].[mqsga_evidence_reviews] ([engagement_pk], [evidence_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_findings_engagement_pk] ON [certification].[mqsga_findings] ([engagement_pk]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    CREATE INDEX [IX_mqsga_findings_open] ON [certification].[mqsga_findings] ([capability_pk], [status]);
END;

IF NOT EXISTS (
    SELECT * FROM [operations].[__EFMigrationsHistory]
    WHERE [MigrationId] = N'20261029191001_MqsgaAudit'
)
BEGIN
    INSERT INTO [operations].[__EFMigrationsHistory] ([MigrationId], [ProductVersion])
    VALUES (N'20261029191001_MqsgaAudit', N'10.0.3');
END;

COMMIT;
GO

