"""First National Bank of Namibia Limited account data — sourced from
namibia_corporate_treasury_accounts.json / create_namibia_corporate_treasury_accounts.py."""

BANK_CONFIG = {
    "bank_name": "First National Bank of Namibia Limited",
    "bank_legal_name": "First National Bank of Namibia Limited",
    "registration": "N/A",
    "swift_code": "FIRNNANX",
    "branch_code": "282672",
    "branch_name": "FNB Namibia Corporate Banking",
    "branch_address": "FNB House, 27 Independence Avenue, Windhoek, Namibia",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Namibia",
    "phone": "+264 61 299 2000",
    "brand_color": "#004B8D",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "FIRNNANX-62041255202",
        "account_number": "62041255202",
        "account_holder": "FNB Namibia Corporate Treasury - Kore Collective",
        "account_type": "Corporate Treasury Account",
        "category": "TREASURY",
        "currency": "NAD",
        "balance": "5000000000.00",
        "credit_line": "5000000000.00",
        "credit_line_type": "Corporate Credit Facility",
        "liquidity_pool": "LP-FNBNAM-KORE-001",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "FNBNAMIBIA-SOVEREIGN-VAULT-20251212",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "FNBNAMIBIA-SOVEREIGN-VAULT-20251212",
        "vault_name": "FNB Namibia Sovereign Vault",
        "vault_type": "Sovereign Treasury",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "NAD",
        "total_value": "5000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden"],
        "multi_sig_threshold": 1,
        "linked_accounts": ["62041255202"],
    },
]
