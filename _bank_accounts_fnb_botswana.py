"""First National Bank of Botswana Limited account data — sourced from
execute_scb_botswana_50m_bwp_fnb_manyepedza_*_mx_t0.py."""

BANK_CONFIG = {
    "bank_name": "First National Bank of Botswana Limited",
    "bank_legal_name": "First National Bank of Botswana Limited",
    "registration": "N/A",
    "swift_code": "FIABORONE",
    "branch_code": "N/A",
    "branch_name": "FNB Botswana Corporate",
    "branch_address": "FNB Place, 22 Kgale View, Gaborone, Botswana",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Botswana",
    "phone": "+267 370 9800",
    "brand_color": "#005B4F",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "FNB-BW-NOSTRO-62479924302",
        "account_number": "62479924302",
        "account_holder": "Manyepedza Attorneys Trust Account (Nostro)",
        "account_type": "Trust / Nostro Account (BWP)",
        "category": "TREASURY",
        "currency": "BWP",
        "balance": "50000000.00",
        "credit_line": "0.00",
        "credit_line_type": "Nostro Correspondent",
        "liquidity_pool": "FNBBW-BWP-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "FNB-BOTSWANA-NOSTRO-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "FNB-BW-OPS-001",
        "account_number": "FNB-BW-OPS-001",
        "account_holder": "KoreNet FNB Botswana Operations",
        "account_type": "Operational Account (BWP)",
        "category": "OPERATIONAL",
        "currency": "BWP",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "BISS/EFT Settlement",
        "liquidity_pool": "FNBBW-BWP-POOL",
        "liquidity_pool_capacity": "5000000000.00",
        "vault_id": "FNB-BOTSWANA-NOSTRO-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "FNB-BOTSWANA-NOSTRO-VAULT",
        "vault_name": "FNB Botswana Nostro Vault",
        "vault_type": "Nostro Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "BWP",
        "total_value": "5000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["62479924302", "FNB-BW-OPS-001"],
    },
]
