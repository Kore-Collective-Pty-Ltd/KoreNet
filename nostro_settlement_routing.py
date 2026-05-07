"""
KoreNet Nostro & Settlement Routing Table
==========================================
Single source of truth for all settlement source routing.
Covers all 31 bank relationships across 10 currencies and 15 corridors.

RULE: Never use Citibank as a source for ZAR domestic or ZAR cross-border payments.
      Citibank is ONLY a correspondent for USD international outbound.
      All ZAR settlements must route via the SA nostro/treasury accounts.

Settlement hierarchy:
  1. ZAR Domestic (SA→SA)          → FNB / Standard Bank / Absa / Nedbank treasury vaults
  2. ZAR Cross-border (SA→intl)     → INVESTEC-NOSTRO-MARJORIE-20B (acc 50023258486)
                                      ABSA-NOSTRO-SOVEREIGN-20251203 (acc 6320050036972) [secondary]
  3. USD International              → CITIBANK-SOVEREIGN-PERPETUAL-20251203 [primary]
                                      BOA / JPM / Wells Fargo / Hamilton [secondary/failover]
  4. EUR International              → DEUTSCHE-SOVEREIGN-PERPETUAL-20251203 [primary Frankfurt clearing]
                                      ABN-AMRO / ING / Santander / SocGen [secondary SEPA]
  5. GBP International              → HSBC-UK-SOVEREIGN-PERPETUAL-20251203 [primary CHAPS]
                                      Lloyds / Trust / Santander [secondary]
  6. CHF International              → UBS-SOVEREIGN-PERPETUAL-20251203 [primary SIC]
                                      ZKB / LGT [secondary]
  7. AUD International              → MACQUARIE-SOVEREIGN-PERPETUAL-20251203
  8. HKD International              → BOCHK-SOVEREIGN-PERPETUAL-20251203
  9. CNY Offshore                   → BOCHK-SOVEREIGN-PERPETUAL-20251203
 10. PHP International              → METROBANK-SOVEREIGN-PERPETUAL-20251203

Author: KoreNet Settlement Infrastructure
Date: 2026-05-05
"""

# ---------------------------------------------------------------------------
# SOUTH AFRICAN NOSTRO ACCOUNTS (ZAR - outbound to international)
# ---------------------------------------------------------------------------
SA_NOSTRO_ACCOUNTS = {
    "INVESTEC_ZAR_NOSTRO": {
        "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "account_number": "50023258486",
        "account_holder": "Kore Collective Pty Ltd - Investec Nostro",
        "account_type": "Nostro Treasury Account",
        "bank_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJXXX",
        "branch_code": "580105",
        "currency": "ZAR",
        "balance": 20_000_000_000.00,
        "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1969/004763/06",
        "sarb_licensed": True,
        "citibank_correspondent": "CITIUS33",
        "correspondent_account": "CITI-SPV-45B-USD-001",
        "use_for": ["ZAR_CROSSBORDER", "ZAR_SEPA", "ZAR_SWIFT_OUTBOUND"],
        "priority": 1,
    },
    "ABSA_ZAR_NOSTRO": {
        "vault_id": "ABSA-NOSTRO-SOVEREIGN-20251203",
        "account_number": "6320050036972",
        "account_holder": "Kore Collective Pty Ltd - Absa Nostro",
        "account_type": "Nostro Treasury Account",
        "bank_name": "Absa Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "currency": "ZAR",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1986/004794/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_CROSSBORDER", "ZAR_SWIFT_OUTBOUND"],
        "priority": 2,
    },
}

# ---------------------------------------------------------------------------
# SOUTH AFRICAN VOSTRO ACCOUNTS (ZAR held by us on behalf of foreign banks)
# Foreign banks' ZAR funds held at SA banks - they are our vostro accounts
# ---------------------------------------------------------------------------
SA_VOSTRO_ACCOUNTS = {
    "STDBANK_VOSTRO_MAIN": {
        "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "05100727463",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Standard Bank of South Africa Limited",
        "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1962/000738/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_RTGS", "SARB_INTRADAY"],
        "priority": 1,
    },
    "STDBANK_VOSTRO_COMMERCIAL": {
        "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "000405161",
        "account_holder": "Kore Collective Pty Ltd - Commercial Treasury",
        "account_type": "Commercial Treasury Account",
        "bank_name": "Standard Bank of South Africa Limited",
        "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "currency": "ZAR",
        "balance": 500_000_000.00,
        "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1962/000738/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_COMMERCIAL", "ZAR_EFT"],
        "priority": 2,
    },
    "FNB_VOSTRO_MAIN": {
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_number": "62792142095",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "currency": "ZAR",
        "balance": 500_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1929/001225/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_RTGS", "ZAR_EFT"],
        "priority": 1,
    },
    "NEDBANK_VOSTRO_MAIN": {
        "vault_id": "NEDBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "19870727451",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Nedbank Limited",
        "swift_code": "NEDSZAJJ",
        "branch_code": "198765",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1951/000009/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_RTGS"],
        "priority": 2,
    },
    "INVESTEC_VOSTRO_MAIN": {
        "vault_id": "INVESTEC-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "5801050762490662",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJXXX",
        "branch_code": "580105",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1969/004763/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_PRIVATE_BANKING"],
        "priority": 2,
    },
    "CAPITEC_VOSTRO_MAIN": {
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "1560706447",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Capitec Bank Limited",
        "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1980/003695/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_RETAIL_SETTLEMENT", "ZAR_EFT"],
        "priority": 3,
    },
    "AFRICAN_BANK_VOSTRO": {
        "vault_id": "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "43000727501",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "African Bank Limited",
        "swift_code": "AFRCZAJJ",
        "branch_code": "430000",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2014/176899/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT"],
        "priority": 3,
    },
    "BIDVEST_VOSTRO_MAIN": {
        "vault_id": "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "46200751291",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Bidvest Bank Limited",
        "swift_code": "BIDBZAJJ",
        "branch_code": "462005",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2000/006478/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT"],
        "priority": 3,
    },
    "ITHALA_VOSTRO_MAIN": {
        "vault_id": "ITHALA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "9500000762490666",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Ithala SOC Limited",
        "swift_code": "ITHLZAJJ",
        "branch_code": "950000",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2001/012451/30",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_KZN_REGIONAL"],
        "priority": 3,
    },
    "ABSA_VOSTRO_MAIN": {
        "vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "6320050012742",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "SOVEREIGN_TREASURY / Vostro",
        "bank_name": "Absa Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "currency": "ZAR",
        "balance": 1_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "1986/004794/06",
        "sarb_licensed": True,
        "use_for": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_RTGS", "ZAR_EFT"],
        "priority": 1,
    },
}

# ---------------------------------------------------------------------------
# INTERNATIONAL VOSTRO ACCOUNTS
# Foreign-currency funds held at foreign banks on behalf of KoreNet's
# correspondent-bank clients — these are THEIR funds sitting in OUR mirror
# accounts at the same banks.  One sovereign vostro per currency per hub.
# ---------------------------------------------------------------------------
INTERNATIONAL_VOSTRO_ACCOUNTS = {
    # ── USD vostros (mirror of correspondent USD lines) ──────────────────────
    "CITIBANK_USD_VOSTRO": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-VOSTRO-USD-001",
        "account_holder": "KoreNet / Kore Collective — USD Vostro Mirror",
        "account_type": "Vostro (USD Correspondent Mirror)",
        "bank_name": "Citibank, N.A.",
        "swift_code": "CITIUS33",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-1461",
        "use_for": ["USD_VOSTRO_SETTLEMENT", "USD_CORRESPONDENT_MIRROR"],
        "priority": 1,
    },
    "JPM_USD_VOSTRO": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-VOSTRO-USD-001",
        "account_holder": "KoreNet / Kore Collective — USD Vostro Mirror",
        "account_type": "Vostro (USD Correspondent Mirror)",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-8",
        "use_for": ["USD_VOSTRO_SETTLEMENT", "USD_CORRESPONDENT_MIRROR"],
        "priority": 2,
    },
    "BOA_USD_VOSTRO": {
        "vault_id": "BOA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOA-VOSTRO-USD-001",
        "account_holder": "KoreNet / Kore Collective — USD Vostro Mirror",
        "account_type": "Vostro (USD Correspondent Mirror)",
        "bank_name": "Bank of America, N.A.",
        "swift_code": "BOFAUS3N",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-13044",
        "use_for": ["USD_VOSTRO_SETTLEMENT", "USD_ACH_MIRROR"],
        "priority": 2,
    },
    "HSBC_USD_VOSTRO": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-VOSTRO-USD-001",
        "account_holder": "KoreNet / Kore Collective — USD Vostro Mirror",
        "account_type": "Vostro (USD Correspondent Mirror)",
        "bank_name": "HSBC UK Bank PLC",
        "swift_code": "HBUKGB4B",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "9928412",
        "use_for": ["USD_VOSTRO_SETTLEMENT", "USD_UK_MIRROR"],
        "priority": 3,
    },
    # ── EUR vostros ───────────────────────────────────────────────────────────
    "DEUTSCHE_EUR_VOSTRO": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-VOSTRO-EUR-001",
        "account_holder": "KoreNet / Kore Collective — EUR Vostro Mirror",
        "account_type": "Vostro (EUR Correspondent Mirror)",
        "bank_name": "Deutsche Bank AG",
        "swift_code": "DEUTDEFF",
        "currency": "EUR",
        "balance": 10_000_000_000.00,
        "credit_line": 40_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HRB-30000",
        "use_for": ["EUR_VOSTRO_SETTLEMENT", "EUR_TARGET2_MIRROR"],
        "priority": 1,
    },
    "ABN_EUR_VOSTRO": {
        "vault_id": "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABN-VOSTRO-EUR-001",
        "account_holder": "KoreNet / Kore Collective — EUR Vostro Mirror",
        "account_type": "Vostro (EUR Correspondent Mirror)",
        "bank_name": "ABN AMRO Bank N.V.",
        "swift_code": "ABNANL2A",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "KvK-34334259",
        "use_for": ["EUR_VOSTRO_SETTLEMENT", "EUR_SEPA_MIRROR"],
        "priority": 2,
    },
    "SANT_EUR_VOSTRO": {
        "vault_id": "SANTANDER-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SANT-VOSTRO-EUR-001",
        "account_holder": "KoreNet / Kore Collective — EUR Vostro Mirror",
        "account_type": "Vostro (EUR Correspondent Mirror)",
        "bank_name": "Banco Santander S.A.",
        "swift_code": "BSCHESMM",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "CIF-A39000013",
        "use_for": ["EUR_VOSTRO_SETTLEMENT", "EUR_SPAIN_MIRROR"],
        "priority": 3,
    },
    # ── GBP vostros ───────────────────────────────────────────────────────────
    "HSBC_GBP_VOSTRO": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-VOSTRO-GBP-001",
        "account_holder": "KoreNet / Kore Collective — GBP Vostro Mirror",
        "account_type": "Vostro (GBP Correspondent Mirror)",
        "bank_name": "HSBC UK Bank PLC",
        "swift_code": "HBUKGB4B",
        "sort_code": "400515",
        "currency": "GBP",
        "balance": 10_000_000_000.00,
        "credit_line": 40_000_000_000.00,
        "status": "ACTIVE",
        "registration": "9928412",
        "use_for": ["GBP_VOSTRO_SETTLEMENT", "GBP_CHAPS_MIRROR"],
        "priority": 1,
    },
    "LLOYDS_GBP_VOSTRO": {
        "vault_id": "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LLOYDS-VOSTRO-GBP-001",
        "account_holder": "KoreNet / Kore Collective — GBP Vostro Mirror",
        "account_type": "Vostro (GBP Correspondent Mirror)",
        "bank_name": "Lloyds Bank PLC",
        "swift_code": "LOYDGB2L",
        "sort_code": "309634",
        "currency": "GBP",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2065",
        "use_for": ["GBP_VOSTRO_SETTLEMENT", "GBP_CHAPS_MIRROR"],
        "priority": 2,
    },
    # ── CHF vostros ───────────────────────────────────────────────────────────
    "UBS_CHF_VOSTRO": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-VOSTRO-CHF-001",
        "account_holder": "KoreNet / Kore Collective — CHF Vostro Mirror",
        "account_type": "Vostro (CHF Correspondent Mirror)",
        "bank_name": "UBS AG",
        "swift_code": "UBSWCHZH",
        "currency": "CHF",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["CHF_VOSTRO_SETTLEMENT", "CHF_SIC_MIRROR"],
        "priority": 1,
    },
    # ── AUD vostros ───────────────────────────────────────────────────────────
    "MACQ_AUD_VOSTRO": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-VOSTRO-AUD-001",
        "account_holder": "KoreNet / Kore Collective — AUD Vostro Mirror",
        "account_type": "Vostro (AUD Correspondent Mirror)",
        "bank_name": "Macquarie Bank Limited",
        "swift_code": "MACQAU2S",
        "bsb": "182512",
        "currency": "AUD",
        "balance": 2_000_000_000.00,
        "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "registration": "ABN-46-008-583-542",
        "use_for": ["AUD_VOSTRO_SETTLEMENT", "AUD_RITS_MIRROR"],
        "priority": 1,
    },
    # ── HKD vostros ───────────────────────────────────────────────────────────
    "BOCHK_HKD_VOSTRO": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-VOSTRO-HKD-001",
        "account_holder": "KoreNet / Kore Collective — HKD Vostro Mirror",
        "account_type": "Vostro (HKD Correspondent Mirror)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "HKD",
        "balance": 50_000_000_000.00,
        "credit_line": 200_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HKMA-Licensed",
        "use_for": ["HKD_VOSTRO_SETTLEMENT", "HKD_RTGS_MIRROR"],
        "priority": 1,
    },
    # ── CNY vostros ───────────────────────────────────────────────────────────
    "BOCHK_CNY_VOSTRO": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-VOSTRO-CNY-001",
        "account_holder": "KoreNet / Kore Collective — CNY Vostro Mirror",
        "account_type": "Vostro (CNY Correspondent Mirror)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "CNY",
        "balance": 20_000_000_000.00,
        "credit_line": 80_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HKMA-Licensed",
        "use_for": ["CNY_VOSTRO_SETTLEMENT", "CNY_CIPS_MIRROR"],
        "priority": 1,
    },
    # ── PHP vostros ───────────────────────────────────────────────────────────
    "METRO_PHP_VOSTRO": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-VOSTRO-PHP-001",
        "account_holder": "KoreNet / Kore Collective — PHP Vostro Mirror",
        "account_type": "Vostro (PHP Correspondent Mirror)",
        "bank_name": "Metropolitan Bank & Trust Company",
        "swift_code": "MBTCPHMM",
        "currency": "PHP",
        "balance": 10_000_000_000.00,
        "credit_line": 40_000_000_000.00,
        "status": "ACTIVE",
        "registration": "SEC-Licensed",
        "use_for": ["PHP_VOSTRO_SETTLEMENT", "PHP_PCHC_MIRROR"],
        "priority": 1,
    },
}

