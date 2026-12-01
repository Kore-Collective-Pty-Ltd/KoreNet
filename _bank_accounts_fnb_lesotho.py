"""FNB Lesotho (FIRNLSMX) — sourced from
config/accounts/correspondents/africa_south.json."""

BANK_CONFIG = {
    "bank_name": "First National Bank of Lesotho",
    "bank_legal_name": "First National Bank of Lesotho Limited",
    "registration": "N/A",
    "swift_code": "FIRNLSMX",
    "branch_code": "N/A",
    "branch_name": "FNB Lesotho Head Office",
    "branch_address": "FNB Building, Corner Kingsway & Parliament Road, Maseru, Lesotho",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Lesotho",
    "phone": "+266 2224 2222",
    "brand_color": "#005B4F",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "FIRNLSMX-TREASURY-001",
        "account_number": "FIRNLSMX-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - FNB Lesotho Treasury",
        "account_type": "Treasury Account (LSL)",
        "category": "TREASURY",
        "currency": "LSL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Treasury Facility",
        "liquidity_pool": "FIRNLSMX-LSL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "FIRNLSMX_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "FIRNLSMX_CORRIDOR",
        "vault_name": "FNB Lesotho Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "LSL",
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["FIRNLSMX-TREASURY-001"],
    },
]
