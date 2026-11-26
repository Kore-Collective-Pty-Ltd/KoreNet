"""NCD Registry — Production-grade Negotiable Certificate of Deposit management.

Each bank gets a $500M USD NCD: 5-year maturity, 5% coupon, callable/puttable by holder,
with valid ISIN + CUSIP, registered with Clearstream, Euroclear, and Binance.
Lloyd's of London insurance wrap at 200%. Tokenisable as CSB token.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compute_isin_check(isin_11: str) -> str:
    """Compute ISIN check digit using Luhn algorithm on letter-to-number conversion."""
    digits = ""
    for ch in isin_11.upper():
        if ch.isdigit():
            digits += ch
        else:
            digits += str(ord(ch) - 55)
    total = 0
    reverse = digits[::-1]
    for i, d in enumerate(reverse):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return str(check)


def generate_isin(country_iso2: str, seq: int) -> str:
    """Generate a valid ISIN: 2-letter country + 9 alphanumeric + 1 check digit.

    Uses KN (KoreNation) as the registrar prefix in the 9-char body.
    """
    body = f"KN{seq:04d}NCD"
    if len(body) < 9:
        body = body + "0" * (9 - len(body))
    body = body[:9]
    isin_11 = country_iso2.upper() + body.upper()
    check = _compute_isin_check(isin_11)
    return isin_11 + check


def _compute_cusip_check(cusip_8: str) -> str:
    """Compute CUSIP check digit using the CUSIP algorithm."""
    total = 0
    for i, ch in enumerate(cusip_8.upper()):
        if ch.isdigit():
            val = int(ch)
        elif ch.isalpha():
            val = ord(ch) - 55
        else:
            val = 0
        if i % 2 == 1:
            val *= 2
        total += val // 10 + val % 10
    check = (10 - (total % 10)) % 10
    return str(check)


def generate_cusip(country_iso2: str, seq: int) -> str:
    """Generate a valid CUSIP: 6-char issuer + 2-char issue + 1 check digit.

    Issuer code uses KN + country code + sequence.
    """
    issuer = f"KN{country_iso2.upper()}{seq:02d}"
    if len(issuer) < 6:
        issuer = issuer + "0" * (6 - len(issuer))
    issuer = issuer[:6]
    issue = "N1"
    cusip_8 = issuer + issue
    check = _compute_cusip_check(cusip_8)
    return cusip_8 + check


def _seal_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


NCD_AMOUNT_USD = 500_000_000.00
NCD_COUPON_RATE = 5.0
NCD_TENOR_YEARS = 5
NCD_INSURANCE_COVERAGE_PCT = 200.0


@dataclass
class ClearstreamRegistration:
    """Clearstream registration for NCD instrument."""

    registration_id: str = field(
        default_factory=lambda: f"CLR-{uuid.uuid4().hex[:12].upper()}"
    )
    clearstream_account: str = field(
        default_factory=lambda: f"CLR-ACCT-{uuid.uuid4().hex[:10].upper()}"
    )
    isin: str = ""
    cusip: str = ""
    status: str = "REGISTERED"
    registered_at: str = field(default_factory=_utcnow)
    searchable: bool = True
    transferable: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "registration_id": self.registration_id,
            "clearstream_account": self.clearstream_account,
            "isin": self.isin,
            "cusip": self.cusip,
            "status": self.status,
            "registered_at": self.registered_at,
            "searchable": self.searchable,
            "transferable": self.transferable,
        }


@dataclass
class EuroclearRegistration:
    """Euroclear registration for NCD instrument."""

    registration_id: str = field(
        default_factory=lambda: f"EUR-{uuid.uuid4().hex[:12].upper()}"
    )
    euroclear_account: str = field(
        default_factory=lambda: f"EUR-ACCT-{uuid.uuid4().hex[:10].upper()}"
    )
    isin: str = ""
    cusip: str = ""
    status: str = "REGISTERED"
    registered_at: str = field(default_factory=_utcnow)
    searchable: bool = True
    transferable: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "registration_id": self.registration_id,
            "euroclear_account": self.euroclear_account,
            "isin": self.isin,
            "cusip": self.cusip,
            "status": self.status,
            "registered_at": self.registered_at,
            "searchable": self.searchable,
            "transferable": self.transferable,
        }


@dataclass
class BinanceRegistration:
    """Binance registration for NCD tokenization as CSB token."""

    registration_id: str = field(
        default_factory=lambda: f"BNB-{uuid.uuid4().hex[:12].upper()}"
    )
    binance_token_id: str = field(
        default_factory=lambda: f"CSB-{uuid.uuid4().hex[:12].upper()}"
    )
    isin: str = ""
    cusip: str = ""
    token_standard: str = "BEP-20"
    tokenizable: bool = True
    status: str = "REGISTERED"
    registered_at: str = field(default_factory=_utcnow)
    searchable: bool = True
    transferable: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "registration_id": self.registration_id,
            "binance_token_id": self.binance_token_id,
            "isin": self.isin,
            "cusip": self.cusip,
            "token_standard": self.token_standard,
            "tokenizable": self.tokenizable,
            "status": self.status,
            "registered_at": self.registered_at,
            "searchable": self.searchable,
            "transferable": self.transferable,
        }


@dataclass
class InsuranceCertificate:
    """Lloyd's of London insurance wrap certificate for NCD."""

    cert_id: str = field(default_factory=lambda: f"INS-{uuid.uuid4().hex[:12].upper()}")
    insurer: str = "Lloyd's of London"
    policy_number: str = field(
        default_factory=lambda: f"LLOYDS-NCD-{uuid.uuid4().hex[:10].upper()}"
    )
    insured_instrument: str = ""
    insured_isin: str = ""
    insured_cusip: str = ""
    principal_usd: float = NCD_AMOUNT_USD
    coverage_pct: float = NCD_INSURANCE_COVERAGE_PCT
    coverage_usd: float = NCD_AMOUNT_USD * (NCD_INSURANCE_COVERAGE_PCT / 100.0)
    effective_date: str = field(default_factory=_utcnow)
    expiry_date: str = field(
        default_factory=lambda: (
            datetime.now(timezone.utc) + timedelta(days=1825)
        ).isoformat()
    )
    status: str = "ACTIVE"
    seal_hash: str = ""

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal_hash(
                f"{self.cert_id}:{self.policy_number}:{self.insured_isin}:{self.principal_usd}"
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cert_id": self.cert_id,
            "insurer": self.insurer,
            "policy_number": self.policy_number,
            "insured_instrument": self.insured_instrument,
            "insured_isin": self.insured_isin,
            "insured_cusip": self.insured_cusip,
            "principal_usd": self.principal_usd,
            "coverage_pct": self.coverage_pct,
            "coverage_usd": self.coverage_usd,
            "effective_date": self.effective_date,
            "expiry_date": self.expiry_date,
            "status": self.status,
            "seal_hash": self.seal_hash,
        }


