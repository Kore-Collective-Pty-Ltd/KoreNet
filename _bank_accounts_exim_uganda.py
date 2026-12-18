"""Exim Bank (Uganda) Limited account data for statement generation.

Sourced from: EXIM_Uganda_Comprehensive_KIP_Pack artifacts,
_generate_uganda_payments_summary.py,
Infrastructure/edge-nodes/configs/uganda_exim_bank_uganda.yaml.
"""

BANK_CONFIG = {
    "bank_name": "Exim Bank (Uganda) Limited",
    "bank_legal_name": "Exim Bank (Uganda) Limited",
    "registration": "BOU-LIC-EXIM_BANK_UGANDA",
    "swift_code": "EXTNUGKA",
    "branch_code": "N/A",
    "branch_name": "Exim Bank Uganda Head Office",
    "branch_address": "Exim Bank Building, 6 Hannington Road, Kampala, Uganda",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Uganda",
    "phone": "+256 41 434 8383",
    "brand_color": "#1F4E79",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "EXIM-UG-TREASURY-USD-001",
        "account_number": "EXIM-UG-TREASURY-USD-001",
        "account_holder": "Kore Collective Pty Ltd - EXIM Uganda Treasury",
        "account_type": "Treasury Account (USD)",
        "category": "TREASURY",
        "currency": "USD",
        "balance": "10020000.00",
        "credit_line": "0.00",
        "credit_line_type": "Treasury Facility",
        "liquidity_pool": "EXIM-UG-USD-POOL",
        "liquidity_pool_capacity": "1000000000.00",
        "vault_id": "EXIM-UG-TREASURY-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "EXIM-UG-OPS-UGX-001",
        "account_number": "EXIM-UG-OPS-UGX-001",
        "account_holder": "Kore Collective Pty Ltd - EXIM Uganda Operations",
        "account_type": "Operational Account (UGX)",
        "category": "OPERATIONAL",
        "currency": "UGX",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "UNISS/EFT Settlement",
        "liquidity_pool": "EXIM-UG-UGX-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "EXIM-UG-TREASURY-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "EXIM-UG-TREASURY-VAULT",
        "vault_name": "EXIM Uganda Treasury Vault",
        "vault_type": "TREASURY",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "10020000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["EXIM-UG-TREASURY-USD-001", "EXIM-UG-OPS-UGX-001"],
    },
]
