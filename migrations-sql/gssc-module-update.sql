CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'gssc') THEN
            CREATE SCHEMA gssc;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicDecisions" (
        "Id" uuid NOT NULL,
        "DecisionId" text NOT NULL,
        "DecisionType" text NOT NULL,
        "ControlLoop" text NOT NULL,
        "TriggerSignalIds" text NOT NULL,
        "Condition" text NOT NULL,
        "RecommendedActions" text NOT NULL,
        "Reasoning" text NOT NULL,
        "CurrentMode" text NOT NULL,
        "SriAtDecision" double precision NOT NULL,
        "PolicyApproved" boolean NOT NULL,
        "SovereignValidated" boolean NOT NULL,
        "RollbackFeasible" boolean NOT NULL,
        "Status" text NOT NULL,
        "Signature" text NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "IsSimulation" boolean NOT NULL,
        "ExecutedAt" timestamp with time zone,
        CONSTRAINT "PK_SystemicDecisions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicDirectives" (
        "Id" uuid NOT NULL,
        "DirectiveId" text NOT NULL,
        "DecisionId" text NOT NULL,
        "TargetSubsystem" text NOT NULL,
        "DirectiveType" text NOT NULL,
        "PayloadJson" text NOT NULL,
        "IdempotencyKey" text NOT NULL,
        "Status" text NOT NULL,
        "ResponseJson" text NOT NULL,
        "IsReversible" boolean NOT NULL,
        "RollbackPayloadJson" text NOT NULL,
        "Signature" text NOT NULL,
        "IssuedAt" timestamp with time zone NOT NULL,
        "AcknowledgedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "IsSimulation" boolean NOT NULL,
        "RolledBackAt" timestamp with time zone,
        CONSTRAINT "PK_SystemicDirectives" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicEvidencePackets" (
        "Id" uuid NOT NULL,
        "PacketId" text NOT NULL,
        "PacketType" text NOT NULL,
        "TriggerEvent" text NOT NULL,
        "ContentJson" text NOT NULL,
        "ContentHash" text NOT NULL,
        "Signature" text NOT NULL,
        "RelatedSignalIds" text NOT NULL,
        "RelatedDecisionIds" text NOT NULL,
        "RelatedDirectiveIds" text NOT NULL,
        "RelatedIncidentIds" text NOT NULL,
        "ModeAtGeneration" text NOT NULL,
        "SriAtGeneration" double precision NOT NULL,
        "GeneratedAt" timestamp with time zone NOT NULL,
        "IsSimulation" boolean NOT NULL,
        "RetainUntil" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_SystemicEvidencePackets" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicIncidents" (
        "Id" uuid NOT NULL,
        "IncidentId" text NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "Severity" text NOT NULL,
        "ControlLoop" text NOT NULL,
        "RelatedDecisionIds" text NOT NULL,
        "RelatedDirectiveIds" text NOT NULL,
        "AffectedEntities" text NOT NULL,
        "Status" text NOT NULL,
        "ResolutionNotes" text NOT NULL,
        "EvidencePacketId" text NOT NULL,
        "OpenedAt" timestamp with time zone NOT NULL,
        "IsSimulation" boolean NOT NULL,
        "ResolvedAt" timestamp with time zone,
        CONSTRAINT "PK_SystemicIncidents" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicIndices" (
        "Id" uuid NOT NULL,
        "IndexId" text NOT NULL,
        "OverallScore" double precision NOT NULL,
        "AssetRiskScore" double precision NOT NULL,
        "LiquidityHealthScore" double precision NOT NULL,
        "RailReliabilityScore" double precision NOT NULL,
        "DependencyFragilityScore" double precision NOT NULL,
        "IdentityAnomalyScore" double precision NOT NULL,
        "SovereignConstraintScore" double precision NOT NULL,
        "RiskTier" text NOT NULL,
        "ComponentsJson" text NOT NULL,
        "Signature" text NOT NULL,
        "IsSimulation" boolean NOT NULL,
        "ComputedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_SystemicIndices" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicModes" (
        "Id" uuid NOT NULL,
        "ModeId" text NOT NULL,
        "Mode" text NOT NULL,
        "PreviousMode" text NOT NULL,
        "TriggerReason" text NOT NULL,
        "SriAtTransition" double precision NOT NULL,
        "AuthorizedBy" text NOT NULL,
        "Signature" text NOT NULL,
        "EvidencePacketId" text NOT NULL,
        "NotificationsJson" text NOT NULL,
        "IsSimulation" boolean NOT NULL,
        "TransitionedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_SystemicModes" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE TABLE gssc."SystemicSignals" (
        "Id" uuid NOT NULL,
        "SignalId" text NOT NULL,
        "Source" text NOT NULL,
        "SignalType" text NOT NULL,
        "Category" text NOT NULL,
        "Value" double precision NOT NULL,
        "Unit" text NOT NULL,
        "Severity" text NOT NULL,
        "AssetId" text NOT NULL,
        "EntityId" text NOT NULL,
        "RailId" text NOT NULL,
        "Jurisdiction" text NOT NULL,
        "PayloadJson" text NOT NULL,
        "PayloadHash" text NOT NULL,
        "Signature" text NOT NULL,
        "Timestamp" timestamp with time zone NOT NULL,
        "IngestedAt" timestamp with time zone NOT NULL,
        "Deduplicated" boolean NOT NULL,
        "IsSimulation" boolean NOT NULL,
        CONSTRAINT "PK_SystemicSignals" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_decision_simulation" ON gssc."SystemicDecisions" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicDecisions_ControlLoop" ON gssc."SystemicDecisions" ("ControlLoop");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicDecisions_DecisionId" ON gssc."SystemicDecisions" ("DecisionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicDecisions_Status" ON gssc."SystemicDecisions" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_directive_simulation" ON gssc."SystemicDirectives" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicDirectives_DirectiveId" ON gssc."SystemicDirectives" ("DirectiveId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicDirectives_IdempotencyKey" ON gssc."SystemicDirectives" ("IdempotencyKey");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicDirectives_Status" ON gssc."SystemicDirectives" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicDirectives_TargetSubsystem" ON gssc."SystemicDirectives" ("TargetSubsystem");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_evidence_simulation" ON gssc."SystemicEvidencePackets" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicEvidencePackets_GeneratedAt" ON gssc."SystemicEvidencePackets" ("GeneratedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicEvidencePackets_PacketId" ON gssc."SystemicEvidencePackets" ("PacketId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicEvidencePackets_PacketType" ON gssc."SystemicEvidencePackets" ("PacketType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_incident_simulation" ON gssc."SystemicIncidents" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicIncidents_IncidentId" ON gssc."SystemicIncidents" ("IncidentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicIncidents_Severity" ON gssc."SystemicIncidents" ("Severity");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicIncidents_Status" ON gssc."SystemicIncidents" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_index_simulation" ON gssc."SystemicIndices" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicIndices_ComputedAt" ON gssc."SystemicIndices" ("ComputedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicIndices_IndexId" ON gssc."SystemicIndices" ("IndexId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_mode_simulation" ON gssc."SystemicModes" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicModes_ModeId" ON gssc."SystemicModes" ("ModeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicModes_TransitionedAt" ON gssc."SystemicModes" ("TransitionedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_signal_dedup" ON gssc."SystemicSignals" ("Source", "SignalType", "PayloadHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_signal_simulation" ON gssc."SystemicSignals" ("IsSimulation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicSignals_Category" ON gssc."SystemicSignals" ("Category");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_SystemicSignals_SignalId" ON gssc."SystemicSignals" ("SignalId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    CREATE INDEX "IX_SystemicSignals_Timestamp" ON gssc."SystemicSignals" ("Timestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214706_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214706_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034420_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034420_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