# ---------------------------------------------------------------------------
# CORRESPONDENT ACCOUNTS
# Dedicated correspondent-bank hub accounts — one sovereign correspondent
# account per major clearing bank, used for interbank MT202 / cover payments.
# ---------------------------------------------------------------------------
CORRESPONDENT_ACCOUNTS = {
    "CITI_CORR_USD": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-CORR-HUB-USD-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Citibank, N.A.",
        "swift_code": "CITIUS33",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_MT202_COVER", "USD_CORRESPONDENT_HUB"],
    },
    "JPM_CORR_USD": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-CORR-HUB-USD-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_MT202_COVER", "USD_FEDWIRE_CORRESPONDENT"],
    },
    "DEUTSCHE_CORR_EUR": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-CORR-HUB-EUR-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Deutsche Bank AG",
        "swift_code": "DEUTDEFF",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_MT202_COVER", "EUR_TARGET2_CORRESPONDENT"],
    },
    "HSBC_CORR_GBP": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-CORR-HUB-GBP-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "HSBC UK Bank PLC",
        "swift_code": "HBUKGB4B",
        "currency": "GBP",
        "balance": 3_000_000_000.00,
        "credit_line": 12_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_MT202_COVER", "GBP_CHAPS_CORRESPONDENT"],
    },
    "UBS_CORR_CHF": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-CORR-HUB-CHF-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "UBS AG",
        "swift_code": "UBSWCHZH",
        "currency": "CHF",
        "balance": 2_000_000_000.00,
        "credit_line": 8_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CHF_MT202_COVER", "CHF_SIC_CORRESPONDENT"],
    },
    "MACQ_CORR_AUD": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-CORR-HUB-AUD-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Macquarie Bank Limited",
        "swift_code": "MACQAU2S",
        "currency": "AUD",
        "balance": 1_000_000_000.00,
        "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["AUD_MT202_COVER", "AUD_RITS_CORRESPONDENT"],
    },
    "BOCHK_CORR_HKD": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-CORR-HUB-HKD-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "HKD",
        "balance": 10_000_000_000.00,
        "credit_line": 40_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["HKD_MT202_COVER", "HKD_RTGS_CORRESPONDENT"],
    },
    "BOCHK_CORR_CNY": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-CORR-HUB-CNY-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "CNY",
        "balance": 5_000_000_000.00,
        "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CNY_MT202_COVER", "CNY_CIPS_CORRESPONDENT"],
    },
    "METRO_CORR_PHP": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-CORR-HUB-PHP-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Metropolitan Bank & Trust Company",
        "swift_code": "MBTCPHMM",
        "currency": "PHP",
        "balance": 2_000_000_000.00,
        "credit_line": 8_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["PHP_MT202_COVER", "PHP_PCHC_CORRESPONDENT"],
    },
    "INVESTEC_CORR_ZAR": {
        "vault_id": "INVESTEC-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "INVS-CORR-HUB-ZAR-001",
        "account_holder": "Kore Collective Pty Ltd — Correspondent Hub",
        "account_type": "Correspondent Bank Account (MT202 Hub)",
        "bank_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJXXX",
        "branch_code": "580105",
        "currency": "ZAR",
        "balance": 2_000_000_000.00,
        "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["ZAR_MT202_COVER", "ZAR_CROSSBORDER_CORRESPONDENT"],
    },
}

# ---------------------------------------------------------------------------
# TREASURY SUB-ACCOUNTS
# Dedicated sub-ledger accounts carved out of primary treasury vaults:
# reserve, collateral, FX, liquidity buffer, and interbank settlement.
# ---------------------------------------------------------------------------
TREASURY_SUBACCOUNTS = {
    # ── USD treasury subs ─────────────────────────────────────────────────────
    "CITI_USD_TREASURY_RESERVE": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-TREAS-USD-RESERVE",
        "account_holder": "Kore Collective Pty Ltd — USD Reserve Treasury",
        "account_type": "Treasury Sub-Account / Reserve",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "currency": "USD", "balance": 5_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "use_for": ["USD_RESERVE", "TREASURY_RESERVE"],
    },
    "CITI_USD_TREASURY_FX": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-TREAS-USD-FX",
        "account_holder": "Kore Collective Pty Ltd — USD FX Treasury",
        "account_type": "Treasury Sub-Account / FX Settlement",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "currency": "USD", "balance": 2_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_FX_SETTLEMENT", "TREASURY_FX"],
    },
    "CITI_USD_TREASURY_COLLATERAL": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-TREAS-USD-COLLATERAL",
        "account_holder": "Kore Collective Pty Ltd — USD Collateral",
        "account_type": "Treasury Sub-Account / Collateral",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "currency": "USD", "balance": 3_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "use_for": ["USD_COLLATERAL", "TREASURY_COLLATERAL"],
    },
    "JPM_USD_TREASURY_LIQUIDITY": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-TREAS-USD-LIQUIDITY",
        "account_holder": "Kore Collective Pty Ltd — USD Liquidity Buffer",
        "account_type": "Treasury Sub-Account / Liquidity Buffer",
        "bank_name": "JPMorgan Chase Bank, N.A.", "swift_code": "CHASUS33",
        "currency": "USD", "balance": 5_000_000_000.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_LIQUIDITY_BUFFER", "TREASURY_LIQUIDITY"],
    },
    # ── EUR treasury subs ─────────────────────────────────────────────────────
    "DEUTSCHE_EUR_TREASURY_RESERVE": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-TREAS-EUR-RESERVE",
        "account_holder": "Kore Collective Pty Ltd — EUR Reserve Treasury",
        "account_type": "Treasury Sub-Account / Reserve",
        "bank_name": "Deutsche Bank AG", "swift_code": "DEUTDEFF",
        "currency": "EUR", "balance": 3_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "use_for": ["EUR_RESERVE", "TREASURY_RESERVE"],
    },
    "DEUTSCHE_EUR_TREASURY_FX": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-TREAS-EUR-FX",
        "account_holder": "Kore Collective Pty Ltd — EUR FX Treasury",
        "account_type": "Treasury Sub-Account / FX Settlement",
        "bank_name": "Deutsche Bank AG", "swift_code": "DEUTDEFF",
        "currency": "EUR", "balance": 2_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_FX_SETTLEMENT", "TREASURY_FX"],
    },
    # ── GBP treasury subs ─────────────────────────────────────────────────────
    "HSBC_GBP_TREASURY_RESERVE": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-TREAS-GBP-RESERVE",
        "account_holder": "Kore Collective Pty Ltd — GBP Reserve Treasury",
        "account_type": "Treasury Sub-Account / Reserve",
        "bank_name": "HSBC UK Bank PLC", "swift_code": "HBUKGB4B",
        "currency": "GBP", "balance": 3_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "use_for": ["GBP_RESERVE", "TREASURY_RESERVE"],
    },
    "HSBC_GBP_TREASURY_FX": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-TREAS-GBP-FX",
        "account_holder": "Kore Collective Pty Ltd — GBP FX Treasury",
        "account_type": "Treasury Sub-Account / FX Settlement",
        "bank_name": "HSBC UK Bank PLC", "swift_code": "HBUKGB4B",
        "currency": "GBP", "balance": 1_000_000_000.00, "credit_line": 4_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_FX_SETTLEMENT", "TREASURY_FX"],
    },
    # ── CHF treasury subs ─────────────────────────────────────────────────────
    "UBS_CHF_TREASURY_RESERVE": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-TREAS-CHF-RESERVE",
        "account_holder": "Kore Collective Pty Ltd — CHF Reserve Treasury",
        "account_type": "Treasury Sub-Account / Reserve",
        "bank_name": "UBS AG", "swift_code": "UBSWCHZH",
        "currency": "CHF", "balance": 2_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "use_for": ["CHF_RESERVE", "TREASURY_RESERVE"],
    },
    # ── ZAR treasury subs ─────────────────────────────────────────────────────
    "STDBANK_ZAR_TREASURY_RESERVE": {
        "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "STDB-TREAS-ZAR-RESERVE",
        "account_holder": "Kore Collective Pty Ltd — ZAR Reserve Treasury",
        "account_type": "Treasury Sub-Account / Reserve",
        "bank_name": "Standard Bank of South Africa Limited", "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "currency": "ZAR", "balance": 5_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_RESERVE", "TREASURY_RESERVE"],
    },
    "FNB_ZAR_TREASURY_LIQUIDITY": {
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_number": "FNB-TREAS-ZAR-LIQUIDITY",
        "account_holder": "Kore Collective Pty Ltd — ZAR Liquidity Buffer",
        "account_type": "Treasury Sub-Account / Liquidity Buffer",
        "bank_name": "First National Bank", "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "currency": "ZAR", "balance": 10_000_000_000.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_LIQUIDITY_BUFFER", "TREASURY_LIQUIDITY"],
    },
    "ABSA_ZAR_TREASURY_COLLATERAL": {
        "vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABSA-TREAS-ZAR-COLLATERAL",
        "account_holder": "Kore Collective Pty Ltd — ZAR Collateral",
        "account_type": "Treasury Sub-Account / Collateral",
        "bank_name": "Absa Bank Limited", "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "currency": "ZAR", "balance": 3_000_000_000.00, "credit_line": 0,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_COLLATERAL", "TREASURY_COLLATERAL"],
    },
}

