-- =====================================================================
-- Fragment 042 — Credential Factory (§48)
-- onboarding.credential_requests: one durable record per credential the
-- platform issues for an onboarding — KoreID, managed / workload
-- identities, service principals, and client / mTLS / signing /
-- encryption certificates.
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (onboarding schema,
--             onboarding.applications).
--
-- NEVER-STORE-SECRETS INVARIANT — enforced in depth:
--   * No column on this table can carry secret material. The only
--     issuance artefact is keyvault_ref: an environment-scoped kv://
--     Key Vault / Workload Identity reference resolved at
--     materialisation time by the sovereign control plane.
--   * CK_credreq_ref_shape fails closed at the database boundary —
--     anything that is not '' (pending approval) or 'kv://...' is
--     rejected outright.
--   * Rotation never writes material either: it only mints a new
--     version segment inside the kv:// reference.
--
-- No temporal history table: every state transition is already
-- hash-chained into audit.audit_events by AuditFabric (CredentialRequested/
-- Issued/Approved/Rotated/Revoked/Expired/RotationDue/ManifestIssued).
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- onboarding.credential_requests ----------
CREATE TABLE onboarding.credential_requests (
    request_id     uniqueidentifier NOT NULL CONSTRAINT PK_credential_requests PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    cred_type      nvarchar(32)   NOT NULL
                   CONSTRAINT CK_credreq_type CHECK (cred_type IN (
                       'kore_id','managed_identity','workload_identity','service_principal',
                       'client_cert','mtls_cert','signing_cert','encryption_cert')),
    subject        nvarchar(256)  NOT NULL,
    purpose        nvarchar(1024) NOT NULL CONSTRAINT DF_credreq_purpose DEFAULT '',
    environment    nvarchar(32)   NOT NULL CONSTRAINT DF_credreq_env DEFAULT 'production',
    keyvault_ref   nvarchar(512)  NOT NULL CONSTRAINT DF_credreq_ref DEFAULT ''
                   CONSTRAINT CK_credreq_ref_shape CHECK (keyvault_ref = '' OR keyvault_ref LIKE 'kv://%'),
    state          nvarchar(16)   NOT NULL CONSTRAINT DF_credreq_state DEFAULT 'REQUESTED'
                   CONSTRAINT CK_credreq_state CHECK (state IN ('REQUESTED','ISSUED','ROTATING','REVOKED','EXPIRED')),
    issued_at      datetime2      NULL,
    expires_at     datetime2      NULL,
    rotation_due   datetime2      NULL,
    requested_by   nvarchar(256)  NOT NULL CONSTRAINT DF_credreq_requested DEFAULT '',
    approved_by    nvarchar(256)  NULL,
    revoked_at     datetime2      NULL,
    revoke_reason  nvarchar(1024) NOT NULL CONSTRAINT DF_credreq_reason DEFAULT '',
    correlation_id nvarchar(64)   NOT NULL CONSTRAINT DF_credreq_corr DEFAULT '',
    created_at     datetime2      NOT NULL CONSTRAINT DF_credreq_created DEFAULT SYSUTCDATETIME(),
    updated_at     datetime2      NOT NULL CONSTRAINT DF_credreq_updated DEFAULT SYSUTCDATETIME(),
    row_version    rowversion     NOT NULL,
    CONSTRAINT FK_credreq_onboarding FOREIGN KEY (onboarding_id)
        REFERENCES onboarding.applications (onboarding_id)
);
GO

-- Per-onboarding lifecycle views (state-filtered lists, ListAsync ordering).
CREATE INDEX IX_credreq_onboarding_state ON onboarding.credential_requests (onboarding_id, state);
-- Idempotency / dedup surface for IssueForDsmAsync: live requests per (credType, subject).
CREATE INDEX IX_credreq_subject ON onboarding.credential_requests (onboarding_id, cred_type, subject);
-- Expiry sweep: expires_at < now on live credentials.
CREATE INDEX IX_credreq_expires ON onboarding.credential_requests (expires_at);
-- Rotation sweep: rotation_due < now on ISSUED credentials.
CREATE INDEX IX_credreq_rotation ON onboarding.credential_requests (rotation_due);
GO
