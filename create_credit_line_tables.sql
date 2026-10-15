-- RETIRED (PostgreSQL retirement): credit-line tables now live in KoreNetProd
-- (Azure SQL) via consolidated schema migrations. Provenance only - do not run.
-- Create credit_lines table in korenet database
-- Execute with: psql -U korenet -d korenet -f create_credit_line_tables.sql
CREATE TABLE IF NOT EXISTS credit_lines (
    id VARCHAR(50) PRIMARY KEY,
    account_id VARCHAR(100) NOT NULL,
    account_type VARCHAR(50) NOT NULL,
    limit_amount NUMERIC(28, 8) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    used_amount NUMERIC(28, 8) NOT NULL DEFAULT 0,
    available_amount NUMERIC(28, 8) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT true,
    is_spendable BOOLEAN NOT NULL DEFAULT true,
    is_callable BOOLEAN NOT NULL DEFAULT true,
    is_monetisable BOOLEAN NOT NULL DEFAULT true,
    is_tradable BOOLEAN NOT NULL DEFAULT true,
    bank_name VARCHAR(200),
    bank_swift_code VARCHAR(20),
    bank_account_number VARCHAR(100),
    relationship_manager VARCHAR(200),
    bank_officer VARCHAR(200),
    operation_kore_id VARCHAR(100),
    credit_line_kore_id VARCHAR(100),
    activation_date TIMESTAMP,
    expiry_date TIMESTAMP,
    interest_rate NUMERIC(10, 4),
    collateral_type VARCHAR(100),
    collateral_amount NUMERIC(28, 8),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(200),
    notes TEXT
);

-- Create index on account_id for fast lookups
CREATE INDEX IF NOT EXISTS idx_credit_lines_account_id ON credit_lines(account_id);
CREATE INDEX IF NOT EXISTS idx_credit_lines_active_spendable ON credit_lines(is_active, is_spendable);

-- Create credit_line_transactions table
CREATE TABLE IF NOT EXISTS credit_line_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    credit_line_id VARCHAR(50) NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,
    amount NUMERIC(28, 8) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    linked_transfer_id VARCHAR(100),
    status VARCHAR(50) NOT NULL DEFAULT 'POSTED',
    description TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    posted_at TIMESTAMP,
    created_by VARCHAR(200),
    FOREIGN KEY (credit_line_id) REFERENCES credit_lines(id) ON DELETE CASCADE
);

-- Create index on credit_line_id for transaction history queries
CREATE INDEX IF NOT EXISTS idx_credit_line_transactions_credit_line_id ON credit_line_transactions(credit_line_id);
CREATE INDEX IF NOT EXISTS idx_credit_line_transactions_created_at ON credit_line_transactions(created_at DESC);

-- Insert BOC mstar 1B USD credit line
INSERT INTO credit_lines (
    id,
    account_id,
    account_type,
    limit_amount,
    currency,
    used_amount,
    available_amount,
    is_active,
    is_spendable,
    is_callable,
    is_monetisable,
    is_tradable,
    bank_name,
    bank_swift_code,
    bank_account_number,
    operation_kore_id,
    credit_line_kore_id,
    activation_date,
    created_by,
    notes
) VALUES (
    'CL-BOC-MSTAR-HK-1B-USD',
    'MSTAR-BOC-HK-1B-USD',
    'CORPORATE',
    1000000000.00000000,
    'USD',
    0.00000000,
    1000000000.00000000,
    true,
    true,
    true,
    true,
    true,
    'Bank of China Hong Kong',
    'BKCHHKHH',
    'MSTAR-BOC-HK-1B-USD',
    '23112502/01140001-840c-0a1b-03e8-00010da35ad25',
    '23112502/01140001-840c-0a1b-03e8-00010da35ad25',
    CURRENT_TIMESTAMP,
    'bryan@korenet.cloud',
    'BOC mstar account 1B USD credit line - Active, usable, transactable, spendable, available, callable, monetisable, tradable'
) ON CONFLICT (id) DO UPDATE SET
    available_amount = EXCLUDED.available_amount,
    is_active = EXCLUDED.is_active,
    is_spendable = EXCLUDED.is_spendable,
    updated_at = CURRENT_TIMESTAMP;