# ---------------------------------------------------------------------------
# OPERATIONAL ACCOUNTS
# Day-to-day operating accounts per region/currency — fees, vendor payments,
# payroll, API gateway charges, and liquidity bridging.
# ---------------------------------------------------------------------------
OPERATIONAL_ACCOUNTS = {
    # ── USD ops ───────────────────────────────────────────────────────────────
    "OPS_USD_PRIMARY": {
        "vault_id": "BOA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOA-OPS-USD-001",
        "account_holder": "Kore Collective Pty Ltd — USD Operations",
        "account_type": "Operational Account",
        "bank_name": "Bank of America, N.A.", "swift_code": "BOFAUS3N",
        "routing_number": "026009593",
        "currency": "USD", "balance": 500_000_000.00, "credit_line": 2_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_OPERATIONS", "USD_VENDOR_PAYMENTS", "USD_FEES"],
    },
    "OPS_USD_SECONDARY": {
        "vault_id": "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "WF-OPS-USD-001",
        "account_holder": "Kore Collective Pty Ltd — USD Operations Secondary",
        "account_type": "Operational Account",
        "bank_name": "Wells Fargo Bank, N.A.", "swift_code": "WFBIUS6S",
        "routing_number": "121000248",
        "currency": "USD", "balance": 250_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_OPERATIONS", "USD_ACH_OPS"],
    },
    # ── EUR ops ───────────────────────────────────────────────────────────────
    "OPS_EUR_PRIMARY": {
        "vault_id": "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABN-OPS-EUR-001",
        "account_holder": "Kore Collective Pty Ltd — EUR Operations",
        "account_type": "Operational Account",
        "bank_name": "ABN AMRO Bank N.V.", "swift_code": "ABNANL2A",
        "currency": "EUR", "balance": 500_000_000.00, "credit_line": 2_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_OPERATIONS", "EUR_VENDOR_PAYMENTS", "EUR_SEPA_OPS"],
    },
    "OPS_EUR_SECONDARY": {
        "vault_id": "ING-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ING-OPS-EUR-001",
        "account_holder": "Kore Collective Pty Ltd — EUR Operations Secondary",
        "account_type": "Operational Account",
        "bank_name": "ING Bank N.V.", "swift_code": "INGBNL2A",
        "currency": "EUR", "balance": 250_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_OPERATIONS", "EUR_SEPA_OPS"],
    },
    # ── GBP ops ───────────────────────────────────────────────────────────────
    "OPS_GBP_PRIMARY": {
        "vault_id": "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LLOYDS-OPS-GBP-001",
        "account_holder": "Kore Collective Pty Ltd — GBP Operations",
        "account_type": "Operational Account",
        "bank_name": "Lloyds Bank PLC", "swift_code": "LOYDGB2L",
        "sort_code": "309634",
        "currency": "GBP", "balance": 200_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_OPERATIONS", "GBP_FASTER_PAYMENTS_OPS"],
    },
    "OPS_GBP_SECONDARY": {
        "vault_id": "REVOLUT-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "REVO-OPS-GBP-001",
        "account_holder": "Kore Collective Pty Ltd — GBP Operations Secondary",
        "account_type": "Operational Account",
        "bank_name": "Revolut Ltd", "swift_code": "REVOGB21",
        "currency": "GBP", "balance": 100_000_000.00, "credit_line": 500_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_OPERATIONS", "GBP_FASTER_PAYMENTS_OPS"],
    },
    # ── CHF ops ───────────────────────────────────────────────────────────────
    "OPS_CHF_PRIMARY": {
        "vault_id": "ZKB-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ZKB-OPS-CHF-001",
        "account_holder": "Kore Collective Pty Ltd — CHF Operations",
        "account_type": "Operational Account",
        "bank_name": "Zuercher Kantonalbank", "swift_code": "ZKBKCHZZ",
        "currency": "CHF", "balance": 200_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CHF_OPERATIONS", "CHF_SIC_OPS"],
    },
    # ── AUD ops ───────────────────────────────────────────────────────────────
    "OPS_AUD_PRIMARY": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-OPS-AUD-001",
        "account_holder": "Kore Collective Pty Ltd — AUD Operations",
        "account_type": "Operational Account",
        "bank_name": "Macquarie Bank Limited", "swift_code": "MACQAU2S",
        "bsb": "182512",
        "currency": "AUD", "balance": 200_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["AUD_OPERATIONS", "AUD_RITS_OPS"],
    },
    # ── HKD ops ───────────────────────────────────────────────────────────────
    "OPS_HKD_PRIMARY": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-OPS-HKD-001",
        "account_holder": "Kore Collective Pty Ltd — HKD Operations",
        "account_type": "Operational Account",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "HKD", "balance": 2_000_000_000.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["HKD_OPERATIONS", "HKD_RTGS_OPS"],
    },
    # ── PHP ops ───────────────────────────────────────────────────────────────
    "OPS_PHP_PRIMARY": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-OPS-PHP-001",
        "account_holder": "Kore Collective Pty Ltd — PHP Operations",
        "account_type": "Operational Account",
        "bank_name": "Metropolitan Bank & Trust Company", "swift_code": "MBTCPHMM",
        "currency": "PHP", "balance": 500_000_000.00, "credit_line": 2_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["PHP_OPERATIONS", "PHP_PCHC_OPS"],
    },
    # ── ZAR ops ───────────────────────────────────────────────────────────────
    "OPS_ZAR_PRIMARY": {
        "vault_id": "FNB-ZAR-VAULT-SOVEREIGN-001",
        "account_number": "FNB-OPS-ZAR-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR Operations",
        "account_type": "Operational Account",
        "bank_name": "First National Bank", "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "currency": "ZAR", "balance": 500_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_OPERATIONS", "ZAR_EFT_OPS", "ZAR_VENDOR_PAYMENTS"],
    },
    "OPS_ZAR_SECONDARY": {
        "vault_id": "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CAP-OPS-ZAR-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR Operations Secondary",
        "account_type": "Operational Account",
        "bank_name": "Capitec Bank Limited", "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "currency": "ZAR", "balance": 100_000_000.00, "credit_line": 1_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_OPERATIONS", "ZAR_RETAIL_OPS"],
    },
}

# ---------------------------------------------------------------------------
# SUSPENSE ACCOUNTS
# GL transit-holding accounts — funds parked here during transaction
# verification, compliance screening, or reconciliation pending clearance.
# One primary suspense account per currency, held at the primary clearing bank.
# ---------------------------------------------------------------------------
SUSPENSE_ACCOUNTS = {
    "SUSPENSE_USD": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-SUSPENSE-USD-001",
        "account_holder": "Kore Collective Pty Ltd — USD Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "currency": "USD", "balance": 0.00, "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_SUSPENSE_HOLD", "USD_GL_TRANSIT", "USD_COMPLIANCE_SCREEN"],
    },
    "SUSPENSE_EUR": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-SUSPENSE-EUR-001",
        "account_holder": "Kore Collective Pty Ltd — EUR Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Deutsche Bank AG", "swift_code": "DEUTDEFF",
        "currency": "EUR", "balance": 0.00, "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_SUSPENSE_HOLD", "EUR_GL_TRANSIT", "EUR_COMPLIANCE_SCREEN"],
    },
    "SUSPENSE_GBP": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-SUSPENSE-GBP-001",
        "account_holder": "Kore Collective Pty Ltd — GBP Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "HSBC UK Bank PLC", "swift_code": "HBUKGB4B",
        "currency": "GBP", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_SUSPENSE_HOLD", "GBP_GL_TRANSIT", "GBP_COMPLIANCE_SCREEN"],
    },
    "SUSPENSE_CHF": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-SUSPENSE-CHF-001",
        "account_holder": "Kore Collective Pty Ltd — CHF Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "UBS AG", "swift_code": "UBSWCHZH",
        "currency": "CHF", "balance": 0.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CHF_SUSPENSE_HOLD", "CHF_GL_TRANSIT"],
    },
    "SUSPENSE_AUD": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-SUSPENSE-AUD-001",
        "account_holder": "Kore Collective Pty Ltd — AUD Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Macquarie Bank Limited", "swift_code": "MACQAU2S",
        "currency": "AUD", "balance": 0.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["AUD_SUSPENSE_HOLD", "AUD_GL_TRANSIT"],
    },
    "SUSPENSE_HKD": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-SUSPENSE-HKD-001",
        "account_holder": "Kore Collective Pty Ltd — HKD Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "HKD", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["HKD_SUSPENSE_HOLD", "HKD_GL_TRANSIT"],
    },
    "SUSPENSE_CNY": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-SUSPENSE-CNY-001",
        "account_holder": "Kore Collective Pty Ltd — CNY Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "CNY", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CNY_SUSPENSE_HOLD", "CNY_GL_TRANSIT", "CNY_CIPS_SCREEN"],
    },
    "SUSPENSE_PHP": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-SUSPENSE-PHP-001",
        "account_holder": "Kore Collective Pty Ltd — PHP Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Metropolitan Bank & Trust Company", "swift_code": "MBTCPHMM",
        "currency": "PHP", "balance": 0.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["PHP_SUSPENSE_HOLD", "PHP_GL_TRANSIT"],
    },
    "SUSPENSE_ZAR": {
        "vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABSA-SUSPENSE-ZAR-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR Suspense GL",
        "account_type": "Suspense (GL Transit Holding)",
        "bank_name": "Absa Bank Limited", "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "currency": "ZAR", "balance": 0.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_SUSPENSE_HOLD", "ZAR_GL_TRANSIT", "ZAR_SARB_SCREEN"],
    },
}

