"""Namibia Bank Topology - Licensed Namibia banks including Bank of Namibia (central bank).

BICs verified against CardManagementPortal bic-database.json.
"""

from __future__ import annotations

from typing import Any, Dict, List

NA_BANKS: List[Dict[str, Any]] = [
    {
        "key": "BANK_NAMIBIA",
        "name": "Bank Of Namibia",
        "bic": "CBKNNANX",
        "branch": "000001",
        "tier": "CENTRAL_BANK",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "ABSA_BANK_NAMIBIA",
        "name": "Absa Bank Namibia Limited",
        "bic": "ABSANAN1",
        "branch": "000020",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "BANK_BIC_NAMIBIA",
        "name": "Bank Bic Namibia Limited",
        "bic": "BBNLNANA",
        "branch": "000030",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "BANK_WINDHOEK",
        "name": "Bank Windhoek Limited",
        "bic": "BWLINANX",
        "branch": "000040",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "CITY_SAVINGS_INVESTMENT_BANK_HOLDINGS",
        "name": "City Savings And Investment Bank Holdings Ltd.",
        "bic": "CSIHNAN1",
        "branch": "000050",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "FIRST_NATIONAL_BANK_NAMIBIA",
        "name": "First National Bank Of Namibia Ltd",
        "bic": "FIRNNANX",
        "branch": "000060",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "LETSHEGO_BANK_NAMIBIA",
        "name": "Letshego Bank Namibia Limited",
        "bic": "LFSGNANA",
        "branch": "000070",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "NEDBANK_NAMIBIA",
        "name": "Nedbank Namibia Limited",
        "bic": "NEDSNANX",
        "branch": "000080",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "STANDARD_BANK_NAMIBIA",
        "name": "Standard Bank Namibia Limited",
        "bic": "SBNMNANX",
        "branch": "000090",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
    {
        "key": "TRUSTCO_BANK_NAMIBIA",
        "name": "Trustco Bank Namibia",
        "bic": "TRNANANX",
        "branch": "000100",
        "tier": "TIER_1",
        "city": "Windhoek",
        "status": "LIVE",
    },
]
