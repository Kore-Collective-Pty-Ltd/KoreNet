"""
KoreNet Topology Manager
Phase 4: Topology expansion beyond South Africa.

Manages payment corridors and regional connectivity:
- SADC (Southern African Development Community) — 16 member states
- East Africa (EAC) — Kenya, Tanzania, Uganda, Rwanda
- West Africa (ECOWAS) — Nigeria, Ghana
- North Africa — Egypt, Morocco
- International — EU, UK, US, UAE, Singapore, Hong Kong

Each corridor defines:
- Source and destination countries
- Supported rails (SWIFT, local RTGS, mobile money, etc.)
- Settlement currencies
- Regulatory requirements
- Connectivity status
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.Topology")


class TopologyRegion(Enum):
    """KoreNet deployment regions."""

    SOUTH_AFRICA = "SOUTH_AFRICA"
    SADC = "SADC"
    EAST_AFRICA = "EAST_AFRICA"
    WEST_AFRICA = "WEST_AFRICA"
    NORTH_AFRICA = "NORTH_AFRICA"
    EUROPE = "EUROPE"
    UNITED_KINGDOM = "UNITED_KINGDOM"
    NORTH_AMERICA = "NORTH_AMERICA"
    MIDDLE_EAST = "MIDDLE_EAST"
    ASIA_PACIFIC = "ASIA_PACIFIC"


class CorridorStatus(Enum):
    """Corridor connectivity status — labeled truthfully."""

    LIVE = "LIVE"
    PILOT = "PILOT"
    INTEGRATION_READY = "INTEGRATION_READY"
    ASSESSMENT = "ASSESSMENT"
    PLANNED = "PLANNED"
    BLOCKED = "BLOCKED"


@dataclass
class CorridorBank:
    """Bank endpoint in a corridor."""

    name: str
    bic: str
    country_code: str
    branch_code: str = ""
    rails: List[str] = field(default_factory=list)
    status: str = "INTEGRATION_READY"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "bic": self.bic,
            "country_code": self.country_code,
            "branch_code": self.branch_code,
            "rails": self.rails,
            "status": self.status,
        }


@dataclass
class Corridor:
    """
    Payment corridor between two countries/regions.

    A corridor defines the payment route capabilities between
    a source and destination country.
    """

    corridor_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    source_country: str = ""
    destination_country: str = ""
    source_region: TopologyRegion = TopologyRegion.SOUTH_AFRICA
    destination_region: TopologyRegion = TopologyRegion.SOUTH_AFRICA
    status: CorridorStatus = CorridorStatus.PLANNED
    supported_rails: List[str] = field(default_factory=list)
    settlement_currencies: List[str] = field(default_factory=list)
    source_banks: List[CorridorBank] = field(default_factory=list)
    destination_banks: List[CorridorBank] = field(default_factory=list)
    regulatory_requirements: List[str] = field(default_factory=list)
    max_transaction_amount: float = 0.0
    min_transaction_amount: float = 0.0
    estimated_settlement_time: str = ""
    fee_structure: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    activated_at: Optional[str] = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def activate(self) -> None:
        """Activate this corridor."""
        self.status = CorridorStatus.LIVE
        self.activated_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "corridor_id": self.corridor_id,
            "name": self.name,
            "source_country": self.source_country,
            "destination_country": self.destination_country,
            "source_region": self.source_region.value,
            "destination_region": self.destination_region.value,
            "status": self.status.value,
            "supported_rails": self.supported_rails,
            "settlement_currencies": self.settlement_currencies,
            "source_banks": [b.to_dict() for b in self.source_banks],
            "destination_banks": [b.to_dict() for b in self.destination_banks],
            "regulatory_requirements": self.regulatory_requirements,
            "max_transaction_amount": self.max_transaction_amount,
            "min_transaction_amount": self.min_transaction_amount,
            "estimated_settlement_time": self.estimated_settlement_time,
            "fee_structure": self.fee_structure,
            "activated_at": self.activated_at,
            "created_at": self.created_at,
        }


# ── Pre-defined SADC corridors ──────────────────────────────────────

SADC_COUNTRIES: Dict[str, Dict[str, Any]] = {
    "ZA": {"name": "South Africa", "currency": "ZAR", "region": TopologyRegion.SOUTH_AFRICA},
    "BW": {"name": "Botswana", "currency": "BWP", "region": TopologyRegion.SADC},
    "NA": {"name": "Namibia", "currency": "NAD", "region": TopologyRegion.SADC},
    "SZ": {"name": "Eswatini", "currency": "SZL", "region": TopologyRegion.SADC},
    "LS": {"name": "Lesotho", "currency": "LSL", "region": TopologyRegion.SADC},
    "MZ": {"name": "Mozambique", "currency": "MZN", "region": TopologyRegion.SADC},
    "ZW": {"name": "Zimbabwe", "currency": "ZWL", "region": TopologyRegion.SADC},
    "ZM": {"name": "Zambia", "currency": "ZMW", "region": TopologyRegion.SADC},
    "MW": {"name": "Malawi", "currency": "MWK", "region": TopologyRegion.SADC},
    "TZ": {"name": "Tanzania", "currency": "TZS", "region": TopologyRegion.SADC},
    "MU": {"name": "Mauritius", "currency": "MUR", "region": TopologyRegion.SADC},
    "CD": {"name": "DR Congo", "currency": "CDF", "region": TopologyRegion.SADC},
    "AO": {"name": "Angola", "currency": "AOA", "region": TopologyRegion.SADC},
    "MG": {"name": "Madagascar", "currency": "MGA", "region": TopologyRegion.SADC},
    "SC": {"name": "Seychelles", "currency": "SCR", "region": TopologyRegion.SADC},
    "KM": {"name": "Comoros", "currency": "KMF", "region": TopologyRegion.SADC},
}

# CMA (Common Monetary Area) — ZAR-pegged currencies
CMA_COUNTRIES = {"ZA", "NA", "SZ", "LS"}

# International corridor targets
INTERNATIONAL_CORRIDORS: List[Dict[str, Any]] = [
    {
        "country": "GB", "name": "United Kingdom", "currency": "GBP",
        "region": TopologyRegion.UNITED_KINGDOM,
        "rails": ["SWIFT_GPI", "SWIFT_PACS008"],
        "regulatory": ["FCA", "PRA", "HMRC"],
    },
    {
        "country": "US", "name": "United States", "currency": "USD",
        "region": TopologyRegion.NORTH_AMERICA,
        "rails": ["SWIFT_GPI", "SWIFT_MT103", "SWIFT_PACS008"],
        "regulatory": ["OFAC", "FinCEN", "Federal_Reserve"],
    },
    {
        "country": "AE", "name": "United Arab Emirates", "currency": "AED",
        "region": TopologyRegion.MIDDLE_EAST,
        "rails": ["SWIFT_GPI", "SWIFT_PACS008"],
        "regulatory": ["CBUAE", "FATF"],
    },
    {
        "country": "SG", "name": "Singapore", "currency": "SGD",
        "region": TopologyRegion.ASIA_PACIFIC,
        "rails": ["SWIFT_GPI", "SWIFT_PACS008"],
        "regulatory": ["MAS", "FATF"],
    },
    {
        "country": "HK", "name": "Hong Kong", "currency": "HKD",
        "region": TopologyRegion.ASIA_PACIFIC,
        "rails": ["SWIFT_GPI", "SWIFT_PACS008"],
        "regulatory": ["HKMA", "SFC"],
    },
    {
        "country": "KE", "name": "Kenya", "currency": "KES",
        "region": TopologyRegion.EAST_AFRICA,
        "rails": ["SWIFT_GPI", "MOBILE_MONEY"],
        "regulatory": ["CBK", "FATF"],
    },
    {
        "country": "NG", "name": "Nigeria", "currency": "NGN",
        "region": TopologyRegion.WEST_AFRICA,
        "rails": ["SWIFT_GPI", "NIBSS"],
        "regulatory": ["CBN", "FATF"],
    },
    {
        "country": "EG", "name": "Egypt", "currency": "EGP",
        "region": TopologyRegion.NORTH_AFRICA,
        "rails": ["SWIFT_GPI"],
        "regulatory": ["CBE", "FATF"],
    },
]


class TopologyManager:
    """
    Manages KoreNet payment corridors and topology expansion.

    Provides:
    - SADC corridor creation (ZA to all 15 SADC member states)
    - CMA fast-track (ZA, Namibia, Eswatini, Lesotho — ZAR pegged)
    - International corridor planning
    - Corridor status tracking
    - Regional summary and dashboards
    - Database persistence (PostgreSQL or SQLite fallback)
    """

    def __init__(self, database: Any = None) -> None:
        self._corridors: Dict[str, Corridor] = {}
        self._database = database
        logger.info("TopologyManager initialized (db=%s)",
                    "attached" if database else "in-memory")

    def create_corridor(
        self,
        source_country: str,
        destination_country: str,
        name: str = "",
        supported_rails: Optional[List[str]] = None,
        settlement_currencies: Optional[List[str]] = None,
        regulatory_requirements: Optional[List[str]] = None,
        status: CorridorStatus = CorridorStatus.PLANNED,
        source_region: Optional[TopologyRegion] = None,
        destination_region: Optional[TopologyRegion] = None,
    ) -> Corridor:
        """Create a new payment corridor."""
        if not name:
            src_name = SADC_COUNTRIES.get(source_country, {}).get("name", source_country)
            dst_name = SADC_COUNTRIES.get(destination_country, {}).get("name", destination_country)
            name = f"{src_name} - {dst_name}"

        src_info = SADC_COUNTRIES.get(source_country, {})
        dst_info = SADC_COUNTRIES.get(destination_country, {})

        corridor = Corridor(
            name=name,
            source_country=source_country,
            destination_country=destination_country,
            source_region=source_region or src_info.get("region", TopologyRegion.SOUTH_AFRICA),
            destination_region=destination_region or dst_info.get("region", TopologyRegion.SADC),
            status=status,
            supported_rails=supported_rails or [],
            settlement_currencies=settlement_currencies or [],
            regulatory_requirements=regulatory_requirements or [],
        )

        self._corridors[corridor.corridor_id] = corridor
        self._persist_corridor(corridor)
        logger.info(
            "Corridor created: %s (%s -> %s) [%s]",
            name, source_country, destination_country, status.value,
        )
        return corridor

    def create_sadc_corridors(self) -> List[Corridor]:
        """
        Create corridors from South Africa to all SADC member states.

        CMA countries (Namibia, Eswatini, Lesotho) get INTEGRATION_READY status.
        Other SADC countries get PLANNED status.
        """
        corridors = []
        for country_code, info in SADC_COUNTRIES.items():
            if country_code == "ZA":
                continue  # Skip domestic

            # CMA countries have closer integration
            is_cma = country_code in CMA_COUNTRIES
            status = CorridorStatus.INTEGRATION_READY if is_cma else CorridorStatus.PLANNED

            # Settlement currencies
            currencies = ["ZAR"]
            local_currency = info["currency"]
            if local_currency != "ZAR":
                currencies.append(local_currency)

            # Rails
            rails = ["SWIFT_GPI"]
            if is_cma:
                rails = ["PASA_EFT", "SAMOS_RTGS", "SWIFT_GPI"]

            # Regulatory
            regulatory = ["SARB", "FSCA", "FIC"]

            corridor = self.create_corridor(
                source_country="ZA",
                destination_country=country_code,
                supported_rails=rails,
                settlement_currencies=currencies,
                regulatory_requirements=regulatory,
                status=status,
            )
            corridors.append(corridor)

        logger.info("Created %d SADC corridors from South Africa", len(corridors))
        return corridors

    def create_international_corridors(self) -> List[Corridor]:
        """Create corridors from South Africa to international targets."""
        corridors = []
        for intl in INTERNATIONAL_CORRIDORS:
            corridor = self.create_corridor(
                source_country="ZA",
                destination_country=intl["country"],
                name=f"South Africa - {intl['name']}",
                supported_rails=intl["rails"],
                settlement_currencies=["ZAR", intl["currency"]],
                regulatory_requirements=["SARB", "FSCA", "FIC"] + intl["regulatory"],
                status=CorridorStatus.PLANNED,
                destination_region=intl["region"],
            )
            corridors.append(corridor)

        logger.info("Created %d international corridors", len(corridors))
        return corridors

    def activate_corridor(self, corridor_id: str) -> Dict[str, Any]:
        """Activate a corridor for live payments."""
        corridor = self._corridors.get(corridor_id)
        if not corridor:
            return {"error": f"Corridor not found: {corridor_id}"}

        corridor.activate()
        self._persist_corridor(corridor)
        logger.info("Corridor activated: %s", corridor.name)
        return {"corridor_id": corridor_id, "status": corridor.status.value}

    def get_corridor(self, corridor_id: str) -> Optional[Corridor]:
        """Get a corridor by ID."""
        return self._corridors.get(corridor_id)

    def find_corridors(
        self,
        source_country: Optional[str] = None,
        destination_country: Optional[str] = None,
        status: Optional[str] = None,
        region: Optional[str] = None,
    ) -> List[Corridor]:
        """Find corridors matching criteria."""
        results = []
        for corridor in self._corridors.values():
            if source_country and corridor.source_country != source_country:
                continue
            if destination_country and corridor.destination_country != destination_country:
                continue
            if status and corridor.status.value != status:
                continue
            if region and corridor.destination_region.value != region:
                continue
            results.append(corridor)
        return results

    def get_dashboard(self) -> Dict[str, Any]:
        """Get topology dashboard summary."""
        total = len(self._corridors)
        by_status: Dict[str, int] = {}
        by_region: Dict[str, int] = {}
        by_destination: Dict[str, int] = {}

        for corridor in self._corridors.values():
            by_status[corridor.status.value] = by_status.get(corridor.status.value, 0) + 1
            by_region[corridor.destination_region.value] = (
                by_region.get(corridor.destination_region.value, 0) + 1
            )
            by_destination[corridor.destination_country] = (
                by_destination.get(corridor.destination_country, 0) + 1
            )

        return {
            "total_corridors": total,
            "by_status": by_status,
            "by_region": by_region,
            "by_destination": by_destination,
            "sadc_countries": len(SADC_COUNTRIES) - 1,  # Exclude ZA
            "cma_countries": len(CMA_COUNTRIES) - 1,  # Exclude ZA
            "international_targets": len(INTERNATIONAL_CORRIDORS),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def list_corridors(self) -> List[Dict[str, Any]]:
        """List all corridors."""
        return [c.to_dict() for c in self._corridors.values()]

    def _persist_corridor(self, corridor: Corridor) -> None:
        """Persist a corridor to the database (if attached)."""
        if not self._database:
            return
        try:
            self._database.save_corridor(corridor.corridor_id, corridor.to_dict())
        except Exception as exc:
            logger.warning("Failed to persist corridor %s: %s",
                          corridor.corridor_id, exc)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "corridors": self.list_corridors(),
            "dashboard": self.get_dashboard(),
        }
