# -*- coding: utf-8 -*-
"""Global correspondent banks for sovereign primary corridors and multi-currency edges."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

HUB_VAULT = "CITIUS33_USD_CORRIDOR"
HUB_BIC = "CITIUS33"


@dataclass(frozen=True)
class CurrencyCorridor:
    currency: str
    account_ref: str
    rtgs: str = "SWIFT"


@dataclass(frozen=True)
class GlobalCorridorBankSpec:
    key: str
    bank_name: str
    swift: str
    slug: str
    azure_region: str
    topology_region: str
    production_host: str
    edge_node_id: str
    corridors: Tuple[CurrencyCorridor, ...] = field(default_factory=tuple)
    jurisdiction: str = ""
    vault_pairing_config: str = ""

    @property
    def primary_currency(self) -> str:
        return self.corridors[0].currency if self.corridors else "USD"

    def vault_id(self, currency: str) -> str:
        ccy = currency.upper()
        if self.swift == "CITIUS33" and ccy == "USD":
            return "CITIUS33_USD_CORRIDOR"
        if len(self.corridors) == 1:
            return f"{self.swift}_CORRIDOR"
        return f"{self.swift}_{ccy}_CORRIDOR"


# Nostro-only banks promoted + net-new global corridors (PHP, CNY, CAD, AUD, APAC, MENA).
GLOBAL_CORRIDOR_BANKS: Tuple[GlobalCorridorBankSpec, ...] = (
    GlobalCorridorBankSpec(
        key="hsbc-hk",
        bank_name="HSBC Hong Kong",
        swift="HSBCHKHH",
        slug="hsbc-hong-kong",
        azure_region="eastasia",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-hsbc-hong-kong-eastasia",
        jurisdiction="HK",
        corridors=(
            CurrencyCorridor("HKD", "124410986388", "CHATS"),
            CurrencyCorridor("USD", "124410986389", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="barclays-uk",
        bank_name="Barclays Bank UK",
        swift="BARCGB22",
        slug="barclays-uk",
        azure_region="westeurope",
        topology_region="emea",
        production_host="api.korenet.cloud",
        edge_node_id="edge-barclays-uk-westeurope",
        jurisdiction="GB",
        corridors=(
            CurrencyCorridor("GBP", "20456789", "CHAPS"),
            CurrencyCorridor("USD", "20456790", "SWIFT"),
            CurrencyCorridor("EUR", "20456791", "SEPA"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="bank-of-china",
        bank_name="Bank of China",
        swift="BKCHCNBJ",
        slug="bank-of-china",
        azure_region="chinaeast2",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-bank-of-china-chinaeast2",
        jurisdiction="CN",
        corridors=(
            CurrencyCorridor("CNY", "1560706447", "CNAPS"),
            CurrencyCorridor("USD", "1560706448", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="emirates-nbd",
        bank_name="Emirates NBD",
        swift="EBILAEAD",
        slug="emirates-nbd",
        azure_region="uaenorth",
        topology_region="middle_east",
        production_host="api-uaenorth.korenet.cloud",
        edge_node_id="edge-emirates-nbd-uaenorth",
        jurisdiction="AE",
        corridors=(
            CurrencyCorridor("AED", "1017889456", "UAE-RTGS"),
            CurrencyCorridor("USD", "1017889457", "SWIFT"),
            CurrencyCorridor("EUR", "1017889458", "SWIFT"),
            CurrencyCorridor("GBP", "1017889459", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="bper",
        bank_name="BPER Banca",
        swift="BPMOIT22",
        slug="bper",
        azure_region="westeurope",
        topology_region="emea",
        production_host="api.korenet.cloud",
        edge_node_id="edge-bper-westeurope",
        jurisdiction="IT",
        corridors=(
            CurrencyCorridor("EUR", "IT60X0538712900000000123456", "SEPA"),
            CurrencyCorridor("USD", "IT60X0538712900000000123457", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="access-bank-za",
        bank_name="Access Bank South Africa",
        swift="ABNGZAJJ",
        slug="access-bank",
        azure_region="southafricanorth",
        topology_region="south_africa",
        production_host="api-southafricanorth.korenet.cloud",
        edge_node_id="edge-access-bank-southafricanorth",
        jurisdiction="ZA",
        corridors=(CurrencyCorridor("ZAR", "4105060001", "SAMOS"),),
    ),
    GlobalCorridorBankSpec(
        key="jpmorgan",
        bank_name="JPMorgan Chase Bank, N.A.",
        swift="CHASUS33",
        slug="jpmorgan",
        azure_region="eastus",
        topology_region="usa",
        production_host="api.korenet.cloud",
        edge_node_id="edge-jpmorgan-eastus",
        jurisdiction="US",
        corridors=(CurrencyCorridor("USD", "595097828", "Fedwire"),),
    ),
    GlobalCorridorBankSpec(
        key="bdo",
        bank_name="BDO Unibank",
        swift="BNORPHMM",
        slug="bdo",
        azure_region="southeastasia",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-bdo-southeastasia",
        jurisdiction="PH",
        corridors=(
            CurrencyCorridor("PHP", "001234567890", "PESONet"),
            CurrencyCorridor("USD", "001234567891", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="metrobank",
        bank_name="Metrobank",
        swift="MBTCPHMM",
        slug="metrobank",
        azure_region="southeastasia",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-metrobank-southeastasia",
        jurisdiction="PH",
        corridors=(
            CurrencyCorridor("PHP", "002345678901", "PESONet"),
            CurrencyCorridor("USD", "002345678902", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="rbc",
        bank_name="Royal Bank of Canada",
        swift="ROYCCAT2",
        slug="rbc",
        azure_region="canadacentral",
        topology_region="canada",
        production_host="api-canadacentral.korenet.cloud",
        edge_node_id="edge-rbc-canadacentral",
        jurisdiction="CA",
        corridors=(
            CurrencyCorridor("CAD", "0001234567890", "Lynx"),
            CurrencyCorridor("USD", "0001234567891", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="td-bank",
        bank_name="TD Bank",
        swift="TDOMCATT",
        slug="td-bank",
        azure_region="canadacentral",
        topology_region="canada",
        production_host="api-canadacentral.korenet.cloud",
        edge_node_id="edge-td-bank-canadacentral",
        jurisdiction="CA",
        corridors=(
            CurrencyCorridor("CAD", "0002345678901", "Lynx"),
            CurrencyCorridor("USD", "0002345678902", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="commonwealth-bank",
        bank_name="Commonwealth Bank of Australia",
        swift="CTBAAU2S",
        slug="commonwealth-bank",
        azure_region="australiaeast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-commonwealth-bank-australiaeast",
        jurisdiction="AU",
        corridors=(
            CurrencyCorridor("AUD", "0620001234", "NPP"),
            CurrencyCorridor("USD", "0620001235", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="westpac",
        bank_name="Westpac Banking Corporation",
        swift="WPACAU2S",
        slug="westpac",
        azure_region="australiaeast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-westpac-australiaeast",
        jurisdiction="AU",
        corridors=(
            CurrencyCorridor("AUD", "0320005678", "NPP"),
            CurrencyCorridor("USD", "0320005679", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="anz",
        bank_name="Australia and New Zealand Banking Group",
        swift="ANZBAU3M",
        slug="anz",
        azure_region="australiaeast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-anz-australiaeast",
        jurisdiction="AU",
        corridors=(
            CurrencyCorridor("AUD", "0130009876", "NPP"),
            CurrencyCorridor("USD", "0130009877", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="mizuho",
        bank_name="Mizuho Bank",
        swift="MHCBJPJT",
        slug="mizuho",
        azure_region="japaneast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-mizuho-japaneast",
        jurisdiction="JP",
        corridors=(
            CurrencyCorridor("JPY", "1002003001", "BOJ-RTGS"),
            CurrencyCorridor("USD", "1002003002", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="mufg",
        bank_name="MUFG Bank",
        swift="BOTKJPJT",
        slug="mufg",
        azure_region="japaneast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-mufg-japaneast",
        jurisdiction="JP",
        corridors=(
            CurrencyCorridor("JPY", "2003004002", "BOJ-RTGS"),
            CurrencyCorridor("USD", "2003004003", "SWIFT"),
        ),
    ),
    GlobalCorridorBankSpec(
        key="smbc",
        bank_name="Sumitomo Mitsui Banking Corporation",
        swift="SMBCJPJT",
        slug="smbc",
        azure_region="japaneast",
        topology_region="apac",
        production_host="api.korenet.cloud",
        edge_node_id="edge-smbc-japaneast",
        jurisdiction="JP",
        corridors=(
            CurrencyCorridor("JPY", "3004005003", "BOJ-RTGS"),
            CurrencyCorridor("USD", "3004005004", "SWIFT"),
        ),
    ),
)
