-- =====================================================================
-- Universal Onboarding Factory — MSSQL / Azure SQL schema
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Schemas: registry, policy, onboarding, dsm, audit.
-- Standards (per directive §3):
--   uniqueidentifier PKs, datetime2 UTC, nvarchar, rowversion optimistic
--   concurrency, unique constraints, check constraints, temporal tables
--   on material registries, append-only audit with hash chain.
-- =====================================================================
SET NOCOUNT ON;
GO

CREATE SCHEMA registry AUTHORIZATION dbo;
GO
CREATE SCHEMA policy AUTHORIZATION dbo;
GO
CREATE SCHEMA onboarding AUTHORIZATION dbo;
GO
CREATE SCHEMA dsm AUTHORIZATION dbo;
GO
CREATE SCHEMA audit AUTHORIZATION dbo;
GO

-- ---------- registry.templates ----------
CREATE TABLE registry.templates (
    template_id            uniqueidentifier NOT NULL CONSTRAINT PK_templates PRIMARY KEY DEFAULT NEWID(),
    template_key           nvarchar(128)  NOT NULL,
    name                   nvarchar(256)  NOT NULL,
    category               nvarchar(64)   NOT NULL,
    layer                  nvarchar(32)   NOT NULL CONSTRAINT DF_templates_layer DEFAULT 'entity_type'
                           CONSTRAINT CK_templates_layer CHECK (layer IN ('global_base','industry','jurisdiction','entity_type','tenant','custom')),
    parent_template_key    nvarchar(128)  NULL,
    entity_kinds_json      nvarchar(max)  NOT NULL CONSTRAINT DF_templates_kinds DEFAULT '[]',
    capabilities_json      nvarchar(max)  NOT NULL CONSTRAINT DF_templates_caps DEFAULT '[]',
    module_overrides_json  nvarchar(max)  NOT NULL CONSTRAINT DF_templates_modovr DEFAULT '{}',
    database_topology      nvarchar(64)   NOT NULL CONSTRAINT DF_templates_topo DEFAULT 'shared'
                           CONSTRAINT CK_templates_topo CHECK (database_topology IN ('shared','tenant_schema','database_per_tenant','dedicated')),
    jurisdiction_key       nvarchar(32)   NULL,
    security_tier          nvarchar(32)   NOT NULL CONSTRAINT DF_templates_tier DEFAULT 'standard',
    approval_chain_json    nvarchar(max)  NOT NULL CONSTRAINT DF_templates_chain DEFAULT '[]',
    training_json          nvarchar(max)  NOT NULL CONSTRAINT DF_templates_train DEFAULT '{}',
    definition_json        nvarchar(max)  NOT NULL CONSTRAINT DF_templates_def DEFAULT '{}',
    status                 nvarchar(32)   NOT NULL CONSTRAINT DF_templates_status DEFAULT 'DRAFT'
                           CONSTRAINT CK_templates_status CHECK (status IN ('DRAFT','VALIDATING','CERTIFIED','PUBLISHED','DEPRECATED','RETIRED')),
    is_golden              bit            NOT NULL CONSTRAINT DF_templates_golden DEFAULT 0,
    version                nvarchar(32)   NOT NULL CONSTRAINT DF_templates_ver DEFAULT '1.0.0',
    content_hash           nvarchar(64)   NOT NULL CONSTRAINT DF_templates_hash DEFAULT '',
    signature              nvarchar(512)  NOT NULL CONSTRAINT DF_templates_sig DEFAULT '',
    created_at             datetime2      NOT NULL CONSTRAINT DF_templates_created DEFAULT SYSUTCDATETIME(),
    updated_at             datetime2      NOT NULL CONSTRAINT DF_templates_updated DEFAULT SYSUTCDATETIME(),
    row_version            rowversion     NOT NULL,
    CONSTRAINT UQ_templates_key UNIQUE (template_key),
    CONSTRAINT FK_templates_parent FOREIGN KEY (parent_template_key)
        REFERENCES registry.templates (template_key)
);
CREATE INDEX IX_templates_category_status ON registry.templates (category, status);
GO

