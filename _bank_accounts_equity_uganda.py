"""Equity Bank Uganda Ltd account data for statement generation.

Sourced from: create_equity_uganda_10b_vault_escrow.py,
Infrastructure/edge-nodes/configs/uganda_equity_bank_uganda.yaml,
_generate_uganda_payments_summary.py.
"""

BANK_CONFIG = {
    "bank_name": "Equity Bank Uganda Ltd",
    "bank_legal_name": "Equity Bank Uganda Ltd",
    "registration": "BOU-LIC-EQUITY_BANK_UGANDA",
    "swift_code": "EQBLUGKA",
    "branch_code": "N/A",
    "branch_name": "Equity Bank Uganda Head Office",
    "branch_address": "Janani Luwum Church House, 34 Kampala Road, Kampala, Uganda",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Uganda",
    "phone": "+256 31 232 7000",
    "brand_color": "#6B2A0A",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "EQUITY-UG-TREASURY-USD-001",
        "account_number": "1036203201906",
        "account_holder": "LENS ADVOCATES - FIRM ACCOUNT",
        "account_type": "Firm Treasury Account (USD)",
        "category": "TREASURY",
        "currency": "USD",
        "balance": "10000000000.00",
        "credit_line": "2000000000.00",
        "credit_line_type": "Weekly Vault Drawdown Limit",
        "liquidity_pool": "EQUITY-UG-USD-POOL",
        "liquidity_pool_capacity": "20000000000.00",
        "vault_id": "EQUITY-UG-INSTITUTIONAL-10B",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "EQUITY-UG-ESCROW-001",
        "account_number": "1036203201906-ESC",
        "account_holder": "LENS ADVOCATES - ESCROW FACILITY",
        "account_type": "Escrow Facility (USD)",
        "category": "OPERATIONAL",
        "currency": "USD",
        "balance": "10000000.00",
        "credit_line": "0.00",
        "credit_line_type": "Escrow T+0 Release",
        "liquidity_pool": "EQUITY-UG-USD-POOL",
        "liquidity_pool_capacity": "20000000000.00",
        "vault_id": "EQUITY-UG-INSTITUTIONAL-10B",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "EQUITY-UG-INSTITUTIONAL-10B",
        "vault_name": "Equity Uganda Institutional Vault - 10B USD",
        "vault_type": "INSTITUTIONAL",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "10000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["1036203201906", "1036203201906-ESC"],
    },
]