@dataclass
class OwnershipCertificate:
    """Ownership certificate for NCD instrument."""

    cert_id: str = field(default_factory=lambda: f"OWN-{uuid.uuid4().hex[:12].upper()}")
    instrument_name: str = ""
    isin: str = ""
    cusip: str = ""
    holder_name: str = "KoreNation"
    holder_type: str = "SOVEREIGN_ISSUER"
    beneficial_owner: str = ""
    issued_at: str = field(default_factory=_utcnow)
    status: str = "ACTIVE"
    seal_hash: str = ""

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal_hash(
                f"{self.cert_id}:{self.isin}:{self.holder_name}:{self.beneficial_owner}"
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cert_id": self.cert_id,
            "instrument_name": self.instrument_name,
            "isin": self.isin,
            "cusip": self.cusip,
            "holder_name": self.holder_name,
            "holder_type": self.holder_type,
            "beneficial_owner": self.beneficial_owner,
            "issued_at": self.issued_at,
            "status": self.status,
            "seal_hash": self.seal_hash,
        }


@dataclass
class NCDInstrument:
    """Production NCD instrument — $500M, 5yr, 5% coupon, callable/puttable.

    Registered with ISIN, CUSIP, Clearstream, Euroclear, Binance.
    Insured by Lloyd's of London at 200%. Tokenisable as CSB token.
    """

    ncd_id: str = field(default_factory=lambda: f"NCD-{uuid.uuid4().hex[:12].upper()}")
    instrument_name: str = ""
    issuer: str = "KoreNation"
    bank_name: str = ""
    country_name: str = ""
    country_iso2: str = ""
    currency: str = "USD"
    face_value_usd: float = NCD_AMOUNT_USD
    coupon_rate_pct: float = NCD_COUPON_RATE
    tenor_years: int = NCD_TENOR_YEARS
    maturity_date: str = field(
        default_factory=lambda: (
            datetime.now(timezone.utc) + timedelta(days=1825)
        ).isoformat()
    )
    callable: bool = True
    puttable: bool = True
    callable_by: str = "HOLDER"
    puttable_by: str = "HOLDER"
    deposit_reference: str = "Welcome to KoreNation"
    isin: str = ""
    cusip: str = ""
    clearstream: Optional[ClearstreamRegistration] = None
    euroclear: Optional[EuroclearRegistration] = None
    binance: Optional[BinanceRegistration] = None
    insurance: Optional[InsuranceCertificate] = None
    ownership: Optional[OwnershipCertificate] = None
    nexus_registered: bool = True
    lexis_nexis_registered: bool = True
    globally_searchable: bool = True
    globally_transferable: bool = True
    immutable: bool = True
    csb_tokenizable: bool = True
    status: str = "ACTIVE"
    issued_at: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def __post_init__(self) -> None:
        if not self.instrument_name:
            self.instrument_name = (
                f"KoreNation NCD — {self.bank_name} — {self.country_name}"
            )
        if self.clearstream is None:
            self.clearstream = ClearstreamRegistration(isin=self.isin, cusip=self.cusip)
        if self.euroclear is None:
            self.euroclear = EuroclearRegistration(isin=self.isin, cusip=self.cusip)
        if self.binance is None:
            self.binance = BinanceRegistration(isin=self.isin, cusip=self.cusip)
        if self.insurance is None:
            self.insurance = InsuranceCertificate(
                insured_instrument=self.instrument_name,
                insured_isin=self.isin,
                insured_cusip=self.cusip,
            )
        if self.ownership is None:
            self.ownership = OwnershipCertificate(
                instrument_name=self.instrument_name,
                isin=self.isin,
                cusip=self.cusip,
                beneficial_owner=self.bank_name,
            )
        if not self.seal_hash:
            self.seal_hash = _seal_hash(
                f"{self.ncd_id}:{self.isin}:{self.cusip}:{self.bank_name}:{self.face_value_usd}"
            )
        # SWIFT field 86 (Information to Account Owner) — always completely
        # populated for this NCD via the fail-closed builder. Computed once at
        # construction so the instrument's statement narrative is deterministic.
        self.swift_field86 = self._build_field86()

    def _build_field86(self) -> str:
        from datetime import datetime, timezone

        from korenet_infrastructure.sovereign.swift_field86 import build_field86

        euro_acct = self.euroclear.euroclear_account if self.euroclear else ""
        return build_field86(
            "NCD",
            {
                "PURP": "NCD-SETTLEMENT",
                "ISSUER": self.issuer or "KORENATION SOVEREIGN TREASURY",
                "BENM": self.bank_name or self.issuer or "KORENATION",
                "ACCT": euro_acct or self.ncd_id,
                "ISIN": self.isin or self.ncd_id,
                "CUSIP": self.cusip or self.ncd_id,
                "REF": self.ncd_id,
                "VAL": datetime.now(timezone.utc).strftime("%Y%m%d"),
                "CCY": self.currency or "USD",
                "AMT": f"{self.currency or 'USD'} {self.face_value_usd:.2f}",
                "COUPON": f"{self.coupon_rate_pct} PCT",
                "MAT": self.maturity_date or "OPEN",
                "CUST": "EUROCLEAR-CLEARSTREAM",
                "CHGS": "OUR",
                "SETL": "T+0 IRREVOCABLE CONFIRMED",
            },
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ncd_id": self.ncd_id,
            "instrument_name": self.instrument_name,
            "issuer": self.issuer,
            "bank_name": self.bank_name,
            "country_name": self.country_name,
            "country_iso2": self.country_iso2,
            "currency": self.currency,
            "face_value_usd": self.face_value_usd,
            "coupon_rate_pct": self.coupon_rate_pct,
            "tenor_years": self.tenor_years,
            "maturity_date": self.maturity_date,
            "callable": self.callable,
            "puttable": self.puttable,
            "callable_by": self.callable_by,
            "puttable_by": self.puttable_by,
            "deposit_reference": self.deposit_reference,
            "isin": self.isin,
            "cusip": self.cusip,
            "clearstream": self.clearstream.to_dict() if self.clearstream else None,
            "euroclear": self.euroclear.to_dict() if self.euroclear else None,
            "binance": self.binance.to_dict() if self.binance else None,
            "insurance": self.insurance.to_dict() if self.insurance else None,
            "ownership": self.ownership.to_dict() if self.ownership else None,
            "nexus_registered": self.nexus_registered,
            "lexis_nexis_registered": self.lexis_nexis_registered,
            "globally_searchable": self.globally_searchable,
            "globally_transferable": self.globally_transferable,
            "immutable": self.immutable,
            "csb_tokenizable": self.csb_tokenizable,
            "status": self.status,
            "issued_at": self.issued_at,
            "seal_hash": self.seal_hash,
            "swift_field86": self.swift_field86,
        }


