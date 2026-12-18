SET XACT_ABORT ON;

BEGIN TRANSACTION;

IF SCHEMA_ID(N'crm') IS NULL EXEC(N'CREATE SCHEMA crm');

IF OBJECT_ID(N'crm.crm_pnr_go_live_anchor', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_pnr_go_live_anchor] (
    id SMALLINT PRIMARY KEY,
    go_live_status NVARCHAR(MAX) NOT NULL,
    correlation_id NVARCHAR(MAX),
    source NVARCHAR(MAX),
    metadata NVARCHAR(MAX) DEFAULT CAST('{}' AS NVARCHAR(MAX)),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_contacts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_contacts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    name NVARCHAR(MAX) NOT NULL,
    email NVARCHAR(MAX),
    phone NVARCHAR(MAX),
    company NVARCHAR(MAX),
    contact_type NVARCHAR(MAX) DEFAULT 'INDIVIDUAL',
    m365_user_id NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_beneficiaries', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_beneficiaries] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    beneficiary_id NVARCHAR(200) UNIQUE NOT NULL,
    contact_id UNIQUEIDENTIFIER,
    name NVARCHAR(MAX) NOT NULL,
    account_number NVARCHAR(MAX),
    bic NVARCHAR(MAX),
    swift_code NVARCHAR(MAX),
    bank_name NVARCHAR(MAX),
    routing_number NVARCHAR(MAX),
    branch_code NVARCHAR(MAX),
    beneficiary_type NVARCHAR(MAX) DEFAULT 'INDIVIDUAL',
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    country NVARCHAR(MAX) DEFAULT 'ZA',
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    email NVARCHAR(MAX),
    phone NVARCHAR(MAX),
    reference NVARCHAR(MAX),
    tenant_id NVARCHAR(MAX),
    screening_status NVARCHAR(MAX) DEFAULT 'CLEAR',
    payment_count INTEGER DEFAULT 0,
    total_paid_zar NUMERIC(20, 2) DEFAULT 0,
    last_payment_at DATETIMEOFFSET(6),
    legal_name NVARCHAR(MAX),
    trading_name NVARCHAR(MAX),
    registration_number NVARCHAR(MAX),
    vat_number NVARCHAR(MAX),
    lei_code NVARCHAR(MAX),
    company_type NVARCHAR(MAX),
    incorporation_country NVARCHAR(MAX),
    incorporation_date DATE,
    registered_address NVARCHAR(MAX),
    registered_city NVARCHAR(MAX),
    registered_postcode NVARCHAR(MAX),
    registered_country NVARCHAR(MAX),
    first_name NVARCHAR(MAX),
    last_name NVARCHAR(MAX),
    id_number NVARCHAR(MAX),
    id_type NVARCHAR(MAX),
    date_of_birth DATE,
    nationality NVARCHAR(MAX),
    secondary_email NVARCHAR(MAX),
    secondary_phone NVARCHAR(MAX),
    website NVARCHAR(MAX),
    contact_person NVARCHAR(MAX),
    contact_person_email NVARCHAR(MAX),
    contact_person_phone NVARCHAR(MAX),
    contact_person_role NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    beneficiary_account_name NVARCHAR(MAX),
    sort_code NVARCHAR(MAX),
    beneficial_holder NVARCHAR(MAX)
);
END;

