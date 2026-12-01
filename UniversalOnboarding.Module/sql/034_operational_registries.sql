-- =====================================================================
-- Fragment 034 — §2 operational systems of record (registry schema)
-- Tables: notifications, sla_definitions, support_cases, integrations,
--         configuration_items, document_metadata, credential_metadata,
--         certificates, roles, permissions.
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (registry schema).
-- Standards: uniqueidentifier PKs, datetime2 UTC, nvarchar, rowversion
-- optimistic concurrency, unique + check constraints.
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- registry.notifications ----------
-- QUEUED → SENT | FAILED (attempts++), SUPPRESSED terminal (FAILED may retry → QUEUED).
CREATE TABLE registry.notifications (
    notification_id   uniqueidentifier NOT NULL CONSTRAINT PK_notifications PRIMARY KEY DEFAULT NEWID(),
    recipient_ref     nvarchar(256)  NOT NULL,
    channel           nvarchar(16)   NOT NULL
                      CONSTRAINT CK_notifications_channel CHECK (channel IN ('email','teams','sms','webhook')),
    template_key      nvarchar(128)  NOT NULL CONSTRAINT DF_notifications_template DEFAULT '',
    payload_json      nvarchar(max)  NOT NULL CONSTRAINT DF_notifications_payload DEFAULT '{}',
    state             nvarchar(16)   NOT NULL CONSTRAINT DF_notifications_state DEFAULT 'QUEUED'
                      CONSTRAINT CK_notifications_state CHECK (state IN ('QUEUED','SENT','FAILED','SUPPRESSED')),
    attempts          int            NOT NULL CONSTRAINT DF_notifications_attempts DEFAULT 0,
    correlation_id    nvarchar(64)   NOT NULL CONSTRAINT DF_notifications_corr DEFAULT '',
    sent_at           datetime2      NULL,
    created_at        datetime2      NOT NULL CONSTRAINT DF_notifications_created DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL
);
-- Delivery workers drain QUEUED rows in creation order.
CREATE INDEX IX_notifications_state_created ON registry.notifications (state, created_at);
-- Correlation-chain lookups (which notifications did a flow emit).
CREATE INDEX IX_notifications_correlation ON registry.notifications (correlation_id);
GO

-- ---------- registry.sla_definitions ----------
CREATE TABLE registry.sla_definitions (
    sla_id            uniqueidentifier NOT NULL CONSTRAINT PK_sla_definitions PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NOT NULL CONSTRAINT DF_sla_tenant DEFAULT '',
    name              nvarchar(256)  NOT NULL,
    metric            nvarchar(128)  NOT NULL,
    target_value      float          NOT NULL CONSTRAINT CK_sla_target CHECK (target_value >= 0),
    unit              nvarchar(32)   NOT NULL CONSTRAINT DF_sla_unit DEFAULT '',
    window_minutes    int            NOT NULL CONSTRAINT CK_sla_window CHECK (window_minutes > 0),
    severity          nvarchar(16)   NOT NULL CONSTRAINT DF_sla_severity DEFAULT 'medium',
    active            bit            NOT NULL CONSTRAINT DF_sla_active DEFAULT 1,
    row_version       rowversion     NOT NULL
);
-- Hot path: active objectives per tenant.
CREATE INDEX IX_sla_tenant_active ON registry.sla_definitions (tenant_id, active);
GO

-- ---------- registry.support_cases ----------
-- OPEN → TRIAGED → IN_PROGRESS → RESOLVED → CLOSED (CLOSED terminal — service guarded).
CREATE TABLE registry.support_cases (
    case_id           uniqueidentifier NOT NULL CONSTRAINT PK_support_cases PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NOT NULL CONSTRAINT DF_support_tenant DEFAULT '',
    subject           nvarchar(512)  NOT NULL,
    category          nvarchar(64)   NOT NULL CONSTRAINT DF_support_category DEFAULT '',
    severity          nvarchar(16)   NOT NULL CONSTRAINT DF_support_severity DEFAULT 'medium',
    state             nvarchar(16)   NOT NULL CONSTRAINT DF_support_state DEFAULT 'OPEN'
                      CONSTRAINT CK_support_state CHECK (state IN ('OPEN','TRIAGED','IN_PROGRESS','RESOLVED','CLOSED')),
    assignee          nvarchar(256)  NOT NULL CONSTRAINT DF_support_assignee DEFAULT '',
    opened_by         nvarchar(256)  NOT NULL,
    correlation_id    nvarchar(64)   NOT NULL CONSTRAINT DF_support_corr DEFAULT '',
    opened_at         datetime2      NOT NULL CONSTRAINT DF_support_opened DEFAULT SYSUTCDATETIME(),
    resolved_at       datetime2      NULL,
    row_version       rowversion     NOT NULL
);
CREATE INDEX IX_support_tenant_state ON registry.support_cases (tenant_id, state);
CREATE INDEX IX_support_correlation ON registry.support_cases (correlation_id);
CREATE INDEX IX_support_assignee ON registry.support_cases (assignee);
GO

