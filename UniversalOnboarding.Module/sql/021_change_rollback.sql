-- =====================================================================
-- Universal Onboarding Factory — MSSQL / Azure SQL schema fragment 021
-- Change management (§40) + rollback (§41).
-- Tables: dsm.change_requests, dsm.rollback_plans.
-- Apply after 001_universal_onboarding_mssql.sql. Engine: MSSQL only.
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- dsm.change_requests ----------
-- Governed change record: REQUEST CHANGE → POLICY → DSM vNEXT → DIFF →
-- APPROVAL → PLAN → APPLY → VERIFY. The linked new DSM carries the manifest;
-- this row carries ticket, patch, computed diff and policy verdict.
CREATE TABLE dsm.change_requests (
    change_request_id uniqueidentifier NOT NULL CONSTRAINT PK_change_requests PRIMARY KEY DEFAULT NEWID(),
    onboarding_id    nvarchar(64)   NOT NULL,
    base_dsm_id      uniqueidentifier NOT NULL CONSTRAINT FK_change_base_dsm
                     REFERENCES dsm.desired_state_manifests (dsm_id),
    new_dsm_id       uniqueidentifier NULL CONSTRAINT FK_change_new_dsm
                     REFERENCES dsm.desired_state_manifests (dsm_id),
    ticket           nvarchar(128)  NOT NULL,
    reason           nvarchar(1024) NOT NULL CONSTRAINT DF_change_reason DEFAULT '',
    major            bit            NOT NULL CONSTRAINT DF_change_major DEFAULT 0,
    patch_json       nvarchar(max)  NOT NULL CONSTRAINT DF_change_patch DEFAULT '{}',
    diff_json        nvarchar(max)  NOT NULL CONSTRAINT DF_change_diff DEFAULT '[]',
    policy_json      nvarchar(max)  NOT NULL CONSTRAINT DF_change_policy DEFAULT '{}',
    state            nvarchar(32)   NOT NULL CONSTRAINT DF_change_state DEFAULT 'REQUESTED'
                     CONSTRAINT CK_change_state CHECK (state IN ('REQUESTED','POLICY_CHECKED','DSM_GENERATED','APPROVED','PLANNED','APPLIED','VERIFIED','CLOSED','REJECTED','BLOCKED')),
    requested_by     nvarchar(256)  NOT NULL,
    created_at       datetime2      NOT NULL CONSTRAINT DF_change_created DEFAULT SYSUTCDATETIME(),
    updated_at       datetime2      NOT NULL CONSTRAINT DF_change_updated DEFAULT SYSUTCDATETIME(),
    row_version      rowversion     NOT NULL
);
CREATE INDEX IX_change_onboarding_state ON dsm.change_requests (onboarding_id, state);
CREATE INDEX IX_change_ticket ON dsm.change_requests (ticket);
CREATE INDEX IX_change_base_dsm ON dsm.change_requests (base_dsm_id);
GO

-- ---------- dsm.rollback_plans ----------
-- Persisted reversal prescription for an applied provisioning plan (§41).
-- plan_json: { targetDsmId, targetHash, targetVersion, reverseItems[],
--              mssqlBackupRefs[], requiresApproval }.
CREATE TABLE dsm.rollback_plans (
    rollback_plan_id uniqueidentifier NOT NULL CONSTRAINT PK_rollback_plans PRIMARY KEY DEFAULT NEWID(),
    plan_id          uniqueidentifier NOT NULL CONSTRAINT FK_rollback_plan
                     REFERENCES dsm.provisioning_plans (plan_id),
    dsm_id           uniqueidentifier NOT NULL CONSTRAINT FK_rollback_dsm
                     REFERENCES dsm.desired_state_manifests (dsm_id),
    target_dsm_id    uniqueidentifier NULL CONSTRAINT FK_rollback_target_dsm
                     REFERENCES dsm.desired_state_manifests (dsm_id),
    plan_json        nvarchar(max)  NOT NULL,
    state            nvarchar(32)   NOT NULL CONSTRAINT DF_rollback_state DEFAULT 'PLANNED'
                     CONSTRAINT CK_rollback_state CHECK (state IN ('PLANNED','EXECUTING','ROLLED_BACK','FAILED')),
    requested_by     nvarchar(256)  NOT NULL,
    created_at       datetime2      NOT NULL CONSTRAINT DF_rollback_created DEFAULT SYSUTCDATETIME(),
    completed_at     datetime2      NULL,
    row_version      rowversion     NOT NULL
);
CREATE INDEX IX_rollback_plan ON dsm.rollback_plans (plan_id);
CREATE INDEX IX_rollback_dsm ON dsm.rollback_plans (dsm_id);
CREATE INDEX IX_rollback_state ON dsm.rollback_plans (state);
GO
