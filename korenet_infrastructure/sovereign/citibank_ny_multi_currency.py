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


def citibank_ny_currencies_and_vaults(
    path: Path | None = None,
) -> tuple[List[str], List[str]]:
    corridors = corridor_list(path)
    currencies = [str(c["currency"]).upper() for c in corridors]
    vault_ids = [str(c["vault_id"]) for c in corridors]
    return currencies, vault_ids


def _corridor_labels(currency: str) -> tuple[str, str]:
    ccy = currency.upper()
    if ccy == "USD":
        return "US-NY", "NY-US"
    return f"US-NY-{ccy}", f"NY-US-{ccy}"


def build_multi_currency_edge_routes(
    edge_id: str = "edge-citibank-ny-eastus",
    path: Path | None = None,
) -> List[Dict[str, str]]:
    """Bidirectional hub routes per Citibank NY corridor currency."""
    routes: List[Dict[str, str]] = []
    for c in corridor_list(path):
        currency = str(c["currency"]).upper()
        peer = str(c.get("peer_edge_id", "edge-usa-eastus"))
        vault_id = str(c["vault_id"])
        rtgs = str(c.get("rtgs", "Fedwire" if currency == "USD" else "SWIFT"))
        out_corridor, in_corridor = _corridor_labels(currency)
        routes.append(
            {
                "from": edge_id,
                "to": peer,
                "corridor": out_corridor,
                "rail": rtgs,
                "vaultId": vault_id,
                "currency": currency,
            }
        )
        routes.append(
            {
                "from": peer,
                "to": edge_id,
                "corridor": in_corridor,
                "rail": rtgs,
                "vaultId": vault_id,
                "currency": currency,
            }
        )
    return routes
