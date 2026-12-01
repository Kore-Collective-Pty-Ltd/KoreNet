-- ============================================================================
-- SETTLEMENT-001: Settlement-root database schema (SQL Server)
-- KORENET_SETTLEMENT_ROOT_HANDOFF
--
-- Design rules from the spec:
--   * tokenized account references only — no raw bank account numbers;
--   * payment_state_transition is append-only (hash-chained audit);
--   * BANK_ACCEPTED / SETTLED / RECONCILED transitions require evidence rows;
--   * error_outbox is the durable store-and-forward queue for Service Bus.
-- ============================================================================

CREATE TABLE settlement_root (
    root_id              NVARCHAR(64)  NOT NULL PRIMARY KEY,
    name                 NVARCHAR(256) NOT NULL,
    jurisdiction         NVARCHAR(8)   NOT NULL,
    currency             CHAR(3)       NOT NULL,
    root_type            NVARCHAR(32)  NOT NULL DEFAULT 'FIAT_BANK_SETTLEMENT',
    status               NVARCHAR(16)  NOT NULL DEFAULT 'DRAFT',
    enabled              BIT           NOT NULL DEFAULT 0,
    platform_layer       NVARCHAR(256) NULL,          -- informational only; never proof
    created_at           DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at           DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT ck_root_status CHECK (status IN ('DRAFT','ACTIVE','SUSPENDED','DECOMMISSIONED'))
);

CREATE TABLE settlement_party (
    party_id                 NVARCHAR(64)  NOT NULL PRIMARY KEY,
    root_id                  NVARCHAR(64)  NOT NULL REFERENCES settlement_root(root_id),
    role                     NVARCHAR(16)  NOT NULL,  -- ORIGINATOR | BENEFICIARY
    legal_name               NVARCHAR(256) NULL,
    legal_entity_id          NVARCHAR(64)  NULL,
    registration_number      NVARCHAR(64)  NULL,
    tax_identifier_token     NVARCHAR(256) NULL,      -- vault token only
    bank_name                NVARCHAR(256) NULL,
    bank_identifier          NVARCHAR(64)  NULL,
    branch_code              NVARCHAR(32)  NULL,
    routing_number_token     NVARCHAR(256) NULL,      -- vault token only
    account_token            NVARCHAR(256) NULL,      -- vault token only
    account_type             NVARCHAR(32)  NULL,
    account_currency         CHAR(3)       NULL,
    kyc_status               NVARCHAR(32)  NOT NULL DEFAULT 'PENDING',
    account_ownership_status NVARCHAR(32)  NOT NULL DEFAULT 'PENDING_VERIFICATION',
    treasury_desk            NVARCHAR(128) NULL,
    CONSTRAINT ck_party_role CHECK (role IN ('ORIGINATOR','BENEFICIARY'))
);

CREATE TABLE settlement_route (
    route_id             NVARCHAR(64)  NOT NULL PRIMARY KEY,
    root_id              NVARCHAR(64)  NOT NULL REFERENCES settlement_root(root_id),
    rail                 NVARCHAR(16)  NOT NULL,      -- EFT | RTGS | ACH | FEDWIRE
    enabled              BIT           NOT NULL DEFAULT 0,
    status               NVARCHAR(40)  NOT NULL DEFAULT 'PENDING_BANK_VERIFICATION',
    bank_status          NVARCHAR(40)  NOT NULL DEFAULT 'UNIDENTIFIED',
    bank_route_verified  BIT           NOT NULL DEFAULT 0,
    -- verified route attributes: institution ids, branch codes, tokens.
    -- Raw account numbers are PROHIBITED (tokenized refs only).
    attributes_json      NVARCHAR(MAX) NULL,
    reviewer_one         NVARCHAR(128) NULL,
    reviewer_two         NVARCHAR(128) NULL,
    verified_at          DATETIME2     NULL,
    created_at           DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at           DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT uq_route_root_rail UNIQUE (root_id, rail),
    CONSTRAINT ck_route_rail CHECK (rail IN ('EFT','RTGS','ACH','FEDWIRE')),
    CONSTRAINT ck_bank_status CHECK (bank_status IN
        ('UNIDENTIFIED','IDENTIFIED','DUE_DILIGENCE_PENDING',
         'ACCOUNT_VERIFICATION_PENDING','ROUTE_VERIFICATION_PENDING',
         'VERIFIED','SUSPENDED','REJECTED'))
);