-- ---------- registry.capabilities ----------
CREATE TABLE registry.capabilities (
    capability_id          uniqueidentifier NOT NULL CONSTRAINT PK_capabilities PRIMARY KEY DEFAULT NEWID(),
    capability_key         nvarchar(128)  NOT NULL,
    name                   nvarchar(256)  NOT NULL,
    domain                 nvarchar(64)   NOT NULL CONSTRAINT DF_capabilities_dom DEFAULT '',
    description            nvarchar(1024) NOT NULL CONSTRAINT DF_capabilities_desc DEFAULT '',
    module_keys_json       nvarchar(max)  NOT NULL CONSTRAINT DF_capabilities_mods DEFAULT '[]',
    maturity               nvarchar(32)   NOT NULL CONSTRAINT DF_capabilities_mat DEFAULT 'stable',
    created_at             datetime2      NOT NULL CONSTRAINT DF_capabilities_created DEFAULT SYSUTCDATETIME(),
    row_version            rowversion     NOT NULL,
    CONSTRAINT UQ_capabilities_key UNIQUE (capability_key)
);
GO

-- ---------- registry.modules ----------
CREATE TABLE registry.modules (
    module_id                 uniqueidentifier NOT NULL CONSTRAINT PK_modules PRIMARY KEY DEFAULT NEWID(),
    module_key                nvarchar(128)  NOT NULL,
    name                      nvarchar(256)  NOT NULL,
    version                   nvarchar(32)   NOT NULL CONSTRAINT DF_modules_ver DEFAULT '1.0.0',
    category                  nvarchar(64)   NOT NULL CONSTRAINT DF_modules_cat DEFAULT '',
    owner                     nvarchar(128)  NOT NULL CONSTRAINT DF_modules_owner DEFAULT '',
    description               nvarchar(1024) NOT NULL CONSTRAINT DF_modules_desc DEFAULT '',
    requires_mssql            bit            NOT NULL CONSTRAINT DF_modules_mssql DEFAULT 0,
    dependencies_json         nvarchar(max)  NOT NULL CONSTRAINT DF_modules_deps DEFAULT '[]',
    optional_dependencies_json nvarchar(max) NOT NULL CONSTRAINT DF_modules_odeps DEFAULT '[]',
    incompatible_modules_json nvarchar(max)  NOT NULL CONSTRAINT DF_modules_incomp DEFAULT '[]',
    apis_json                 nvarchar(max)  NOT NULL CONSTRAINT DF_modules_apis DEFAULT '[]',
    events_json               nvarchar(max)  NOT NULL CONSTRAINT DF_modules_events DEFAULT '[]',
    roles_json                nvarchar(max)  NOT NULL CONSTRAINT DF_modules_roles DEFAULT '[]',
    infrastructure_json       nvarchar(max)  NOT NULL CONSTRAINT DF_modules_infra DEFAULT '[]',
    entity_kinds_json         nvarchar(max)  NOT NULL CONSTRAINT DF_modules_kinds DEFAULT '[]',
    jurisdictions_json        nvarchar(max)  NOT NULL CONSTRAINT DF_modules_juris DEFAULT '[]',
    security_level            nvarchar(32)   NOT NULL CONSTRAINT DF_modules_sec DEFAULT 'standard',
    compliance_json           nvarchar(max)  NOT NULL CONSTRAINT DF_modules_comp DEFAULT '[]',
    training_json             nvarchar(max)  NOT NULL CONSTRAINT DF_modules_train DEFAULT '[]',
    maturity                  nvarchar(32)   NOT NULL CONSTRAINT DF_modules_mat DEFAULT 'beta',
    production_status         nvarchar(32)   NOT NULL CONSTRAINT DF_modules_status DEFAULT 'enrichment_queue'
                              CONSTRAINT CK_modules_status CHECK (production_status IN ('enrichment_queue','validated','production','deprecated')),
    created_at                datetime2      NOT NULL CONSTRAINT DF_modules_created DEFAULT SYSUTCDATETIME(),
    updated_at                datetime2      NOT NULL CONSTRAINT DF_modules_updated DEFAULT SYSUTCDATETIME(),
    row_version               rowversion     NOT NULL,
    CONSTRAINT UQ_modules_key UNIQUE (module_key)
);
CREATE INDEX IX_modules_status ON registry.modules (production_status);
GO

