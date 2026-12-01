-- Migration: AddPayLocksXStore
-- Created: 2026-11-26
-- Description: Durable store for PayLocksX payment locks, multi-party
--   approvals, disputes and the append-only lock audit trail. Backs
--   PayLocksX.Module's PayLocksXService (IPayLocksXService). No on-chain
--   transaction hash is stored unless a real rail reports one.
-- Required by: PayLocksXService (IPayLocksXService), PayLockXController

CREATE TABLE IF NOT EXISTS "PayLockXLocks" (
    "LockId" character varying(64) NOT NULL,
    "OwnerAddress" character varying(256) NOT NULL,
    "BeneficiaryAddress" character varying(256) NOT NULL,
    "Amount" numeric(38,18) NOT NULL,
    "Currency" character varying(8) NOT NULL,
    "Chain" character varying(32) NOT NULL,
    "Status" character varying(32) NOT NULL,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ExpiresAtUtc" timestamp with time zone NOT NULL,
    "ReleasedAtUtc" timestamp with time zone,
    "SettledAtUtc" timestamp with time zone,
    "RequiredApprovals" integer NOT NULL,
    "RequiredApproversJson" character varying(4000),
    "ReleaseCondition" character varying(2000),
    "Reference" character varying(500),
    "CorrelationId" character varying(128),
    "LinkedEscrowId" character varying(128),
    "TxHash" character varying(256),
    "CreationSignature" character varying(1024),
    CONSTRAINT "PK_PayLockXLocks" PRIMARY KEY ("LockId")
);

CREATE TABLE IF NOT EXISTS "PayLockXApprovals" (
    "LockId" character varying(64) NOT NULL,
    "ApproverAddress" character varying(256) NOT NULL,
    "Signature" character varying(1024) NOT NULL,
    "ApprovedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_PayLockXApprovals" PRIMARY KEY ("LockId", "ApproverAddress")
);

CREATE TABLE IF NOT EXISTS "PayLockXDisputes" (
    "DisputeId" character varying(64) NOT NULL,
    "LockId" character varying(64) NOT NULL,
    "DisputantAddress" character varying(256) NOT NULL,
    "Reason" character varying(2000) NOT NULL,
    "Evidence" text NOT NULL,
    "Status" character varying(32) NOT NULL,
    "RaisedAtUtc" timestamp with time zone NOT NULL,
    "ResolvedAtUtc" timestamp with time zone,
    "Resolution" character varying(2000),
    "Outcome" character varying(64),
    "ArbiterAddress" character varying(256),
    CONSTRAINT "PK_PayLockXDisputes" PRIMARY KEY ("DisputeId")
);

CREATE TABLE IF NOT EXISTS "PayLockXAuditEvents" (
    "Id" bigint GENERATED ALWAYS AS IDENTITY,
    "LockId" character varying(64) NOT NULL,
    "EventType" character varying(64) NOT NULL,
    "Actor" character varying(256) NOT NULL,
    "Description" text NOT NULL,
    "TimestampUtc" timestamp with time zone NOT NULL,
    "TxHash" character varying(256),
    "DetailsJson" text,
    CONSTRAINT "PK_PayLockXAuditEvents" PRIMARY KEY ("Id")
);

CREATE INDEX IF NOT EXISTS "IX_PayLockXLocks_OwnerAddress" ON "PayLockXLocks" ("OwnerAddress");
CREATE INDEX IF NOT EXISTS "IX_PayLockXLocks_BeneficiaryAddress" ON "PayLockXLocks" ("BeneficiaryAddress");
CREATE INDEX IF NOT EXISTS "IX_PayLockXLocks_StatusExpiresAtUtc" ON "PayLockXLocks" ("Status", "ExpiresAtUtc");
CREATE INDEX IF NOT EXISTS "IX_PayLockXLocks_LinkedEscrowId" ON "PayLockXLocks" ("LinkedEscrowId");
CREATE INDEX IF NOT EXISTS "IX_PayLockXApprovals_LockId" ON "PayLockXApprovals" ("LockId");
CREATE INDEX IF NOT EXISTS "IX_PayLockXDisputes_LockId" ON "PayLockXDisputes" ("LockId");
CREATE INDEX IF NOT EXISTS "IX_PayLockXDisputes_LockIdStatus" ON "PayLockXDisputes" ("LockId", "Status");
CREATE INDEX IF NOT EXISTS "IX_PayLockXAuditEvents_LockId" ON "PayLockXAuditEvents" ("LockId");
CREATE INDEX IF NOT EXISTS "IX_PayLockXAuditEvents_TimestampUtc" ON "PayLockXAuditEvents" ("TimestampUtc");