CREATE TABLE bank_evidence (
    evidence_id     NVARCHAR(64)  NOT NULL PRIMARY KEY,
    route_id        NVARCHAR(64)  NOT NULL REFERENCES settlement_route(route_id),
    evidence_type   NVARCHAR(64)  NOT NULL,           -- spec.requiredEvidence member
    source          NVARCHAR(256) NOT NULL,           -- authenticated external bank channel
    artifact_hash   NVARCHAR(128) NOT NULL,           -- sha256 of evidence artifact
    recorded_by     NVARCHAR(128) NOT NULL,
    recorded_at     DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE INDEX ix_bank_evidence_route ON bank_evidence (route_id, evidence_type);

CREATE TABLE payment_instruction (
    payment_id                 NVARCHAR(64)  NOT NULL PRIMARY KEY,
    correlation_id             NVARCHAR(64)  NOT NULL,
    settlement_root_id         NVARCHAR(64)  NOT NULL REFERENCES settlement_root(root_id),
    rail                       NVARCHAR(16)  NOT NULL,
    originator_id              NVARCHAR(64)  NOT NULL,
    beneficiary_id             NVARCHAR(64)  NOT NULL,
    currency                   CHAR(3)       NOT NULL,
    amount                     DECIMAL(38,8) NOT NULL,
    payment_purpose            NVARCHAR(256) NOT NULL,
    effective_date             DATE          NOT NULL,
    authorization_id           NVARCHAR(64)  NULL,
    compliance_case_id         NVARCHAR(64)  NOT NULL,
    originator_account_token   NVARCHAR(256) NULL,
    beneficiary_account_token  NVARCHAR(256) NULL,
    idempotency_key            NVARCHAR(128) NULL,
    state                      NVARCHAR(40)  NOT NULL DEFAULT 'DRAFT',
    external_reference         NVARCHAR(128) NULL,
    created_at                 DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT ck_payment_amount CHECK (amount > 0),
    CONSTRAINT ck_payment_state CHECK (state IN
        ('DRAFT','KYC_PENDING','KYC_VERIFIED','BANK_ACCOUNT_VERIFICATION_PENDING',
         'BANK_ACCOUNT_VERIFIED','ROUTING_VERIFICATION_PENDING','RAIL_ELIGIBLE',
         'BANK_ROUTE_VERIFIED','AUTHORIZATION_PENDING','AUTHORIZED','SUBMITTED',
         'BANK_ACCEPTED','PROCESSING','SETTLED','RECONCILIATION_PENDING',
         'RECONCILED','RETURNED','FAILED','SUSPENDED','CANCELLED'))
);
CREATE UNIQUE INDEX ux_payment_idem ON payment_instruction (idempotency_key)
    WHERE idempotency_key IS NOT NULL;

-- Append-only, hash-chained status transition audit (spec: statusTransitionAuditRequired)
CREATE TABLE payment_state_transition (
    seq          BIGINT        NOT NULL PRIMARY KEY,
    payment_id   NVARCHAR(64)  NOT NULL REFERENCES payment_instruction(payment_id),
    from_state   NVARCHAR(40)  NULL,
    to_state     NVARCHAR(40)  NOT NULL,
    actor        NVARCHAR(128) NOT NULL,              -- engine | reviewer | bank-evidence
    evidence_ref NVARCHAR(128) NULL,                  -- bank evidence / ledger ref
    detail_json  NVARCHAR(MAX) NULL,
    prev_hash    NVARCHAR(128) NOT NULL,
    row_hash     NVARCHAR(128) NOT NULL,
    occurred_at  DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE INDEX ix_pst_payment ON payment_state_transition (payment_id, seq);

-- Immutable audit: updates and deletes are rejected outright.
CREATE TRIGGER trg_pst_no_update ON payment_state_transition
INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'payment_state_transition is append-only', 1;
END;

CREATE TABLE authorization_record (
    authorization_id NVARCHAR(64) NOT NULL PRIMARY KEY,
    payment_id       NVARCHAR(64) NOT NULL REFERENCES payment_instruction(payment_id),
    maker            NVARCHAR(128) NOT NULL,
    checker          NVARCHAR(128) NOT NULL,
    fingerprint      NVARCHAR(128) NOT NULL,          -- binds instruction fields
    created_at       DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),
    expires_at       DATETIME2    NOT NULL,
    consumed         BIT          NOT NULL DEFAULT 0,
    CONSTRAINT ck_four_eyes CHECK (maker <> checker)
);

CREATE TABLE reconciliation_record (
    reconciliation_id  NVARCHAR(64) NOT NULL PRIMARY KEY,
    payment_id         NVARCHAR(64) NOT NULL REFERENCES payment_instruction(payment_id),
    ledger_entry_id    NVARCHAR(64) NOT NULL,          -- KoreLedger debit
    bank_reference     NVARCHAR(128) NOT NULL,
    amount             DECIMAL(38,8) NOT NULL,
    currency           CHAR(3)       NOT NULL,
    value_date         DATE          NOT NULL,
    variance           DECIMAL(38,8) NOT NULL DEFAULT 0,
    approved_by_one    NVARCHAR(128) NULL,             -- four-eyes variance approval
    approved_by_two    NVARCHAR(128) NULL,
    status             NVARCHAR(24)  NOT NULL DEFAULT 'PENDING',
    created_at         DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT ck_recon_status CHECK (status IN ('PENDING','APPROVED','REJECTED'))
);

-- Durable store-and-forward queue for Azure Service Bus error events
-- (spec.eventBus: publishEveryError, retryOnlyRetryableFailures,
--  deadLetterUnresolvedFailures, silentFailureAllowed=false)
CREATE TABLE error_outbox (
    record_id          NVARCHAR(64)  NOT NULL PRIMARY KEY,
    topic              NVARCHAR(128) NOT NULL,
    event_id           NVARCHAR(64)  NOT NULL,
    event_type         NVARCHAR(64)  NOT NULL,
    event_version      NVARCHAR(16)  NOT NULL,
    correlation_id     NVARCHAR(64)  NOT NULL,
    settlement_root_id NVARCHAR(64)  NULL,
    payment_id         NVARCHAR(64)  NULL,
    category           NVARCHAR(32)  NOT NULL,   -- PAYMENT|SETTLEMENT|COMPLIANCE|INFRASTRUCTURE|VAULT|VALIDATION
    severity           NVARCHAR(16)  NOT NULL,
    error_code         NVARCHAR(64)  NOT NULL,
    message            NVARCHAR(1024) NOT NULL,
    retryable          BIT           NOT NULL DEFAULT 0,
    occurred_at        DATETIME2     NOT NULL,
    status             NVARCHAR(16)  NOT NULL DEFAULT 'PENDING', -- PENDING|SENT|DEAD_LETTER
    attempts           INT           NOT NULL DEFAULT 0,
    last_error         NVARCHAR(1024) NULL,
    broker_message_id  NVARCHAR(128) NULL,
    created_at         DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE INDEX ix_outbox_status ON error_outbox (status, created_at);