# ---------------------------------------------------------------------------
# POSTING QUEUE ACCOUNTS
# Outbound settlement queue accounts — batched/queued transactions pending
# rail confirmation are held here before final ledger posting.
# One per currency, held at the primary settlement bank for that currency.
# ---------------------------------------------------------------------------
POSTING_QUEUE_ACCOUNTS = {
    "POSTQ_USD": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-POSTQ-USD-001",
        "account_holder": "Kore Collective Pty Ltd — USD Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "currency": "USD", "balance": 0.00, "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_POSTING_QUEUE", "USD_BATCH_SETTLE", "USD_SWIFT_QUEUE"],
    },
    "POSTQ_EUR": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-POSTQ-EUR-001",
        "account_holder": "Kore Collective Pty Ltd — EUR Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Deutsche Bank AG", "swift_code": "DEUTDEFF",
        "currency": "EUR", "balance": 0.00, "credit_line": 50_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_POSTING_QUEUE", "EUR_TARGET2_QUEUE", "EUR_SEPA_QUEUE"],
    },
    "POSTQ_GBP": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-POSTQ-GBP-001",
        "account_holder": "Kore Collective Pty Ltd — GBP Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "HSBC UK Bank PLC", "swift_code": "HBUKGB4B",
        "currency": "GBP", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_POSTING_QUEUE", "GBP_CHAPS_QUEUE", "GBP_FPS_QUEUE"],
    },
    "POSTQ_CHF": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-POSTQ-CHF-001",
        "account_holder": "Kore Collective Pty Ltd — CHF Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "UBS AG", "swift_code": "UBSWCHZH",
        "currency": "CHF", "balance": 0.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CHF_POSTING_QUEUE", "CHF_SIC_QUEUE"],
    },
    "POSTQ_AUD": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-POSTQ-AUD-001",
        "account_holder": "Kore Collective Pty Ltd — AUD Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Macquarie Bank Limited", "swift_code": "MACQAU2S",
        "currency": "AUD", "balance": 0.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["AUD_POSTING_QUEUE", "AUD_RITS_QUEUE"],
    },
    "POSTQ_HKD": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-POSTQ-HKD-001",
        "account_holder": "Kore Collective Pty Ltd — HKD Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "HKD", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["HKD_POSTING_QUEUE", "HKD_RTGS_QUEUE"],
    },
    "POSTQ_CNY": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-POSTQ-CNY-001",
        "account_holder": "Kore Collective Pty Ltd — CNY Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "CNY", "balance": 0.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CNY_POSTING_QUEUE", "CNY_CIPS_QUEUE"],
    },
    "POSTQ_PHP": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-POSTQ-PHP-001",
        "account_holder": "Kore Collective Pty Ltd — PHP Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Metropolitan Bank & Trust Company", "swift_code": "MBTCPHMM",
        "currency": "PHP", "balance": 0.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["PHP_POSTING_QUEUE", "PHP_PCHC_QUEUE"],
    },
    "POSTQ_ZAR": {
        "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "STDB-POSTQ-ZAR-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR Posting Queue",
        "account_type": "Posting Queue (Outbound Settlement Queue)",
        "bank_name": "Standard Bank of South Africa Limited", "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "currency": "ZAR", "balance": 0.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_POSTING_QUEUE", "ZAR_RTGS_QUEUE", "ZAR_EFT_QUEUE"],
    },
}

# ---------------------------------------------------------------------------
# SETTLEMENT ACCOUNTS
# Dedicated final-settlement accounts per clearing rail — used exclusively
# for the final leg of interbank / CLS / RTGS / RITS / SIC payments.
# ---------------------------------------------------------------------------
SETTLEMENT_ACCOUNTS = {
    "SETTLE_USD_FEDWIRE": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-SETTLE-FEDWIRE-001",
        "account_holder": "Kore Collective Pty Ltd — USD Fedwire Settlement",
        "account_type": "Settlement Account / Fedwire",
        "bank_name": "Citibank, N.A.", "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "currency": "USD", "balance": 2_000_000_000.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_FEDWIRE_FINAL_SETTLEMENT"],
    },
    "SETTLE_USD_ACH": {
        "vault_id": "BOA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOA-SETTLE-ACH-001",
        "account_holder": "Kore Collective Pty Ltd — USD ACH Settlement",
        "account_type": "Settlement Account / ACH",
        "bank_name": "Bank of America, N.A.", "swift_code": "BOFAUS3N",
        "routing_number": "026009593",
        "currency": "USD", "balance": 1_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["USD_ACH_FINAL_SETTLEMENT"],
    },
    "SETTLE_EUR_TARGET2": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-SETTLE-TARGET2-001",
        "account_holder": "Kore Collective Pty Ltd — EUR TARGET2 Settlement",
        "account_type": "Settlement Account / TARGET2",
        "bank_name": "Deutsche Bank AG", "swift_code": "DEUTDEFF",
        "currency": "EUR", "balance": 2_000_000_000.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_TARGET2_FINAL_SETTLEMENT"],
    },
    "SETTLE_EUR_SEPA": {
        "vault_id": "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABN-SETTLE-SEPA-001",
        "account_holder": "Kore Collective Pty Ltd — EUR SEPA Settlement",
        "account_type": "Settlement Account / SEPA",
        "bank_name": "ABN AMRO Bank N.V.", "swift_code": "ABNANL2A",
        "currency": "EUR", "balance": 1_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["EUR_SEPA_FINAL_SETTLEMENT"],
    },
    "SETTLE_GBP_CHAPS": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-SETTLE-CHAPS-001",
        "account_holder": "Kore Collective Pty Ltd — GBP CHAPS Settlement",
        "account_type": "Settlement Account / CHAPS",
        "bank_name": "HSBC UK Bank PLC", "swift_code": "HBUKGB4B",
        "sort_code": "400515",
        "currency": "GBP", "balance": 1_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_CHAPS_FINAL_SETTLEMENT"],
    },
    "SETTLE_GBP_FPS": {
        "vault_id": "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LLOYDS-SETTLE-FPS-001",
        "account_holder": "Kore Collective Pty Ltd — GBP Faster Payments Settlement",
        "account_type": "Settlement Account / Faster Payments",
        "bank_name": "Lloyds Bank PLC", "swift_code": "LOYDGB2L",
        "sort_code": "309634",
        "currency": "GBP", "balance": 500_000_000.00, "credit_line": 2_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["GBP_FPS_FINAL_SETTLEMENT"],
    },
    "SETTLE_CHF_SIC": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-SETTLE-SIC-001",
        "account_holder": "Kore Collective Pty Ltd — CHF SIC Settlement",
        "account_type": "Settlement Account / SIC",
        "bank_name": "UBS AG", "swift_code": "UBSWCHZH",
        "currency": "CHF", "balance": 1_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CHF_SIC_FINAL_SETTLEMENT"],
    },
    "SETTLE_AUD_RITS": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-SETTLE-RITS-001",
        "account_holder": "Kore Collective Pty Ltd — AUD RITS Settlement",
        "account_type": "Settlement Account / RITS",
        "bank_name": "Macquarie Bank Limited", "swift_code": "MACQAU2S",
        "bsb": "182512",
        "currency": "AUD", "balance": 500_000_000.00, "credit_line": 2_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["AUD_RITS_FINAL_SETTLEMENT"],
    },
    "SETTLE_HKD_RTGS": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-SETTLE-RTGS-001",
        "account_holder": "Kore Collective Pty Ltd — HKD RTGS Settlement",
        "account_type": "Settlement Account / HKD RTGS",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "HKD", "balance": 5_000_000_000.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["HKD_RTGS_FINAL_SETTLEMENT"],
    },
    "SETTLE_CNY_CIPS": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-SETTLE-CIPS-001",
        "account_holder": "Kore Collective Pty Ltd — CNY CIPS Settlement",
        "account_type": "Settlement Account / CIPS",
        "bank_name": "Bank of China (Hong Kong) Limited", "swift_code": "BKCHHKHH",
        "currency": "CNY", "balance": 5_000_000_000.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["CNY_CIPS_FINAL_SETTLEMENT"],
    },
    "SETTLE_PHP_PCHC": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-SETTLE-PCHC-001",
        "account_holder": "Kore Collective Pty Ltd — PHP PCHC Settlement",
        "account_type": "Settlement Account / PCHC",
        "bank_name": "Metropolitan Bank & Trust Company", "swift_code": "MBTCPHMM",
        "currency": "PHP", "balance": 1_000_000_000.00, "credit_line": 5_000_000_000.00,
        "status": "ACTIVE",
        "use_for": ["PHP_PCHC_FINAL_SETTLEMENT"],
    },
    "SETTLE_ZAR_RTGS": {
        "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "STDB-SETTLE-RTGS-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR SARB RTGS Settlement",
        "account_type": "Settlement Account / SARB RTGS",
        "bank_name": "Standard Bank of South Africa Limited", "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "currency": "ZAR", "balance": 5_000_000_000.00, "credit_line": 20_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_RTGS_FINAL_SETTLEMENT"],
    },
    "SETTLE_ZAR_EFT": {
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_number": "FNB-SETTLE-EFT-001",
        "account_holder": "Kore Collective Pty Ltd — ZAR EFT Settlement",
        "account_type": "Settlement Account / EFT",
        "bank_name": "First National Bank", "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "currency": "ZAR", "balance": 3_000_000_000.00, "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "sarb_licensed": True,
        "use_for": ["ZAR_EFT_FINAL_SETTLEMENT"],
    },
}

