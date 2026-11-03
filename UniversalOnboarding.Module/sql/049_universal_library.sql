-- ==========================================================================
-- 049_universal_library.sql — KoreNet Universal Library (§3, §47–§51)
-- library.objects:           canonical KORE:// object identities — every
--                            business capability (product, module, feature,
--                            add-on, template, role, course, certification …)
-- library.relationships:     typed capability-graph edges (§51)
-- library.tenant_capabilities: per-tenant truth states — SELECTED → CONFIGURED
--                            → DEPLOYING → DEPLOYED → CONNECTED → ACTIVE
--                            (+ DEGRADED / BLOCKED / RETIRED). DEPLOYED+
--                            states must carry evidence — never asserted (§49).
-- ==========================================================================

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'library')
    EXEC ('CREATE SCHEMA library');
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'library' AND t.name = 'objects')
BEGIN
    CREATE TABLE library.objects (
        library_object_id       uniqueidentifier NOT NULL
            CONSTRAINT PK_library_objects PRIMARY KEY DEFAULT NEWID(),
        canonical_id            nvarchar(256)    NOT NULL,
        object_type             nvarchar(32)     NOT NULL
            CONSTRAINT CK_library_objects_type CHECK (object_type IN (
                'PRODUCT','MODULE','FEATURE','ADDON','PARTY_TYPE','TEMPLATE',
                'ROLE','COURSE','SPECIALTY','CERTIFICATION','EXAM','CONNECTOR',
                'WORKFLOW','RUNBOOK','PLAYBOOK','POLICY','CONTROL','DASHBOARD',
                'DATA_OBJECT','SUPPORT_DOC','COUNTRY_PACK','REGULATORY_PACK',
                'QUESTION','TECHNICAL_COMPONENT')),
        name                    nvarchar(256)    NOT NULL,
        code                    nvarchar(128)    NOT NULL,
        description             nvarchar(2048)   NOT NULL
            CONSTRAINT DF_library_objects_desc DEFAULT '',
        category                nvarchar(64)     NOT NULL
            CONSTRAINT DF_library_objects_cat DEFAULT '',
        subcategory             nvarchar(64)     NOT NULL
            CONSTRAINT DF_library_objects_subcat DEFAULT '',
        version                 nvarchar(32)     NOT NULL
            CONSTRAINT DF_library_objects_ver DEFAULT '1.0.0',
        lifecycle_status        nvarchar(16)     NOT NULL
            CONSTRAINT CK_library_objects_lifecycle
            CHECK (lifecycle_status IN ('DRAFT','ACTIVE','DEPRECATED','RETIRED')),
        availability_status     nvarchar(24)     NOT NULL
            CONSTRAINT CK_library_objects_avail
            CHECK (availability_status IN ('AVAILABLE','PREVIEW','IN_DEVELOPMENT','RETIRED')),
        owner                   nvarchar(128)    NOT NULL
            CONSTRAINT DF_library_objects_owner DEFAULT 'korenet-platform',
        parent_canonical_id     nvarchar(256)    NULL,
        detail_json             nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_detail DEFAULT '{}',
        dependencies_json       nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_deps DEFAULT '[]',
        recommended_dependencies_json nvarchar(max) NOT NULL
            CONSTRAINT DF_library_objects_recdeps DEFAULT '[]',
        conflicts_json          nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_conf DEFAULT '[]',
        mappings_json           nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_maps DEFAULT '{}',
        technical_mappings_json nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_tech DEFAULT '{}',
        tags_json               nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_tags DEFAULT '[]',
        industries_json         nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_ind DEFAULT '[]',
        party_types_json        nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_pt DEFAULT '[]',
        jurisdictions_json      nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_objects_jur DEFAULT '[]',
        omega_full_state        nvarchar(16)     NOT NULL
            CONSTRAINT DF_library_objects_omegafull DEFAULT 'REGISTERED',
        omega_final_class       nvarchar(32)     NOT NULL
            CONSTRAINT CK_library_objects_omegafinal CHECK (omega_final_class IN (
                'RUNTIME_ORCHESTRATED','EVENT_DRIVEN','HUMAN_WORKFLOW',
                'REFERENCE_ONLY','ANALYTICS','POLICY','CONFIGURATION',
                'EXTERNAL_INTEGRATION')),
        audit_state             nvarchar(16)     NOT NULL
            CONSTRAINT DF_library_objects_audit DEFAULT 'CATALOGUED',
        created_at              datetime2        NOT NULL
            CONSTRAINT DF_library_objects_created DEFAULT SYSUTCDATETIME(),
        updated_at              datetime2        NOT NULL
            CONSTRAINT DF_library_objects_updated DEFAULT SYSUTCDATETIME(),
        verified_at             datetime2        NULL,
        row_version             rowversion       NOT NULL,
        CONSTRAINT UQ_library_objects_canonical UNIQUE (canonical_id)
    );

    CREATE INDEX IX_library_objects_type_cat   ON library.objects (object_type, category);
    CREATE INDEX IX_library_objects_parent     ON library.objects (parent_canonical_id);
    CREATE INDEX IX_library_objects_status     ON library.objects (lifecycle_status, availability_status);
    CREATE INDEX IX_library_objects_name       ON library.objects (name);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'library' AND t.name = 'relationships')
