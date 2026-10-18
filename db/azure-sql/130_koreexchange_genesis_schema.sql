-- ============================================================================
-- KoreExchange Genesis Schema — MSSQL (Azure SQL / SQL Server).
-- Target: korenet-sql-san-prod / KoreNetProd.
--
-- Wave 001 of KoreExchange genesis seeding (OMEGAPRIME audit remediation).
-- This DDL CREATES the canonical exchange configuration surface that the audit
-- found missing: asset definitions, custody mappings, markets, trading pairs,
-- verified balances, liquidity allocations, quarantine and audit.
--
-- Doctrine (AGENTS.md / shadow-mode-governance / vault_attributions):
--   * configuration is separated from funding — a market is a config object;
--     value enters only through exchange.verified_balances bound to evidence
--   * recognise-once — the same evidence can never fund two balances or two
--     allocations (UNIQUE on evidence refs, mirroring vault_attributions)
--   * verified_balance is always LEAST(internal_ledger, external_verified) —
--     a verified figure can never exceed either side (CHECK constraints)
--   * quarantine retains disputed balances as audit records; a quarantined
--     asset can never enter verified_balances (separate table, no path)
--   * append-only history/audit — never UPDATE/DELETE audit or history rows
--   * every market is born UNFUNDED; arming is a separate gated runbook that
--     records approval_ref (PNR / signed envelope), never self-authorised
--   * idempotent — every CREATE is guarded; re-running is a no-op
-- ============================================================================

SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'exchange')
    EXEC(N'CREATE SCHEMA [exchange] AUTHORIZATION [dbo]');
GO

