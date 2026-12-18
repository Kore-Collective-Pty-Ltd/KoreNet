"""African Bank account data for statement generation."""

BANK_CONFIG = {
    "bank_name": "African Bank Limited",
    "bank_legal_name": "African Bank Limited",
    "registration": "2014/176899/06",
    "swift_code": "AFRCZAJJ",
    "branch_code": "430000",
    "branch_name": "African Bank Corporate Centre",
    "branch_address": "59 16th Road, Midrand, 1685, South Africa",
    "fsp_number": "45616",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 11 256 9000",
    "fax": "+27 11 256 9100",
    "brand_color": "#FF6600",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "AFRIBANK-TREASURY-001",
        "account_number": "43000727501",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY",
        "category": "TREASURY",
        "currency": "ZAR",
        "balance": "1000000000.00",
        "credit_line": "20000000000.00",
        "credit_line_type": "Sovereign Treasury Credit Facility",
        "liquidity_pool": "AFRIBANK-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Sipho Mahlangu",
        "bank_officer": "Fatima Moosa",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "AFRIBANK-OPS-001",
        "account_number": "43000727512",
        "account_holder": "Kore Collective Pty Ltd - Operational",
        "account_type": "Corporate Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "250000000.00",
        "credit_line": "250000000.00",
        "credit_line_type": "Corporate Overdraft",
        "liquidity_pool": "AFRIBANK-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Sipho Mahlangu",
        "bank_officer": "Fatima Moosa",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "AFRIBANK-OPS-002",
        "account_number": "43000838623",
        "account_holder": "Strategic Five Pty Ltd - African Bank",
        "account_type": "Business Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "100000000.00",
        "credit_line": "100000000.00",
        "credit_line_type": "Business Overdraft",
        "liquidity_pool": "AFRIBANK-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Sipho Mahlangu",
        "bank_officer": "Fatima Moosa",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "authorized_signers": ["General Benjii", "BW Maiden"],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            "43000727501",
            "43000727512",
            "43000838623",
        ],
    },
]
