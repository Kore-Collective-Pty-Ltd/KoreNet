"""Bidvest Bank account data for statement generation."""

BANK_CONFIG = {
    "bank_name": "Bidvest Bank Limited",
    "bank_legal_name": "Bidvest Bank Limited",
    "registration": "2000/006478/06",
    "swift_code": "BIDBZAJJ",
    "branch_code": "462005",
    "branch_name": "Bidvest Bank Corporate Centre",
    "branch_address": "Bidvest House, 18 Crescent Drive, Melrose Arch, Johannesburg, 2196, South Africa",
    "fsp_number": "7513",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 11 407 3000",
    "fax": "+27 11 407 3100",
    "brand_color": "#003366",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "BIDVEST-TREASURY-001",
        "account_number": "46200751291",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY",
        "category": "TREASURY",
        "currency": "ZAR",
        "balance": "1000000000.00",
        "credit_line": "20000000000.00",
        "credit_line_type": "Sovereign Treasury Credit Facility",
        "liquidity_pool": "BIDVEST-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Johan van der Merwe",
        "bank_officer": "Ayanda Zulu",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "BIDVEST-OPS-001",
        "account_number": "34758603401",
        "account_holder": "SWV Brothers Pty Ltd",
        "account_type": "Business Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "100000000.00",
        "credit_line": "100000000.00",
        "credit_line_type": "Business Overdraft",
        "liquidity_pool": "BIDVEST-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Johan van der Merwe",
        "bank_officer": "Ayanda Zulu",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "BIDVEST-OPS-002",
        "account_number": "46200751302",
        "account_holder": "Kore Collective Pty Ltd - Operational",
        "account_type": "Corporate Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "250000000.00",
        "credit_line": "250000000.00",
        "credit_line_type": "Corporate Overdraft",
        "liquidity_pool": "BIDVEST-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Johan van der Merwe",
        "bank_officer": "Ayanda Zulu",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "authorized_signers": ["General Benjii", "BW Maiden"],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            "46200751291",
            "34758603401",
            "46200751302",
        ],
    },
]