IF OBJECT_ID(N'crm.crm_accounts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_accounts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    beneficiary_id UNIQUEIDENTIFIER,
    account_number NVARCHAR(MAX) NOT NULL,
    account_type NVARCHAR(MAX) DEFAULT 'CURRENT',
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    bank_entity_id UNIQUEIDENTIFIER,
    iban NVARCHAR(MAX),
    bic NVARCHAR(MAX),
    routing_number NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    is_primary BIT DEFAULT 0,
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_bank_entities', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_bank_entities] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    name NVARCHAR(MAX) NOT NULL,
    short_name NVARCHAR(MAX),
    swift_bic NVARCHAR(200) UNIQUE,
    country NVARCHAR(MAX),
    region NVARCHAR(MAX),
    tier NVARCHAR(MAX),
    license_number NVARCHAR(MAX),
    regulatory_body NVARCHAR(MAX),
    correspondent_of NVARCHAR(MAX),
    entity_type NVARCHAR(MAX) DEFAULT 'BANK',
    rails NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    contact_email NVARCHAR(MAX),
    contact_phone NVARCHAR(MAX),
    website NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_institutions', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_institutions] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    name NVARCHAR(MAX) NOT NULL,
    institution_type NVARCHAR(MAX) DEFAULT 'CENTRAL_BANK',
    country NVARCHAR(MAX),
    region NVARCHAR(MAX),
    website NVARCHAR(MAX),
    contact_email NVARCHAR(MAX),
    bic NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_corridor_links', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_corridor_links] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    corridor_id NVARCHAR(200) UNIQUE NOT NULL,
    source_region NVARCHAR(MAX) NOT NULL,
    dest_region NVARCHAR(MAX) NOT NULL,
    source_bank_id UNIQUEIDENTIFIER,
    dest_bank_id UNIQUEIDENTIFIER,
    correspondent_chain NVARCHAR(MAX) DEFAULT '[]',
    corridor_status NVARCHAR(MAX) DEFAULT 'LIVE',
    currency_pairs NVARCHAR(MAX),
    settlement_type NVARCHAR(MAX) DEFAULT 'RTGS',
    cut_off_time NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_instruments', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_instruments] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    instrument_id NVARCHAR(200) UNIQUE NOT NULL,
    name NVARCHAR(MAX) NOT NULL,
    instrument_type NVARCHAR(MAX) NOT NULL,
    issuer_entity_id UNIQUEIDENTIFIER,
    owner_id UNIQUEIDENTIFIER,
    beneficiary_id UNIQUEIDENTIFIER,
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    face_value NUMERIC(20, 2),
    maturity_date DATE,
    isin NVARCHAR(MAX),
    cusip NVARCHAR(MAX),
    cins NVARCHAR(MAX),
    okx_trading_symbol NVARCHAR(MAX),
    okx_trading_pair NVARCHAR(MAX),
    euroclear_isin NVARCHAR(MAX),
    clearstream_isin NVARCHAR(MAX),
    bloomberg_ticker NVARCHAR(MAX),
    bloomberg_id NVARCHAR(MAX),
    smart_contract_address NVARCHAR(MAX),
    smart_contract_network NVARCHAR(MAX) DEFAULT 'KoreNet EVM',
    is_tokenised BIT DEFAULT 1,
    is_globally_searchable BIT DEFAULT 1,
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    coupon_rate NUMERIC(10, 6),
    issuer NVARCHAR(MAX),
    sovereign_certified BIT DEFAULT 0,
    omega777_id NVARCHAR(MAX),
    notes NVARCHAR(MAX),
    kbond_token_address NVARCHAR(MAX),
    lick_class NVARCHAR(MAX) DEFAULT 'STANDARD_LICK',
    lick_variant NVARCHAR(MAX),
    uv_variant NVARCHAR(MAX),
    enterprise_grade NVARCHAR(MAX),
    enterprise_modifiers NVARCHAR(MAX),
    lick_enabled BIT DEFAULT 0,
    uv_enabled BIT DEFAULT 0,
    lick_authentication_ref NVARCHAR(MAX),
    uv_authentication_ref NVARCHAR(MAX),
    corporate_entity NVARCHAR(MAX),
    corporate_lei NVARCHAR(MAX),
    corporate_jurisdiction NVARCHAR(MAX),
    corporate_registration_number NVARCHAR(MAX),
    enterprise_korenet_integration BIT DEFAULT 0,
    enterprise_lick_full_stack BIT DEFAULT 0,
    enterprise_uv_full_stack BIT DEFAULT 0,
    enterprise_orchestration_ref NVARCHAR(MAX),
    enterprise_settlement_protocol NVARCHAR(MAX) DEFAULT 'SATOSHI_T0',
    enterprise_clearing_protocol NVARCHAR(MAX) DEFAULT 'KORENET_SWIFT',
    enterprise_registry_sync BIT DEFAULT 1,
    enterprise_ncd_pack_version NVARCHAR(MAX),
    is_archived BIT DEFAULT 0
);
END;

IF OBJECT_ID(N'crm.crm_payments', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_payments] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    payment_ref NVARCHAR(200) UNIQUE NOT NULL,
    beneficiary_id UNIQUEIDENTIFIER NOT NULL,
    instrument_id UNIQUEIDENTIFIER,
    corridor_id UNIQUEIDENTIFIER,
    amount NUMERIC(20, 2) NOT NULL,
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    status NVARCHAR(MAX) DEFAULT 'PENDING',
    payment_type NVARCHAR(MAX) DEFAULT 'EFT',
    value_date DATE,
    settlement_date DATE,
    narrative NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    uetr NVARCHAR(MAX),
    message_type NVARCHAR(MAX),
    wrap_mt103 BIT DEFAULT 0,
    payroll_run_ref NVARCHAR(MAX),
    payroll_employee_id UNIQUEIDENTIFIER,
    purpose_code NVARCHAR(MAX),
    payslip_template NVARCHAR(MAX),
    from_account NVARCHAR(MAX),
    to_account NVARCHAR(MAX),
    sovereign_registration_number NVARCHAR(MAX),
    destination_kore_id NVARCHAR(MAX)
);
END;

