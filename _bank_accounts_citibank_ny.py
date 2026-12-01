"""Citibank, N.A. New York — Unified account data for all entities.

Entities:
  1. Kore Collective Pty Ltd
  2. Nature Environmental Management and Solutions Private Limited (NEM)
  3. Bryan Wayne Maiden (Individual Treasury)

Each entity has: sovereign treasury, corresponding, settlement, nostro, vostro,
operational, posting, suspense, corporate, and personal sub-accounts.

Relationship Manager & Bank Officer: Michael Berkowitz (all accounts)
Account Opener: Manuel Portes Medina (1 % stake, no signing power)
"""

# =============================================================================
# BANK CONFIG
# =============================================================================

BANK_CONFIG = {
    "bank_name": "Citibank, N.A.",
    "bank_legal_name": "Citibank, National Association",
    "registration": "OCC-Charter-1461",
    "swift_code": "CITIUS33",
    "swift_bic": "CITIUS33XXX",
    "branch_code": "021000089",
    "routing_number": "021000089",
    "aba_number": "021000089",
    "fedwire_routing": "021000089",
    "chips_uid": "0008",
    "branch_name": "Citibank Corporate Treasury — New York",
    "branch_address": "388 Greenwich Street, New York, NY 10013, United States",
    "fsp_number": "N/A",
    "regulatory_body": "Office of the Comptroller of the Currency (OCC)",
    "phone": "+1 212 559 1000",
    "fax": "+1 212 793 3946",
    "brand_color": "#003B70",
    "fdic_insured": True,
}

# =============================================================================
# BANK OFFICER & RELATIONSHIP MANAGER
# =============================================================================

BANK_OFFICER = {
    "name": "Michael Berkowitz",
    "title": "Managing Director — Treasury and Trade Solutions",
    "email": "michael.n.berkowitz@citigroup.com",
    "phone": "+1 212 816 8000",
    "department": "Treasury and Trade Solutions — Sovereign Accounts Division",
    "relationship_type": "TREASURY_SERVICES",
}

# =============================================================================
# ACCOUNT OPENER
# =============================================================================

ACCOUNT_OPENER = {
    "name": "Manuel Portes Medina",
    "role": "account_opener",
    "stake_percentage": 1.0,
    "signing_power": False,
    "account_management": True,
    "email": "manuel.portes@proton.me",
    "telephone": "+1 8095551964",
    "nationality": "Dominican Republic",
    "passport_number": "RD7132962",
    "date_of_birth": "1964-02-19",
    "place_of_birth": "Ramon Santana, RD",
    "passport_issued": "2022-09-21",
    "passport_expiry": "2028-09-21",
    "issuing_authority": "Santiago",
    "national_id": "031-0512392-5",
    "permissions": [
        "ACCOUNT_VIEW",
        "ACCOUNT_MANAGEMENT",
        "STATEMENT_VIEW",
        "TRANSACTION_VIEW",
    ],
    "restrictions": [
        "NO_SIGNING_AUTHORITY",
        "NO_TRANSFER_INITIATION",
        "NO_BENEFICIARY_MANAGEMENT",
        "NO_CARD_MANAGEMENT",
    ],
}

# =============================================================================
# COMMON FIELDS
# =============================================================================

_COMMON = {
    "relationship_manager": BANK_OFFICER["name"],
    "bank_officer": BANK_OFFICER["name"],
    "status": "ACTIVE",
    "apo_state": "NOT_EVIDENCED",
}

# =============================================================================
# 1. KORE COLLECTIVE PTY LTD
# =============================================================================