-- ---------- registry.integrations ----------
-- One registration per (tenant, key, environment); tenant_id NULL/'' = platform-level.
CREATE TABLE registry.integrations (
    integration_id    uniqueidentifier NOT NULL CONSTRAINT PK_integrations PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NULL,
    integration_key   nvarchar(128)  NOT NULL,
    type              nvarchar(16)   NOT NULL
                      CONSTRAINT CK_integrations_type CHECK (type IN ('api','connector','adapter','eventing','database')),
    endpoint          nvarchar(512)  NOT NULL CONSTRAINT DF_integrations_endpoint DEFAULT '',
    auth_method       nvarchar(64)   NOT NULL CONSTRAINT DF_integrations_auth DEFAULT '',
    environment       nvarchar(32)   NOT NULL CONSTRAINT DF_integrations_env DEFAULT 'production',
    owner             nvarchar(128)  NOT NULL CONSTRAINT DF_integrations_owner DEFAULT '',
    status            nvarchar(16)   NOT NULL CONSTRAINT DF_integrations_status DEFAULT 'DRAFT'
                      CONSTRAINT CK_integrations_status CHECK (status IN ('DRAFT','ACTIVE','DISABLED','RETIRED')),
    health_status     nvarchar(32)   NOT NULL CONSTRAINT DF_integrations_health DEFAULT 'unknown',
    last_health_at    datetime2      NULL,
    created_at        datetime2      NOT NULL CONSTRAINT DF_integrations_created DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL,
    CONSTRAINT UQ_integrations_key_env UNIQUE (tenant_id, integration_key, environment)
);
-- Health dashboards slice by lifecycle + probe state.
CREATE INDEX IX_integrations_status_health ON registry.integrations (status, health_status);
GO

-- ---------- registry.configuration_items ----------
-- Append-only versioning (§54): upsert inserts version = max+1 per
-- (scope, scope_ref, config_key) — history is never overwritten.
CREATE TABLE registry.configuration_items (
    config_id         uniqueidentifier NOT NULL CONSTRAINT PK_configuration_items PRIMARY KEY DEFAULT NEWID(),
    scope             nvarchar(16)   NOT NULL CONSTRAINT DF_config_scope DEFAULT 'global'
                      CONSTRAINT CK_config_scope CHECK (scope IN ('global','tenant','module')),
    scope_ref         nvarchar(128)  NOT NULL CONSTRAINT DF_config_scoperef DEFAULT '',
    config_key        nvarchar(256)  NOT NULL,
    config_json       nvarchar(max)  NOT NULL CONSTRAINT DF_config_json DEFAULT '{}',
    version           int            NOT NULL CONSTRAINT DF_config_version DEFAULT 1,
    updated_by        nvarchar(256)  NOT NULL CONSTRAINT DF_config_updatedby DEFAULT '',
    updated_at        datetime2      NOT NULL CONSTRAINT DF_config_updated DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL,
    CONSTRAINT UQ_config_key_version UNIQUE (scope, scope_ref, config_key, version)
);
GO

-- ---------- registry.document_metadata ----------
-- Metadata side of document artefacts; binaries live in storage (storage_ref).
CREATE TABLE registry.document_metadata (
    doc_meta_id       uniqueidentifier NOT NULL CONSTRAINT PK_document_metadata PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NOT NULL CONSTRAINT DF_docmeta_tenant DEFAULT '',
    doc_type          nvarchar(64)   NOT NULL,
    title             nvarchar(256)  NOT NULL,
    storage_ref       nvarchar(512)  NOT NULL,
    hash              nvarchar(64)   NOT NULL CONSTRAINT DF_docmeta_hash DEFAULT '',
    classification    nvarchar(32)   NOT NULL CONSTRAINT DF_docmeta_class DEFAULT 'internal',
    retention_until   datetime2      NULL,
    uploaded_by       nvarchar(256)  NOT NULL CONSTRAINT DF_docmeta_uploadedby DEFAULT '',
    created_at        datetime2      NOT NULL CONSTRAINT DF_docmeta_created DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL
);
CREATE INDEX IX_docmeta_tenant_type ON registry.document_metadata (tenant_id, doc_type);
CREATE INDEX IX_docmeta_hash ON registry.document_metadata (hash);
CREATE INDEX IX_docmeta_retention ON registry.document_metadata (retention_until);
GO

