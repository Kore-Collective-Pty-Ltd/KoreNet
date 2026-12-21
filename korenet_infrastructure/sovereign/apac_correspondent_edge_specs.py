# -*- coding: utf-8 -*-
"""APAC / Canada / MENA correspondent LOCAL_EDGE specs."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.global_corridor_bank_registry import (
    GLOBAL_CORRIDOR_BANKS,
    GlobalCorridorBankSpec,
)

APAC_EDGE_BASE_PORT = 18120
APAC_ROUTING_PRIORITY_BASE = 40


def _currencies_and_vaults(b: GlobalCorridorBankSpec) -> tuple[List[str], List[str]]:
    currencies = [c.currency for c in b.corridors]
    vaults = [b.vault_id(c.currency) for c in b.corridors]
    return currencies, vaults


def _spec_from_bank(b: GlobalCorridorBankSpec, port_offset: int) -> Dict[str, Any]:
    currencies, vault_ids = _currencies_and_vaults(b)
    primary = b.corridors[0]
    return {
        "edge_id": b.edge_node_id,
        "display_name": f"{b.bank_name} Sovereign Edge",
        "azure_region": b.azure_region,
        "cluster_name": "akskoreneet",
        "mesh_id": f"mesh-{b.topology_region}-{b.slug}",
        "local_port": APAC_EDGE_BASE_PORT + port_offset,
        "production_host": b.production_host,
        "currency": primary.currency,
        "currencies": currencies,
        "jurisdictionLabel": b.jurisdiction,
        "rtgs": primary.rtgs,
        "routing_priority": APAC_ROUTING_PRIORITY_BASE + port_offset,
        "topology_region": b.topology_region,
        "bank_key": b.key.upper().replace("-", "_"),
        "bank_slug": b.slug,
        "corridor_bank": b.bank_name,
        "bic": b.swift,
        "account_ref": primary.account_ref,
        "vault_id": b.vault_id(primary.currency),
        "multi_currency_vault_ids": vault_ids,
    }


def build_apac_correspondent_edge_specs() -> Dict[str, Dict[str, Any]]:
    specs: Dict[str, Dict[str, Any]] = {}
    for idx, bank in enumerate(GLOBAL_CORRIDOR_BANKS):
        if bank.topology_region not in ("apac", "canada", "middle_east"):
            continue
        specs[f"apac_{bank.key}"] = _spec_from_bank(bank, idx)
    specs["apac_boj"] = {
        "edge_id": "edge-boj-japaneast",
        "display_name": "Bank of Japan Sovereign Edge",
        "azure_region": "japaneast",
        "cluster_name": "akskoreneet",
        "mesh_id": "mesh-apac-boj",
        "local_port": 18137,
        "production_host": "api.korenet.cloud",
        "currency": "JPY",
        "currencies": ["JPY", "USD"],
        "jurisdictionLabel": "JP",
        "rtgs": "BOJ-RTGS",
        "routing_priority": 69,
        "topology_region": "apac",
        "bank_key": "BOJ",
        "bank_slug": "boj",
        "corridor_bank": "Bank of Japan",
        "bic": "BOJPJPJT",
        "account_ref": "NOSTRO-BOJ-JPY-001",
        "vault_id": "BOJPJPJT_JPY_CORRIDOR",
        "multi_currency_vault_ids": ["BOJPJPJT_JPY_CORRIDOR", "BOJPJPJT_USD_CORRIDOR"],
    }
    return specs


def build_apac_correspondent_edge_routes() -> List[Dict[str, str]]:
    hub = "edge-usa-eastus"
    routes: List[Dict[str, str]] = []
    for spec in build_apac_correspondent_edge_specs().values():
        eid = spec["edge_id"]
        region = spec.get("topology_region", "apac")
        routes.append(
            {
                "from": hub,
                "to": eid,
                "corridor": f"US-{region.upper()}",
                "rail": "SWIFT",
            }
        )
        routes.append(
            {
                "from": eid,
                "to": hub,
                "corridor": f"{region.upper()}-US",
                "rail": "SWIFT",
            }
        )
    return routes
