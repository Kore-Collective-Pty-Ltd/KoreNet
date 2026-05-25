# -*- coding: utf-8 -*-
"""US correspondent LOCAL_EDGE - Citibank NY sovereign USD corridor (MSNYUS33 parity)."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.citibank_ny_multi_currency import (
    build_multi_currency_edge_routes,
    corridor_by_currency,
    corridor_list,
    load_citibank_ny_corridors,
)

US_EDGE_BASE_PORT = 18090
US_AZURE_REGION = "eastus"
US_CLUSTER_NAME = "akskoreneet"
US_PRODUCTION_HOST = "api.korenet.cloud"
US_ROUTING_PRIORITY_BASE = 15
USA_HUB_EDGE_ID = "edge-usa-eastus"


def build_us_correspondent_edge_specs() -> Dict[str, Dict[str, Any]]:
    meta = load_citibank_ny_corridors()
    by_ccy = corridor_by_currency()
    usd = by_ccy.get("USD", {})
    vault_id = str(usd.get("vault_id", "CITIUS33_CORRIDOR"))
    return {
        "us_citibank_ny": {
            "edge_id": str(meta.get("edgeNodeId", "edge-citibank-ny-eastus")),
            "display_name": "Citibank NY Sovereign USD Edge",
            "azure_region": US_AZURE_REGION,
            "cluster_name": US_CLUSTER_NAME,
            "mesh_id": "mesh-na-us-citibank-ny",
            "local_port": US_EDGE_BASE_PORT,
            "production_host": US_PRODUCTION_HOST,
            "currency": "USD",
            "currencies": ["USD"],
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
            "multi_currency_vault_ids": [vault_id],
        }
    }


def us_edge_ids_from_specs(specs: Dict[str, Dict[str, Any]]) -> List[str]:
    return [s["edge_id"] for s in specs.values()]


def build_us_correspondent_edge_routes(
    us_edge_ids: List[str] | None = None,
    usa_hub: str = USA_HUB_EDGE_ID,
) -> List[Dict[str, str]]:
    edge_id = (
        us_edge_ids[0]
        if us_edge_ids
        else build_us_correspondent_edge_specs()["us_citibank_ny"]["edge_id"]
    )
    return build_multi_currency_edge_routes(edge_id=edge_id)
