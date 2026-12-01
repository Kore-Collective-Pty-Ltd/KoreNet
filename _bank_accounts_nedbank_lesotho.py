"""Nedbank Lesotho (NEDLLSMX) — sourced from
config/accounts/correspondents/africa_south.json."""

BANK_CONFIG = {
    "bank_name": "Nedbank Lesotho Limited",
    "bank_legal_name": "Nedbank Lesotho Limited",
    "registration": "N/A",
    "swift_code": "NEDLLSMX",
    "branch_code": "N/A",
    "branch_name": "Nedbank Lesotho Head Office",
    "branch_address": "Nedbank Building, 190 Kingsway, Maseru, Lesotho",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Lesotho",
    "phone": "+266 2221 2000",
    "brand_color": "#00703C",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "NEDLLSMX-TREASURY-001",
        "account_number": "NEDLLSMX-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - Nedbank Lesotho Treasury",
        "account_type": "Treasury Account (LSL)",
        "category": "TREASURY",
        "currency": "LSL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Treasury Facility",
        "liquidity_pool": "NEDLLSMX-LSL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "NEDLLSMX_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "NEDLLSMX_CORRIDOR",
        "vault_name": "Nedbank Lesotho Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "LSL",
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["NEDLLSMX-TREASURY-001"],
    },
]
