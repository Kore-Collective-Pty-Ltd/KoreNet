"""Stanbic Bank Uganda Limited account data for statement generation.

Sourced from: create_stanbic_uganda_vault_infrastructure.py,
_generate_all_banks_certs.py (STANBIC-UG-001..003),
Infrastructure/edge-nodes/configs/uganda_stanbic_bank_uganda.yaml.
"""

BANK_CONFIG = {
    "bank_name": "Stanbic Bank Uganda Limited",
    "bank_legal_name": "Stanbic Bank Uganda Limited",
    "registration": "BOU-LIC-STANBIC_BANK_UGANDA",
    "swift_code": "SBICUGKX",
    "branch_code": "N/A",
    "branch_name": "Stanbic Bank Uganda Head Office",
    "branch_address": "Crested Towers, 17 Hannington Road, Kampala, Uganda",
    "fsp_number": "N/A",
    "regulatory_body": "Bank of Uganda",
    "phone": "+256 31 222 4400",
    "brand_color": "#003087",
}

TREASURY_ACCOUNTS = [
    {
        "account_id": "STANBIC-UG-TREASURY-USD-001",
        "account_number": "9030018774606",
        "account_holder": "Real Sunnex Limited",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "currency": "USD",
        "balance": "16000000000.00",
        "credit_line": "26000000000.00",
        "credit_line_type": "5-Year 5% Coupon NCD Facility (EUR equivalent)",
        "liquidity_pool": "STANBIC-UG-USD-POOL",
        "liquidity_pool_capacity": "50000000000.00",
        "vault_id": "STANBIC-UG-RESERVE-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "STANBIC-UG-OPS-UGX-001",
        "account_number": "9030018774606-UGX",
        "account_holder": "Real Sunnex Limited - UGX Operations",
        "account_type": "Operational Account (UGX)",
        "category": "OPERATIONAL",
        "currency": "UGX",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "RTGS/UNISS Settlement",
        "liquidity_pool": "STANBIC-UG-UGX-POOL",
        "liquidity_pool_capacity": "10000000000.00",
        "vault_id": "STANBIC-UG-RESERVE-VAULT",
        "status": "ACTIVE",
        "relationship_manager": "N/A",
        "bank_officer": "N/A",
        "apo_state": "NOT_EVIDENCED",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "STANBIC-UG-RESERVE-VAULT",
        "vault_name": "Stanbic Uganda Reserve Vault - 1B USD",
        "vault_type": "RESERVE_VAULT",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "1000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii", "Treasury Auth"],
        "multi_sig_threshold": 3,
        "linked_accounts": ["9030018774606", "9030018774606-UGX"],
    },
    {
        "vault_id": "STANBIC-UG-CALLABLE-VAULT",
        "vault_name": "Stanbic Uganda Callable Institutional Vault - 5B USD",
        "vault_type": "CALLABLE_INSTITUTIONAL",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "5000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 3,
        "linked_accounts": ["9030018774606"],
    },
    {
        "vault_id": "STANBIC-UG-INFINITY-VAULT",
        "vault_name": "Stanbic Uganda Infinity Vault - 10B USD (Kampala)",
        "vault_type": "INFINITY",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "10000000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 3,
        "linked_accounts": ["9030018774606"],
    },
]
