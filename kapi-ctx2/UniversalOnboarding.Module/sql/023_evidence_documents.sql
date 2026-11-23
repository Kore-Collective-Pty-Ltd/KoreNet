-- =====================================================================
-- Universal Onboarding — Evidence Packs (§58) + Generated Documents (§46/§47)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Schema: audit. Evidence packs are versioned, hash-verified assemblies;
-- generated documents are immutable, signed renderings (json | markdown).
-- Signing uses a Key Vault *reference* — no key material is ever stored.
-- =====================================================================
SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'audit')
    EXEC('CREATE SCHEMA audit AUTHORIZATION dbo');
GO

-- ---------- audit.evidence_packs ----------
CREATE TABLE audit.evidence_packs (
    pack_id        uniqueidentifier NOT NULL CONSTRAINT PK_evidence_packs PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    tenant_id      nvarchar(64)   NOT NULL CONSTRAINT DF_ep_tenant DEFAULT '',
    version        int            NOT NULL,
    pack_json      nvarchar(max)  NOT NULL,
    hash           nvarchar(64)   NOT NULL,
    generated_by   nvarchar(256)  NOT NULL CONSTRAINT DF_ep_gen DEFAULT '',
    created_at     datetime2      NOT NULL CONSTRAINT DF_ep_created DEFAULT SYSUTCDATETIME()
);
CREATE UNIQUE INDEX UX_evidence_packs_version ON audit.evidence_packs (onboarding_id, version);
CREATE INDEX IX_evidence_packs_tenant ON audit.evidence_packs (tenant_id);
GO

-- ---------- audit.generated_documents ----------
CREATE TABLE audit.generated_documents (
    document_id    uniqueidentifier NOT NULL CONSTRAINT PK_gendocs PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    tenant_id      nvarchar(64)   NOT NULL CONSTRAINT DF_gd_tenant DEFAULT '',
    doc_type       nvarchar(32)   NOT NULL
                   CONSTRAINT CK_gd_doctype CHECK (doc_type IN (
                       'application_summary','blueprint','dsm_summary','approval_record',
                       'go_live_certificate','acceptance_certificate','evidence_pack')),
    title          nvarchar(256)  NOT NULL CONSTRAINT DF_gd_title DEFAULT '',
    format         nvarchar(16)   NOT NULL CONSTRAINT DF_gd_format DEFAULT 'json'
                   CONSTRAINT CK_gd_format CHECK (format IN ('json','markdown')),
    content        nvarchar(max)  NOT NULL,
    hash           nvarchar(64)   NOT NULL,
    signature      nvarchar(128)  NOT NULL CONSTRAINT DF_gd_sig DEFAULT '',
    version        int            NOT NULL,
    generated_by   nvarchar(256)  NOT NULL CONSTRAINT DF_gd_gen DEFAULT '',
    created_at     datetime2      NOT NULL CONSTRAINT DF_gd_created DEFAULT SYSUTCDATETIME(),
    row_version    rowversion     NOT NULL
);
CREATE INDEX IX_gendocs_onboarding ON audit.generated_documents (onboarding_id, doc_type, version DESC);
CREATE INDEX IX_gendocs_type ON audit.generated_documents (doc_type, created_at DESC);
CREATE INDEX IX_gendocs_tenant ON audit.generated_documents (tenant_id);
GO
