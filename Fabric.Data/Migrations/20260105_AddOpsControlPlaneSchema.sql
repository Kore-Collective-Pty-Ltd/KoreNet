-- KoreNet Ops Control Plane Schema Migration
-- Generated: 2026-01-05
-- Description: Creates the ops schema and 14 tables for the Ops Control Plane
-- Per KoreNet Ops Control Plane specification (Sections A-O)

-- Create ops schema if not exists
CREATE SCHEMA IF NOT EXISTS ops;

-- =====================================================
-- TXN_STATE - Transaction State Machine (16 canonical states)
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.txn_state (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "KoreId" VARCHAR(50) NOT NULL,
    "CorrelationId" VARCHAR(100),
    "CurrentState" VARCHAR(50) NOT NULL DEFAULT 'CREATED',
    "PreviousState" VARCHAR(50),
    "TransactionId" VARCHAR(100),
    "ProviderId" VARCHAR(50),
    "BankCode" VARCHAR(20),
    "Uetr" VARCHAR(50),
    "BeneficiaryId" VARCHAR(100),
    "SourceVaultId" VARCHAR(50),
    "TargetVaultId" VARCHAR(50),
    "Amount" DECIMAL(18,4),
    "Currency" VARCHAR(10),
    "CaseId" VARCHAR(100),
    "FreezeId" VARCHAR(100),
    "SlaBreached" BOOLEAN NOT NULL DEFAULT FALSE,
    "SlaDeadlineUtc" TIMESTAMPTZ,
    "EscalationLevel" INTEGER NOT NULL DEFAULT 0,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "RowVersion" BYTEA,
    CONSTRAINT "CK_txn_state_valid_state" CHECK ("CurrentState" IN (
        'CREATED', 'SENT', 'PROVIDER_ACKED', 'PROVIDER_NACKED',
        'BANK_SIGNAL_PENDING', 'BANK_CREDIT_OBSERVED', 'BANK_DEBIT_OBSERVED',
        'STATEMENT_CONFIRMED', 'INTERNAL_POSTED', 'RECONCILED',
        'MISMATCH', 'ESCALATED', 'FROZEN', 'KILL_SWITCHED', 'RESOLVED', 'CLOSED'
    ))
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_txn_state_KoreId" ON ops.txn_state ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_CorrelationId" ON ops.txn_state ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_CurrentState" ON ops.txn_state ("CurrentState");
CREATE INDEX IF NOT EXISTS "IX_txn_state_TransactionId" ON ops.txn_state ("TransactionId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_ProviderId" ON ops.txn_state ("ProviderId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_BankCode" ON ops.txn_state ("BankCode");
CREATE INDEX IF NOT EXISTS "IX_txn_state_Uetr" ON ops.txn_state ("Uetr");
CREATE INDEX IF NOT EXISTS "IX_txn_state_BeneficiaryId" ON ops.txn_state ("BeneficiaryId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_SourceVaultId" ON ops.txn_state ("SourceVaultId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_CaseId" ON ops.txn_state ("CaseId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_FreezeId" ON ops.txn_state ("FreezeId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_SlaBreached" ON ops.txn_state ("SlaBreached");
CREATE INDEX IF NOT EXISTS "IX_txn_state_CreatedAt" ON ops.txn_state ("CreatedAt");
CREATE INDEX IF NOT EXISTS "IX_txn_state_CurrentState_SlaBreached" ON ops.txn_state ("CurrentState", "SlaBreached");
CREATE INDEX IF NOT EXISTS "IX_txn_state_BankCode_CurrentState" ON ops.txn_state ("BankCode", "CurrentState");
CREATE INDEX IF NOT EXISTS "IX_txn_state_ProviderId_CurrentState" ON ops.txn_state ("ProviderId", "CurrentState");

-- =====================================================
-- TXN_STATE_HISTORY - State Transition Audit Trail
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.txn_state_history (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "TxnStateId" UUID NOT NULL REFERENCES ops.txn_state("Id") ON DELETE CASCADE,
    "KoreId" VARCHAR(50) NOT NULL,
    "CorrelationId" VARCHAR(100),
    "FromState" VARCHAR(50) NOT NULL,
    "ToState" VARCHAR(50) NOT NULL,
    "TriggerEventType" VARCHAR(100),
    "TriggerEventId" VARCHAR(100),
    "TransitionAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "IsValidTransition" BOOLEAN NOT NULL DEFAULT TRUE,
    "RejectionReason" TEXT,
    "RuleId" UUID,
    "ActorId" VARCHAR(100),
    "ActorType" VARCHAR(50),
    "SnapshotJson" JSONB,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS "IX_txn_state_history_TxnStateId" ON ops.txn_state_history ("TxnStateId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_KoreId" ON ops.txn_state_history ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_CorrelationId" ON ops.txn_state_history ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_FromState" ON ops.txn_state_history ("FromState");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_ToState" ON ops.txn_state_history ("ToState");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_TriggerEventType" ON ops.txn_state_history ("TriggerEventType");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_TransitionAt" ON ops.txn_state_history ("TransitionAt");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_IsValidTransition" ON ops.txn_state_history ("IsValidTransition");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_RuleId" ON ops.txn_state_history ("RuleId");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_KoreId_TransitionAt" ON ops.txn_state_history ("KoreId", "TransitionAt");
CREATE INDEX IF NOT EXISTS "IX_txn_state_history_TxnStateId_TransitionAt" ON ops.txn_state_history ("TxnStateId", "TransitionAt");

-- =====================================================
-- EVENT_INBOX - Inbound Event Processing Queue
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.event_inbox (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "EventId" VARCHAR(100) NOT NULL,
    "EventType" VARCHAR(100) NOT NULL,
    "EventVersion" VARCHAR(20) NOT NULL DEFAULT '1.0',
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "Source" VARCHAR(200),
    "Severity" VARCHAR(20) NOT NULL DEFAULT 'INFO',
    "Status" VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    "PayloadJson" JSONB NOT NULL,
    "MetadataJson" JSONB,
    "ReceivedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "ProcessedAt" TIMESTAMPTZ,
    "ProcessingError" TEXT,
    "RetryCount" INTEGER NOT NULL DEFAULT 0,
    "MaxRetries" INTEGER NOT NULL DEFAULT 3,
    "NextRetryAt" TIMESTAMPTZ,
    "DeadLettered" BOOLEAN NOT NULL DEFAULT FALSE,
    "DeadLetteredAt" TIMESTAMPTZ,
    "DeadLetterReason" TEXT,
    "IdempotencyKey" VARCHAR(200),
    "RowVersion" BYTEA,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_event_inbox_EventId" ON ops.event_inbox ("EventId");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_EventType" ON ops.event_inbox ("EventType");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_KoreId" ON ops.event_inbox ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_CorrelationId" ON ops.event_inbox ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_Status" ON ops.event_inbox ("Status");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_ReceivedAt" ON ops.event_inbox ("ReceivedAt");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_ProcessedAt" ON ops.event_inbox ("ProcessedAt");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_DeadLettered" ON ops.event_inbox ("DeadLettered");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_NextRetryAt" ON ops.event_inbox ("NextRetryAt");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_IdempotencyKey" ON ops.event_inbox ("IdempotencyKey");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_Status_NextRetryAt" ON ops.event_inbox ("Status", "NextRetryAt");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_EventType_KoreId" ON ops.event_inbox ("EventType", "KoreId");
CREATE INDEX IF NOT EXISTS "IX_event_inbox_KoreId_ReceivedAt" ON ops.event_inbox ("KoreId", "ReceivedAt");

-- =====================================================
-- EVENT_DEDUPE - Event Deduplication Registry
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.event_dedupe (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "EventId" VARCHAR(100) NOT NULL,
    "EventType" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "DedupeHash" VARCHAR(128) NOT NULL,
    "IdempotencyKey" VARCHAR(200),
    "FirstSeenAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "LastSeenAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "SeenCount" INTEGER NOT NULL DEFAULT 1,
    "ExpiresAt" TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '7 days'),
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS "IX_event_dedupe_EventId" ON ops.event_dedupe ("EventId");
CREATE UNIQUE INDEX IF NOT EXISTS "IX_event_dedupe_DedupeHash" ON ops.event_dedupe ("DedupeHash");
CREATE INDEX IF NOT EXISTS "IX_event_dedupe_IdempotencyKey" ON ops.event_dedupe ("IdempotencyKey");
CREATE INDEX IF NOT EXISTS "IX_event_dedupe_FirstSeenAt" ON ops.event_dedupe ("FirstSeenAt");
CREATE INDEX IF NOT EXISTS "IX_event_dedupe_ExpiresAt" ON ops.event_dedupe ("ExpiresAt");
CREATE INDEX IF NOT EXISTS "IX_event_dedupe_EventType_KoreId_CorrelationId" ON ops.event_dedupe ("EventType", "KoreId", "CorrelationId");

-- =====================================================
-- BANK_PROFILE - Bank Configuration (FNB, ABSA, NEDBANK, INVESTEC)
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.bank_profile (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "BankCode" VARCHAR(20) NOT NULL,
    "BankName" VARCHAR(200) NOT NULL,
    "SwiftBic" VARCHAR(11),
    "CountryCode" VARCHAR(3) NOT NULL DEFAULT 'ZA',
    "FeedType" VARCHAR(50) NOT NULL DEFAULT 'MT940',
    "FeedSource" VARCHAR(50) NOT NULL DEFAULT 'SFTP',
    "FeedEndpoint" VARCHAR(500),
    "FeedCredentialsKeyVaultRef" VARCHAR(200),
    "FeedPollingIntervalMinutes" INTEGER NOT NULL DEFAULT 15,
    "FeedTimezone" VARCHAR(50) NOT NULL DEFAULT 'Africa/Johannesburg',
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "SlaProviderAckMinutes" INTEGER NOT NULL DEFAULT 15,
    "SlaBankCreditMinutes" INTEGER NOT NULL DEFAULT 240,
    "SlaStatementMinutes" INTEGER NOT NULL DEFAULT 1440,
    "SlaResolutionMinutes" INTEGER NOT NULL DEFAULT 4320,
    "CorrelationOrderJson" JSONB,
    "ParsingRegexJson" JSONB,
    "EscalationMatrixJson" JSONB,
    "CircuitBreakerEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "CircuitBreakerFailureThreshold" INTEGER NOT NULL DEFAULT 5,
    "CircuitBreakerRecoveryTimeoutSeconds" INTEGER NOT NULL DEFAULT 60,
    "CircuitBreakerState" VARCHAR(20) NOT NULL DEFAULT 'CLOSED',
    "CircuitBreakerFailureCount" INTEGER NOT NULL DEFAULT 0,
    "CircuitBreakerLastFailureAt" TIMESTAMPTZ,
    "MaxTransactionAmount" DECIMAL(18,4),
    "DailyLimit" DECIMAL(18,4),
    "SupportedCurrenciesJson" JSONB,
    "NotificationChannelsJson" JSONB,
    "ContactEmail" VARCHAR(200),
    "ContactPhone" VARCHAR(50),
    "OperationsHoursJson" JSONB,
    "HolidayCalendarJson" JSONB,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "CreatedBy" VARCHAR(100),
    "UpdatedAt" TIMESTAMPTZ,
    "UpdatedBy" VARCHAR(100),
    "RowVersion" BYTEA
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_bank_profile_BankCode" ON ops.bank_profile ("BankCode");
CREATE INDEX IF NOT EXISTS "IX_bank_profile_SwiftBic" ON ops.bank_profile ("SwiftBic");
CREATE INDEX IF NOT EXISTS "IX_bank_profile_IsActive" ON ops.bank_profile ("IsActive");
CREATE INDEX IF NOT EXISTS "IX_bank_profile_FeedType" ON ops.bank_profile ("FeedType");
CREATE INDEX IF NOT EXISTS "IX_bank_profile_BankCode_IsActive" ON ops.bank_profile ("BankCode", "IsActive");

-- =====================================================
-- BANK_FEED_CURSOR - Bank Feed Polling State
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.bank_feed_cursor (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "BankProfileId" UUID NOT NULL REFERENCES ops.bank_profile("Id") ON DELETE RESTRICT,
    "BankCode" VARCHAR(20) NOT NULL,
    "AccountNumber" VARCHAR(50) NOT NULL,
    "AccountName" VARCHAR(200),
    "Currency" VARCHAR(10) NOT NULL DEFAULT 'ZAR',
    "LastStatementId" VARCHAR(100),
    "LastStatementDate" DATE,
    "LastSequenceNumber" BIGINT,
    "LastClosingBalance" DECIMAL(18,4),
    "LastPollAt" TIMESTAMPTZ,
    "LastSuccessAt" TIMESTAMPTZ,
    "LastErrorAt" TIMESTAMPTZ,
    "LastError" TEXT,
    "ConsecutiveErrors" INTEGER NOT NULL DEFAULT 0,
    "IsPaused" BOOLEAN NOT NULL DEFAULT FALSE,
    "PausedReason" TEXT,
    "PausedAt" TIMESTAMPTZ,
    "CursorMetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "RowVersion" BYTEA
);

CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_BankProfileId" ON ops.bank_feed_cursor ("BankProfileId");
CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_BankCode" ON ops.bank_feed_cursor ("BankCode");
CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_AccountNumber" ON ops.bank_feed_cursor ("AccountNumber");
CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_LastPollAt" ON ops.bank_feed_cursor ("LastPollAt");
CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_IsPaused" ON ops.bank_feed_cursor ("IsPaused");
CREATE UNIQUE INDEX IF NOT EXISTS "IX_bank_feed_cursor_BankCode_AccountNumber" ON ops.bank_feed_cursor ("BankCode", "AccountNumber");
CREATE INDEX IF NOT EXISTS "IX_bank_feed_cursor_BankProfileId_AccountNumber" ON ops.bank_feed_cursor ("BankProfileId", "AccountNumber");

-- =====================================================
-- SENTINEL_RULE - Configurable Sentinel Rules
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.sentinel_rule (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "RuleCode" VARCHAR(100) NOT NULL,
    "RuleName" VARCHAR(200) NOT NULL,
    "Description" TEXT,
    "RuleCategory" VARCHAR(50) NOT NULL DEFAULT 'GENERAL',
    "RuleType" VARCHAR(50) NOT NULL DEFAULT 'CONDITION',
    "TriggerEventTypesJson" JSONB,
    "ConditionExpression" TEXT,
    "ConditionParametersJson" JSONB,
    "ActionType" VARCHAR(50) NOT NULL,
    "ActionParametersJson" JSONB,
    "BankCodesJson" JSONB,
    "ProviderIdsJson" JSONB,
    "CurrenciesJson" JSONB,
    "MinAmount" DECIMAL(18,4),
    "MaxAmount" DECIMAL(18,4),
    "RequiresApproval" BOOLEAN NOT NULL DEFAULT FALSE,
    "ApprovalRolesJson" JSONB,
    "NotificationChannelsJson" JSONB,
    "IsEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "Priority" INTEGER NOT NULL DEFAULT 100,
    "EffectiveFrom" TIMESTAMPTZ,
    "EffectiveUntil" TIMESTAMPTZ,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "CreatedBy" VARCHAR(100),
    "UpdatedAt" TIMESTAMPTZ,
    "UpdatedBy" VARCHAR(100),
    "RowVersion" BYTEA
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_sentinel_rule_RuleCode" ON ops.sentinel_rule ("RuleCode");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_RuleCategory" ON ops.sentinel_rule ("RuleCategory");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_RuleType" ON ops.sentinel_rule ("RuleType");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_ActionType" ON ops.sentinel_rule ("ActionType");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_IsEnabled" ON ops.sentinel_rule ("IsEnabled");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_Priority" ON ops.sentinel_rule ("Priority");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_EffectiveFrom" ON ops.sentinel_rule ("EffectiveFrom");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_EffectiveUntil" ON ops.sentinel_rule ("EffectiveUntil");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_IsEnabled_Priority" ON ops.sentinel_rule ("IsEnabled", "Priority");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_RuleCategory_IsEnabled" ON ops.sentinel_rule ("RuleCategory", "IsEnabled");

-- =====================================================
-- SENTINEL_RULE_EXECUTION - Rule Execution Audit
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.sentinel_rule_execution (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "RuleId" UUID NOT NULL REFERENCES ops.sentinel_rule("Id") ON DELETE RESTRICT,
    "RuleCode" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "TxnStateId" UUID REFERENCES ops.txn_state("Id") ON DELETE SET NULL,
    "TriggerEventId" VARCHAR(100),
    "TriggerEventType" VARCHAR(100),
    "EvaluatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "ConditionMet" BOOLEAN NOT NULL,
    "ConditionEvaluationJson" JSONB,
    "ActionExecuted" BOOLEAN NOT NULL DEFAULT FALSE,
    "ActionOutputJson" JSONB,
    "ActionError" TEXT,
    "NotificationsSentJson" JSONB,
    "CreatedCaseId" VARCHAR(100),
    "CreatedFreezeId" VARCHAR(100),
    "ExecutionDurationMs" INTEGER,
    "ExecutionContextJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_RuleId" ON ops.sentinel_rule_execution ("RuleId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_RuleCode" ON ops.sentinel_rule_execution ("RuleCode");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_KoreId" ON ops.sentinel_rule_execution ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_CorrelationId" ON ops.sentinel_rule_execution ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_TxnStateId" ON ops.sentinel_rule_execution ("TxnStateId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_TriggerEventId" ON ops.sentinel_rule_execution ("TriggerEventId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_EvaluatedAt" ON ops.sentinel_rule_execution ("EvaluatedAt");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_ConditionMet" ON ops.sentinel_rule_execution ("ConditionMet");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_ActionExecuted" ON ops.sentinel_rule_execution ("ActionExecuted");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_CreatedCaseId" ON ops.sentinel_rule_execution ("CreatedCaseId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_CreatedFreezeId" ON ops.sentinel_rule_execution ("CreatedFreezeId");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_RuleId_EvaluatedAt" ON ops.sentinel_rule_execution ("RuleId", "EvaluatedAt");
CREATE INDEX IF NOT EXISTS "IX_sentinel_rule_execution_KoreId_EvaluatedAt" ON ops.sentinel_rule_execution ("KoreId", "EvaluatedAt");

-- =====================================================
-- APPROVAL_REQUEST - Approval Workflow Requests
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.approval_request (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "ApprovalRequestId" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "TransactionId" VARCHAR(100),
    "CaseId" VARCHAR(100),
    "FreezeId" VARCHAR(100),
    "ApprovalType" VARCHAR(50) NOT NULL,
    "Status" VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    "Title" VARCHAR(500) NOT NULL,
    "Description" TEXT,
    "Amount" DECIMAL(18,4),
    "Currency" VARCHAR(10),
    "BankCode" VARCHAR(20),
    "ProviderId" VARCHAR(50),
    "ApprovalChainJson" JSONB,
    "CurrentStepNumber" INTEGER NOT NULL DEFAULT 1,
    "TotalSteps" INTEGER NOT NULL DEFAULT 1,
    "RequestedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "RequestedByUserId" VARCHAR(100),
    "RequestedByUserName" VARCHAR(200),
    "ExpiresAt" TIMESTAMPTZ,
    "CompletedAt" TIMESTAMPTZ,
    "FinalDecision" VARCHAR(50),
    "FinalDecisionReason" TEXT,
    "Priority" VARCHAR(20) NOT NULL DEFAULT 'NORMAL',
    "ContextJson" JSONB,
    "SupportingDocumentsJson" JSONB,
    "ResubmitRequirementsJson" JSONB,
    "ConditionsJson" JSONB,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "RowVersion" BYTEA
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_approval_request_ApprovalRequestId" ON ops.approval_request ("ApprovalRequestId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_KoreId" ON ops.approval_request ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_CorrelationId" ON ops.approval_request ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_TransactionId" ON ops.approval_request ("TransactionId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_CaseId" ON ops.approval_request ("CaseId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_FreezeId" ON ops.approval_request ("FreezeId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_ApprovalType" ON ops.approval_request ("ApprovalType");
CREATE INDEX IF NOT EXISTS "IX_approval_request_Status" ON ops.approval_request ("Status");
CREATE INDEX IF NOT EXISTS "IX_approval_request_RequestedAt" ON ops.approval_request ("RequestedAt");
CREATE INDEX IF NOT EXISTS "IX_approval_request_ExpiresAt" ON ops.approval_request ("ExpiresAt");
CREATE INDEX IF NOT EXISTS "IX_approval_request_Priority" ON ops.approval_request ("Priority");
CREATE INDEX IF NOT EXISTS "IX_approval_request_RequestedByUserId" ON ops.approval_request ("RequestedByUserId");
CREATE INDEX IF NOT EXISTS "IX_approval_request_Status_ExpiresAt" ON ops.approval_request ("Status", "ExpiresAt");
CREATE INDEX IF NOT EXISTS "IX_approval_request_ApprovalType_Status" ON ops.approval_request ("ApprovalType", "Status");

-- =====================================================
-- APPROVAL_STEP - Individual Approval Steps
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.approval_step (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "ApprovalRequestId" UUID NOT NULL REFERENCES ops.approval_request("Id") ON DELETE CASCADE,
    "StepNumber" INTEGER NOT NULL,
    "RequiredRole" VARCHAR(100) NOT NULL,
    "RequiredUserId" VARCHAR(100),
    "Status" VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    "ApproverUserId" VARCHAR(100),
    "ApproverUserName" VARCHAR(200),
    "Decision" VARCHAR(50),
    "DecisionReason" TEXT,
    "ProcessedAt" TIMESTAMPTZ,
    "DueAt" TIMESTAMPTZ,
    "ReminderSentAt" TIMESTAMPTZ,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS "IX_approval_step_ApprovalRequestId" ON ops.approval_step ("ApprovalRequestId");
CREATE INDEX IF NOT EXISTS "IX_approval_step_RequiredRole" ON ops.approval_step ("RequiredRole");
CREATE INDEX IF NOT EXISTS "IX_approval_step_Status" ON ops.approval_step ("Status");
CREATE INDEX IF NOT EXISTS "IX_approval_step_ApproverUserId" ON ops.approval_step ("ApproverUserId");
CREATE INDEX IF NOT EXISTS "IX_approval_step_ProcessedAt" ON ops.approval_step ("ProcessedAt");
CREATE UNIQUE INDEX IF NOT EXISTS "IX_approval_step_ApprovalRequestId_StepNumber" ON ops.approval_step ("ApprovalRequestId", "StepNumber");
CREATE INDEX IF NOT EXISTS "IX_approval_step_RequiredRole_Status" ON ops.approval_step ("RequiredRole", "Status");

-- =====================================================
-- APPROVAL_AUDIT_HASH - Immutable Approval Audit Trail
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.approval_audit_hash (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "ApprovalRequestId" UUID NOT NULL REFERENCES ops.approval_request("Id") ON DELETE CASCADE,
    "ApprovalStepId" UUID REFERENCES ops.approval_step("Id") ON DELETE SET NULL,
    "SequenceNumber" INTEGER NOT NULL,
    "ActionType" VARCHAR(50) NOT NULL,
    "ActorUserId" VARCHAR(100),
    "ActorUserName" VARCHAR(200),
    "ActionTimestamp" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "DataSnapshotJson" JSONB NOT NULL,
    "PreviousHash" VARCHAR(128),
    "CurrentHash" VARCHAR(128) NOT NULL,
    "ChainHash" VARCHAR(128) NOT NULL,
    "BlockchainAnchorTx" VARCHAR(200),
    "BlockchainAnchorAt" TIMESTAMPTZ,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS "IX_approval_audit_hash_ApprovalRequestId" ON ops.approval_audit_hash ("ApprovalRequestId");
CREATE INDEX IF NOT EXISTS "IX_approval_audit_hash_ApprovalStepId" ON ops.approval_audit_hash ("ApprovalStepId");
CREATE INDEX IF NOT EXISTS "IX_approval_audit_hash_ChainHash" ON ops.approval_audit_hash ("ChainHash");
CREATE INDEX IF NOT EXISTS "IX_approval_audit_hash_ActionTimestamp" ON ops.approval_audit_hash ("ActionTimestamp");
CREATE INDEX IF NOT EXISTS "IX_approval_audit_hash_BlockchainAnchorTx" ON ops.approval_audit_hash ("BlockchainAnchorTx");
CREATE UNIQUE INDEX IF NOT EXISTS "IX_approval_audit_hash_ApprovalRequestId_SequenceNumber" ON ops.approval_audit_hash ("ApprovalRequestId", "SequenceNumber");

-- =====================================================
-- EVIDENCE_PACK - Evidence Package Storage
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.evidence_pack (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "EvidencePackId" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "TransactionId" VARCHAR(100),
    "CaseId" VARCHAR(100),
    "FreezeId" VARCHAR(100),
    "MismatchId" VARCHAR(100),
    "PackType" VARCHAR(50) NOT NULL,
    "PackHash" VARCHAR(128) NOT NULL,
    "BlobStorageUrl" VARCHAR(1000),
    "BlobContainerName" VARCHAR(200),
    "BlobFileName" VARCHAR(500),
    "FileSizeBytes" BIGINT,
    "ContentsManifestJson" JSONB,
    "AuthorizedUsersJson" JSONB,
    "AccessLogJson" JSONB,
    "LegalHold" BOOLEAN NOT NULL DEFAULT FALSE,
    "LegalHoldReason" TEXT,
    "LegalHoldAt" TIMESTAMPTZ,
    "RetentionDays" INTEGER NOT NULL DEFAULT 2555,
    "ExpiresAt" TIMESTAMPTZ,
    "BlockchainAnchorTx" VARCHAR(200),
    "BlockchainAnchorAt" TIMESTAMPTZ,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "CreatedBy" VARCHAR(100),
    "RowVersion" BYTEA
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_evidence_pack_EvidencePackId" ON ops.evidence_pack ("EvidencePackId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_KoreId" ON ops.evidence_pack ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_CorrelationId" ON ops.evidence_pack ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_TransactionId" ON ops.evidence_pack ("TransactionId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_CaseId" ON ops.evidence_pack ("CaseId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_FreezeId" ON ops.evidence_pack ("FreezeId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_MismatchId" ON ops.evidence_pack ("MismatchId");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_PackType" ON ops.evidence_pack ("PackType");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_PackHash" ON ops.evidence_pack ("PackHash");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_CreatedAt" ON ops.evidence_pack ("CreatedAt");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_LegalHold" ON ops.evidence_pack ("LegalHold");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_ExpiresAt" ON ops.evidence_pack ("ExpiresAt");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_BlockchainAnchorTx" ON ops.evidence_pack ("BlockchainAnchorTx");
CREATE INDEX IF NOT EXISTS "IX_evidence_pack_PackType_CreatedAt" ON ops.evidence_pack ("PackType", "CreatedAt");

-- =====================================================
-- NOTIFICATION_OUTBOX - Notification Queue
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.notification_outbox (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "NotificationId" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "CaseId" VARCHAR(100),
    "ApprovalRequestId" VARCHAR(100),
    "NotificationType" VARCHAR(50) NOT NULL,
    "Channel" VARCHAR(50) NOT NULL,
    "Recipient" VARCHAR(500) NOT NULL,
    "Subject" VARCHAR(500),
    "BodyTemplate" TEXT,
    "TemplateDataJson" JSONB,
    "Status" VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    "Priority" VARCHAR(20) NOT NULL DEFAULT 'NORMAL',
    "ScheduledAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "SentAt" TIMESTAMPTZ,
    "DeliveredAt" TIMESTAMPTZ,
    "FailedAt" TIMESTAMPTZ,
    "FailureReason" TEXT,
    "RetryCount" INTEGER NOT NULL DEFAULT 0,
    "MaxRetries" INTEGER NOT NULL DEFAULT 3,
    "NextRetryAt" TIMESTAMPTZ,
    "ExternalMessageId" VARCHAR(200),
    "ExternalResponseJson" JSONB,
    "AttachmentsJson" JSONB,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "RowVersion" BYTEA
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_notification_outbox_NotificationId" ON ops.notification_outbox ("NotificationId");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_KoreId" ON ops.notification_outbox ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_CorrelationId" ON ops.notification_outbox ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_CaseId" ON ops.notification_outbox ("CaseId");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_ApprovalRequestId" ON ops.notification_outbox ("ApprovalRequestId");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_NotificationType" ON ops.notification_outbox ("NotificationType");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Channel" ON ops.notification_outbox ("Channel");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Status" ON ops.notification_outbox ("Status");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Priority" ON ops.notification_outbox ("Priority");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_ScheduledAt" ON ops.notification_outbox ("ScheduledAt");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_SentAt" ON ops.notification_outbox ("SentAt");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_NextRetryAt" ON ops.notification_outbox ("NextRetryAt");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Status_ScheduledAt" ON ops.notification_outbox ("Status", "ScheduledAt");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Status_NextRetryAt" ON ops.notification_outbox ("Status", "NextRetryAt");
CREATE INDEX IF NOT EXISTS "IX_notification_outbox_Channel_Status" ON ops.notification_outbox ("Channel", "Status");

-- =====================================================
-- ESCALATION_RECORD - Escalation History
-- =====================================================
CREATE TABLE IF NOT EXISTS ops.escalation_record (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "EscalationId" VARCHAR(100) NOT NULL,
    "KoreId" VARCHAR(50),
    "CorrelationId" VARCHAR(100),
    "TxnStateId" UUID REFERENCES ops.txn_state("Id") ON DELETE SET NULL,
    "CaseId" VARCHAR(100),
    "EscalationType" VARCHAR(50) NOT NULL,
    "EscalationCategory" VARCHAR(50),
    "EscalatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "PreviousLevel" INTEGER NOT NULL DEFAULT 0,
    "NewLevel" INTEGER NOT NULL,
    "TriggerReason" TEXT NOT NULL,
    "TriggerRuleId" UUID,
    "TriggerEventId" VARCHAR(100),
    "SlaBreached" BOOLEAN NOT NULL DEFAULT FALSE,
    "SlaType" VARCHAR(50),
    "SlaDeadlineUtc" TIMESTAMPTZ,
    "SlaBreachMinutes" INTEGER,
    "BankCode" VARCHAR(20),
    "ProviderId" VARCHAR(50),
    "Amount" DECIMAL(18,4),
    "Currency" VARCHAR(10),
    "NotificationsSentJson" JSONB,
    "ActionsTakenJson" JSONB,
    "AssignedToUserId" VARCHAR(100),
    "AssignedToTeam" VARCHAR(100),
    "Resolved" BOOLEAN NOT NULL DEFAULT FALSE,
    "ResolvedAt" TIMESTAMPTZ,
    "ResolvedByUserId" VARCHAR(100),
    "ResolutionNotes" TEXT,
    "ContextSnapshotJson" JSONB,
    "MetadataJson" JSONB,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_escalation_record_EscalationId" ON ops.escalation_record ("EscalationId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_KoreId" ON ops.escalation_record ("KoreId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_CorrelationId" ON ops.escalation_record ("CorrelationId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_TxnStateId" ON ops.escalation_record ("TxnStateId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_CaseId" ON ops.escalation_record ("CaseId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_EscalationType" ON ops.escalation_record ("EscalationType");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_EscalationCategory" ON ops.escalation_record ("EscalationCategory");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_EscalatedAt" ON ops.escalation_record ("EscalatedAt");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_NewLevel" ON ops.escalation_record ("NewLevel");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_Resolved" ON ops.escalation_record ("Resolved");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_SlaBreached" ON ops.escalation_record ("SlaBreached");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_BankCode" ON ops.escalation_record ("BankCode");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_ProviderId" ON ops.escalation_record ("ProviderId");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_EscalationType_EscalatedAt" ON ops.escalation_record ("EscalationType", "EscalatedAt");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_Resolved_EscalatedAt" ON ops.escalation_record ("Resolved", "EscalatedAt");
CREATE INDEX IF NOT EXISTS "IX_escalation_record_NewLevel_Resolved" ON ops.escalation_record ("NewLevel", "Resolved");

-- =====================================================
-- SEED DATA: Bank Profiles (FNB, ABSA, NEDBANK, INVESTEC)
-- =====================================================
INSERT INTO ops.bank_profile (
    "Id", "BankCode", "BankName", "SwiftBic", "CountryCode", "FeedType", "FeedSource",
    "FeedEndpoint", "FeedCredentialsKeyVaultRef", "FeedPollingIntervalMinutes", "FeedTimezone",
    "IsActive", "SlaProviderAckMinutes", "SlaBankCreditMinutes", "SlaStatementMinutes", "SlaResolutionMinutes",
    "CorrelationOrderJson", "ParsingRegexJson", "EscalationMatrixJson",
    "CircuitBreakerEnabled", "CircuitBreakerFailureThreshold", "CircuitBreakerRecoveryTimeoutSeconds",
    "CircuitBreakerState", "CircuitBreakerFailureCount",
    "MaxTransactionAmount", "DailyLimit", "SupportedCurrenciesJson", "NotificationChannelsJson",
    "ContactEmail", "ContactPhone", "OperationsHoursJson", "HolidayCalendarJson", "CreatedBy"
) VALUES
-- FNB
('11111111-1111-1111-1111-111111111111', 'FNB', 'First National Bank', 'FIRNZAJJ', 'ZA', 'MT940', 'SFTP',
 'sftp.fnb.co.za', 'fnb-sftp-credentials', 15, 'Africa/Johannesburg',
 TRUE, 15, 240, 1440, 4320,
 '["reference", "uetr", "endToEndId"]',
 '{"transactionRef": "^:61:(\\d{6})(\\d{4})?(C|D|RC|RD)([A-Z]{3})([\\d,]+)([A-Z]{4})(.*)$", "statementRef": "^:20:(.+)$", "accountId": "^:25:(.+)$"}',
 '{"L1": {"role": "ops-fnb", "channels": ["teams"], "timeoutMinutes": 60}, "L2": {"role": "ops-senior", "channels": ["teams", "email"], "timeoutMinutes": 120}, "L3": {"role": "compliance", "channels": ["teams", "email", "sms"], "timeoutMinutes": 240}, "L4": {"role": "executive", "channels": ["teams", "email", "sms", "phone"], "timeoutMinutes": null}}',
 TRUE, 5, 60, 'CLOSED', 0,
 100000000, 500000000, '["ZAR", "USD", "EUR", "GBP"]', '["teams", "email"]',
 'ops@korenet.cloud', '+27115551234', '{"start": "08:00", "end": "17:00", "timezone": "Africa/Johannesburg"}', '{"calendar": "ZA", "excludeWeekends": true}', 'system'),
-- ABSA
('22222222-2222-2222-2222-222222222222', 'ABSA', 'ABSA Bank', 'ABSAZAJJ', 'ZA', 'CAMT053', 'API',
 'https://api.absa.co.za/statements', 'absa-api-credentials', 30, 'Africa/Johannesburg',
 TRUE, 10, 180, 1440, 2880,
 '["uetr", "reference", "endToEndId"]',
 '{"transactionRef": "^<Ntry><NtryRef>(.+)</NtryRef>", "statementRef": "^<Stmt><Id>(.+)</Id>", "accountId": "^<Acct><Id><IBAN>(.+)</IBAN>"}',
 '{"L1": {"role": "ops-absa", "channels": ["teams"], "timeoutMinutes": 45}, "L2": {"role": "ops-senior", "channels": ["teams", "email"], "timeoutMinutes": 90}, "L3": {"role": "compliance", "channels": ["teams", "email", "sms"], "timeoutMinutes": 180}, "L4": {"role": "executive", "channels": ["teams", "email", "sms", "phone"], "timeoutMinutes": null}}',
 TRUE, 3, 120, 'CLOSED', 0,
 150000000, 750000000, '["ZAR", "USD", "EUR", "GBP", "CHF"]', '["teams", "email", "sms"]',
 'ops@korenet.cloud', '+27115551234', '{"start": "07:00", "end": "18:00", "timezone": "Africa/Johannesburg"}', '{"calendar": "ZA", "excludeWeekends": true}', 'system'),
-- NEDBANK
('33333333-3333-3333-3333-333333333333', 'NEDBANK', 'Nedbank', 'NEDSZAJJ', 'ZA', 'MT940', 'SFTP',
 'sftp.nedbank.co.za', 'nedbank-sftp-credentials', 20, 'Africa/Johannesburg',
 TRUE, 20, 300, 1440, 4320,
 '["reference", "endToEndId", "uetr"]',
 '{"transactionRef": "^:61:(\\d{6})(\\d{4})?(C|D|RC|RD)([A-Z]{3})([\\d,]+)([A-Z]{4})(.*)$", "statementRef": "^:20:(.+)$", "accountId": "^:25:(.+)$"}',
 '{"L1": {"role": "ops-nedbank", "channels": ["teams"], "timeoutMinutes": 60}, "L2": {"role": "ops-senior", "channels": ["teams", "email"], "timeoutMinutes": 120}, "L3": {"role": "compliance", "channels": ["teams", "email", "sms"], "timeoutMinutes": 240}, "L4": {"role": "executive", "channels": ["teams", "email", "sms", "phone"], "timeoutMinutes": null}}',
 TRUE, 5, 90, 'CLOSED', 0,
 80000000, 400000000, '["ZAR", "USD", "EUR"]', '["teams", "email"]',
 'ops@korenet.cloud', '+27115551234', '{"start": "08:00", "end": "17:00", "timezone": "Africa/Johannesburg"}', '{"calendar": "ZA", "excludeWeekends": true}', 'system'),
-- INVESTEC
('44444444-4444-4444-4444-444444444444', 'INVESTEC', 'Investec Bank', 'IVESZAJJ', 'ZA', 'CAMT053', 'API',
 'https://api.investec.com/za/pb/v1/accounts/statements', 'investec-api-credentials', 10, 'Africa/Johannesburg',
 TRUE, 5, 120, 720, 2160,
 '["uetr", "endToEndId", "reference"]',
 '{"transactionRef": "^<Ntry><NtryRef>(.+)</NtryRef>", "statementRef": "^<Stmt><Id>(.+)</Id>", "accountId": "^<Acct><Id><Othr><Id>(.+)</Id>"}',
 '{"L1": {"role": "ops-investec", "channels": ["teams", "email"], "timeoutMinutes": 30}, "L2": {"role": "ops-senior", "channels": ["teams", "email", "sms"], "timeoutMinutes": 60}, "L3": {"role": "compliance", "channels": ["teams", "email", "sms"], "timeoutMinutes": 120}, "L4": {"role": "executive", "channels": ["teams", "email", "sms", "phone"], "timeoutMinutes": null}}',
 TRUE, 3, 60, 'CLOSED', 0,
 200000000, 1000000000, '["ZAR", "USD", "EUR", "GBP", "CHF", "AUD"]', '["teams", "email", "sms"]',
 'ops@korenet.cloud', '+27115551234', '{"start": "06:00", "end": "20:00", "timezone": "Africa/Johannesburg"}', '{"calendar": "ZA", "excludeWeekends": false}', 'system')
ON CONFLICT ("BankCode") DO NOTHING;

-- =====================================================
-- SEED DATA: Sentinel Rules
-- =====================================================
INSERT INTO ops.sentinel_rule (
    "Id", "RuleCode", "RuleName", "Description", "RuleCategory", "RuleType",
    "TriggerEventTypesJson", "ConditionExpression", "ActionType", "ActionParametersJson",
    "RequiresApproval", "NotificationChannelsJson", "IsEnabled", "Priority", "CreatedBy"
) VALUES
-- SLA Breach Rules
('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'SLA_PROVIDER_ACK_BREACH', 'Provider ACK SLA Breach', 'Triggers when provider acknowledgment SLA is breached', 'SLA', 'SLA_BREACH',
 '["TxnSent"]', 'state == "SENT" && minutesSinceStateEntry > bankProfile.slaProviderAckMinutes', 'ESCALATE',
 '{"escalationLevel": 1, "createCase": true, "notifyChannels": ["teams", "email"]}',
 FALSE, '["teams", "email"]', TRUE, 100, 'system'),
('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'SLA_BANK_CREDIT_BREACH', 'Bank Credit SLA Breach', 'Triggers when bank credit SLA is breached', 'SLA', 'SLA_BREACH',
 '["ProviderAck"]', 'state == "PROVIDER_ACKED" && minutesSinceStateEntry > bankProfile.slaBankCreditMinutes', 'ESCALATE',
 '{"escalationLevel": 2, "createCase": true, "notifyChannels": ["teams", "email", "sms"]}',
 FALSE, '["teams", "email", "sms"]', TRUE, 90, 'system'),
-- Mismatch Rules
('cccccccc-cccc-cccc-cccc-cccccccccccc', 'BANK_CREDIT_NO_INTERNAL', 'Bank Credit Without Internal Post', 'Bank credit observed but no internal posting within threshold', 'RECONCILIATION', 'CONDITION',
 '["BankCreditObserved"]', 'state == "BANK_CREDIT_OBSERVED" && !hasInternalPost && minutesSinceStateEntry > 60', 'CREATE_CASE',
 '{"caseType": "MISMATCH", "priority": "HIGH", "assignTo": "ops-reconciliation"}',
 FALSE, '["teams", "email"]', TRUE, 80, 'system'),
('dddddddd-dddd-dddd-dddd-dddddddddddd', 'INTERNAL_NO_BANK_SIGNAL', 'Internal Settled Without Bank Signal', 'Internal settlement without corresponding bank signal', 'RECONCILIATION', 'CONDITION',
 '["InternalPosted"]', 'state == "INTERNAL_POSTED" && !hasBankSignal && minutesSinceStateEntry > 120', 'CREATE_CASE',
 '{"caseType": "MISMATCH", "priority": "HIGH", "assignTo": "ops-reconciliation"}',
 FALSE, '["teams", "email"]', TRUE, 80, 'system'),
-- Freeze Rules
('eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee', 'BENEFICIARY_CHANGE_FREEZE', 'Beneficiary Change Freeze Request', 'Triggers freeze request when beneficiary details change', 'SECURITY', 'CONDITION',
 '["BeneficiaryChanged"]', 'beneficiaryChanged == true && amount > 100000', 'REQUEST_FREEZE',
 '{"freezeType": "BENEFICIARY_CHANGE", "requiresApproval": true, "approvalChain": ["ops", "compliance"]}',
 TRUE, '["teams", "email", "sms"]', TRUE, 70, 'system'),
-- Noise Suppression
('ffffffff-ffff-ffff-ffff-ffffffffffff', 'DUPLICATE_EVENT_SUPPRESSION', 'Duplicate Event Suppression', 'Suppresses duplicate events within deduplication window', 'DEDUPE', 'DEDUPE',
 '["*"]', 'isDuplicate == true', 'SUPPRESS',
 '{"logLevel": "DEBUG", "incrementCounter": true}',
 FALSE, '[]', TRUE, 1000, 'system')
ON CONFLICT ("RuleCode") DO NOTHING;

-- Grant permissions to application role (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'korenet_app') THEN
        GRANT USAGE ON SCHEMA ops TO korenet_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ops TO korenet_app;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ops TO korenet_app;
    END IF;
END $$;

-- Add comment for documentation
COMMENT ON SCHEMA ops IS 'KoreNet Ops Control Plane - Transaction state machine, SLA engine, approvals, evidence packs, and escalations';
