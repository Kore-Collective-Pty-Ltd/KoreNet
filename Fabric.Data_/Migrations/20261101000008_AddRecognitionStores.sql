-- Migration: AddRecognitionStores
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Recognition — shared recognition
--   epoch, vault→GL ledger mappings, generated ops posting instructions and
--   MT-equivalent narratives. Replaces process-local mapping state in
--   LedgerMappingEngine and captures generated artifacts that were previously
--   returned without retention.
-- Required by: EfLedgerMappingEngine, EfOpsPostingInstructionGenerator,
--   EfMtEquivalentNarrativeGenerator

CREATE TABLE IF NOT EXISTS "RecognitionEpochs" (
    "EpochKey" character varying(32) NOT NULL,
    "EpochId" character varying(64) NOT NULL,
    "GenesisHash" character varying(128) NOT NULL,
    "EpochTimestampUtc" timestamp with time zone NOT NULL,
    "EpochSequence" integer NOT NULL DEFAULT 0,
    "EpochState" character varying(32) NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT "PK_RecognitionEpochs" PRIMARY KEY ("EpochKey")
);

CREATE TABLE IF NOT EXISTS "RecognitionLedgerMappings" (
    "MappingId" character varying(64) NOT NULL,
    "EpochId" character varying(64) NOT NULL,
    "GenesisHash" character varying(128) NOT NULL,
    "VaultId" character varying(128) NOT NULL,
    "VaultName" character varying(256) NOT NULL DEFAULT '',
    "VaultType" character varying(64) NOT NULL DEFAULT '',
    "BankAccountId" character varying(128) NOT NULL DEFAULT '',
    "BankAccountNumber" character varying(64) NOT NULL DEFAULT '',
    "BankAccountName" character varying(256) NOT NULL DEFAULT '',
    "BankCode" character varying(32) NOT NULL DEFAULT '',
    "BankBic" character varying(16) NOT NULL DEFAULT '',
    "BankCountry" character varying(8) NOT NULL DEFAULT '',
    "GeneralLedgerCode" character varying(32) NOT NULL DEFAULT '',
    "GeneralLedgerName" character varying(256) NOT NULL DEFAULT '',
    "GeneralLedgerCategory" character varying(32) NOT NULL DEFAULT '',
    "Currency" character varying(8) NOT NULL DEFAULT '',
    "MappingStatus" character varying(16) NOT NULL DEFAULT 'ACTIVE',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "LastSyncAtUtc" timestamp with time zone,
    "SyncStatus" character varying(16) NOT NULL DEFAULT 'PENDING',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_RecognitionLedgerMappings" PRIMARY KEY ("MappingId")
);
CREATE INDEX IF NOT EXISTS "IX_RecognitionLedgerMappings_VaultId" ON "RecognitionLedgerMappings" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_RecognitionLedgerMappings_BankAccountId" ON "RecognitionLedgerMappings" ("BankAccountId");
CREATE INDEX IF NOT EXISTS "IX_RecognitionLedgerMappings_GeneralLedgerCode" ON "RecognitionLedgerMappings" ("GeneralLedgerCode");
CREATE INDEX IF NOT EXISTS "IX_RecognitionLedgerMappings_MappingStatus" ON "RecognitionLedgerMappings" ("MappingStatus");

