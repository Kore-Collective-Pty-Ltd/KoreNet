"""Banque Centrale du Congo (DRC) account data — sourced from
artifacts/country_packs/congo_kinshasa/Credentials_Pack/credentials.json."""

BANK_CONFIG = {
    "bank_name": "Banque Centrale du Congo",
    "bank_legal_name": "Banque Centrale du Congo",
    "registration": "Central Bank of the Democratic Republic of the Congo",
    "swift_code": "BCCBCDK1",
    "branch_code": "N/A",
    "branch_name": "BCC Head Office",
    "branch_address": "Boulevard Colonel Tshatshi, Kinshasa-Gombe, DRC",
    "fsp_number": "N/A",
    "regulatory_body": "Banque Centrale du Congo (Central Bank)",
    "phone": "+243 815 234 000",
    "brand_color": "#1F4E79",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "ACCT-C5CF390F41A346F9",
        "account_number": "ACCT-C5CF390F41A346F9",
        "account_holder": "Kore Collective Pty Ltd - DRC Sovereign Treasury",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "currency": "CDF",
        "balance": "137500000000000.00",
        "credit_line": "0.00",
        "credit_line_type": "Sovereign Grant Facility",
        "liquidity_pool": "BCCBCDK1-CDF-POOL",
        "liquidity_pool_capacity": "137500000000000.00",
        "vault_id": "VAULT-EE67FC2BB1C34BE0",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "ACCT-B17F09B302484155",
        "account_number": "ACCT-B17F09B302484155",
        "account_holder": "KoreNet DRC Operating Account",
        "account_type": "Operating Account",
        "category": "OPERATIONAL",
        "currency": "CDF",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "RTGS Settlement",
        "liquidity_pool": "BCCBCDK1-CDF-POOL",
        "liquidity_pool_capacity": "137500000000000.00",
        "vault_id": "VAULT-EE67FC2BB1C34BE0",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "ACCT-5D8740544B494675",
        "account_number": "ACCT-5D8740544B494675",
        "account_holder": "KoreNet DRC Reserve Account",
        "account_type": "Reserve Account",
        "category": "OPERATIONAL",
        "currency": "CDF",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Reserve Facility",
        "liquidity_pool": "BCCBCDK1-CDF-POOL",
        "liquidity_pool_capacity": "137500000000000.00",
        "vault_id": "VAULT-EE67FC2BB1C34BE0",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "VAULT-EE67FC2BB1C34BE0",
        "vault_name": "DRC Sovereign Grant Vault",
        "vault_type": "Sovereign Grant",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Lloyd's of London (200% coverage)",
        "currency": "CDF",
        "total_value": "137500000000000.00",
        "status": "FUNDED",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            "ACCT-C5CF390F41A346F9",
            "ACCT-B17F09B302484155",
            "ACCT-5D8740544B494675",
        ],
    },
]
