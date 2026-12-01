"""Standard Lesotho Bank (SBICLSMX) — sourced from
execute_standard_bank_treasury_1b_zar_quantum_quantity_lesotho_t0.py (ZA->LS
corridor, 1B ZAR) and config/accounts/correspondents/africa_south.json."""

BANK_CONFIG = {
    "bank_name": "Standard Lesotho Bank",
    "bank_legal_name": "Standard Lesotho Bank Limited",
    "registration": "N/A",
    "swift_code": "SBICLSMX",
    "branch_code": "N/A",
    "branch_name": "Standard Lesotho Bank Head Office",
    "branch_address": "Standard Lesotho Bank Centre, Kingsway, Maseru, Lesotho",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Lesotho",
    "phone": "+266 2221 2233",
    "brand_color": "#0033A0",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "SBICLSMX-TREASURY-001",
        "account_number": "SBICLSMX-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - Lesotho Treasury",
        "account_type": "Treasury Account (LSL)",
        "category": "TREASURY",
        "currency": "LSL",
        "balance": "1000000000.00",
        "credit_line": "0.00",
        "credit_line_type": "ZA-LS Corridor Facility",
        "liquidity_pool": "SBICLSMX-LSL-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "SBICLSMX_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "SBICLSMX_CORRIDOR",
        "vault_name": "Standard Lesotho Bank Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "LSL",
        "total_value": "1000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["SBICLSMX-TREASURY-001"],
    },
]
