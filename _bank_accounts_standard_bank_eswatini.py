# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""Standard Bank Eswatini Limited (SBICSZMX) — sourced from
config/accounts/_bank_accounts_standard-bank-eswatini.yaml (verified beneficiary
9110006589602, SBUKOACRES PTY LTD, vault KORE-VLT-4242141C-8008)."""

BANK_CONFIG = {
    "bank_name": "Standard Bank Eswatini Limited",
    "bank_legal_name": "Standard Bank Eswatini Limited",
    "registration": "N/A",
    "swift_code": "SBICSZMX",
    "branch_code": "663164",
    "branch_name": "Corporate Place, Manzini",
    "branch_address": "Corporate Place, Mbabane, Eswatini",
    "fsp_number": "N/A",
    "regulatory_body": "Central Bank of Eswatini",
    "phone": "+268 2409 5000",
    "brand_color": "#0033A0",
}

TREASURY_ACCOUNTS = []

OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "BEN-SBICSZMX-9110006589602",
        "account_number": "9110006589602",
        "account_holder": "SBUKOACRES PTY LTD",
        "account_type": "Business Account (verified beneficiary)",
        "category": "OPERATIONAL",
        "currency": "SZL",
        "balance": "0.00",
        "credit_line": "0.00",
        "credit_line_type": "Bank-referenced settlement only",
        "liquidity_pool": "SBICSZMX-SZL-POOL",
        "liquidity_pool_capacity": "0.00",
        "vault_id": "KORE-VLT-4242141C-8008",
        "status": "UNVERIFIED",
        "relationship_manager": "Sibongile Ndlovu (Business Banker)",
        "bank_officer": "Enterprise Banking, Manzini",
        "apo_state": "PENDING",
    },
]

VAULT_ACCOUNTS = [
    {
        "vault_id": "KORE-VLT-4242141C-8008",
        "vault_name": "Standard Bank Eswatini Treasury (paired: SBUKOACRES PTY LTD)",
        "vault_type": "Treasury Corridor",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "SZL",
        "total_value": "0.00",
        "status": "PENDING",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": ["9110006589602"],
    },
]