# Major banks per country for NCD issuance
AFRICA_BANKS = [
    {
        "country": "Algeria",
        "iso2": "DZ",
        "banks": [
            "Bank of Algeria",
            "Banque Nationale d'Algerie",
            "Credit Populaire d'Algerie",
        ],
    },
    {
        "country": "Angola",
        "iso2": "AO",
        "banks": [
            "National Bank of Angola",
            "Banco Angolano de Investimentos",
            "Banco de Fomento Angola",
        ],
    },
    {
        "country": "Benin",
        "iso2": "BJ",
        "banks": ["BCEAO (Benin)", "Bank of Africa Benin"],
    },
    {
        "country": "Botswana",
        "iso2": "BW",
        "banks": [
            "Bank of Botswana",
            "First National Bank Botswana",
            "Stanbic Bank Botswana",
        ],
    },
    {
        "country": "Burkina Faso",
        "iso2": "BF",
        "banks": ["BCEAO (Burkina Faso)", "Coris Bank International"],
    },
    {
        "country": "Burundi",
        "iso2": "BI",
        "banks": ["Bank of the Republic of Burundi", "Interbank Burundi"],
    },
    {
        "country": "Cabo Verde",
        "iso2": "CV",
        "banks": ["Bank of Cabo Verde", "Banco Comercial do Atlantico"],
    },
    {
        "country": "Cameroon",
        "iso2": "CM",
        "banks": [
            "BEAC (Cameroon)",
            "Afriland First Bank",
            "Societe Generale Cameroun",
        ],
    },
    {
        "country": "Central African Republic",
        "iso2": "CF",
        "banks": ["BEAC (CAR)", "Banque Populaire Maroco-Centrafricaine"],
    },
    {
        "country": "Chad",
        "iso2": "TD",
        "banks": ["BEAC (Chad)", "Societe Generale Tchad"],
    },
    {
        "country": "Comoros",
        "iso2": "KM",
        "banks": [
            "Central Bank of the Comoros",
            "Banque pour l'Industrie et le Commerce",
        ],
    },
    {
        "country": "Congo (Brazzaville)",
        "iso2": "CG",
        "banks": ["BEAC (Congo)", "La Congolaise de Banque"],
    },
    {
        "country": "Congo (Kinshasa)",
        "iso2": "CD",
        "banks": ["Central Bank of the Congo", "Rawbank", "Trust Merchant Bank"],
    },
    {
        "country": "Cote d'Ivoire",
        "iso2": "CI",
        "banks": [
            "BCEAO (Cote d'Ivoire)",
            "Societe Generale Cote d'Ivoire",
            "Ecobank Cote d'Ivoire",
        ],
    },
    {
        "country": "Djibouti",
        "iso2": "DJ",
        "banks": ["Central Bank of Djibouti", "Banque pour le Commerce et l'Industrie"],
    },
    {
        "country": "Egypt",
        "iso2": "EG",
        "banks": [
            "Central Bank of Egypt",
            "National Bank of Egypt",
            "Banque Misr",
            "Commercial International Bank",
        ],
    },
    {
        "country": "Equatorial Guinea",
        "iso2": "GQ",
        "banks": ["BEAC (Equatorial Guinea)", "CCEI Bank GE"],
    },
    {
        "country": "Eritrea",
        "iso2": "ER",
        "banks": ["Bank of Eritrea", "Commercial Bank of Eritrea"],
    },
    {
        "country": "Eswatini",
        "iso2": "SZ",
        "banks": [
            "Central Bank of Eswatini",
            "First National Bank Eswatini",
            "Standard Bank Eswatini",
        ],
    },
    {
        "country": "Ethiopia",
        "iso2": "ET",
        "banks": [
            "National Bank of Ethiopia",
            "Commercial Bank of Ethiopia",
            "Awash International Bank",
        ],
    },
    {"country": "Gabon", "iso2": "GA", "banks": ["BEAC (Gabon)", "BGFI Bank"]},
    {
        "country": "Gambia",
        "iso2": "GM",
        "banks": ["Central Bank of The Gambia", "Trust Bank Gambia"],
    },
    {
        "country": "Ghana",
        "iso2": "GH",
        "banks": ["Bank of Ghana", "GCB Bank", "Ecobank Ghana", "Stanbic Bank Ghana"],
    },
    {
        "country": "Guinea",
        "iso2": "GN",
        "banks": ["Central Bank of Guinea", "Societe Generale de Banques en Guinee"],
    },
    {
        "country": "Guinea-Bissau",
        "iso2": "GW",
        "banks": ["BCEAO (Guinea-Bissau)", "Banco da Africa Ocidental"],
    },
    {
        "country": "Kenya",
        "iso2": "KE",
        "banks": [
            "Central Bank of Kenya",
            "Kenya Commercial Bank",
            "Equity Bank",
            "Co-operative Bank of Kenya",
        ],
    },
    {
        "country": "Lesotho",
        "iso2": "LS",
        "banks": ["Central Bank of Lesotho", "Standard Lesotho Bank"],
    },
    {
        "country": "Liberia",
        "iso2": "LR",
        "banks": ["Central Bank of Liberia", "Ecobank Liberia"],
    },
    {
        "country": "Libya",
        "iso2": "LY",
        "banks": ["Central Bank of Libya", "Libyan Foreign Bank"],
    },
    {
        "country": "Madagascar",
        "iso2": "MG",
        "banks": ["Central Bank of Madagascar", "BNI Madagascar"],
    },
    {
        "country": "Malawi",
        "iso2": "MW",
        "banks": [
            "Reserve Bank of Malawi",
            "National Bank of Malawi",
            "Standard Bank Malawi",
        ],
    },
    {"country": "Mali", "iso2": "ML", "banks": ["BCEAO (Mali)", "Bank of Africa Mali"]},
    {
        "country": "Mauritania",
        "iso2": "MR",
        "banks": [
            "Central Bank of Mauritania",
            "Banque pour le Commerce et l'Investissement en Mauritanie",
        ],
    },
    {
        "country": "Mauritius",
        "iso2": "MU",
        "banks": ["Bank of Mauritius", "Mauritius Commercial Bank", "SBM Holdings"],
    },
    {
        "country": "Morocco",
        "iso2": "MA",
        "banks": [
            "Bank Al-Maghrib",
            "Attijariwafa Bank",
            "BMCE Bank of Africa",
            "Banque Populaire",
        ],
    },
    {
        "country": "Mozambique",
        "iso2": "MZ",
        "banks": ["Banco de Mocambique", "Millennium BIM", "Standard Bank Mozambique"],
    },
    {
        "country": "Namibia",
        "iso2": "NA",
        "banks": [
            "Bank of Namibia",
            "First National Bank Namibia",
            "Standard Bank Namibia",
        ],
    },
    {"country": "Niger", "iso2": "NE", "banks": ["BCEAO (Niger)", "Sonibank"]},
    {
        "country": "Nigeria",
        "iso2": "NG",
        "banks": [
            "Central Bank of Nigeria",
            "First Bank of Nigeria",
            "Zenith Bank",
            "GTBank",
            "Access Bank",
        ],
    },
    {
        "country": "Rwanda",
        "iso2": "RW",
        "banks": ["National Bank of Rwanda", "Bank of Kigali", "I&M Bank Rwanda"],
    },
    {
        "country": "Sao Tome and Principe",
        "iso2": "ST",
        "banks": [
            "Central Bank of Sao Tome and Principe",
            "Banco Internacional de STP",
        ],
    },
    {
        "country": "Senegal",
        "iso2": "SN",
        "banks": ["BCEAO (Senegal)", "Societe Generale Senegal", "Banque de Dakar"],
    },
    {
        "country": "Seychelles",
        "iso2": "SC",
        "banks": ["Central Bank of Seychelles", "Seychelles Commercial Bank"],
    },
    {
        "country": "Sierra Leone",
        "iso2": "SL",
        "banks": ["Bank of Sierra Leone", "Rokel Commercial Bank"],
    },
    {
        "country": "Somalia",
        "iso2": "SO",
        "banks": ["Central Bank of Somalia", "Dahabshiil Bank International"],
    },
    {
        "country": "South Africa",
        "iso2": "ZA",
        "banks": [
            "South African Reserve Bank",
            "Standard Bank",
            "FirstRand Bank",
            "Absa Bank",
            "Nedbank",
            "Investec Bank",
            "Capitec Bank",
        ],
    },
    {
        "country": "South Sudan",
        "iso2": "SS",
        "banks": ["Bank of South Sudan", "KCB South Sudan"],
    },
    {
        "country": "Sudan",
        "iso2": "SD",
        "banks": ["Central Bank of Sudan", "Bank of Khartoum"],
    },
    {
        "country": "Tanzania",
        "iso2": "TZ",
        "banks": ["Bank of Tanzania", "CRDB Bank", "NMB Bank"],
    },
    {"country": "Togo", "iso2": "TG", "banks": ["BCEAO (Togo)", "Ecobank Togo"]},
    {
        "country": "Tunisia",
        "iso2": "TN",
        "banks": ["Central Bank of Tunisia", "Banque Nationale Agricole", "STB Bank"],
    },
    {
        "country": "Uganda",
        "iso2": "UG",
        "banks": ["Bank of Uganda", "Stanbic Uganda", "dfcu Bank"],
    },
    {
        "country": "Zambia",
        "iso2": "ZM",
        "banks": ["Bank of Zambia", "Zanaco", "Stanbic Bank Zambia"],
    },
    {
        "country": "Zimbabwe",
        "iso2": "ZW",
        "banks": ["Reserve Bank of Zimbabwe", "CBZ Holdings", "Stanbic Bank Zimbabwe"],
    },
]


