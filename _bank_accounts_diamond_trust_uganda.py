"""Diamond Trust Bank Uganda Limited account data for statement generation.

Sourced from: Diamond_Trust_Bank_Uganda_Limited Treasury_Account_Confirmation /
NCD artifacts (NCD-DIAMOND_TRUST_UGANDA-20251228063007),
execute_uganda_banks_26b_eur_ncd_treasury_transfers.py,
Infrastructure/edge-nodes/configs/uganda_diamond_trust_bank_uganda.yaml.
"""

BANK_CONFIG = {
    "bank_name": "Diamond Trust Bank Uganda Limited",
    "bank_legal_name": "Diamond Trust Bank Uganda Limited",
    "registration": "BOU-LIC-DIAMOND_TRUST_BANK_UGANDA",
    "swift_code": "DTKEUGKA",
    "branch_code": "N/A",
    "branch_name": "Diamond Trust Bank Uganda Head Office",
    "branch_address": "DTB Centre, 17-19 Kampala Road, Kampala, Uganda",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Uganda",
    "phone": "+256 41 434 1471",
    "brand_color": "#00563F",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "SOV-DTKEUGKA-TREASURY-EUR",
        "account_number": "SOV-DTKEUGKA-TREASURY-EUR",
        "account_holder": "Kore Collective Pty Ltd - DTB Uganda Treasury",
        "account_type": "NCD Treasury Account (EUR)",
        "category": "TREASURY",
        "currency": "EUR",
        "balance": "26000000000.00",
        "credit_line": "0.00",
        "credit_line_type": "5-Year 5% Coupon NCD",
        "liquidity_pool": "DTKEUGKA-EUR-POOL",
        "liquidity_pool_capacity": "26000000000.00",
        "vault_id": "DTKEUGKA-NCD-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "DTKEUGKA-OPS-UGX-001",
        "account_number": "DTKEUGKA-OPS-UGX-001",
        "account_holder": "Kore Collective Pty Ltd - DTB Uganda Operations",
        "account_type": "Operational Account (UGX)",
        "category": "OPERATIONAL",
        "currency": "UGX",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "UNISS/EFT Settlement",
        "liquidity_pool": "DTKEUGKA-UGX-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "DTKEUGKA-NCD-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "DTKEUGKA-NCD-VAULT",
        "vault_name": "Diamond Trust Uganda NCD Treasury Vault - 26B EUR",
        "vault_type": "NCD_TREASURY",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "EUR",
        "total_value": "26000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["SOV-DTKEUGKA-TREASURY-EUR", "DTKEUGKA-OPS-UGX-001"],
    },
]