CREATE TABLE IF NOT EXISTS "RecognitionOpsInstructions" (
    "InstructionId" character varying(80) NOT NULL,
    "EpochId" character varying(64) NOT NULL,
    "GenesisHash" character varying(128) NOT NULL,
    "OperationType" character varying(64) NOT NULL DEFAULT '',
    "SourceLedger" character varying(64) NOT NULL DEFAULT '',
    "TargetLedger" character varying(64) NOT NULL DEFAULT '',
    "SourceAccount" character varying(128) NOT NULL DEFAULT '',
    "TargetAccount" character varying(128) NOT NULL DEFAULT '',
    "Amount" numeric(18,8) NOT NULL DEFAULT 0,
    "CurrencyCode" character varying(8) NOT NULL DEFAULT '',
    "ValueDate" character varying(16) NOT NULL DEFAULT '',
    "ExecutionPath" character varying(64) NOT NULL DEFAULT '',
    "ExecutionFlag" character varying(64) NOT NULL DEFAULT '',
    "Priority" character varying(16) NOT NULL DEFAULT 'NORMAL',
    "Status" character varying(16) NOT NULL DEFAULT 'PENDING',
    "ReferenceLine" character varying(256) NOT NULL DEFAULT '',
    "NarrativeLine1" text NOT NULL DEFAULT '',
    "NarrativeLine2" text NOT NULL DEFAULT '',
    "NarrativeLine3" text NOT NULL DEFAULT '',
    "NarrativeLine4" text NOT NULL DEFAULT '',
    "TechnicianNotes" text NOT NULL DEFAULT '',
    "RequiredApprovalsJson" text NOT NULL DEFAULT '[]',
    "CompletedApprovalsJson" text NOT NULL DEFAULT '[]',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ExecutedAtUtc" timestamp with time zone,
    "ExecutedBy" character varying(128) NOT NULL DEFAULT '',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_RecognitionOpsInstructions" PRIMARY KEY ("InstructionId")
);
CREATE INDEX IF NOT EXISTS "IX_RecognitionOpsInstructions_Status" ON "RecognitionOpsInstructions" ("Status");
CREATE INDEX IF NOT EXISTS "IX_RecognitionOpsInstructions_EpochId" ON "RecognitionOpsInstructions" ("EpochId");

CREATE TABLE IF NOT EXISTS "RecognitionMtNarratives" (
    "NarrativeId" character varying(80) NOT NULL,
    "EpochId" character varying(64) NOT NULL,
    "GenesisHash" character varying(128) NOT NULL,
    "MessageType" character varying(16) NOT NULL DEFAULT '',
    "TransactionReference" character varying(64) NOT NULL DEFAULT '',
    "RelatedReference" character varying(64) NOT NULL DEFAULT '',
    "SenderIdentifier" character varying(64) NOT NULL DEFAULT '',
    "ReceiverIdentifier" character varying(64) NOT NULL DEFAULT '',
    "ValueDate" character varying(16) NOT NULL DEFAULT '',
    "CurrencyCode" character varying(8) NOT NULL DEFAULT '',
    "Amount" numeric(18,8) NOT NULL DEFAULT 0,
    "OrderingParty" text NOT NULL DEFAULT '',
    "OrderingPartyAccount" character varying(64) NOT NULL DEFAULT '',
    "BeneficiaryParty" text NOT NULL DEFAULT '',
    "BeneficiaryAccount" character varying(64) NOT NULL DEFAULT '',
    "IntermediaryIdentifier" character varying(64) NOT NULL DEFAULT '',
    "AccountWithInstitution" character varying(128) NOT NULL DEFAULT '',
    "NarrativeLinesJson" text NOT NULL DEFAULT '[]',
    "ChargeIndicator" character varying(16) NOT NULL DEFAULT '',
    "SenderToReceiverInfo" text NOT NULL DEFAULT '',
    "RegulatoryReporting" text NOT NULL DEFAULT '',
    "MessageContent" text NOT NULL DEFAULT '',
    "GeneratedAtUtc" timestamp with time zone NOT NULL,
    "FieldsJson" text NOT NULL DEFAULT '{}',
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_RecognitionMtNarratives" PRIMARY KEY ("NarrativeId")
);
CREATE INDEX IF NOT EXISTS "IX_RecognitionMtNarratives_TransactionReference" ON "RecognitionMtNarratives" ("TransactionReference");
CREATE INDEX IF NOT EXISTS "IX_RecognitionMtNarratives_MessageType" ON "RecognitionMtNarratives" ("MessageType");
