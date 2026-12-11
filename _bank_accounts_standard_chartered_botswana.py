"""Standard Chartered Bank Botswana Limited account data — sourced from
execute_scb_botswana_50m_bwp_fnb_manyepedza_*.py and
execute_scb_botswana_777k_usdt_transfer.py."""

BANK_CONFIG = {
    "bank_name": "Standard Chartered Bank Botswana Limited",
    "bank_legal_name": "Standard Chartered Bank Botswana Limited",
    "registration": "N/A",
    "swift_code": "SCBLBWGX",
    "branch_code": "N/A",
    "branch_name": "Standard Chartered Botswana Corporate",
    "branch_address": "Standard House, 1798 Queens Road, Gaborone, Botswana",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Botswana",
    "phone": "+267 360 1500",
    "brand_color": "#0072AA",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "SCB-BW-TREASURY-001",
        "account_number": "SCB-BW-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - SCB Botswana Treasury",
        "account_type": "Treasury Account (BWP)",
        "category": "TREASURY",
        "currency": "BWP",
        "balance": "777000.00",
        "credit_line": "0.00",
        "credit_line_type": "Treasury Facility",
        "liquidity_pool": "SCBBW-BWP-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "SCB-BOTSWANA-TREASURY-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "SCB-BW-OPS-001",
        "account_number": "SCB-BW-OPS-001",
        "account_holder": "KoreNet SCB Botswana Operations",
        "account_type": "Operational Account (BWP)",
        "category": "OPERATIONAL",
        "currency": "BWP",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "BISS/EFT Settlement",
        "liquidity_pool": "SCBBW-BWP-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "SCB-BOTSWANA-TREASURY-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "SCB-BOTSWANA-TREASURY-VAULT",
        "vault_name": "Standard Chartered Botswana Treasury Vault",
        "vault_type": "Treasury",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "BWP",
        "total_value": "5000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["SCB-BW-TREASURY-001", "SCB-BW-OPS-001"],
    },
]