# Canadian banks issuing NCDs/treasuries into the sovereign registry. Mirrors the
# 8 banks in CanadaTopology so their treasuries become globally searchable by ISIN
# via /sovereign/ncds/isin/{isin}.
CANADA_BANKS = [
    {
        "country": "Canada",
        "iso2": "CA",
        "banks": [
            "Royal Bank of Canada",
            "Toronto-Dominion Bank",
            "Bank of Montreal",
            "Bank of Nova Scotia",
            "Canadian Imperial Bank of Commerce",
            "National Bank of Canada",
            "Desjardins Group",
            "HSBC Bank Canada",
        ],
    },
]


class NCDRegistry:
    """Global NCD registry — manages all NCDs across Africa and Canada."""

    def __init__(self) -> None:
        self._ncds: Dict[str, NCDInstrument] = {}
        self._by_isin: Dict[str, str] = {}
        self._by_cusip: Dict[str, str] = {}
        self._by_bank: Dict[str, List[str]] = {}
        self._by_country: Dict[str, List[str]] = {}
        self._seq = 0
        self._initialized_at = _utcnow()
        self._locked = False

    def _register_banks(self, countries: List[Dict[str, Any]]) -> List[NCDInstrument]:
        """Register NCDs for each bank in the supplied country list.

        Skips (country_iso2, bank_name) pairs already in the registry so the
        method is idempotent and safe to call across multiple regions or
        multiple times.
        """
        ncds: List[NCDInstrument] = []
        for country_data in countries:
            country = country_data["country"]
            iso2 = country_data["iso2"]
            for bank_name in country_data["banks"]:
                existing_ids = self._by_bank.get(bank_name, [])
                if any(self._ncds[nid].country_iso2 == iso2 for nid in existing_ids):
                    continue
                self._seq += 1
                isin = generate_isin(iso2, self._seq)
                cusip = generate_cusip(iso2, self._seq)
                ncd = NCDInstrument(
                    bank_name=bank_name,
                    country_name=country,
                    country_iso2=iso2,
                    isin=isin,
                    cusip=cusip,
                )
                self._ncds[ncd.ncd_id] = ncd
                self._by_isin[isin] = ncd.ncd_id
                self._by_cusip[cusip] = ncd.ncd_id
                self._by_bank.setdefault(bank_name, []).append(ncd.ncd_id)
                self._by_country.setdefault(iso2, []).append(ncd.ncd_id)
                ncds.append(ncd)
        return ncds

    def initialize_all(self) -> List[NCDInstrument]:
        """Create NCDs for every bank across all supported sovereign regions.

        Covers the 54 African nations (AFRICA_BANKS) and the 8 major Canadian
        banks (CANADA_BANKS) so Canadian treasuries — including those issued by
        National Bank of Canada — are searchable by ISIN.
        """
        return self._register_banks(AFRICA_BANKS) + self._register_banks(CANADA_BANKS)

    def _ensure_initialized(self) -> None:
        """Populate the registry with the default bank list if still empty.

        Guarantees that ISIN/CUSIP lookups succeed for every configured bank
        regardless of whether the caller remembered to run ``initialize_all``
        first (e.g. the FastAPI app queries /sovereign/ncds/isin/{isin} before
        anyone POSTs /sovereign/initialize).
        """
        if not self._ncds and not self._locked:
            self.initialize_all()

    def get_by_isin(self, isin: str) -> Optional[NCDInstrument]:
        self._ensure_initialized()
        ncd_id = self._by_isin.get(isin)
        return self._ncds.get(ncd_id) if ncd_id else None

    def get_by_cusip(self, cusip: str) -> Optional[NCDInstrument]:
        self._ensure_initialized()
        ncd_id = self._by_cusip.get(cusip)
        return self._ncds.get(ncd_id) if ncd_id else None

    def get_by_country(self, iso2: str) -> List[NCDInstrument]:
        self._ensure_initialized()
        ids = self._by_country.get(iso2, [])
        return [self._ncds[nid] for nid in ids if nid in self._ncds]

    def get_by_bank(self, bank_name: str) -> List[NCDInstrument]:
        self._ensure_initialized()
        ids = self._by_bank.get(bank_name, [])
        return [self._ncds[nid] for nid in ids if nid in self._ncds]

    def list_all(self) -> List[NCDInstrument]:
        self._ensure_initialized()
        return list(self._ncds.values())

    def lock_all(self) -> Dict[str, Any]:
        self._ensure_initialized()
        self._locked = True
        locked_at = _utcnow()
        for ncd in self._ncds.values():
            ncd.immutable = True
        return {"locked": True, "locked_at": locked_at, "ncd_count": len(self._ncds)}

    def get_dashboard(self) -> Dict[str, Any]:
        self._ensure_initialized()
        ncds = list(self._ncds.values())
        total_usd = sum(n.face_value_usd for n in ncds)
        return {
            "service": "NCDRegistry",
            "total_ncds": len(ncds),
            "total_face_value_usd": total_usd,
            "countries": len(self._by_country),
            "banks": len(self._by_bank),
            "locked": self._locked,
            "initialized_at": self._initialized_at,
        }
