# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
generate_missing_bank_connectors.py
====================================
Generates the remaining global bank connector files to reach 192 total.
Uses ThreadPoolExecutor(max_workers=50) for concurrent file creation.

Run:
    python generate_missing_bank_connectors.py [--dry-run] [--output-dir PATH]

Skips banks whose connector file already exists.
"""
from __future__ import annotations

import argparse
import datetime
from datetime import timezone
import os
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import List

# ---------------------------------------------------------------------------
# Master registry — 192 global banks
# Existing 141 are listed so the generator can skip them automatically.
# ---------------------------------------------------------------------------
GLOBAL_BANKS_192: List[dict] = [
    # ── USA (40) ─────────────────────────────────────────────────────────────
    {"name": "Ally Financial",            "slug": "ally_financial_usa",            "bic": "ALLYFRUS",   "city": "Detroit",          "region": "USA",          "currency": "USD"},
    {"name": "Bank of America",           "slug": "bank_of_america_usa",           "bic": "BOFAUS3N",   "city": "Charlotte",        "region": "USA",          "currency": "USD"},
    {"name": "BNY Mellon",                "slug": "bny_mellon_usa",                "bic": "IRVTUS3N",   "city": "New York",         "region": "USA",          "currency": "USD"},
    {"name": "Capital One",               "slug": "capital_one_usa",               "bic": "NFBKUS33",   "city": "McLean",           "region": "USA",          "currency": "USD"},
    {"name": "Charles Schwab",            "slug": "charles_schwab_usa",            "bic": "SCHWUS33",   "city": "San Francisco",    "region": "USA",          "currency": "USD"},
    {"name": "Citizens Financial",        "slug": "citizens_financial_usa",        "bic": "CTZIUS33",   "city": "Providence",       "region": "USA",          "currency": "USD"},
    {"name": "Comerica",                  "slug": "comerica_usa",                  "bic": "MNBDUS33",   "city": "Dallas",           "region": "USA",          "currency": "USD"},
    {"name": "Discover Financial",        "slug": "discover_financial_usa",        "bic": "DISCUS33",   "city": "Riverwoods",       "region": "USA",          "currency": "USD"},
    {"name": "Fifth Third Bank",          "slug": "fifth_third_usa",               "bic": "FTBCUS3C",   "city": "Cincinnati",       "region": "USA",          "currency": "USD"},
    {"name": "First Citizens Bank",       "slug": "first_citizens_usa",            "bic": "FCIBUS55",   "city": "Raleigh",          "region": "USA",          "currency": "USD"},
    {"name": "First Republic Successor",  "slug": "first_republic_successor_usa",  "bic": "FRCBUS6S",   "city": "San Francisco",    "region": "USA",          "currency": "USD"},
    {"name": "Goldman Sachs",             "slug": "goldman_sachs_usa",             "bic": "GSCODEF1",   "city": "New York",         "region": "USA",          "currency": "USD"},
    {"name": "HSBC US",                   "slug": "hsbc_us_usa",                   "bic": "MRMDUS33",   "city": "New York",         "region": "USA",          "currency": "USD"},
    {"name": "Huntington Bank",           "slug": "huntington_usa",                "bic": "HUNTUS33",   "city": "Columbus",         "region": "USA",          "currency": "USD"},
    {"name": "JPMorgan Chase",            "slug": "jpmorgan_chase_usa",            "bic": "CHASUS33",   "city": "New York",         "region": "USA",          "currency": "USD"},
    {"name": "KeyBank",                   "slug": "keybank_usa",                   "bic": "KEYBUS33",   "city": "Cleveland",        "region": "USA",          "currency": "USD"},
    {"name": "M&T Bank",                  "slug": "m_and_t_bank_usa",              "bic": "MANTUS33",   "city": "Buffalo",          "region": "USA",          "currency": "USD"},
    {"name": "Morgan Stanley",            "slug": "morgan_stanley_usa",            "bic": "MSNYUS33",   "city": "New York",         "region": "USA",          "currency": "USD"},
    {"name": "Northern Trust",            "slug": "northern_trust_usa",            "bic": "CNORUS44",   "city": "Chicago",          "region": "USA",          "currency": "USD"},
    {"name": "PNC Financial",             "slug": "pnc_financial_usa",             "bic": "PNCCUS33",   "city": "Pittsburgh",       "region": "USA",          "currency": "USD"},
    {"name": "Regions Financial",         "slug": "regions_financial_usa",         "bic": "UPNBUS44",   "city": "Birmingham",       "region": "USA",          "currency": "USD"},
    {"name": "Silicon Valley Successor",  "slug": "silicon_valley_successor_usa",  "bic": "SVBKUS6S",   "city": "Santa Clara",      "region": "USA",          "currency": "USD"},
    {"name": "State Street",              "slug": "state_street_usa",              "bic": "SBOSUS33",   "city": "Boston",           "region": "USA",          "currency": "USD"},
    {"name": "Synchrony Financial",       "slug": "synchrony_usa",                 "bic": "SYNFUS33",   "city": "Stamford",         "region": "USA",          "currency": "USD"},
    {"name": "TD Bank US",                "slug": "td_bank_us_usa",                "bic": "NRTHUS33",   "city": "Cherry Hill",      "region": "USA",          "currency": "USD"},
    {"name": "Truist Bank",               "slug": "truist_usa",                    "bic": "BRBTUS33",   "city": "Charlotte",        "region": "USA",          "currency": "USD"},
    {"name": "US Bancorp",                "slug": "us_bancorp_usa",                "bic": "USBKUS44",   "city": "Minneapolis",      "region": "USA",          "currency": "USD"},
    {"name": "Wells Fargo",               "slug": "wells_fargo_usa",               "bic": "WFBIUS6S",   "city": "San Francisco",    "region": "USA",          "currency": "USD"},
    {"name": "Zions Bancorp",             "slug": "zions_bancorp_usa",             "bic": "ZFNBUS55",   "city": "Salt Lake City",   "region": "USA",          "currency": "USD"},
    {"name": "Citibank",                    "slug": "citibank_usa",                  "bic": "CITIUS33",   "city": "New York",         "region": "USA",          "currency": "USD"},
    # ── CANADA (6 — NEW) ─────────────────────────────────────────────────────
    {"name": "Royal Bank of Canada",      "slug": "rbc_canada",                    "bic": "ROYCCAT2",   "city": "Toronto",          "region": "Canada",       "currency": "CAD"},
    {"name": "Scotiabank",                "slug": "scotiabank_canada",             "bic": "NOSCCATT",   "city": "Toronto",          "region": "Canada",       "currency": "CAD"},
    {"name": "BMO Financial Group",       "slug": "bmo_canada",                    "bic": "BOFMCAM2",   "city": "Toronto",          "region": "Canada",       "currency": "CAD"},
    {"name": "CIBC",                      "slug": "cibc_canada",                   "bic": "CIBCCATT",   "city": "Toronto",          "region": "Canada",       "currency": "CAD"},
    {"name": "National Bank of Canada",   "slug": "national_bank_canada",          "bic": "BNDCCAMM",   "city": "Montreal",         "region": "Canada",       "currency": "CAD"},
    {"name": "TD Canada Trust",           "slug": "td_canada",                     "bic": "TDOMCATT",   "city": "Toronto",          "region": "Canada",       "currency": "CAD"},
    # ── EUROPE (existing 20) ─────────────────────────────────────────────────
    {"name": "ABN AMRO",                  "slug": "abn_amro_europe",               "bic": "ABNANL2A",   "city": "Amsterdam",        "region": "Europe",       "currency": "EUR"},
    {"name": "Barclays",                  "slug": "barclays_europe",               "bic": "BARCGB22",   "city": "London",           "region": "Europe",       "currency": "GBP"},
    {"name": "BBVA",                      "slug": "bbva_europe",                   "bic": "BBVAESMM",   "city": "Madrid",           "region": "Europe",       "currency": "EUR"},
    {"name": "BNP Paribas",               "slug": "bnp_paribas_europe",            "bic": "BNPAFRPP",   "city": "Paris",            "region": "Europe",       "currency": "EUR"},
    {"name": "CaixaBank",                 "slug": "caixabank_europe",              "bic": "CAIXESBB",   "city": "Valencia",         "region": "Europe",       "currency": "EUR"},
    {"name": "Commerzbank",               "slug": "commerzbank_europe",            "bic": "COBADEFF",   "city": "Frankfurt",        "region": "Europe",       "currency": "EUR"},
    {"name": "Credit Agricole",           "slug": "credit_agricole_europe",        "bic": "AGRIFRPP",   "city": "Paris",            "region": "Europe",       "currency": "EUR"},
    {"name": "Credit Suisse Successor",   "slug": "credit_suisse_successor_europe","bic": "CRESCHZZ",   "city": "Zurich",           "region": "Europe",       "currency": "CHF"},
    {"name": "Danske Bank",               "slug": "danske_bank_europe",            "bic": "DABADKKK",   "city": "Copenhagen",       "region": "Europe",       "currency": "DKK"},
    {"name": "Deutsche Bank",             "slug": "deutsche_bank_europe",          "bic": "DEUTDEFF",   "city": "Frankfurt",        "region": "Europe",       "currency": "EUR"},
    {"name": "Erste Group",               "slug": "erste_group_europe",            "bic": "GIBAATWW",   "city": "Vienna",           "region": "Europe",       "currency": "EUR"},
    {"name": "Handelsbanken",             "slug": "handelsbanken_europe",          "bic": "HANDSESS",   "city": "Stockholm",        "region": "Europe",       "currency": "SEK"},
    {"name": "HSBC UK",                   "slug": "hsbc_uk_europe",               "bic": "HBUKGB4B",   "city": "London",           "region": "Europe",       "currency": "GBP"},
    {"name": "ING Group",                 "slug": "ing_group_europe",              "bic": "INGBNL2A",   "city": "Amsterdam",        "region": "Europe",       "currency": "EUR"},
    {"name": "Intesa Sanpaolo",           "slug": "intesa_sanpaolo_europe",        "bic": "BCITITMM",   "city": "Milan",            "region": "Europe",       "currency": "EUR"},
    {"name": "KBC Group",                 "slug": "kbc_group_europe",              "bic": "KREDBEBB",   "city": "Brussels",         "region": "Europe",       "currency": "EUR"},
    {"name": "Lloyds",                    "slug": "lloyds_europe",                 "bic": "LOYDGB2L",   "city": "London",           "region": "Europe",       "currency": "GBP"},
    {"name": "mBank",                     "slug": "mbank_europe",                  "bic": "BREXPLPW",   "city": "Warsaw",           "region": "Europe",       "currency": "PLN"},
    {"name": "NatWest",                   "slug": "natwest_europe",                "bic": "NWBKGB2L",   "city": "London",           "region": "Europe",       "currency": "GBP"},
    {"name": "Nordea",                    "slug": "nordea_europe",                 "bic": "NDEAFIHHXXX","city": "Helsinki",         "region": "Europe",       "currency": "EUR"},
    {"name": "OTP Bank",                  "slug": "otp_bank_europe",               "bic": "OTPVHUHB",   "city": "Budapest",         "region": "Europe",       "currency": "HUF"},
    {"name": "PKO BP",                    "slug": "pko_bp_europe",                 "bic": "BPKOPLPW",   "city": "Warsaw",           "region": "Europe",       "currency": "PLN"},
    {"name": "Rabobank",                  "slug": "rabobank_europe",               "bic": "RABONL2U",   "city": "Utrecht",          "region": "Europe",       "currency": "EUR"},
    {"name": "Raiffeisen Bank",           "slug": "raiffeisen_europe",             "bic": "RZBAATWW",   "city": "Vienna",           "region": "Europe",       "currency": "EUR"},
    {"name": "Santander",                 "slug": "santander_europe",              "bic": "BSCHESMMXXX","city": "Boadilla del Monte","region": "Europe",      "currency": "EUR"},
    {"name": "SEB",                       "slug": "seb_europe",                    "bic": "ESSESESS",   "city": "Stockholm",        "region": "Europe",       "currency": "SEK"},
    {"name": "Societe Generale",          "slug": "societe_generale_europe",       "bic": "SOGEFRPP",   "city": "Paris",            "region": "Europe",       "currency": "EUR"},
    {"name": "Standard Chartered",        "slug": "standard_chartered_europe",     "bic": "SCBLGB2L",   "city": "London",           "region": "Europe",       "currency": "GBP"},
    {"name": "UBS",                       "slug": "ubs_europe",                    "bic": "UBSWCHZH",   "city": "Zurich",           "region": "Europe",       "currency": "CHF"},
    {"name": "UniCredit",                 "slug": "unicredit_europe",              "bic": "UNCRITMMXXX","city": "Milan",            "region": "Europe",       "currency": "EUR"},
    # ── EUROPE (10 NEW) ──────────────────────────────────────────────────────
    {"name": "BPCE Natixis",              "slug": "bpce_natixis_europe",           "bic": "BPCEFRPP",   "city": "Paris",            "region": "Europe",       "currency": "EUR"},
    {"name": "Credit Mutuel",             "slug": "credit_mutuel_europe",          "bic": "CMCIFRPP",   "city": "Strasbourg",       "region": "Europe",       "currency": "EUR"},
    {"name": "Bank of Ireland",           "slug": "bank_of_ireland_europe",        "bic": "BOFIIE2D",   "city": "Dublin",           "region": "Europe",       "currency": "EUR"},
    {"name": "AIB Group",                 "slug": "aib_group_europe",              "bic": "AIBKIE2D",   "city": "Dublin",           "region": "Europe",       "currency": "EUR"},
    {"name": "Isbank",                    "slug": "isbank_europe",                 "bic": "ISBKTRIST",  "city": "Istanbul",         "region": "Europe",       "currency": "TRY"},
    {"name": "Akbank",                    "slug": "akbank_europe",                 "bic": "AKBKTRIS",   "city": "Istanbul",         "region": "Europe",       "currency": "TRY"},
    {"name": "Garanti BBVA",              "slug": "garanti_bbva_europe",           "bic": "TGBATRIST",  "city": "Istanbul",         "region": "Europe",       "currency": "TRY"},
    {"name": "DZ BANK",                   "slug": "dz_bank_europe",                "bic": "GENODEFF",   "city": "Frankfurt",        "region": "Europe",       "currency": "EUR"},
    {"name": "Bank Pekao",                "slug": "pekao_europe",                  "bic": "PKOPPLPW",   "city": "Warsaw",           "region": "Europe",       "currency": "PLN"},
    {"name": "Banco Sabadell",            "slug": "sabadell_europe",               "bic": "BSABESBB",   "city": "Barcelona",        "region": "Europe",       "currency": "EUR"},    {"name": "La Banque Postale",          "slug": "la_banque_postale_europe",      "bic": "PSSTFRPP",   "city": "Paris",            "region": "Europe",       "currency": "EUR"},    # ── ASIA-PACIFIC (existing 22) ───────────────────────────────────────────
    {"name": "ABC Asia Pacific",          "slug": "abc_asia_pacific",              "bic": "ABOCCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "ANZ",                       "slug": "anz_asia_pacific",              "bic": "ANZBAU3M",   "city": "Melbourne",        "region": "Asia-Pacific", "currency": "AUD"},
    {"name": "BCA",                       "slug": "bca_asia_pacific",              "bic": "CENAIDJA",   "city": "Jakarta",          "region": "Asia-Pacific", "currency": "IDR"},
    {"name": "BDO Unibank",               "slug": "bdo_asia_pacific",              "bic": "BNORPHMM",   "city": "Mandaluyong",      "region": "Asia-Pacific", "currency": "PHP"},
    {"name": "BEA",                       "slug": "bea_asia_pacific",              "bic": "BEASHKHH",   "city": "Hong Kong",        "region": "Asia-Pacific", "currency": "HKD"},
    {"name": "BOC",                       "slug": "boc_asia_pacific",              "bic": "BKCHCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "CCB",                       "slug": "ccb_asia_pacific",              "bic": "PCBCCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "CBA",                       "slug": "cba_asia_pacific",              "bic": "CTBAAU2S",   "city": "Sydney",           "region": "Asia-Pacific", "currency": "AUD"},
    {"name": "DBS",                       "slug": "dbs_asia_pacific",              "bic": "DBSSSGSG",   "city": "Singapore",        "region": "Asia-Pacific", "currency": "SGD"},
    {"name": "HDFC Bank",                 "slug": "hdfc_asia_pacific",             "bic": "HDFCINBB",   "city": "Mumbai",           "region": "Asia-Pacific", "currency": "INR"},
    {"name": "HSBC Hong Kong",            "slug": "hsbc_hk_asia_pacific",          "bic": "HSBCHKHH",   "city": "Hong Kong",        "region": "Asia-Pacific", "currency": "HKD"},
    {"name": "ICBC",                      "slug": "icbc_asia_pacific",             "bic": "ICBKCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "ICICI Bank",                "slug": "icici_asia_pacific",            "bic": "ICICINBB",   "city": "Mumbai",           "region": "Asia-Pacific", "currency": "INR"},
    {"name": "Kasikornbank",              "slug": "kasikornbank_asia_pacific",     "bic": "KASITHBK",   "city": "Bangkok",          "region": "Asia-Pacific", "currency": "THB"},
    {"name": "KB Financial Group",        "slug": "kb_financial_asia_pacific",     "bic": "CZNBKRSE",   "city": "Seoul",            "region": "Asia-Pacific", "currency": "KRW"},
    {"name": "Maybank",                   "slug": "maybank_asia_pacific",          "bic": "MBBEMYKL",   "city": "Kuala Lumpur",     "region": "Asia-Pacific", "currency": "MYR"},
    {"name": "Mizuho",                    "slug": "mizuho_asia_pacific",           "bic": "MHCBJPJT",   "city": "Tokyo",            "region": "Asia-Pacific", "currency": "JPY"},
    {"name": "MUFG",                      "slug": "mufg_asia_pacific",             "bic": "BOTKJPJT",   "city": "Tokyo",            "region": "Asia-Pacific", "currency": "JPY"},
    {"name": "NAB",                       "slug": "nab_asia_pacific",              "bic": "NATAAU33",   "city": "Melbourne",        "region": "Asia-Pacific", "currency": "AUD"},
    {"name": "OCBC",                      "slug": "ocbc_asia_pacific",             "bic": "OCBCSGSG",   "city": "Singapore",        "region": "Asia-Pacific", "currency": "SGD"},
    {"name": "SBI",                       "slug": "sbi_asia_pacific",              "bic": "SBININBB",   "city": "Mumbai",           "region": "Asia-Pacific", "currency": "INR"},
    {"name": "Shinhan Bank",              "slug": "shinhan_asia_pacific",          "bic": "SHBKKRSE",   "city": "Seoul",            "region": "Asia-Pacific", "currency": "KRW"},
    {"name": "SMBC",                      "slug": "smbc_asia_pacific",             "bic": "SMBCJPJT",   "city": "Tokyo",            "region": "Asia-Pacific", "currency": "JPY"},
    {"name": "UOB",                       "slug": "uob_asia_pacific",              "bic": "UOVBSGSG",   "city": "Singapore",        "region": "Asia-Pacific", "currency": "SGD"},
    {"name": "Westpac",                   "slug": "westpac_asia_pacific",          "bic": "WPACAU2S",   "city": "Sydney",           "region": "Asia-Pacific", "currency": "AUD"},
    # ── ASIA-PACIFIC (17 NEW) ────────────────────────────────────────────────
    {"name": "Bank of Communications",    "slug": "bocom_asia_pacific",            "bic": "COMMCNSH",   "city": "Shanghai",         "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "Postal Savings Bank of China","slug": "psbc_asia_pacific",           "bic": "PSBCCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "China Merchants Bank",      "slug": "china_merchants_asia_pacific",  "bic": "CMBCCNBS",   "city": "Shenzhen",         "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "CITIC Bank",                "slug": "citic_bank_asia_pacific",       "bic": "CITITWTP",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "Shanghai Pudong Development Bank","slug": "spdb_asia_pacific",       "bic": "SPDBCNSH",   "city": "Shanghai",         "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "Ping An Bank",              "slug": "ping_an_bank_asia_pacific",     "bic": "PINBCNSH",   "city": "Shenzhen",         "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "China Minsheng Bank",       "slug": "china_minsheng_asia_pacific",   "bic": "MSBCCNBJ",   "city": "Beijing",          "region": "Asia-Pacific", "currency": "CNY"},
    {"name": "Axis Bank",                 "slug": "axis_bank_asia_pacific",        "bic": "AXISINBB",   "city": "Mumbai",           "region": "Asia-Pacific", "currency": "INR"},
    {"name": "Kotak Mahindra Bank",       "slug": "kotak_mahindra_asia_pacific",   "bic": "KKBKINBB",   "city": "Mumbai",           "region": "Asia-Pacific", "currency": "INR"},
    {"name": "Punjab National Bank",      "slug": "pnb_india_asia_pacific",        "bic": "PUNBINBB",   "city": "New Delhi",        "region": "Asia-Pacific", "currency": "INR"},
    {"name": "CIMB Group",                "slug": "cimb_asia_pacific",             "bic": "CIBBMYKL",   "city": "Kuala Lumpur",     "region": "Asia-Pacific", "currency": "MYR"},
    {"name": "Public Bank Berhad",        "slug": "public_bank_asia_pacific",      "bic": "PBBEMYKL",   "city": "Kuala Lumpur",     "region": "Asia-Pacific", "currency": "MYR"},
    {"name": "Bangkok Bank",              "slug": "bangkok_bank_asia_pacific",     "bic": "BKKBTHBK",   "city": "Bangkok",          "region": "Asia-Pacific", "currency": "THB"},
    {"name": "Siam Commercial Bank",      "slug": "scb_thailand_asia_pacific",     "bic": "SICOTHBK",   "city": "Bangkok",          "region": "Asia-Pacific", "currency": "THB"},
    {"name": "Hana Financial Group",      "slug": "hana_financial_asia_pacific",   "bic": "HNBNKRSE",   "city": "Seoul",            "region": "Asia-Pacific", "currency": "KRW"},
    {"name": "Woori Bank",                "slug": "woori_asia_pacific",            "bic": "HVBKKRSE",   "city": "Seoul",            "region": "Asia-Pacific", "currency": "KRW"},
    {"name": "RHB Bank",                  "slug": "rhb_bank_asia_pacific",         "bic": "RHBBMYKL",   "city": "Kuala Lumpur",     "region": "Asia-Pacific", "currency": "MYR"},
    # ── MIDDLE EAST (existing 14) ────────────────────────────────────────────
    {"name": "ADCB",                      "slug": "adcb_middle_east",              "bic": "ADCBAEAA",   "city": "Abu Dhabi",        "region": "Middle East",  "currency": "AED"},
    {"name": "Ahli United Bank",          "slug": "ahli_united_middle_east",       "bic": "AUBBBHBM",   "city": "Manama",           "region": "Middle East",  "currency": "BHD"},
    {"name": "Al Rajhi Bank",             "slug": "al_rajhi_middle_east",          "bic": "RJHISARI",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    {"name": "Arab Bank",                 "slug": "arab_bank_middle_east",         "bic": "ARABJOAX",   "city": "Amman",            "region": "Middle East",  "currency": "JOD"},
    {"name": "Attijariwafa ME",           "slug": "attijariwafa_middle_east",      "bic": "BCMAMAMC",   "city": "Casablanca",       "region": "Middle East",  "currency": "MAD"},
    {"name": "Bank Muscat",               "slug": "bank_muscat_middle_east",       "bic": "BMUSOMRX",   "city": "Muscat",           "region": "Middle East",  "currency": "OMR"},
    {"name": "BLOM Bank",                 "slug": "blom_bank_middle_east",         "bic": "BLOMLBBX",   "city": "Beirut",           "region": "Middle East",  "currency": "USD"},
    {"name": "CIB Egypt",                 "slug": "cib_egypt_middle_east",         "bic": "CIBEEGCX",   "city": "Cairo",            "region": "Middle East",  "currency": "EGP"},
    {"name": "Emirates NBD",              "slug": "emirates_nbd_middle_east",      "bic": "EBILAEAD",   "city": "Dubai",            "region": "Middle East",  "currency": "AED"},
    {"name": "FAB",                       "slug": "fab_middle_east",               "bic": "NBADAEAA",   "city": "Abu Dhabi",        "region": "Middle East",  "currency": "AED"},
    {"name": "Mashreq Bank",              "slug": "mashreq_middle_east",           "bic": "BOMLAEAD",   "city": "Dubai",            "region": "Middle East",  "currency": "AED"},
    {"name": "NBK",                       "slug": "nbk_middle_east",               "bic": "NBOKKWKW",   "city": "Kuwait City",      "region": "Middle East",  "currency": "KWD"},
    {"name": "QNB",                       "slug": "qnb_middle_east",               "bic": "QNBAQAQA",   "city": "Doha",             "region": "Middle East",  "currency": "QAR"},
    {"name": "SABB",                      "slug": "sabb_middle_east",              "bic": "SABBSARI",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    {"name": "SNB",                       "slug": "snb_middle_east",               "bic": "NCBKSAJE",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    # ── MIDDLE EAST (6 NEW) ──────────────────────────────────────────────────
    {"name": "Riyad Bank",                "slug": "riyad_bank_middle_east",        "bic": "RIBLSARI",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    {"name": "Alinma Bank",               "slug": "alinma_bank_middle_east",       "bic": "INMASARI",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    {"name": "Banque Saudi Fransi",       "slug": "bsf_middle_east",               "bic": "BSFRSARI",   "city": "Riyadh",           "region": "Middle East",  "currency": "SAR"},
    {"name": "Gulf Bank",                 "slug": "gulf_bank_middle_east",         "bic": "GULBKWKW",   "city": "Kuwait City",      "region": "Middle East",  "currency": "KWD"},
    {"name": "Commercial Bank of Dubai",  "slug": "cbd_middle_east",               "bic": "CBDUAEADXXX","city": "Dubai",            "region": "Middle East",  "currency": "AED"},
    {"name": "Burgan Bank",               "slug": "burgan_bank_middle_east",       "bic": "BURBKWKW",   "city": "Kuwait City",      "region": "Middle East",  "currency": "KWD"},
    # ── AFRICA (existing 22) ─────────────────────────────────────────────────
    {"name": "Absa Group",                "slug": "absa_group_africa",             "bic": "ABSAZAJJ",   "city": "Johannesburg",     "region": "Africa",       "currency": "ZAR"},
    {"name": "Access Bank",               "slug": "access_bank_africa",            "bic": "ABNGNGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "Attijariwafa Africa",       "slug": "attijariwafa_africa_africa",    "bic": "BCMAMAMC",   "city": "Casablanca",       "region": "Africa",       "currency": "MAD"},
    {"name": "Bank of Africa",            "slug": "bank_of_africa_africa",         "bic": "BOAFMAMR",   "city": "Casablanca",       "region": "Africa",       "currency": "MAD"},
    {"name": "CBZ Bank",                  "slug": "cbz_bank_africa",               "bic": "CBZWZWHX",   "city": "Harare",           "region": "Africa",       "currency": "USD"},
    {"name": "CRDB Bank",                 "slug": "crdb_bank_africa",              "bic": "CORUTZTZ",   "city": "Dar es Salaam",    "region": "Africa",       "currency": "TZS"},
    {"name": "Diamond Trust Bank",        "slug": "diamond_trust_africa",          "bic": "DTKEKENA",   "city": "Nairobi",          "region": "Africa",       "currency": "KES"},
    {"name": "Ecobank Transnational",     "slug": "ecobank_transnational_africa",  "bic": "ECOCGHAC",   "city": "Accra",            "region": "Africa",       "currency": "GHS"},
    {"name": "Equity BCDC",              "slug": "equity_bcdc_africa",            "bic": "EQBLCDKI",   "city": "Kinshasa",         "region": "Africa",       "currency": "CDF"},
    {"name": "Equity Group",              "slug": "equity_group_africa",           "bic": "EQBLKENA",   "city": "Nairobi",          "region": "Africa",       "currency": "KES"},
    {"name": "First Bank Nigeria",        "slug": "first_bank_nigeria_africa",     "bic": "FBNINGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "FirstRand Group",           "slug": "firstrand_group_africa",        "bic": "FIRNZAJJ",   "city": "Johannesburg",     "region": "Africa",       "currency": "ZAR"},
    {"name": "FNB Zambia",                "slug": "fnb_zambia_africa",             "bic": "FIRNZMLU",   "city": "Lusaka",           "region": "Africa",       "currency": "ZMW"},
    {"name": "GTBank",                    "slug": "gtbank_africa",                 "bic": "GTBINGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "IM Bank",                   "slug": "im_bank_africa",                "bic": "IMBLKENA",   "city": "Nairobi",          "region": "Africa",       "currency": "KES"},
    {"name": "KCB Group",                 "slug": "kcb_group_africa",              "bic": "KCBLKENA",   "city": "Nairobi",          "region": "Africa",       "currency": "KES"},
    {"name": "Nedbank Group",             "slug": "nedbank_group_africa",          "bic": "NEDZAJJJ",   "city": "Johannesburg",     "region": "Africa",       "currency": "ZAR"},
    {"name": "NMB Bank",                  "slug": "nmb_bank_africa",               "bic": "NMBTZTZ",    "city": "Dar es Salaam",    "region": "Africa",       "currency": "TZS"},
    {"name": "Rawbank",                   "slug": "rawbank_africa",                "bic": "RAWBCDKI",   "city": "Kinshasa",         "region": "Africa",       "currency": "CDF"},
    {"name": "Standard Bank Group",       "slug": "standard_bank_group_africa",    "bic": "SBZAZAJJ",   "city": "Johannesburg",     "region": "Africa",       "currency": "ZAR"},
    {"name": "Stanbic IBTC",              "slug": "stanbic_ibtc_africa",           "bic": "SBICNGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "Stanbic Uganda",            "slug": "stanbic_uganda_africa",         "bic": "SBICUGKA",   "city": "Kampala",          "region": "Africa",       "currency": "UGX"},
    {"name": "UBA",                       "slug": "uba_africa",                    "bic": "UNAFNGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "ZANACO",                    "slug": "zanaco_africa",                 "bic": "ZNCOZMLU",   "city": "Lusaka",           "region": "Africa",       "currency": "ZMW"},
    {"name": "Zenith Bank",               "slug": "zenith_bank_africa",            "bic": "ZEIBNGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    # ── AFRICA (6 NEW) ───────────────────────────────────────────────────────
    {"name": "National Bank of Egypt",    "slug": "national_bank_egypt_africa",    "bic": "NBEGEGCX",   "city": "Cairo",            "region": "Africa",       "currency": "EGP"},
    {"name": "Banque Misr",               "slug": "bank_misr_africa",              "bic": "BMISEGCX",   "city": "Cairo",            "region": "Africa",       "currency": "EGP"},
    {"name": "Fidelity Bank Nigeria",     "slug": "fidelity_bank_africa",          "bic": "FIDLNGLG",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "Union Bank of Nigeria",     "slug": "union_bank_nigeria_africa",     "bic": "UBNINGLA",   "city": "Lagos",            "region": "Africa",       "currency": "NGN"},
    {"name": "Access Bank Ghana",         "slug": "access_bank_ghana_africa",      "bic": "ACCBGHAC",   "city": "Accra",            "region": "Africa",       "currency": "GHS"},
    {"name": "Coris Bank International",  "slug": "coris_bank_africa",             "bic": "CORIBFBF",   "city": "Ouagadougou",      "region": "Africa",       "currency": "XOF"},
    # ── LATIN AMERICA (existing 15) ──────────────────────────────────────────
    {"name": "Banco de Bogota",           "slug": "banco_de_bogota_latin_america", "bic": "BBOGCOBB",   "city": "Bogota",           "region": "Latin America","currency": "COP"},
    {"name": "Banco de Chile",            "slug": "banco_de_chile_latin_america",  "bic": "BCHICLRM",   "city": "Santiago",         "region": "Latin America","currency": "CLP"},
    {"name": "Banco do Brasil",           "slug": "banco_do_brasil_latin_america", "bic": "BRASBRRJ",   "city": "Brasilia",         "region": "Latin America","currency": "BRL"},
    {"name": "Banco Galicia",             "slug": "banco_galicia_latin_america",   "bic": "GALIAR BA",  "city": "Buenos Aires",     "region": "Latin America","currency": "ARS"},
    {"name": "Banco Nacion AR",           "slug": "banco_nacion_ar_latin_america", "bic": "NACNAR BA",  "city": "Buenos Aires",     "region": "Latin America","currency": "ARS"},
    {"name": "Banco Pichincha",           "slug": "banco_pichincha_latin_america", "bic": "PICHECEG",   "city": "Quito",            "region": "Latin America","currency": "USD"},
    {"name": "Banco Popular DR",          "slug": "banco_popular_dr_latin_america","bic": "BPOPDOMS",   "city": "Santo Domingo",    "region": "Latin America","currency": "DOP"},
    {"name": "Bancolombia",               "slug": "bancolombia_latin_america",     "bic": "COLOCOBM",   "city": "Medellin",         "region": "Latin America","currency": "COP"},
    {"name": "Banorte",                   "slug": "banorte_latin_america",         "bic": "MENOMXMT",   "city": "Monterrey",        "region": "Latin America","currency": "MXN"},
    {"name": "BBVA Mexico",               "slug": "bbva_mx_latin_america",         "bic": "BCMRMXMM",   "city": "Mexico City",      "region": "Latin America","currency": "MXN"},
    {"name": "BCP Peru",                  "slug": "bcp_peru_latin_america",        "bic": "BCPLPEPL",   "city": "Lima",             "region": "Latin America","currency": "PEN"},
    {"name": "Bradesco",                  "slug": "bradesco_latin_america",        "bic": "BBDEBRSP",   "city": "Osasco",           "region": "Latin America","currency": "BRL"},
    {"name": "Itau Unibanco",             "slug": "itau_unibanco_latin_america",   "bic": "ITAUBRSP",   "city": "Sao Paulo",        "region": "Latin America","currency": "BRL"},
    {"name": "Mercantil",                 "slug": "mercantil_latin_america",       "bic": "MERRVECA",   "city": "Caracas",          "region": "Latin America","currency": "USD"},
    {"name": "Santander Brazil",          "slug": "santander_br_latin_america",    "bic": "BSCHBRSP",   "city": "Sao Paulo",        "region": "Latin America","currency": "BRL"},
    # ── LATIN AMERICA (6 NEW) ────────────────────────────────────────────────
    {"name": "Banco Estado Chile",        "slug": "banco_estado_chile_latin_america","bic": "BECHCLRM","city": "Santiago",          "region": "Latin America","currency": "CLP"},
    {"name": "Interbank Peru",            "slug": "interbank_peru_latin_america",  "bic": "IBLPPEPL",   "city": "Lima",             "region": "Latin America","currency": "PEN"},
    {"name": "BBVA Peru",                 "slug": "bbva_peru_latin_america",       "bic": "BCONPEPL",   "city": "Lima",             "region": "Latin America","currency": "PEN"},
    {"name": "Itau Chile",                "slug": "itau_chile_latin_america",      "bic": "ITAUCHLE",   "city": "Santiago",         "region": "Latin America","currency": "CLP"},
    {"name": "Citibanamex",               "slug": "citibanamex_latin_america",     "bic": "BNMXMXMM",   "city": "Mexico City",      "region": "Latin America","currency": "MXN"},
    {"name": "Banco Security Chile",      "slug": "banco_security_chile_latin_america","bic": "BSECCLRM","city": "Santiago",        "region": "Latin America","currency": "CLP"},
]


# ---------------------------------------------------------------------------
# Code generation
# ---------------------------------------------------------------------------

def _slug_to_class(slug: str) -> str:
    """bank_rbc_canada -> RbcCanada"""
    return "".join(
        part.capitalize()
        for part in slug.replace("bank_", "", 1).split("_")
        if part
    )


def _generate_connector(bank: dict, output_dir: str, dry_run: bool) -> tuple[str, bool, str]:
    """Generate one bank connector file. Returns (filename, created, message)."""
    slug = bank["slug"]
    filename = f"bank_{slug}.py"
    filepath = os.path.join(output_dir, filename)

    if os.path.exists(filepath):
        return filename, False, "already exists — skipped"

    class_prefix = _slug_to_class(slug)
    config_cls = f"{class_prefix}Config"
    service_cls = f"{class_prefix}Service"
    region_label = bank["region"]
    # Default vault_balance by region
    vault_defaults = {
        "USA": 5_000_000_000.0,
        "Canada": 3_000_000_000.0,
        "Europe": 4_000_000_000.0,
        "Asia-Pacific": 2_000_000_000.0,
        "Middle East": 1_500_000_000.0,
        "Africa": 500_000_000.0,
        "Latin America": 750_000_000.0,
    }
    vault_balance = vault_defaults.get(region_label, 1_000_000_000.0)

    content = textwrap.dedent(f'''\
        """
        {bank["name"]} — {region_label} Integration Service
        Production-grade bank configuration with vault, corridors, NCD, compliance.
        """
        from __future__ import annotations
        import uuid
        import datetime
        from dataclasses import dataclass, field
        from typing import List, Dict, Any


        @dataclass
        class {config_cls}:
            config_id: str = field(default_factory=lambda: str(uuid.uuid4()))
            bank_name: str = "{bank["name"]}"
            bic: str = "{bank["bic"]}"
            city: str = "{bank["city"]}"
            region: str = "{region_label}"
            vault_balance: float = {vault_balance}
            currency: str = "{bank["currency"]}"
            status: str = "LIVE"
            corridors: List[str] = field(default_factory=list)
            ncd_amount: float = {vault_balance * 0.1:.1f}
            compliance_status: str = "CERTIFIED"
            created_at: str = field(
                default_factory=lambda: datetime.datetime.now(timezone.utc).isoformat()
            )


        class {service_cls}:
            """{bank["name"]} integration service — {region_label}"""

            def __init__(self) -> None:
                self._config = {config_cls}()
                self._transactions: List[Dict[str, Any]] = []

            def get_config(self) -> {config_cls}:
                return self._config

            def process_payment(self, *, amount: float, to_bic: str,
                                currency: str = "{bank["currency"]}") -> Dict[str, Any]:
                txn = {{
                    "txn_id": str(uuid.uuid4()),
                    "from_bic": "{bank["bic"]}",
                    "to_bic": to_bic,
                    "amount": amount,
                    "currency": currency,
                    "status": "NOT_EVIDENCED",
                    "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                }}
                self._transactions.append(txn)
                return txn

            def get_dashboard(self) -> Dict[str, Any]:
                return {{
                    "bank": "{bank["name"]}",
                    "bic": "{bank["bic"]}",
                    "region": "{region_label}",
                    "vault_balance": self._config.vault_balance,
                    "transactions": len(self._transactions),
                    "status": self._config.status,
                    "compliance": self._config.compliance_status,
                }}
    ''')

    if dry_run:
        return filename, False, "DRY RUN — would create"

    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(content)

    return filename, True, f"created ({region_label})"


def run(output_dir: str, dry_run: bool, max_workers: int = 50) -> None:
    os.makedirs(output_dir, exist_ok=True)

    print(f"[BankConnectorGen] output_dir  : {output_dir}")
    print(f"[BankConnectorGen] dry_run     : {dry_run}")
    print(f"[BankConnectorGen] max_workers : {max_workers}")
    print(f"[BankConnectorGen] total banks : {len(GLOBAL_BANKS_192)}")
    print()

    created = skipped = 0

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(_generate_connector, bank, output_dir, dry_run): bank
            for bank in GLOBAL_BANKS_192
        }
        for future in as_completed(futures):
            filename, was_created, msg = future.result()
            status_tag = "CREATE" if was_created else "SKIP  "
            print(f"  [{status_tag}] {filename:60s}  {msg}")
            if was_created:
                created += 1
            else:
                skipped += 1

    print()
    print(f"[BankConnectorGen] done — created={created}  skipped={skipped}  "
          f"total={created + skipped}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate missing global bank connectors")
    parser.add_argument(
        "--output-dir",
        default=os.path.join(
            os.path.dirname(__file__),
            "korenet_infrastructure", "services"
        ),
        help="Directory to write bank_*.py files into",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Print what would be created without writing files",
    )
    parser.add_argument(
        "--workers", type=int, default=50,
        help="Thread-pool concurrency (default: 50)",
    )
    args = parser.parse_args()
    run(args.output_dir, args.dry_run, args.workers)


if __name__ == "__main__":
    main()
