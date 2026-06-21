# -*- coding: utf-8 -*-
"""EMEA correspondent LOCAL_EDGE specs - UK, EU, CH sovereign fleet."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import (
    EMEA_CORRESPONDENT_BANKS,
    EmeaCorrespondentBankSpec,
)

EMEA_EDGE_BASE_PORT = 18100
EMEA_CLUSTER_NAME = "akskoreneet-westeurope"
EMEA_PRODUCTION_HOST = "api-westeurope.korenet.cloud"
CH_CLUSTER_NAME = "akskoreneet-switzerlandnorth"
CH_PRODUCTION_HOST = "api-switzerlandnorth.korenet.cloud"
EMEA_ROUTING_PRIORITY_BASE = 60
USA_HUB_EDGE_ID = "edge-usa-eastus"
CITI_HUB_EDGE_ID = "edge-citibank-ny-eastus"


def _spec_from_bank(b: EmeaCorrespondentBankSpec, port_offset: int) -> Dict[str, Any]:
    cluster = CH_CLUSTER_NAME if b.jurisdiction == "CH" else EMEA_CLUSTER_NAME
    host = CH_PRODUCTION_HOST if b.jurisdiction == "CH" else EMEA_PRODUCTION_HOST
    return {
        "edge_id": b.edge_node_id,
        "display_name": f"{b.display_name} Sovereign {b.base_currency} Edge",
        "azure_region": b.azure_region,
        "cluster_name": cluster,
        "mesh_id": f"mesh-emea-{b.slug}",
        "local_port": EMEA_EDGE_BASE_PORT + port_offset,
        "production_host": host,
        "currency": b.base_currency,
        "currencies": [b.base_currency],
        "jurisdictionLabel": b.jurisdiction,
        "rtgs": b.rtgs,
        "routing_priority": EMEA_ROUTING_PRIORITY_BASE + port_offset,
        "topology_region": "emea",
        "bank_key": b.key.upper().replace("-", "_"),
        "bank_slug": b.slug,
        "corridor_bank": b.bank_name,
        "bic": b.swift,
        "account_ref": b.treasury_account,
        "vault_id": b.vault_id,
        "multi_currency_vault_ids": [b.vault_id],
    }


def build_emea_correspondent_edge_specs() -> Dict[str, Dict[str, Any]]:
    specs: Dict[str, Dict[str, Any]] = {}
    for index, bank in enumerate(EMEA_CORRESPONDENT_BANKS):
        region_key = f"emea_{bank.key.replace('-', '_')}"
        specs[region_key] = _spec_from_bank(bank, index)
    return specs


def emea_edge_ids_from_specs(specs: Dict[str, Dict[str, Any]]) -> List[str]:
    return [s["edge_id"] for s in specs.values()]


def build_emea_correspondent_edge_routes(
    emea_edge_ids: List[str] | None = None,
    usa_hub: str = USA_HUB_EDGE_ID,
    citi_hub: str = CITI_HUB_EDGE_ID,
) -> List[Dict[str, str]]:
    specs = build_emea_correspondent_edge_specs()
    edge_ids = emea_edge_ids or emea_edge_ids_from_specs(specs)
    routes: List[Dict[str, str]] = []
    for edge_id in edge_ids:
        spec = next((s for s in specs.values() if s["edge_id"] == edge_id), None)
        if not spec:
            continue
        vault = spec.get("vault_id", "")
        bic = spec.get("bic", "")
        rail = spec.get("rtgs", "SWIFT")
        routes.append(
            {
                "from": usa_hub,
                "to": edge_id,
                "corridor": f"US-{bic}",
                "rail": "SWIFT",
                "vaultId": vault,
                "bic": bic,
            }
        )
        routes.append(
            {
                "from": edge_id,
                "to": usa_hub,
                "corridor": f"{bic}-US",
                "rail": "SWIFT",
                "vaultId": vault,
                "bic": bic,
            }
        )
        routes.append(
            {
                "from": citi_hub,
                "to": edge_id,
                "corridor": f"CITI-{bic}",
                "rail": rail,
                "vaultId": vault,
                "bic": bic,
            }
        )
        routes.append(
            {
                "from": edge_id,
                "to": citi_hub,
                "corridor": f"{bic}-CITI",
                "rail": rail,
                "vaultId": vault,
                "bic": bic,
            }
        )
    return routes