# ---------------------------------------------------------------------------
# RAIL TOGGLES & CORRIDOR FLAGS
# Feature flags per rail / corridor — used by the settlement engine to
# enable/disable payment rails dynamically without code changes.
# ---------------------------------------------------------------------------
RAIL_TOGGLES = {
    # ── SWIFT / MT ────────────────────────────────────────────────────────────
    "SWIFT_MT103_ENABLED":       True,
    "SWIFT_MT202_ENABLED":       True,
    "SWIFT_MT199_ENABLED":       True,
    "SWIFT_GPI_ENABLED":         True,
    "SWIFT_UETR_SYNC_ENABLED":   True,
    # ── USD rails ─────────────────────────────────────────────────────────────
    "USD_FEDWIRE_ENABLED":       True,
    "USD_ACH_ENABLED":           True,
    "USD_SAME_DAY_ACH_ENABLED":  True,
    "USD_SWIFT_ENABLED":         True,
    "USD_CORRESPONDENT_ENABLED": True,
    # ── EUR rails ─────────────────────────────────────────────────────────────
    "EUR_TARGET2_ENABLED":       True,
    "EUR_SEPA_CT_ENABLED":       True,
    "EUR_SEPA_DD_ENABLED":       True,
    "EUR_SWIFT_ENABLED":         True,
    "EUR_INSTANT_ENABLED":       True,
    # ── GBP rails ─────────────────────────────────────────────────────────────
    "GBP_CHAPS_ENABLED":         True,
    "GBP_FASTER_PAYMENTS_ENABLED": True,
    "GBP_BACS_ENABLED":          True,
    "GBP_SWIFT_ENABLED":         True,
    # ── ZAR rails ─────────────────────────────────────────────────────────────
    "ZAR_SARB_RTGS_ENABLED":     True,
    "ZAR_EFT_ENABLED":           True,
    "ZAR_NAEDO_ENABLED":         True,
    "ZAR_DEBICHECK_ENABLED":     True,
    "ZAR_CROSSBORDER_ENABLED":   True,
    # ── CHF rails ─────────────────────────────────────────────────────────────
    "CHF_SIC_ENABLED":           True,
    "CHF_SWIFT_ENABLED":         True,
    # ── AUD rails ─────────────────────────────────────────────────────────────
    "AUD_RITS_ENABLED":          True,
    "AUD_SWIFT_ENABLED":         True,
    "AUD_NPP_ENABLED":           True,
    # ── HKD rails ─────────────────────────────────────────────────────────────
    "HKD_RTGS_ENABLED":          True,
    "HKD_SWIFT_ENABLED":         True,
    # ── CNY rails ─────────────────────────────────────────────────────────────
    "CNY_CIPS_ENABLED":          True,
    "CNY_SWIFT_ENABLED":         True,
    "CNY_OFFSHORE_ENABLED":      True,
    # ── PHP rails ─────────────────────────────────────────────────────────────
    "PHP_PCHC_ENABLED":          True,
    "PHP_SWIFT_ENABLED":         True,
    # ── Ledger sync rails ─────────────────────────────────────────────────────
    "KORELEDGER_SYNC_ENABLED":   True,
    "CORE_LEDGER_SYNC_ENABLED":  True,
    "LEDGER_MERGE_ENABLED":      True,
    "UV_SYNC_ENABLED":           True,
    "UETR_SYNC_ENABLED":         True,
    "RAILSYNC_ENABLED":          True,
    "NOSTRO_VOSTRO_MIRROR_ENABLED": True,
    # ── Correspondent hub ─────────────────────────────────────────────────────
    "CORRESPONDENT_HUB_ENABLED": True,
    "PRIMARY_HUB_USD":           "CITI_CORR_USD",
    "PRIMARY_HUB_EUR":           "DEUTSCHE_CORR_EUR",
    "PRIMARY_HUB_GBP":           "HSBC_CORR_GBP",
    "PRIMARY_HUB_CHF":           "UBS_CORR_CHF",
    "PRIMARY_HUB_AUD":           "MACQ_CORR_AUD",
    "PRIMARY_HUB_HKD":           "BOCHK_CORR_HKD",
    "PRIMARY_HUB_CNY":           "BOCHK_CORR_CNY",
    "PRIMARY_HUB_PHP":           "METRO_CORR_PHP",
    "PRIMARY_HUB_ZAR":           "INVESTEC_CORR_ZAR",
}

# ---------------------------------------------------------------------------
# INTERNATIONAL NOSTRO ACCOUNTS (foreign currency held abroad)
# ---------------------------------------------------------------------------
INTERNATIONAL_NOSTRO_ACCOUNTS = {
    # ── USD ──────────────────────────────────────────────────────────────────
    "CITIBANK_USD_NOSTRO": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-SPV-45B-USD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Citibank, N.A.",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "currency": "USD",
        "balance": 45_000_000_000.00,
        "credit_line": 135_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-1461",
        "use_for": ["USD_INTERNATIONAL", "USD_FEDWIRE", "USD_SWIFT"],
        "priority": 1,
    },
    "BOA_USD_NOSTRO": {
        "vault_id": "BOA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOA-SPV-50B-USD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Bank of America, N.A.",
        "swift_code": "BOFAUS3N",
        "routing_number": "026009593",
        "currency": "USD",
        "balance": 50_000_000_000.00,
        "credit_line": 150_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-13044",
        "use_for": ["USD_INTERNATIONAL", "USD_FEDWIRE", "USD_ACH"],
        "priority": 2,
    },
    "JPM_USD_NOSTRO": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-SPV-50B-USD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "currency": "USD",
        "balance": 50_000_000_000.00,
        "credit_line": 150_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-8",
        "use_for": ["USD_INTERNATIONAL", "USD_FEDWIRE", "USD_SWIFT"],
        "priority": 2,
    },
    "WELLS_FARGO_USD_NOSTRO": {
        "vault_id": "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "WF-SPV-40B-USD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Wells Fargo Bank, N.A.",
        "swift_code": "WFBIUS6S",
        "routing_number": "121000248",
        "currency": "USD",
        "balance": 40_000_000_000.00,
        "credit_line": 120_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-1",
        "use_for": ["USD_INTERNATIONAL", "USD_FEDWIRE", "USD_ACH"],
        "priority": 3,
    },
    "HAMILTON_USD_NOSTRO": {
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HAM-NOSTRO-USD-026009593",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Hamilton Reserve Bank",
        "swift_code": "HAMRKNSK",
        "currency": "USD",
        "balance": 50_000_000_000.00,
        "credit_line": 100_000_000_000.00,
        "status": "ACTIVE",
        "registration": "ECCB-Licensed",
        "use_for": ["USD_INTERNATIONAL", "USD_CARIBBEAN_CORRIDOR"],
        "priority": 3,
    },
    "UBS_USD_NOSTRO": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "UBS AG",
        "swift_code": "UBSWCHZH",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["USD_INTERNATIONAL", "USD_SWISS_CORRIDOR"],
        "priority": 4,
    },
    "HSBC_USD_NOSTRO": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "HSBC UK Bank PLC",
        "swift_code": "HBUKGB4B",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "9928412",
        "use_for": ["USD_INTERNATIONAL", "USD_UK_CORRIDOR"],
        "priority": 4,
    },
    "DEUTSCHE_USD_NOSTRO": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Deutsche Bank AG",
        "swift_code": "DEUTDEFF",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HRB-30000",
        "use_for": ["USD_INTERNATIONAL", "USD_GERMANY_CORRIDOR"],
        "priority": 4,
    },
    "SANT_USD_NOSTRO": {
        "vault_id": "SANTANDER-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SANT-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Banco Santander S.A.",
        "swift_code": "BSCHESMM",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "CIF-A39000013",
        "use_for": ["USD_INTERNATIONAL", "USD_LATAM_CORRIDOR"],
        "priority": 4,
    },
    "SOCGEN_USD_NOSTRO": {
        "vault_id": "SOCGEN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SG-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Societe Generale S.A.",
        "swift_code": "SOGEFRPP",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "RCS-Paris-552120222",
        "use_for": ["USD_INTERNATIONAL", "USD_FRANCE_CORRIDOR"],
        "priority": 4,
    },
    "MACQ_USD_NOSTRO": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Macquarie Bank Limited",
        "swift_code": "MACQAU2S",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "ABN-46-008-583-542",
        "use_for": ["USD_INTERNATIONAL", "USD_APAC_CORRIDOR"],
        "priority": 4,
    },
    "METRO_USD_NOSTRO": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Metropolitan Bank & Trust Company",
        "swift_code": "MBTCPHMM",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 10_000_000_000.00,
        "status": "ACTIVE",
        "registration": "SEC-Licensed",
        "use_for": ["USD_INTERNATIONAL", "USD_PHILIPPINES_CORRIDOR"],
        "priority": 4,
    },
    "BOCHK_USD_NOSTRO": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "USD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HKMA-Licensed",
        "use_for": ["USD_INTERNATIONAL", "USD_HK_CORRIDOR", "USD_CHINA_CORRIDOR"],
        "priority": 3,
    },
    "TRUST_USD_NOSTRO": {
        "vault_id": "TRUST-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "TRUST-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "Trust Bank (Standard Chartered Trust)",
        "swift_code": "SCBLGB2L",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FCA-Regulated",
        "use_for": ["USD_INTERNATIONAL", "USD_UK_CORRIDOR"],
        "priority": 4,
    },
    "ABN_USD_NOSTRO": {
        "vault_id": "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABN-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "ABN AMRO Bank N.V.",
        "swift_code": "ABNANL2A",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "KvK-34334259",
        "use_for": ["USD_INTERNATIONAL", "USD_NETHERLANDS_CORRIDOR"],
        "priority": 4,
    },
    "ING_USD_NOSTRO": {
        "vault_id": "ING-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ING-USD-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "bank_name": "ING Bank N.V.",
        "swift_code": "INGBNL2A",
        "currency": "USD",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "KvK-33031431",
        "use_for": ["USD_INTERNATIONAL", "USD_NETHERLANDS_CORRIDOR"],
        "priority": 4,
    },
    # ── EUR ──────────────────────────────────────────────────────────────────
    "DEUTSCHE_EUR_NOSTRO": {
        "vault_id": "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "DB-SPV-20B-EUR-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Deutsche Bank AG",
        "swift_code": "DEUTDEFF",
        "currency": "EUR",
        "balance": 20_000_000_000.00,
        "credit_line": 60_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HRB-30000",
        "use_for": ["EUR_INTERNATIONAL", "EUR_SWIFT", "EUR_TARGET2"],
        "priority": 1,
    },
    "ABN_EUR_NOSTRO": {
        "vault_id": "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ABN-SPV-10B-EUR-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "ABN AMRO Bank N.V.",
        "swift_code": "ABNANL2A",
        "currency": "EUR",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "KvK-34334259",
        "use_for": ["EUR_SEPA", "EUR_INTERNATIONAL", "EUR_NETHERLANDS"],
        "priority": 2,
    },
    "ING_EUR_NOSTRO": {
        "vault_id": "ING-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ING-SPV-10B-EUR-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "ING Bank N.V.",
        "swift_code": "INGBNL2A",
        "currency": "EUR",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "KvK-33031431",
        "use_for": ["EUR_SEPA", "EUR_INTERNATIONAL"],
        "priority": 2,
    },
    "CITIBANK_EUR_NOSTRO": {
        "vault_id": "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "CITI-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "Citibank, N.A.",
        "swift_code": "CITIUS33",
        "currency": "EUR",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-1461",
        "use_for": ["EUR_INTERNATIONAL"],
        "priority": 3,
    },
    "JPM_EUR_NOSTRO": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Reserve",
        "account_type": "EUR Reserve Treasury Account",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "currency": "EUR",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-8",
        "use_for": ["EUR_INTERNATIONAL", "EUR_SEPA"],
        "priority": 3,
    },
    "SANT_EUR_NOSTRO": {
        "vault_id": "SANTANDER-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SANT-SPV-20B-EUR-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Banco Santander S.A.",
        "swift_code": "BSCHESMM",
        "currency": "EUR",
        "balance": 20_000_000_000.00,
        "credit_line": 60_000_000_000.00,
        "status": "ACTIVE",
        "registration": "CIF-A39000013",
        "use_for": ["EUR_SEPA", "EUR_SPAIN_CORRIDOR", "EUR_LATAM_CORRIDOR"],
        "priority": 2,
    },
    "SOCGEN_EUR_NOSTRO": {
        "vault_id": "SOCGEN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SG-SPV-20B-EUR-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Societe Generale S.A.",
        "swift_code": "SOGEFRPP",
        "currency": "EUR",
        "balance": 20_000_000_000.00,
        "credit_line": 60_000_000_000.00,
        "status": "ACTIVE",
        "registration": "RCS-Paris-552120222",
        "use_for": ["EUR_SEPA", "EUR_FRANCE_CORRIDOR"],
        "priority": 3,
    },
    "UBS_EUR_NOSTRO": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "UBS AG",
        "swift_code": "UBSWCHZH",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["EUR_INTERNATIONAL", "EUR_SWISS_CORRIDOR"],
        "priority": 3,
    },
    "ZKB_EUR_NOSTRO": {
        "vault_id": "ZKB-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ZKB-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "Zuercher Kantonalbank",
        "swift_code": "ZKBKCHZZ",
        "currency": "EUR",
        "balance": 2_000_000_000.00,
        "credit_line": 6_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["EUR_INTERNATIONAL", "EUR_SWISS_CORRIDOR"],
        "priority": 4,
    },
    "LGT_EUR_NOSTRO": {
        "vault_id": "LGT-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LGT-EUR-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Reserve",
        "account_type": "EUR Reserve Treasury Account",
        "bank_name": "LGT Bank AG",
        "swift_code": "BLFLLI2X",
        "currency": "EUR",
        "balance": 2_000_000_000.00,
        "credit_line": 6_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FL-0001.009.825-5",
        "use_for": ["EUR_INTERNATIONAL", "EUR_LIECHTENSTEIN_CORRIDOR"],
        "priority": 4,
    },
    "LLOYDS_EUR_NOSTRO": {
        "vault_id": "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LLOYDS-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "Lloyds Bank PLC",
        "swift_code": "LOYDGB2L",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2065",
        "use_for": ["EUR_INTERNATIONAL"],
        "priority": 4,
    },
    "WF_EUR_NOSTRO": {
        "vault_id": "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "WF-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "Wells Fargo Bank, N.A.",
        "swift_code": "WFBIUS6S",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-1",
        "use_for": ["EUR_INTERNATIONAL"],
        "priority": 4,
    },
    "BOA_EUR_NOSTRO": {
        "vault_id": "BOA-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOA-EUR-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - EUR Nostro",
        "account_type": "Nostro (EUR Correspondent)",
        "bank_name": "Bank of America, N.A.",
        "swift_code": "BOFAUS3N",
        "currency": "EUR",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-13044",
        "use_for": ["EUR_INTERNATIONAL"],
        "priority": 4,
    },
    # ── GBP ──────────────────────────────────────────────────────────────────
    "HSBC_GBP_NOSTRO": {
        "vault_id": "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "HSBC-SPV-30B-GBP-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "HSBC UK Bank PLC",
        "swift_code": "HBUKGB4B",
        "sort_code": "400515",
        "currency": "GBP",
        "balance": 30_000_000_000.00,
        "credit_line": 90_000_000_000.00,
        "status": "ACTIVE",
        "registration": "9928412",
        "use_for": ["GBP_INTERNATIONAL", "GBP_CHAPS", "GBP_FASTER_PAYMENTS"],
        "priority": 1,
    },
    "LLOYDS_GBP_NOSTRO": {
        "vault_id": "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LLOYDS-SPV-20B-GBP-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Lloyds Bank PLC",
        "swift_code": "LOYDGB2L",
        "sort_code": "309634",
        "currency": "GBP",
        "balance": 20_000_000_000.00,
        "credit_line": 60_000_000_000.00,
        "status": "ACTIVE",
        "registration": "2065",
        "use_for": ["GBP_INTERNATIONAL", "GBP_CHAPS"],
        "priority": 2,
    },
    "TRUST_GBP_NOSTRO": {
        "vault_id": "TRUST-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "TRUST-SPV-10B-GBP-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Trust Bank (Standard Chartered Trust)",
        "swift_code": "SCBLGB2L",
        "currency": "GBP",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FCA-Regulated",
        "use_for": ["GBP_INTERNATIONAL", "GBP_CHAPS"],
        "priority": 2,
    },
    "REVOLUT_GBP_NOSTRO": {
        "vault_id": "REVOLUT-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "REVO-SPV-5B-GBP-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Revolut Ltd",
        "swift_code": "REVOGB21",
        "currency": "GBP",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "09804009",
        "use_for": ["GBP_INTERNATIONAL", "GBP_FASTER_PAYMENTS"],
        "priority": 3,
    },
    "WISE_GBP_NOSTRO": {
        "vault_id": "WISE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "WISE-SPV-5B-GBP-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Wise Payments Limited",
        "swift_code": "TRWIGB2L",
        "currency": "GBP",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "07209813",
        "use_for": ["GBP_INTERNATIONAL", "GBP_FASTER_PAYMENTS"],
        "priority": 3,
    },
    "JPM_GBP_NOSTRO": {
        "vault_id": "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "JPM-GBP-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - GBP Nostro",
        "account_type": "Nostro (GBP Correspondent)",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "currency": "GBP",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "OCC-Charter-8",
        "use_for": ["GBP_INTERNATIONAL", "GBP_CHAPS"],
        "priority": 2,
    },
    "SANT_GBP_NOSTRO": {
        "vault_id": "SANTANDER-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "SANT-GBP-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - GBP Nostro",
        "account_type": "Nostro (GBP Correspondent)",
        "bank_name": "Banco Santander S.A.",
        "swift_code": "BSCHESMM",
        "currency": "GBP",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "CIF-A39000013",
        "use_for": ["GBP_INTERNATIONAL"],
        "priority": 3,
    },
    # ── CHF ──────────────────────────────────────────────────────────────────
    "UBS_CHF_NOSTRO": {
        "vault_id": "UBS-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "UBS-SPV-20B-CHF-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "UBS AG",
        "swift_code": "UBSWCHZH",
        "currency": "CHF",
        "balance": 20_000_000_000.00,
        "credit_line": 60_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["CHF_INTERNATIONAL", "CHF_SIC", "CHF_SWIFT"],
        "priority": 1,
    },
    "ZKB_CHF_NOSTRO": {
        "vault_id": "ZKB-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "ZKB-SPV-10B-CHF-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Zuercher Kantonalbank",
        "swift_code": "ZKBKCHZZ",
        "currency": "CHF",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FINMA-Licensed",
        "use_for": ["CHF_INTERNATIONAL", "CHF_SIC"],
        "priority": 2,
    },
    "LGT_CHF_NOSTRO": {
        "vault_id": "LGT-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "LGT-SPV-5B-CHF-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "LGT Bank AG",
        "swift_code": "BLFLLI2X",
        "currency": "CHF",
        "balance": 5_000_000_000.00,
        "credit_line": 15_000_000_000.00,
        "status": "ACTIVE",
        "registration": "FL-0001.009.825-5",
        "use_for": ["CHF_INTERNATIONAL", "CHF_SIC"],
        "priority": 3,
    },
    # ── AUD ──────────────────────────────────────────────────────────────────
    "MACQ_AUD_NOSTRO": {
        "vault_id": "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "MACQ-SPV-10B-AUD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Macquarie Bank Limited",
        "swift_code": "MACQAU2S",
        "bsb": "182512",
        "currency": "AUD",
        "balance": 10_000_000_000.00,
        "credit_line": 30_000_000_000.00,
        "status": "ACTIVE",
        "registration": "ABN-46-008-583-542",
        "use_for": ["AUD_INTERNATIONAL", "AUD_SWIFT", "AUD_RITS"],
        "priority": 1,
    },
    # ── HKD ──────────────────────────────────────────────────────────────────
    "BOCHK_HKD_NOSTRO": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-SPV-200B-HKD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "HKD",
        "balance": 200_000_000_000.00,
        "credit_line": 600_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HKMA-Licensed",
        "use_for": ["HKD_INTERNATIONAL", "HKD_SWIFT", "HKD_RTGS"],
        "priority": 1,
    },
    # ── CNY (offshore) ───────────────────────────────────────────────────────
    "BOCHK_CNY_NOSTRO": {
        "vault_id": "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "BOCHK-CNY-NOSTRO-001",
        "account_holder": "Kore Collective Pty Ltd - CNY Offshore",
        "account_type": "Nostro (CNY Correspondent)",
        "bank_name": "Bank of China (Hong Kong) Limited",
        "swift_code": "BKCHHKHH",
        "currency": "CNY",
        "balance": 50_000_000_000.00,
        "credit_line": 150_000_000_000.00,
        "status": "ACTIVE",
        "registration": "HKMA-Licensed",
        "use_for": ["CNY_OFFSHORE", "CNY_SWIFT", "CNY_CIPS"],
        "priority": 1,
    },
    # ── PHP ──────────────────────────────────────────────────────────────────
    "METRO_PHP_NOSTRO": {
        "vault_id": "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "account_number": "METRO-PHP-50B-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "bank_name": "Metropolitan Bank & Trust Company",
        "swift_code": "MBTCPHMM",
        "currency": "PHP",
        "balance": 50_000_000_000.00,
        "credit_line": 100_000_000_000.00,
        "status": "ACTIVE",
        "registration": "SEC-Licensed",
        "use_for": ["PHP_INTERNATIONAL", "PHP_SWIFT", "PHP_PCHC"],
        "priority": 1,
    },
}

