-- Migration: AddTerritorialGovernance
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Territorial — acquisition
--   pathways, conflict-of-law rules, treaty templates, and the 20-year
--   recognition escalation plan + milestones. Replaces process-local
--   ConcurrentDictionary/singleton state in TerritorialEngine,
--   TreatyTemplateEngine and RecognitionEscalationEngine.
-- Required by: EfTerritorialEngine, EfTreatyTemplateEngine,
--   EfRecognitionEscalationEngine

CREATE TABLE IF NOT EXISTS "TerritorialPathways" (
    "PathwayId" character varying(64) NOT NULL,
    "PathwayType" character varying(64) NOT NULL,
    "Name" character varying(500) NOT NULL,
    "Description" text NOT NULL DEFAULT '',
    "TargetJurisdiction" character varying(64) NOT NULL DEFAULT '',
    "LegalFramework" text NOT NULL DEFAULT '',
    "PrerequisitesJson" text NOT NULL DEFAULT '[]',
    "RegulatoryRequirementsJson" text NOT NULL DEFAULT '[]',
    "EstimatedTimeline" character varying(256) NOT NULL DEFAULT '',
    "RiskAssessment" text NOT NULL DEFAULT '',
    "RequiresHostConsent" boolean NOT NULL DEFAULT TRUE,
    "IsUnilateral" boolean NOT NULL DEFAULT FALSE,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TerritorialPathways" PRIMARY KEY ("PathwayId")
);
CREATE INDEX IF NOT EXISTS "IX_TerritorialPathways_PathwayType" ON "TerritorialPathways" ("PathwayType");
CREATE INDEX IF NOT EXISTS "IX_TerritorialPathways_TargetJurisdiction" ON "TerritorialPathways" ("TargetJurisdiction");

CREATE TABLE IF NOT EXISTS "TerritorialConflictRules" (
    "RuleId" character varying(128) NOT NULL,
    "PrimaryJurisdiction" character varying(64) NOT NULL,
    "SecondaryJurisdiction" character varying(64) NOT NULL,
    "ResolutionMethod" character varying(64) NOT NULL,
    "Description" text NOT NULL DEFAULT '',
    "PriorityOrder" integer NOT NULL DEFAULT 0,
    "HostLawPrevails" boolean NOT NULL DEFAULT TRUE,
    "ApplicableTreatyId" character varying(128) NOT NULL DEFAULT '',
    "EscalationPath" text NOT NULL DEFAULT '',
    "EffectiveFromUtc" timestamp with time zone NOT NULL,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TerritorialConflictRules" PRIMARY KEY ("RuleId")
);
CREATE INDEX IF NOT EXISTS "IX_TerritorialConflictRules_Primary" ON "TerritorialConflictRules" ("PrimaryJurisdiction");
CREATE INDEX IF NOT EXISTS "IX_TerritorialConflictRules_Secondary" ON "TerritorialConflictRules" ("SecondaryJurisdiction");

CREATE TABLE IF NOT EXISTS "TerritorialTreatyTemplates" (
    "TemplateId" character varying(64) NOT NULL,
    "TreatyType" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL,
    "Preamble" text NOT NULL DEFAULT '',
    "ArticlesJson" text NOT NULL DEFAULT '[]',
    "CounterpartyPlaceholder" character varying(256) NOT NULL DEFAULT '',
    "GoverningLaw" text NOT NULL DEFAULT '',
    "DisputeResolution" text NOT NULL DEFAULT '',
    "TerminationClause" text NOT NULL DEFAULT '',
    "DurationYears" integer NOT NULL DEFAULT 0,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "Version" character varying(16) NOT NULL DEFAULT '7.7.7',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TerritorialTreatyTemplates" PRIMARY KEY ("TemplateId")
);
CREATE INDEX IF NOT EXISTS "IX_TerritorialTreatyTemplates_TreatyType" ON "TerritorialTreatyTemplates" ("TreatyType");

CREATE TABLE IF NOT EXISTS "TerritorialRecognitionPlans" (
    "PlanId" character varying(64) NOT NULL,
    "PlanName" character varying(500) NOT NULL,
    "TotalDurationYears" integer NOT NULL DEFAULT 20,
    "BaselineDateUtc" timestamp with time zone NOT NULL,
    "GoverningPrinciplesJson" text NOT NULL DEFAULT '[]',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TerritorialRecognitionPlans" PRIMARY KEY ("PlanId")
);

CREATE TABLE IF NOT EXISTS "TerritorialRecognitionMilestones" (
    "MilestoneId" character varying(64) NOT NULL,
    "PlanId" character varying(64) NOT NULL,
    "Phase" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL,
    "Description" text NOT NULL DEFAULT '',
    "ObjectivesJson" text NOT NULL DEFAULT '[]',
    "DeliverablesJson" text NOT NULL DEFAULT '[]',
    "TargetYearOffset" integer NOT NULL DEFAULT 0,
    "DurationMonths" integer NOT NULL DEFAULT 0,
    "Status" character varying(32) NOT NULL DEFAULT 'NotInitiated',
    "CompletionPercentage" double precision NOT NULL DEFAULT 0,
    "TargetDateUtc" timestamp with time zone,
    "CompletedDateUtc" timestamp with time zone,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TerritorialRecognitionMilestones" PRIMARY KEY ("MilestoneId"),
    CONSTRAINT "FK_TerritorialRecognitionMilestones_Plan" FOREIGN KEY ("PlanId")
        REFERENCES "TerritorialRecognitionPlans" ("PlanId") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "IX_TerritorialRecognitionMilestones_PlanId" ON "TerritorialRecognitionMilestones" ("PlanId");
CREATE INDEX IF NOT EXISTS "IX_TerritorialRecognitionMilestones_Phase" ON "TerritorialRecognitionMilestones" ("Phase");
CREATE INDEX IF NOT EXISTS "IX_TerritorialRecognitionMilestones_Status" ON "TerritorialRecognitionMilestones" ("Status");