-- ---------- registry.credential_metadata ----------
-- NEVER-STORE-SECRETS: keyvault_ref is mandatory and must be kv:// —
-- secret material may never be persisted (CK_credmeta_ref_shape).
-- State machine: ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED (service guarded).
CREATE TABLE registry.credential_metadata (
    cred_meta_id      uniqueidentifier NOT NULL CONSTRAINT PK_credential_metadata PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NOT NULL CONSTRAINT DF_credmeta_tenant DEFAULT '',
    cred_type         nvarchar(32)   NOT NULL
                      CONSTRAINT CK_credmeta_type CHECK (cred_type IN
                          ('managed_identity','workload_identity','service_principal',
                           'client_cert','mtls','signing','encryption')),
    keyvault_ref      nvarchar(512)  NOT NULL
                      CONSTRAINT CK_credmeta_ref_shape CHECK (keyvault_ref LIKE 'kv://%'),
    subject           nvarchar(256)  NOT NULL CONSTRAINT DF_credmeta_subject DEFAULT '',
    expires_at        datetime2      NULL,
    rotation_due      datetime2      NULL,
    state             nvarchar(16)   NOT NULL CONSTRAINT DF_credmeta_state DEFAULT 'ACTIVE'
                      CONSTRAINT CK_credmeta_state CHECK (state IN ('ACTIVE','ROTATING','EXPIRED','REVOKED')),
    created_at        datetime2      NOT NULL CONSTRAINT DF_credmeta_created DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL
);
CREATE INDEX IX_credmeta_tenant_state ON registry.credential_metadata (tenant_id, state);
-- Rotation sweeps scan expiry/rotation horizons.
CREATE INDEX IX_credmeta_expires ON registry.credential_metadata (expires_at);
CREATE INDEX IX_credmeta_rotation ON registry.credential_metadata (rotation_due);
GO

-- ---------- registry.certificates ----------
-- Thumbprint dedupes within a tenant; shared platform certs may appear under
-- multiple tenants. MarkExpiredSweepAsync drives VALID→EXPIRING→EXPIRED.
CREATE TABLE registry.certificates (
    cert_id           uniqueidentifier NOT NULL CONSTRAINT PK_certificates PRIMARY KEY DEFAULT NEWID(),
    tenant_id         nvarchar(64)   NOT NULL CONSTRAINT DF_certificates_tenant DEFAULT '',
    thumbprint        nvarchar(128)  NOT NULL,
    subject           nvarchar(256)  NOT NULL,
    issuer            nvarchar(256)  NOT NULL CONSTRAINT DF_certificates_issuer DEFAULT '',
    purpose           nvarchar(64)   NOT NULL CONSTRAINT DF_certificates_purpose DEFAULT '',
    not_before        datetime2      NOT NULL,
    not_after         datetime2      NOT NULL,
    keyvault_ref      nvarchar(512)  NULL,
    state             nvarchar(16)   NOT NULL CONSTRAINT DF_certificates_state DEFAULT 'VALID'
                      CONSTRAINT CK_certificates_state CHECK (state IN ('VALID','EXPIRING','EXPIRED','REVOKED')),
    created_at        datetime2      NOT NULL CONSTRAINT DF_certificates_created DEFAULT SYSUTCDATETIME(),
    row_version       rowversion     NOT NULL,
    CONSTRAINT UQ_certificates_thumbprint UNIQUE (tenant_id, thumbprint),
    CONSTRAINT CK_certificates_validity CHECK (not_after > not_before)
);
-- Expiry sweep + drift checks scan by state and validity horizon.
CREATE INDEX IX_certificates_state_expiry ON registry.certificates (state, not_after);
GO

-- ---------- registry.roles ----------
CREATE TABLE registry.roles (
    role_id           uniqueidentifier NOT NULL CONSTRAINT PK_roles PRIMARY KEY DEFAULT NEWID(),
    role_key          nvarchar(128)  NOT NULL,
    name              nvarchar(256)  NOT NULL,
    scope             nvarchar(32)   NOT NULL CONSTRAINT DF_roles_scope DEFAULT 'tenant',
    permissions_json  nvarchar(max)  NOT NULL CONSTRAINT DF_roles_perms DEFAULT '[]',
    built_in          bit            NOT NULL CONSTRAINT DF_roles_builtin DEFAULT 0,
    row_version       rowversion     NOT NULL,
    CONSTRAINT UQ_roles_key UNIQUE (role_key)
);
CREATE INDEX IX_roles_scope ON registry.roles (scope);
GO

-- ---------- registry.permissions ----------
-- resource+action is the natural key — a second key for the same pair would
-- be an ambiguous grant.
CREATE TABLE registry.permissions (
    permission_id     uniqueidentifier NOT NULL CONSTRAINT PK_permissions PRIMARY KEY DEFAULT NEWID(),
    permission_key    nvarchar(128)  NOT NULL,
    name              nvarchar(256)  NOT NULL,
    resource          nvarchar(128)  NOT NULL,
    action            nvarchar(64)   NOT NULL,
    row_version       rowversion     NOT NULL,
    CONSTRAINT UQ_permissions_key UNIQUE (permission_key),
    CONSTRAINT UQ_permissions_resource_action UNIQUE (resource, action)
);
GO
