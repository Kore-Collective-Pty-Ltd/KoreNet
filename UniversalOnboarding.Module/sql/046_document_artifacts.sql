-- ==========================================================================
-- 046_document_artifacts.sql — §58 binary document artifacts (PDF renders)
-- onboarding.document_artifacts: varbinary(max) payload + sha256 integrity.
-- ==========================================================================

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'onboarding' AND t.name = 'document_artifacts')
BEGIN
    CREATE TABLE onboarding.document_artifacts (
        artifact_id      uniqueidentifier NOT NULL
            CONSTRAINT PK_document_artifacts PRIMARY KEY DEFAULT NEWID(),
        document_id      uniqueidentifier NOT NULL,
        version          int              NOT NULL,
        content_type     nvarchar(64)     NOT NULL
            CONSTRAINT DF_doc_art_type DEFAULT 'application/pdf',
        content          varbinary(max)   NOT NULL,
        hash             nvarchar(64)     NOT NULL,
        page_count       int              NOT NULL,
        generated_by     nvarchar(128)    NOT NULL,
        generated_at     datetime2        NOT NULL
            CONSTRAINT DF_doc_art_generated DEFAULT SYSUTCDATETIME(),
        row_version      rowversion       NOT NULL
    );

    CREATE INDEX IX_doc_art_document ON onboarding.document_artifacts (document_id, version);
    CREATE INDEX IX_doc_art_hash     ON onboarding.document_artifacts (hash);
END
GO
