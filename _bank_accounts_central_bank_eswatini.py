"""Central Bank of Eswatini (SWAZSZMB) — sourced from
Infrastructure/edge-nodes/configs/cbe_eswatini.yaml."""

BANK_CONFIG = {
    "bank_name": "Central Bank of Eswatini",
    "bank_legal_name": "Central Bank of Eswatini",
    "registration": "Central Bank of Eswatini",
    "swift_code": "SWAZSZMB",
    "branch_code": "N/A",
    "branch_name": "Central Bank of Eswatini Head Office",
    "branch_address": "Umntsholi Building, Mahlokohla Street, Mbabane, Eswatini",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Eswatini (Central Bank)",
    "phone": "+268 2408 2000",
    "brand_color": "#003B71",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "SWAZSZMB-TREASURY-001",
        "account_number": "SWAZSZMB-TREASURY-001",
        "account_holder": "Kore Collective Pty Ltd - Eswatini Sovereign Corridor",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "currency": "SZL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Sovereign Corridor Facility",
        "liquidity_pool": "SWAZSZMB-SZL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "SWAZSZMB_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "SWAZSZMB-SIRESS-OPS-001",
        "account_number": "SWAZSZMB-SIRESS-OPS-001",
        "account_holder": "KoreNet SIRESS Gateway Operations",
        "account_type": "SIRESS Operations Account",
        "category": "OPERATIONAL",
        "currency": "SZL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "SIRESS Settlement",
        "liquidity_pool": "SWAZSZMB-SZL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "SWAZSZMB_CORRIDOR",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "SWAZSZMB_CORRIDOR",
        "vault_name": "Central Bank of Eswatini Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "SZL",
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["SWAZSZMB-TREASURY-001", "SWAZSZMB-SIRESS-OPS-001"],
    },
]
