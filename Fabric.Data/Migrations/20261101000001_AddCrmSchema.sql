-- Migration: AddCrmSchema
-- Created: 2026-11-01
-- Description: Durable store for KoreCRM.Module. Replaces the in-process
--   ConcurrentDictionary state in KoreCRMService (contacts, interactions,
--   notes, relationships, beneficiary links, CRM audit trail).
-- Required by: EfKoreCRMService (IKoreCRMService implementation)

CREATE TABLE IF NOT EXISTS "CrmContacts" (
    "ContactId" character varying(64) NOT NULL,
    "ContactType" character varying(32) NOT NULL DEFAULT 'INDIVIDUAL',
    "Status" character varying(32) NOT NULL DEFAULT 'ACTIVE',
    "FullName" character varying(500) NOT NULL,
    "OrganizationName" character varying(500) NOT NULL DEFAULT '',
    "Email" character varying(320) NOT NULL DEFAULT '',
    "Phone" character varying(64) NOT NULL DEFAULT '',
    "Mobile" character varying(64) NOT NULL DEFAULT '',
    "Country" character varying(8) NOT NULL DEFAULT 'ZA',
    "PrimaryBic" character varying(11) NOT NULL DEFAULT '',
    "PrimaryAccount" character varying(64) NOT NULL DEFAULT '',
    "PrimaryBankName" character varying(500) NOT NULL DEFAULT '',
    "PrimaryBranchCode" character varying(32) NOT NULL DEFAULT '',
    "PrimaryCurrency" character varying(3) NOT NULL DEFAULT 'ZAR',
    "KycStatus" character varying(32) NOT NULL DEFAULT 'NOT_STARTED',
    "KycVerifiedAtUtc" timestamp with time zone,
    "RiskRating" character varying(32) NOT NULL DEFAULT 'UNRATED',
    "SanctionsStatus" character varying(32) NOT NULL DEFAULT 'CLEAR',
    "PepStatus" character varying(32) NOT NULL DEFAULT 'NOT_CHECKED',
    "Segment" character varying(64) NOT NULL DEFAULT '',
    "Tier" character varying(32) NOT NULL DEFAULT '',
    "Tags" text[] NOT NULL DEFAULT '{}',
    "TenantId" character varying(64) NOT NULL DEFAULT '',
    "AssignedTo" character varying(256) NOT NULL DEFAULT '',
    "TotalPayments" integer NOT NULL DEFAULT 0,
    "TotalPaymentValueZar" numeric(38,18) NOT NULL DEFAULT 0,
    "TotalSettlements" integer NOT NULL DEFAULT 0,
    "InteractionCount" integer NOT NULL DEFAULT 0,
    "LastInteractionAtUtc" timestamp with time zone,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "UpdatedAtUtc" timestamp with time zone,
    "CreatedBy" character varying(256) NOT NULL DEFAULT 'system',
    "LickSignature" character varying(128) NOT NULL DEFAULT '',
    CONSTRAINT "PK_CrmContacts" PRIMARY KEY ("ContactId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmContacts_Email" ON "CrmContacts" ("Email");
CREATE INDEX IF NOT EXISTS "IX_CrmContacts_TenantId" ON "CrmContacts" ("TenantId");
CREATE INDEX IF NOT EXISTS "IX_CrmContacts_Status" ON "CrmContacts" ("Status");
CREATE INDEX IF NOT EXISTS "IX_CrmContacts_PrimaryBic" ON "CrmContacts" ("PrimaryBic");
CREATE INDEX IF NOT EXISTS "IX_CrmContacts_CreatedAtUtc" ON "CrmContacts" ("CreatedAtUtc");

CREATE TABLE IF NOT EXISTS "CrmInteractions" (
    "InteractionId" character varying(64) NOT NULL,
    "ContactId" character varying(64) NOT NULL,
    "InteractionType" character varying(32) NOT NULL DEFAULT 'NOTE',
    "Subject" character varying(500) NOT NULL DEFAULT '',
    "Description" text NOT NULL DEFAULT '',
    "Outcome" character varying(500) NOT NULL DEFAULT '',
    "PerformedBy" character varying(256) NOT NULL DEFAULT 'system',
    "ReferenceId" character varying(256) NOT NULL DEFAULT '',
    "ReferenceType" character varying(64) NOT NULL DEFAULT '',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_CrmInteractions" PRIMARY KEY ("InteractionId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmInteractions_ContactId" ON "CrmInteractions" ("ContactId");
CREATE INDEX IF NOT EXISTS "IX_CrmInteractions_ContactId_InteractionType" ON "CrmInteractions" ("ContactId", "InteractionType");
CREATE INDEX IF NOT EXISTS "IX_CrmInteractions_CreatedAtUtc" ON "CrmInteractions" ("CreatedAtUtc");

CREATE TABLE IF NOT EXISTS "CrmNotes" (
    "NoteId" character varying(64) NOT NULL,
    "ContactId" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL DEFAULT '',
    "Body" text NOT NULL DEFAULT '',
    "Author" character varying(256) NOT NULL DEFAULT 'system',
    "Pinned" boolean NOT NULL DEFAULT FALSE,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_CrmNotes" PRIMARY KEY ("NoteId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmNotes_ContactId" ON "CrmNotes" ("ContactId");

CREATE TABLE IF NOT EXISTS "CrmRelationships" (
    "RelationshipId" character varying(64) NOT NULL,
    "SourceContactId" character varying(64) NOT NULL,
    "TargetContactId" character varying(64) NOT NULL,
    "RelationshipType" character varying(64) NOT NULL DEFAULT 'PARTNER',
    "Description" text NOT NULL DEFAULT '',
    "EffectiveFrom" character varying(64) NOT NULL DEFAULT '',
    "EffectiveTo" character varying(64) NOT NULL DEFAULT '',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_CrmRelationships" PRIMARY KEY ("RelationshipId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmRelationships_SourceContactId" ON "CrmRelationships" ("SourceContactId");
CREATE INDEX IF NOT EXISTS "IX_CrmRelationships_TargetContactId" ON "CrmRelationships" ("TargetContactId");

CREATE TABLE IF NOT EXISTS "CrmBeneficiaryLinks" (
    "LinkId" character varying(64) NOT NULL,
    "ContactId" character varying(64) NOT NULL,
    "BeneficiaryId" character varying(64) NOT NULL,
    "IsPrimary" boolean NOT NULL DEFAULT FALSE,
    "LinkedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_CrmBeneficiaryLinks" PRIMARY KEY ("LinkId")
);
CREATE UNIQUE INDEX IF NOT EXISTS "UX_CrmBeneficiaryLinks_Contact_Beneficiary" ON "CrmBeneficiaryLinks" ("ContactId", "BeneficiaryId");
CREATE INDEX IF NOT EXISTS "IX_CrmBeneficiaryLinks_BeneficiaryId" ON "CrmBeneficiaryLinks" ("BeneficiaryId");

CREATE TABLE IF NOT EXISTS "CrmDlqEntries" (
    "DlqId" character varying(64) NOT NULL,
    "Source" character varying(128) NOT NULL,
    "EventType" character varying(128) NOT NULL DEFAULT '',
    "ErrorMessage" text NOT NULL DEFAULT '',
    "PayloadJson" text NOT NULL DEFAULT '',
    "ContactId" character varying(64) NOT NULL DEFAULT '',
    "RelatedEntityId" character varying(64) NOT NULL DEFAULT '',
    "Status" character varying(32) NOT NULL DEFAULT 'ACTIVE',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ResolvedAtUtc" timestamp with time zone,
    "ReplayNote" character varying(1024) NOT NULL DEFAULT '',
    CONSTRAINT "PK_CrmDlqEntries" PRIMARY KEY ("DlqId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmDlqEntries_ContactId" ON "CrmDlqEntries" ("ContactId");
CREATE INDEX IF NOT EXISTS "IX_CrmDlqEntries_Status" ON "CrmDlqEntries" ("Status");
CREATE INDEX IF NOT EXISTS "IX_CrmDlqEntries_CreatedAtUtc" ON "CrmDlqEntries" ("CreatedAtUtc");

CREATE TABLE IF NOT EXISTS "CrmApprovals" (
    "ApprovalId" character varying(64) NOT NULL,
    "ContactId" character varying(64) NOT NULL,
    "ApprovalType" character varying(64) NOT NULL DEFAULT '',
    "Title" character varying(500) NOT NULL DEFAULT '',
    "Description" text NOT NULL DEFAULT '',
    "Status" character varying(32) NOT NULL DEFAULT 'PENDING',
    "Amount" numeric(38,18) NOT NULL DEFAULT 0,
    "Currency" character varying(3) NOT NULL DEFAULT 'ZAR',
    "RequestedBy" character varying(256) NOT NULL DEFAULT 'system',
    "RequiredApprovals" integer NOT NULL DEFAULT 1,
    "Approvers" text[] NOT NULL DEFAULT '{}',
    "EligibleApprovers" text[] NOT NULL DEFAULT '{}',
    "RelatedEntityId" character varying(64) NOT NULL DEFAULT '',
    "RelatedEntityType" character varying(64) NOT NULL DEFAULT '',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ExpiresAt" character varying(64) NOT NULL DEFAULT '',
    "ResolvedAtUtc" timestamp with time zone,
    "ResolutionNote" character varying(1024) NOT NULL DEFAULT '',
    CONSTRAINT "PK_CrmApprovals" PRIMARY KEY ("ApprovalId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmApprovals_ContactId" ON "CrmApprovals" ("ContactId");
CREATE INDEX IF NOT EXISTS "IX_CrmApprovals_Status" ON "CrmApprovals" ("Status");
CREATE INDEX IF NOT EXISTS "IX_CrmApprovals_CreatedAtUtc" ON "CrmApprovals" ("CreatedAtUtc");

-- CRM audit trail (was an in-process List<AuditEntry>; now durable)
CREATE TABLE IF NOT EXISTS "CrmAuditEntries" (
    "AuditId" character varying(64) NOT NULL,
    "EntityType" character varying(64) NOT NULL,
    "EntityId" character varying(64) NOT NULL,
    "Action" character varying(64) NOT NULL,
    "Actor" character varying(256) NOT NULL DEFAULT 'system',
    "TenantId" character varying(64) NOT NULL DEFAULT '',
    "OccurredAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_CrmAuditEntries" PRIMARY KEY ("AuditId")
);
CREATE INDEX IF NOT EXISTS "IX_CrmAuditEntries_Entity" ON "CrmAuditEntries" ("EntityType", "EntityId");
CREATE INDEX IF NOT EXISTS "IX_CrmAuditEntries_OccurredAtUtc" ON "CrmAuditEntries" ("OccurredAtUtc");
