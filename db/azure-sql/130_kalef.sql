-- 130_kalef.sql — K-ALEF (KoreNet Agent Learning and Evolution Fabric) schema.
--
-- Document-table pattern: one kalef.docs table keyed (entity, id) with the
-- full record as JSON, plus kalef.history (append-only audit),
-- kalef.idempotency (dedupe) and kalef.consumed_actions (card-callback
-- replay protection). Projected query columns are intentionally minimal —
-- the control plane filters in-process like omegaprime does.
--
-- Permissions: GRANT SELECT/INSERT/UPDATE on kalef.docs; SELECT/INSERT on
-- kalef.history (no UPDATE/DELETE — audit is append-only).

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'kalef')
    EXEC('CREATE SCHEMA kalef');
GO

IF OBJECT_ID('kalef.docs', 'U') IS NULL
CREATE TABLE kalef.docs (
    entity      NVARCHAR(32)   NOT NULL,
    id          NVARCHAR(64)   NOT NULL,
    doc         NVARCHAR(MAX)  NOT NULL,
    createdAtUtc NVARCHAR(40)  NOT NULL DEFAULT (CONVERT(NVARCHAR(40), SYSUTCDATETIME(), 126)),
    CONSTRAINT PK_kalef_docs PRIMARY KEY (entity, id)
);
GO

IF OBJECT_ID('kalef.history', 'U') IS NULL
CREATE TABLE kalef.history (
    seq           BIGINT IDENTITY(1,1) NOT NULL,
    entity        NVARCHAR(32)   NOT NULL,
    entityId      NVARCHAR(64)   NOT NULL,
    action        NVARCHAR(64)   NOT NULL,
    actor         NVARCHAR(256)  NOT NULL,
    detail        NVARCHAR(MAX)  NULL,
    correlationId NVARCHAR(64)   NULL,
    atUtc         NVARCHAR(40)   NOT NULL,
    CONSTRAINT PK_kalef_history PRIMARY KEY (seq)
);
GO

CREATE INDEX IX_kalef_history_entity ON kalef.history(entity, entityId);
GO

IF OBJECT_ID('kalef.idempotency', 'U') IS NULL
CREATE TABLE kalef.idempotency (
    entity   NVARCHAR(32)  NOT NULL,
    idemKey  NVARCHAR(256) NOT NULL,
    entityId NVARCHAR(64)  NOT NULL,
    atUtc    NVARCHAR(40)  NOT NULL DEFAULT (CONVERT(NVARCHAR(40), SYSUTCDATETIME(), 126)),
    CONSTRAINT PK_kalef_idempotency PRIMARY KEY (entity, idemKey)
);
GO

IF OBJECT_ID('kalef.consumed_actions', 'U') IS NULL
CREATE TABLE kalef.consumed_actions (
    actionKey NVARCHAR(320) NOT NULL,
    entityId  NVARCHAR(64)  NOT NULL,
    atUtc     NVARCHAR(40)  NOT NULL DEFAULT (CONVERT(NVARCHAR(40), SYSUTCDATETIME(), 126)),
    CONSTRAINT PK_kalef_consumed PRIMARY KEY (actionKey)
);
GO

-- Entity classes carried in kalef.docs.entity:
--   agent, feedback, outcome, knowledge, memory, improvement,
--   model, experiment, approval, release, prediction
--
-- Lifecycle guards enforced in services/kalef (fail-closed), mirrored here
-- as documentation: verified positive outcomes require evidenceRefs +
-- independent verifier; improvement stages advance one at a time through
-- the §8 pipeline; approval decisions need signature + nonce + expiry +
-- four-eyes where required; financial approval categories are never
-- executed by K-ALEF — executionPath = 'runbook-pnr'.
