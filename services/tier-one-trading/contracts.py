"""Canonical Tier One Trading Platform panel and action contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class PanelContract:
    key: str
    label: str
    environment_variable: str
    path: str


@dataclass(frozen=True)
class ActionContract:
    key: str
    label: str
    approval_mode: str
    financial: bool = True
    autonomous: bool = False


PANELS: Final[tuple[PanelContract, ...]] = (
    PanelContract("markets", "Markets", "TIER_ONE_MARKET_DATA_URL", "/api/markets"),
    PanelContract(
        "signals",
        "Signals",
        "TIER_ONE_SIGNALS_URL",
        "/api/signals",
    ),
    PanelContract(
        "trunks",
        "Trunks",
        "TIER_ONE_TRUNKS_URL",
        "/api/trunks",
    ),
    PanelContract(
        "lights",
        "Lights",
        "TIER_ONE_LIGHTS_URL",
        "/api/lights",
    ),
    PanelContract("orders", "Orders", "TIER_ONE_ORDERS_URL", "/api/orders"),
    PanelContract("positions", "Positions", "TIER_ONE_POSITIONS_URL", "/api/positions"),
    PanelContract("risk", "Risk", "TIER_ONE_RISK_URL", "/api/risk"),
    PanelContract("custody", "Custody", "TIER_ONE_CUSTODY_URL", "/api/custody"),
    PanelContract(
        "tokenization",
        "Tokenization",
        "TIER_ONE_TOKENIZATION_URL",
        "/api/tokenization",
    ),
    PanelContract(
        "mint-proposals",
        "Mint proposals",
        "TIER_ONE_BPM_URL",
        "/api/v1/proposals?domain=asset-mint",
    ),
    PanelContract(
        "settlement",
        "Settlement",
        "TIER_ONE_SETTLEMENT_URL",
        "/api/settlement",
    ),
    PanelContract("audit", "Audit", "TIER_ONE_AUDIT_URL", "/api/audit"),
)

PANEL_BY_KEY: Final = {panel.key: panel for panel in PANELS}

ACTIONS: Final[tuple[ActionContract, ...]] = (
    ActionContract("trade-order", "Submit trade order", "HUMAN_RBAC"),
    ActionContract("asset-mint", "Propose asset mint", "BPM_APPROVAL"),
    ActionContract("asset-burn", "Propose asset burn", "BPM_APPROVAL"),
    ActionContract("cross-chain-bridge", "Propose cross-chain bridge", "BPM_APPROVAL"),
    ActionContract("settlement", "Propose settlement", "BPM_APPROVAL"),
)

ACTION_BY_KEY: Final = {action.key: action for action in ACTIONS}
