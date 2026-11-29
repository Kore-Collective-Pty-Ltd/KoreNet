"""SBS Bank Eswatini (SBSWSZMB) — sourced from
Infrastructure/edge-nodes/configs/sbs_eswatini.yaml."""

BANK_CONFIG = {
    "bank_name": "SBS Bank Eswatini",
    "bank_legal_name": "SBS Bank Eswatini",
    "registration": "N/A",
    "swift_code": "SBSWSZMB",
    "branch_code": "N/A",
    "branch_name": "SBS Bank Head Office",
    "branch_address": "SBS Centre, Mbabane, Eswatini",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Eswatini",
    "phone": "+268 2404 0531",
    "brand_color": "#1B5E20",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "SBSWSZMB-TREASURY-001",
        "account_number": "SBSWSZMB-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - SBS Eswatini Treasury",
        "account_type": "Treasury Account",
        "category": "TREASURY",
        "currency": "SZL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Treasury Facility",
        "liquidity_pool": "SBSWSZMB-SZL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "SBSWSZMB_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = [
    {
        "vault_id": "SBSWSZMB_CORRIDOR",
        "vault_name": "SBS Bank Eswatini Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "SZL",
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["SBSWSZMB-TREASURY-001"],
    },
]