IF OBJECT_ID(N'crm.crm_pipeline_stages', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_pipeline_stages] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    name NVARCHAR(MAX) NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    stage_type NVARCHAR(MAX) DEFAULT 'OPEN',
    pipeline_name NVARCHAR(MAX) DEFAULT 'DEFAULT',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_pipeline_deals', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_pipeline_deals] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    deal_ref NVARCHAR(200) UNIQUE NOT NULL,
    title NVARCHAR(MAX) NOT NULL,
    contact_id UNIQUEIDENTIFIER,
    beneficiary_id UNIQUEIDENTIFIER,
    stage_id UNIQUEIDENTIFIER NOT NULL,
    value NUMERIC(20, 2) DEFAULT 0,
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    probability INTEGER DEFAULT 0,
    expected_close DATE,
    owner_m365_id NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'OPEN',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_revenue_records', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_revenue_records] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    revenue_ref NVARCHAR(200) UNIQUE NOT NULL,
    deal_id UNIQUEIDENTIFIER,
    contact_id UNIQUEIDENTIFIER,
    beneficiary_id UNIQUEIDENTIFIER,
    amount NUMERIC(20, 2) NOT NULL,
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    revenue_type NVARCHAR(MAX) DEFAULT 'FEE',
    period_start DATE,
    period_end DATE,
    recognition_date DATE,
    status NVARCHAR(MAX) DEFAULT 'RECOGNIZED',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_essl_records', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_essl_records] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    essl_ref NVARCHAR(200) UNIQUE NOT NULL,
    instrument_id UNIQUEIDENTIFIER,
    beneficiary_id UNIQUEIDENTIFIER NOT NULL,
    corridor_id UNIQUEIDENTIFIER,
    lifecycle_stage NVARCHAR(MAX) DEFAULT 'INITIATED',
    settlement_type NVARCHAR(MAX) DEFAULT 'DVP',
    trade_date DATE,
    settlement_date DATE,
    amount NUMERIC(20, 2),
    currency NVARCHAR(MAX) DEFAULT 'ZAR',
    counterparty_bic NVARCHAR(MAX),
    csd_reference NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'PENDING',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_liquidity_positions', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_liquidity_positions] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    position_ref NVARCHAR(200) UNIQUE NOT NULL,
    bank_entity_id UNIQUEIDENTIFIER,
    corridor_id UNIQUEIDENTIFIER,
    beneficiary_id UNIQUEIDENTIFIER,
    currency NVARCHAR(MAX) NOT NULL,
    nostro_balance NUMERIC(20, 2) DEFAULT 0,
    vostro_balance NUMERIC(20, 2) DEFAULT 0,
    available_credit NUMERIC(20, 2) DEFAULT 0,
    intraday_limit NUMERIC(20, 2) DEFAULT 0,
    utilization_pct NUMERIC(5, 2) DEFAULT 0,
    position_type NVARCHAR(MAX) DEFAULT 'NOSTRO',
    as_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_m365_users', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_m365_users] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    m365_user_id NVARCHAR(200) UNIQUE NOT NULL,
    display_name NVARCHAR(MAX),
    email NVARCHAR(MAX),
    job_title NVARCHAR(MAX),
    department NVARCHAR(MAX),
    office_location NVARCHAR(MAX),
    account_enabled BIT DEFAULT 1,
    contact_id UNIQUEIDENTIFIER,
    synced_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_m365_sync_log', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_m365_sync_log] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    sync_type NVARCHAR(MAX) NOT NULL,
    status NVARCHAR(MAX) DEFAULT 'OK',
    records_synced INTEGER DEFAULT 0,
    error_msg NVARCHAR(MAX),
    started_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    finished_at DATETIMEOFFSET(6)
);
END;

IF OBJECT_ID(N'crm.crm_payroll_employees', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_payroll_employees] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    employee_id NVARCHAR(200) UNIQUE NOT NULL,
    full_name NVARCHAR(MAX) NOT NULL,
    position NVARCHAR(MAX) NOT NULL,
    department NVARCHAR(MAX),
    salary_usd NUMERIC(12, 2) NOT NULL DEFAULT 0,
    currency NVARCHAR(MAX) NOT NULL DEFAULT 'USD',
    email NVARCHAR(MAX),
    username NVARCHAR(MAX),
    status NVARCHAR(MAX) NOT NULL DEFAULT 'ACTIVE',
    start_date DATE,
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    account_number NVARCHAR(MAX),
    bank_name NVARCHAR(MAX),
    branch_code NVARCHAR(MAX),
    swift_bic NVARCHAR(MAX),
    iban NVARCHAR(MAX),
    beneficiary_id UNIQUEIDENTIFIER,
    welcome_sent_at DATETIMEOFFSET(6),
    m365_object_id NVARCHAR(MAX),
    recovery_email NVARCHAR(MAX),
    physical_address NVARCHAR(MAX),
    payslip_generated_at DATETIMEOFFSET(6),
    payslip_artifact_dir NVARCHAR(MAX),
    beneficial_holder NVARCHAR(MAX),
    kore_id NVARCHAR(MAX)
);
END;