# ---------------------------------------------------------------------------
# SETTLEMENT ROUTING TABLE
# Maps (currency, corridor_type) → nostro/vostro key to use
# ---------------------------------------------------------------------------
SETTLEMENT_ROUTING = {
    # ── ZAR domestic (SA bank to SA bank) ──────────────────────────────────
    ("ZAR", "DOMESTIC"):       "ABSA_VOSTRO_MAIN",     # Absa: Big-4, RTGS + EFT
    ("ZAR", "RTGS"):           "STDBANK_VOSTRO_MAIN",  # Standard Bank: primary SARB RTGS
    ("ZAR", "EFT"):            "FNB_VOSTRO_MAIN",      # FNB: primary EFT/NAEDO
    ("ZAR", "SARB"):           "STDBANK_VOSTRO_MAIN",  # Standard Bank: SARB member
    ("ZAR", "ABSA"):           "ABSA_VOSTRO_MAIN",
    ("ZAR", "FNB"):            "FNB_VOSTRO_MAIN",
    ("ZAR", "NEDBANK"):        "NEDBANK_VOSTRO_MAIN",
    # ── ZAR cross-border (outbound international via SA nostro) ─────────────
    ("ZAR", "CROSSBORDER"):    "INVESTEC_ZAR_NOSTRO",  # Investec: primary SA cross-border
    ("ZAR", "SWIFT"):          "INVESTEC_ZAR_NOSTRO",
    ("ZAR", "SEPA"):           "INVESTEC_ZAR_NOSTRO",
    ("ZAR", "MT103"):          "INVESTEC_ZAR_NOSTRO",
    ("ZAR", "MT199"):          "INVESTEC_ZAR_NOSTRO",
    # ── USD international ────────────────────────────────────────────────────
    # Citibank is the sovereign primary for USD; never used for ZAR
    ("USD", "INTERNATIONAL"):  "CITIBANK_USD_NOSTRO",
    ("USD", "SWIFT"):          "CITIBANK_USD_NOSTRO",
    ("USD", "FEDWIRE"):        "CITIBANK_USD_NOSTRO",
    ("USD", "ACH"):            "BOA_USD_NOSTRO",       # BOA preferred for ACH
    ("USD", "MT103"):          "CITIBANK_USD_NOSTRO",
    ("USD", "CROSSBORDER"):    "CITIBANK_USD_NOSTRO",
    # USD corridor-specific primaries
    ("USD", "UK"):             "HSBC_USD_NOSTRO",
    ("USD", "GERMANY"):        "DEUTSCHE_USD_NOSTRO",
    ("USD", "SWITZERLAND"):    "UBS_USD_NOSTRO",
    ("USD", "APAC"):           "BOCHK_USD_NOSTRO",
    ("USD", "PHILIPPINES"):    "METRO_USD_NOSTRO",
    ("USD", "AUSTRALIA"):      "MACQ_USD_NOSTRO",
    # ── EUR international ────────────────────────────────────────────────────
    # Deutsche Bank: primary EUR TARGET2/SWIFT clearing (Frankfurt)
    ("EUR", "INTERNATIONAL"):  "DEUTSCHE_EUR_NOSTRO",
    ("EUR", "SWIFT"):          "DEUTSCHE_EUR_NOSTRO",
    ("EUR", "TARGET2"):        "DEUTSCHE_EUR_NOSTRO",
    ("EUR", "SEPA"):           "ABN_EUR_NOSTRO",       # ABN AMRO: primary SEPA
    ("EUR", "MT103"):          "DEUTSCHE_EUR_NOSTRO",
    ("EUR", "CROSSBORDER"):    "DEUTSCHE_EUR_NOSTRO",
    # EUR corridor-specific
    ("EUR", "SPAIN"):          "SANT_EUR_NOSTRO",
    ("EUR", "FRANCE"):         "SOCGEN_EUR_NOSTRO",
    ("EUR", "NETHERLANDS"):    "ABN_EUR_NOSTRO",
    ("EUR", "SWITZERLAND"):    "UBS_EUR_NOSTRO",
    # ── GBP international ────────────────────────────────────────────────────
    # HSBC UK: primary GBP CHAPS/Faster Payments
    ("GBP", "INTERNATIONAL"):  "HSBC_GBP_NOSTRO",
    ("GBP", "SWIFT"):          "HSBC_GBP_NOSTRO",
    ("GBP", "CHAPS"):          "HSBC_GBP_NOSTRO",
    ("GBP", "FASTER_PAYMENTS"): "HSBC_GBP_NOSTRO",
    ("GBP", "MT103"):          "HSBC_GBP_NOSTRO",
    ("GBP", "CROSSBORDER"):    "HSBC_GBP_NOSTRO",
    # ── CHF international ────────────────────────────────────────────────────
    # UBS: primary CHF SIC clearing
    ("CHF", "INTERNATIONAL"):  "UBS_CHF_NOSTRO",
    ("CHF", "SWIFT"):          "UBS_CHF_NOSTRO",
    ("CHF", "SIC"):            "UBS_CHF_NOSTRO",
    ("CHF", "MT103"):          "UBS_CHF_NOSTRO",
    ("CHF", "CROSSBORDER"):    "UBS_CHF_NOSTRO",
    # ── AUD international ────────────────────────────────────────────────────
    ("AUD", "INTERNATIONAL"):  "MACQ_AUD_NOSTRO",
    ("AUD", "SWIFT"):          "MACQ_AUD_NOSTRO",
    ("AUD", "RITS"):           "MACQ_AUD_NOSTRO",
    ("AUD", "MT103"):          "MACQ_AUD_NOSTRO",
    ("AUD", "CROSSBORDER"):    "MACQ_AUD_NOSTRO",
    # ── HKD international ────────────────────────────────────────────────────
    ("HKD", "INTERNATIONAL"):  "BOCHK_HKD_NOSTRO",
    ("HKD", "SWIFT"):          "BOCHK_HKD_NOSTRO",
    ("HKD", "RTGS"):           "BOCHK_HKD_NOSTRO",
    ("HKD", "MT103"):          "BOCHK_HKD_NOSTRO",
    ("HKD", "CROSSBORDER"):    "BOCHK_HKD_NOSTRO",
    # ── CNY offshore ─────────────────────────────────────────────────────────
    ("CNY", "INTERNATIONAL"):  "BOCHK_CNY_NOSTRO",
    ("CNY", "SWIFT"):          "BOCHK_CNY_NOSTRO",
    ("CNY", "CIPS"):           "BOCHK_CNY_NOSTRO",
    ("CNY", "OFFSHORE"):       "BOCHK_CNY_NOSTRO",
    ("CNY", "CROSSBORDER"):    "BOCHK_CNY_NOSTRO",
    # ── PHP international ────────────────────────────────────────────────────
    ("PHP", "INTERNATIONAL"):  "METRO_PHP_NOSTRO",
    ("PHP", "SWIFT"):          "METRO_PHP_NOSTRO",
    ("PHP", "PCHC"):           "METRO_PHP_NOSTRO",
    ("PHP", "MT103"):          "METRO_PHP_NOSTRO",
    ("PHP", "CROSSBORDER"):    "METRO_PHP_NOSTRO",
    # ── International vostro mirror routes ──────────────────────────────────
    ("USD", "VOSTRO"):         "CITIBANK_USD_VOSTRO",
    ("USD", "VOSTRO_MIRROR"):  "CITIBANK_USD_VOSTRO",
    ("EUR", "VOSTRO"):         "DEUTSCHE_EUR_VOSTRO",
    ("EUR", "VOSTRO_MIRROR"):  "DEUTSCHE_EUR_VOSTRO",
    ("GBP", "VOSTRO"):         "HSBC_GBP_VOSTRO",
    ("GBP", "VOSTRO_MIRROR"):  "HSBC_GBP_VOSTRO",
    ("CHF", "VOSTRO"):         "UBS_CHF_VOSTRO",
    ("CHF", "VOSTRO_MIRROR"):  "UBS_CHF_VOSTRO",
    ("AUD", "VOSTRO"):         "MACQ_AUD_VOSTRO",
    ("AUD", "VOSTRO_MIRROR"):  "MACQ_AUD_VOSTRO",
    ("HKD", "VOSTRO"):         "BOCHK_HKD_VOSTRO",
    ("HKD", "VOSTRO_MIRROR"):  "BOCHK_HKD_VOSTRO",
    ("CNY", "VOSTRO"):         "BOCHK_CNY_VOSTRO",
    ("CNY", "VOSTRO_MIRROR"):  "BOCHK_CNY_VOSTRO",
    ("PHP", "VOSTRO"):         "METRO_PHP_VOSTRO",
    ("PHP", "VOSTRO_MIRROR"):  "METRO_PHP_VOSTRO",
    # ── Correspondent hub routes ─────────────────────────────────────────────
    ("USD", "MT202"):          "CITI_CORR_USD",
    ("USD", "CORRESPONDENT"):  "CITI_CORR_USD",
    ("EUR", "MT202"):          "DEUTSCHE_CORR_EUR",
    ("EUR", "CORRESPONDENT"):  "DEUTSCHE_CORR_EUR",
    ("GBP", "MT202"):          "HSBC_CORR_GBP",
    ("GBP", "CORRESPONDENT"):  "HSBC_CORR_GBP",
    ("CHF", "MT202"):          "UBS_CORR_CHF",
    ("CHF", "CORRESPONDENT"):  "UBS_CORR_CHF",
    ("AUD", "MT202"):          "MACQ_CORR_AUD",
    ("AUD", "CORRESPONDENT"):  "MACQ_CORR_AUD",
    ("HKD", "MT202"):          "BOCHK_CORR_HKD",
    ("HKD", "CORRESPONDENT"):  "BOCHK_CORR_HKD",
    ("CNY", "MT202"):          "BOCHK_CORR_CNY",
    ("CNY", "CORRESPONDENT"):  "BOCHK_CORR_CNY",
    ("PHP", "MT202"):          "METRO_CORR_PHP",
    ("PHP", "CORRESPONDENT"):  "METRO_CORR_PHP",
    ("ZAR", "MT202"):          "INVESTEC_CORR_ZAR",
    ("ZAR", "CORRESPONDENT"):  "INVESTEC_CORR_ZAR",
    # ── Final settlement routes ──────────────────────────────────────────────
    ("USD", "FINAL_SETTLEMENT"):   "SETTLE_USD_FEDWIRE",
    ("USD", "FEDWIRE_SETTLE"):     "SETTLE_USD_FEDWIRE",
    ("USD", "ACH_SETTLE"):         "SETTLE_USD_ACH",
    ("EUR", "FINAL_SETTLEMENT"):   "SETTLE_EUR_TARGET2",
    ("EUR", "TARGET2_SETTLE"):     "SETTLE_EUR_TARGET2",
    ("EUR", "SEPA_SETTLE"):        "SETTLE_EUR_SEPA",
    ("GBP", "FINAL_SETTLEMENT"):   "SETTLE_GBP_CHAPS",
    ("GBP", "CHAPS_SETTLE"):       "SETTLE_GBP_CHAPS",
    ("GBP", "FPS_SETTLE"):         "SETTLE_GBP_FPS",
    ("CHF", "FINAL_SETTLEMENT"):   "SETTLE_CHF_SIC",
    ("CHF", "SIC_SETTLE"):         "SETTLE_CHF_SIC",
    ("AUD", "FINAL_SETTLEMENT"):   "SETTLE_AUD_RITS",
    ("AUD", "RITS_SETTLE"):        "SETTLE_AUD_RITS",
    ("HKD", "FINAL_SETTLEMENT"):   "SETTLE_HKD_RTGS",
    ("HKD", "RTGS_SETTLE"):        "SETTLE_HKD_RTGS",
    ("CNY", "FINAL_SETTLEMENT"):   "SETTLE_CNY_CIPS",
    ("CNY", "CIPS_SETTLE"):        "SETTLE_CNY_CIPS",
    ("PHP", "FINAL_SETTLEMENT"):   "SETTLE_PHP_PCHC",
    ("PHP", "PCHC_SETTLE"):        "SETTLE_PHP_PCHC",
    ("ZAR", "FINAL_SETTLEMENT"):   "SETTLE_ZAR_RTGS",
    ("ZAR", "RTGS_SETTLE"):        "SETTLE_ZAR_RTGS",
    ("ZAR", "EFT_SETTLE"):         "SETTLE_ZAR_EFT",
    # ── Operational routes ───────────────────────────────────────────────────
    ("USD", "OPERATIONS"):     "OPS_USD_PRIMARY",
    ("EUR", "OPERATIONS"):     "OPS_EUR_PRIMARY",
    ("GBP", "OPERATIONS"):     "OPS_GBP_PRIMARY",
    ("CHF", "OPERATIONS"):     "OPS_CHF_PRIMARY",
    ("AUD", "OPERATIONS"):     "OPS_AUD_PRIMARY",
    ("HKD", "OPERATIONS"):     "OPS_HKD_PRIMARY",
    ("PHP", "OPERATIONS"):     "OPS_PHP_PRIMARY",
    ("ZAR", "OPERATIONS"):     "OPS_ZAR_PRIMARY",
    # ── Treasury sub-account routes ──────────────────────────────────────────
    ("USD", "RESERVE"):        "CITI_USD_TREASURY_RESERVE",
    ("USD", "COLLATERAL"):     "CITI_USD_TREASURY_COLLATERAL",
    ("USD", "FX"):             "CITI_USD_TREASURY_FX",
    ("USD", "LIQUIDITY"):      "JPM_USD_TREASURY_LIQUIDITY",
    ("EUR", "RESERVE"):        "DEUTSCHE_EUR_TREASURY_RESERVE",
    ("EUR", "FX"):             "DEUTSCHE_EUR_TREASURY_FX",
    ("GBP", "RESERVE"):        "HSBC_GBP_TREASURY_RESERVE",
    ("GBP", "FX"):             "HSBC_GBP_TREASURY_FX",
    ("CHF", "RESERVE"):        "UBS_CHF_TREASURY_RESERVE",
    ("ZAR", "RESERVE"):        "STDBANK_ZAR_TREASURY_RESERVE",
    ("ZAR", "LIQUIDITY"):      "FNB_ZAR_TREASURY_LIQUIDITY",
    ("ZAR", "COLLATERAL"):     "ABSA_ZAR_TREASURY_COLLATERAL",
    # ── Suspense GL transit routes ───────────────────────────────────────────
    ("USD", "SUSPENSE"):        "SUSPENSE_USD",
    ("EUR", "SUSPENSE"):        "SUSPENSE_EUR",
    ("GBP", "SUSPENSE"):        "SUSPENSE_GBP",
    ("CHF", "SUSPENSE"):        "SUSPENSE_CHF",
    ("AUD", "SUSPENSE"):        "SUSPENSE_AUD",
    ("HKD", "SUSPENSE"):        "SUSPENSE_HKD",
    ("CNY", "SUSPENSE"):        "SUSPENSE_CNY",
    ("PHP", "SUSPENSE"):        "SUSPENSE_PHP",
    ("ZAR", "SUSPENSE"):        "SUSPENSE_ZAR",
    # ── Posting queue outbound routes ────────────────────────────────────────
    ("USD", "POSTING_QUEUE"):   "POSTQ_USD",
    ("EUR", "POSTING_QUEUE"):   "POSTQ_EUR",
    ("GBP", "POSTING_QUEUE"):   "POSTQ_GBP",
    ("CHF", "POSTING_QUEUE"):   "POSTQ_CHF",
    ("AUD", "POSTING_QUEUE"):   "POSTQ_AUD",
    ("HKD", "POSTING_QUEUE"):   "POSTQ_HKD",
    ("CNY", "POSTING_QUEUE"):   "POSTQ_CNY",
    ("PHP", "POSTING_QUEUE"):   "POSTQ_PHP",
    ("ZAR", "POSTING_QUEUE"):   "POSTQ_ZAR",
}

