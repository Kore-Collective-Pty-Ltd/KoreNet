"""Bank Windhoek Limited account data — sourced from
namibia_corporate_treasury_accounts.json / create_namibia_corporate_treasury_accounts.py."""

BANK_CONFIG = {
    "bank_name": "Bank Windhoek Limited",
    "bank_legal_name": "Bank Windhoek Limited",
    "registration": "N/A",
    "swift_code": "BABORNANX",
    "branch_code": "481872",
    "branch_name": "Bank Windhoek Corporate Banking",
    "branch_address": "Bank Windhoek Building, 262 Independence Avenue, Windhoek, Namibia",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Namibia",
    "phone": "+264 61 299 1200",
    "brand_color": "#8B0000",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "BABORNANX-48181255204",
        "account_number": "48181255204",
        "account_holder": "Bank Windhoek Corporate Treasury - Kore Collective",
        "account_type": "Corporate Treasury Account",
        "category": "TREASURY",
        "currency": "NAD",
        "balance": "5000000000.00",
        "credit_line": "5000000000.00",
        "credit_line_type": "Corporate Credit Facility",
        "liquidity_pool": "LP-BWNAM-KORE-001",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "BANKWINDHOEK-SOVEREIGN-VAULT-20251212",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "BANKWINDHOEK-SOVEREIGN-VAULT-20251212",
        "vault_name": "Bank Windhoek Sovereign Vault",
        "vault_type": "Sovereign Treasury",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "NAD",
        "total_value": "5000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden"],
        "multi_sig_threshold": 1,
        "linked_accounts": ["48181255204"],
    },
]