IF OBJECT_ID(N'crm.crm_emergency_payroll_cases', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_emergency_payroll_cases] (
    case_id NVARCHAR(200) PRIMARY KEY,
    ticket_id NVARCHAR(200) UNIQUE NOT NULL,
    correlation_id NVARCHAR(MAX),
    payload NVARCHAR(MAX) NOT NULL,
    execution_status NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_payroll_runs', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_payroll_runs] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    run_ref NVARCHAR(200) UNIQUE NOT NULL,
    period_label NVARCHAR(MAX) NOT NULL,
    value_date DATE NOT NULL,
    total_employees INTEGER DEFAULT 0,
    total_paid_usd NUMERIC(14, 2) DEFAULT 0,
    skipped INTEGER DEFAULT 0,
    status NVARCHAR(MAX) NOT NULL DEFAULT 'COMPLETED',
    run_by NVARCHAR(MAX) DEFAULT 'system',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_benefit_schemes', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_benefit_schemes] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    scheme_code NVARCHAR(200) UNIQUE NOT NULL,
    name NVARCHAR(MAX) NOT NULL,
    category NVARCHAR(MAX) NOT NULL,
    description NVARCHAR(MAX),
    value_type NVARCHAR(MAX) NOT NULL DEFAULT 'FIXED_MONTHLY',
    value_usd NUMERIC(12, 2) DEFAULT 0,
    pct_salary NUMERIC(5, 2) DEFAULT 0,
    token_amount NUMERIC(16, 4) DEFAULT 0,
    eligibility NVARCHAR(MAX) DEFAULT 'ALL',
    taxable BIT DEFAULT 1,
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_employee_benefits', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_employee_benefits] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    employee_id NVARCHAR(200) NOT NULL,
    scheme_code NVARCHAR(200) NOT NULL,
    override_value NUMERIC(12, 2),
    enrolled_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    notes NVARCHAR(MAX),
    UNIQUE (employee_id, scheme_code)
);
END;

IF OBJECT_ID(N'crm.crm_card_loads', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_card_loads] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    load_ref NVARCHAR(200) UNIQUE NOT NULL,
    employee_id NVARCHAR(MAX) NOT NULL,
    card_scheme NVARCHAR(MAX) NOT NULL DEFAULT 'KOREONE-BLACK',
    amount_usd NUMERIC(18, 2) NOT NULL,
    currency NVARCHAR(MAX) NOT NULL DEFAULT 'USD',
    load_type NVARCHAR(MAX) NOT NULL DEFAULT 'CREDIT',
    status NVARCHAR(MAX) NOT NULL DEFAULT 'ACTIVE',
    loaded_by NVARCHAR(MAX) DEFAULT 'system',
    notes NVARCHAR(MAX),
    loaded_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    card_number NVARCHAR(MAX),
    rail_type NVARCHAR(MAX) DEFAULT 'KOREONE',
    card_cvv NVARCHAR(MAX),
    card_expiry_mmyy NVARCHAR(MAX),
    card_form NVARCHAR(MAX) DEFAULT 'PHYSICAL',
    parent_load_ref NVARCHAR(MAX),
    delivery_address NVARCHAR(MAX),
    delivery_city NVARCHAR(MAX),
    delivery_postcode NVARCHAR(MAX),
    delivery_country NVARCHAR(MAX),
    address_source NVARCHAR(MAX),
    address_synced_at DATETIMEOFFSET(6),
    activated_at DATETIMEOFFSET(6),
    activated_by NVARCHAR(MAX),
    sovereign_stack_ref NVARCHAR(MAX),
    sovereign_lick_signature NVARCHAR(MAX)
);
END;