-- ---------- registry.jurisdiction_packs ----------
CREATE TABLE registry.jurisdiction_packs (
    pack_id                   uniqueidentifier NOT NULL CONSTRAINT PK_jpacks PRIMARY KEY DEFAULT NEWID(),
    jurisdiction_key          nvarchar(32)   NOT NULL,
    name                      nvarchar(256)  NOT NULL,
    kyc_json                  nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_kyc DEFAULT '{}',
    kyb_json                  nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_kyb DEFAULT '{}',
    aml_json                  nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_aml DEFAULT '{}',
    privacy_json              nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_priv DEFAULT '{}',
    data_residency_json       nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_res DEFAULT '{}',
    retention_json            nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_ret DEFAULT '{}',
    sanctions_json            nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_san DEFAULT '{}',
    identifiers_json          nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_ids DEFAULT '{}',
    reporting_json            nvarchar(max)  NOT NULL CONSTRAINT DF_jpack_rep DEFAULT '{}',
    document_requirements_json nvarchar(max) NOT NULL CONSTRAINT DF_jpack_docs DEFAULT '[]',
    version                   nvarchar(32)   NOT NULL CONSTRAINT DF_jpack_ver DEFAULT '1.0.0',
    created_at                datetime2      NOT NULL CONSTRAINT DF_jpack_created DEFAULT SYSUTCDATETIME(),
    row_version               rowversion     NOT NULL,
    CONSTRAINT UQ_jpacks_key UNIQUE (jurisdiction_key)
);
GO

-- ---------- policy.policies ----------
CREATE TABLE policy.policies (
    policy_id      uniqueidentifier NOT NULL CONSTRAINT PK_policies PRIMARY KEY DEFAULT NEWID(),
    policy_key     nvarchar(128)  NOT NULL,
    name           nvarchar(256)  NOT NULL,
    phase          nvarchar(32)   NOT NULL CONSTRAINT DF_policies_phase DEFAULT 'dsm'
                   CONSTRAINT CK_policies_phase CHECK (phase IN ('template','dsm','plan','apply','activate','change')),
    rule_json      nvarchar(max)  NOT NULL CONSTRAINT DF_policies_rule DEFAULT '{}',
    decision       nvarchar(32)   NOT NULL CONSTRAINT DF_policies_dec DEFAULT 'DENY'
                   CONSTRAINT CK_policies_dec CHECK (decision IN ('ALLOW','DENY','REQUIRE_APPROVAL','REQUIRE_REMEDIATION')),
    reason         nvarchar(1024) NOT NULL CONSTRAINT DF_policies_reason DEFAULT '',
    severity       nvarchar(16)   NOT NULL CONSTRAINT DF_policies_sev DEFAULT 'high',
    enabled        bit            NOT NULL CONSTRAINT DF_policies_enabled DEFAULT 1,
    version        nvarchar(32)   NOT NULL CONSTRAINT DF_policies_ver DEFAULT '1.0.0',
    created_at     datetime2      NOT NULL CONSTRAINT DF_policies_created DEFAULT SYSUTCDATETIME(),
    row_version    rowversion     NOT NULL,
    CONSTRAINT UQ_policies_key_version UNIQUE (policy_key, version)
);
CREATE INDEX IX_policies_phase ON policy.policies (phase, enabled);
GO

