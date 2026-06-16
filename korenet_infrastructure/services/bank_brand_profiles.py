"""Bank issuer branding profiles for bank-issued documentation."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class BankIssuerProfile:
    code: str
    display_name: str
    legal_name: str
    bic: str
    branch: str
    registration_number: str
    country: str
    fsp: str = ""
    footer_line: str = ""


INVESTEC = BankIssuerProfile(
    code="IVESZAJJ",
    display_name="Investec Bank Limited",
    legal_name="Investec Bank Limited",
    bic="IVESZAJJXXX",
    branch="580105",
    registration_number="1969/004763/06",
    country="ZA",
    fsp="FSP 587",
    footer_line="Authorised Financial Services Provider (FSP 587)",
)

FNB = BankIssuerProfile(
    code="FIRNZAJJ",
    display_name="First National Bank",
    legal_name="First National Bank - A Division of FirstRand Bank Limited",
    bic="FIRNZAJJXXX",
    branch="250655",
    registration_number="1929/001225/06",
    country="ZA",
    fsp="FSP 20538",
    footer_line="Authorised Financial Services and Credit Provider (NCRCP20)",
)

STANDARD_BANK = BankIssuerProfile(
    code="SBZAZAJJ",
    display_name="Standard Bank of South Africa",
    legal_name="The Standard Bank of South Africa Limited",
    bic="SBZAZAJJXXX",
    branch="051001",
    registration_number="1962/000738/06",
    country="ZA",
    fsp="FSP 11287",
    footer_line="Licensed Financial Services Provider",
)

KORE_COLLECTIVE = BankIssuerProfile(
    code="KORE_COLLECTIVE",
    display_name="Kore Collective (Pty) Ltd",
    legal_name="Kore Collective (Pty) Ltd",
    bic="KOREZAJJ",
    branch="000000",
    registration_number="2020/118214/07",
    country="ZA",
    fsp="",
    footer_line="KoreNet Sovereign Documentation Authority",
)

METROBANK = BankIssuerProfile(
    code="MBTCPHMM",
    display_name="MetroBank Manila",
    legal_name="Metropolitan Bank & Trust Company",
    bic="MBTCPHMMXXX",
    branch="292",
    registration_number="SEC-Licensed",
    country="PH",
    fsp="N/A",
    footer_line="Regulated by Bangko Sentral ng Pilipinas (BSP)",
)

_PROFILES: Dict[str, BankIssuerProfile] = {
    "FNB": FNB,
    "FIRNZAJJ": FNB,
    "FIRNZAJJXXX": FNB,
    "INVESTEC": INVESTEC,
    "IVESZAJJ": INVESTEC,
    "IVESZAJJXXX": INVESTEC,
    "STANDARD_BANK": STANDARD_BANK,
    "SBZAZAJJ": STANDARD_BANK,
    "SBZAZAJJXXX": STANDARD_BANK,
    "KORE_COLLECTIVE": KORE_COLLECTIVE,
    "KORE": KORE_COLLECTIVE,
    "METROBANK": METROBANK,
    "METROBANK_MANILA": METROBANK,
    "METRO_BANK": METROBANK,
    "MBTCPHMM": METROBANK,
    "MBTCPHMMXXX": METROBANK,
}


def resolve_bank_profile(bank_brand: Optional[str]) -> BankIssuerProfile:
    if not bank_brand:
        return KORE_COLLECTIVE
    key = bank_brand.strip().upper().replace(" ", "_")
    return _PROFILES.get(key, KORE_COLLECTIVE)
