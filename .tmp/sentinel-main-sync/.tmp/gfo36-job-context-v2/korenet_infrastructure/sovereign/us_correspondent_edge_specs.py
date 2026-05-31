# -*- coding: utf-8 -*-
"""US correspondent LOCAL_EDGE specs — Citibank NY + MS-parity correspondent fleet."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.citibank_ny_multi_currency import (
    build_multi_currency_edge_routes,
    citibank_ny_currencies_and_vaults,
    corridor_by_currency,
    load_citibank_ny_corridors,
)
from korenet_infrastructure.sovereign.us_correspondent_bank_registry import (
    US_CORRESPONDENT_BANKS,
    UsCorrespondentBankSpec,
)

US_EDGE_BASE_PORT = 18090
US_AZURE_REGION = "eastus"
US_CLUSTER_NAME = "akskoreneet"
US_PRODUCTION_HOST = "api.korenet.cloud"
US_ROUTING_PRIORITY_BASE = 15
USA_HUB_EDGE_ID = "edge-usa-eastus"


def _spec_from_bank(b: UsCorrespondentBankSpec, port_offset: int) -> Dict[str, Any]:
    return {
        "edge_id": b.edge_node_id,
        "display_name": f"{b.display_name} Sovereign USD Edge",
        "azure_region": US_AZURE_REGION,
        "cluster_name": US_CLUSTER_NAME,
        "mesh_id": f"mesh-na-us-{b.slug}",
        "local_port": US_EDGE_BASE_PORT + port_offset,
        "production_host": US_PRODUCTION_HOST,
        "currency": "USD",
        "currencies": ["USD"],
        "jurisdictionLabel": "NAM",
        "rtgs": "Fedwire",
        "routing_priority": US_ROUTING_PRIORITY_BASE + port_offset,
        "topology_region": "usa",
        "bank_key": b.key.upper().replace("-", "_"),
        "bank_slug": b.slug,
        "corridor_bank": b.bank_name,
        "bic": b.swift,
        "account_ref": b.treasury_account,
        "vault_id": b.vault_id,
        "multi_currency_vault_ids": [b.vault_id],
    }


def build_us_correspondent_edge_specs() -> Dict[str, Dict[str, Any]]:
    specs: Dict[str, Dict[str, Any]] = {}
    meta = load_citibank_ny_corridors()
    by_ccy = corridor_by_currency()
    usd = by_ccy.get("USD", {})
    currencies, vault_ids = citibank_ny_currencies_and_vaults()
    vault_id = str(usd.get("vault_id", "CITIUS33_USD_CORRIDOR"))
    specs["us_citibank_ny"] = {
        "edge_id": str(meta.get("edgeNodeId", "edge-citibank-ny-eastus")),
        "display_name": "Citibank NY Sovereign Multi-Currency Edge",
        "azure_region": US_AZURE_REGION,
        "cluster_name": US_CLUSTER_NAME,
        "mesh_id": "mesh-na-us-citibank-ny",
        "local_port": US_EDGE_BASE_PORT,
        "production_host": US_PRODUCTION_HOST,
        "currency": "USD",
        "currencies": currencies or ["USD"],
        "jurisdictionLabel": str(meta.get("jurisdictionLabel", "NAM")),
        "rtgs": "Fedwire",
        "routing_priority": US_ROUTING_PRIORITY_BASE,
        "topology_region": "usa",
        "bank_key": "CITIBANK_NY",
        "bank_slug": "citibank-ny",
        "corridor_bank": str(meta.get("bank", "Citibank, N.A.")),
        "bic": str(meta.get("bic", "CITIUS33")),
        "account_ref": str(usd.get("account_ref", "10958274")),
        "vault_id": vault_id,
        "multi_currency_vault_ids": vault_ids or [vault_id],
    }
    for index, bank in enumerate(US_CORRESPONDENT_BANKS, start=1):
        region_key = f"us_{bank.key.replace('-', '_')}"
        specs[region_key] = _spec_from_bank(bank, index)
    return specs


def us_edge_ids_from_specs(specs: Dict[str, Dict[str, Any]]) -> List[str]:
    return [s["edge_id"] for s in specs.values()]


def build_us_correspondent_edge_routes(
    us_edge_ids: List[str] | None = None,
    usa_hub: str = USA_HUB_EDGE_ID,
) -> List[Dict[str, str]]:
    specs = build_us_correspondent_edge_specs()
    edge_ids = us_edge_ids or us_edge_ids_from_specs(specs)
    routes: List[Dict[str, str]] = []
    citi_id = specs["us_citibank_ny"]["edge_id"]
    routes.extend(build_multi_currency_edge_routes(edge_id=citi_id))
    for edge_id in edge_ids:
        if edge_id == citi_id:
            continue
        spec = next((s for s in specs.values() if s["edge_id"] == edge_id), None)
        vault = (spec or {}).get("vault_id", "")
        bic = (spec or {}).get("bic", "")
        routes.append(
            {
                "from": usa_hub,
                "to": edge_id,
                "corridor": f"US-{bic}",
                "rail": "Fedwire",
                "vaultId": vault,
                "bic": bic,
            }
        )
        routes.append(
            {
                "from": edge_id,
                "to": usa_hub,
                "corridor": f"{bic}-US",
                "rail": "Fedwire",
                "vaultId": vault,
                "bic": bic,
            }
        )
        routes.append(
            {
                "from": edge_id,
                "to": citi_id,
                "corridor": f"{bic}-CITI",
                "rail": "SWIFT",
                "vaultId": vault,
                "bic": bic,
            }
        )
    return routes