IF OBJECT_ID(N'crm.crm_cases', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_cases] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    reference NVARCHAR(200) UNIQUE NOT NULL,
    kind NVARCHAR(MAX) NOT NULL DEFAULT 'CASE',
    desk NVARCHAR(MAX) NOT NULL DEFAULT 'SUPPORT',
    subject NVARCHAR(MAX) NOT NULL,
    description NVARCHAR(MAX),
    category NVARCHAR(MAX),
    priority NVARCHAR(MAX) NOT NULL DEFAULT 'MEDIUM',
    severity NVARCHAR(MAX),
    status NVARCHAR(MAX) NOT NULL DEFAULT 'OPEN',
    contact_id UNIQUEIDENTIFIER,
    requester_email NVARCHAR(MAX),
    requester_name NVARCHAR(MAX),
    assignee_email NVARCHAR(MAX),
    desk_email NVARCHAR(MAX),
    correlation_id NVARCHAR(MAX),
    source NVARCHAR(MAX) DEFAULT 'PORTAL',
    tags NVARCHAR(MAX),
    sla_due_at DATETIMEOFFSET(6),
    resolved_at DATETIMEOFFSET(6),
    closed_at DATETIMEOFFSET(6),
    created_by NVARCHAR(MAX) DEFAULT 'system',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_case_events', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_case_events] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    case_id UNIQUEIDENTIFIER NOT NULL,
    event_type NVARCHAR(MAX) NOT NULL,
    body NVARCHAR(MAX),
    meta NVARCHAR(MAX),
    actor NVARCHAR(MAX) DEFAULT 'system',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_cards', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_cards] (
    billing_address NVARCHAR(MAX),
    billing_city NVARCHAR(MAX),
    billing_postcode NVARCHAR(MAX),
    billing_country NVARCHAR(MAX),
    address_source NVARCHAR(MAX),
    address_synced_at DATETIMEOFFSET(6),
    activated_at DATETIMEOFFSET(6),
    activated_by NVARCHAR(MAX),
    sovereign_stack_ref NVARCHAR(MAX),
    sovereign_lick_signature NVARCHAR(MAX),
    card_number NVARCHAR(MAX),
    card_cvv NVARCHAR(MAX),
    card_expiry_mmyy NVARCHAR(MAX),
    card_bin NVARCHAR(MAX),
    card_issued_at DATETIMEOFFSET(6),
    employee_id NVARCHAR(MAX),
    payroll_load_ref NVARCHAR(MAX),
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    card_type NVARCHAR(MAX) DEFAULT 'DEBIT',
    network NVARCHAR(MAX) DEFAULT 'VISA',
    last_four NVARCHAR(MAX),
    holder_name NVARCHAR(MAX),
    beneficiary_id NVARCHAR(MAX),
    account_id UNIQUEIDENTIFIER,
    currency NVARCHAR(MAX) DEFAULT 'USD',
    credit_limit NUMERIC(24, 8) DEFAULT 0,
    available_balance NUMERIC(24, 8) DEFAULT 0,
    expiry_month INTEGER,
    expiry_year INTEGER,
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_card_fund_settlements', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_card_fund_settlements] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    uetr NVARCHAR(200) UNIQUE NOT NULL,
    settlement_ref NVARCHAR(200) UNIQUE NOT NULL,
    card_id UNIQUEIDENTIFIER NOT NULL,
    source_vault_id UNIQUEIDENTIFIER NOT NULL,
    source_vault_ref NVARCHAR(MAX),
    amount NUMERIC(24, 8) NOT NULL,
    currency NVARCHAR(MAX) NOT NULL,
    pasa_rail_crossed BIT NOT NULL DEFAULT 0,
    pasa_crossing_timestamp DATETIMEOFFSET(6),
    -- W20-BOOL: defaults minted unevidenced states; honest floors instead.
    node_desk_status NVARCHAR(MAX) NOT NULL DEFAULT 'UNVERIFIED',
    apo_state NVARCHAR(MAX) NOT NULL DEFAULT 'NOT_EVIDENCED',
    apo_visible_at DATETIMEOFFSET(6),
    apo_dependable_at DATETIMEOFFSET(6),
    apo_available_at DATETIMEOFFSET(6),
    apo_spendable_at DATETIMEOFFSET(6),
    sovereign_stack_ref NVARCHAR(MAX),
    sovereign_lick_signature NVARCHAR(MAX),
    korechain_anchor NVARCHAR(MAX),
    correlation_id NVARCHAR(MAX),
    actor NVARCHAR(MAX),
    notes NVARCHAR(MAX),
    metadata NVARCHAR(MAX) DEFAULT CAST('{}' AS NVARCHAR(MAX)),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_banking_accounts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_banking_accounts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    account_number NVARCHAR(MAX) NOT NULL,
    iban NVARCHAR(MAX),
    bank_id UNIQUEIDENTIFIER,
    bank_name NVARCHAR(MAX),
    account_type NVARCHAR(MAX) DEFAULT 'CURRENT',
    currency NVARCHAR(MAX) DEFAULT 'USD',
    balance NUMERIC(24, 8) DEFAULT 0,
    swift_bic NVARCHAR(MAX),
    beneficiary_id NVARCHAR(MAX),
    purpose NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_treasuries', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_treasuries] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    treasury_id NVARCHAR(200) UNIQUE DEFAULT 'TREAS-' + CAST(NEWID() AS NVARCHAR(MAX)),
    name NVARCHAR(MAX) NOT NULL,
    bank_id UNIQUEIDENTIFIER,
    bank_name NVARCHAR(MAX),
    treasury_type NVARCHAR(MAX) DEFAULT 'OPERATING',
    currency NVARCHAR(MAX) DEFAULT 'USD',
    total_value NUMERIC(24, 8) DEFAULT 0,
    available_balance NUMERIC(24, 8) DEFAULT 0,
    counterparty_bic NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_rails', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_rails] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    rail_id NVARCHAR(200) UNIQUE DEFAULT 'RAIL-' + CAST(NEWID() AS NVARCHAR(MAX)),
    name NVARCHAR(MAX) NOT NULL,
    rail_type NVARCHAR(MAX) NOT NULL,
    region NVARCHAR(MAX) DEFAULT 'GLOBAL',
    settlement_type NVARCHAR(MAX) DEFAULT 'GROSS',
    supported_currencies NVARCHAR(MAX) DEFAULT '[]',
    cut_off_time NVARCHAR(MAX),
    max_transaction_amount NUMERIC(24, 8),
    fee_basis_points INTEGER DEFAULT 0,
    is_enabled BIT DEFAULT 1,
    is_live BIT DEFAULT 0,
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_toggles', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_toggles] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    toggle_key NVARCHAR(200) UNIQUE NOT NULL,
    name NVARCHAR(MAX),
    description NVARCHAR(MAX),
    [group] NVARCHAR(MAX) DEFAULT 'General',
    affected_services NVARCHAR(MAX) DEFAULT '[]',
    is_on BIT DEFAULT 0,
    changed_by NVARCHAR(MAX),
    changed_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_vaults', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_vaults] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    vault_id NVARCHAR(200) UNIQUE DEFAULT 'VLT-' + CAST(NEWID() AS NVARCHAR(MAX)),
    name NVARCHAR(MAX) NOT NULL,
    vault_type NVARCHAR(MAX) DEFAULT 'VAULT_FIAT',
    currency NVARCHAR(MAX) NOT NULL,
    balance NUMERIC(24, 8) DEFAULT 0,
    instrument_id UNIQUEIDENTIFIER,
    instrument_name NVARCHAR(MAX),
    beneficiary_id NVARCHAR(MAX),
    paired_vault_id UNIQUEIDENTIFIER,
    is_tokenised BIT DEFAULT 0,
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_wallets', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_wallets] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    wallet_address NVARCHAR(200) UNIQUE,
    wallet_type NVARCHAR(MAX) DEFAULT 'CRYPTO',
    network NVARCHAR(MAX),
    currency NVARCHAR(MAX),
    balance NUMERIC(30, 12) DEFAULT 0,
    beneficiary_id NVARCHAR(MAX),
    label NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_overdrafts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_overdrafts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    overdraft_ref NVARCHAR(200) UNIQUE DEFAULT 'OD-' + CAST(NEWID() AS NVARCHAR(MAX)),
    beneficiary_id NVARCHAR(MAX),
    beneficiary_name NVARCHAR(MAX),
    account_id UNIQUEIDENTIFIER,
    account_number NVARCHAR(MAX),
    currency NVARCHAR(MAX) DEFAULT 'USD',
    approved_limit NUMERIC(24, 8) DEFAULT 0,
    utilized_amount NUMERIC(24, 8) DEFAULT 0,
    interest_rate NUMERIC(8, 4),
    review_date DATE,
    expiry_date DATE,
    notes NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_crypto_transactions', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_crypto_transactions] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    tx_hash NVARCHAR(200) UNIQUE,
    tx_type NVARCHAR(MAX) NOT NULL,
    wallet_address NVARCHAR(MAX),
    from_address NVARCHAR(MAX),
    asset NVARCHAR(MAX) NOT NULL,
    currency NVARCHAR(MAX),
    amount NUMERIC(30, 12) NOT NULL,
    network NVARCHAR(MAX),
    counterparty_address NVARCHAR(MAX),
    gas_fee NUMERIC(30, 12),
    block_number BIGINT,
    beneficiary_id NVARCHAR(MAX),
    vault_id UNIQUEIDENTIFIER,
    payment_ref NVARCHAR(MAX),
    notes NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'PENDING',
    confirmed_at DATETIMEOFFSET(6),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_nostro_accounts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_nostro_accounts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    nostro_ref NVARCHAR(200) UNIQUE NOT NULL,
    account_number NVARCHAR(MAX) NOT NULL,
    bank_name NVARCHAR(MAX) NOT NULL,
    swift_bic NVARCHAR(MAX),
    currency NVARCHAR(MAX) NOT NULL,
    balance NUMERIC(24, 8) DEFAULT 0,
    credit_line NUMERIC(24, 8) DEFAULT 0,
    account_type NVARCHAR(MAX) DEFAULT 'NOSTRO',
    correspondent_bank NVARCHAR(MAX),
    beneficiary_id NVARCHAR(MAX),
    bank_entity_id UNIQUEIDENTIFIER,
    relationship_manager NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_vostro_accounts', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_vostro_accounts] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    vostro_ref NVARCHAR(200) UNIQUE NOT NULL,
    account_number NVARCHAR(MAX) NOT NULL,
    bank_name NVARCHAR(MAX) NOT NULL,
    swift_bic NVARCHAR(MAX),
    currency NVARCHAR(MAX) NOT NULL,
    balance NUMERIC(24, 8) DEFAULT 0,
    credit_line NUMERIC(24, 8) DEFAULT 0,
    account_type NVARCHAR(MAX) DEFAULT 'VOSTRO',
    correspondent_bank NVARCHAR(MAX),
    beneficiary_id NVARCHAR(MAX),
    bank_entity_id UNIQUEIDENTIFIER,
    relationship_manager NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_institution_branches', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_institution_branches] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    institution_id UNIQUEIDENTIFIER NOT NULL,
    branch_name NVARCHAR(MAX) NOT NULL,
    branch_code NVARCHAR(MAX),
    bic NVARCHAR(MAX),
    country NVARCHAR(MAX),
    address NVARCHAR(MAX),
    contact_email NVARCHAR(MAX),
    contact_phone NVARCHAR(MAX),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_enterprise_sovereign_ncd] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    instrument_id NVARCHAR(200) UNIQUE NOT NULL,
    instrument_type NVARCHAR(MAX) NOT NULL DEFAULT 'ENTERPRISE_SOVEREIGN_NCD',
    name NVARCHAR(MAX) NOT NULL,
    isin NVARCHAR(MAX),
    cusip NVARCHAR(MAX),
    cins NVARCHAR(MAX),
    omega777_id NVARCHAR(MAX),
    kore_id NVARCHAR(MAX),
    issuer NVARCHAR(MAX),
    issuer_lei NVARCHAR(MAX),
    issuer_bic NVARCHAR(MAX),
    holder NVARCHAR(MAX),
    holder_lei NVARCHAR(MAX),
    beneficiary_id UNIQUEIDENTIFIER,
    corporate_entity NVARCHAR(MAX),
    corporate_lei NVARCHAR(MAX),
    corporate_jurisdiction NVARCHAR(MAX),
    corporate_registration_number NVARCHAR(MAX),
    currency NVARCHAR(MAX) DEFAULT 'USD',
    face_value NUMERIC(24, 8),
    coupon_rate NUMERIC(10, 6),
    maturity_date DATE,
    issue_date DATE DEFAULT GETDATE(),
    status NVARCHAR(MAX) DEFAULT 'ACTIVE',
    lick_class NVARCHAR(MAX) DEFAULT 'ENTERPRISE_FULL_STACK',
    lick_standard BIT DEFAULT 1,
    lick_uv BIT DEFAULT 1,
    lick_omni_view BIT DEFAULT 1,
    lick_omega_celestial BIT DEFAULT 1,
    lick_omega_ultra_prime BIT DEFAULT 1,
    lick_sovereign BIT DEFAULT 1,
    lick_liquidity BIT DEFAULT 1,
    lick_settlement BIT DEFAULT 1,
    lick_authentication_ref NVARCHAR(MAX),
    lick_hmac_key_ref NVARCHAR(MAX) DEFAULT 'azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY',
    uv_standard BIT DEFAULT 1,
    uv_omni_view BIT DEFAULT 1,
    uv_quantum_global BIT DEFAULT 1,
    uv_omega_celestial BIT DEFAULT 1,
    uv_sovereign BIT DEFAULT 1,
    uv_authentication_ref NVARCHAR(MAX),
    uv_seal_class NVARCHAR(MAX) DEFAULT 'ENTERPRISE_FULL_UV',
    enterprise_grade NVARCHAR(MAX) DEFAULT 'WORLD_EXPERT_ENTERPRISE',
    enterprise_modifiers NVARCHAR(MAX) DEFAULT '["LICK_FULL_STACK", "UV_FULL_STACK", "SWIFT_MT103_REGISTERED", "SWIFT_PACS008_REGISTERED", "SWIFT_MT950_RECONCILED", "CLEARSTREAM_REGISTERED", "EUROCLEAR_REGISTERED", "BINANCE_REGISTERED", "OKX_REGISTERED", "BLOOMBERG_INDEXED", "ISIN_REGISTERED", "CUSIP_REGISTERED", "TOKENISED_KORENET_EVM", "SOVEREIGN_CERTIFIED", "OMEGA777_STAMPED", "OMEGA_INFINITY_SEALED", "QUANTUM_COMPLIANCE_VERIFIED", "ONEKORE_NETWORKED", "SATOSHI_SETTLEMENT_ENABLED", "T0_SETTLEMENT", "KORENET_ORCHESTRATOR_INTEGRATED", "SENTINEL_MONITORED", "APEX_AUDIT_TRAIL", "ENTERPRISE_PASSPORT_ISSUED", "UNIVERSAL_SYMBOLIC_REGISTRY", "GYRO_REBALANCER_LINKED", "ULL_LIQUIDITY_ENGINE_LINKED", "MASL_COMPLIANCE_ACTIVE", "QCE_SIGMA_VERIFIED", "NCD_PACK_V1_STANDARD", "LEDGER_RECON_ACTIVE", "NOSTRO_RECON_ACTIVE", "LOCATION_OF_FUNDS_REGISTERED"]',
    enterprise_korenet_integration BIT DEFAULT 1,
    enterprise_lick_full_stack BIT DEFAULT 1,
    enterprise_uv_full_stack BIT DEFAULT 1,
    enterprise_orchestration_ref NVARCHAR(MAX),
    enterprise_settlement_protocol NVARCHAR(MAX) DEFAULT 'SATOSHI_T0',
    enterprise_clearing_protocol NVARCHAR(MAX) DEFAULT 'KORENET_SWIFT',
    enterprise_registry_sync BIT DEFAULT 1,
    enterprise_ncd_pack_version NVARCHAR(MAX) DEFAULT 'Kore Nation Final NCD Pack v1.0',
    euroclear_isin NVARCHAR(MAX),
    clearstream_isin NVARCHAR(MAX),
    bloomberg_ticker NVARCHAR(MAX),
    bloomberg_id NVARCHAR(MAX),
    binance_account_id NVARCHAR(MAX),
    okx_trading_symbol NVARCHAR(MAX),
    smart_contract_address NVARCHAR(MAX),
    smart_contract_network NVARCHAR(MAX) DEFAULT 'KoreNet EVM',
    is_tokenised BIT DEFAULT 1,
    is_globally_searchable BIT DEFAULT 1,
    sovereign_certified BIT DEFAULT 1,
    ncd_pack_long_form BIT DEFAULT 1,
    ncd_pack_ownership_cert BIT DEFAULT 1,
    ncd_pack_pacs008 BIT DEFAULT 1,
    ncd_pack_mt103 BIT DEFAULT 1,
    ncd_pack_mt950 BIT DEFAULT 1,
    ncd_pack_balance_sheet BIT DEFAULT 1,
    ncd_pack_black_screen BIT DEFAULT 1,
    ncd_pack_isin BIT DEFAULT 1,
    ncd_pack_clearstream BIT DEFAULT 1,
    ncd_pack_euroclear BIT DEFAULT 1,
    ncd_pack_binance BIT DEFAULT 1,
    ncd_pack_tokenisation BIT DEFAULT 1,
    ncd_pack_pof BIT DEFAULT 1,
    ncd_pack_ledger_recon BIT DEFAULT 1,
    ncd_pack_nostro_recon BIT DEFAULT 1,
    ncd_pack_location_of_funds BIT DEFAULT 1,
    notes NVARCHAR(MAX),
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_payroll_mt199_log', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_payroll_mt199_log] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    run_ref NVARCHAR(MAX) NOT NULL,
    employee_id NVARCHAR(MAX) NOT NULL,
    mt199_ref NVARCHAR(200) UNIQUE NOT NULL,
    sender_bic NVARCHAR(MAX) NOT NULL,
    receiver_bic NVARCHAR(MAX),
    amount NUMERIC(14, 2) NOT NULL,
    currency NVARCHAR(MAX) NOT NULL DEFAULT 'USD',
    value_date DATE NOT NULL,
    narrative NVARCHAR(MAX),
    raw_mt199 NVARCHAR(MAX),
    api_status NVARCHAR(MAX),
    api_response NVARCHAR(MAX),
    sovereign_compensated BIT NOT NULL DEFAULT 1,
    stubs_emitted BIT NOT NULL DEFAULT 0,
    created_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME(),
    purpose_code NVARCHAR(MAX)
);
END;

IF OBJECT_ID(N'crm.crm_payroll_settings', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_payroll_settings] (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    config_key NVARCHAR(200) UNIQUE NOT NULL,
    config_value NVARCHAR(MAX) NOT NULL,
    locked BIT NOT NULL DEFAULT 1,
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_schema_migrations', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_schema_migrations] (
    id BIGINT PRIMARY KEY IDENTITY(1, 1),
    batch NVARCHAR(MAX) NOT NULL,
    stmt_index INTEGER NOT NULL,
    fingerprint NVARCHAR(MAX) NOT NULL,
    status NVARCHAR(MAX) NOT NULL CHECK (status IN ('ok', 'skipped', 'failed')),
    error_msg NVARCHAR(MAX),
    applied_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF OBJECT_ID(N'crm.crm_sql_schema_versions', N'U') IS NULL CREATE TABLE crm.crm_sql_schema_versions (version nvarchar(128) NOT NULL PRIMARY KEY, applied_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME());

IF NOT EXISTS (SELECT 1 FROM crm.crm_sql_schema_versions WHERE version=N'crm-main-sqlserver-v1') INSERT INTO crm.crm_sql_schema_versions(version) VALUES(N'crm-main-sqlserver-v1');

COMMIT TRANSACTION;
