"""Central Bank of Lesotho (CBLELSMX) — sourced from
config/accounts/correspondents/africa_south.json."""

BANK_CONFIG = {
    "bank_name": "Central Bank of Lesotho",
    "bank_legal_name": "Central Bank of Lesotho",
    "registration": "Central Bank of Lesotho",
    "swift_code": "CBLELSMX",
    "branch_code": "N/A",
    "branch_name": "Central Bank of Lesotho Head Office",
    "branch_address": "Corner Airport & Moshoeshoe Roads, Maseru, Lesotho",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Lesotho (Central Bank)",
    "phone": "+266 2223 1428",
    "brand_color": "#004B8D",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "CBLELSMX-TREASURY-001",
        "account_number": "CBLELSMX-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - Lesotho Sovereign Corridor",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "currency": "LSL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Sovereign Corridor Facility",
        "liquidity_pool": "CBLELSMX-LSL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "CBLELSMX_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "CBLELSMX_CORRIDOR",
        "vault_name": "Central Bank of Lesotho Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "LSL",
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["CBLELSMX-TREASURY-001"],
    },
]
