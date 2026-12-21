-- EF Core Migration: 20260508000001_AddAllInMemoryToEFPersistence
-- Version 7.7.7 - No mocks, no stubs, no simulations.
-- Run once against korenet_fabric database.

BEGIN;

-- ─────────────────────────────────────────────────────────────────────────────
-- S.A.T.O.S.H.I. Settlement Engine
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "SatoshiSettlementTransactions" (
    "TransactionId"          character varying(200)  NOT NULL,
    "IdempotencyKey"         character varying(500)  NOT NULL,
    "CorrelationId"          character varying(200)  NOT NULL,
    "Uetr"                   character varying(100)  NOT NULL,
    "Amount"                 numeric(38,18)          NOT NULL,
    "Currency"               character varying(10)   NOT NULL,
    "ValueDate"              date                    NOT NULL,
    "InstructingKoreId"      character varying(200)  NOT NULL,
    "DebtorKoreId"           character varying(200)  NOT NULL,
    "CreditorKoreId"         character varying(200)  NOT NULL,
    "IntermediaryKoreIdsJson" character varying(2000) NOT NULL DEFAULT '',
    "TransactionType"        character varying(100)  NOT NULL,
    "CurrentState"           character varying(100)  NOT NULL,
    "KoreChainSealTxId"      character varying(500),
    "LedgerEntryRef"         character varying(500),
    "SwiftMxRef"             character varying(500),
    "CreatedAtUtc"           timestamp with time zone NOT NULL,
    "FinalizedAtUtc"         timestamp with time zone,
    "UpdatedAtUtc"           timestamp with time zone NOT NULL,
    CONSTRAINT "PK_SatoshiSettlementTransactions" PRIMARY KEY ("TransactionId")
);
CREATE UNIQUE INDEX IF NOT EXISTS "IX_SatoshiSettlementTransactions_IdempotencyKey" ON "SatoshiSettlementTransactions" ("IdempotencyKey");
CREATE INDEX IF NOT EXISTS "IX_SatoshiSettlementTransactions_CorrelationId" ON "SatoshiSettlementTransactions" ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_SatoshiSettlementTransactions_CreatedAtUtc" ON "SatoshiSettlementTransactions" ("CreatedAtUtc");

CREATE TABLE IF NOT EXISTS "SatoshiSettlementEvents" (
    "EventId"            character varying(200)  NOT NULL,
    "TransactionId"      character varying(200)  NOT NULL,
    "CorrelationId"      character varying(200)  NOT NULL,
    "PreviousState"      character varying(100)  NOT NULL,
    "NextState"          character varying(100)  NOT NULL,
    "Reason"             character varying(200)  NOT NULL,
    "Description"        character varying(2000) NOT NULL,
    "AuthorizedByKoreId" character varying(200)  NOT NULL,
    "EventAtUtc"         timestamp with time zone NOT NULL,
    "KoreChainTxId"      character varying(500),
    "IsAnchored"         boolean                 NOT NULL,
    "MetadataJson"       text                    NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_SatoshiSettlementEvents" PRIMARY KEY ("EventId")
);
CREATE INDEX IF NOT EXISTS "IX_SatoshiSettlementEvents_TransactionId" ON "SatoshiSettlementEvents" ("TransactionId");
CREATE INDEX IF NOT EXISTS "IX_SatoshiSettlementEvents_EventAtUtc" ON "SatoshiSettlementEvents" ("EventAtUtc");

CREATE TABLE IF NOT EXISTS "SatoshiIdempotencyCache" (
    "CacheKey"    character varying(500) NOT NULL,
    "ResultJson"  text                   NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_SatoshiIdempotencyCache" PRIMARY KEY ("CacheKey")
);

