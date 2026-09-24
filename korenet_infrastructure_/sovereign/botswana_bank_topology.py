"""Botswana Bank Topology - Licensed Botswana commercial banks including Bank of Botswana.

BICs verified against CardManagementPortal bic-database.json.
"""

from __future__ import annotations

from typing import Any, Dict, List

BW_BANKS: List[Dict[str, Any]] = [
    {
        "key": "BANK_BOTSWANA",
        "name": "Bank Of Botswana",
        "bic": "BBOTBWGA",
        "branch": "000001",
        "tier": "CENTRAL_BANK",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "ABSA_BANK_BOTSWANA",
        "name": "Absa Bank Botswana Limited",
        "bic": "BARCBWGX",
        "branch": "000020",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "ACCESS_BANK_BOTSWANA",
        "name": "Access Bank Botswana Limited",
        "bic": "FMBZBWGA",
        "branch": "000030",
        "tier": "TIER_1",
        "city": "House",
        "status": "LIVE",
    },
    {
        "key": "BANK_GABORONE_COMMERCIAL_NEW_CBD",
        "name": "Bank Gaborone Limited Commercial, New Cbd",
        "bic": "BGLIBWGX",
        "branch": "000040",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "BANK_BARODA_BOTSWANA",
        "name": "Bank Of Baroda (Botswana) Limited",
        "bic": "BARBBWGX",
        "branch": "000050",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "BBS_BANK",
        "name": "Bbs Bank Limited",
        "bic": "BBKNBWGX",
        "branch": "000060",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "FIRST_CAPITAL_BANK",
        "name": "First Capital Bank Limited",
        "bic": "FRCGBWGA",
        "branch": "000070",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "FIRST_NATIONAL_BANK_BOTSWANA",
        "name": "First National Bank Of Botswana Limited",
        "bic": "FIRNBWGX",
        "branch": "000080",
        "tier": "TIER_1",
        "city": "Place",
        "status": "LIVE",
    },
    {
        "key": "NATIONAL_DEVELOPMENT_BANK",
        "name": "National Development Bank",
        "bic": "DNABBWG1",
        "branch": "000090",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "STANBIC_BANK_BOTSWANA",
        "name": "Stanbic Bank Botswana Limited",
        "bic": "SBICBWGX",
        "branch": "000100",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
    {
        "key": "STANDARD_CHARTERED_BANK_BOTSWANA",
        "name": "Standard Chartered Bank Botswana Ltd",
        "bic": "SCHBBWGX",
        "branch": "000110",
        "tier": "TIER_1",
        "city": "Gaborone",
        "status": "LIVE",
    },
]
