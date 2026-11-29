-- Migration: AddSovereignGovernance
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Sovereign governance engines —
--   constitutional articles, amendment proposals + votes, exemptions,
--   monetary guardrails, canon-block history, and genesis audit results.
--   Replaces the process-local ConcurrentDictionary/ConcurrentBag state in
--   ConstitutionalEngine, AmendmentEngine, SovereignExemptionEngine,
--   MonetaryGuardrailEngine and GenesisGlobalAuditEngine.
-- Required by: EfConstitutionalEngine, EfAmendmentEngine,
--   EfSovereignExemptionEngine, EfMonetaryGuardrailEngine,
--   EfSovereignAuditSink

-- DB sequence for article numbering (replaces Interlocked counter —
-- unique across replicas)
CREATE SEQUENCE IF NOT EXISTS "SovereignArticleSeq" START 1;

CREATE TABLE IF NOT EXISTS "SovereignArticles" (
    "ArticleId" character varying(64) NOT NULL,
    "ArticleType" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL,
    "Content" text NOT NULL,
    "Preamble" text NOT NULL DEFAULT '',
    "Status" character varying(32) NOT NULL DEFAULT 'Draft',
    "Version" character varying(16) NOT NULL DEFAULT '7.7.7',
    "SequenceNumber" integer NOT NULL,
    "ParentArticleId" character varying(64) NOT NULL DEFAULT '',
    "CrossLinksJson" text NOT NULL DEFAULT '[]',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "RatifiedAtUtc" timestamp with time zone NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "LastModifiedAtUtc" timestamp with time zone NOT NULL,
    "RatifiedBy" character varying(256) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SovereignArticles" PRIMARY KEY ("ArticleId")
);
CREATE INDEX IF NOT EXISTS "IX_SovereignArticles_ArticleType" ON "SovereignArticles" ("ArticleType");
CREATE INDEX IF NOT EXISTS "IX_SovereignArticles_Status" ON "SovereignArticles" ("Status");
CREATE INDEX IF NOT EXISTS "IX_SovereignArticles_SequenceNumber" ON "SovereignArticles" ("SequenceNumber");

CREATE TABLE IF NOT EXISTS "SovereignAmendments" (
    "ProposalId" character varying(64) NOT NULL,
    "TargetArticleId" character varying(64) NOT NULL,
    "ProposedChange" text NOT NULL,
    "Rationale" text NOT NULL DEFAULT '',
    "ProposedBy" character varying(256) NOT NULL DEFAULT '',
    "ProposedAtUtc" timestamp with time zone NOT NULL,
    "VotesFor" integer NOT NULL DEFAULT 0,
    "VotesAgainst" integer NOT NULL DEFAULT 0,
    "TotalEligibleVoters" integer NOT NULL,
    "SupermajorityThreshold" double precision NOT NULL DEFAULT 0.667,
    "Outcome" character varying(16) NOT NULL DEFAULT 'Pending',
    "ResolvedAtUtc" timestamp with time zone,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SovereignAmendments" PRIMARY KEY ("ProposalId")
);
CREATE INDEX IF NOT EXISTS "IX_SovereignAmendments_TargetArticleId" ON "SovereignAmendments" ("TargetArticleId");
CREATE INDEX IF NOT EXISTS "IX_SovereignAmendments_Outcome" ON "SovereignAmendments" ("Outcome");

CREATE TABLE IF NOT EXISTS "SovereignAmendmentVotes" (
    "ProposalId" character varying(64) NOT NULL,
    "VoterId" character varying(256) NOT NULL,
    "VoteFor" boolean NOT NULL,
    "CastAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_SovereignAmendmentVotes" PRIMARY KEY ("ProposalId", "VoterId")
);