-- ----------------------------------------------------------------------------
-- Asset definitions — what the asset IS, never what it is worth.
-- Classification vocabulary:
--   VERIFIED_DEFINITION — identity bound to verifiable evidence (deployment
--                         manifest runtime-code hash, sealed evidence envelope,
--                         or canonical registry row)
--   UNVERIFIED          — definition recorded, evidence pending
--   QUARANTINED         — disputed; retained for audit, never tradeable
--   SYNTHETIC_TEST      -- explicitly non-financial test asset
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.asset_definitions', N'U') IS NULL
CREATE TABLE exchange.asset_definitions (
    asset_code              NVARCHAR(64)   NOT NULL,
    symbol                  NVARCHAR(32)   NOT NULL,
    name                    NVARCHAR(256)  NOT NULL,
    asset_class             NVARCHAR(40)   NOT NULL,
        -- NATIVE_CRYPTO | ERC20_TOKEN | KORECHAIN_ISSUED | WRAPPED_ASSET |
        -- TOKENISED_SECURITY | INTERNAL_SETTLEMENT | FIAT_CUSTODY_CLAIM |
        -- TREASURY_ALLOCATION | SYNTHETIC_TEST
    network                 NVARCHAR(64)   NULL,
    contract_address        NVARCHAR(128)  NULL,
    decimals                INT            NULL,
    custody_location        NVARCHAR(128)  NULL,
    wallet_address          NVARCHAR(128)  NULL,
    evidence_ref            NVARCHAR(512)  NULL,   -- manifest path / envelope id / registry row ref
    evidence_hash           NVARCHAR(128)  NULL,   -- sha256 of the evidence artifact or contract runtime code
    classification          NVARCHAR(32)   NOT NULL DEFAULT N'UNVERIFIED',
    is_tradeable            BIT            NOT NULL DEFAULT 0,
        -- is_tradeable may only be 1 where classification = 'VERIFIED_DEFINITION';
        -- enforced below by CHECK, so a quarantined asset can never trade
    provenance              NVARCHAR(MAX)  NULL,   -- JSON array of provenance hops
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_asset_definitions PRIMARY KEY (asset_code),
    CONSTRAINT CK_exchange_assetdef_class CHECK (classification IN
        (N'VERIFIED_DEFINITION', N'UNVERIFIED', N'QUARANTINED', N'SYNTHETIC_TEST')),
    CONSTRAINT CK_exchange_assetdef_tradeable CHECK
        (is_tradeable = 0 OR classification = N'VERIFIED_DEFINITION'),
    CONSTRAINT CK_exchange_assetdef_class_vocab CHECK (asset_class IN
        (N'NATIVE_CRYPTO', N'ERC20_TOKEN', N'KORECHAIN_ISSUED', N'WRAPPED_ASSET',
         N'TOKENISED_SECURITY', N'INTERNAL_SETTLEMENT', N'FIAT_CUSTODY_CLAIM',
         N'TREASURY_ALLOCATION', N'SYNTHETIC_TEST'))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_assetdef_class' AND object_id=OBJECT_ID(N'exchange.asset_definitions'))
    CREATE INDEX IX_exchange_assetdef_class ON exchange.asset_definitions (classification);
GO

-- ----------------------------------------------------------------------------
-- Custody accounts — where a specific asset is actually held for the exchange.
-- A mapping, not a balance. CONFIRMED requires custody evidence.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.custody_accounts', N'U') IS NULL
CREATE TABLE exchange.custody_accounts (
    custody_account_id      NVARCHAR(64)   NOT NULL,
    asset_code              NVARCHAR(64)   NOT NULL,
    custody_source          NVARCHAR(40)   NOT NULL,
        -- KOREVAULT | ONCHAIN_WALLET | EXTERNAL_CUSTODIAN | INTERNAL_LEDGER
    vault_id                NVARCHAR(100)  NULL,
    wallet_address          NVARCHAR(128)  NULL,
    network                 NVARCHAR(64)   NULL,
    status                  NVARCHAR(16)   NOT NULL DEFAULT N'MAPPED',
        -- MAPPED | CONFIRMED | SUSPENDED
    evidence_ref            NVARCHAR(512)  NULL,
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_custody_accounts PRIMARY KEY (custody_account_id),
    CONSTRAINT FK_exchange_custody_asset FOREIGN KEY (asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT CK_exchange_custody_status CHECK (status IN
        (N'MAPPED', N'CONFIRMED', N'SUSPENDED')),
    CONSTRAINT CK_exchange_custody_source CHECK (custody_source IN
        (N'KOREVAULT', N'ONCHAIN_WALLET', N'EXTERNAL_CUSTODIAN', N'INTERNAL_LEDGER'))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_custody_asset' AND object_id=OBJECT_ID(N'exchange.custody_accounts'))
    CREATE INDEX IX_exchange_custody_asset ON exchange.custody_accounts (asset_code, status);
GO

-- ----------------------------------------------------------------------------
-- Verified balances — the ONLY sanctioned origin of an exchange balance.
-- One row per (asset, custody account, evidence). The same evidence can never
-- fund twice (UNIQUE evidence_ref) — recognise-once, mirroring
-- settlement.vault_attributions. verified_balance can never exceed either
-- side of the reconciliation (CHECK). Amounts are read from evidence by the
-- runbook, never supplied by a caller.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.verified_balances', N'U') IS NULL
CREATE TABLE exchange.verified_balances (
    balance_id                  UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    asset_code                  NVARCHAR(64)   NOT NULL,
    custody_account_id          NVARCHAR(64)   NOT NULL,
    internal_ledger_balance     DECIMAL(38,18) NOT NULL,
    external_verified_balance   DECIMAL(38,18) NOT NULL,
    verified_balance            DECIMAL(38,18) NOT NULL,
    transferable_balance        DECIMAL(38,18) NOT NULL,
    verification_method         NVARCHAR(64)   NOT NULL,
        -- VAULT_ATTRIBUTION | POR_ASSET_LINE | ONCHAIN_READ | EVIDENCE_ENVELOPE
    evidence_ref                NVARCHAR(512)  NOT NULL,
    source_ref                  NVARCHAR(512)  NULL,   -- attribution id / PoR line id / tx hash
    verified_at                 DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    runbook_id                  NVARCHAR(120)  NOT NULL,
    correlation_id              NVARCHAR(128)  NOT NULL,
    created_at                  DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_verified_balances PRIMARY KEY (balance_id),
    CONSTRAINT UQ_exchange_verified_evidence UNIQUE (evidence_ref),
    CONSTRAINT FK_exchange_vbal_asset FOREIGN KEY (asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT FK_exchange_vbal_custody FOREIGN KEY (custody_account_id)
        REFERENCES exchange.custody_accounts (custody_account_id),
    CONSTRAINT CK_exchange_vbal_nonneg CHECK
        (internal_ledger_balance >= 0 AND external_verified_balance >= 0
         AND verified_balance >= 0 AND transferable_balance >= 0),
    CONSTRAINT CK_exchange_vbal_never_exceeds CHECK
        (verified_balance <= internal_ledger_balance
         AND verified_balance <= external_verified_balance
         AND transferable_balance <= verified_balance),
    CONSTRAINT CK_exchange_vbal_method CHECK (verification_method IN
        (N'VAULT_ATTRIBUTION', N'POR_ASSET_LINE', N'ONCHAIN_READ', N'EVIDENCE_ENVELOPE'))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_vbal_asset' AND object_id=OBJECT_ID(N'exchange.verified_balances'))
    CREATE INDEX IX_exchange_vbal_asset ON exchange.verified_balances (asset_code, custody_account_id);
GO

-- ----------------------------------------------------------------------------
-- Quarantine — disputed or unsupported balances. Retained forever as audit
-- evidence; there is deliberately no path from this table into
-- verified_balances (remediation re-verifies through the normal evidence path
-- and writes a new verified_balances row with new evidence).
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.quarantined_assets', N'U') IS NULL
CREATE TABLE exchange.quarantined_assets (
    quarantine_id           UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    asset_code              NVARCHAR(64)   NOT NULL,
    claimed_balance         DECIMAL(38,18) NOT NULL,
    claimed_source          NVARCHAR(256)  NOT NULL,
    dispute_reason          NVARCHAR(64)   NOT NULL,
        -- WRONG_NETWORK | WRONG_CONTRACT | STALE_WALLET_INDEX |
        -- DECIMAL_MISMATCH | MISSING_CUSTODY | LEDGER_SYNC_FAILURE |
        -- DUPLICATE_ISSUANCE | GENESIS_MISALLOCATION | TEST_CONTAMINATION |
        -- SHADOW_LEDGER | UNCONFIRMED_TX | UNSUPPORTED_RESERVE_CLAIM
    detail                  NVARCHAR(MAX)  NULL,
    status                  NVARCHAR(16)   NOT NULL DEFAULT N'QUARANTINED',
        -- QUARANTINED | REMEDIATED | REJECTED
    evidence_ref            NVARCHAR(512)  NULL,
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    resolved_at             DATETIME2(7)   NULL,
    CONSTRAINT PK_exchange_quarantined PRIMARY KEY (quarantine_id),
    CONSTRAINT CK_exchange_quar_status CHECK (status IN
        (N'QUARANTINED', N'REMEDIATED', N'REJECTED')),
    CONSTRAINT CK_exchange_quar_reason CHECK (dispute_reason IN
        (N'WRONG_NETWORK', N'WRONG_CONTRACT', N'STALE_WALLET_INDEX',
         N'DECIMAL_MISMATCH', N'MISSING_CUSTODY', N'LEDGER_SYNC_FAILURE',
         N'DUPLICATE_ISSUANCE', N'GENESIS_MISALLOCATION', N'TEST_CONTAMINATION',
         N'SHADOW_LEDGER', N'UNCONFIRMED_TX', N'UNSUPPORTED_RESERVE_CLAIM'))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_quar_asset' AND object_id=OBJECT_ID(N'exchange.quarantined_assets'))
    CREATE INDEX IX_exchange_quar_asset ON exchange.quarantined_assets (asset_code, status);
GO

-- ----------------------------------------------------------------------------
-- Markets — configuration objects. A market is never born funded: status is
-- UNFUNDED at creation and funding arrives only via liquidity_allocations
-- bound to verified_balances. live_trading_enabled may only be 1 in ACTIVE.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.markets', N'U') IS NULL
CREATE TABLE exchange.markets (
    market_id               NVARCHAR(64)   NOT NULL,
    base_asset_code         NVARCHAR(64)   NOT NULL,
    quote_asset_code        NVARCHAR(64)   NOT NULL,
    tick_size               DECIMAL(38,18) NOT NULL,
    lot_size                DECIMAL(38,18) NOT NULL,
    price_precision         INT            NOT NULL,
    quantity_precision      INT            NOT NULL,
    maker_fee_bps           DECIMAL(9,4)   NOT NULL,
    taker_fee_bps           DECIMAL(9,4)   NOT NULL,
    min_notional            DECIMAL(38,18) NOT NULL DEFAULT 0,
    allowed_order_types     NVARCHAR(256)  NOT NULL,   -- JSON array
    risk_limits             NVARCHAR(MAX)  NULL,       -- JSON object
    market_status           NVARCHAR(16)   NOT NULL DEFAULT N'UNFUNDED',
        -- UNFUNDED | CONFIGURED | ARMED | ACTIVE | PAUSED | RETIRED
    live_trading_enabled    BIT            NOT NULL DEFAULT 0,
    settlement_asset_code   NVARCHAR(64)   NULL,
    genesis_anchor_hash     NVARCHAR(128)  NULL,   -- ledger.genesis_anchors ref
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_markets PRIMARY KEY (market_id),
    CONSTRAINT FK_exchange_markets_base FOREIGN KEY (base_asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT FK_exchange_markets_quote FOREIGN KEY (quote_asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT FK_exchange_markets_settle FOREIGN KEY (settlement_asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT CK_exchange_markets_status CHECK (market_status IN
        (N'UNFUNDED', N'CONFIGURED', N'ARMED', N'ACTIVE', N'PAUSED', N'RETIRED')),
    CONSTRAINT CK_exchange_markets_live CHECK
        (live_trading_enabled = 0 OR market_status = N'ACTIVE'),
    CONSTRAINT CK_exchange_markets_ticks CHECK
        (tick_size > 0 AND lot_size > 0),
    CONSTRAINT CK_exchange_markets_distinct CHECK
        (base_asset_code <> quote_asset_code)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_markets_status' AND object_id=OBJECT_ID(N'exchange.markets'))
    CREATE INDEX IX_exchange_markets_status ON exchange.markets (market_status);
GO

-- ----------------------------------------------------------------------------
-- Trading pairs — the tradable view of a market. A pair's status may never
-- lead its market (enforced by the runbook; status vocabulary is shared).
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.trading_pairs', N'U') IS NULL
CREATE TABLE exchange.trading_pairs (
    pair_id                 NVARCHAR(64)   NOT NULL,
    market_id               NVARCHAR(64)   NOT NULL,
    base_asset_code         NVARCHAR(64)   NOT NULL,
    quote_asset_code        NVARCHAR(64)   NOT NULL,
    status                  NVARCHAR(16)   NOT NULL DEFAULT N'UNFUNDED',
    display_precision       INT            NOT NULL DEFAULT 2,
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_trading_pairs PRIMARY KEY (pair_id),
    CONSTRAINT UQ_exchange_pairs_market UNIQUE (market_id),
    CONSTRAINT FK_exchange_pairs_market FOREIGN KEY (market_id)
        REFERENCES exchange.markets (market_id),
    CONSTRAINT CK_exchange_pairs_status CHECK (status IN
        (N'UNFUNDED', N'CONFIGURED', N'ARMED', N'ACTIVE', N'PAUSED', N'RETIRED'))
);
GO

-- ----------------------------------------------------------------------------
-- Liquidity allocations — earmarks of verified balances to markets.
-- An allocation is an earmark, not a movement: it references the verified
-- balance row that funds it and can never increase total assets held.
-- source_evidence_ref is UNIQUE so the same evidence cannot be allocated to
-- two markets or twice to one (recognise-once, double-count prevention).
-- approval_ref records the PNR / signed approval envelope that allowed the
-- allocation to leave PROPOSED — the runbook refuses otherwise.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.liquidity_allocations', N'U') IS NULL
CREATE TABLE exchange.liquidity_allocations (
    allocation_id           UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    market_id               NVARCHAR(64)   NOT NULL,
    asset_code              NVARCHAR(64)   NOT NULL,
    custody_account_id      NVARCHAR(64)   NOT NULL,
    balance_id              UNIQUEIDENTIFIER NOT NULL,
    amount                  DECIMAL(38,18) NOT NULL,
    status                  NVARCHAR(16)   NOT NULL DEFAULT N'PROPOSED',
        -- PROPOSED | ARMED | ACTIVE | RELEASED | REJECTED
    source_evidence_ref     NVARCHAR(512)  NOT NULL,
    approval_ref            NVARCHAR(256)  NULL,
    allocated_by            NVARCHAR(256)  NOT NULL,
    runbook_id              NVARCHAR(120)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    created_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_liquidity_allocations PRIMARY KEY (allocation_id),
    CONSTRAINT UQ_exchange_alloc_evidence UNIQUE (source_evidence_ref),
    CONSTRAINT FK_exchange_alloc_market FOREIGN KEY (market_id)
        REFERENCES exchange.markets (market_id),
    CONSTRAINT FK_exchange_alloc_asset FOREIGN KEY (asset_code)
        REFERENCES exchange.asset_definitions (asset_code),
    CONSTRAINT FK_exchange_alloc_custody FOREIGN KEY (custody_account_id)
        REFERENCES exchange.custody_accounts (custody_account_id),
    CONSTRAINT FK_exchange_alloc_balance FOREIGN KEY (balance_id)
        REFERENCES exchange.verified_balances (balance_id),
    CONSTRAINT CK_exchange_alloc_amount CHECK (amount > 0),
    CONSTRAINT CK_exchange_alloc_status CHECK (status IN
        (N'PROPOSED', N'ARMED', N'ACTIVE', N'RELEASED', N'REJECTED')),
    CONSTRAINT CK_exchange_alloc_approval CHECK
        (status = N'PROPOSED' OR approval_ref IS NOT NULL)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_alloc_market' AND object_id=OBJECT_ID(N'exchange.liquidity_allocations'))
    CREATE INDEX IX_exchange_alloc_market ON exchange.liquidity_allocations (market_id, status);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_alloc_balance' AND object_id=OBJECT_ID(N'exchange.liquidity_allocations'))
    CREATE INDEX IX_exchange_alloc_balance ON exchange.liquidity_allocations (balance_id);
GO

-- ----------------------------------------------------------------------------
-- Market status history — append-only. Every transition lands here.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.market_status_history', N'U') IS NULL
CREATE TABLE exchange.market_status_history (
    history_id              BIGINT IDENTITY(1,1) NOT NULL,
    market_id               NVARCHAR(64)   NOT NULL,
    from_status             NVARCHAR(16)   NULL,
    to_status               NVARCHAR(16)   NOT NULL,
    actor                   NVARCHAR(256)  NOT NULL,
    reason                  NVARCHAR(1024) NULL,
    approval_ref            NVARCHAR(256)  NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    recorded_at             DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_market_history PRIMARY KEY (history_id),
    CONSTRAINT FK_exchange_history_market FOREIGN KEY (market_id)
        REFERENCES exchange.markets (market_id)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_history_market' AND object_id=OBJECT_ID(N'exchange.market_status_history'))
    CREATE INDEX IX_exchange_history_market ON exchange.market_status_history (market_id);
GO

-- ----------------------------------------------------------------------------
-- Audit events — append-only exchange audit trail (NO_EVENT_NO_ACTION).
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'exchange.audit_events', N'U') IS NULL
CREATE TABLE exchange.audit_events (
    audit_event_id          BIGINT IDENTITY(1,1) NOT NULL,
    event_type              NVARCHAR(128)  NOT NULL,
    correlation_id          NVARCHAR(128)  NOT NULL,
    causation_id            NVARCHAR(128)  NULL,
    actor                   NVARCHAR(256)  NOT NULL,
    runbook_id              NVARCHAR(120)  NULL,
    approval_ref            NVARCHAR(256)  NULL,
    payload                 NVARCHAR(MAX)  NULL,
    lick_signature          NVARCHAR(256)  NULL,
    recorded_at             DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_exchange_audit_events PRIMARY KEY (audit_event_id)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_exchange_audit_corr' AND object_id=OBJECT_ID(N'exchange.audit_events'))
    CREATE INDEX IX_exchange_audit_corr ON exchange.audit_events (correlation_id);
GO

-- ----------------------------------------------------------------------------
-- Read shapes — what dashboards and the audit should query.
-- ----------------------------------------------------------------------------

-- Allocation coverage: verified vs earmarked per asset/custody. A negative
-- remaining_headroom or any row where allocated > verified is a defect —
-- the runbooks prevent it; this view makes drift visible if it ever occurs.
IF OBJECT_ID(N'exchange.v_allocation_coverage', N'V') IS NULL
EXEC(N'
CREATE VIEW exchange.v_allocation_coverage AS
SELECT vb.asset_code,
       vb.custody_account_id,
       SUM(vb.verified_balance)        AS verified_total,
       SUM(vb.transferable_balance)    AS transferable_total,
       (SELECT COALESCE(SUM(la.amount), 0)
          FROM exchange.liquidity_allocations la
         WHERE la.asset_code = vb.asset_code
           AND la.custody_account_id = vb.custody_account_id
           AND la.status IN (N''ARMED'', N''ACTIVE'', N''PROPOSED''))
                                        AS allocated_total,
       SUM(vb.verified_balance)
         - (SELECT COALESCE(SUM(la.amount), 0)
              FROM exchange.liquidity_allocations la
             WHERE la.asset_code = vb.asset_code
               AND la.custody_account_id = vb.custody_account_id
               AND la.status IN (N''ARMED'', N''ACTIVE'', N''PROPOSED''))
                                        AS remaining_headroom
  FROM exchange.verified_balances vb
 GROUP BY vb.asset_code, vb.custody_account_id
');
GO

-- Market readiness: per market, whether both legs have verified balances and
-- whether funded allocations exist. LIVE means a human-visible "can trade"
-- verdict; the market_status column is authoritative for what is permitted.
IF OBJECT_ID(N'exchange.v_market_readiness', N'V') IS NULL
EXEC(N'
CREATE VIEW exchange.v_market_readiness AS
SELECT m.market_id,
       m.market_status,
       m.live_trading_enabled,
       b.classification AS base_classification,
       q.classification AS quote_classification,
       (SELECT COALESCE(SUM(vb.verified_balance), 0)
          FROM exchange.verified_balances vb
         WHERE vb.asset_code = m.base_asset_code)  AS base_verified,
       (SELECT COALESCE(SUM(vb.verified_balance), 0)
          FROM exchange.verified_balances vb
         WHERE vb.asset_code = m.quote_asset_code) AS quote_verified,
       (SELECT COALESCE(SUM(la.amount), 0)
          FROM exchange.liquidity_allocations la
         WHERE la.market_id = m.market_id
           AND la.status IN (N''ARMED'', N''ACTIVE'')) AS allocated_liquidity,
       CASE
         WHEN b.classification = N''VERIFIED_DEFINITION''
          AND q.classification = N''VERIFIED_DEFINITION''
          AND (SELECT COALESCE(SUM(vb.verified_balance), 0)
                 FROM exchange.verified_balances vb
                WHERE vb.asset_code = m.base_asset_code) > 0
          AND (SELECT COALESCE(SUM(vb.verified_balance), 0)
                 FROM exchange.verified_balances vb
                WHERE vb.asset_code = m.quote_asset_code) > 0
         THEN N''ELIGIBLE''
         ELSE N''NOT_ELIGIBLE''
       END AS liquidity_eligibility
  FROM exchange.markets m
  JOIN exchange.asset_definitions b ON b.asset_code = m.base_asset_code
  JOIN exchange.asset_definitions q ON q.asset_code = m.quote_asset_code
');
GO