KORE_COLLECTIVE_ACCOUNTS = {
    "entity": {
        "legal_name": "Kore Collective Pty Ltd",
        "registration_number": "2020/118214/07",
        "entity_type": "PTY_LTD",
        "jurisdiction": "South Africa",
        "signatory": "Bryan Wayne Maiden",
    },
    "treasury": [
        {
            "account_id": "CITI-KORE-TREASURY-USD",
            "account_number": "233832985000",
            "account_holder": "Kore Collective Pty Ltd",
            "account_type": "Sovereign Treasury Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "100000000000.00",
            "credit_line": "500000000000.00",
            "credit_line_type": "Sovereign Treasury Credit Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-CORRESPONDING-USD",
            "account_number": "589682125140",
            "account_holder": "Kore Collective Pty Ltd — Corresponding",
            "account_type": "Corresponding Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "25000000000.00",
            "credit_line": "75000000000.00",
            "credit_line_type": "Correspondent Banking Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-SETTLEMENT-USD",
            "account_number": "386823417238",
            "account_holder": "Kore Collective Pty Ltd — Settlement",
            "account_type": "Settlement Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "25000000000.00",
            "credit_line": "75000000000.00",
            "credit_line_type": "Settlement Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-NOSTRO-USD",
            "account_number": "633180463858",
            "account_holder": "Kore Collective Pty Ltd — Nostro (USD)",
            "account_type": "Nostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "50000000000.00",
            "credit_line": "150000000000.00",
            "credit_line_type": "Nostro Correspondent Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-NOSTRO-EUR",
            "account_number": "270675932555",
            "account_holder": "Kore Collective Pty Ltd — Nostro (EUR)",
            "account_type": "Nostro Account (EUR)",
            "category": "TREASURY",
            "currency": "EUR",
            "balance": "10000000000.00",
            "credit_line": "30000000000.00",
            "credit_line_type": "Nostro Correspondent Facility",
            "liquidity_pool": "CITI-KORE-EUR-POOL",
            "liquidity_pool_capacity": "50000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-VOSTRO-USD",
            "account_number": "425344419714",
            "account_holder": "Kore Collective Pty Ltd — Vostro (USD)",
            "account_type": "Vostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "25000000000.00",
            "credit_line": "75000000000.00",
            "credit_line_type": "Vostro Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "operational": [
        {
            "account_id": "CITI-KORE-OPERATIONAL-USD",
            "account_number": "418767302989",
            "account_holder": "Kore Collective Pty Ltd — Operational",
            "account_type": "Operational Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "30000000000.00",
            "credit_line_type": "Operational Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-POSTING-USD",
            "account_number": "328697178697",
            "account_holder": "Kore Collective Pty Ltd — Posting",
            "account_type": "Posting Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "15000000000.00",
            "credit_line_type": "Posting Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-SUSPENSE-USD",
            "account_number": "626293906819",
            "account_holder": "Kore Collective Pty Ltd — Suspense",
            "account_type": "Suspense Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "0.00",
            "credit_line": "10000000000.00",
            "credit_line_type": "Suspense Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-KORE-ESCROW-USD",
            "account_number": "262749517074",
            "account_holder": "Kore Collective Pty Ltd — Sovereign Escrow",
            "account_type": "Escrow Facility",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "45000000000.00",
            "credit_line": "45000000000.00",
            "credit_line_type": "Escrow Facility",
            "liquidity_pool": "CITI-KORE-USD-POOL",
            "liquidity_pool_capacity": "600000000000.00",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "corporate": [
        {
            "account_id": "CITI-KORE-CORPORATE-USD",
            "account_number": "453999894794",
            "account_holder": "Kore Collective Pty Ltd",
            "account_type": "Corporate Account",
            "category": "CORPORATE",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "50000000000.00",
            "credit_line_type": "Corporate Credit Facility",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "personal": [
        {
            "account_id": "CITI-KORE-PERSONAL-MAIDEN",
            "account_number": "494895538072",
            "account_holder": "Bryan Wayne Maiden",
            "account_type": "Personal Account",
            "category": "PERSONAL",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "15000000000.00",
            "credit_line_type": "Personal Credit Facility",
            "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
}

# =============================================================================
# 2. NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS (NEM)
# =============================================================================

NEM_ACCOUNTS = {
    "entity": {
        "legal_name": "Nature Environmental Management and Solutions Private Limited",
        "short_name": "NEMSL",
        "corporate_identity_number": "U74900PN2009PTC134309",
        "din": "05181059",
        "entity_type": "PRIVATE_LIMITED",
        "jurisdiction": "India",
        "signatory": "Nisar Ahmad Abdulrehman Manchekar",
    },
    "treasury": [
        {
            "account_id": "CITI-NEM-TREASURY-USD",
            "account_number": "85225139380",
            "account_holder": "Nature Environmental Management and Solutions Private Limited",
            "account_type": "Sovereign Treasury Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "100000000000.00",
            "credit_line_type": "Sovereign Treasury Credit Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-CORRESPONDING-USD",
            "account_number": "85225248491",
            "account_holder": "NEMSL — Corresponding",
            "account_type": "Corresponding Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "2500000000.00",
            "credit_line": "10000000000.00",
            "credit_line_type": "Correspondent Banking Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-SETTLEMENT-USD",
            "account_number": "85225357602",
            "account_holder": "NEMSL — Settlement",
            "account_type": "Settlement Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "2500000000.00",
            "credit_line": "10000000000.00",
            "credit_line_type": "Settlement Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-NOSTRO-USD",
            "account_number": "85225466713",
            "account_holder": "NEMSL — Nostro (USD)",
            "account_type": "Nostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "25000000000.00",
            "credit_line_type": "Nostro Correspondent Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-VOSTRO-USD",
            "account_number": "85225575824",
            "account_holder": "NEMSL — Vostro (USD)",
            "account_type": "Vostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "2500000000.00",
            "credit_line": "10000000000.00",
            "credit_line_type": "Vostro Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "operational": [
        {
            "account_id": "CITI-NEM-OPERATIONAL-USD",
            "account_number": "85225684935",
            "account_holder": "NEMSL — Operational",
            "account_type": "Operational Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "1000000000.00",
            "credit_line": "5000000000.00",
            "credit_line_type": "Operational Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-POSTING-USD",
            "account_number": "85225794046",
            "account_holder": "NEMSL — Posting",
            "account_type": "Posting Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "500000000.00",
            "credit_line": "2500000000.00",
            "credit_line_type": "Posting Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-NEM-SUSPENSE-USD",
            "account_number": "85225803157",
            "account_holder": "NEMSL — Suspense",
            "account_type": "Suspense Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "0.00",
            "credit_line": "1000000000.00",
            "credit_line_type": "Suspense Facility",
            "liquidity_pool": "CITI-NEM-USD-POOL",
            "liquidity_pool_capacity": "110000000000.00",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "corporate": [
        {
            "account_id": "CITI-NEM-CORPORATE-USD",
            "account_number": "8522591268",
            "account_holder": "Nature Environmental Management and Solutions Private Limited",
            "account_type": "Corporate Account",
            "category": "CORPORATE",
            "currency": "USD",
            "balance": "1000000000.00",
            "credit_line": "5000000000.00",
            "credit_line_type": "Corporate Credit Facility",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "personal": [
        {
            "account_id": "CITI-NEM-PERSONAL-NISAR",
            "account_number": "8522502379",
            "account_holder": "Nisar Ahmad Abdulrehman Manchekar",
            "account_type": "Personal Account",
            "category": "PERSONAL",
            "currency": "USD",
            "balance": "500000000.00",
            "credit_line": "2500000000.00",
            "credit_line_type": "Personal Credit Facility",
            "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
}

# =============================================================================
# 3. BRYAN WAYNE MAIDEN (INDIVIDUAL TREASURY)
# =============================================================================

BRYAN_MAIDEN_ACCOUNTS = {
    "entity": {
        "legal_name": "Bryan Wayne Maiden",
        "entity_type": "INDIVIDUAL",
        "jurisdiction": "South Africa",
        "id_number": "7506255091083",
        "passport": "A10475783",
        "signatory": "Bryan Wayne Maiden",
    },
    "treasury": [
        {
            "account_id": "CITI-BWM-TREASURY-USD",
            "account_number": "4521770165",
            "account_holder": "Bryan Wayne Maiden",
            "account_type": "Sovereign Treasury Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "50000000000.00",
            "credit_line": "200000000000.00",
            "credit_line_type": "Sovereign Treasury Credit Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-CORRESPONDING-USD",
            "account_number": "4521661254",
            "account_holder": "Bryan Wayne Maiden — Corresponding",
            "account_type": "Corresponding Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "50000000000.00",
            "credit_line_type": "Correspondent Banking Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-SETTLEMENT-USD",
            "account_number": "4521552343",
            "account_holder": "Bryan Wayne Maiden — Settlement",
            "account_type": "Settlement Account",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "50000000000.00",
            "credit_line_type": "Settlement Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-NOSTRO-USD",
            "account_number": "4521443432",
            "account_holder": "Bryan Wayne Maiden — Nostro (USD)",
            "account_type": "Nostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "25000000000.00",
            "credit_line": "75000000000.00",
            "credit_line_type": "Nostro Correspondent Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-VOSTRO-USD",
            "account_number": "4521334521",
            "account_holder": "Bryan Wayne Maiden — Vostro (USD)",
            "account_type": "Vostro Account (USD)",
            "category": "TREASURY",
            "currency": "USD",
            "balance": "10000000000.00",
            "credit_line": "50000000000.00",
            "credit_line_type": "Vostro Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "operational": [
        {
            "account_id": "CITI-BWM-OPERATIONAL-USD",
            "account_number": "4521225610",
            "account_holder": "Bryan Wayne Maiden — Operational",
            "account_type": "Operational Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "15000000000.00",
            "credit_line_type": "Operational Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-POSTING-USD",
            "account_number": "4521116709",
            "account_holder": "Bryan Wayne Maiden — Posting",
            "account_type": "Posting Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "2500000000.00",
            "credit_line": "7500000000.00",
            "credit_line_type": "Posting Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
        {
            "account_id": "CITI-BWM-SUSPENSE-USD",
            "account_number": "4521007898",
            "account_holder": "Bryan Wayne Maiden — Suspense",
            "account_type": "Suspense Account",
            "category": "OPERATIONAL",
            "currency": "USD",
            "balance": "0.00",
            "credit_line": "5000000000.00",
            "credit_line_type": "Suspense Facility",
            "liquidity_pool": "CITI-BWM-USD-POOL",
            "liquidity_pool_capacity": "250000000000.00",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "corporate": [
        {
            "account_id": "CITI-BWM-CORPORATE-USD",
            "account_number": "4521998087",
            "account_holder": "Bryan Wayne Maiden",
            "account_type": "Corporate Account",
            "category": "CORPORATE",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "25000000000.00",
            "credit_line_type": "Corporate Credit Facility",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
    "personal": [
        {
            "account_id": "CITI-BWM-PERSONAL-USD",
            "account_number": "4521889076",
            "account_holder": "Bryan Wayne Maiden",
            "account_type": "Personal Account",
            "category": "PERSONAL",
            "currency": "USD",
            "balance": "5000000000.00",
            "credit_line": "15000000000.00",
            "credit_line_type": "Personal Credit Facility",
            "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
            **_COMMON,
        },
    ],
}

# =============================================================================
# UNIFIED VIEWS (flat lists for backward compatibility)
# =============================================================================

ALL_ENTITY_ACCOUNTS = {
    "KORE": KORE_COLLECTIVE_ACCOUNTS,
    "NEM": NEM_ACCOUNTS,
    "BWM": BRYAN_MAIDEN_ACCOUNTS,
}


def _flat(entity_accounts: dict, categories: tuple) -> list:
    out: list = []
    for cat in categories:
        out.extend(entity_accounts.get(cat, []))
    return out


TREASURY_ACCOUNTS = (
    _flat(KORE_COLLECTIVE_ACCOUNTS, ("treasury",))
    + _flat(NEM_ACCOUNTS, ("treasury",))
    + _flat(BRYAN_MAIDEN_ACCOUNTS, ("treasury",))
)

OPERATIONAL_ACCOUNTS = (
    _flat(KORE_COLLECTIVE_ACCOUNTS, ("operational",))
    + _flat(NEM_ACCOUNTS, ("operational",))
    + _flat(BRYAN_MAIDEN_ACCOUNTS, ("operational",))
)

CORPORATE_ACCOUNTS = (
    _flat(KORE_COLLECTIVE_ACCOUNTS, ("corporate",))
    + _flat(NEM_ACCOUNTS, ("corporate",))
    + _flat(BRYAN_MAIDEN_ACCOUNTS, ("corporate",))
)

PERSONAL_ACCOUNTS = (
    _flat(KORE_COLLECTIVE_ACCOUNTS, ("personal",))
    + _flat(NEM_ACCOUNTS, ("personal",))
    + _flat(BRYAN_MAIDEN_ACCOUNTS, ("personal",))
)

# =============================================================================
# VAULT ACCOUNTS
# =============================================================================

VAULT_ACCOUNTS = [
    {
        "vault_id": "CITIBANK-KORE-SOVEREIGN-PERPETUAL",
        "vault_name": "Citibank Kore Collective Sovereign Perpetual Vault",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "500000000000.00",
        "status": "ACTIVE",
        "authorized_signers": [
            "Bryan Wayne Maiden",
            "General Benjii",
            "Kore Society Sovereign DAO Cooperative",
        ],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            a["account_number"]
            for a in _flat(
                KORE_COLLECTIVE_ACCOUNTS,
                ("treasury", "operational", "corporate", "personal"),
            )
        ],
    },
    {
        "vault_id": "CITIBANK-NEM-SOVEREIGN-PERPETUAL",
        "vault_name": "Citibank NEM Sovereign Perpetual Vault",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "100000000000.00",
        "status": "ACTIVE",
        "authorized_signers": [
            "Bryan Wayne Maiden",
            "General Benjii",
            "Kore Society Sovereign DAO Cooperative",
        ],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            a["account_number"]
            for a in _flat(
                NEM_ACCOUNTS,
                ("treasury", "operational", "corporate", "personal"),
            )
        ],
    },
    {
        "vault_id": "CITIBANK-BWM-SOVEREIGN-PERPETUAL",
        "vault_name": "Citibank Bryan W Maiden Sovereign Perpetual Vault",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "200000000000.00",
        "status": "ACTIVE",
        "authorized_signers": [
            "Bryan Wayne Maiden",
            "General Benjii",
            "Kore Society Sovereign DAO Cooperative",
        ],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            a["account_number"]
            for a in _flat(
                BRYAN_MAIDEN_ACCOUNTS,
                ("treasury", "operational", "corporate", "personal"),
            )
        ],
    },
]
