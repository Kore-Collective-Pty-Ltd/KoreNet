"""Bank of Botswana account data — sourced from
execute_bob_treasury_50m_bwp_fnb_botswana_nostro_omnifinal_mx_t0.py."""

BANK_CONFIG = {
    "bank_name": "Bank of Botswana",
    "bank_legal_name": "Bank of Botswana",
    "registration": "Central Bank of Botswana",
    "swift_code": "BWBCBWGB",
    "branch_code": "N/A",
    "branch_name": "Bank of Botswana Head Office",
    "branch_address": "17938 Khama Crescent, Gaborone, Botswana",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Botswana (Central Bank)",
    "phone": "+267 360 6000",
    "brand_color": "#C8102E",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "BOB-TREASURY-SOVEREIGN-BWP-001",
        "account_number": "BOB-TREASURY-SOVEREIGN-BWP-001",
        "account_holder": "Kore Collective Pty Ltd - Sovereign Treasury T+0",
        "account_type": "Sovereign Treasury Account (T+0)",
        "category": "TREASURY",
        "currency": "BWP",
        "balance": "50000000.00",
        "credit_line": "0.00",
        "credit_line_type": "Sovereign Facility",
        "liquidity_pool": "BOB-BWP-POOL",
        "liquidity_pool_capacity": "50000000000.00",
        "vault_id": "BOB-SOVEREIGN-PERPETUAL-T0-BWP-01",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "BOB-BISS-GATEWAY-001",
        "account_number": "BOB-BISS-GATEWAY-001",
        "account_holder": "KoreNet BISS Gateway Operations",
        "account_type": "BISS Gateway Operations Account",
        "category": "OPERATIONAL",
        "currency": "BWP",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "BISS Settlement",
        "liquidity_pool": "BOB-BWP-POOL",
        "liquidity_pool_capacity": "50000000000.00",
        "vault_id": "BOB-SOVEREIGN-PERPETUAL-T0-BWP-01",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "BOB-SOVEREIGN-PERPETUAL-T0-BWP-01",
        "vault_name": "Bank of Botswana Sovereign Perpetual Vault T+0",
        "vault_type": "Sovereign Perpetual",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "BWP",
        "total_value": "50000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["BOB-TREASURY-SOVEREIGN-BWP-001", "BOB-BISS-GATEWAY-001"],
    },
]
