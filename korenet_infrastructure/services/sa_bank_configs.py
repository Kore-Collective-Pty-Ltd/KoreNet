"""
South African Bank Configurations - Production-grade bank setup for 18 SA banks.
Each bank has: name, BIC, universal branch code, supported rails, and config.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class SABankConfig:
    """Configuration for a South African bank."""

    bank_name: str = ""
    bic: str = ""
    universal_branch_code: str = ""
    supported_rails: List[str] = field(default_factory=list)
    account_formats: Dict[str, str] = field(default_factory=dict)
    clearing_codes: Dict[str, str] = field(default_factory=dict)
    api_endpoint: str = ""
    status: str = "ACTIVE"
    enabled: bool = True
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bank_name": self.bank_name,
            "bic": self.bic,
            "universal_branch_code": self.universal_branch_code,
            "supported_rails": self.supported_rails,
            "status": self.status,
            "enabled": self.enabled,
            "created_at": self.created_at,
        }


# ── 10 SA Bank Configurations ──────────────────────────────

INVESTEC_CONFIG = SABankConfig(
    bank_name="Investec Bank Limited",
    bic="IVESZAJJ",
    universal_branch_code="580105",
    supported_rails=["EFT", "RTGS", "PayShap", "SWIFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "580105", "rtgs": "580105"},
    api_endpoint="https://api.investec.com/za/pb/v1",
)

CAPITEC_BUSINESS_CONFIG = SABankConfig(
    bank_name="Capitec Business Bank",
    bic="CABLZAJJ",
    universal_branch_code="470010",
    supported_rails=["EFT", "PayShap", "RTGS"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "470010", "rtgs": "470010"},
    api_endpoint="https://api.capitecbank.co.za/business/v1",
)

STANLIB_CONFIG = SABankConfig(
    bank_name="STANLIB",
    bic="SLIBZAJJ",
    universal_branch_code="051001",
    supported_rails=["EFT", "RTGS"],
    account_formats={"length": "11", "prefix": ""},
    clearing_codes={"eft": "051001", "rtgs": "051001"},
    api_endpoint="https://api.stanlib.com/v1",
)

ABSA_CONFIG = SABankConfig(
    bank_name="Absa Bank Limited",
    bic="ABSAZAJJ",
    universal_branch_code="632005",
    supported_rails=["EFT", "RTGS", "PayShap", "SWIFT"],
    account_formats={"length": "10-11", "prefix": ""},
    clearing_codes={"eft": "632005", "rtgs": "632005"},
    api_endpoint="https://api.absa.co.za/v1",
)

FNB_CONFIG = SABankConfig(
    bank_name="First National Bank",
    bic="FIRNZAJJ",
    universal_branch_code="250655",
    supported_rails=["EFT", "RTGS", "PayShap", "SWIFT"],
    account_formats={"length": "11", "prefix": "62"},
    clearing_codes={"eft": "250655", "rtgs": "250655"},
    api_endpoint="https://api.fnb.co.za/v1",
)

RMB_CONFIG = SABankConfig(
    bank_name="Rand Merchant Bank",
    bic="FIRNZAJJ",
    universal_branch_code="250655",
    supported_rails=["EFT", "RTGS", "SWIFT"],
    account_formats={"length": "11", "prefix": ""},
    clearing_codes={"eft": "250655", "rtgs": "250655"},
    api_endpoint="https://api.rmb.co.za/v1",
)

NEDBANK_CONFIG = SABankConfig(
    bank_name="Nedbank Limited",
    bic="NEDSZAJJ",
    universal_branch_code="198765",
    supported_rails=["EFT", "RTGS", "PayShap", "SWIFT"],
    account_formats={"length": "10-11", "prefix": ""},
    clearing_codes={"eft": "198765", "rtgs": "198765"},
    api_endpoint="https://api.nedbank.co.za/v1",
)

BIDVEST_CONFIG = SABankConfig(
    bank_name="Bidvest Bank Limited",
    bic="BIDVZAJJ",
    universal_branch_code="462005",
    supported_rails=["EFT", "RTGS"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "462005", "rtgs": "462005"},
    api_endpoint="https://api.bidvestbank.co.za/v1",
)

EML_MUTUAL_BANK_CONFIG = SABankConfig(
    bank_name="EML Mutual Bank",
    bic="EMLMZAJJ",
    universal_branch_code="590200",
    supported_rails=["EFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "590200"},
    api_endpoint="",
)

ITHALA_CONFIG = SABankConfig(
    bank_name="Ithala Development Finance Corporation",
    bic="ITHLZAJJ",
    universal_branch_code="754800",
    supported_rails=["EFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "754800"},
    api_endpoint="",
)

STANDARD_BANK_CONFIG = SABankConfig(
    bank_name="Standard Bank of South Africa",
    bic="SBZAZAJJ",
    universal_branch_code="051001",
    supported_rails=["EFT", "RTGS", "PayShap", "SWIFT"],
    account_formats={"length": "9-11", "prefix": ""},
    clearing_codes={"eft": "051001", "rtgs": "051001"},
    api_endpoint="https://api.standardbank.co.za/v1",
)

DISCOVERY_BANK_CONFIG = SABankConfig(
    bank_name="Discovery Bank Limited",
    bic="DISCZAJJ",
    universal_branch_code="679000",
    supported_rails=["EFT", "PayShap", "RTGS"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "679000", "rtgs": "679000"},
    api_endpoint="https://api.discovery.co.za/bank/v1",
)

TYMEBANK_CONFIG = SABankConfig(
    bank_name="TymeBank Limited",
    bic="CBZAZAJJ",
    universal_branch_code="678910",
    supported_rails=["EFT", "PayShap"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "678910", "rtgs": "678910"},
    api_endpoint="https://api.tymebank.co.za/v1",
)

AFRICAN_BANK_CONFIG = SABankConfig(
    bank_name="African Bank Limited",
    bic="AFBOZAJJ",
    universal_branch_code="430000",
    supported_rails=["EFT", "PayShap"],
    account_formats={"length": "13", "prefix": ""},
    clearing_codes={"eft": "430000", "rtgs": "430000"},
    api_endpoint="https://api.africanbank.co.za/v1",
)

GRINDROD_BANK_CONFIG = SABankConfig(
    bank_name="Grindrod Bank Limited",
    bic="GRIDZAJJ",
    universal_branch_code="584000",
    supported_rails=["EFT", "RTGS", "SWIFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "584000", "rtgs": "584000"},
    api_endpoint="https://api.grindrodbank.co.za/v1",
)

SASFIN_BANK_CONFIG = SABankConfig(
    bank_name="Sasfin Bank Limited",
    bic="SASFZAJJ",
    universal_branch_code="683000",
    supported_rails=["EFT", "RTGS", "SWIFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "683000", "rtgs": "683000"},
    api_endpoint="https://api.sasfin.com/v1",
)

MERCANTILE_BANK_CONFIG = SABankConfig(
    bank_name="Mercantile Bank Limited",
    bic="LISAZAJJ",
    universal_branch_code="450905",
    supported_rails=["EFT", "RTGS", "SWIFT"],
    account_formats={"length": "10", "prefix": ""},
    clearing_codes={"eft": "450905", "rtgs": "450905"},
    api_endpoint="https://api.mercantile.co.za/v1",
)

UBANK_CONFIG = SABankConfig(
    bank_name="uBank Limited",
    bic="UBANZAJJ",
    universal_branch_code="431010",
    supported_rails=["EFT", "PayShap"],
    account_formats={"length": "12", "prefix": ""},
    clearing_codes={"eft": "431010", "rtgs": "431010"},
    api_endpoint="https://api.ubank.co.za/v1",
)


# ── Registry ────────────────────────────────────────────────

SA_BANK_CONFIGS: Dict[str, SABankConfig] = {
    "INVESTEC": INVESTEC_CONFIG,
    "CAPITEC_BUSINESS": CAPITEC_BUSINESS_CONFIG,
    "STANLIB": STANLIB_CONFIG,
    "ABSA": ABSA_CONFIG,
    "FNB": FNB_CONFIG,
    "RMB": RMB_CONFIG,
    "NEDBANK": NEDBANK_CONFIG,
    "BIDVEST": BIDVEST_CONFIG,
    "EML_MUTUAL_BANK": EML_MUTUAL_BANK_CONFIG,
    "ITHALA": ITHALA_CONFIG,
    "STANDARD_BANK": STANDARD_BANK_CONFIG,
    "DISCOVERY_BANK": DISCOVERY_BANK_CONFIG,
    "TYMEBANK": TYMEBANK_CONFIG,
    "AFRICAN_BANK": AFRICAN_BANK_CONFIG,
    "GRINDROD_BANK": GRINDROD_BANK_CONFIG,
    "SASFIN_BANK": SASFIN_BANK_CONFIG,
    "MERCANTILE_BANK": MERCANTILE_BANK_CONFIG,
    "UBANK": UBANK_CONFIG,
}


class SABankConfigManager:
    """Manages South African bank configurations for all 18 SA banks."""

    def __init__(self) -> None:
        self._configs: Dict[str, SABankConfig] = dict(SA_BANK_CONFIGS)
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def get_bank(self, bank_key: str) -> Optional[SABankConfig]:
        return self._configs.get(bank_key.upper())

    def list_banks(self) -> List[SABankConfig]:
        return list(self._configs.values())

    def list_all(self, tenant_id: Optional[str] = None) -> List[SABankConfig]:
        return list(self._configs.values())

    def create(
        self,
        bank_name: str = "",
        bic: str = "",
        universal_branch_code: str = "",
        supported_rails: Optional[List[str]] = None,
    ) -> SABankConfig:
        cfg = SABankConfig(
            bank_name=bank_name,
            bic=bic,
            universal_branch_code=universal_branch_code,
            supported_rails=supported_rails or [],
        )
        key = bank_name.upper().replace(" ", "_")
        self._configs[key] = cfg
        return cfg

    def get_supported_rails(self, bank_key: str) -> List[str]:
        cfg = self._configs.get(bank_key.upper())
        return cfg.supported_rails if cfg else []

    def get_dashboard(self) -> Dict[str, Any]:
        configs = list(self._configs.values())
        return {
            "total_banks": len(configs),
            "active_banks": sum(1 for c in configs if c.enabled),
            "rtgs_capable": sum(1 for c in configs if "RTGS" in c.supported_rails),
            "payshap_capable": sum(
                1 for c in configs if "PayShap" in c.supported_rails
            ),
            "swift_capable": sum(1 for c in configs if "SWIFT" in c.supported_rails),
            "initialized_at": self._initialized_at,
        }
