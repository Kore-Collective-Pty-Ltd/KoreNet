"""Absa Bank Uganda Limited account data for statement generation.

Sourced from: execute_absa_uganda_treasury_100k_usd_joel_cox.py,
execute_uganda_banks_26b_eur_ncd_treasury_transfers.py,
ABSA_Bank_Uganda_Limited_Treasury_Account_Confirmation artifacts,
Infrastructure/edge-nodes/configs/uganda_absa_bank_uganda.yaml.
"""

BANK_CONFIG = {
    "bank_name": "Absa Bank Uganda Limited",
    "bank_legal_name": "Absa Bank Uganda Limited",
    "registration": "BOU-LIC-ABSA_BANK_UGANDA",
    "swift_code": "BARCUGKX",
    "branch_code": "N/A",
    "branch_name": "Absa Bank Uganda Head Office",
    "branch_address": "2 Hannington Road, Kampala, Uganda",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Uganda",
    "phone": "+256 31 221 8000",
    "brand_color": "#AF0B1C",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "KC-ABSA-UG-TREASURY-USD-001",
        "account_number": "KC-ABSA-UG-TREASURY-USD-001",
        "account_holder": "Kore Collective - ABSA Uganda Treasury Account (USD)",
        "account_type": "Treasury Account (USD)",
        "category": "TREASURY",
        "currency": "USD",
        "balance": "90250000.00",
        "credit_line": "26000000000.00",
        "credit_line_type": "5-Year 5% Coupon NCD Facility (EUR equivalent)",
        "liquidity_pool": "ABSA-UG-USD-POOL",
        "liquidity_pool_capacity": "30000000000.00",
        "vault_id": "ABSA-UGANDA-NCD-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "ABSA-UG-BENEF-6009525287",
        "account_number": "6009525287",
        "account_holder": "Joel Cox Advocate",
        "account_type": "USD Account (linked beneficiary)",
        "category": "OPERATIONAL",
        "currency": "USD",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Beneficiary Linked",
        "liquidity_pool": "ABSA-UG-USD-POOL",
        "liquidity_pool_capacity": "30000000000.00",
        "vault_id": "ABSA-UGANDA-NCD-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "ABSA-UGANDA-NCD-VAULT",
        "vault_name": "ABSA Uganda NCD Treasury Vault - 26B EUR",
        "vault_type": "NCD_TREASURY",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "EUR",
        "total_value": "26000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["KC-ABSA-UG-TREASURY-USD-001", "6009525287"],
    },
]