# ---------------------------------------------------------------------------
# FAILGATE: validate routing table at module load - no stubs, no fallbacks
# ---------------------------------------------------------------------------
def _validate_routing_table() -> None:
    """
    Hard fail at import time if any routing key points to an account that
    does not exist in any account table.  This is the failgate - the system
    must not start with an incomplete routing table.
    """
    _all = {
        **SA_NOSTRO_ACCOUNTS,
        **SA_VOSTRO_ACCOUNTS,
        **INTERNATIONAL_VOSTRO_ACCOUNTS,
        **INTERNATIONAL_NOSTRO_ACCOUNTS,
        **CORRESPONDENT_ACCOUNTS,
        **TREASURY_SUBACCOUNTS,
        **OPERATIONAL_ACCOUNTS,
        **SETTLEMENT_ACCOUNTS,
        **SUSPENSE_ACCOUNTS,
        **POSTING_QUEUE_ACCOUNTS,
    }
    errors = []
    for (ccy, corridor), key in SETTLEMENT_ROUTING.items():
        if key not in _all:
            errors.append(
                f"ROUTING FAILGATE: ({ccy}, {corridor}) -> '{key}' not found in any account table"
            )
    if errors:
        raise RuntimeError(
            "Settlement routing table is INCOMPLETE - system startup blocked:\n"
            + "\n".join(errors)
        )

