CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE TABLE "SentinelCases" (
        "Id" uuid NOT NULL,
        "KoreId" character varying(100) NOT NULL,
        "CorrelationId" character varying(100) NOT NULL,
        "Uetr" character varying(36),
        "Bank" character varying(200) NOT NULL,
        "SwiftBic" character varying(11),
        "Channel" character varying(50) NOT NULL,
        "Amount" numeric(18,4) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "ValueDate" date NOT NULL,
        "PostedAtUtc" timestamp with time zone NOT NULL,
        "LedgerHashSha256" character varying(64) NOT NULL,
        "PostingReference" character varying(100),
        "AckStatus" text NOT NULL,
        "AckTypesSeenJson" nvarchar(max) NOT NULL,
        "CurrentTier" integer NOT NULL,
        "CurrentState" text NOT NULL,
        "RiskFlagsJson" nvarchar(max) NOT NULL,
        "LastResponseClassification" text,
        "Materiality" text NOT NULL,
        "TierEnteredAtUtc" timestamp with time zone NOT NULL,
        "SlaDeadlineAtUtc" timestamp with time zone NOT NULL,
        "SlaProfile" character varying(100),
        "NextAction" character varying(200) NOT NULL,
        "Owner" character varying(200),
        "EvidencePackUrisJson" nvarchar(max) NOT NULL,
        "AuditHashManifestUri" character varying(500),
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "UpdatedAtUtc" timestamp with time zone NOT NULL,
        "ClosedAtUtc" timestamp with time zone,
        "ClosureReason" character varying(500),
        "IsTerminal" boolean NOT NULL,
        "LastEvidenceJson" nvarchar(max),
        CONSTRAINT "PK_SentinelCases" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE TABLE "SentinelEscalationEvents" (
        "Id" uuid NOT NULL,
        "EventId" character varying(100) NOT NULL,
        "CaseId" uuid NOT NULL,
        "KoreId" character varying(100) NOT NULL,
        "CorrelationId" character varying(100) NOT NULL,
        "RequestId" character varying(100) NOT NULL,
        "TimestampUtc" timestamp with time zone NOT NULL,
        "Tier" integer,
        "PreviousState" text,
        "NewState" text,
        "Action" character varying(100) NOT NULL,
        "Outcome" character varying(100) NOT NULL,
        "Reason" character varying(500),
        "ActorType" text NOT NULL,
        "ActorEmail" character varying(200),
        "HumanGateRequired" boolean NOT NULL,
        "HumanGateAcknowledged" boolean NOT NULL,
        "HumanGateAcknowledger" character varying(200),
        "ArtifactUri" character varying(500),
        "ArtifactHash" character varying(64),
        "HashManifestUri" character varying(500),
        "EvidenceJson" nvarchar(max),
        "RequestPayloadJson" nvarchar(max),
        "Severity" character varying(20),
        "IsDryRun" boolean NOT NULL,
        CONSTRAINT "PK_SentinelEscalationEvents" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_SentinelEscalationEvents_SentinelCases_CaseId" FOREIGN KEY ("CaseId") REFERENCES "SentinelCases" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE TABLE "SentinelTimers" (
        "Id" uuid NOT NULL,
        "CaseId" uuid NOT NULL,
        "KoreId" character varying(100) NOT NULL,
        "TimerType" character varying(50) NOT NULL,
        "Tier" integer NOT NULL,
        "DueAtUtc" timestamp with time zone NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "IsProcessed" boolean NOT NULL,
        "ProcessedAtUtc" timestamp with time zone,
        "IsCancelled" boolean NOT NULL,
        "CancelledAtUtc" timestamp with time zone,
        "CancellationReason" character varying(500),
        CONSTRAINT "PK_SentinelTimers" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_SentinelTimers_SentinelCases_CaseId" FOREIGN KEY ("CaseId") REFERENCES "SentinelCases" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_Bank" ON "SentinelCases" ("Bank");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_Bank_State_Tier" ON "SentinelCases" ("Bank", "CurrentState", "CurrentTier");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_CorrelationId" ON "SentinelCases" ("CorrelationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_Currency" ON "SentinelCases" ("Currency");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_IsTerminal" ON "SentinelCases" ("IsTerminal");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE UNIQUE INDEX "IX_SentinelCases_KoreId" ON "SentinelCases" ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_Materiality" ON "SentinelCases" ("Materiality");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_SlaDeadlineAtUtc" ON "SentinelCases" ("SlaDeadlineAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_State" ON "SentinelCases" ("CurrentState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_State_Tier_SlaDeadline" ON "SentinelCases" ("CurrentState", "CurrentTier", "SlaDeadlineAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelCases_Tier" ON "SentinelCases" ("CurrentTier");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelEscalationEvents_CaseId" ON "SentinelEscalationEvents" ("CaseId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelEscalationEvents_CorrelationId" ON "SentinelEscalationEvents" ("CorrelationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE UNIQUE INDEX "IX_SentinelEscalationEvents_EventId" ON "SentinelEscalationEvents" ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelEscalationEvents_KoreId" ON "SentinelEscalationEvents" ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelEscalationEvents_RequestId" ON "SentinelEscalationEvents" ("RequestId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelEscalationEvents_TimestampUtc" ON "SentinelEscalationEvents" ("TimestampUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelTimers_CaseId" ON "SentinelTimers" ("CaseId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelTimers_DueAtUtc" ON "SentinelTimers" ("DueAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelTimers_KoreId" ON "SentinelTimers" ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_SentinelTimers_Pending" ON "SentinelTimers" ("IsProcessed", "IsCancelled", "DueAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034720_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034720_WorldExpertEnhancement', '9.0.1');
    END IF;
END $EF$;
COMMIT;