-- ---------- onboarding.applications (temporal) ----------
CREATE TABLE onboarding.applications (
    application_id       uniqueidentifier NOT NULL CONSTRAINT PK_applications PRIMARY KEY DEFAULT NEWID(),
    onboarding_id        nvarchar(64)   NOT NULL,
    candidate_tenant_id  nvarchar(64)   NOT NULL CONSTRAINT DF_app_tenant DEFAULT '',
    kore_id              nvarchar(64)   NOT NULL CONSTRAINT DF_app_koreid DEFAULT '',
    workflow_id          nvarchar(64)   NOT NULL,
    correlation_id       nvarchar(64)   NOT NULL,
    kind                 nvarchar(32)   NOT NULL
                         CONSTRAINT CK_app_kind CHECK (kind IN ('USER','TENANT','KINGDOM','COUNTRY','BANK','VENDOR','ENTITY','BENEFICIARY','REGULATOR','KORENATION_ENTITY')),
    subtype              nvarchar(64)   NOT NULL CONSTRAINT DF_app_subtype DEFAULT '',
    entity_name          nvarchar(256)  NOT NULL,
    jurisdiction         nvarchar(32)   NOT NULL CONSTRAINT DF_app_juris DEFAULT '',
    parent_onboarding_id nvarchar(64)   NULL,
    entry_channel        nvarchar(64)   NOT NULL CONSTRAINT DF_app_channel DEFAULT 'admin',
    state                nvarchar(32)   NOT NULL CONSTRAINT DF_app_state DEFAULT 'DISCOVER',
    selected_template_key nvarchar(128) NULL,
    payload_json         nvarchar(max)  NOT NULL CONSTRAINT DF_app_payload DEFAULT '{}',
    capabilities_json    nvarchar(max)  NOT NULL CONSTRAINT DF_app_caps DEFAULT '[]',
    modules_json         nvarchar(max)  NOT NULL CONSTRAINT DF_app_mods DEFAULT '[]',
    blueprint_json       nvarchar(max)  NULL,
    current_dsm_id       uniqueidentifier NULL,
    idempotency_key      nvarchar(128)  NULL,
    risk_tier            nvarchar(16)   NOT NULL CONSTRAINT DF_app_risk DEFAULT 'LOW'
                         CONSTRAINT CK_app_risk CHECK (risk_tier IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    owner                nvarchar(256)  NOT NULL CONSTRAINT DF_app_owner DEFAULT '',
    created_by           nvarchar(256)  NOT NULL CONSTRAINT DF_app_creator DEFAULT '',
    created_at           datetime2      NOT NULL CONSTRAINT DF_app_created DEFAULT SYSUTCDATETIME(),
    updated_at           datetime2      NOT NULL CONSTRAINT DF_app_updated DEFAULT SYSUTCDATETIME(),
    submitted_at         datetime2      NULL,
    activated_at         datetime2      NULL,
    valid_from           datetime2 GENERATED ALWAYS AS ROW START NOT NULL,
    valid_to             datetime2 GENERATED ALWAYS AS ROW END   NOT NULL,
    row_version          rowversion     NOT NULL,
    CONSTRAINT UQ_applications_onboarding_id UNIQUE (onboarding_id),
    PERIOD FOR SYSTEM_TIME (valid_from, valid_to)
) WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = onboarding.applications_history));
CREATE UNIQUE INDEX UX_applications_idempotency ON onboarding.applications (idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE INDEX IX_applications_correlation ON onboarding.applications (correlation_id);
CREATE INDEX IX_applications_kind_state ON onboarding.applications (kind, state);
CREATE INDEX IX_applications_tenant ON onboarding.applications (candidate_tenant_id);
GO

-- ---------- onboarding.state_events (append-only) ----------
CREATE TABLE onboarding.state_events (
    id               bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_state_events PRIMARY KEY,
    onboarding_id    nvarchar(64)   NOT NULL,
    from_state       nvarchar(32)   NOT NULL,
    to_state         nvarchar(32)   NOT NULL,
    reason           nvarchar(1024) NOT NULL CONSTRAINT DF_se_reason DEFAULT '',
    actor            nvarchar(256)  NOT NULL,
    correlation_id   nvarchar(64)   NOT NULL CONSTRAINT DF_se_corr DEFAULT '',
    metadata_json    nvarchar(max)  NOT NULL CONSTRAINT DF_se_meta DEFAULT '{}',
    transitioned_at  datetime2      NOT NULL CONSTRAINT DF_se_at DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_state_events_onboarding ON onboarding.state_events (onboarding_id, transitioned_at);
CREATE INDEX IX_state_events_correlation ON onboarding.state_events (correlation_id);
GO

-- ---------- onboarding.approvals ----------
CREATE TABLE onboarding.approvals (
    approval_id      uniqueidentifier NOT NULL CONSTRAINT PK_approvals PRIMARY KEY DEFAULT NEWID(),
    onboarding_id    nvarchar(64)   NOT NULL,
    subject          nvarchar(32)   NOT NULL,
    subject_ref      nvarchar(64)   NOT NULL CONSTRAINT DF_appr_ref DEFAULT '',
    stage            nvarchar(64)   NOT NULL,
    stage_order      int            NOT NULL CONSTRAINT DF_appr_order DEFAULT 0,
    mode             nvarchar(16)   NOT NULL CONSTRAINT DF_appr_mode DEFAULT 'serial'
                     CONSTRAINT CK_appr_mode CHECK (mode IN ('serial','parallel','threshold','quorum')),
    approver         nvarchar(256)  NOT NULL CONSTRAINT DF_appr_approver DEFAULT '',
    decision         nvarchar(16)   NOT NULL CONSTRAINT DF_appr_dec DEFAULT 'PENDING'
                     CONSTRAINT CK_appr_dec CHECK (decision IN ('PENDING','APPROVED','REJECTED','DELEGATED','EXPIRED')),
    reason           nvarchar(1024) NOT NULL CONSTRAINT DF_appr_reason DEFAULT '',
    signature        nvarchar(512)  NOT NULL CONSTRAINT DF_appr_sig DEFAULT '',
    decided_at       datetime2      NULL,
    created_at       datetime2      NOT NULL CONSTRAINT DF_appr_created DEFAULT SYSUTCDATETIME(),
    row_version      rowversion     NOT NULL
);
CREATE INDEX IX_approvals_case ON onboarding.approvals (onboarding_id, subject, stage);
GO

-- ---------- dsm.desired_state_manifests (temporal) ----------
CREATE TABLE dsm.desired_state_manifests (
    dsm_id           uniqueidentifier NOT NULL CONSTRAINT PK_dsm PRIMARY KEY DEFAULT NEWID(),
    manifest_id      nvarchar(64)   NOT NULL,
    onboarding_id    nvarchar(64)   NOT NULL,
    tenant_id        nvarchar(64)   NOT NULL CONSTRAINT DF_dsm_tenant DEFAULT '',
    kore_id          nvarchar(64)   NOT NULL CONSTRAINT DF_dsm_koreid DEFAULT '',
    correlation_id   nvarchar(64)   NOT NULL CONSTRAINT DF_dsm_corr DEFAULT '',
    template_key     nvarchar(128)  NOT NULL CONSTRAINT DF_dsm_tmpl DEFAULT '',
    template_version nvarchar(32)   NOT NULL CONSTRAINT DF_dsm_tver DEFAULT '',
    environment      nvarchar(32)   NOT NULL CONSTRAINT DF_dsm_env DEFAULT 'production',
    jurisdiction     nvarchar(32)   NOT NULL CONSTRAINT DF_dsm_juris DEFAULT '',
    version          nvarchar(16)   NOT NULL,
    sequence         int            NOT NULL,
    state            nvarchar(32)   NOT NULL CONSTRAINT DF_dsm_state DEFAULT 'GENERATED'
                     CONSTRAINT CK_dsm_state CHECK (state IN ('DRAFT','GENERATED','VALIDATED','PENDING_APPROVAL','APPROVED','PLANNED','APPLYING','APPLIED','VERIFIED','ACTIVE','SUPERSEDED','FAILED','ROLLBACK_REQUIRED','ROLLED_BACK','ARCHIVED')),
    manifest_json    nvarchar(max)  NOT NULL,
    hash             nvarchar(64)   NOT NULL,
    previous_hash    nvarchar(64)   NOT NULL CONSTRAINT DF_dsm_prevhash DEFAULT '',
    supersedes_dsm_id uniqueidentifier NULL,
    requested_by     nvarchar(256)  NOT NULL CONSTRAINT DF_dsm_req DEFAULT '',
    approved_by      nvarchar(256)  NOT NULL CONSTRAINT DF_dsm_appr DEFAULT '',
    change_ticket    nvarchar(128)  NOT NULL CONSTRAINT DF_dsm_ticket DEFAULT '',
    change_reason    nvarchar(1024) NOT NULL CONSTRAINT DF_dsm_reason DEFAULT '',
    signature        nvarchar(512)  NOT NULL CONSTRAINT DF_dsm_sig DEFAULT '',
    created_at       datetime2      NOT NULL CONSTRAINT DF_dsm_created DEFAULT SYSUTCDATETIME(),
    approved_at      datetime2      NULL,
    valid_from       datetime2 GENERATED ALWAYS AS ROW START NOT NULL,
    valid_to         datetime2 GENERATED ALWAYS AS ROW END   NOT NULL,
    row_version      rowversion     NOT NULL,
    CONSTRAINT UQ_dsm_manifest_id UNIQUE (manifest_id),
    CONSTRAINT UQ_dsm_onboarding_seq UNIQUE (onboarding_id, sequence),
    CONSTRAINT CK_dsm_engine CHECK (JSON_VALUE(manifest_json, '$.databases.engine') IN ('MSSQL','mssql')),
    PERIOD FOR SYSTEM_TIME (valid_from, valid_to)
) WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = dsm.desired_state_manifests_history));
CREATE INDEX IX_dsm_tenant_state ON dsm.desired_state_manifests (tenant_id, state);
GO