_validate_routing_table()


def get_settlement_source(currency: str, corridor: str) -> dict:
    """
    Returns the correct nostro/vostro account dict for the given currency and corridor.

    Usage:
        source = get_settlement_source("ZAR", "CROSSBORDER")
        vault_id = source["vault_id"]
        account_number = source["account_number"]
        swift = source["swift_code"]
    """
    key = (currency.upper(), corridor.upper())
    routing_key = SETTLEMENT_ROUTING.get(key)
    if not routing_key:
        raise ValueError(
            f"No settlement routing defined for currency={currency}, corridor={corridor}. "
            f"Available: {list(SETTLEMENT_ROUTING.keys())}"
        )

    # Search all account tables in priority order
    account = (
        SA_NOSTRO_ACCOUNTS.get(routing_key)
        or SA_VOSTRO_ACCOUNTS.get(routing_key)
        or INTERNATIONAL_VOSTRO_ACCOUNTS.get(routing_key)
        or INTERNATIONAL_NOSTRO_ACCOUNTS.get(routing_key)
        or CORRESPONDENT_ACCOUNTS.get(routing_key)
        or TREASURY_SUBACCOUNTS.get(routing_key)
        or OPERATIONAL_ACCOUNTS.get(routing_key)
        or SETTLEMENT_ACCOUNTS.get(routing_key)
        or SUSPENSE_ACCOUNTS.get(routing_key)
        or POSTING_QUEUE_ACCOUNTS.get(routing_key)
    )
    if not account:
        raise ValueError(f"Routing key {routing_key} not found in any account table.")

    return account


def get_vault_id(currency: str, corridor: str) -> str:
    return get_settlement_source(currency, corridor)["vault_id"]


def get_account_number(currency: str, corridor: str) -> str:
    return get_settlement_source(currency, corridor)["account_number"]


def get_swift_code(currency: str, corridor: str) -> str:
    return get_settlement_source(currency, corridor)["swift_code"]


def get_bank_name(currency: str, corridor: str) -> str:
    return get_settlement_source(currency, corridor)["bank_name"]


# ---------------------------------------------------------------------------
# FULL ACCOUNT REGISTER  (for reporting / certificate generation)
# ---------------------------------------------------------------------------

ALL_SA_ACCOUNTS = {
    "nostro": SA_NOSTRO_ACCOUNTS,
    "vostro": SA_VOSTRO_ACCOUNTS,
}

ALL_INTERNATIONAL_NOSTRO = INTERNATIONAL_NOSTRO_ACCOUNTS
ALL_INTERNATIONAL_VOSTRO = INTERNATIONAL_VOSTRO_ACCOUNTS
ALL_CORRESPONDENT_ACCOUNTS = CORRESPONDENT_ACCOUNTS
ALL_TREASURY_SUBACCOUNTS = TREASURY_SUBACCOUNTS
ALL_OPERATIONAL_ACCOUNTS = OPERATIONAL_ACCOUNTS
ALL_SETTLEMENT_ACCOUNTS = SETTLEMENT_ACCOUNTS
ALL_SUSPENSE_ACCOUNTS = SUSPENSE_ACCOUNTS
ALL_POSTING_QUEUE_ACCOUNTS = POSTING_QUEUE_ACCOUNTS
ALL_RAIL_TOGGLES = RAIL_TOGGLES

# Flat register of every account across all tables
ALL_ACCOUNTS_GLOBAL = {
    **SA_NOSTRO_ACCOUNTS,
    **SA_VOSTRO_ACCOUNTS,
    **INTERNATIONAL_VOSTRO_ACCOUNTS,
    **INTERNATIONAL_NOSTRO_ACCOUNTS,
    **CORRESPONDENT_ACCOUNTS,
    **TREASURY_SUBACCOUNTS,
    **OPERATIONAL_ACCOUNTS,
    **SETTLEMENT_ACCOUNTS,
    **SUSPENSE_ACCOUNTS,
    **POSTING_QUEUE_ACCOUNTS,
}


def print_account_register():
    """Print full SA nostro/vostro register with balances and identifiers."""
    print("=" * 90)
    print("  KORENET | SA NOSTRO & VOSTRO ACCOUNT REGISTER  |  As at 2026-05-05")
    print("=" * 90)

    print("\n── SA NOSTRO ACCOUNTS (ZAR held at SA bank, used for cross-border outbound) ──\n")
    for key, acc in SA_NOSTRO_ACCOUNTS.items():
        print(f"  {key}")
        print(f"    Bank:           {acc['bank_name']}")
        print(f"    SWIFT:          {acc['swift_code']}")
        print(f"    Reg No:         {acc['registration']}")
        print(f"    Account No:     {acc['account_number']}")
        print(f"    Account Holder: {acc['account_holder']}")
        print(f"    Vault ID:       {acc['vault_id']}")
        print(f"    Currency:       {acc['currency']}")
        print(f"    Balance:        {acc['currency']} {acc['balance']:,.2f}")
        print(f"    Credit Line:    {acc['currency']} {acc['credit_line']:,.2f}")
        print(f"    Status:         {acc['status']}")
        print(f"    SARB Licensed:  {acc['sarb_licensed']}")
        print(f"    Correspondent:  {acc.get('citibank_correspondent', 'N/A')} (for USD conversions)")
        print(f"    Use For:        {', '.join(acc['use_for'])}")
        print()

    print("\n── SA VOSTRO ACCOUNTS (ZAR treasury/sovereign accounts at SA banks) ──\n")
    for key, acc in SA_VOSTRO_ACCOUNTS.items():
        print(f"  {key}")
        print(f"    Bank:           {acc['bank_name']}")
        print(f"    SWIFT:          {acc['swift_code']}")
        print(f"    Reg No:         {acc['registration']}")
        print(f"    Branch Code:    {acc['branch_code']}")
        print(f"    Account No:     {acc['account_number']}")
        print(f"    Account Holder: {acc['account_holder']}")
        print(f"    Vault ID:       {acc['vault_id']}")
        print(f"    Currency:       {acc['currency']}")
        print(f"    Balance:        {acc['currency']} {acc['balance']:,.2f}")
        print(f"    Credit Line:    {acc['currency']} {acc['credit_line']:,.2f}")
        print(f"    Status:         {acc['status']}")
        print(f"    SARB Licensed:  {acc['sarb_licensed']}")
        print(f"    Use For:        {', '.join(acc['use_for'])}")
        print()

    print("\n── INTERNATIONAL NOSTRO ACCOUNTS (foreign currency held abroad) ──\n")
    for key, acc in INTERNATIONAL_NOSTRO_ACCOUNTS.items():
        print(f"  {key}")
        print(f"    Bank:           {acc['bank_name']}")
        print(f"    SWIFT:          {acc['swift_code']}")
        print(f"    Account No:     {acc['account_number']}")
        print(f"    Account Holder: {acc['account_holder']}")
        print(f"    Vault ID:       {acc['vault_id']}")
        print(f"    Currency:       {acc['currency']}")
        print(f"    Balance:        {acc['currency']} {acc['balance']:,.2f}")
        print(f"    Credit Line:    {acc['currency']} {acc['credit_line']:,.2f}")
        print(f"    Status:         {acc['status']}")
        print(f"    Use For:        {', '.join(acc['use_for'])}")
        print()

    print("=" * 90)
    print("  ROUTING TABLE SUMMARY")
    print("=" * 90)
    for (ccy, corridor), key in SETTLEMENT_ROUTING.items():
        acc = (
            SA_NOSTRO_ACCOUNTS.get(key)
            or SA_VOSTRO_ACCOUNTS.get(key)
            or INTERNATIONAL_NOSTRO_ACCOUNTS.get(key)
        )
        if acc:
            print(f"  {ccy:4} / {corridor:15} → {acc['bank_name']:40} | {acc['account_number']}")
    print("=" * 90)


if __name__ == "__main__":
    print_account_register()