CREATE TABLE IF NOT EXISTS "SovereignExemptions" (
    "ExemptionId" character varying(128) NOT NULL,
    "Category" character varying(64) NOT NULL,
    "EntityName" character varying(256) NOT NULL,
    "EntityIdentifier" character varying(256) NOT NULL DEFAULT '',
    "Jurisdiction" character varying(64) NOT NULL DEFAULT '',
    "ExemptionScope" text NOT NULL DEFAULT '',
    "LegalBasis" text NOT NULL DEFAULT '',
    "IsActive" boolean NOT NULL DEFAULT TRUE,
    "GrantedAtUtc" timestamp with time zone NOT NULL,
    "ExpiresAtUtc" timestamp with time zone,
    "GrantedBy" character varying(256) NOT NULL DEFAULT '',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SovereignExemptions" PRIMARY KEY ("ExemptionId")
);
CREATE INDEX IF NOT EXISTS "IX_SovereignExemptions_EntityIdentifier" ON "SovereignExemptions" ("EntityIdentifier");
CREATE INDEX IF NOT EXISTS "IX_SovereignExemptions_Category" ON "SovereignExemptions" ("Category");
CREATE INDEX IF NOT EXISTS "IX_SovereignExemptions_IsActive" ON "SovereignExemptions" ("IsActive");

CREATE TABLE IF NOT EXISTS "SovereignGuardrails" (
    "GuardrailId" character varying(64) NOT NULL,
    "GuardrailType" character varying(64) NOT NULL,
    "Description" text NOT NULL,
    "EnforcementRule" text NOT NULL DEFAULT '',
    "ViolationConsequence" text NOT NULL DEFAULT '',
    "IsEnforced" boolean NOT NULL DEFAULT TRUE,
    "EffectiveFromUtc" timestamp with time zone NOT NULL,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SovereignGuardrails" PRIMARY KEY ("GuardrailId")
);

CREATE TABLE IF NOT EXISTS "SovereignCanonBlocks" (
    "BlockId" character varying(64) NOT NULL,
    "ViolationType" character varying(128) NOT NULL,
    "BlockedContent" text NOT NULL,
    "DetectedBy" character varying(256) NOT NULL DEFAULT '',
    "BlockReason" text NOT NULL DEFAULT '',
    "ViolatedGuardrail" character varying(64) NOT NULL DEFAULT '',
    "BlockedAtUtc" timestamp with time zone NOT NULL,
    "IsResolved" boolean NOT NULL DEFAULT FALSE,
    "ResolutionNotes" text NOT NULL DEFAULT '',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SovereignCanonBlocks" PRIMARY KEY ("BlockId")
);
CREATE INDEX IF NOT EXISTS "IX_SovereignCanonBlocks_BlockedAtUtc" ON "SovereignCanonBlocks" ("BlockedAtUtc");

CREATE TABLE IF NOT EXISTS "SovereignAuditResults" (
    "AuditId" character varying(64) NOT NULL,
    "AuditType" character varying(64) NOT NULL DEFAULT '',
    "OperationId" character varying(64) NOT NULL DEFAULT '',
    "Initiator" character varying(256) NOT NULL DEFAULT '',
    "Version" character varying(16) NOT NULL DEFAULT '',
    "StartTimeUtc" timestamp with time zone NOT NULL,
    "EndTimeUtc" timestamp with time zone NOT NULL,
    "OverallPass" boolean NOT NULL,
    "AllDomainsPass" boolean NOT NULL,
    "AllLickVariantsPass" boolean NOT NULL,
    "AllCompliancePass" boolean NOT NULL,
    "TotalDomainsAudited" integer NOT NULL DEFAULT 0,
    "TotalLickVariantsVerified" integer NOT NULL DEFAULT 0,
    "TotalComplianceChecks" integer NOT NULL DEFAULT 0,
    "ResultsJson" text NOT NULL DEFAULT '{}',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "QuantumSignature" character varying(256) NOT NULL DEFAULT '',
    CONSTRAINT "PK_SovereignAuditResults" PRIMARY KEY ("AuditId")
);
CREATE INDEX IF NOT EXISTS "IX_SovereignAuditResults_StartTimeUtc" ON "SovereignAuditResults" ("StartTimeUtc");