-- ---------- dsm.dsm_approvals ----------
CREATE TABLE dsm.dsm_approvals (
    id           bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_dsm_approvals PRIMARY KEY,
    dsm_id       uniqueidentifier NOT NULL CONSTRAINT FK_dsm_approvals_dsm
                 REFERENCES dsm.desired_state_manifests (dsm_id),
    stage        nvarchar(64)   NOT NULL,
    stage_order  int            NOT NULL CONSTRAINT DF_da_order DEFAULT 0,
    approver     nvarchar(256)  NOT NULL CONSTRAINT DF_da_approver DEFAULT '',
    decision     nvarchar(16)   NOT NULL CONSTRAINT DF_da_dec DEFAULT 'PENDING'
                 CONSTRAINT CK_da_dec CHECK (decision IN ('PENDING','APPROVED','REJECTED')),
    reason       nvarchar(1024) NOT NULL CONSTRAINT DF_da_reason DEFAULT '',
    signature    nvarchar(512)  NOT NULL CONSTRAINT DF_da_sig DEFAULT '',
    decided_at   datetime2      NULL,
    created_at   datetime2      NOT NULL CONSTRAINT DF_da_created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_dsm_approvals_dsm ON dsm.dsm_approvals (dsm_id, stage);
GO

-- ---------- dsm.provisioning_plans ----------
CREATE TABLE dsm.provisioning_plans (
    plan_id        uniqueidentifier NOT NULL CONSTRAINT PK_plans PRIMARY KEY DEFAULT NEWID(),
    dsm_id         uniqueidentifier NOT NULL CONSTRAINT FK_plans_dsm
                   REFERENCES dsm.desired_state_manifests (dsm_id),
    onboarding_id  nvarchar(64)   NOT NULL,
    plan_json      nvarchar(max)  NOT NULL,
    hash           nvarchar(64)   NOT NULL CONSTRAINT DF_plan_hash DEFAULT '',
    preflight_json nvarchar(max)  NULL,
    state          nvarchar(32)   NOT NULL CONSTRAINT DF_plan_state DEFAULT 'PLANNED'
                   CONSTRAINT CK_plan_state CHECK (state IN ('PLANNED','APPROVED','APPLYING','APPLIED','FAILED','ROLLED_BACK')),
    cost_class     nvarchar(16)   NOT NULL CONSTRAINT DF_plan_cost DEFAULT 'S',
    capacity_class nvarchar(16)   NOT NULL CONSTRAINT DF_plan_cap DEFAULT 'S',
    created_at     datetime2      NOT NULL CONSTRAINT DF_plan_created DEFAULT SYSUTCDATETIME(),
    applied_at     datetime2      NULL,
    row_version    rowversion     NOT NULL
);
CREATE INDEX IX_plans_dsm ON dsm.provisioning_plans (dsm_id);
CREATE INDEX IX_plans_onboarding ON dsm.provisioning_plans (onboarding_id, state);
GO

-- ---------- dsm.observed_state_manifests ----------
CREATE TABLE dsm.observed_state_manifests (
    osm_id                 uniqueidentifier NOT NULL CONSTRAINT PK_osm PRIMARY KEY DEFAULT NEWID(),
    onboarding_id          nvarchar(64)   NOT NULL,
    tenant_id              nvarchar(64)   NOT NULL CONSTRAINT DF_osm_tenant DEFAULT '',
    observed_against_dsm_id uniqueidentifier NULL,
    manifest_json          nvarchar(max)  NOT NULL,
    hash                   nvarchar(64)   NOT NULL,
    source                 nvarchar(32)   NOT NULL CONSTRAINT DF_osm_source DEFAULT 'discovery'
                           CONSTRAINT CK_osm_source CHECK (source IN ('control_plane','discovery','manual')),
    environment            nvarchar(32)   NOT NULL CONSTRAINT DF_osm_env DEFAULT 'production',
    observed_at            datetime2      NOT NULL CONSTRAINT DF_osm_at DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_osm_onboarding ON dsm.observed_state_manifests (onboarding_id, observed_at DESC);
CREATE INDEX IX_osm_tenant ON dsm.observed_state_manifests (tenant_id);
GO

-- ---------- dsm.drift_reports ----------
CREATE TABLE dsm.drift_reports (
    report_id      uniqueidentifier NOT NULL CONSTRAINT PK_drift PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    dsm_id         uniqueidentifier NOT NULL CONSTRAINT FK_drift_dsm
                   REFERENCES dsm.desired_state_manifests (dsm_id),
    osm_id         uniqueidentifier NOT NULL CONSTRAINT FK_drift_osm
                   REFERENCES dsm.observed_state_manifests (osm_id),
    state          nvarchar(32)   NOT NULL CONSTRAINT DF_drift_state DEFAULT 'IN_SYNC'
                   CONSTRAINT CK_drift_state CHECK (state IN ('IN_SYNC','DRIFT_DETECTED','REQUIRES_APPROVAL','RECONCILING','FAILED')),
    findings_json  nvarchar(max)  NOT NULL CONSTRAINT DF_drift_findings DEFAULT '[]',
    finding_count  int            NOT NULL CONSTRAINT DF_drift_count DEFAULT 0,
    critical_count int            NOT NULL CONSTRAINT DF_drift_crit DEFAULT 0,
    resolved_at    datetime2      NULL,
    created_at     datetime2      NOT NULL CONSTRAINT DF_drift_created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_drift_onboarding ON dsm.drift_reports (onboarding_id, created_at DESC);
CREATE INDEX IX_drift_state ON dsm.drift_reports (state);
GO

-- ---------- audit.audit_events (append-only, hash-chained) ----------
CREATE TABLE audit.audit_events (
    id                  bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_audit PRIMARY KEY,
    occurred_at         datetime2      NOT NULL CONSTRAINT DF_audit_at DEFAULT SYSUTCDATETIME(),
    actor               nvarchar(256)  NOT NULL,
    actor_role          nvarchar(64)   NOT NULL CONSTRAINT DF_audit_role DEFAULT '',
    onboarding_id       nvarchar(64)   NOT NULL CONSTRAINT DF_audit_ob DEFAULT '',
    tenant_id           nvarchar(64)   NOT NULL CONSTRAINT DF_audit_tenant DEFAULT '',
    entity_ref          nvarchar(128)  NOT NULL CONSTRAINT DF_audit_ref DEFAULT '',
    action              nvarchar(128)  NOT NULL,
    previous_state      nvarchar(64)   NOT NULL CONSTRAINT DF_audit_prev DEFAULT '',
    new_state           nvarchar(64)   NOT NULL CONSTRAINT DF_audit_new DEFAULT '',
    source              nvarchar(64)   NOT NULL CONSTRAINT DF_audit_src DEFAULT 'api',
    correlation_id      nvarchar(64)   NOT NULL,
    dsm_id              uniqueidentifier NULL,
    dsm_version         nvarchar(16)   NOT NULL CONSTRAINT DF_audit_dver DEFAULT '',
    dsm_hash            nvarchar(64)   NOT NULL CONSTRAINT DF_audit_dhash DEFAULT '',
    osm_id              uniqueidentifier NULL,
    approvals_json      nvarchar(max)  NOT NULL CONSTRAINT DF_audit_appr DEFAULT '[]',
    evidence_refs_json  nvarchar(max)  NOT NULL CONSTRAINT DF_audit_evid DEFAULT '[]',
    detail_json         nvarchar(max)  NOT NULL CONSTRAINT DF_audit_detail DEFAULT '{}',
    event_hash          nvarchar(64)   NOT NULL,
    previous_event_hash nvarchar(64)   NOT NULL CONSTRAINT DF_audit_prevhash DEFAULT ''
);
CREATE INDEX IX_audit_onboarding ON audit.audit_events (onboarding_id, occurred_at);
CREATE INDEX IX_audit_correlation ON audit.audit_events (correlation_id);
CREATE INDEX IX_audit_action ON audit.audit_events (action);
GO
