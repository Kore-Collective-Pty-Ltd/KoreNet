"""Capitec Business Bank account data for statement generation."""

BANK_CONFIG = {
    "bank_name": "Capitec Business Bank",
    "bank_legal_name": "Capitec Bank Limited (trading as Capitec Business)",
    "registration": "1980/003695/06",
    "swift_code": "CABLZAJJ",
    "branch_code": "470010",
    "branch_name": "Capitec Business Banking Centre",
    "branch_address": "5 Neutron Avenue, Techno Park, Stellenbosch, 7600, South Africa",
    "fsp_number": "46669",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 21 809 0935",
    "fax": "+27 21 809 0900",
    "brand_color": "#E31837",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "CAPITEC-BIZ-TREASURY-001",
        "account_number": "1053597150",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Commercial Treasury Account",
        "category": "TREASURY",
        "currency": "ZAR",
        "balance": "1000000000.00",
        "credit_line": "20000000000.00",
        "credit_line_type": "Commercial Treasury Credit Facility",
        "liquidity_pool": "CAPITEC-BIZ-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Riaan du Plessis",
        "bank_officer": "Thandiwe Mabaso",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "CAPITEC-BIZ-OPS-001",
        "account_number": "1051983370",
        "account_holder": "Capitec Business - Kore Collective",
        "account_type": "Business Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "250000000.00",
        "credit_line": "250000000.00",
        "credit_line_type": "Business Overdraft",
        "liquidity_pool": "CAPITEC-BIZ-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Riaan du Plessis",
        "bank_officer": "Thandiwe Mabaso",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "CAPITEC-BIZ-OPS-002",
        "account_number": "1052846291",
        "account_holder": "Kore Collective Pty Ltd - Business Ops",
        "account_type": "Business Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "100000000.00",
        "credit_line": "100000000.00",
        "credit_line_type": "Business Overdraft",
        "liquidity_pool": "CAPITEC-BIZ-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Riaan du Plessis",
        "bank_officer": "Thandiwe Mabaso",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "authorized_signers": ["General Benjii", "BW Maiden"],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            "1053597150",
            "1051983370",
            "1052846291",
        ],
    },
]
