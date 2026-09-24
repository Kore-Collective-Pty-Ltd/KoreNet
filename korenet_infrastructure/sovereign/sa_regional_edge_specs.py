# -*- coding: utf-8 -*-
"""South African bank LOCAL_EDGE node specifications (18 banks)."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.sa_bank_topology import SA_BANKS_18

# KoreNet bank slug per sovereign stack key (stable edge-id segment).
BANK_KEY_TO_SLUG: Dict[str, str] = {
    "STANDARD_BANK": "standardbank",
    "FNB": "fnb",
    "NEDBANK": "nedbank",
    "ABSA": "absa",
    "INVESTEC": "investec",
    "CAPITEC_BUSINESS": "capitec",
    "AFRICAN_BANK": "african-bank",
    "TYMEBANK": "tymebank",
    "DISCOVERY_BANK": "discovery",
    "BIDVEST": "bidvest",
    "GRINDROD_BANK": "grindrod",
    "SASFIN_BANK": "sasfin",
    "MERCANTILE_BANK": "mercantile",
    "UBANK": "ubank",
    "EML_MUTUAL_BANK": "eml-mutual",
    "ITHALA": "ithala",
    "STANLIB": "stanlib",
    "RMB": "rmb",
}

SA_EDGE_BASE_PORT = 18083
SA_AZURE_REGION = "southafricanorth"
SA_CLUSTER_NAME = "akskoreneet"
SA_PRODUCTION_HOST = "api-southafricanorth.korenet.cloud"
SA_CURRENCY = "ZAR"
SA_RTGS = "SAMOS"
SA_ROUTING_PRIORITY_BASE = 40
SA_HUB_EDGE_ID = "edge-standardbank-southafricanorth"
GLOBAL_HUB_EDGE_ID = "edge-usa-eastus"
# FIRNZAJJ is shared by FNB and RMB; FNB edge is the ZA peer for that BIC group.
BIC_ZA_PEER_EDGE: Dict[str, str] = {
    "FIRNZAJJ": "edge-fnb-southafricanorth",
}


def bank_key_to_slug(bank_key: str) -> str:
    return BANK_KEY_TO_SLUG.get(bank_key, bank_key.lower().replace("_", "-"))


def build_sa_regional_edge_specs() -> Dict[str, Dict[str, Any]]:
    """One LOCAL_EDGE spec per SA bank recognized by SA_BANKS_18."""
    specs: Dict[str, Dict[str, Any]] = {}
    for index, bank in enumerate(SA_BANKS_18):
        slug = bank_key_to_slug(bank["key"])
        region_key = f"sa_{slug.replace('-', '_')}"
        specs[region_key] = {
            "edge_id": f"edge-{slug}-southafricanorth",
            "display_name": f"{bank['name']} SA Edge",
            "azure_region": SA_AZURE_REGION,
            "cluster_name": SA_CLUSTER_NAME,
            "mesh_id": f"mesh-af-za-{slug}",
            "local_port": SA_EDGE_BASE_PORT + index,
            "production_host": SA_PRODUCTION_HOST,
            "currency": SA_CURRENCY,
            "rtgs": SA_RTGS,
            "routing_priority": SA_ROUTING_PRIORITY_BASE + index,
            "topology_region": "south_africa",
            "bank_key": bank["key"],
            "bank_slug": slug,
            "corridor_bank": bank["name"],
            "bic": bank["bic"],
            "branch_code": bank["branch"],
        }
    return specs


def sa_edge_ids_from_specs(specs: Dict[str, Dict[str, Any]]) -> List[str]:
    return [s["edge_id"] for s in specs.values()]


def _za_samos_peers(edge_id: str, edge_bic: Dict[str, str]) -> List[str]:
    """SAMOS peers: national SB hub; FIRNZAJJ banks also peer via FNB edge (RMB)."""
    if edge_id == SA_HUB_EDGE_ID:
        return []
    peers: List[str] = [SA_HUB_EDGE_ID]
    bic = edge_bic.get(edge_id, "")
    bic_peer = BIC_ZA_PEER_EDGE.get(bic)
    if bic_peer and bic_peer != edge_id:
        peers = [bic_peer]
    return peers


def build_sa_edge_routes(
    sa_edge_ids: List[str],
    edge_bic: Dict[str, str] | None = None,
    global_hub: str = GLOBAL_HUB_EDGE_ID,
) -> List[Dict[str, str]]:
    """Routes: each SA edge to global hub; ZA SAMOS via SB hub or shared-BIC edge."""
    if edge_bic is None:
        edge_bic = {
            s["edge_id"]: s["bic"] for s in build_sa_regional_edge_specs().values()
        }
    routes: List[Dict[str, str]] = []
    for edge_id in sa_edge_ids:
        routes.append(
            {
                "from": edge_id,
                "to": global_hub,
                "corridor": "ZA-US",
                "rail": "SWIFT",
            }
        )
        routes.append(
            {
                "from": global_hub,
                "to": edge_id,
                "corridor": "US-ZA",
                "rail": "SWIFT",
            }
        )
        for peer in _za_samos_peers(edge_id, edge_bic):
            routes.append(
                {
                    "from": edge_id,
                    "to": peer,
                    "corridor": "ZA-ZA",
                    "rail": "SAMOS",
                }
            )
            routes.append(
                {
                    "from": peer,
                    "to": edge_id,
                    "corridor": "ZA-ZA",
                    "rail": "SAMOS",
                }
            )
    return routes
