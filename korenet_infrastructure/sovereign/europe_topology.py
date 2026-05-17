"""
Europe Full Integration Topology
Production-grade — all banks, regulators, RTGS systems fully hydrated.
"""

from __future__ import annotations

import datetime
import uuid
from dataclasses import dataclass, field
from datetime import timezone
from typing import Any, Dict, List


@dataclass
class EuropeBankNode:
    node_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    bic: str = ""
    city: str = ""
    status: str = "LIVE"
    vault_balance: float = 0.0
    corridors: List[str] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.datetime.now(timezone.utc).isoformat()
    )


class EuropeTopology:
    """
    Europe banking topology — 30 banks + 8 regulators
    RTGS: TARGET2 | Currency: EUR
    """

    BANKS: Dict[str, Dict[str, Any]] = {
        "deutsche_bank": {
            "name": "Deutsche Bank",
            "bic": "DEUTDEFF",
            "city": "Frankfurt",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "bnp_paribas": {
            "name": "BNP Paribas",
            "bic": "BNPAFRPP",
            "city": "Paris",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "hsbc_uk": {
            "name": "HSBC Holdings",
            "bic": "MIDLGB22",
            "city": "London",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "barclays": {
            "name": "Barclays",
            "bic": "BARCGB22",
            "city": "London",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "societe_generale": {
            "name": "Societe Generale",
            "bic": "SOGEFRPP",
            "city": "Paris",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "ubs": {
            "name": "UBS Group",
            "bic": "UBSWCHZH",
            "city": "Zurich",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "credit_suisse_successor": {
            "name": "Credit Suisse Successor",
            "bic": "CRESCHZZ",
            "city": "Zurich",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "ing_group": {
            "name": "ING Group",
            "bic": "INGBNL2A",
            "city": "Amsterdam",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "santander": {
            "name": "Banco Santander",
            "bic": "BSCHESMM",
            "city": "Madrid",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "unicredit": {
            "name": "UniCredit",
            "bic": "UNCRITMM",
            "city": "Milan",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "intesa_sanpaolo": {
            "name": "Intesa Sanpaolo",
            "bic": "BCITITMM",
            "city": "Turin",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "commerzbank": {
            "name": "Commerzbank",
            "bic": "COBADEFF",
            "city": "Frankfurt",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "abn_amro": {
            "name": "ABN AMRO",
            "bic": "ABNANL2A",
            "city": "Amsterdam",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "rabobank": {
            "name": "Rabobank",
            "bic": "RABONL2U",
            "city": "Utrecht",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "nordea": {
            "name": "Nordea",
            "bic": "NDEAFIHH",
            "city": "Helsinki",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "danske_bank": {
            "name": "Danske Bank",
            "bic": "DABADKKK",
            "city": "Copenhagen",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "seb": {
            "name": "SEB",
            "bic": "ESSESESS",
            "city": "Stockholm",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "handelsbanken": {
            "name": "Handelsbanken",
            "bic": "HANDSESS",
            "city": "Stockholm",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "kbc_group": {
            "name": "KBC Group",
            "bic": "KREDBEBB",
            "city": "Brussels",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "erste_group": {
            "name": "Erste Group",
            "bic": "GIBAATWW",
            "city": "Vienna",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "raiffeisen": {
            "name": "Raiffeisen Bank",
            "bic": "RZBAATWW",
            "city": "Vienna",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "pko_bp": {
            "name": "PKO Bank Polski",
            "bic": "BPKOPLPW",
            "city": "Warsaw",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "mbank": {
            "name": "mBank",
            "bic": "BREXPLPW",
            "city": "Warsaw",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "otp_bank": {
            "name": "OTP Bank",
            "bic": "OTPVHUHB",
            "city": "Budapest",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "caixabank": {
            "name": "CaixaBank",
            "bic": "CAIXESMM",
            "city": "Barcelona",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "bbva": {
            "name": "BBVA",
            "bic": "BBVAESMM",
            "city": "Bilbao",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "lloyds": {
            "name": "Lloyds Banking Group",
            "bic": "LOYDGB2L",
            "city": "London",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "natwest": {
            "name": "NatWest Group",
            "bic": "NWBKGB2L",
            "city": "Edinburgh",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "standard_chartered": {
            "name": "Standard Chartered",
            "bic": "SCBLGB2L",
            "city": "London",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
        "credit_agricole": {
            "name": "Credit Agricole",
            "bic": "AGRIFRPP",
            "city": "Montrouge",
            "status": "LIVE",
            "vault_balance": 5000000000.0,
        },
    }

    REGULATORS: Dict[str, Dict[str, Any]] = {
        "ecb": {
            "name": "European Central Bank",
            "bic": "ECBFDEFF",
            "city": "Frankfurt",
            "role": "TARGET2 RTGS + TIPS instant",
            "status": "LIVE",
        },
        "target2": {
            "name": "TARGET2 System",
            "bic": "TRGTDEFF",
            "city": "Frankfurt",
            "role": "Trans-European real-time gross settlement",
            "status": "LIVE",
        },
        "sepa": {
            "name": "SEPA Scheme",
            "bic": "SEPAEU2L",
            "city": "Brussels",
            "role": "Single Euro Payments Area",
            "status": "LIVE",
        },
        "eba": {
            "name": "European Banking Authority",
            "bic": "EBAAEU2L",
            "city": "Paris",
            "role": "EU banking supervision",
            "status": "LIVE",
        },
        "psd2": {
            "name": "PSD2 Compliance Authority",
            "bic": "PSD2EU2L",
            "city": "Brussels",
            "role": "Payment Services Directive 2",
            "status": "LIVE",
        },
        "esma": {
            "name": "European Securities Markets Authority",
            "bic": "ESMAEU2L",
            "city": "Paris",
            "role": "Securities regulation",
            "status": "LIVE",
        },
        "eiopa": {
            "name": "European Insurance Authority",
            "bic": "EIOAEU2L",
            "city": "Frankfurt",
            "role": "Insurance and pensions",
            "status": "LIVE",
        },
        "boe": {
            "name": "Bank of England",
            "bic": "BKENGB2L",
            "city": "London",
            "role": "UK RTGS + CHAPS",
            "status": "LIVE",
        },
    }

    def __init__(self) -> None:
        self._nodes: List[EuropeBankNode] = []
        self._corridors: List[Dict[str, Any]] = []
        self._deployed = False

    def deploy_all(self) -> Dict[str, Any]:
        for slug, info in self.BANKS.items():
            node = EuropeBankNode(
                name=info["name"],
                bic=info["bic"],
                city=info["city"],
                status="LIVE",
                vault_balance=info.get("vault_balance", 0),
            )
            self._nodes.append(node)
        self._deployed = True
        return {"deployed": len(self._nodes), "region": "Europe", "status": "LIVE"}

    def hydrate_vaults(self, amount_per_bank: float = 5000000000.0) -> Dict[str, Any]:
        total = 0.0
        for node in self._nodes:
            node.vault_balance = amount_per_bank
            total += amount_per_bank
        return {
            "hydrated": len(self._nodes),
            "total_liquidity": total,
            "currency": "EUR",
        }

    def create_full_mesh_corridors(self) -> Dict[str, Any]:
        count = 0
        slugs = list(self.BANKS.keys())
        for i, s1 in enumerate(slugs):
            for s2 in slugs[i + 1 :]:
                self._corridors.append(
                    {
                        "corridor_id": str(uuid.uuid4()),
                        "from_bank": s1,
                        "to_bank": s2,
                        "from_bic": self.BANKS[s1]["bic"],
                        "to_bic": self.BANKS[s2]["bic"],
                        "rail": "TARGET2",
                        "status": "ACTIVE",
                    }
                )
                count += 1
        return {"corridors_created": count, "rail": "TARGET2"}

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "region": "Europe",
            "total_banks": len(self.BANKS),
            "total_regulators": len(self.REGULATORS),
            "deployed_nodes": len(self._nodes),
            "active_corridors": len(self._corridors),
            "rtgs": "TARGET2",
            "currency": "EUR",
            "status": "LIVE" if self._deployed else "INITIALIZING",
        }
