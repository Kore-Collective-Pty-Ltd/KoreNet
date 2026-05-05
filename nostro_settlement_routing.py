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
        **INTERNATIONAL_NOSTRO_ACCOUNTS,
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

    # Check SA nostro first, then international
    account = (
        SA_NOSTRO_ACCOUNTS.get(routing_key)
        or SA_VOSTRO_ACCOUNTS.get(routing_key)
        or INTERNATIONAL_NOSTRO_ACCOUNTS.get(routing_key)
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
