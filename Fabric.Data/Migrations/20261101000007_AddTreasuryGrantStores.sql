-- Migration: AddTreasuryGrantStores
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.TreasuryGrant — development
--   grants, milestones, disbursements, allocation budgets/lines,
--   cost-of-capital history and engine configuration. Replaces
--   process-local ConcurrentDictionary state in DevelopmentGrantEngine,
--   AllocationSegmentationEngine and CostOfCapitalEngine.
-- Required by: EfDevelopmentGrantEngine, EfAllocationSegmentationEngine,
--   EfCostOfCapitalEngine

CREATE TABLE IF NOT EXISTS "TreasuryGrants" (
    "GrantId" character varying(64) NOT NULL,
    "GrantType" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL,
    "Description" text NOT NULL DEFAULT '',
    "ApplicantId" character varying(64) NOT NULL,
    "ApplicantName" character varying(256) NOT NULL DEFAULT '',
    "RequestedAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "ApprovedAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "Currency" character varying(8) NOT NULL DEFAULT 'USD',
    "Status" character varying(32) NOT NULL DEFAULT 'Draft',
    "Segment" character varying(64) NOT NULL DEFAULT '',
    "DisbursementSchedule" character varying(64) NOT NULL DEFAULT '',
    "EvaluationCriteria" text NOT NULL DEFAULT '',
    "CostOfCapitalRate" double precision NOT NULL DEFAULT 0,
    "CostMethod" character varying(64) NOT NULL DEFAULT '',
    "ApplicationDateUtc" timestamp with time zone NOT NULL,
    "ApprovalDateUtc" timestamp with time zone,
    "CompletionDateUtc" timestamp with time zone,
    "ApprovedBy" character varying(128) NOT NULL DEFAULT '',
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryGrants" PRIMARY KEY ("GrantId")
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryGrants_Status" ON "TreasuryGrants" ("Status");
CREATE INDEX IF NOT EXISTS "IX_TreasuryGrants_Segment" ON "TreasuryGrants" ("Segment");
CREATE INDEX IF NOT EXISTS "IX_TreasuryGrants_ApplicantId" ON "TreasuryGrants" ("ApplicantId");

CREATE TABLE IF NOT EXISTS "TreasuryGrantMilestones" (
    "MilestoneId" character varying(80) NOT NULL,
    "GrantId" character varying(64) NOT NULL,
    "Title" character varying(500) NOT NULL,
    "Description" text NOT NULL DEFAULT '',
    "SequenceNumber" integer NOT NULL DEFAULT 0,
    "AllocatedAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "CompletionPercentage" double precision NOT NULL DEFAULT 0,
    "IsCompleted" boolean NOT NULL DEFAULT FALSE,
    "TargetDateUtc" timestamp with time zone,
    "CompletedDateUtc" timestamp with time zone,
    "DeliverablesJson" text NOT NULL DEFAULT '[]',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryGrantMilestones" PRIMARY KEY ("MilestoneId"),
    CONSTRAINT "FK_TreasuryGrantMilestones_Grant" FOREIGN KEY ("GrantId")
        REFERENCES "TreasuryGrants" ("GrantId") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryGrantMilestones_GrantId" ON "TreasuryGrantMilestones" ("GrantId");

CREATE TABLE IF NOT EXISTS "TreasuryGrantDisbursements" (
    "DisbursementId" character varying(80) NOT NULL,
    "GrantId" character varying(64) NOT NULL,
    "MilestoneId" character varying(80) NOT NULL DEFAULT '',
    "Amount" numeric(18,8) NOT NULL DEFAULT 0,
    "Currency" character varying(8) NOT NULL DEFAULT 'USD',
    "DisbursedAtUtc" timestamp with time zone NOT NULL,
    "DisbursedTo" character varying(256) NOT NULL DEFAULT '',
    "TransactionReference" character varying(128) NOT NULL DEFAULT '',
    "ApprovedBy" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryGrantDisbursements" PRIMARY KEY ("DisbursementId"),
    CONSTRAINT "FK_TreasuryGrantDisbursements_Grant" FOREIGN KEY ("GrantId")
        REFERENCES "TreasuryGrants" ("GrantId") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryGrantDisbursements_GrantId" ON "TreasuryGrantDisbursements" ("GrantId");

CREATE TABLE IF NOT EXISTS "TreasuryAllocationBudgets" (
    "BudgetId" character varying(64) NOT NULL,
    "FiscalPeriod" character varying(32) NOT NULL,
    "TotalBudget" numeric(18,8) NOT NULL DEFAULT 0,
    "Currency" character varying(8) NOT NULL DEFAULT 'USD',
    "TotalAllocated" numeric(18,8) NOT NULL DEFAULT 0,
    "TotalDisbursed" numeric(18,8) NOT NULL DEFAULT 0,
    "RemainingBudget" numeric(18,8) NOT NULL DEFAULT 0,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryAllocationBudgets" PRIMARY KEY ("BudgetId")
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryAllocationBudgets_FiscalPeriod" ON "TreasuryAllocationBudgets" ("FiscalPeriod");

CREATE TABLE IF NOT EXISTS "TreasuryAllocationLines" (
    "BudgetId" character varying(64) NOT NULL,
    "Segment" character varying(64) NOT NULL,
    "AllocationPercentage" double precision NOT NULL DEFAULT 0,
    "AllocatedAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "DisbursedAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "RemainingAmount" numeric(18,8) NOT NULL DEFAULT 0,
    "GrantCount" integer NOT NULL DEFAULT 0,
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryAllocationLines" PRIMARY KEY ("BudgetId", "Segment"),
    CONSTRAINT "FK_TreasuryAllocationLines_Budget" FOREIGN KEY ("BudgetId")
        REFERENCES "TreasuryAllocationBudgets" ("BudgetId") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS "TreasuryCostOfCapitalCalculations" (
    "CalculationId" character varying(80) NOT NULL,
    "Method" character varying(64) NOT NULL,
    "RiskFreeRate" double precision NOT NULL DEFAULT 0,
    "CreditSpread" double precision NOT NULL DEFAULT 0,
    "EquityRiskPremium" double precision NOT NULL DEFAULT 0,
    "DebtWeight" double precision NOT NULL DEFAULT 0,
    "EquityWeight" double precision NOT NULL DEFAULT 0,
    "CostOfDebt" double precision NOT NULL DEFAULT 0,
    "CostOfEquity" double precision NOT NULL DEFAULT 0,
    "TaxRate" double precision NOT NULL DEFAULT 0,
    "SocialDiscountRate" double precision NOT NULL DEFAULT 0,
    "CalculatedRate" double precision NOT NULL DEFAULT 0,
    "RateDescription" text NOT NULL DEFAULT '',
    "CalculatedAtUtc" timestamp with time zone NOT NULL,
    "GenesisAnchorHash" character varying(128) NOT NULL DEFAULT '',
    "InputParametersJson" text NOT NULL DEFAULT '{}',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_TreasuryCostOfCapitalCalculations" PRIMARY KEY ("CalculationId")
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryCostOfCapitalCalculations_Method" ON "TreasuryCostOfCapitalCalculations" ("Method");
CREATE INDEX IF NOT EXISTS "IX_TreasuryCostOfCapitalCalculations_CalculatedAtUtc" ON "TreasuryCostOfCapitalCalculations" ("CalculatedAtUtc");

CREATE TABLE IF NOT EXISTS "TreasuryGrantEngineConfig" (
    "ConfigKey" character varying(64) NOT NULL,
    "MaxGrantAmount" numeric(18,8) NOT NULL DEFAULT 10000000,
    "MinGrantAmount" numeric(18,8) NOT NULL DEFAULT 1000,
    "MaxMilestones" integer NOT NULL DEFAULT 20,
    "DefaultCostOfCapitalRate" double precision NOT NULL DEFAULT 0.08,
    "DefaultSupermajorityThreshold" double precision NOT NULL DEFAULT 0.667,
    "MaxDisbursementsPerGrant" integer NOT NULL DEFAULT 50,
    "GrantSequence" integer NOT NULL DEFAULT 0,
    "DefaultSegmentPercentagesJson" text NOT NULL DEFAULT '{}',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    "UpdatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_TreasuryGrantEngineConfig" PRIMARY KEY ("ConfigKey")
);
