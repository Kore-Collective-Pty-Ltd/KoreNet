"""Capitec Bank account data for statement generation."""

BANK_CONFIG = {
    "bank_name": "Capitec Bank Limited",
    "bank_legal_name": "Capitec Bank Limited",
    "registration": "1980/003695/06",
    "swift_code": "CABLZAJJ",
    "branch_code": "470010",
    "branch_name": "Capitec Bank Corporate Centre",
    "branch_address": "5 Neutron Avenue, Techno Park, Stellenbosch, 7600, South Africa",
    "fsp_number": "46669",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 21 809 0935",
    "fax": "+27 21 809 0900",
    "brand_color": "#00A3E0",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "CAPITEC-TREASURY-001",
        "account_number": "1560706447",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY",
        "category": "TREASURY",
        "currency": "ZAR",
        "balance": "1000000000.00",
        "credit_line": "20000000000.00",
        "credit_line_type": "Sovereign Treasury Credit Facility",
        "liquidity_pool": "CAPITEC-ZAR-POOL",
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
        "account_id": "CAPITEC-OPS-001",
        "account_number": "0637214661",
        "account_holder": "BW Maiden",
        "account_type": "Savings Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "50000000.00",
        "credit_line": "50000000.00",
        "credit_line_type": "Personal Overdraft",
        "liquidity_pool": "CAPITEC-ZAR-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Riaan du Plessis",
        "bank_officer": "Thandiwe Mabaso",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "CAPITEC-OPS-002",
        "account_number": "1470010382561",
        "account_holder": "Kore Collective Pty Ltd - Operational",
        "account_type": "Business Current Account",
        "category": "OPERATIONAL",
        "currency": "ZAR",
        "balance": "100000000.00",
        "credit_line": "100000000.00",
        "credit_line_type": "Business Overdraft",
        "liquidity_pool": "CAPITEC-ZAR-POOL",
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
            "1560706447",
            "0637214661",
            "1470010382561",
        ],
    },
]