-- ─────────────────────────────────────────────────────────────────────────────
-- KoreNation Genesis Orchestrator
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "KoreNationGenesisContexts" (
    "ContextId"               character varying(200) NOT NULL,
    "NetworkName"             character varying(500) NOT NULL,
    "CurrentState"            character varying(100) NOT NULL DEFAULT 'DORMANT',
    "StateBeforeSuspension"   character varying(100),
    "GenesisBlockId"          character varying(500),
    "GenesisEpochId"          character varying(200),
    "CreatedAtUtc"            timestamp with time zone NOT NULL,
    "LaunchAuthorizedAtUtc"   timestamp with time zone,
    "SchemaVersion"           character varying(20)  NOT NULL DEFAULT '7.7.7',
    "UpdatedAtUtc"            timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KoreNationGenesisContexts" PRIMARY KEY ("ContextId")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNationGenesisContexts_CreatedAtUtc" ON "KoreNationGenesisContexts" ("CreatedAtUtc");

CREATE TABLE IF NOT EXISTS "KoreNationGenesisTransitions" (
    "TransitionId"       character varying(200)  NOT NULL,
    "GenesisBlockId"     character varying(200)  NOT NULL,
    "CorrelationId"      character varying(200)  NOT NULL,
    "ContextId"          character varying(200)  NOT NULL,
    "PreviousState"      character varying(100)  NOT NULL,
    "NextState"          character varying(100)  NOT NULL,
    "Reason"             character varying(200)  NOT NULL,
    "Description"        character varying(2000) NOT NULL,
    "AuthorizedByKoreId" character varying(200)  NOT NULL,
    "CoSignatoriesJson"  text                    NOT NULL DEFAULT '[]',
    "TransitionAtUtc"    timestamp with time zone NOT NULL,
    "LickSignature"      character varying(2000),
    "KoreChainTxId"      character varying(500),
    "IsAnchored"         boolean                 NOT NULL,
    "MetadataJson"       text                    NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_KoreNationGenesisTransitions" PRIMARY KEY ("TransitionId")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNationGenesisTransitions_ContextId" ON "KoreNationGenesisTransitions" ("ContextId");
CREATE INDEX IF NOT EXISTS "IX_KoreNationGenesisTransitions_TransitionAtUtc" ON "KoreNationGenesisTransitions" ("TransitionAtUtc");

CREATE TABLE IF NOT EXISTS "KoreNationGenesisParticipants" (
    "Id"                    uuid                    NOT NULL,
    "KoreId"                character varying(200)  NOT NULL,
    "DisplayName"           character varying(500)  NOT NULL,
    "Role"                  character varying(100)  NOT NULL,
    "EnrollmentState"       character varying(100)  NOT NULL DEFAULT 'PENDING_REGISTRATION',
    "CertificateThumbprint" character varying(500),
    "KoreIdVerificationRef" character varying(500),
    "GenesisContextId"      character varying(200)  NOT NULL,
    "RegisteredAtUtc"       timestamp with time zone NOT NULL,
    "LastModifiedAtUtc"     timestamp with time zone NOT NULL,
    "LastStateChangeReason" character varying(1000),
    "LastModifiedByKoreId"  character varying(200),
    CONSTRAINT "PK_KoreNationGenesisParticipants" PRIMARY KEY ("Id")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNationGenesisParticipants_KoreId" ON "KoreNationGenesisParticipants" ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_KoreNationGenesisParticipants_GenesisContextId" ON "KoreNationGenesisParticipants" ("GenesisContextId");

CREATE TABLE IF NOT EXISTS "KoreNationGenesisIdempotencyCache" (
    "CacheKey"    character varying(500) NOT NULL,
    "ResultJson"  text                   NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KoreNationGenesisIdempotencyCache" PRIMARY KEY ("CacheKey")
);

-- ─────────────────────────────────────────────────────────────────────────────
-- KoreNet Connectivity Core
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "KoreNetNodes" (
    "NodeId"                  character varying(200) NOT NULL,
    "KoreId"                  character varying(200) NOT NULL,
    "DisplayName"             character varying(300) NOT NULL,
    "NodeType"                character varying(100) NOT NULL,
    "GenesisContextId"        character varying(200) NOT NULL,
    "State"                   character varying(50)  NOT NULL,
    "CertificateThumbprint"   character varying(500),
    "Endpoint"                character varying(500),
    "RegisteredAtUtc"         timestamp with time zone NOT NULL,
    "CertifiedAtUtc"          timestamp with time zone,
    "ActiveSinceUtc"          timestamp with time zone,
    "CreatedAtUtc"            timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KoreNetNodes" PRIMARY KEY ("NodeId")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNetNodes_KoreId" ON "KoreNetNodes" ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_KoreNetNodes_GenesisContextId" ON "KoreNetNodes" ("GenesisContextId");

CREATE TABLE IF NOT EXISTS "KoreNetSessions" (
    "SessionId"         character varying(200)  NOT NULL,
    "InitiatorNodeId"   character varying(200)  NOT NULL,
    "ResponderNodeId"   character varying(200)  NOT NULL,
    "CorrelationId"     character varying(200)  NOT NULL,
    "State"             character varying(50)   NOT NULL,
    "CreatedAtUtc"      timestamp with time zone NOT NULL,
    "ActiveSinceUtc"    timestamp with time zone,
    "TerminatedAtUtc"   timestamp with time zone,
    "TerminationReason" character varying(1000),
    CONSTRAINT "PK_KoreNetSessions" PRIMARY KEY ("SessionId")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNetSessions_InitiatorNodeId" ON "KoreNetSessions" ("InitiatorNodeId");
CREATE INDEX IF NOT EXISTS "IX_KoreNetSessions_CorrelationId" ON "KoreNetSessions" ("CorrelationId");

CREATE TABLE IF NOT EXISTS "KoreNetCorridors" (
    "CorridorId"        character varying(200) NOT NULL,
    "OriginNodeId"      character varying(200) NOT NULL,
    "DestinationNodeId" character varying(200) NOT NULL,
    "CorridorType"      character varying(200) NOT NULL,
    "GenesisContextId"  character varying(200) NOT NULL,
    "AuthorizedByKoreId" character varying(200) NOT NULL,
    "State"             character varying(50)  NOT NULL,
    "CreatedAtUtc"      timestamp with time zone NOT NULL,
    "ActiveSinceUtc"    timestamp with time zone,
    CONSTRAINT "PK_KoreNetCorridors" PRIMARY KEY ("CorridorId")
);
CREATE INDEX IF NOT EXISTS "IX_KoreNetCorridors_GenesisContextId" ON "KoreNetCorridors" ("GenesisContextId");

CREATE TABLE IF NOT EXISTS "KoreNetConnectivityIdempotencyCache" (
    "Id"          character varying(500) NOT NULL,
    "ServiceName" character varying(100) NOT NULL,
    "CacheKey"    character varying(300) NOT NULL,
    "CachedValue" character varying(200) NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KoreNetConnectivityIdempotencyCache" PRIMARY KEY ("Id")
);

-- ─────────────────────────────────────────────────────────────────────────────
-- Unified Audit Trail
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "UnifiedAuditEntries" (
    "AuditId"              character varying(100) NOT NULL,
    "BitcoinTxId"          character varying(200) NOT NULL DEFAULT '',
    "Uetr"                 character varying(200) NOT NULL DEFAULT '',
    "Amount"               double precision       NOT NULL,
    "Currency"             character varying(10)  NOT NULL DEFAULT '',
    "Timestamp"            timestamp with time zone NOT NULL,
    "UnifiedHash"          character varying(128) NOT NULL,
    "PreviousHash"         character varying(128) NOT NULL,
    "ChainHash"            character varying(128) NOT NULL,
    "BitcoinBlockHash"     character varying(200) NOT NULL DEFAULT '',
    "BitcoinConfirmations" integer                NOT NULL,
    "SwiftReference"       character varying(200) NOT NULL DEFAULT '',
    "SwiftStatus"          character varying(100) NOT NULL DEFAULT '',
    "SenderAccount"        character varying(200) NOT NULL DEFAULT '',
    "ReceiverAccount"      character varying(200) NOT NULL DEFAULT '',
    "BridgeDirection"      character varying(50)  NOT NULL DEFAULT '',
    "CreatedAt"            timestamp with time zone NOT NULL,
    "MetadataJson"         text                   NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_UnifiedAuditEntries" PRIMARY KEY ("AuditId")
);
CREATE INDEX IF NOT EXISTS "IX_UnifiedAuditEntries_CreatedAt" ON "UnifiedAuditEntries" ("CreatedAt");

-- ─────────────────────────────────────────────────────────────────────────────
-- Ledger Service
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "ShadowLedgerEntries" (
    "EntryId"           character varying(50)  NOT NULL,
    "KoreId"            character varying(50)  NOT NULL,
    "VaultId"           character varying(100) NOT NULL,
    "EntryType"         character varying(100) NOT NULL DEFAULT '',
    "Amount"            double precision       NOT NULL,
    "Currency"          character varying(10)  NOT NULL DEFAULT '',
    "Direction"         character varying(20)  NOT NULL DEFAULT '',
    "CreatedAt"         timestamp with time zone NOT NULL,
    "PreviousEntryHash" character varying(128),
    "EntryHash"         character varying(128) NOT NULL,
    "BalanceAfter"      double precision       NOT NULL,
    CONSTRAINT "PK_ShadowLedgerEntries" PRIMARY KEY ("EntryId")
);
CREATE INDEX IF NOT EXISTS "IX_ShadowLedgerEntries_KoreId" ON "ShadowLedgerEntries" ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_ShadowLedgerEntries_VaultId" ON "ShadowLedgerEntries" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_ShadowLedgerEntries_CreatedAt" ON "ShadowLedgerEntries" ("CreatedAt");

CREATE TABLE IF NOT EXISTS "LedgerFrozenKoreIds" (
    "KoreId"   character varying(50)  NOT NULL,
    "FrozenAt" timestamp with time zone NOT NULL,
    "Reason"   character varying(500) NOT NULL DEFAULT '',
    CONSTRAINT "PK_LedgerFrozenKoreIds" PRIMARY KEY ("KoreId")
);

-- ─────────────────────────────────────────────────────────────────────────────
-- SettlementTruth services
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS "TreasuryBypassRequests" (
    "RequestId"          character varying(50)  NOT NULL,
    "KoreId"             character varying(200) NOT NULL,
    "BankCode"           character varying(50)  NOT NULL DEFAULT '',
    "SourceVaultId"      character varying(200) NOT NULL DEFAULT '',
    "DestinationVaultId" character varying(200) NOT NULL DEFAULT '',
    "Amount"             numeric(18,4)          NOT NULL,
    "Currency"           character varying(10)  NOT NULL DEFAULT '',
    "Reason"             character varying(500) NOT NULL DEFAULT '',
    "Mode"               integer                NOT NULL,
    "RequestedAt"        timestamp without time zone NOT NULL,
    "RequestedBy"        character varying(200) NOT NULL DEFAULT '',
    "LickSignature"      character varying(500) NOT NULL DEFAULT '',
    CONSTRAINT "PK_TreasuryBypassRequests" PRIMARY KEY ("RequestId")
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryBypassRequests_KoreId" ON "TreasuryBypassRequests" ("KoreId");

CREATE TABLE IF NOT EXISTS "TreasuryBypassResults" (
    "ResultId"             character varying(50)  NOT NULL,
    "RequestId"            character varying(50)  NOT NULL,
    "Success"              boolean                NOT NULL,
    "ExecutedMode"         integer                NOT NULL,
    "BridgeTransactionId"  character varying(100) NOT NULL DEFAULT '',
    "AmountCredited"       numeric(18,4)          NOT NULL,
    "CreditedToVaultId"    character varying(200) NOT NULL DEFAULT '',
    "FormalPostingPending" boolean                NOT NULL,
    "ExecutedAt"           timestamp without time zone NOT NULL,
    "ExecutedBy"           character varying(200) NOT NULL DEFAULT '',
    "LickSignature"        character varying(500) NOT NULL DEFAULT '',
    "ErrorsJson"           text                   NOT NULL DEFAULT '[]',
    CONSTRAINT "PK_TreasuryBypassResults" PRIMARY KEY ("ResultId")
);
CREATE INDEX IF NOT EXISTS "IX_TreasuryBypassResults_RequestId" ON "TreasuryBypassResults" ("RequestId");

CREATE TABLE IF NOT EXISTS "PasaRailSyncStates" (
    "KoreId"             character varying(200) NOT NULL,
    "SyncId"             character varying(100) NOT NULL DEFAULT '',
    "Uetr"               character varying(100) NOT NULL DEFAULT '',
    "Rail"               integer                NOT NULL,
    "Amount"             numeric(18,4)          NOT NULL,
    "Currency"           character varying(10)  NOT NULL DEFAULT '',
    "SourceBank"         character varying(50)  NOT NULL DEFAULT '',
    "BeneficiaryBank"    character varying(50)  NOT NULL DEFAULT '',
    "BeneficiaryAccount" character varying(100) NOT NULL DEFAULT '',
    "BeneficiaryName"    character varying(200) NOT NULL DEFAULT '',
    "Status"             integer                NOT NULL,
    "CreatedAt"          timestamp without time zone NOT NULL,
    "CompletedAt"        timestamp without time zone,
    "StateJson"          text                   NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_PasaRailSyncStates" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "PasaRailCrossingStates" (
    "KoreId"             character varying(200) NOT NULL,
    "CrossingId"         character varying(100) NOT NULL DEFAULT '',
    "Uetr"               character varying(100) NOT NULL DEFAULT '',
    "Rail"               integer                NOT NULL,
    "Amount"             numeric(18,4)          NOT NULL,
    "Currency"           character varying(10)  NOT NULL DEFAULT '',
    "SourceBank"         character varying(50)  NOT NULL DEFAULT '',
    "SourceAccount"      character varying(100) NOT NULL DEFAULT '',
    "BeneficiaryBank"    character varying(50)  NOT NULL DEFAULT '',
    "BeneficiaryAccount" character varying(100) NOT NULL DEFAULT '',
    "BeneficiaryName"    character varying(200) NOT NULL DEFAULT '',
    "Status"             integer                NOT NULL,
    "RailReference"      character varying(200),
    "CreatedAt"          timestamp without time zone NOT NULL,
    "NodeDeskCrossedAt"  timestamp without time zone,
    "CompletedAt"        timestamp without time zone,
    "StateJson"          text                   NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_PasaRailCrossingStates" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "PasaBridgeSubmissionStates" (
    "SubmissionId"  character varying(100) NOT NULL,
    "KoreId"        character varying(200) NOT NULL,
    "Uetr"          character varying(100) NOT NULL DEFAULT '',
    "Rail"          character varying(20)  NOT NULL DEFAULT '',
    "Amount"        numeric(18,4)          NOT NULL,
    "Currency"      character varying(10)  NOT NULL DEFAULT '',
    "Status"        character varying(50)  NOT NULL DEFAULT '',
    "RailReference" character varying(200) NOT NULL DEFAULT '',
    "ErrorMessage"  character varying(1000) NOT NULL DEFAULT '',
    "CreatedAt"     timestamp without time zone NOT NULL,
    "CompletedAt"   timestamp without time zone,
    "DurationMs"    bigint                 NOT NULL,
    "StepsJson"     text                   NOT NULL DEFAULT '[]',
    CONSTRAINT "PK_PasaBridgeSubmissionStates" PRIMARY KEY ("SubmissionId")
);
CREATE INDEX IF NOT EXISTS "IX_PasaBridgeSubmissionStates_KoreId" ON "PasaBridgeSubmissionStates" ("KoreId");

CREATE TABLE IF NOT EXISTS "CreditLineGovernanceRules" (
    "KoreId"                   character varying(200) NOT NULL,
    "RuleId"                   character varying(50)  NOT NULL DEFAULT '',
    "RequiredSettlementStatus" integer                NOT NULL,
    "AccelerationWindowHours"  integer                NOT NULL,
    "Action"                   integer                NOT NULL,
    "BlockLongTermCredit"      boolean                NOT NULL,
    "AllowBridgeCreditOnly"    boolean                NOT NULL,
    "BridgeCreditTenor"        character varying(20)  NOT NULL DEFAULT '',
    "BridgeCreditFullySecured" boolean                NOT NULL,
    "AutoCancelOnPosting"      boolean                NOT NULL,
    "DebtKillStrategy"         character varying(100) NOT NULL DEFAULT '',
    "CreatedAt"                timestamp without time zone NOT NULL,
    "LickSignature"            character varying(500) NOT NULL DEFAULT '',
    CONSTRAINT "PK_CreditLineGovernanceRules" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "BridgeCreditApprovals" (
    "ApprovalId"         character varying(50)  NOT NULL,
    "KoreId"             character varying(200) NOT NULL,
    "Amount"             numeric(18,4)          NOT NULL,
    "Currency"           character varying(10)  NOT NULL DEFAULT '',
    "TenorHours"         integer                NOT NULL,
    "Tenor"              character varying(20)  NOT NULL DEFAULT '',
    "FullySecured"       boolean                NOT NULL,
    "AutoCancelOnPosting" boolean               NOT NULL,
    "IsActive"           boolean                NOT NULL,
    "ApprovedAt"         timestamp without time zone NOT NULL,
    "ExpiresAt"          timestamp without time zone NOT NULL,
    "CancelledAt"        timestamp without time zone,
    "CancellationReason" character varying(500),
    "LickSignature"      character varying(500) NOT NULL DEFAULT '',
    CONSTRAINT "PK_BridgeCreditApprovals" PRIMARY KEY ("ApprovalId")
);
CREATE INDEX IF NOT EXISTS "IX_BridgeCreditApprovals_KoreId" ON "BridgeCreditApprovals" ("KoreId");

CREATE TABLE IF NOT EXISTS "SettlementProvenTimes" (
    "KoreId"   character varying(200) NOT NULL,
    "ProvenAt" timestamp without time zone NOT NULL,
    CONSTRAINT "PK_SettlementProvenTimes" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "AfricanRailCrossingStates" (
    "KoreId"              character varying(200) NOT NULL,
    "CrossingId"          character varying(100) NOT NULL DEFAULT '',
    "Uetr"                character varying(100) NOT NULL DEFAULT '',
    "Rail"                integer                NOT NULL,
    "Amount"              numeric(18,4)          NOT NULL,
    "Currency"            character varying(10)  NOT NULL DEFAULT '',
    "SourceCountry"       character varying(10)  NOT NULL DEFAULT '',
    "SourceBank"          character varying(50)  NOT NULL DEFAULT '',
    "SourceAccount"       character varying(100) NOT NULL DEFAULT '',
    "BeneficiaryCountry"  character varying(10)  NOT NULL DEFAULT '',
    "BeneficiaryBank"     character varying(50)  NOT NULL DEFAULT '',
    "BeneficiaryAccount"  character varying(100) NOT NULL DEFAULT '',
    "BeneficiaryName"     character varying(200) NOT NULL DEFAULT '',
    "Status"              integer                NOT NULL,
    "RailReference"       character varying(200),
    "CreatedAt"           timestamp without time zone NOT NULL,
    "UpdatedAt"           timestamp without time zone,
    "NodeDeskCrossedAt"   timestamp without time zone,
    "CompletedAt"         timestamp without time zone,
    "StateJson"           text                   NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_AfricanRailCrossingStates" PRIMARY KEY ("KoreId")
);

CREATE TABLE IF NOT EXISTS "GatewayOverrides" (
    "Rail"    character varying(50)  NOT NULL,
    "Url"     character varying(500) NOT NULL,
    "Method"  character varying(100) NOT NULL DEFAULT '',
    "SetAt"   timestamp without time zone NOT NULL,
    CONSTRAINT "PK_GatewayOverrides" PRIMARY KEY ("Rail")
);

-- ─────────────────────────────────────────────────────────────────────────────
-- Register in EF Core migrations history
-- ─────────────────────────────────────────────────────────────────────────────

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260508000001_AddAllInMemoryToEFPersistence', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;

COMMIT;
