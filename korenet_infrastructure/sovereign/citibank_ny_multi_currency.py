# -*- coding: utf-8 -*-
"""Citibank NY sovereign corridor definitions (USD rail aligned to MSNYUS33)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from korenet_infrastructure.sovereign.emergency_payroll_config import _parse_minimal_yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = (
    REPO_ROOT / "config" / "vaults" / "citibank-ny-multi-currency-corridors.yaml"
)


def load_citibank_ny_corridors(path: Path | None = None) -> Dict[str, Any]:
    p = path or DEFAULT_CONFIG
    text = p.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except ImportError:
        return _parse_minimal_yaml(text)


def corridor_list(path: Path | None = None) -> List[Dict[str, Any]]:
    data = load_citibank_ny_corridors(path)
    return list(data.get("corridors") or [])


def corridor_by_currency(path: Path | None = None) -> Dict[str, Dict[str, Any]]:
    return {str(c["currency"]).upper(): c for c in corridor_list(path)}


def build_multi_currency_edge_routes(
    edge_id: str = "edge-citibank-ny-eastus",
    path: Path | None = None,
) -> List[Dict[str, str]]:
    """Fedwire USD routes for CITIUS33_CORRIDOR (MS sovereign stack parity)."""
    routes: List[Dict[str, str]] = []
    for c in corridor_list(path):
        currency = str(c["currency"]).upper()
        if currency != "USD":
            continue
        peer = str(c.get("peer_edge_id", "edge-usa-eastus"))
        vault_id = str(c["vault_id"])
        rtgs = str(c.get("rtgs", "Fedwire"))
        routes.append(
            {
                "from": edge_id,
                "to": peer,
                "corridor": "US-NY",
                "rail": rtgs,
                "vaultId": vault_id,
                "currency": currency,
            }
        )
        routes.append(
            {
                "from": peer,
                "to": edge_id,
                "corridor": "NY-US",
                "rail": rtgs,
                "vaultId": vault_id,
                "currency": currency,
            }
        )
    return routes