BEGIN
    CREATE TABLE library.relationships (
        relationship_id     uniqueidentifier NOT NULL
            CONSTRAINT PK_library_relationships PRIMARY KEY DEFAULT NEWID(),
        from_canonical_id   nvarchar(256)    NOT NULL,
        to_canonical_id     nvarchar(256)    NOT NULL,
        relationship_type   nvarchar(32)     NOT NULL
            CONSTRAINT CK_library_rel_type CHECK (relationship_type IN (
                'DEPENDS_ON','RECOMMENDS','CONFLICTS_WITH','MAPS_TO','REQUIRES',
                'GOVERNS','TRAINS','CERTIFIES','INTEGRATES','OVERLAYS',
                'EXTENDS','ASSIGNS','SUPPORTS')),
        metadata_json       nvarchar(max)    NOT NULL
            CONSTRAINT DF_library_rel_meta DEFAULT '{}',
        created_at          datetime2        NOT NULL
            CONSTRAINT DF_library_rel_created DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_library_rel_edge UNIQUE (from_canonical_id, to_canonical_id, relationship_type)
    );

    CREATE INDEX IX_library_rel_to   ON library.relationships (to_canonical_id, relationship_type);
    CREATE INDEX IX_library_rel_type ON library.relationships (relationship_type);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'library' AND t.name = 'tenant_capabilities')
BEGIN
    CREATE TABLE library.tenant_capabilities (
        tenant_capability_id uniqueidentifier NOT NULL
            CONSTRAINT PK_tenant_capabilities PRIMARY KEY DEFAULT NEWID(),
        onboarding_id       nvarchar(64)     NOT NULL,
        tenant_id           nvarchar(64)     NOT NULL
            CONSTRAINT DF_tcap_tenant DEFAULT '',
        canonical_id        nvarchar(256)    NOT NULL,
        state               nvarchar(16)     NOT NULL
            CONSTRAINT CK_tcap_state CHECK (state IN (
                'SELECTED','CONFIGURED','DEPLOYING','DEPLOYED','CONNECTED',
                'ACTIVE','DEGRADED','BLOCKED','RETIRED')),
        evidence_json       nvarchar(max)    NOT NULL
            CONSTRAINT DF_tcap_evidence DEFAULT '{}',
        selected_by         nvarchar(256)    NOT NULL
            CONSTRAINT DF_tcap_selected_by DEFAULT '',
        selected_at         datetime2        NOT NULL
            CONSTRAINT DF_tcap_selected DEFAULT SYSUTCDATETIME(),
        state_changed_at    datetime2        NOT NULL
            CONSTRAINT DF_tcap_changed DEFAULT SYSUTCDATETIME(),
        verified_at         datetime2        NULL,
        row_version         rowversion       NOT NULL,
        CONSTRAINT UQ_tcap_onboarding_object UNIQUE (onboarding_id, canonical_id)
    );

    CREATE INDEX IX_tcap_tenant_state ON library.tenant_capabilities (tenant_id, state);
    CREATE INDEX IX_tcap_canonical    ON library.tenant_capabilities (canonical_id);
END
GO
