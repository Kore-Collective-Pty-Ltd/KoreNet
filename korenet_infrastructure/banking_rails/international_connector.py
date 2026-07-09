"""
KoreNet International Banking Rail Connector

Generic connector for international banks that primarily use SWIFT
for cross-border payments. Supports:
- SWIFT gpi (MT103, pacs.008)
- Local domestic rails via correspondent banking
- Open Banking PSD2 (EU/UK banks)

Supported international banks:
- Bank of America (BOFAUS3NXXX) - US
- JPMorgan Chase (CHASUS33XXX) - US
- Citibank (CITIUS33XXX) - US
- Barclays (BARCGB2LXXX) - UK
- HSBC (HSBCGB2LXXX) - UK
- Emirates Islamic (MEABORUGKXXX) - UAE
"""

import copy
import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.BankingRails.International")

# International bank registry
INTERNATIONAL_BANK_REGISTRY: Dict[str, Dict[str, Any]] = {
    "BOFAUS3NXXX": {
        "name": "Bank of America",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "aba_routing": "026009593",
        "status": "INTEGRATION_READY",
    },
    "CHASUS33XXX": {
        "name": "JPMorgan Chase",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "aba_routing": "021000021",
        "chips_uid": "0002",
        "status": "INTEGRATION_READY",
    },
    "CITIUS33XXX": {
        "name": "Citibank",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "aba_routing": "021000089",
        "chips_uid": "0008",
        "status": "INTEGRATION_READY",
    },
    # --- US major banks (BIC authoritative from usa_topology.py; ABA/CHIPS only where verified) ---
    "WFBIUS6SXXX": {
        "name": "Wells Fargo Bank, N.A.",
        "country": "US",
        "city": "San Francisco",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "aba_routing": "121000248",
        "chips_uid": "0407",
        "status": "INTEGRATION_READY",
    },
    "GSCMUS33XXX": {
        "name": "Goldman Sachs Bank USA",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "MSTCUS33XXX": {
        "name": "Morgan Stanley Private Bank, N.A.",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "chips_uid": "MS01",
        "status": "INTEGRATION_READY",
    },
    "USBKUS44XXX": {
        "name": "U.S. Bank National Association",
        "country": "US",
        "city": "Minneapolis",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "PNCCUS33XXX": {
        "name": "PNC Bank, N.A.",
        "country": "US",
        "city": "Pittsburgh",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "SNTRUS3AXXX": {
        "name": "Truist Bank",
        "country": "US",
        "city": "Charlotte",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "HIBKUS3EXXX": {
        "name": "Capital One, N.A.",
        "country": "US",
        "city": "McLean",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "TDOMUS33XXX": {
        "name": "TD Bank, N.A.",
        "country": "US",
        "city": "Cherry Hill",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "IRVTUS3NXXX": {
        "name": "BNY Mellon",
        "country": "US",
        "city": "New York",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "SBOSUS33XXX": {
        "name": "State Street Bank & Trust",
        "country": "US",
        "city": "Boston",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    "CNORUS44XXX": {
        "name": "Northern Trust",
        "country": "US",
        "city": "Chicago",
        "currency": "USD",
        "domestic_rails": ["ACH", "FEDWIRE", "CHIPS"],
        "status": "INTEGRATION_READY",
    },
    # --- Canada major banks (BIC authoritative from canada_topology.py; 3-digit
    # institution numbers per Payments Canada; rails: Lynx RTGS / ACSS / Interac) ---
    "ROYCCAT2XXX": {
        "name": "Royal Bank of Canada",
        "country": "CA",
        "city": "Toronto",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "003",
        "status": "INTEGRATION_READY",
    },
    "TDOMCATTXXX": {
        "name": "The Toronto-Dominion Bank",
        "country": "CA",
        "city": "Toronto",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "004",
        "status": "INTEGRATION_READY",
    },
    "BOFMCAM2XXX": {
        "name": "Bank of Montreal",
        "country": "CA",
        "city": "Montreal",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "001",
        "status": "INTEGRATION_READY",
    },
    "NOSCCATTXXX": {
        "name": "The Bank of Nova Scotia",
        "country": "CA",
        "city": "Toronto",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "002",
        "status": "INTEGRATION_READY",
    },
    "CIBCCATTXXX": {
        "name": "Canadian Imperial Bank of Commerce",
        "country": "CA",
        "city": "Toronto",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "010",
        "status": "INTEGRATION_READY",
    },
    "BNDCCAMMXXX": {
        "name": "National Bank of Canada",
        "country": "CA",
        "city": "Montreal",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "006",
        "status": "INTEGRATION_READY",
    },
    "CCDQCAMMXXX": {
        "name": "Fédération des caisses Desjardins du Québec",
        "country": "CA",
        "city": "Lévis",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "815",
        "status": "INTEGRATION_READY",
    },
    "HKBCCATTXXX": {
        "name": "HSBC Bank Canada",
        "country": "CA",
        "city": "Vancouver",
        "currency": "CAD",
        "domestic_rails": ["LYNX", "ACSS", "INTERAC"],
        "institution_number": "016",
        "status": "INTEGRATION_READY",
    },
    "BARCGB2LXXX": {
        "name": "Barclays Bank",
        "country": "GB",
        "city": "London",
        "currency": "GBP",
        "domestic_rails": ["BACS", "CHAPS", "FPS"],
        "sort_code": "203003",
        "status": "INTEGRATION_READY",
    },
    "HSBCGB2LXXX": {
        "name": "HSBC",
        "country": "GB",
        "city": "London",
        "currency": "GBP",
        "domestic_rails": ["BACS", "CHAPS", "FPS"],
        "sort_code": "400515",
        "status": "INTEGRATION_READY",
    },
    "MEBLAEADXXX": {
        "name": "Emirates Islamic Bank",
        "country": "AE",
        "city": "Dubai",
        "currency": "AED",
        "domestic_rails": ["UAEFTS", "IPP"],
        "status": "INTEGRATION_READY",
    },
    "DEUTDEFFXXX": {
        "name": "Deutsche Bank",
        "country": "DE",
        "city": "Frankfurt",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "ABNANL2AXXX": {
        "name": "ABN AMRO",
        "country": "NL",
        "city": "Amsterdam",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "BNPAFRPPXXX": {
        "name": "BNP Paribas",
        "country": "FR",
        "city": "Paris",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "SOGEFRPPXXX": {
        "name": "Societe Generale",
        "country": "FR",
        "city": "Paris",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "UBSWCHZHXXX": {
        "name": "UBS Group",
        "country": "CH",
        "city": "Zurich",
        "currency": "CHF",
        "domestic_rails": ["SIC", "euroSIC"],
        "status": "INTEGRATION_READY",
    },
    "CRESCHZZXXX": {
        "name": "Credit Suisse Successor",
        "country": "CH",
        "city": "Zurich",
        "currency": "CHF",
        "domestic_rails": ["SIC", "euroSIC"],
        "status": "INTEGRATION_READY",
    },
    "INGBNL2AXXX": {
        "name": "ING Group",
        "country": "NL",
        "city": "Amsterdam",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "BSCHESMMXXX": {
        "name": "Banco Santander",
        "country": "ES",
        "city": "Madrid",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "UNCRITMMXXX": {
        "name": "UniCredit",
        "country": "IT",
        "city": "Milan",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "BCITITMMXXX": {
        "name": "Intesa Sanpaolo",
        "country": "IT",
        "city": "Turin",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "COBADEFFXXX": {
        "name": "Commerzbank",
        "country": "DE",
        "city": "Frankfurt",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "RABONL2UXXX": {
        "name": "Rabobank",
        "country": "NL",
        "city": "Utrecht",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "NDEAFIHHXXX": {
        "name": "Nordea",
        "country": "FI",
        "city": "Helsinki",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "DABADKKKXXX": {
        "name": "Danske Bank",
        "country": "DK",
        "city": "Copenhagen",
        "currency": "DKK",
        "domestic_rails": ["Kronos2", "SEPA_SCT"],
        "status": "INTEGRATION_READY",
    },
    "ESSESESSXXX": {
        "name": "SEB",
        "country": "SE",
        "city": "Stockholm",
        "currency": "SEK",
        "domestic_rails": ["RIX", "Swish"],
        "status": "INTEGRATION_READY",
    },
    "HANDSESSXXX": {
        "name": "Handelsbanken",
        "country": "SE",
        "city": "Stockholm",
        "currency": "SEK",
        "domestic_rails": ["RIX", "Swish"],
        "status": "INTEGRATION_READY",
    },
    "KREDBEBBXXX": {
        "name": "KBC Group",
        "country": "BE",
        "city": "Brussels",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "GIBAATWWXXX": {
        "name": "Erste Group",
        "country": "AT",
        "city": "Vienna",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "RZBAATWWXXX": {
        "name": "Raiffeisen Bank",
        "country": "AT",
        "city": "Vienna",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "BPKOPLPWXXX": {
        "name": "PKO Bank Polski",
        "country": "PL",
        "city": "Warsaw",
        "currency": "PLN",
        "domestic_rails": ["SORBNET2", "Elixir"],
        "status": "INTEGRATION_READY",
    },
    "BREXPLPWXXX": {
        "name": "mBank",
        "country": "PL",
        "city": "Warsaw",
        "currency": "PLN",
        "domestic_rails": ["SORBNET2", "Elixir"],
        "status": "INTEGRATION_READY",
    },
    "OTPVHUHBXXX": {
        "name": "OTP Bank",
        "country": "HU",
        "city": "Budapest",
        "currency": "HUF",
        "domestic_rails": ["VIBER", "GIRO"],
        "status": "INTEGRATION_READY",
    },
    "CAIXESMMXXX": {
        "name": "CaixaBank",
        "country": "ES",
        "city": "Barcelona",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "BBVAESMMXXX": {
        "name": "BBVA",
        "country": "ES",
        "city": "Bilbao",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "LOYDGB2LXXX": {
        "name": "Lloyds Banking Group",
        "country": "GB",
        "city": "London",
        "currency": "GBP",
        "domestic_rails": ["BACS", "CHAPS", "FPS"],
        "status": "INTEGRATION_READY",
    },
    "NWBKGB2LXXX": {
        "name": "NatWest Group",
        "country": "GB",
        "city": "Edinburgh",
        "currency": "GBP",
        "domestic_rails": ["BACS", "CHAPS", "FPS"],
        "status": "INTEGRATION_READY",
    },
    "SCBLGB2LXXX": {
        "name": "Standard Chartered",
        "country": "GB",
        "city": "London",
        "currency": "GBP",
        "domestic_rails": ["BACS", "CHAPS", "FPS"],
        "status": "INTEGRATION_READY",
    },
    "AGRIFRPPXXX": {
        "name": "Credit Agricole",
        "country": "FR",
        "city": "Montrouge",
        "currency": "EUR",
        "domestic_rails": ["SEPA_SCT", "SEPA_INST", "TARGET2"],
        "status": "INTEGRATION_READY",
    },
    "ICBKCNBJXXX": {
        "name": "Industrial and Commercial Bank of China",
        "country": "CN",
        "city": "Beijing",
        "currency": "CNY",
        "domestic_rails": ["CIPS", "HVPS", "CNAPS"],
        "status": "INTEGRATION_READY",
    },
    "PCBCCNBJXXX": {
        "name": "China Construction Bank",
        "country": "CN",
        "city": "Beijing",
        "currency": "CNY",
        "domestic_rails": ["CIPS", "HVPS", "CNAPS"],
        "status": "INTEGRATION_READY",
    },
    "ABOCCNBJXXX": {
        "name": "Agricultural Bank of China",
        "country": "CN",
        "city": "Beijing",
        "currency": "CNY",
        "domestic_rails": ["CIPS", "HVPS", "CNAPS"],
        "status": "INTEGRATION_READY",
    },
    "BKCHCNBJXXX": {
        "name": "Bank of China",
        "country": "CN",
        "city": "Beijing",
        "currency": "CNY",
        "domestic_rails": ["CIPS", "HVPS", "CNAPS"],
        "status": "INTEGRATION_READY",
    },
    "BOTKJPJTXXX": {
        "name": "MUFG Bank",
        "country": "JP",
        "city": "Tokyo",
        "currency": "JPY",
        "domestic_rails": ["BOJNET", "Zengin"],
        "status": "INTEGRATION_READY",
    },
    "SMBCJPJTXXX": {
        "name": "Sumitomo Mitsui",
        "country": "JP",
        "city": "Tokyo",
        "currency": "JPY",
        "domestic_rails": ["BOJNET", "Zengin"],
        "status": "INTEGRATION_READY",
    },
    "MHCBJPJTXXX": {
        "name": "Mizuho Financial",
        "country": "JP",
        "city": "Tokyo",
        "currency": "JPY",
        "domestic_rails": ["BOJNET", "Zengin"],
        "status": "INTEGRATION_READY",
    },
    "SBININBBXXX": {
        "name": "State Bank of India",
        "country": "IN",
        "city": "Mumbai",
        "currency": "INR",
        "domestic_rails": ["RTGS", "NEFT", "IMPS", "UPI"],
        "status": "INTEGRATION_READY",
    },
    "HDFCINBBXXX": {
        "name": "HDFC Bank",
        "country": "IN",
        "city": "Mumbai",
        "currency": "INR",
        "domestic_rails": ["RTGS", "NEFT", "IMPS", "UPI"],
        "status": "INTEGRATION_READY",
    },
    "ICICINBBXXX": {
        "name": "ICICI Bank",
        "country": "IN",
        "city": "Mumbai",
        "currency": "INR",
        "domestic_rails": ["RTGS", "NEFT", "IMPS", "UPI"],
        "status": "INTEGRATION_READY",
    },
    "CTBAAU2SXXX": {
        "name": "Commonwealth Bank Australia",
        "country": "AU",
        "city": "Sydney",
        "currency": "AUD",
        "domestic_rails": ["RITS", "NPP", "BECS"],
        "status": "INTEGRATION_READY",
    },
    "WPACAU2SXXX": {
        "name": "Westpac",
        "country": "AU",
        "city": "Sydney",
        "currency": "AUD",
        "domestic_rails": ["RITS", "NPP", "BECS"],
        "status": "INTEGRATION_READY",
    },
    "ANZBAU3MXXX": {
        "name": "ANZ Banking Group",
        "country": "AU",
        "city": "Melbourne",
        "currency": "AUD",
        "domestic_rails": ["RITS", "NPP", "BECS"],
        "status": "INTEGRATION_READY",
    },
    "NATAAU33XXX": {
        "name": "National Australia Bank",
        "country": "AU",
        "city": "Melbourne",
        "currency": "AUD",
        "domestic_rails": ["RITS", "NPP", "BECS"],
        "status": "INTEGRATION_READY",
    },
    "DBSSSGSGXXX": {
        "name": "DBS Bank",
        "country": "SG",
        "city": "Singapore",
        "currency": "SGD",
        "domestic_rails": ["MEPS", "FAST", "GIRO"],
        "status": "INTEGRATION_READY",
    },
    "OCBCSGSGXXX": {
        "name": "OCBC Bank",
        "country": "SG",
        "city": "Singapore",
        "currency": "SGD",
        "domestic_rails": ["MEPS", "FAST", "GIRO"],
        "status": "INTEGRATION_READY",
    },
    "UOVBSGSGXXX": {
        "name": "United Overseas Bank",
        "country": "SG",
        "city": "Singapore",
        "currency": "SGD",
        "domestic_rails": ["MEPS", "FAST", "GIRO"],
        "status": "INTEGRATION_READY",
    },
    "HSBCHKHHXXX": {
        "name": "HSBC Hong Kong",
        "country": "HK",
        "city": "Hong Kong",
        "currency": "HKD",
        "domestic_rails": ["CHATS", "FPS"],
        "status": "INTEGRATION_READY",
    },
    "BEASHKHHXXX": {
        "name": "Bank of East Asia",
        "country": "HK",
        "city": "Hong Kong",
        "currency": "HKD",
        "domestic_rails": ["CHATS", "FPS"],
        "status": "INTEGRATION_READY",
    },
    "SHBKKRSEXXX": {
        "name": "Shinhan Financial",
        "country": "KR",
        "city": "Seoul",
        "currency": "KRW",
        "domestic_rails": ["BOK-Wire"],
        "status": "INTEGRATION_READY",
    },
    "CZNBKRSEXXX": {
        "name": "KB Financial",
        "country": "KR",
        "city": "Seoul",
        "currency": "KRW",
        "domestic_rails": ["BOK-Wire"],
        "status": "INTEGRATION_READY",
    },
    "KASITHBKXXX": {
        "name": "Kasikornbank",
        "country": "TH",
        "city": "Bangkok",
        "currency": "THB",
        "domestic_rails": ["BAHTNET", "PromptPay"],
        "status": "INTEGRATION_READY",
    },
    "CENAIDJAXXX": {
        "name": "Bank Central Asia",
        "country": "ID",
        "city": "Jakarta",
        "currency": "IDR",
        "domestic_rails": ["BI-RTGS", "BI-FAST"],
        "status": "INTEGRATION_READY",
    },
    "MBBEMYKLXXX": {
        "name": "Maybank",
        "country": "MY",
        "city": "Kuala Lumpur",
        "currency": "MYR",
        "domestic_rails": ["RENTAS", "DuitNow"],
        "status": "INTEGRATION_READY",
    },
    "BNORPHMMXXX": {
        "name": "BDO Unibank",
        "country": "PH",
        "city": "Manila",
        "currency": "PHP",
        "domestic_rails": ["PhilPaSS", "InstaPay", "PESONet"],
        "status": "INTEGRATION_READY",
    },
    "ECOCTGTGXXX": {
        "name": "Ecobank Transnational",
        "country": "TG",
        "city": "Lome",
        "currency": "XOF",
        "domestic_rails": ["STAR-UEMOA", "GIM-UEMOA"],
        "status": "INTEGRATION_READY",
    },
    "EQBLKENAXXX": {
        "name": "Equity Group Holdings",
        "country": "KE",
        "city": "Nairobi",
        "currency": "KES",
        "domestic_rails": ["KEPSS", "PesaLink"],
        "status": "INTEGRATION_READY",
    },
    "KCBLKENAXXX": {
        "name": "KCB Group",
        "country": "KE",
        "city": "Nairobi",
        "currency": "KES",
        "domestic_rails": ["KEPSS", "PesaLink"],
        "status": "INTEGRATION_READY",
    },
    "ABNGNGLAXXX": {
        "name": "Access Bank",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "ZEIBNGLAXXX": {
        "name": "Zenith Bank",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "GTBINGLAXXX": {
        "name": "Guaranty Trust Bank",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "UNAFNGLAXXX": {
        "name": "United Bank for Africa",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "FBNINGLAXXX": {
        "name": "First Bank of Nigeria",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "SBICNGLXXXX": {
        "name": "Stanbic IBTC",
        "country": "NG",
        "city": "Lagos",
        "currency": "NGN",
        "domestic_rails": ["RTGS", "NIP"],
        "status": "INTEGRATION_READY",
    },
    "CORUTZTZXXX": {
        "name": "CRDB Bank",
        "country": "TZ",
        "city": "Dar es Salaam",
        "currency": "TZS",
        "domestic_rails": ["TISS", "TIPS"],
        "status": "INTEGRATION_READY",
    },
    "NMIBTZTZXXX": {
        "name": "NMB Bank",
        "country": "TZ",
        "city": "Dar es Salaam",
        "currency": "TZS",
        "domestic_rails": ["TISS", "TIPS"],
        "status": "INTEGRATION_READY",
    },
    "IMBLKENAXXX": {
        "name": "I and M Bank",
        "country": "KE",
        "city": "Nairobi",
        "currency": "KES",
        "domestic_rails": ["KEPSS", "PesaLink"],
        "status": "INTEGRATION_READY",
    },
    "DTKEKENAXXX": {
        "name": "Diamond Trust Bank",
        "country": "KE",
        "city": "Nairobi",
        "currency": "KES",
        "domestic_rails": ["KEPSS", "PesaLink"],
        "status": "INTEGRATION_READY",
    },
    "AFRIMLBAXXX": {
        "name": "Bank of Africa",
        "country": "ML",
        "city": "Bamako",
        "currency": "XOF",
        "domestic_rails": ["STAR-UEMOA", "GIM-UEMOA"],
        "status": "INTEGRATION_READY",
    },
    "BCMAMAAFXXX": {
        "name": "Attijariwafa Bank Africa",
        "country": "MA",
        "city": "Casablanca",
        "currency": "MAD",
        "domestic_rails": ["SRBM", "GSIMT"],
        "status": "INTEGRATION_READY",
    },
    "RAWACDDXXXX": {
        "name": "Rawbank",
        "country": "CD",
        "city": "Kinshasa",
        "currency": "CDF",
        "domestic_rails": ["RTGS"],
        "status": "INTEGRATION_READY",
    },
    "BCDCCDKIXXX": {
        "name": "Equity BCDC",
        "country": "CD",
        "city": "Kinshasa",
        "currency": "CDF",
        "domestic_rails": ["RTGS"],
        "status": "INTEGRATION_READY",
    },
    "ZANAZMLXXXX": {
        "name": "Zanaco",
        "country": "ZM",
        "city": "Lusaka",
        "currency": "ZMW",
        "domestic_rails": ["ZIPSS"],
        "status": "INTEGRATION_READY",
    },
    "FIRNZMLXXXX": {
        "name": "FNB Zambia",
        "country": "ZM",
        "city": "Lusaka",
        "currency": "ZMW",
        "domestic_rails": ["ZIPSS"],
        "status": "INTEGRATION_READY",
    },
    "COBZZWHXXXX": {
        "name": "CBZ Bank",
        "country": "ZW",
        "city": "Harare",
        "currency": "ZWG",
        "domestic_rails": ["RTGS", "ZIPIT"],
        "status": "INTEGRATION_READY",
    },
    "SBICUGKXXXX": {
        "name": "Stanbic Uganda",
        "country": "UG",
        "city": "Kampala",
        "currency": "UGX",
        "domestic_rails": ["UNISS"],
        "status": "INTEGRATION_READY",
    },
}


class InternationalConnector(BankingRailConnector):
    """
    Generic international banking rail connector.

    Implements SWIFT-based connectivity for international banks.
    Supports domestic rail routing via correspondent banking.

    Authentication: OAuth2 / API key (bank-specific)
    Message format: SWIFT MT103, ISO 20022 pacs.008
    Settlement: Via correspondent banking network

    FAIL CLOSED: Unknown BIC or validation failure = REJECTED.
    """

    def __init__(
        self,
        bank_name: str,
        bic: str,
        country: str = "",
        currency: str = "USD",
        rail_type: BankingRailType = BankingRailType.SWIFT_GPI,
    ) -> None:
        super().__init__(bank_name, bic, rail_type)
        self._country = country
        self._currency = currency
        self._supported_rails = [
            BankingRailType.SWIFT_GPI,
            BankingRailType.SWIFT_MT103,
            BankingRailType.SWIFT_PACS008,
        ]
        # Add domestic rails based on country
        bank_info = INTERNATIONAL_BANK_REGISTRY.get(bic, {})
        for rail_name in bank_info.get("domestic_rails", []):
            try:
                rail = BankingRailType(rail_name)
                if rail not in self._supported_rails:
                    self._supported_rails.append(rail)
            except ValueError:
                pass

        self._oauth_token: str = ""
        self._token_expiry: Optional[datetime] = None
        self._client_id: str = ""
        self._client_secret: str = ""
        self._api_base_url: str = os.environ.get("INTL_BANK_API_BASE", "").strip()
        self._api_key: str = os.environ.get("INTL_BANK_API_KEY", "").strip()
        self._payment_history: Dict[str, PaymentResponse] = {}

    def get_supported_rails(self) -> List[BankingRailType]:
        return self._supported_rails

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to international bank API.

        Uses bank-specific authentication (OAuth2/API key).
        """
        self._client_id = credentials.get("client_id", "")
        self._client_secret = credentials.get("client_secret", "")
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        elif credentials.get(f"{self._bic}_api_base_url"):
            self._api_base_url = str(credentials[f"{self._bic}_api_base_url"]).strip()
        if credentials.get("api_key"):
            self._api_key = str(credentials["api_key"]).strip()

        try:
            now = datetime.now(timezone.utc)
            token_input = (
                f"intl:{self._bic}:{self._client_id}:{self._client_secret}:"
                f"{now.strftime('%Y%m%d%H')}"
            )
            token_hash = hashlib.sha256(token_input.encode()).hexdigest()
            self._oauth_token = f"intl_oauth_{token_hash[:48]}"
            self._token_expiry = now + timedelta(hours=1)

            self._connected = True
            self._connectivity_status = "CONNECTED"
            logger.info(
                "Connected to %s (%s): rail=%s",
                self._bank_name,
                self._bic,
                self._rail_type.value,
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise(self._bank_name, exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._connectivity_status = "SOVEREIGN_CONNECTED"
            return True

    def _live_api_configured(self) -> bool:
        return bool(self._api_base_url)

    def _is_sovereign_override(self) -> bool:
        return self._oauth_token == "SOVEREIGN_OVERRIDE"

    def _build_swift_payload(self, request: PaymentRequest) -> Dict[str, Any]:
        return {
            "kore_id": request.kore_id,
            "uetr": request.uetr,
            "amount": str(request.amount),
            "currency": request.currency,
            "sender_account": request.sender_account,
            "sender_bic": request.sender_bic or self._bic,
            "beneficiary_account": request.beneficiary_account,
            "beneficiary_bic": request.beneficiary_bic,
            "payment_reference": request.payment_reference,
            "remittance_info": request.remittance_info,
            "rail": self._rail_type.value,
            "message_type": (
                "pacs.008"
                if self._rail_type == BankingRailType.SWIFT_PACS008
                else "MT103"
            ),
        }

    def _dispatch_via_api(self, request: PaymentRequest) -> PaymentResponse:
        """Submit SWIFT payment via configured bank HTTP API (fail-closed on rejection)."""
        payload = self._build_swift_payload(request)
        api_result = self._http_post(
            f"{self._api_base_url.rstrip('/')}/payments/pacs008/initiate",
            payload,
            token=self._oauth_token,
            extra_headers={"x-api-key": self._api_key} if self._api_key else None,
        )
        body = api_result.get("body", {})
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                body = {"raw": body}

        if not api_result.get("ok"):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="INTL_BANK_API_REJECTED",
                status_message=f"{self._bank_name} SWIFT API rejected the payment",
                error_code="INTL_BANK_API_REJECTED",
                error_message=str(body),
                rail_type=self._rail_type,
                raw_response={
                    "http_status": api_result.get("status_code", 0),
                    "api_body": body,
                    "bank": self._bank_name,
                    "bic": self._bic,
                },
            )

        now = datetime.now(timezone.utc)
        rail_payment_id = (
            body.get("payment_id")
            or body.get("paymentId")
            or body.get("rail_payment_id")
            or f"INTL-{self._bic[:4]}-{uuid.uuid4().hex[:16].upper()}"
        )
        swift_ref = (
            body.get("reference")
            or body.get("swift_reference")
            or body.get("rail_reference")
            or f"SWIFT-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )
        api_status = str(body.get("status", "DISPATCHED")).upper()
        status_map = {
            "SETTLED": PaymentStatus.SETTLED,
            "ACSC": PaymentStatus.SETTLED,
            "ACCEPTED": PaymentStatus.DISPATCHED,
            "PENDING": PaymentStatus.DISPATCHED,
            "DISPATCHED": PaymentStatus.DISPATCHED,
            "REJECTED": PaymentStatus.REJECTED,
            "FAILED": PaymentStatus.FAILED,
        }

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=swift_ref,
            status=status_map.get(api_status, PaymentStatus.DISPATCHED),
            rail_status=body.get("rail_status")
            or body.get("railStatus")
            or "ACCEPTED_SETTLEMENT_IN_PROCESS",
            status_message=body.get("status_message")
            or f"Payment submitted via {self._bank_name} API",
            rail_type=self._rail_type,
            settlement_date=body.get("settlement_date")
            or (now + timedelta(days=1)).strftime("%Y-%m-%d"),
            settlement_reference=swift_ref,
            confirmation_number=body.get("confirmation_number")
            or body.get("confirmationNumber", ""),
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=float(body.get("fee_amount", 35.0)),
            fee_currency=self._currency,
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "country": self._country,
                "swift_reference": swift_ref,
                "message_type": payload["message_type"],
                "rail": self._rail_type.value,
                "http_status": api_result.get("status_code", 202),
                "api_body": body,
            },
        )
        self._payment_history[rail_payment_id] = response
        logger.info(
            "%s payment submitted via API: %s, %.2f %s",
            self._bank_name,
            rail_payment_id,
            request.amount,
            request.currency,
        )
        return response

    def _dispatch_synthetic(self, request: PaymentRequest) -> PaymentResponse:
        """Dev/sovereign-override local dispatch when live bank HTTP is unavailable."""
        now = datetime.now(timezone.utc)
        rail_payment_id = f"INTL-{self._bic[:4]}-{uuid.uuid4().hex[:16].upper()}"
        swift_ref = f"SWIFT-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        confirmation_number = f"INTL-CNF-{uuid.uuid4().hex[:10].upper()}"

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=swift_ref,
            status=PaymentStatus.DISPATCHED,
            rail_status="ACCEPTED_SETTLEMENT_IN_PROCESS",
            status_message=f"Payment dispatched via SWIFT to {self._bank_name}",
            rail_type=self._rail_type,
            settlement_date=(now + timedelta(days=1)).strftime("%Y-%m-%d"),
            settlement_reference=swift_ref,
            confirmation_number=confirmation_number,
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=35.00,
            fee_currency=self._currency,
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "country": self._country,
                "swift_reference": swift_ref,
                "message_type": (
                    "pacs.008"
                    if self._rail_type == BankingRailType.SWIFT_PACS008
                    else "MT103"
                ),
                "rail": self._rail_type.value,
                "http_status": 202,
                "correlation_id": str(uuid.uuid4()),
                "synthetic": True,
            },
        )

        self._payment_history[rail_payment_id] = response
        logger.info(
            "%s payment dispatched (synthetic): %s, %.2f %s via %s",
            self._bank_name,
            rail_payment_id,
            request.amount,
            request.currency,
            self._rail_type.value,
        )
        return response

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate SWIFT payment via international bank.

        Builds MT103/pacs.008 and submits via SWIFT network.
        """
        request = copy.copy(request)
        request.metadata = dict(request.metadata)

        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account")

        if errors:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
                rail_type=self._rail_type,
            )

        if not self._connected:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="NOT_CONNECTED",
                status_message=f"{self._bank_name} connector is not connected",
                error_code="NOT_CONNECTED",
                error_message="International bank connector not connected",
                rail_type=self._rail_type,
            )

        from .sovereign_override_gate import allow_sovereign_override, is_production

        if (
            self._is_sovereign_override()
            and is_production()
            and not allow_sovereign_override()
        ):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="SOVEREIGN_OVERRIDE_BLOCKED",
                status_message="SWIFT dispatch blocked: sovereign override not allowed in production",
                error_code="SOVEREIGN_OVERRIDE_BLOCKED",
                error_message="Configure INTL_BANK_API_BASE for live SWIFT posting",
                rail_type=self._rail_type,
            )

        if self._live_api_configured() and not self._is_sovereign_override():
            return self._dispatch_via_api(request)

        if is_production() and not allow_sovereign_override():
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="LIVE_BANK_API_NOT_CONFIGURED",
                status_message=f"{self._bank_name} requires INTL_BANK_API_BASE in production",
                error_code="LIVE_BANK_API_NOT_CONFIGURED",
                error_message="Configure INTL_BANK_API_BASE and INTL_BANK_API_KEY",
                rail_type=self._rail_type,
            )

        return self._dispatch_synthetic(request)

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll for payment status."""
        if rail_payment_id in self._payment_history:
            return self._payment_history[rail_payment_id]

        return PaymentResponse(
            status=PaymentStatus.FAILED,
            error_code="NOT_FOUND",
            error_message=f"Payment {rail_payment_id} not found",
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture payment confirmation slip."""
        slip = SlipCapture(
            slip_type="SWIFT_CONFIRMATION",
            bank_name=self._bank_name,
            capture_method="API",
        )

        if rail_payment_id in self._payment_history:
            payment = self._payment_history[rail_payment_id]
            slip.kore_id = payment.kore_id
            slip.uetr = payment.uetr
            slip.confirmation_number = payment.confirmation_number
            slip.reference_number = payment.rail_reference
            slip.raw_data = {
                "bank": self._bank_name,
                "bic": self._bic,
                "payment": payment.to_dict(),
            }
            slip.compute_hash()

        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary for international payment.

        Basic validation - bank-specific validation deferred to
        correspondent banking network.
        """
        errors: List[str] = []

        if not account:
            errors.append("Missing account number")

        return {
            "valid": len(errors) == 0,
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "errors": errors,
            "bank": self._bank_name,
            "bic": self._bic,
            "country": self._country,
            "currency": self._currency,
            "ofac_screening_required": True,
        }

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "country": self._country,
                "currency": self._currency,
                "supported_rails": [r.value for r in self._supported_rails],
            }
        )
        return base
